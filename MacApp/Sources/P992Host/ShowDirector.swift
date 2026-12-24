import Foundation
import P992Core

/// One clip on the shared timeline together with everything the player and the menu need to know about it.
public struct ShowClip: Sendable, Equatable {
    public enum Entry: Sendable, Equatable {
        /// Nothing sensible is on screen: rise from the ordinary desktop.
        case appear
        /// The first frame continues the previous picture.
        case cut
        /// A different picture: blend from the last frame shown.
        case crossfade
    }
    public internal(set) var clip: PlaybackTimeline.Clip
    public let locationID: String
    public let segment: Segment
    public let entry: Entry
    public let weather: WeatherKind?

    /// 0 in the open, 1 enclosed, for tunnel acoustics. The portal is `openRoadSeconds` from the outer end of each half.
    public func enclosure(atMedia media: Double) -> Double {
        switch segment.kind {
        case .loop: return 0
        case .departure: return media >= RouteSchedule.openRoadSeconds ? 1 : 0
        case .arrival: return media < RouteSchedule.tunnelHalfSeconds - RouteSchedule.openRoadSeconds ? 1 : 0
        }
    }
}

public struct ShowState: Sendable {
    /// Clips that must be open now: the visible one first, then any that start within the preload time.
    public var clips: [ShowClip] = []
    /// Media second of the visible clip.
    public var media = 0.0
    public var running = false
    /// Place that was asked for and is not on screen yet.
    public var pendingLocationID: String?
    public var now: ShowClip? { clips.first }
}

/// Turns the clock, the installed packs and the menu's requests into one gapless list of clips. No playback framework is
/// used here, so the shipping logic is tested off the Mac. The Mac side only opens files, starts them and draws them.
///
/// All positions are timeline seconds. They stop during a pause; afterwards the next join returns to the clock.
public struct ShowDirector: Sendable {
    /// Largest difference from the plan that a join hides without a crossfade.
    static let tolerance = 0.25
    /// Notice given to the player before an unplanned change, so its file is open in time.
    static let notice = 1.0
    /// A manual change waits this long for the end of the loop, where the departure continues the picture.
    static let patience = 15.0

    public var preloadLead = 10.0
    public private(set) var planner: PlaybackPlanner
    public private(set) var route: RouteController
    private let schedule = RouteSchedule()
    private var monitor = ClockMonitor()
    private var timeline = PlaybackTimeline()
    private var shows: [ShowClip] = []
    /// A manual change through both tunnel halves. `landing` is where the arrival ends.
    private var journey: (from: String, to: String, landing: Double)?
    /// Timeline second that corresponds to `arrivalJoinSeconds` of a locked place's loops.
    private var landed: Double?
    private var stale = false
    private var blank = true

    public init(library: PackLibrary, installationSeed: UInt64, mode: RouteMode = .automatic, weatherLock: WeatherKind? = nil) {
        planner = PlaybackPlanner(library: library, installationSeed: installationSeed, weatherLock: weatherLock)
        route = RouteController(schedule: schedule, mode: mode, playable: planner.playableLocationIDs)
    }

    // MARK: Requests

    public mutating func requestNext() { route.requestNext() }
    public mutating func requestPrevious() { route.requestPrevious() }
    public mutating func request(locationID: String) { route.request(locationID: locationID) }
    public mutating func followClock() { route.restoreAutomatic() }

    /// Applies from the next join on.
    public mutating func lockWeather(_ kind: WeatherKind?) {
        guard planner.weatherLock != kind else { return }
        planner.weatherLock = kind
        if let first = shows.first { keepOnly(first) }
    }

    /// New packs were installed. The visible clip stays when its file is unchanged.
    public mutating func replaceLibrary(_ library: PackLibrary) {
        planner = PlaybackPlanner(library: library, installationSeed: planner.installationSeed, weatherLock: planner.weatherLock)
        route.playable = planner.playableLocationIDs
        if let first = shows.first {
            if library.manifest(first.locationID)?.segment(first.segment.id) == first.segment { keepOnly(first) } else { clear() }
        }
    }

    /// The file could not be opened or decoded. It leaves the rotation and something else takes its place.
    public mutating func fail(serial: Int) {
        guard let i = shows.firstIndex(where: { $0.clip.serial == serial }) else { return }
        planner.markFailed(locationID: shows[i].locationID, segmentID: shows[i].segment.id)
        route.playable = planner.playableLocationIDs
        if i == 0 { clear() } else { keepOnly(shows[0], upTo: shows[i - 1].clip.serial) }
    }

