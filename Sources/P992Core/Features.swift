import Foundation

/// How the drive goes. One choice at a time.
public enum DriveMode: String, Codable, Sendable, CaseIterable {
    /// Ten places in 24 hours, on the Mac's clock.
    case automatic
    case stay
    /// All places in turn, a few minutes each.
    case roadTrip = "road-trip"
    /// Fewer events, no hard acceleration, softer sound.
    case calm
    /// More events, still inside the rules of the plan.
    case show

    /// Share of the chosen volume.
    public var volume: Double { self == .calm ? 0.55 : 1 }
    public var pace: EventPace { self == .calm ? .calm : self == .show ? .lively : .normal }
}

/// How often an event may come. Everything else (rarity, one crash per drive, major events 12 minutes apart, quiet time at the
/// tunnels) stays the same at every pace.
public enum EventPace: String, Codable, Sendable, CaseIterable {
    case calm, normal, lively
    /// Seconds from the end of one event to the next opportunity. Shared/EVENTS.md allows 60 to 180; lively keeps to its short end.
    var gap: ClosedRange<Double> {
        switch self { case .calm: return 240...480; case .normal: return 60...180; case .lively: return 60...80 }
    }
    /// Latest start after the previous event; an event stands at a fixed frame of its loop, so it may have to wait for the next pass.
    var latest: Double { self == .calm ? 480 : 180 }
}

/// A finish for the picture. The colour tables are made in MacApp/Sources/P992Host/Looks.swift.
public enum Look: String, Codable, Sendable, CaseIterable { case natural, cinema, film, noir, neon, golden }

public enum ScreenCorner: String, Codable, Sendable, CaseIterable {
    case topLeft = "top-left", topRight = "top-right", bottomLeft = "bottom-left", bottomRight = "bottom-right"
}

public enum SpeedUnit: String, Codable, Sendable, CaseIterable { case automatic, kilometres, miles }

/// What further displays show.
public enum DisplayContent: String, Codable, Sendable, CaseIterable { case same, different }

/// A global shortcut: a virtual key code of the Mac keyboard with its modifier keys.
public struct KeyCombo: Hashable, Codable, Sendable {
    public struct Modifiers: OptionSet, Hashable, Codable, Sendable {
        public let rawValue: Int
        public init(rawValue: Int) { self.rawValue = rawValue }
        public static let command = Modifiers(rawValue: 1), shift = Modifiers(rawValue: 2)
        public static let option = Modifiers(rawValue: 4), control = Modifiers(rawValue: 8)
    }
    public var keyCode: Int
    public var modifiers: Modifiers
    /// The key's own character on the keyboard it was recorded with, for display only.
    public var label: String?
    public init(keyCode: Int, modifiers: Modifiers, label: String? = nil) { self.keyCode = keyCode; self.modifiers = modifiers; self.label = label }
    /// The same keys, whatever their label.
    public func matches(_ o: KeyCombo) -> Bool { keyCode == o.keyCode && modifiers == o.modifiers }
}

/// Where the sun stands in the picture at one frame of a clip, for the live flare. Between two marks everything is interpolated;
/// before the first and after the last there is no sun. A pack lists marks only for frames in which the disc itself is in view.
public struct SunMark: Hashable, Codable, Sendable {
    public var frame: Int
    /// Position in the picture, 0...1 from the top left.
    public var x: Double
    public var y: Double
    /// 1 for the free disc, less behind haze or branches, 0 when hidden.
    public var strength: Double
    public init(frame: Int, x: Double, y: Double, strength: Double = 1) { self.frame = frame; self.x = x; self.y = y; self.strength = strength }

    static func usable(_ marks: [SunMark]) -> Bool {
        marks.allSatisfy { $0.frame >= 0 && (-0.2...1.2).contains($0.x) && (-0.2...1.2).contains($0.y) && (0...1).contains($0.strength) }
            && zip(marks, marks.dropFirst()).allSatisfy { $0.frame < $1.frame }
    }
}

extension Segment {
    /// The sun at a frame, or nil when the pack does not mark it as visible.
    public func sun(atFrame frame: Double) -> (x: Double, y: Double, strength: Double)? {
        guard let first = sun.first, let last = sun.last, frame >= Double(first.frame), frame <= Double(last.frame) else { return nil }
        let i = sun.lastIndex { Double($0.frame) <= frame } ?? 0
        let a = sun[i], b = sun[min(i + 1, sun.count - 1)]
        let t = b.frame > a.frame ? (frame - Double(a.frame)) / Double(b.frame - a.frame) : 0
        let strength = a.strength + (b.strength - a.strength) * t
        return strength > 0 ? (a.x + (b.x - a.x) * t, a.y + (b.y - a.y) * t, strength) : nil
    }
}
