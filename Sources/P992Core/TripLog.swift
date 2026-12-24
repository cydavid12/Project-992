import Foundation

/// Distance, places and days driven on this Mac. Kept in the settings file only.
///
/// Distance comes from the speed track of the clip on screen. A clip without a track of its own counts at the pace its sound
/// uses; that part is kept apart in `estimatedMetres`, so the window can say that the total is partly an estimate.
public struct TripLog: Hashable, Codable, Sendable {
    public struct Place: Hashable, Codable, Sendable {
        public var first: Date
        public var last: Date
        public var visits: Int
        public var metres: Double
        public var seconds: Double
    }

    /// Longest step that counts as driving. A longer gap is sleep or a stall, not road.
    public static let longestStep = 2.0
    /// Time on screen before a place counts as visited, so that skipping through the route does not fill the log.
    public static let visitSeconds = 20.0
    /// Driving needed for a day to count towards a streak.
    public static let daySeconds = 60.0
    /// Above any speed in the scenes, in m/s; anything faster is a damaged track.
    static let topSpeed = 90.0

    public private(set) var metres = 0.0
    public private(set) var estimatedMetres = 0.0
    public private(set) var seconds = 0.0
    public private(set) var places: [String: Place] = [:]
    /// Days with at least a minute of driving.
    public private(set) var days = 0
    public private(set) var longestStreak = 0
    /// Consecutive days up to `lastDay`.
    private var run = 0
    /// `CivilDate.dayNumber` of the last day that counted.
    private var lastDay: Int?
    /// Driving so far on `today`.
    private var today: Int?
    private var todaySeconds = 0.0

    /// Place on screen and how long it has been there; not saved, so a relaunch in the same place continues the visit below.
    private var staying: String?
    private var stayed = 0.0
    private var stayedMetres = 0.0

    private enum CodingKeys: String, CodingKey {
        case metres, estimatedMetres, seconds, places, days, longestStreak, run, lastDay, today, todaySeconds
    }

    public init() {}

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        func amount(_ key: CodingKeys) -> Double {
            let v = ((try? c.decodeIfPresent(Double.self, forKey: key)) ?? nil) ?? 0
            return v.isFinite ? max(0, v) : 0
        }
        func count(_ key: CodingKeys) -> Int { max(0, ((try? c.decodeIfPresent(Int.self, forKey: key)) ?? nil) ?? 0) }
        metres = amount(.metres); seconds = amount(.seconds); todaySeconds = amount(.todaySeconds)
        estimatedMetres = min(metres, amount(.estimatedMetres))
        places = ((try? c.decodeIfPresent([String: Place].self, forKey: .places)) ?? nil) ?? [:]
        days = count(.days); run = count(.run); longestStreak = max(count(.longestStreak), run)
        lastDay = (try? c.decodeIfPresent(Int.self, forKey: .lastDay)) ?? nil
        today = (try? c.decodeIfPresent(Int.self, forKey: .today)) ?? nil
    }

    public static func == (a: TripLog, b: TripLog) -> Bool {
        a.metres == b.metres && a.estimatedMetres == b.estimatedMetres && a.seconds == b.seconds && a.places == b.places && a.days == b.days
            && a.longestStreak == b.longestStreak && a.run == b.run && a.lastDay == b.lastDay && a.today == b.today && a.todaySeconds == b.todaySeconds
    }

    public var isEmpty: Bool { seconds == 0 }

    /// Counts one step of driving. Call it only while the picture moves.
    /// - Parameters:
    ///   - speed: metres per second at this moment.
    ///   - measured: true when the speed comes from the clip's own track.
    ///   - elapsed: seconds since the last call.
    /// - Returns: true when something worth saving at once happened: a visit or a new day.
    @discardableResult
    public mutating func drive(speed: Double, measured: Bool, elapsed: Double, at place: String, on date: Date, day: CivilDate) -> Bool {
        guard elapsed > 0, elapsed <= Self.longestStep, speed.isFinite else { return false }
        let far = Num.clamp(speed, 0, Self.topSpeed) * elapsed
        metres += far; seconds += elapsed
        if !measured { estimatedMetres += far }

        var news = false
        if staying != place { staying = place; stayed = 0; stayedMetres = 0 }
        let before = stayed
        stayed += elapsed; stayedMetres += far
        if var p = places[place] {
            if before < Self.visitSeconds, stayed >= Self.visitSeconds {
                // Shown again within the hour, for example after a relaunch or a cover: the same visit goes on.
                if date.timeIntervalSince(p.last) > 3600 || date < p.last { p.visits += 1; news = true }
            }
            if stayed >= Self.visitSeconds { p.last = date }
            p.metres += far; p.seconds += elapsed
            places[place] = p
        } else if stayed >= Self.visitSeconds {
            places[place] = Place(first: date, last: date, visits: 1, metres: stayedMetres, seconds: stayed)
            news = true
        }

        let number = day.dayNumber
        if today != number { today = number; todaySeconds = 0 }
        todaySeconds += elapsed
        // A clock set back never counts a day twice.
        if todaySeconds >= Self.daySeconds, number > lastDay ?? .min {
            run = lastDay == number - 1 ? run + 1 : 1
            lastDay = number; days += 1
            longestStreak = max(longestStreak, run)
            news = true
        }
        return news
    }

    /// Consecutive days up to today. A streak that was still alive yesterday counts until today is over.
    public func streak(on day: CivilDate) -> Int {
        guard let lastDay, day.dayNumber - lastDay <= 1 else { return 0 }
        return run
    }

    /// The person left the picture or the Mac slept: the next step starts a new stay.
    public mutating func interrupt() { staying = nil; stayed = 0; stayedMetres = 0 }

    public mutating func reset() { self = TripLog() }
}

