import Foundation

public enum Join: Hashable, Sendable {
    /// Matching frames: cut directly.
    case seamless
    /// Different picture states: dip through black briefly.
    case fade
}

/// What to queue after the current clip.
public struct UpcomingClip: Hashable, Sendable {
    public let locationID: String
    public let segment: Segment
    /// Real seconds from the moment that was asked about.
    public let startsIn: Double
    public let join: Join
}

public struct PlaybackMoment: Hashable, Sendable {
    /// Owner of the clip. Inside a tunnel's second half this is already the incoming place.
    public let locationID: String
    public let segment: Segment
    /// Index among the loops in rotation, in manifest order. Nil for a tunnel clip.
    public let loopIndex: Int?
    /// Number of loops in rotation. 0 for a tunnel clip.
    public let loopCount: Int
    /// Media second, `0..<segment.duration`.
    public let phase: Double
    public let frame: Int
    public let secondsRemaining: Double
    /// First frame of the next clip. Nil when a change of place comes first or a tunnel ends here; then ask for the moment at
    /// `position.transitionDate`.
    public let next: UpcomingClip?
    /// Chosen condition for this visit, or nil when the clips name none.
    public let weather: WeatherKind?
    /// Light at this place now, whether or not a matching loop exists.
    public let lightBand: LightBand
}

/// Maps schedule time to loop, order and phase. Pure: the same inputs always give the same frame, so relaunch, wake and a
/// second display all land on the same picture without stored playback state.
///
/// Loops are counted backwards from the start of the outgoing tunnel, so a loop seam always falls exactly where the departure
/// begins. Every cycle plays each loop once, in a seeded order that never repeats a loop back to back.
public struct PlaybackPlanner: Sendable {
    public let library: PackLibrary
    public let catalog: Catalog
    public let schedule: RouteSchedule
    public let installationSeed: UInt64
    /// Condition locked in Settings; used where a matching loop exists.
    public var weatherLock: WeatherKind?
    private var failed: Set<ClipKey> = []

    private struct ClipKey: Hashable, Sendable { let location: String, segment: String }

    /// Loops of a locked place have no end to count back from, so they count from 2100-01-01.
    static let manualAnchor = 4_102_444_800.0

    public init(library: PackLibrary, installationSeed: UInt64, weatherLock: WeatherKind? = nil,
                catalog: Catalog = .standard, schedule: RouteSchedule = RouteSchedule()) {
        self.library = library; self.installationSeed = installationSeed; self.weatherLock = weatherLock
        self.catalog = catalog; self.schedule = schedule
    }

    // MARK: Availability

    /// Call when a file cannot be opened or decoded. The clip stays out of rotation until a new planner is made.
    public mutating func markFailed(locationID: String, segmentID: String) {
        failed.insert(ClipKey(location: locationID, segment: segmentID))
    }

    private func usable(_ locationID: String, _ kind: SegmentKind) -> [Segment] {
        library.manifest(locationID)?.segments.filter {
            $0.kind == kind && $0.isPlayable && !failed.contains(ClipKey(location: locationID, segment: $0.id))
        } ?? []
    }

    /// Pass to `RouteSchedule.position` and `RouteController.playable`. Empty: leave the desktop visible.
    public var playableLocationIDs: Set<String> { Set(library.order.filter { !usable($0, .loop).isEmpty }) }

    /// True when both tunnel halves exist. Otherwise change place with a short fade.
    public func hasTunnel(from: String, to: String) -> Bool {
        !usable(from, .departure).isEmpty && !usable(to, .arrival).isEmpty
    }

    // MARK: Moments

    /// Clip and phase for the clock's own place, including its outgoing tunnel. Nil when nothing can be played.
    public func moment(at position: SchedulePosition) -> PlaybackMoment? {
        let until = position.secondsUntilTransition
        if until <= RouteSchedule.tunnelSeconds,
           let clip = transit(from: position.locationID, to: position.nextLocationID, secondsRemaining: until, position: position) {
            return clip
        }
        return loopMoment(position.locationID, position, manual: !until.isFinite)
    }

