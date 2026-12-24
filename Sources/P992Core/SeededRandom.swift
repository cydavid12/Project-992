import Foundation

/// xoshiro256** seeded through SplitMix64. Integer-only state, so results are identical on every platform.
/// Changing any constant here requires a new `P992Version.generator`.
public struct StableRandom: RandomNumberGenerator, Hashable, Codable, Sendable {
    public let generatorVersion: Int
    private var s0: UInt64
    private var s1: UInt64
    private var s2: UInt64
    private var s3: UInt64

    public init(seed: UInt64) {
        generatorVersion = P992Version.generator
        var mix = seed
        s0 = StableRandom.splitMix(&mix)
        s1 = StableRandom.splitMix(&mix)
        s2 = StableRandom.splitMix(&mix)
        s3 = StableRandom.splitMix(&mix)
    }

    static func splitMix(_ state: inout UInt64) -> UInt64 {
        state &+= 0x9E37_79B9_7F4A_7C15
        var z = state
        z = (z ^ (z >> 30)) &* 0xBF58_476D_1CE4_E5B9
        z = (z ^ (z >> 27)) &* 0x94D0_49BB_1331_11EB
        return z ^ (z >> 31)
    }

    public mutating func next() -> UInt64 {
        func rotl(_ x: UInt64, _ k: UInt64) -> UInt64 { (x << k) | (x >> (64 - k)) }
        let result = rotl(s1 &* 5, 7) &* 9
        let t = s1 << 17
        s2 ^= s0
        s3 ^= s1
        s1 ^= s2
        s0 ^= s3
        s2 ^= t
        s3 = rotl(s3, 45)
        return result
    }

    /// Uniform in `0..<1` with 53 random bits.
    public mutating func uniform() -> Double { Double(next() >> 11) * 0x1.0p-53 }

    public mutating func uniform(in range: ClosedRange<Double>) -> Double {
        range.lowerBound + (range.upperBound - range.lowerBound) * uniform()
    }

    /// Near-uniform in `0..<bound` (bias below `bound / 2^64`). Always consumes exactly one draw.
    public mutating func int(below bound: Int) -> Int {
        precondition(bound > 0, "bound must be positive")
        return Int(next().multipliedFullWidth(by: UInt64(bound)).high)
    }

    /// True with probability `p`. Consumes one draw even for 0 and 1, so gates never shift later values.
    public mutating func chance(_ p: Double) -> Bool { uniform() < p }

    /// Index drawn in proportion to nonnegative weights; nil when nothing has weight. Consumes one draw.
    public mutating func weightedIndex(_ weights: [Double]) -> Int? {
        let roll = uniform()
        let usable = weights.map { $0.isFinite && $0 > 0 ? $0 : 0 }
        let total = usable.reduce(0, +)
        guard total > 0 else { return nil }
        var remaining = roll * total
        var last: Int?
        for (index, weight) in usable.enumerated() where weight > 0 {
            last = index
            if remaining < weight { return index }
            remaining -= weight
        }
        return last
    }
}

/// Order-sensitive FNV-1a hash used to derive seeds. Swift's own `Hasher` is randomized per process.
public struct StableHash: Sendable {
    public private(set) var value: UInt64 = 0xCBF2_9CE4_8422_2325
    public init() {}

    public mutating func combine(_ v: UInt64) {
        var rest = v
        for _ in 0..<8 {
            value = (value ^ (rest & 0xFF)) &* 0x0000_0100_0000_01B3
            rest >>= 8
        }
    }

    public mutating func combine(_ text: String) {
        combine(UInt64(text.utf8.count))
        for byte in text.utf8 { value = (value ^ UInt64(byte)) &* 0x0000_0100_0000_01B3 }
    }
}

extension StableRandom {
    /// Generator for one named purpose. Different names never influence each other.
    init(_ name: String, installationSeed: UInt64, locationID: String, key: Int) {
        var hash = StableHash()
        hash.combine(UInt64(P992Version.generator))
        hash.combine(installationSeed)
        hash.combine(name)
        hash.combine(locationID)
        hash.combine(UInt64(bitPattern: Int64(key)))
        self.init(seed: hash.value)
    }
}
