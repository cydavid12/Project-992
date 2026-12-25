import Foundation

public enum Join: Hashable, Sendable {
    /// Matching frames: cut directly.
    case seamless
    /// Different picture states: dip through black briefly.
    case fade
    /// Two stretches of a route without the road between them: the clip before runs on under the new one for `ChapterCue.dissolve` seconds.
    case dissolve
}

/// What to queue after the current clip.
public struct UpcomingClip: Hashable, Sendable {
    public let locationID: String
    public let segment: Segment
    /// Real seconds from the moment that was asked about.
    public let startsIn: Double
    public let join: Join
    /// Media second it opens at. A loop that resumes after a branch starts part way in, and so may a chapter.
    public var phase = 0.0
}

/// A patch over the loop that is asked about. Its picture follows the loop's own frame number, never a clock.
public struct PatchCue: Hashable, Sendable {
    /// The same for one showing, also across the loop seam.
    public let key: UInt64
    public let segment: Segment
    /// Real seconds until its first frame, negative once it runs.
    public let startsIn: Double
}

/// A place inside a loop.
public struct LoopPoint: Hashable, Sendable {
    public let segment: Segment
    public let phase: Double
    public let secondsRemaining: Double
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
    /// Patches that run now or start before this loop clip gives way.
    public var patches: [PatchCue] = []
    /// During a branch: the loop as it would look without it, for a host that did not come in through the exit frame.
    public var loopInstead: LoopPoint?
    /// How this chapter or bridge lies in the plan. Nil for everything else.
    public var chapter: ChapterCue?

    /// The same instant with the loop running on in place of the branch. Nil outside a branch.
    public var withoutBranch: PlaybackMoment? {
        loopInstead.map {
            PlaybackMoment(locationID: locationID, segment: $0.segment, loopIndex: nil, loopCount: loopCount, phase: $0.phase,
                           frame: $0.segment.frames.frame(at: $0.phase, rate: $0.segment.frameRate) ?? 0,
                           secondsRemaining: $0.secondsRemaining, next: nil, weather: weather, lightBand: lightBand, chapter: chapter)
        }
    }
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
    /// Change it freely. Loops continue unseen when all branches take as long as what they replace; otherwise one fade may follow.
    public var events = EventPolicy()
    /// What was seen so far. Set it from the settings file and after every `EventMemory.observe`; a block only reads what was
    /// recorded before its own first event could start, so this never disturbs the events that are playing.
    public var memory = EventMemory()
    var cues: [Cue] = []
    private var failed: Set<ClipKey> = []

    struct BlockKey: Hashable, Sendable { let location: String, visit: Int, block: Int }
    /// Everything a block's plan depends on besides what this planner was made with.
    struct PlanKey: Hashable { let block: BlockKey, loops: [String], pool: [String], policy: EventPolicy, cues: [Cue], start: Double, zone: TimeZone, begins: Int; var row: Int? = nil }
    struct RowKey: Hashable { let location: String, clips: [String], start: Date?, end: Date, departs: Bool, seed: Int, anchor: ChapterAnchor? }
    /// The last few plans. They are pure results, so copies of a planner may share them.
    final class PlanCache: @unchecked Sendable {
        private let lock = NSLock()
        private var rows: [(key: RowKey, row: ChapterRow)] = []
        func row(_ key: RowKey, make: () -> ChapterRow) -> ChapterRow {
            lock.lock()
            defer { lock.unlock() }
            if let r = rows.first(where: { $0.key == key }) { return r.row }
            let made = make()
            rows = rows.suffix(3) + [(key, made)]
            return made
        }
        private var entries: [(key: PlanKey, block: EventBlock, plan: [PlacedEvent])] = []
        func value(_ key: PlanKey, make: () -> (EventBlock, [PlacedEvent])) -> (EventBlock, [PlacedEvent]) {
            lock.lock()
            defer { lock.unlock() }
            if let e = entries.first(where: { $0.key == key }) { return (e.block, e.plan) }
            let made = make()
            entries = entries.suffix(3) + [(key, made.0, made.1)]
            return made
        }
    }
    let cache = PlanCache()
    struct Cue: Hashable, Sendable { let key: BlockKey, segment: String, frame: Int }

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

