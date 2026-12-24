import Foundation

/// Version constants shared by every serialized record.
public enum P992Version {
    /// Schema of catalog.json, manifest.json and the runtime checkpoint.
    public static let schema = 1
    /// Bumped whenever `StableRandom` or stream derivation would produce different numbers.
    public static let generator = 1
}

/// Three-component vector serialized as `[x, y, z]`. X car's right, Y forward, Z up.
public struct Vec3: Hashable, Sendable, Codable {
    public var x: Double
    public var y: Double
    public var z: Double

    public init(_ x: Double, _ y: Double, _ z: Double) {
        self.x = x; self.y = y; self.z = z
    }

    public static let zero = Vec3(0, 0, 0)

    public init(from decoder: Decoder) throws {
        let values = try decoder.singleValueContainer().decode([Double].self)
        guard values.count == 3 else {
            throw DecodingError.dataCorrupted(.init(codingPath: decoder.codingPath, debugDescription: "expected 3 numbers"))
        }
        self.init(values[0], values[1], values[2])
    }

    public func encode(to encoder: Encoder) throws {
        var container = encoder.singleValueContainer()
        try container.encode([x, y, z])
    }

    public static func + (a: Vec3, b: Vec3) -> Vec3 { Vec3(a.x + b.x, a.y + b.y, a.z + b.z) }
    public static func - (a: Vec3, b: Vec3) -> Vec3 { Vec3(a.x - b.x, a.y - b.y, a.z - b.z) }
    public static func * (a: Vec3, s: Double) -> Vec3 { Vec3(a.x * s, a.y * s, a.z * s) }
    public func dot(_ o: Vec3) -> Double { x * o.x + y * o.y + z * o.z }
    public var length: Double { dot(self).squareRoot() }
    public var isFinite: Bool { x.isFinite && y.isFinite && z.isFinite }
}

/// Orientation quaternion serialized as `[w, x, y, z]` (Blender order).
public struct Quaternion: Hashable, Sendable, Codable {
    public var w: Double
    public var x: Double
    public var y: Double
    public var z: Double

    public init(w: Double, x: Double, y: Double, z: Double) {
        self.w = w; self.x = x; self.y = y; self.z = z
    }

    public static let identity = Quaternion(w: 1, x: 0, y: 0, z: 0)

    public init(from decoder: Decoder) throws {
        let v = try decoder.singleValueContainer().decode([Double].self)
        guard v.count == 4 else {
            throw DecodingError.dataCorrupted(.init(codingPath: decoder.codingPath, debugDescription: "expected 4 numbers"))
        }
        self.init(w: v[0], x: v[1], y: v[2], z: v[3])
    }

    public func encode(to encoder: Encoder) throws {
        var container = encoder.singleValueContainer()
        try container.encode([w, x, y, z])
    }

    public var norm: Double { (w * w + x * x + y * y + z * z).squareRoot() }
    public var isFinite: Bool { w.isFinite && x.isFinite && y.isFinite && z.isFinite }

    /// Rotation angle in radians between two orientations. Infinite for a zero quaternion.
    public func angle(to o: Quaternion) -> Double {
        let n = norm * o.norm
        guard n > 0 else { return .infinity }
        let d = abs(w * o.w + x * o.x + y * o.y + z * o.z) / n
        return 2 * acos(min(1, d))
    }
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

/// Small numeric helpers used across the simulation.
public enum Num {
    public static func clamp(_ v: Double, _ lo: Double, _ hi: Double) -> Double { min(max(v, lo), hi) }
    public static func clamp01(_ v: Double) -> Double { clamp(v, 0, 1) }
    public static func lerp(_ a: Double, _ b: Double, _ t: Double) -> Double { a + (b - a) * t }
    public static func smoothstep(_ t: Double) -> Double {
        let u = clamp01(t)
        return u * u * (3 - 2 * u)
    }
    /// Exact exponential approach over `dt`. Splitting `dt` into parts gives the same answer.
    public static func approach(_ value: Double, _ target: Double, dt: Double, tau: Double) -> Double {
        guard dt > 0 else { return value }
        guard tau > 0 else { return target }
        return target + (value - target) * exp(-dt / tau)
    }
    /// Remainder that is always in `0..<m`.
    public static func floorMod(_ a: Double, _ m: Double) -> Double {
        let r = a - m * (a / m).rounded(.down)
        return r >= m || r < 0 ? 0 : r
    }
}
