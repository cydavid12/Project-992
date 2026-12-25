import Foundation
import P992Core

/// One clip on the shared timeline together with everything the player and the menu need to know about it.
public struct ShowClip: Sendable, Equatable {
    public enum Entry: Sendable, Hashable {
        /// Nothing sensible is on screen: rise from the ordinary desktop.
        case appear
        /// The first frame continues the previous picture.
        case cut
        /// A different picture: blend from the last frame shown.
        case crossfade
        /// Another stretch of the route: a slow blend during which the clip before runs on underneath. Seconds.
        case dissolve(Double)
    }
    public internal(set) var clip: PlaybackTimeline.Clip
    public let locationID: String
    public let segment: Segment
    public let entry: Entry
    public let weather: WeatherKind?
    /// Patches of this stretch of loop that may be shown.
    var patches: [Overlay] = []

    struct Overlay: Sendable, Equatable {
        let key: UInt64
        let segment: Segment
        /// Loop frame of this clip on which the patch's first frame falls. Negative when it began before the seam.
        let origin: Int
    }

    /// Seconds over which the open air gives way to the tunnel's sound, centred on the portal.
    public static let portalFade = 1.6

    /// 0 in the open, 1 enclosed, for tunnel acoustics. The portal is `openRoadSeconds` from the outer end of each half; the
    /// change is a smooth crossfade around it, never a step, and both halves are fully enclosed where they meet.
    public func enclosure(atMedia media: Double) -> Double {
        let half = Self.portalFade / 2
        switch segment.kind {
        case .loop, .event, .chapter: return 0
        case .bridge:
            guard let inside = segment.bridge?.inside else { return 0 }
            let a = Double(inside.start) * clip.frameDuration, b = Double(inside.end) * clip.frameDuration
            return SoundDirector.smooth(a - half, a + half, media) * (1 - SoundDirector.smooth(b - half, b + half, media))
        case .departure: return SoundDirector.smooth(RouteSchedule.openRoadSeconds - half, RouteSchedule.openRoadSeconds + half, media)
        case .arrival:
            let portal = RouteSchedule.tunnelHalfSeconds - RouteSchedule.openRoadSeconds
            return 1 - SoundDirector.smooth(portal - half, portal + half, media)
        }
    }
}

/// A patch to open or to draw. Its frame is taken from the loop frame on screen, so the two can never drift apart.
public struct PatchShow: Sendable, Equatable {
    public let key: UInt64
    public let locationID: String
    public let segment: Segment
    /// For the player: the patch as a clip of its own on the shared timeline. Its serial is below zero.
    public let clip: PlaybackTimeline.Clip
    /// Patch frame that belongs to the visible loop frame. Nil before it begins.
    public let frame: Int?
}