/// One card of the collection window.
public struct AlbumEntry: Hashable, Sendable, Identifiable {
    /// Event id inside the pack.
    public let id: String
    /// Nil while it is locked: the window then shows a silhouette and gives nothing away.
    public let title: String?
    public let subject: AlbumSubject
    public let rarity: EventRarity
    public let isSecret: Bool
    public let first: Date?
    public let count: Int
    public var isLocked: Bool { first == nil }
}

public struct AlbumPlace: Hashable, Sendable, Identifiable {
    public let locationID: String
    public let entries: [AlbumEntry]
    public var id: String { locationID }
    public var seen: Int { entries.filter { !$0.isLocked }.count }
    /// 0...1
    public var completion: Double { entries.isEmpty ? 0 : Double(seen) / Double(entries.count) }
}

/// What a silhouette shows, worked out from the event's tags and id.
public enum AlbumSubject: String, Hashable, Sendable, CaseIterable {
    case car, rail, boat, aircraft, animal, figure, sky, crash, other

    private static let words: [(AlbumSubject, [String])] = [
        // The order matters: a crash of two cars is a crash, a seaplane is an aircraft.
        (.crash, ["crash", "spin", "sheds", "collision", "aftermath"]),
        (.aircraft, ["aircraft", "helicopter", "plane", "seaplane", "airship", "balloon", "balloons", "glider", "drone", "drones", "wingsuit", "jet"]),
        (.boat, ["boat", "boats", "ferry", "speedboat", "ship", "longship", "sailboat", "sailboats", "airboat"]),
        (.rail, ["train", "tram", "metro", "gondola", "subway", "bobsleigh"]),
        (.animal, ["animal", "bird", "birds", "seabirds", "whale", "whales", "orca", "orcas", "dolphins", "falcon", "ibex", "camels", "horses",
                   "reindeer", "bats", "pigeons", "flamingos", "dragon", "creature", "fish"]),
        (.car, ["car", "cars", "supercar", "supercars", "convoy", "taxi", "cab", "truck", "bus", "scooters", "motorcycle", "motorcyclist", "coupe",
                "roadster", "convertible", "police", "snowplough", "racer", "van"]),
        (.figure, ["figure", "acrobat", "vigilante", "hikers", "climbers", "hero", "people", "umbrella", "umbrellas", "parade", "procession", "watcher"]),
        (.sky, ["sky", "aurora", "meteor", "meteors", "fireball", "fireworks", "lightning", "rainbow", "moon", "sun", "waterspout", "cloud", "storm"]),
    ]

    public init(id: String, tags: [String]) {
        let parts = Set((tags + [id]).flatMap { $0.lowercased().split { !$0.isLetter }.map(String.init) })
        self = Self.words.first { !parts.isDisjoint(with: $0.1) }?.0 ?? .other
    }
}

extension EventMemory {
    /// Every installed event, place by place in route order: seen ones first by date, locked ones after them from common to rare.
    public func album(in library: PackLibrary) -> [AlbumPlace] {
        library.order.compactMap { id in
            let events = library.manifest(id)?.segments.filter { $0.kind == .event && $0.isPlayable && $0.event != nil } ?? []
            guard !events.isEmpty else { return nil }
            let entries = events.map { s -> AlbumEntry in
                let e = s.event!, sighting = seen[id]?[s.id]
                return AlbumEntry(id: s.id, title: sighting == nil ? nil : Self.title(s.id), subject: AlbumSubject(id: s.id, tags: e.tags),
                                  rarity: e.rarity, isSecret: e.secret, first: sighting?.first, count: sighting?.count ?? 0)
            }
            func rank(_ e: AlbumEntry) -> Int { (e.isSecret ? 10 : 0) + EventRarity.allCases.firstIndex(of: e.rarity)! }
            return AlbumPlace(locationID: id, entries: entries.sorted {
                switch ($0.first, $1.first) {
                case let (a?, b?): return a == b ? $0.id < $1.id : a < b
                case (_?, nil): return true
                case (nil, _?): return false
                case (nil, nil): return rank($0) == rank($1) ? $0.id < $1.id : rank($0) < rank($1)
                }
            })
        }
    }

    /// `masked-acrobat` reads "Masked acrobat".
    static func title(_ id: String) -> String {
        let words = id.split { $0 == "-" || $0 == "." || $0 == "_" }.joined(separator: " ")
        return words.prefix(1).uppercased() + words.dropFirst()
    }
}