    /// Nothing is visible any more, for example after sleep: come back at the right place from the desktop.
    public mutating func restart() { stale = true; blank = true }

    public func hostTime(ofStart clip: ShowClip) -> Double? { timeline.host(forTime: clip.clip.start) }

    // MARK: Tick

    /// Call several times a second, also while paused.
    /// - Parameters:
    ///   - uptime: seconds from a clock that keeps running during sleep.
    ///   - host: seconds from the clock that drives the display and the players.
    ///   - active: false while paused, covered or asleep. The picture then holds an exact frame.
    public mutating func tick(wall: Date, zone: TimeZone, uptime: Double, host: Double, active: Bool) -> ShowState {
        let playable = planner.playableLocationIDs
        route.playable = playable
        let position = schedule.position(at: wall, timeZone: zone, playable: playable)
        if case .fadeToCurrent = monitor.observe(wall: wall, uptime: uptime, position: position) { stale = true }
        guard !playable.isEmpty else {
            clear(); blank = true; timeline.pause(atHost: host)
            return ShowState()
        }

        let resuming = active && !timeline.isRunning
        if resuming { timeline.start(atHost: host) } else if !active { timeline.pause(atHost: host) }
        let t = timeline.time(atHost: host)
        let now = Moment(wall: wall, zone: zone, time: t)

        if active, stale {
            route.resynchronize()
            clear()
            stale = false
        } else if resuming, let first = shows.first, let due = planned(at: t, now)?.moment, due.locationID != first.locationID {
            clear()                                          // the clock moved on to another place during the pause
        }

        if active { travel(position, t) }
        fill(now)

        while shows.count > 1, shows[0].clip.end <= t { shows.removeFirst() }
        timeline.retireClips(before: min(t, shows[0].clip.start))
        if let j = journey, t >= j.landing {
            landed = route.mode == .automatic ? nil : j.landing
            journey = nil
        }

        var state = ShowState(clips: shows, media: timeline.mediaTime(at: t, in: shows[0].clip), running: timeline.isRunning)
        let target: String?
        switch route.pendingTarget {
        case .manual(let id)?: target = id
        case .automatic?: target = position.locationID
        case nil: target = journey?.to
        }
        state.pendingLocationID = target == shows[0].locationID ? nil : target
        return state
    }

    // MARK: Planning

    private struct Moment { let wall: Date, zone: TimeZone, time: Double }

    /// What should be on screen at a timeline second.
    private func planned(at time: Double, _ now: Moment) -> (moment: PlaybackMoment, position: SchedulePosition)? {
        let date = now.wall.addingTimeInterval(time - now.time)
        let position = schedule.position(at: date, timeZone: now.zone, playable: planner.playableLocationIDs)
        if let j = journey, time < j.landing,
           let m = planner.transit(from: j.from, to: j.to, secondsRemaining: j.landing - time, position: position) {
            return (m, position)
        }
        if case .manual(let id) = route.mode {
            let anchor = (journey?.landing ?? landed).map { date.addingTimeInterval($0 - time) }
            return planner.moment(manual: id, at: position, landed: anchor).map { ($0, position) }
        }
        return planner.moment(at: position).map { ($0, position) }
    }

    private mutating func travel(_ position: SchedulePosition, _ t: Double) {
        guard let first = shows.first else {
            _ = route.update(position: position, monotonic: t, safeToJoin: true, transitSeconds: 0)
            return
        }
        var target = position.locationID
        if case .manual(let id)? = route.pendingTarget { target = id }
        let tunnel = planner.hasTunnel(from: first.locationID, to: target)
        let end = first.clip.end
        let waits = tunnel && first.segment.kind == .loop && end - t <= Self.patience
        let cut = waits ? end : min(end, t + Self.notice)
        let landing = tunnel ? cut + RouteSchedule.tunnelSeconds : cut

        let before = route.mode
        let commands = route.update(position: position, monotonic: t, safeToJoin: true, transitSeconds: landing - t)
        if commands.contains(where: { if case .enterNeutralTunnel = $0 { return true } else { return false } }) {
            journey = tunnel ? (first.locationID, target, landing) : nil
            landed = tunnel || route.mode == .automatic ? nil : landing
            timeline.cut(serial: first.clip.serial, at: cut)
            shows = [first]
            if let c = timeline.clips.first(where: { $0.serial == first.clip.serial }) { shows[0].clip = c }
        } else if route.mode != before {
            // Same place, other rule for what follows. Keep counting from the loop that is running.
            landed = route.mode != .automatic && first.segment.kind == .loop
                ? first.clip.start - first.clip.mediaStart + RouteSchedule.arrivalJoinSeconds : nil
            keepOnly(first)
        }
    }

