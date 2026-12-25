import Foundation
import P992Core

/// How a drive mode acts on the route. The planner takes `EventPace`, the mixer takes `DriveMode.volume`.
public enum DriveControl {
    public enum RouteAction: Sendable, Equatable { case followClock, stayHere }

    /// What the route does when the mode changes. Calm and Show only change the mood: they keep a place chosen by hand, and
    /// return to the clock when the mode before was itself a way of travelling.
    public static func entering(_ mode: DriveMode, from old: DriveMode) -> RouteAction? {
        switch mode {
        case .automatic: return .followClock
        case .stay, .roadTrip: return .stayHere
        case .calm, .show: return old == .stay || old == .roadTrip ? .followClock : nil
        }
    }

    /// Mode after a place was picked by hand (menu, shortcut or Shortcuts app).
    public static func afterPick(_ mode: DriveMode) -> DriveMode { mode == .automatic ? .stay : mode }

    /// Mode after the clock was chosen again.
    public static func afterFollow(_ mode: DriveMode) -> DriveMode { mode == .stay || mode == .roadTrip ? .automatic : mode }

    /// At launch the saved route decides, so an older settings file with a locked place starts as Stay. Stay and a road trip
    /// without a place lock onto the first picture.
    public static func atLaunch(_ mode: DriveMode, route: RouteMode) -> (mode: DriveMode, lockFirst: Bool) {
        switch (mode, route) {
        case (.automatic, .manual): return (.stay, false)
        case (.stay, .automatic), (.roadTrip, .automatic): return (mode, true)
        default: return (mode, false)
        }
    }

    public static func title(_ mode: DriveMode) -> String {
        switch mode {
        case .automatic: return "Automatic"
        case .stay: return "Stay in this place"
        case .roadTrip: return "Road trip"
        case .calm: return "Calm"
        case .show: return "Show"
        }
    }

    public static func next(after mode: DriveMode) -> DriveMode {
        let all = DriveMode.allCases
        return all[(all.firstIndex(of: mode)! + 1) % all.count]
    }
}

/// Moves a road trip on after a fixed time of driving in each place. Pauses and covered time do not count.
public struct RoadTrip: Sendable, Equatable {
    /// A request that was not answered by a new place is made again after this time.
    static let retry = 90.0
    private var place: String?
    private var driven = 0.0
    private var asked = false
    public init() {}

    /// - Returns: true when the next place should be requested now.
    public mutating func step(place now: String?, travelling: Bool, playing: Bool, elapsed: Double, minutes: Int, places: Int) -> Bool {
        guard let now, places > 1 else { return false }
        if place != now { place = now; driven = 0; asked = false }
        guard playing, elapsed > 0 else { return false }
        driven += min(elapsed, 2)
        if asked, driven >= Self.retry { asked = false; driven = Double(minutes) * 60 }
        guard !asked, !travelling, driven >= Double(minutes) * 60 else { return false }
        asked = true; driven = 0
        return true
    }

    public mutating func reset() { self = RoadTrip() }
}

/// Fades the sound and then pauses the drive. Counts on a clock that keeps running while the Mac sleeps, and is not saved.
public struct SleepTimer: Sendable, Equatable {
    public static let choices = [15, 30, 45, 60, 90]
    /// The sound fades over this time before the pause.
    public static let fade = 45.0
    private var ends: Double?
    public init() {}

    public var isRunning: Bool { ends != nil }
    public mutating func start(minutes: Int, now: Double) { ends = now + Double(max(1, minutes)) * 60 }
    public mutating func cancel() { ends = nil }
    public func remaining(now: Double) -> Double? { ends.map { max(0, $0 - now) } }

    /// Share of the volume, falling evenly in loudness.
    public func volume(now: Double) -> Double {
        guard let left = remaining(now: now) else { return 1 }
        let x = Num.clamp01(left / Self.fade)
        return x * x
    }

    /// True once, when the time is up: pause now.
    public mutating func step(now: Double) -> Bool {
        guard let ends, now >= ends else { return false }
        self.ends = nil
        return true
    }
}

/// Work and rest in turn. At each change the drive goes through a tunnel.
public struct AmbienceTimer: Sendable, Equatable {
    public enum Phase: String, Sendable { case work, rest }
    public struct Reading: Sendable, Equatable {
        public let phase: Phase
        public let remaining: Double
        /// Work intervals begun, from 1.
        public let round: Int
    }

    private var began: Double?
    private var work = 0.0, rest = 0.0
    /// Changes for which a tunnel was already asked, or that passed without one.
    private var handled = 0
    public init() {}

    public var isRunning: Bool { began != nil }

    public mutating func start(work: Int, rest: Int, now: Double) {
        self.work = Double(max(1, work)) * 60; self.rest = Double(max(1, rest)) * 60
        began = now; handled = 0
    }
    public mutating func stop() { began = nil }

    private func place(_ now: Double) -> (phase: Phase, remaining: Double, changes: Int)? {
        guard let began else { return nil }
        let t = max(0, now - began), cycle = work + rest
        let n = (t / cycle).rounded(.down), into = t - n * cycle
        return into < work ? (.work, work - into, 2 * Int(n)) : (.rest, cycle - into, 2 * Int(n) + 1)
    }

    public func reading(now: Double) -> Reading? { place(now).map { Reading(phase: $0.phase, remaining: $0.remaining, round: $0.changes / 2 + 1) } }

    /// True once per change, early enough for the car to be inside the tunnel when the interval ends.
    ///
    /// A departure starts at the loop's seam when that is at most 6 s away, else a second after the request. The car is inside
    /// from 6 to 18 s after its start. So the request goes out 13 s before the change, or a little earlier for a seam just before that.
    /// - Parameter clipEndsIn: seconds until the loop on screen ends.
    public mutating func wantsTunnel(now: Double, clipEndsIn: Double?) -> Bool {
        guard let p = place(now) else { return false }
        if p.changes > handled { handled = p.changes }                             // passed during sleep or a pause
        guard p.changes == handled else { return false }
        let lead = ShowDirector.notice + RouteSchedule.tunnelHalfSeconds
        let seam = clipEndsIn.map { $0 <= 2 && p.remaining - $0 <= RouteSchedule.tunnelHalfSeconds + 4 } ?? false
        guard p.remaining <= lead || seam else { return false }
        handled += 1
        return true
    }
}
