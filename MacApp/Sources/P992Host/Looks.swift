import Foundation
import P992Core

/// A colour table for the compositor, made in code. Red runs fastest, then green, then blue. Values are display values, the same
/// as the picture's own after conversion to RGB.
public struct LookTable: Sendable, Equatable {
    public static let size = 33
    /// `size`³ entries of red, green, blue and an unused fourth value, 16 bit each.
    public let values: [UInt16]

    /// Nil for Natural: the compositor then leaves the picture alone.
    public init?(_ look: Look) {
        guard look != .natural else { return nil }
        let n = Self.size
        var v = [UInt16]()
        v.reserveCapacity(n * n * n * 4)
        for b in 0..<n {
            for g in 0..<n {
                for r in 0..<n {
                    let c = Self.grade(SIMD3(Double(r), Double(g), Double(b)) / Double(n - 1), look)
                    for i in 0..<3 { v.append(UInt16((c[i] * 65535).rounded())) }
                    v.append(65535)
                }
            }
        }
        values = v
    }

    public static func title(_ look: Look) -> String { look.rawValue.capitalized }

    static let luma = SIMD3(0.2126, 0.7152, 0.0722)
    private static func dot(_ a: SIMD3<Double>, _ b: SIMD3<Double>) -> Double { (a * b).sum() }
    /// Contrast around mid grey: 0 leaves it, 1 is a full smoothstep. Ends stay at 0 and 1.
    private static func curve(_ x: Double, _ k: Double) -> Double { x + (x * x * (3 - 2 * x) - x) * k }
    private static func curve(_ c: SIMD3<Double>, _ k: Double) -> SIMD3<Double> { SIMD3(curve(c.x, k), curve(c.y, k), curve(c.z, k)) }

    /// The full-strength look for one colour, 0...1 in and out.
    static func grade(_ input: SIMD3<Double>, _ look: Look) -> SIMD3<Double> {
        let zero = SIMD3<Double>(repeating: 0), one = SIMD3<Double>(repeating: 1)
        var c = input.clamped(lowerBound: zero, upperBound: one)
        func saturate(_ s: Double) { let y = dot(c, luma); c = SIMD3(repeating: y) + (c - SIMD3(repeating: y)) * s }
        /// Adds a tint that is strongest in the shadows or in the lights and nothing at black and white.
        func tint(_ shadows: SIMD3<Double>, _ lights: SIMD3<Double>) {
            let y = Num.clamp01(dot(c, luma)), dark = 4 * y * (1 - y) * (1 - y), light = 4 * y * y * (1 - y)
            c += shadows * dark + lights * light
        }
        switch look {
        case .natural: break
        case .cinema:
            c = curve(c, 0.35); saturate(0.92)
            tint(SIMD3(-0.035, 0.004, 0.035), SIMD3(0.040, 0.008, -0.035))
        case .film:
            c = curve(c, 0.22); saturate(0.86)
            tint(SIMD3(0.004, 0.010, 0.006), SIMD3(0.030, 0.014, -0.020))
            c = SIMD3(0.030, 0.029, 0.034) + c * SIMD3(0.945, 0.938, 0.915)          // faded black, soft paper white
        case .noir:
            c = SIMD3(repeating: curve(dot(c, SIMD3(0.36, 0.52, 0.12)), 0.6))
        case .neon:
            c = curve(c, 0.30); saturate(1.32)
            tint(SIMD3(0.018, -0.020, 0.070), SIMD3(0.022, -0.012, 0.030))
        case .golden:
            c = curve(c, 0.12); saturate(1.04)
            tint(SIMD3(0.030, 0.006, -0.030), SIMD3(0.060, 0.024, -0.075))
            c *= SIMD3(1, 0.985, 0.93)
        }
        return c.clamped(lowerBound: zero, upperBound: one)
    }
}
