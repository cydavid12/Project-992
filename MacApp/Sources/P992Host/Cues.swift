import Foundation
import P992Core

/// The light and sound of launch and wake. It dims the picture that is already at the right place of the schedule, so the
/// clock is never delayed by it.
///
/// Launch: black, then only the lamps (at a few percent of the light nothing but the tail bar is left of the picture), the
/// engine fires and idles, and the picture opens as the sound moves from idle to the drive. Wake: a short lift from a dimmed
/// picture, once the right frame is up.
public struct LightCue: Sendable, Equatable {
    public enum Kind: Sendable, Equatable { case startup, wake }

    public struct Frame: Sendable, Equatable {
        /// Share of the light for the compositor's exposure, 0...1.
        public var exposure = 1.0
        /// 0: the engine idles at a standstill; 1: the sound follows the clip. For `SoundScene.settled`.
        public var drive = 1.0
        /// One-shot to start in this step.
        public var trigger: String?
        public init(exposure: Double = 1, drive: Double = 1, trigger: String? = nil) {
            self.exposure = exposure; self.drive = drive; self.trigger = trigger
        }
    }

    /// Seconds from the first picture.
    public static let lampsAt = 0.4, engineAt = 1.2, opensAt = 2.6, startupLength = 5.0
    /// Light left for the lamps alone.
    public static let lampExposure = 0.035
    public static let wakeLength = 1.5, wakeExposure = 0.55
    public static let engineSound = "engine_startup"

    public private(set) var kind: Kind?
    private var began: Double?
    private var fired = false

    public init() {}

    public var isRunning: Bool { kind != nil }

    /// A wake never interrupts a launch that is still under way.
    public mutating func begin(_ kind: Kind) {
        if kind == .wake, self.kind == .startup { return }
        self.kind = kind; began = nil; fired = false
    }

    /// Call for every drawn frame. Nothing counts until `pictureReady`, so the cue starts on the resynchronised picture.
    public mutating func step(host: Double, pictureReady: Bool, reduceMotion: Bool = false) -> Frame {
        guard let kind else { return Frame() }
        guard pictureReady else { return Frame(exposure: kind == .startup ? 0 : Self.wakeExposure, drive: kind == .startup ? 0 : 1) }
        let t = max(0, host - (began ?? host))
        if began == nil { began = host }
        var f = Self.frame(kind, at: t, reduceMotion: reduceMotion)
        if kind == .startup, !fired, t >= (reduceMotion ? 0 : Self.engineAt) { fired = true; f.trigger = Self.engineSound }
        if t >= Self.length(kind, reduceMotion: reduceMotion) { self.kind = nil }
        return f
    }

    static func length(_ kind: Kind, reduceMotion: Bool) -> Double {
        reduceMotion ? (kind == .startup ? opensAt : 0) : kind == .startup ? startupLength : wakeLength
    }

    /// The cue at `t` seconds after its first picture. With Reduce Motion the light does not move; the engine still starts.
    public static func frame(_ kind: Kind, at t: Double, reduceMotion: Bool = false) -> Frame {
        func smooth(_ a: Double, _ b: Double) -> Double { SoundDirector.smooth(a, b, t) }
        switch kind {
        case .startup:
            if reduceMotion { return Frame(exposure: 1, drive: smooth(engineAt, opensAt)) }
            let lamps = lampExposure * smooth(lampsAt, engineAt)
            return Frame(exposure: lamps + (1 - lamps) * smooth(opensAt, startupLength), drive: smooth(opensAt, startupLength))
        case .wake:
            return Frame(exposure: reduceMotion ? 1 : wakeExposure + (1 - wakeExposure) * smooth(0, wakeLength))
        }
    }
}

extension SoundScene {
    /// The scene with the car held at idle for `drive` 0, as it is for 1, and moving from one to the other in between.
    public func settled(drive: Double) -> SoundScene {
        let d = min(max(drive, 0), 1)
        guard d < 1 else { return self }
        var s = self
        s.rpm = SoundTrack.idle + (rpm - SoundTrack.idle) * d
        s.speed = speed * d; s.throttle = throttle * d
        if d == 0 { s.gear = 1 }
        return s
    }
}

/// An event that is on screen, for the collection and for its sound.
public struct EventShowing: Sendable, Equatable {
    public let showing: EventMemory.Showing
    /// Seconds since the event's own first frame.
    public let elapsed: Double
}

extension ShowState {
    /// Events visible now: the branch that plays and every patch that has begun.
    public var eventShowings: [EventShowing] {
        var out: [EventShowing] = []
        if let now, now.segment.kind == .event {
            out.append(.init(showing: .init(key: "branch \(now.clip.serial)", locationID: now.locationID, segment: now.segment), elapsed: media))
        }
        for p in patches {
            guard let frame = p.frame, p.segment.frameRate.isValid else { continue }
            out.append(.init(showing: .init(key: "patch \(p.key)", locationID: p.locationID, segment: p.segment),
                             elapsed: Double(frame) / p.segment.frameRate.value))
        }
        return out
    }
}

/// Starts each event's sound once, `EventSound.heardAfter` seconds after the event began: its own delay plus the time sound
/// needs to cover the distance. A far rumble may therefore arrive after its picture has gone.
public struct EventSoundCues: Sendable {
    public struct Cue: Sendable, Equatable {
        public let name: String
        public let gain: Double
    }
    /// A sound whose moment passed while nothing could play, for example across a pause or sleep, is left out.
    public static let lateness = 2.0

    private struct Waiting: Sendable { var began: Double; let sound: EventSound }
    private var waiting: [String: Waiting] = [:]
    private var done: Set<String> = []

    public init() {}

    /// Call about 30 times a second. `host` is a clock that only needs to run forward.
    public mutating func step(_ showing: [EventShowing], host: Double) -> [Cue] {
        let visible = Set(showing.map(\.showing.key))
        done.formIntersection(visible.union(waiting.keys))
        for s in showing {
            guard let sound = s.showing.segment.event?.sound, !done.contains(s.showing.key) else { continue }
            // While it is on screen the event's own frame is the clock, so a pause holds the sound back with the picture.
            waiting[s.showing.key] = Waiting(began: host - s.elapsed, sound: sound)
            done.insert(s.showing.key)
        }
        for s in showing where waiting[s.showing.key] != nil { waiting[s.showing.key]!.began = host - s.elapsed }
        var out: [Cue] = []
        for (key, w) in waiting.sorted(by: { $0.key < $1.key }) {
            let late = host - w.began - w.sound.heardAfter
            guard late >= 0 else { continue }
            waiting[key] = nil
            if late <= Self.lateness { out.append(Cue(name: w.sound.name, gain: w.sound.level)) }
        }
        return out
    }

    /// Sleep, or the picture was taken down: nothing that was waiting is played late.
    public mutating func reset() { waiting = [:]; done = [] }
}