    /// Clip and phase for a place locked by hand. It never leaves by itself.
    /// - Parameter landed: when its arrival clip ended. The loops then carry on from the frame the arrival ends on. Nil after a launch.
    public func moment(manual locationID: String, at position: SchedulePosition, landed: Date? = nil) -> PlaybackMoment? {
        loopMoment(locationID, position, manual: true, landed: landed)
    }

    /// Clip inside a change of place, scheduled or manual. Nil when a half is missing: fade instead.
    public func transit(from: String, to: String, secondsRemaining: Double, position: SchedulePosition) -> PlaybackMoment? {
        guard let departure = usable(from, .departure).first, let arrival = usable(to, .arrival).first else { return nil }
        let half = RouteSchedule.tunnelHalfSeconds
        let remaining = Num.clamp(secondsRemaining, 0, RouteSchedule.tunnelSeconds)
        let leaving = remaining > half
        let clip = leaving ? departure : arrival
        let left = leaving ? remaining - half : remaining
        let phase = max(0, half - left)
        return PlaybackMoment(
            locationID: leaving ? from : to, segment: clip, loopIndex: nil, loopCount: 0, phase: phase,
            frame: Self.frame(clip, phase), secondsRemaining: left,
            // Both halves meet in the dark, so that cut is invisible.
            next: leaving ? UpcomingClip(locationID: to, segment: arrival, startsIn: left, join: .seamless) : nil,
            weather: nil, lightBand: light(at: leaving ? from : to, position))
    }

    private func loopMoment(_ id: String, _ position: SchedulePosition, manual: Bool, landed: Date? = nil) -> PlaybackMoment? {
        let choice = rotation(id, position, manual: manual)
        let loops = choice.loops
        let cycleLength = loops.reduce(0) { $0 + $1.duration }
        guard cycleLength > 0 else { return nil }

        // Time relative to the anchor, negative before it.
        let time = manual ? landed.map { position.date.timeIntervalSince($0) + RouteSchedule.arrivalJoinSeconds }
                                   ?? position.date.timeIntervalSince1970 - Self.manualAnchor
                          : RouteSchedule.tunnelSeconds - position.secondsUntilTransition
        // The nudge absorbs Double rounding of dates; it is far below one frame.
        let nudge = 1e-5
        let cycle = Int(((time + nudge) / cycleLength).rounded(.down))
        var offset = time + nudge - Double(cycle) * cycleLength
        let seed = manual ? 0 : Int(position.transitionDate.timeIntervalSince1970.rounded())
        let order = playOrder(count: loops.count, cycle: cycle, locationID: id, visit: seed)
        var slot = 0
        while slot < order.count - 1, offset >= loops[order[slot]].duration {
            offset -= loops[order[slot]].duration
            slot += 1
        }
        let loop = loops[order[slot]]
        let phase = Num.clamp(offset - nudge, 0, loop.duration.nextDown)
        let left = loop.duration - phase

        var next: UpcomingClip?
        let untilTunnel = position.secondsUntilTransition - RouteSchedule.tunnelSeconds
        if !manual, untilTunnel >= 0, left >= untilTunnel - 1e-3, hasTunnel(from: id, to: position.nextLocationID),
           let departure = usable(id, .departure).first {
            next = UpcomingClip(locationID: id, segment: departure, startsIn: untilTunnel, join: Self.join(loop, departure))
        } else if manual || left < position.secondsUntilTransition {
            let following = slot + 1 < order.count ? order[slot + 1]
                : playOrder(count: loops.count, cycle: cycle + 1, locationID: id, visit: seed)[0]
            next = UpcomingClip(locationID: id, segment: loops[following], startsIn: left, join: Self.join(loop, loops[following]))
        }
        return PlaybackMoment(locationID: id, segment: loop, loopIndex: order[slot], loopCount: loops.count, phase: phase,
                              frame: Self.frame(loop, phase), secondsRemaining: left, next: next, weather: choice.weather,
                              lightBand: light(at: id, position))
    }

    private static func join(_ a: Segment, _ b: Segment) -> Join {
        a.id == b.id || (a.seam != nil && a.seam == b.seam) ? .seamless : .fade
    }

    private static func frame(_ segment: Segment, _ phase: Double) -> Int {
        segment.frames.frame(at: phase, rate: segment.frameRate) ?? max(0, segment.frameCount - 1)
    }

    // MARK: Selection

