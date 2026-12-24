import Foundation

/// What this installation has seen: the collection, the chain tokens and the secrets' rest. Kept in the settings file only.
///
/// The planner reads it but only as it stood before a block's first possible event, so recording a sighting never changes
/// the block that is playing.
public struct EventMemory: Hashable, Codable, Sendable {
    public struct Sighting: Hashable, Codable, Sendable {
        public var first: Date
        public var last: Date
        public var count: Int
    }
    public struct Token: Hashable, Codable, Sendable {
        public var place: String
        public var at: Date
    }
    /// One event that is on screen.
    public struct Showing: Hashable, Sendable {
        /// The same for the whole of one showing.
        public let key: String
        public let locationID: String
        public let segment: Segment
        public init(key: String, locationID: String, segment: Segment) { self.key = key; self.locationID = locationID; self.segment = segment }
    }

    /// A follow-up may come the same night or the next day.
    public static let chainHours = 36.0
    /// A secret rests this long after it was seen.
    public static let secretDays = 30.0

    /// By place, then by event id.
    public private(set) var seen: [String: [String: Sighting]] = [:]
    /// By token name: where and when its event was last seen.
    public private(set) var tokens: [String: Token] = [:]
    private var showing: Set<String> = []

    private enum CodingKeys: String, CodingKey { case seen, tokens }

    public init() {}

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        seen = ((try? c.decodeIfPresent([String: [String: Sighting]].self, forKey: .seen)) ?? nil) ?? [:]
        tokens = ((try? c.decodeIfPresent([String: Token].self, forKey: .tokens)) ?? nil) ?? [:]
    }

    public static func == (a: EventMemory, b: EventMemory) -> Bool { a.seen == b.seen && a.tokens == b.tokens }
    public func hash(into hasher: inout Hasher) { hasher.combine(seen); hasher.combine(tokens) }

    public var isEmpty: Bool { seen.isEmpty && tokens.isEmpty }

    /// Counts one showing.
    public mutating func record(_ segment: Segment, at locationID: String, on date: Date) {
        guard segment.kind == .event, let e = segment.event else { return }
        var s = seen[locationID]?[segment.id] ?? Sighting(first: date, last: date, count: 0)
        s.first = min(s.first, date); s.last = max(s.last, date); s.count += 1
        seen[locationID, default: [:]][segment.id] = s
        if let token = e.unlocks { tokens[token] = Token(place: locationID, at: date) }
        tokens = tokens.filter { date.timeIntervalSince($0.value.at) < 4 * 86_400 }
    }

    /// Call about once a second with everything that is on screen. Each showing is counted once, however long it lasts and
    /// also while paused. True when something was added, so the file is worth saving.
    @discardableResult
    public mutating func observe(_ now: [Showing], at date: Date) -> Bool {
        let fresh = now.filter { !showing.contains($0.key) }
        showing = Set(now.map(\.key))
        for s in fresh { record(s.segment, at: s.locationID, on: date) }
        return !fresh.isEmpty
    }

    /// The same for a host that runs the planner itself.
    @discardableResult
    public mutating func observe(_ moment: PlaybackMoment?, at date: Date) -> Bool {
        guard let m = moment else { return observe([], at: date) }
        var now = m.patches.filter { $0.startsIn <= 0 }.map { Showing(key: "patch \($0.key)", locationID: m.locationID, segment: $0.segment) }
        if m.segment.kind == .event { now.append(Showing(key: "branch \(m.locationID) \(m.segment.id)", locationID: m.locationID, segment: m.segment)) }
        return observe(now, at: date)
    }

    /// The menu's reset. Chains and secrets start again too.
    public mutating func reset() { self = EventMemory() }

    /// Whether `token` was earned at another place within `hours` before `start`.
    public func holds(_ token: String, for locationID: String, before start: Date, hours: Double = EventMemory.chainHours) -> Bool {
        guard let t = tokens[token], t.place != locationID else { return false }
        let age = start.timeIntervalSince(t.at)
        return age > 0 && age <= hours * 3600
    }

    /// Whether a secret was seen too recently before `start` to return.
    public func rests(_ eventID: String, at locationID: String, before start: Date) -> Bool {
        guard let s = seen[locationID]?[eventID] else { return false }
        let age = start.timeIntervalSince(s.last)
        return age > 0 && age < Self.secretDays * 86_400
    }

    public func collection(in library: PackLibrary, catalog: Catalog = .standard) -> EventCollection {
        var c = EventCollection(secretTotal: catalog.locations.count)
        for id in library.order {
            let events = library.manifest(id)?.segments.filter { $0.kind == .event && $0.isPlayable && $0.event != nil } ?? []
            guard !events.isEmpty || seen[id] != nil else { continue }
            let mine = seen[id] ?? [:]
            let found = events.filter { mine[$0.id] != nil }
            let secret = events.first { $0.event!.secret }
            c.places.append(.init(locationID: id, seen: found.count, total: events.count,
                                  showings: found.reduce(0) { $0 + mine[$1.id]!.count },
                                  first: found.compactMap { mine[$0.id]?.first }.min(),
                                  hasSecret: secret != nil, secretSeen: secret.map { mine[$0.id] != nil } ?? false))
        }
        return c
    }
}

/// The collection as the menu shows it. Only installed events count, so the total can always be reached.
public struct EventCollection: Hashable, Sendable {
    public struct Place: Hashable, Sendable {
        public let locationID: String
        /// Different events seen, of `total` installed.
        public let seen: Int
        public let total: Int
        /// All showings together.
        public let showings: Int
        public let first: Date?
        public let hasSecret: Bool
        public let secretSeen: Bool
    }
    public var places: [Place] = []
    /// One secret per place of the route.
    public var secretTotal: Int
    public var seen: Int { places.reduce(0) { $0 + $1.seen } }
    public var total: Int { places.reduce(0) { $0 + $1.total } }
    public var secretsSeen: Int { places.filter(\.secretSeen).count }
    public var isComplete: Bool { total > 0 && seen == total }
}
