import Foundation

/// Version constants shared by every serialized record.
public enum P992Version {
    /// Schema of manifest.json. Version 2: each location is one or more seamless loops plus optional tunnel clips.
    public static let manifest = 2
    /// Schema of the runtime checkpoint.
    public static let checkpoint = 1
    /// Bumped whenever `StableRandom` or stream derivation would produce different numbers.
    public static let generator = 1
}

/// Exact frame rate, for example 30/1 or 30000/1001.
public struct Rational: Hashable, Sendable, Codable {
    public var num: Int
    public var den: Int
    public init(num: Int, den: Int) { self.num = num; self.den = den }
    public static let fps30 = Rational(num: 30, den: 1)
    public var isValid: Bool { num > 0 && den > 0 }
    public var value: Double { Double(num) / Double(den) }
}

/// Half-open run of frames: `start` is shown, `end` belongs to the next clip.
public struct FrameInterval: Hashable, Sendable, Codable {
    public let start: Int
    public let end: Int

    public init(start: Int, count: Int) {
        self.start = start
        self.end = start + max(0, count)
    }

    public var count: Int { end - start }
    public func contains(_ frame: Int) -> Bool { frame >= start && frame < end }

    /// Frame visible `seconds` after the first frame, or nil outside the half-open interval.
    public func frame(at seconds: Double, rate: Rational) -> Int? {
        guard seconds.isFinite, seconds >= 0, rate.isValid else { return nil }
        // The nudge absorbs binary rounding of times such as 0.1 s; it is far below one frame.
        let offset = seconds * Double(rate.num) / Double(rate.den) + 1e-6
        guard offset < Double(count) else { return nil }
        return start + Int(offset)
    }

    public func following(count: Int) -> FrameInterval { FrameInterval(start: end, count: count) }
}

/// Small numeric helpers used across the module.
public enum Num {
    public static func clamp(_ v: Double, _ lo: Double, _ hi: Double) -> Double { min(max(v, lo), hi) }
    public static func clamp01(_ v: Double) -> Double { clamp(v, 0, 1) }
    /// Remainder that is always in `0..<m`.
    public static func floorMod(_ a: Double, _ m: Double) -> Double {
        let r = a - m * (a / m).rounded(.down)
        return r >= m || r < 0 ? 0 : r
    }
    /// The same for whole numbers.
    static func wrap(_ a: Int, _ m: Int) -> Int { let r = a % m; return r < 0 ? r + m : r }
}