public struct ShowState: Sendable {
    /// Clips that must be open now: the visible one first, then any that start within the preload time.
    public var clips: [ShowClip] = []
    /// Patches that run now or start within the preload time.
    public var patches: [PatchShow] = []
    /// Media second of the visible clip.
    public var media = 0.0
    public var running = false
    /// Place that was asked for and is not on screen yet.
    public var pendingLocationID: String?
    public var now: ShowClip? { clips.first }
    /// During a dissolve: the clip before, which runs on under the visible one, and its media second.
    public var leaving: ShowClip?
    public var leavingMedia = 0.0
    public init() {}
    init(clips: [ShowClip], media: Double, running: Bool) { self.clips = clips; self.media = media; self.running = running }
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
    /// The same for `enterTunnel`, whose moment matters more: at most this late, the car is inside when the interval ends.
    static let tunnelPatience = 6.0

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
    /// Stays the same during one stay at a locked place.
    private var visit = 0
    private var dropped: Set<UInt64> = []
    private var cueWanted = false
    private var cueUntil: Double?
    /// A tunnel on this place's own road was asked for; given up at this timeline second.
    private var tunnelUntil: Double?
    private var tunnelWanted = false
    /// Chapter around which the plan is laid after it had to change in the middle of a visit.
    private var anchor: ChapterAnchor?
    private var leaving: ShowClip?
    private var stale = false
    private var blank = true
    /// Something changed what follows the chapter on screen.
    private var replan = false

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
        replan = true
        if let first = shows.first { keepOnly(first) }
    }

    /// New packs were installed. The visible clip stays when its file is unchanged.
    public mutating func replaceLibrary(_ library: PackLibrary) {
        let events = planner.events, memory = planner.memory
        planner = PlaybackPlanner(library: library, installationSeed: planner.installationSeed, weatherLock: planner.weatherLock)
        planner.events = events; planner.memory = memory
        route.playable = planner.playableLocationIDs
        if let first = shows.first {
            // The film itself decides. Its place in the route may have gained a neighbour, which concerns only what follows.
            let same = library.manifest(first.locationID)?.segment(first.segment.id)
            if let same, same.media == first.segment.media, same.frameCount == first.segment.frameCount { keepOnly(first); replan = true } else { clear() }
        }
    }

    /// What the Mac and the person allow now. An event that is on screen finishes; one that is only queued is let go.
    public mutating func allow(_ policy: EventPolicy) {
        guard planner.events != policy else { return }
        planner.events = policy
        if let first = shows.first { keepOnly(first) }
    }

    /// What was seen so far, from the settings file and after each new sighting. It decides chains and secrets from the next
    /// drive on; what is queued or on screen is not touched.
    public mutating func remember(_ memory: EventMemory) { planner.memory = memory }

    /// Asks for a stronger acceleration at the next suitable exit. Forgotten when none comes within three minutes.
    public mutating func cueSpirited() { cueWanted = true }

    /// Drives through this place's own tunnel and out into the same place again, without changing the route. For the ambience
    /// timer. Nothing happens when the place has no tunnel clips or the clock's own tunnel is near.
    public mutating func enterTunnel() { tunnelWanted = true }

    /// Whether `enterTunnel` has something to show at the place on screen.
    public var hasOwnTunnel: Bool { shows.first.map { planner.hasTunnel(from: $0.locationID, to: $0.locationID) } ?? false }

    /// The patch cannot be shown in time. This showing is left out; the loop underneath is complete without it.
    public mutating func dropPatch(key: UInt64) { dropped.insert(key) }

    /// The file could not be opened or decoded. It leaves the rotation and something else takes its place.
    public mutating func fail(serial: Int) {
        guard let i = shows.firstIndex(where: { $0.clip.serial == serial }) else { return }
        dropped = []
        planner.markFailed(locationID: shows[i].locationID, segmentID: shows[i].segment.id)
        route.playable = planner.playableLocationIDs
        if i == 0 { clear() } else { keepOnly(shows[0], upTo: shows[i - 1].clip.serial); replan = true }
    }

    /// Nothing is visible any more, for example after sleep: come back at the right place from the desktop.
    public mutating func restart() { stale = true; blank = true }

    public func hostTime(ofStart clip: ShowClip) -> Double? { timeline.host(forTime: clip.clip.start) }
    public func hostTime(ofStart patch: PatchShow) -> Double? { timeline.host(forTime: patch.clip.start) }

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

        if replan { replan = false; settle(now) }
        if active { travel(position, t); cue(now) }
        fill(now)

        while shows.count > 1, shows[0].clip.end <= t { leaving = shows.removeFirst() }
        if case .dissolve(let seconds) = shows[0].entry, let l = leaving, t < shows[0].clip.start + seconds, l.clip.end >= shows[0].clip.start - 1e-6 {} else { leaving = nil }
        timeline.retireClips(before: min(t, shows[0].clip.start))
        if let j = journey, t >= j.landing {
            landed = route.mode == .automatic ? nil : j.landing
            visit = Int(wall.timeIntervalSince1970)
            journey = nil
        }

        var state = ShowState(clips: shows, media: timeline.mediaTime(at: t, in: shows[0].clip), running: timeline.isRunning)
        state.patches = patches(media: state.media, t)
        if let l = leaving {
            state.leaving = l
            state.leavingMedia = min(l.clip.mediaStart + t - l.clip.start, l.segment.duration - l.clip.frameDuration)
        }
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

    /// Fixes the chapter on screen in time, so that the changed plan goes on from it.
    private mutating func settle(_ now: Moment) {
        guard let first = shows.first, first.segment.kind == .chapter, journey == nil else { return }
        func date(_ t: Double) -> Date { now.wall.addingTimeInterval(t - now.time) }
        anchor = ChapterAnchor(locationID: first.locationID, segmentID: first.segment.id, origin: date(first.clip.start - first.clip.mediaStart), since: now.wall)
    }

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
            let landing = (journey?.landing ?? landed).map { date.addingTimeInterval($0 - time) }
            return planner.moment(manual: id, at: position, landed: landing, visit: visit, anchor: anchor).map { ($0, position) }
        }
        return planner.moment(at: position, anchor: anchor).map { ($0, position) }
    }

    private mutating func travel(_ position: SchedulePosition, _ t: Double) {
        guard let first = shows.first else {
            _ = route.update(position: position, monotonic: t, safeToJoin: true, transitSeconds: 0)
            return
        }
        if passThrough(position, first, t) { return }
        // Inside its own tunnel a change of place waits for the far end.
        let passing = journey.map { $0.from == $0.to } ?? false
        var target = position.locationID
        if case .manual(let id)? = route.pendingTarget { target = id }
        let tunnel = planner.hasTunnel(from: first.locationID, to: target)
        let end = first.clip.end
        let cut = tunnel ? departure(of: first, t) : min(end, t + Self.notice)
        let landing = tunnel ? cut + RouteSchedule.tunnelSeconds : cut

        let before = route.mode
        let commands = route.update(position: position, monotonic: t, safeToJoin: !passing, transitSeconds: landing - t)
        if commands.contains(where: { if case .enterNeutralTunnel = $0 { return true } else { return false } }) {
            journey = tunnel ? (first.locationID, target, landing) : nil
            anchor = nil
            landed = tunnel || route.mode == .automatic ? nil : landing
            timeline.cut(serial: first.clip.serial, at: cut)
            shows = [first]
            if let c = timeline.clips.first(where: { $0.serial == first.clip.serial }) { shows[0].clip = c }
        } else if route.mode != before {
            // Same place, other rule for what follows. Keep counting from the loop that is running.
            landed = route.mode != .automatic && first.segment.kind == .loop
                ? first.clip.start - first.clip.mediaStart + RouteSchedule.arrivalJoinSeconds : nil
            replan = true                                                               // and the same for a chapter, at the next tick
            keepOnly(first)
        }
    }

    /// Second at which a departure can follow the clip on screen: its seam when that is near, else after a short notice.
    private func departure(of first: ShowClip, _ t: Double, patience: Double = ShowDirector.patience) -> Double {
        let joins = first.segment.kind == .loop || first.segment.chapter?.joinsDeparture ?? false
        let seam = joins && first.clip.mediaEnd >= first.segment.duration - 1e-6
        return seam && first.clip.end - t <= patience ? first.clip.end : min(first.clip.end, t + Self.notice)
    }

    private mutating func passThrough(_ position: SchedulePosition, _ first: ShowClip, _ t: Double) -> Bool {
        if tunnelWanted { tunnelWanted = false; tunnelUntil = t + 60 }
        guard let until = tunnelUntil else { return false }
        let near = route.mode == .automatic && position.secondsUntilTransition < 90
        guard t < until, !near, journey == nil, route.pendingTarget == nil, hasOwnTunnel else { tunnelUntil = nil; return false }
        guard first.segment.kind.isRoad else { return false }                       // an event finishes first
        tunnelUntil = nil
        let cut = departure(of: first, t, patience: Self.tunnelPatience)
        journey = (first.locationID, first.locationID, cut + RouteSchedule.tunnelSeconds)
        landed = nil
        anchor = nil
        timeline.cut(serial: first.clip.serial, at: cut)
        shows = [first]
        if let c = timeline.clips.first(where: { $0.serial == first.clip.serial }) { shows[0].clip = c }
        return true
    }

    /// Handles a wish for acceleration as soon as the car is on an ordinary stretch of loop.
    private mutating func cue(_ now: Moment) {
        if cueWanted { cueWanted = false; cueUntil = now.time + 180 }
        guard let until = cueUntil else { return }
        guard now.time < until else { cueUntil = nil; return }
        guard journey == nil, let first = shows.first, first.segment.kind.isRoad, first.clip.end - now.time > Self.notice else { return }
        let position = schedule.position(at: now.wall, timeZone: now.zone, playable: planner.playableLocationIDs)
        var manual: String?, landing: Date?
        if case .manual(let id) = route.mode { manual = id; landing = landed.map { now.wall.addingTimeInterval($0 - now.time) } }
        guard planner.cueSpirited(at: position, manual: manual, landed: landing, visit: visit, anchor: anchor) else { return }
        cueUntil = nil
        keepOnly(first)
        // The clip on screen may now have to end at an earlier exit.
        guard let m = planned(at: now.time + Self.tolerance, now)?.moment, m.segment.id == first.segment.id else { return }
        timeline.cut(serial: first.clip.serial, at: now.time + Self.tolerance + m.secondsRemaining)
        if let c = timeline.clips.first(where: { $0.serial == first.clip.serial }) { shows[0].clip = c }
    }

    private mutating func patches(media: Double, _ t: Double) -> [PatchShow] {
        var out: [PatchShow] = []
        for (i, show) in shows.enumerated() where show.segment.kind.isRoad {
            let d = show.clip.frameDuration
            for p in show.patches where !dropped.contains(p.key) && !out.contains(where: { $0.key == p.key }) {
                let begin = show.clip.start - show.clip.mediaStart + Double(p.origin) * d
                let frame = i == 0 ? Int(media / d + 1e-6) - p.origin : -1
                guard frame < p.segment.frameCount, begin - t <= preloadLead, let clip = PlaybackTimeline.Clip(
                    patch: Int(p.key >> 2), segmentID: p.segment.id, start: begin, frames: p.segment.frameCount, frameDuration: d) else { continue }
                out.append(PatchShow(key: p.key, locationID: show.locationID, segment: p.segment, clip: clip, frame: frame >= 0 ? frame : nil))
            }
        }
        if dropped.count > 64 { dropped = [] }
        return out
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
        guard let (asked, position) = planned(at: time + slack, now) else { return }
        var m = asked
        if let e = m.segment.event, let loop = m.withoutBranch {
            // A branch is only ever entered through its exit frame. Coming from anywhere else, the loop runs on without it.
            let enters = previous.map { p in
                m.phase <= 2 * slack && p.locationID == m.locationID && p.segment.kind.isRoad
                    && (e.exitFrame == 0 ? p.clip.mediaEnd >= p.segment.duration - 1e-6
                        && (p.segment.id == e.loop || (p.segment.seam != nil && p.segment.seam == planner.library.manifest(m.locationID)?.segment(e.loop)?.seam))
                        : p.segment.id == e.loop && abs(p.clip.mediaEnd - Double(e.exitFrame!) * p.clip.frameDuration) < p.clip.frameDuration / 2)
            } ?? false
            if !enters { m = loop }
        }
        let frame = 1 / m.segment.frameRate.value
        var start = max(0, ((m.phase - slack) / frame + 1e-3).rounded(.down) * frame)
        var entry = previous != nil ? ShowClip.Entry.crossfade : blank ? .appear : .crossfade
        if let previous {
            let whole = previous.clip.mediaEnd >= previous.segment.duration - 1e-6
            let same = previous.locationID == m.locationID
            let seams = previous.segment.seam != nil && previous.segment.seam == m.segment.seam
            let join = previous.segment.kind == .arrival
                ? RouteSchedule.arrivalJoinSeconds.truncatingRemainder(dividingBy: m.segment.duration) : 0
            let resumes = previous.segment.event.map { $0.loop == m.segment.id ? Double($0.rejoinFrame ?? 0) * frame : -1 }
                ?? (same && previous.segment.id == m.segment.id && !whole ? previous.clip.mediaEnd : -1)
            let resumesChapter = m.segment.kind == .chapter && same && (previous.segment.id == m.segment.id && previous.clip.mediaEnd < previous.segment.duration - 1e-6
                || previous.segment.event?.loop == m.segment.id) && abs(start - resumes) <= slack && resumes >= 0
            if resumesChapter {
                start = resumes
                entry = .cut
            } else if m.segment.kind == .event {
                start = 0
                entry = .cut
            } else if m.segment.kind == .loop, same, previous.segment.kind == .loop || whole, resumes >= 0, abs(start - resumes) <= slack {
                start = resumes                                                     // back from a branch, or on past its unused exit
                entry = .cut
            } else if m.segment.kind == .loop, same, previous.segment.event?.rejoinFrame == 0, whole, start <= slack {
                start = 0
                let left = planner.library.manifest(m.locationID)?.segment(previous.segment.event!.loop)
                entry = left?.seam != nil && left?.seam == m.segment.seam ? .cut : .crossfade
            } else if m.chapter != nil || previous.segment.kind == .chapter || previous.segment.kind == .bridge {
                (start, entry) = enter(m, start, after: previous, now)
            } else if whole, abs(start - join) <= slack {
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
        if m.segment.kind == .loop {
            // Stop at the exit of the next branch. `m` was asked for at `start + slack`.
            let exit = ((m.phase + m.secondsRemaining) / frame).rounded() * frame
            if exit < end - frame / 2, exit > start { end = exit }
        }
        if let c = m.chapter, m.segment.kind != .event {
            // The plan already ends on time; a branch may ask for an earlier exit.
            end = Double(c.to) * frame
            let exit = ((m.phase + m.secondsRemaining) / frame).rounded() * frame
            if exit < end - frame / 2, exit > start { end = exit }
            if end <= start { end = min(m.segment.duration, start + slack) }
        }
        if m.segment.kind == .loop, route.mode == .automatic, journey.map({ time >= $0.landing }) ?? true {
            // Leave in time for the departure, or for the boundary itself when there is no tunnel.
            let tunnel = planner.hasTunnel(from: m.locationID, to: position.nextLocationID)
            let limit = start + slack + position.secondsUntilTransition - (tunnel ? RouteSchedule.tunnelSeconds : 0)
            if limit < end - slack { end = max(start + slack, (limit / frame).rounded() * frame) }
        }
        guard let clip = timeline.append(segmentID: m.segment.id, mediaStart: start, mediaEnd: end, frameDuration: frame,
                                         startingAt: shows.isEmpty ? time : shows[shows.count - 1].clip.end) else { return }
        var show = ShowClip(clip: clip, locationID: m.locationID, segment: m.segment, entry: entry, weather: m.weather)
        let first = Int((start / frame).rounded())
        show.patches = m.patches.compactMap { p in
            guard let f0 = p.segment.event?.f0 else { return nil }
            // Which pass of the loop it belongs to: the one whose distance from here agrees with the clock.
            let due = first + Int(((p.startsIn + slack) / frame).rounded())
            let origin = m.segment.kind == .chapter ? f0 : [f0, f0 - m.segment.frameCount].min { abs($0 - due) < abs($1 - due) }!
            // One that already runs is shown only when it was on screen before this cut.
            if origin < first, !(entry == .cut && previous?.patches.contains { $0.key == p.key } == true) { return nil }
            return .init(key: p.key, segment: p.segment, origin: origin)
        }
        shows.append(show)
        blank = false
    }

    /// First media second and kind of join for a chapter or bridge, or for whatever follows one.
    private mutating func enter(_ m: PlaybackMoment, _ asked: Double, after previous: ShowClip, _ now: Moment) -> (Double, ShowClip.Entry) {
        let frame = 1 / m.segment.frameRate.value, wish = RouteSchedule.dissolveSeconds
        let whole = previous.clip.mediaEnd >= previous.segment.duration - 1e-6, same = previous.locationID == m.locationID
        /// What is left of the clip before, to run on under the new picture.
        let spare = previous.segment.duration - previous.clip.mediaEnd
        func blend(_ seconds: Double) -> ShowClip.Entry { spare > 0.3 ? .dissolve(min(seconds, spare)) : .crossfade }
        if m.segment.kind == .departure, asked <= Self.tolerance {
            return (0, same && whole && previous.segment.chapter?.joinsDeparture ?? false ? .cut : blend(wish))
        }
        guard let c = m.chapter else { return (asked, blend(wish)) }
        let first = Double(c.from) * frame
        if abs(asked - first) <= Self.tolerance, same, previous.segment.kind != .arrival {
            return (first, c.dissolve == 0 && whole && c.after == previous.segment.id ? .cut : blend(c.dissolve > 0 ? c.dissolve : wish))
        }
        if previous.segment.kind == .arrival, whole {
            if let joined = m.segment.chapter?.arrivalFrame, same, abs(asked - Double(joined) * frame) <= Self.tolerance { return (Double(joined) * frame, .cut) }
            // The arrival has no picture after its last one, so the chapter begins earlier, under its final seconds.
            let early = (min(wish, asked, previous.clip.end - now.time - Self.notice) / frame).rounded(.down) * frame
            if early > 0.3 {
                timeline.cut(serial: previous.clip.serial, at: previous.clip.end - early)
                if let i = shows.firstIndex(where: { $0.clip.serial == previous.clip.serial }),
                   let shorter = timeline.clips.first(where: { $0.serial == previous.clip.serial }) { shows[i].clip = shorter }
                return (asked - early, .dissolve(early))
            }
        }
        return (asked, blend(wish))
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
        anchor = nil
        leaving = nil
    }
}

/// Weight of the new picture over the held one. The blend starts when the new clip's first picture exists, not when it was due.
public struct CrossFader: Sendable {
    public var seconds = 0.6
    private var serial: Int?
    private var began = -Double.infinity
    public init() {}

    /// - Parameter media: media second on screen. A dissolve follows it, so that it stops with the picture during a pause.
    public mutating func weight(for show: ShowClip, host: Double, media: Double? = nil) -> Double {
        if case .dissolve(let seconds) = show.entry, let media {
            serial = show.clip.serial
            began = -.infinity
            let x = Num.clamp01((media - show.clip.mediaStart) / seconds)
            return x * x * (3 - 2 * x)
        }
        if serial != show.clip.serial {
            serial = show.clip.serial
            began = show.entry == .cut ? -.infinity : host
        }
        let x = Num.clamp01((host - began) / seconds)
        return x * x * (3 - 2 * x)
    }
}