    /// Loops for this visit. Fixed for a whole visit so the set never changes in the middle of a loop; for a locked place it is
    /// reconsidered at each 144-minute boundary of the clock.
    private func rotation(_ id: String, _ position: SchedulePosition, manual: Bool) -> (loops: [Segment], weather: WeatherKind?) {
        let all = usable(id, .loop)
        guard !all.isEmpty else { return ([], nil) }
        let slot = manual ? position.slot : schedule.slot(of: id) ?? position.slot
        // A visit is dated by the day it ends on, which is constant even when it runs across midnight.
        let endDay = manual ? position.civilDate.dayNumber
            : position.civilDate.dayNumber + Int(((position.secondOfDay + position.secondsUntilTransition - 1) / 86_400).rounded(.down))
        let date = CivilDate(dayNumber: endDay)
        let band = lightBand(id, date: date, second: (Double(slot) + 0.5) * RouteSchedule.slotSeconds, position)

        var pool = all.filter { $0.lightBands.isEmpty || $0.lightBands.contains(band) }
        if pool.isEmpty {
            let fallback = library.manifest(id)?.fallbackSegmentID
            let declared = all.filter { $0.id == fallback }
            pool = declared.isEmpty ? all : declared
        }

        let shown = Set(pool.flatMap(\.weather))
        guard !shown.isEmpty else { return (pool, nil) }
        let weather: WeatherKind
        if let weatherLock, shown.contains(weatherLock) {
            weather = weatherLock
        } else {
            let options = catalog.location(id)?.weather ?? []
            // Draw over the full fixed list so installing another loop does not reshuffle unrelated choices.
            func weights(seasonal: Bool) -> [Double] {
                WeatherKind.allCases.map { kind in
                    guard shown.contains(kind) else { return 0 }
                    guard let option = options.first(where: { $0.kind == kind }) else { return 1 }
                    return seasonal && !(option.months?.contains(date.month) ?? true) ? 0 : option.weight
                }
            }
            var random = StableRandom("weather", installationSeed: installationSeed, locationID: id,
                                      key: endDay * RouteSchedule.slotCount + slot)
            var retry = random
            guard let pick = random.weightedIndex(weights(seasonal: true)) ?? retry.weightedIndex(weights(seasonal: false)) else {
                return (pool, nil)
            }
            weather = WeatherKind.allCases[pick]
        }
        return (pool.filter { $0.weather.isEmpty || $0.weather.contains(weather) }, weather)
    }

    private func light(at id: String, _ position: SchedulePosition) -> LightBand {
        lightBand(id, date: position.civilDate, second: position.secondOfDay, position)
    }

    private func lightBand(_ id: String, date: CivilDate, second: Double, _ position: SchedulePosition) -> LightBand {
        Daylight.lightBand(elevation: Daylight.solarElevation(
            date: date, secondOfDay: second, latitude: catalog.location(id)?.latitude ?? 0,
            daylightSavingOffset: position.daylightSavingOffset))
    }

    /// Permutation for one cycle, computed without walking earlier cycles.
    private func playOrder(count: Int, cycle: Int, locationID: String, visit: Int) -> [Int] {
        guard count > 1 else { return [0] }
        // With two loops the only order free of repeats is strict alternation.
        var order = shuffled(count, locationID, visit, cycle: count == 2 ? 0 : cycle)
        // Changing only the last two places keeps every cycle's first loop fixed, which is what its neighbour compares with.
        if count > 2, order[count - 1] == shuffled(count, locationID, visit, cycle: cycle + 1)[0] {
            order.swapAt(count - 1, count - 2)
        }
        return order
    }

    private func shuffled(_ count: Int, _ locationID: String, _ visit: Int, cycle: Int) -> [Int] {
        var hash = StableHash()
        hash.combine(UInt64(bitPattern: Int64(visit)))
        hash.combine(UInt64(bitPattern: Int64(cycle)))
        var random = StableRandom("loops", installationSeed: installationSeed, locationID: locationID,
                                  key: Int(Int64(bitPattern: hash.value)))
        var order = Array(0..<count)
        for i in stride(from: count - 1, to: 0, by: -1) { order.swapAt(i, random.int(below: i + 1)) }
        return order
    }
}