    private mutating func fill(_ now: Moment) {
        if let last = shows.last, last.clip.end < now.time - 1 { clear() }
        if shows.isEmpty { append(at: now.time, after: nil, now) }
        // Tunnel halves and shortened clips can be brief, so more than one successor may be due.
        while let last = shows.last, shows.count < 4, last.clip.end - now.time <= preloadLead {
            let count = shows.count
            append(at: last.clip.end, after: last, now)
            if shows.count == count { break }
        }
    }

    private mutating func append(at time: Double, after previous: ShowClip?, _ now: Moment) {
        // Asking slightly late lands on the new clip even when the timeline is a little ahead of the plan.
        let slack = Self.tolerance
        guard let (m, position) = planned(at: time + slack, now) else { return }
        let frame = 1 / m.segment.frameRate.value
        var start = max(0, ((m.phase - slack) / frame + 1e-3).rounded(.down) * frame)
        var entry = previous != nil ? ShowClip.Entry.crossfade : blank ? .appear : .crossfade
        if let previous {
            let whole = previous.clip.mediaEnd >= previous.segment.duration - 1e-6
            let same = previous.locationID == m.locationID
            let seams = previous.segment.seam != nil && previous.segment.seam == m.segment.seam
            let join = previous.segment.kind == .arrival
                ? RouteSchedule.arrivalJoinSeconds.truncatingRemainder(dividingBy: m.segment.duration) : 0
            if whole, abs(start - join) <= slack {
                start = join
                switch (previous.segment.kind, m.segment.kind) {
                case (.departure, .arrival): entry = .cut                       // both ends are dark
                case (.arrival, .loop): entry = same && seams ? .cut : .crossfade
                case (.loop, .loop), (.loop, .departure):
                    entry = same && (seams || previous.segment.id == m.segment.id) ? .cut : .crossfade
                default: break
                }
            }
        }
        var end = m.segment.duration
        if m.segment.kind == .loop, route.mode == .automatic, journey.map({ time >= $0.landing }) ?? true {
            // Leave in time for the departure, or for the boundary itself when there is no tunnel.
            let tunnel = planner.hasTunnel(from: m.locationID, to: position.nextLocationID)
            let limit = start + slack + position.secondsUntilTransition - (tunnel ? RouteSchedule.tunnelSeconds : 0)
            if limit < end - slack { end = max(start + slack, (limit / frame).rounded() * frame) }
        }
        guard let clip = timeline.append(segmentID: m.segment.id, mediaStart: start, mediaEnd: end, frameDuration: frame,
                                         startingAt: time) else { return }
        shows.append(ShowClip(clip: clip, locationID: m.locationID, segment: m.segment, entry: entry, weather: m.weather))
        blank = false
    }

    private mutating func keepOnly(_ first: ShowClip, upTo serial: Int? = nil) {
        let last = shows.firstIndex { $0.clip.serial == serial ?? first.clip.serial } ?? 0
        shows = Array(shows.prefix(last + 1))
        if let clip = shows.last?.clip { timeline.dropClips(after: clip) }
    }

    private mutating func clear() {
        timeline.reset()
        shows = []
        if journey != nil { landed = nil }
        journey = nil
    }
}

/// Weight of the new picture over the held one. The blend starts when the new clip's first picture exists, not when it was due.
public struct CrossFader: Sendable {
    public var seconds = 0.6
    private var serial: Int?
    private var began = -Double.infinity
    public init() {}

    public mutating func weight(for show: ShowClip, host: Double) -> Double {
        if serial != show.clip.serial {
            serial = show.clip.serial
            began = show.entry == .cut ? -.infinity : host
        }
        let x = Num.clamp01((host - began) / seconds)
        return x * x * (3 - 2 * x)
    }
}
