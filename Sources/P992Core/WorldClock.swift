import Foundation

/// Eight named phases of the moon.
public enum MoonPhase: String, Codable, Sendable, CaseIterable {
    case new, full
    case waxingCrescent = "waxing-crescent", firstQuarter = "first-quarter", waxingGibbous = "waxing-gibbous"
    case waningGibbous = "waning-gibbous", lastQuarter = "last-quarter", waningCrescent = "waning-crescent"

    static let order: [MoonPhase] = [.new, .waxingCrescent, .firstQuarter, .waxingGibbous, .full, .waningGibbous, .lastQuarter, .waningCrescent]
}

public enum Season: String, Codable, Sendable, CaseIterable { case spring, summer, autumn, winter }

public struct MeteorShower: Hashable, Sendable {
    public let name: String
    /// Nights around the peak, as month and days. The night of a date runs into the next morning.
    public let month: Int
    public let days: ClosedRange<Int>
}

/// Sky and calendar facts worked out from the Mac's own date. Nothing here reads a clock, a place service or the network.
public enum WorldClock {
    /// Mean length of a lunation in days.
    public static let synodicMonth = 29.530588853
    /// New moon of 2000-01-06 18:14 UTC, in seconds since 1970.
    static let referenceNewMoon = 947_182_440.0

    /// Days since the last new moon, `0..<synodicMonth`. Mean motion only: right to within about a day, which is what a
    /// picture of the moon needs. The civil date is read as it stands on the Mac.
    public static func moonAge(date: CivilDate, hour: Double = 12) -> Double {
        let seconds = Double(date.dayNumber) * 86_400 + hour * 3600
        return Num.floorMod((seconds - referenceNewMoon) / 86_400, synodicMonth)
    }

    public static func moonPhase(date: CivilDate, hour: Double = 12) -> MoonPhase {
        let eighth = Int((moonAge(date: date, hour: hour) / synodicMonth * 8 + 0.5).rounded(.down)) % 8
        return MoonPhase.order[eighth]
    }

    /// Lit share of the disc, 0 new to 1 full.
    public static func moonIllumination(date: CivilDate, hour: Double = 12) -> Double {
        (1 - cos(2 * .pi * moonAge(date: date, hour: hour) / synodicMonth)) / 2
    }

    /// Annual showers worth a picture, with the nights around their usual peak.
    public static let meteorShowers: [MeteorShower] = [
        .init(name: "Quadrantids", month: 1, days: 3...4), .init(name: "Lyrids", month: 4, days: 21...23),
        .init(name: "Eta Aquariids", month: 5, days: 5...7), .init(name: "Perseids", month: 8, days: 11...13),
        .init(name: "Orionids", month: 10, days: 20...22), .init(name: "Leonids", month: 11, days: 17...18),
        .init(name: "Geminids", month: 12, days: 13...14),
    ]

    public static func meteorShower(on date: CivilDate) -> MeteorShower? {
        meteorShowers.first { $0.month == date.month && $0.days.contains(date.day) }
    }

    /// Latitude in radians, as in `Catalog`. Zero counts as north.
    public static func isSouthern(latitude: Double) -> Bool { latitude < 0 }

    /// Astronomical season with fixed turning days: 20 March, 21 June, 22 September, 21 December.
    public static func season(date: CivilDate, southern: Bool) -> Season {
        let key = date.month * 100 + date.day
        let north: Season = key < 320 ? .winter : key < 621 ? .spring : key < 922 ? .summer : key < 1221 ? .autumn : .winter
        guard southern else { return north }
        switch north { case .spring: return .autumn; case .summer: return .winter; case .autumn: return .spring; case .winter: return .summer }
    }

    /// The day before, of and after either solstice. `longestDay` is nil outside them.
    public static func solstice(date: CivilDate, southern: Bool) -> (isSolstice: Bool, longestDay: Bool?) {
        let june = date.month == 6 && (20...22).contains(date.day), december = date.month == 12 && (20...22).contains(date.day)
        guard june || december else { return (false, nil) }
        return (true, june != southern)
    }
}

/// Sky and date conditions a loop was rendered for. A gate only ever chooses among clips that are installed: when nothing
/// passes, the place plays what it has.
public struct SkyGate: Hashable, Codable, Sendable {
    /// Empty means any.
    public var moon: [MoonPhase]
    public var seasons: [Season]
    public var occasion: Occasion?

    public init(moon: [MoonPhase] = [], seasons: [Season] = [], occasion: Occasion? = nil) {
        self.moon = moon; self.seasons = seasons; self.occasion = occasion
    }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        self.init(moon: try c.decodeIfPresent([MoonPhase].self, forKey: .moon) ?? [],
                  seasons: try c.decodeIfPresent([Season].self, forKey: .seasons) ?? [],
                  occasion: try c.decodeIfPresent(Occasion.self, forKey: .occasion))
    }

    public var isOpen: Bool { moon.isEmpty && seasons.isEmpty && occasion == nil }

    public func allows(date: CivilDate, hour: Double, southern: Bool, calendar: Bool = true, birthday: Birthday? = nil) -> Bool {
        if !moon.isEmpty, !moon.contains(WorldClock.moonPhase(date: date, hour: hour)) { return false }
        if !seasons.isEmpty, !seasons.contains(WorldClock.season(date: date, southern: southern)) { return false }
        if let occasion, !calendar || !occasion.includes(date, hour: hour, birthday: birthday, southern: southern) { return false }
        return true
    }
}
