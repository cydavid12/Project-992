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

/// Independent generators for one visit. Draws on one never move another.
public struct RandomStreams: Hashable, Codable, Sendable {
    public var scenery: StableRandom
    /// Depends only on date and place, so reopening the app finds the same weather.
    public var weather: StableRandom
    public var traffic: StableRandom
    public var ordinaryEvents: StableRandom
    public var rareEvents: StableRandom
    public var signals: StableRandom

    /// - Parameter launchSecondsIntoSlot: varies scenery, traffic and events between launches of the same visit.
    public init(installationSeed: UInt64, date: CivilDate, locationID: String, launchSecondsIntoSlot: Double) {
        let launch = launchSecondsIntoSlot.isFinite ? UInt64(max(0, min(launchSecondsIntoSlot, 86_400))) : 0
        func stream(_ name: String, salted: Bool) -> StableRandom {
            var hash = StableHash()
            hash.combine(UInt64(P992Version.generator))
            hash.combine(installationSeed)
            hash.combine(UInt64(bitPattern: Int64(date.dayNumber)))
            hash.combine(locationID)
            hash.combine(name)
            hash.combine(salted ? launch + 1 : 0)
            return StableRandom(seed: hash.value)
        }
        scenery = stream("scenery", salted: true)
        weather = stream("weather", salted: false)
        traffic = stream("traffic", salted: true)
        ordinaryEvents = stream("ordinary-events", salted: true)
        rareEvents = stream("rare-events", salted: true)
        signals = stream("signals", salted: true)
    }
}