    func usable(_ locationID: String, _ kind: SegmentKind) -> [Segment] {
        library.manifest(locationID)?.segments.filter {
            $0.kind == kind && $0.isPlayable && !failed.contains(ClipKey(location: locationID, segment: $0.id))
        } ?? []
    }

    /// Pass to `RouteSchedule.position` and `RouteController.playable`. Empty: leave the desktop visible.
    public var playableLocationIDs: Set<String> { Set(library.order.filter { !usable($0, .loop).isEmpty || plays(chaptersOf: $0) }) }

    /// True when both tunnel halves exist. Otherwise change place with a short fade.
    public func hasTunnel(from: String, to: String) -> Bool {
        !usable(from, .departure).isEmpty && !usable(to, .arrival).isEmpty
    }

    // MARK: Moments

    /// Clip and phase for the clock's own place, including its outgoing tunnel. Nil when nothing can be played.
    /// - Parameter anchor: chapter on screen when the plan had to change; ignored at another place or in a later visit.
    public func moment(at position: SchedulePosition, anchor: ChapterAnchor? = nil) -> PlaybackMoment? {
        let until = position.secondsUntilTransition
        if until <= RouteSchedule.tunnelSeconds,
           let clip = transit(from: position.locationID, to: position.nextLocationID, secondsRemaining: until, position: position) {
            return clip
        }
        if plays(chaptersOf: position.locationID) { return chapterMoment(position.locationID, position, manual: !until.isFinite, anchor: anchor) }
        return loopMoment(position.locationID, position, manual: !until.isFinite)
    }

    /// Clip and phase for a place locked by hand. It never leaves by itself.
    /// - Parameters:
    ///   - landed: when its arrival clip ended. The loops then carry on from the frame the arrival ends on. Nil after a launch.
    ///   - visit: any number that stays the same while the place is locked, so that every stay has its own events.
    public func moment(manual locationID: String, at position: SchedulePosition, landed: Date? = nil, visit: Int = 0,
                       anchor: ChapterAnchor? = nil) -> PlaybackMoment? {
        if plays(chaptersOf: locationID) { return chapterMoment(locationID, position, manual: true, landed: landed, visit: visit, anchor: anchor) }
        return loopMoment(locationID, position, manual: true, landed: landed, visit: visit)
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

    /// Asks for a stronger acceleration at the next exit a spirited clip offers, within about three minutes.
    /// False when this place has none that suits the hour, light and weather, or when the loops could not end on time afterwards.
    public mutating func cueSpirited(at position: SchedulePosition, manual id: String? = nil, landed: Date? = nil, visit: Int = 0,
                                   anchor: ChapterAnchor? = nil) -> Bool {
        if id == nil, position.secondsUntilTransition <= RouteSchedule.tunnelSeconds { return false }
        let place = id ?? position.locationID, manual = id != nil || !position.secondsUntilTransition.isFinite
        guard let t = plays(chaptersOf: place) ? chapterTrack(place, position, manual: manual, landed: landed, visit: visit, anchor: anchor)?.track
                : track(place, position, manual: manual, landed: landed, visit: visit), let block = t.block else { return false }
        let now = Int(t.frame)
        let choices = block.pool.filter { $0.event?.kind == .spirited }.compactMap { s in
            block.plan(t.plan, cue: s.id, now: now).map { (id: s.id, start: $0.first { $0.start > now }?.start ?? .max) }
        }
        guard let best = choices.min(by: { $0.start < $1.start }) else { return false }
        cues = cues.suffix(8) + [Cue(key: t.key, segment: best.id, frame: now)]
        return true
    }

    /// Where the clock stands in the endless row of loops, and the events around it.
    struct Track {
        let loops: [Segment], weather: WeatherKind?, cycleLength: Double
        /// Seconds from the anchor.
        let time: Double
        let key: BlockKey
        let blockLength: Double
        /// Nil without events.
        let block: EventBlock?
        let plan: [PlacedEvent]
        /// Position in the block, in frames.
        let frame: Double
    }

    private func track(_ id: String, _ position: SchedulePosition, manual: Bool, landed: Date?, visit: Int) -> Track? {
        let choice = rotation(id, position, manual: manual)
        let loops = choice.loops
        let cycleLength = loops.reduce(0) { $0 + $1.duration }
        guard cycleLength > 0 else { return nil }

        // Time relative to the anchor, negative before it.
        let time = manual ? landed.map { position.date.timeIntervalSince($0) + RouteSchedule.arrivalJoinSeconds }
                                   ?? position.date.timeIntervalSince1970 - Self.manualAnchor
                          : RouteSchedule.tunnelSeconds - position.secondsUntilTransition
        let seed = manual ? visit : Int(position.transitionDate.timeIntervalSince1970.rounded())
        let cycles = max(1, Int((RouteSchedule.slotSeconds / cycleLength - 1e-9).rounded(.up)))
        let blockLength = Double(cycles) * cycleLength
        let number = Int(((time + Self.nudge) / blockLength).rounded(.down))
        let key = BlockKey(location: id, visit: seed, block: number)
        let rate = loops[0].frameRate
        let into = (time + Self.nudge - Double(number) * blockLength) * rate.value

        // The earliest instant an event of this block can start.
        let opens = Date(timeIntervalSince1970: (position.date.timeIntervalSince1970 + Double(number) * blockLength - time
            + max(0, blockLength - RouteSchedule.slotSeconds) + RouteSchedule.arrivalJoinSeconds).rounded())
        let pool = eventPool(id, loops: loops, band: choice.band, weather: choice.weather, opens: opens)
        guard !pool.isEmpty, loops.allSatisfy({ $0.frameRate == rate }) else {
            return Track(loops: loops, weather: choice.weather, cycleLength: cycleLength, time: time, key: key, blockLength: blockLength,
                         block: nil, plan: [], frame: into)
        }

        // Whole seconds, so the same event is judged by the same minute on every call.
        let blockStart = (position.date.timeIntervalSince1970 + Double(number) * blockLength - time).rounded(), zone = position.timeZone
        // On a night when the clocks change, a visit is not a whole slot and begins part way into a block. Nothing is placed
        // before that point, so the arrival still joins an undisturbed loop.
        let begins = manual ? 0 : max(0, Int((into - position.date.timeIntervalSince(position.slotStartDate) * rate.value).rounded()))
        let southern = WorldClock.isSouthern(latitude: catalog.location(id)?.latitude ?? 0), rareChance = EventSpec.briefRareChance[id]
        func clock(_ block: Int, _ seconds: Double) -> EventBlock.Clock {
            // Dated by the zone's own rules, so a clock change inside a block never moves what was planned.
            let civil = RouteSchedule.civil(Date(timeIntervalSince1970: blockStart + (Double(block - number) * blockLength + seconds).rounded()), zone)
            return .init(date: civil.date, hour: civil.second / 3600, southern: southern)
        }
        func random(_ name: String, _ block: Int, _ salt: Int) -> StableRandom {
            var hash = StableHash()
            for v in [seed, block, salt] { hash.combine(UInt64(bitPattern: Int64(v))) }
            return StableRandom(name, installationSeed: installationSeed, locationID: id, key: Int(Int64(bitPattern: hash.value)))
        }
        func opener(_ block: Int) -> String? {
            EventBlock.opener(pool, loops: loops, at: { clock(block, $0) }, events, random("opener", block, 0), rareChance: rareChance)
        }
        let planKey = PlanKey(block: key, loops: loops.map(\.id), pool: pool.map(\.id), policy: events, cues: cues.filter { $0.key == key },
                              start: blockStart, zone: zone, begins: begins)
        let (block, plan) = cache.value(planKey) {
            let order = (0...cycles).flatMap { playOrder(count: loops.count, cycle: number * cycles + $0, locationID: id, visit: seed) }
            let block = EventBlock(rate: rate.value, loops: loops, passes: order,
                               length: loops.reduce(0) { $0 + $1.frameCount } * cycles, pool: pool, policy: events,
                               clock: { clock(number, Double($0) / rate.value) }, random: { random($0, number, $1) },
                               opener: opener(number), nextOpener: opener(number + 1), rareChance: rareChance, begins: begins)
            var plan = block.plan()
            for cue in cues where cue.key == key { plan = block.plan(plan, cue: cue.segment, now: cue.frame) ?? plan }
            return (block, plan)
        }
        return Track(loops: loops, weather: choice.weather, cycleLength: cycleLength, time: time, key: key, blockLength: blockLength,
                     block: block, plan: plan, frame: into)
    }

    /// Installed events that suit this visit.
    func eventPool(_ id: String, loops: [Segment], band: LightBand, weather: WeatherKind?, opens: Date) -> [Segment] {
        let installed = usable(id, .event)
        let secret = installed.first { $0.event?.secret ?? false }?.id
        return installed.filter { s in
            guard let e = s.event, let loop = loops.first(where: { $0.id == e.loop }), e.problem(s, loop: loop) == nil,
                  s.lightBands.isEmpty || s.lightBands.contains(band) else { return false }
            if let need = e.requires, !memory.holds(need, for: id, before: opens, hours: e.requiresWithin ?? EventMemory.chainHours) { return false }
            if e.secret, s.id != secret || memory.rests(s.id, at: id, before: opens) { return false }
            // The chapter's own weather counts where the visit has none.
            let sky = weather ?? (loop.weather.count == 1 ? loop.weather[0] : nil)
            if e.kind == .spirited, let w = sky, ![.clear, .overcast, .brokenCloud, .dust].contains(w) { return false }
            return s.weather.isEmpty || sky.map(s.weather.contains) ?? false
        }
    }

    /// Absorbs Double rounding of dates; it is far below one frame.
    static let nudge = 1e-5

    private func loopMoment(_ id: String, _ position: SchedulePosition, manual: Bool, landed: Date? = nil, visit: Int = 0) -> PlaybackMoment? {
        guard let t = track(id, position, manual: manual, landed: landed, visit: visit) else { return nil }
        let loops = t.loops, cycleLength = t.cycleLength, rate = loops[0].frameRate.value
        let nudge = Self.nudge
        let branches = t.plan.filter { $0.spec.form == .branch }
        let running = branches.first { Double($0.start) <= t.frame && t.frame < Double($0.end) }
        // Seconds by which finished branches moved the loops.
        let shift = Double(branches.filter { Double($0.end) <= t.frame }.reduce(0) { $0 + $1.shift }) / rate
        let time = t.time - shift

        let cycle = Int(((time + nudge) / cycleLength).rounded(.down))
        var offset = time + nudge - Double(cycle) * cycleLength
        let order = playOrder(count: loops.count, cycle: cycle, locationID: id, visit: t.key.visit)
        var slot = 0
        while slot < order.count - 1, offset >= loops[order[slot]].duration {
            offset -= loops[order[slot]].duration
            slot += 1
        }
        let loop = loops[order[slot]]
        let phase = Num.clamp(offset - nudge, 0, loop.duration.nextDown)
        let left = loop.duration - phase

        if let running {
            let into = max(0, (t.frame - Double(running.start)) / rate - nudge)
            let remaining = Double(running.end - running.start) / rate - into
            // A branch that ends on the seam hands over to whatever loop comes next.
            let resumed = running.spec.rejoinFrame! > 0 ? loops.first { $0.id == running.spec.loop }!
                : loops[slot + 1 < order.count ? order[slot + 1] : playOrder(count: loops.count, cycle: cycle + 1, locationID: id, visit: t.key.visit)[0]]
            return PlaybackMoment(
                locationID: id, segment: running.segment, loopIndex: nil, loopCount: loops.count, phase: into,
                frame: Self.frame(running.segment, into), secondsRemaining: remaining,
                next: UpcomingClip(locationID: id, segment: resumed, startsIn: remaining, join: .seamless,
                                   phase: Double(running.spec.rejoinFrame!) / rate),
                weather: t.weather, lightBand: light(at: id, position),
                loopInstead: LoopPoint(segment: loop, phase: phase, secondsRemaining: min(left, remaining)))
        }

        let coming = branches.first { Double($0.start) > t.frame }
        let untilExit = coming.map { (Double($0.start) - t.frame) / rate + nudge } ?? .infinity
        var next: UpcomingClip?
        let untilTunnel = position.secondsUntilTransition - RouteSchedule.tunnelSeconds
        if let coming, left >= untilExit - 1e-3 {
            next = UpcomingClip(locationID: id, segment: coming.segment, startsIn: untilExit,
                                join: coming.spec.exitFrame! > 0 || loop.id == coming.spec.loop ? .seamless
                                    : Self.join(loop, loops.first { $0.id == coming.spec.loop }!))
        } else if !manual, untilTunnel >= 0, left >= untilTunnel - 1e-3, hasTunnel(from: id, to: position.nextLocationID),
           let departure = usable(id, .departure).first {
            next = UpcomingClip(locationID: id, segment: departure, startsIn: untilTunnel, join: Self.join(loop, departure))
        } else if manual || left < position.secondsUntilTransition {
            let following = slot + 1 < order.count ? order[slot + 1]
                : playOrder(count: loops.count, cycle: cycle + 1, locationID: id, visit: t.key.visit)[0]
            next = UpcomingClip(locationID: id, segment: loops[following], startsIn: left, join: Self.join(loop, loops[following]))
        }
        var moment = PlaybackMoment(locationID: id, segment: loop, loopIndex: order[slot], loopCount: loops.count, phase: phase,
                                    frame: Self.frame(loop, phase), secondsRemaining: min(left, untilExit), next: next, weather: t.weather,
                                    lightBand: light(at: id, position))
        let horizon = t.frame + moment.secondsRemaining * rate
        moment.patches = t.plan.filter { $0.spec.form == .patch && Double($0.end) > t.frame && Double($0.start) < horizon }.map { p in
            var hash = StableHash()
            for v in [t.key.visit, t.key.block, p.start] { hash.combine(UInt64(bitPattern: Int64(v))) }
            hash.combine(id)
            return PatchCue(key: hash.value, segment: p.segment, startsIn: (Double(p.start) - t.frame) / rate + nudge)
        }
        return moment
    }

    private static func join(_ a: Segment, _ b: Segment) -> Join {
        a.id == b.id || (a.seam != nil && a.seam == b.seam) ? .seamless : .fade
    }

    static func frame(_ segment: Segment, _ phase: Double) -> Int {
        segment.frames.frame(at: phase, rate: segment.frameRate) ?? max(0, segment.frameCount - 1)
    }

    // MARK: Selection

    /// Loops for this visit. Fixed for a whole visit so the set never changes in the middle of a loop; for a locked place it is
    /// reconsidered at each 144-minute boundary of the clock.
    func rotation(_ id: String, _ position: SchedulePosition, manual: Bool, kind: SegmentKind = .loop) -> (loops: [Segment], weather: WeatherKind?, band: LightBand) {
        let all = usable(id, kind)
        guard !all.isEmpty else { return ([], nil, .day) }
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

        // A loop made for this sky or date comes before the general ones; one whose gate is shut waits while others can play.
        let southern = WorldClock.isSouthern(latitude: catalog.location(id)?.latitude ?? 0)
        let hour = Num.floorMod((Double(slot) + 0.5) * RouteSchedule.slotSeconds, 86_400) / 3600
        func passes(_ s: Segment) -> Bool {
            s.gate?.allows(date: date, hour: hour, southern: southern, calendar: events.calendar, birthday: events.birthday) ?? true
        }
        let special = pool.filter { !($0.gate?.isOpen ?? true) && passes($0) }, general = pool.filter { $0.gate?.isOpen ?? true }
        if !special.isEmpty { pool = special } else if !general.isEmpty { pool = general }

        let shown = Set(pool.flatMap(\.weather))
        guard !shown.isEmpty else { return (pool, nil, band) }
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
                return (pool, nil, band)
            }
            weather = WeatherKind.allCases[pick]
        }
        return (pool.filter { $0.weather.isEmpty || $0.weather.contains(weather) }, weather, band)
    }

    func light(at id: String, _ position: SchedulePosition) -> LightBand {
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
