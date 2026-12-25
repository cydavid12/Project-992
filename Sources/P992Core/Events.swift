import Foundation

/// How an event reaches the screen.
public enum EventForm: String, Codable, Sendable, CaseIterable {
    /// A clip that leaves the loop at one frame and rejoins it at another. For anything that changes the car or the camera.
    case branch
    /// A rectangle drawn over the loop's own frames, same camera and car. The loop keeps running, so the schedule is untouched.
    case patch
}

public enum EventKind: String, Codable, Sendable, CaseIterable { case ordinary, spirited, rare }

public enum EventRarity: String, Codable, Sendable, CaseIterable {
    case common, uncommon, rare, legendary
    /// Share of opportunities, from Shared/EVENTS.md. A tier with nothing suitable passes its turn to the commoner ones.
    var share: Double {
        switch self { case .common: return 0.60; case .uncommon: return 0.28; case .rare: return 0.10; case .legendary: return 0.02 }
    }
    public var isMajor: Bool { self == .rare || self == .legendary }
}

/// Dates that a picture belongs to. Only the Mac's own date is used.
public enum Occasion: String, Codable, Sendable, CaseIterable {
    case halloween, holidays, meteors, birthday, solstice
    case newYear = "new-year"
    /// The quarter hour after midnight of 1 January, on the Mac's own clock.
    case fireworks = "new-year-fireworks"

    func includes(_ d: CivilDate, hour: Double, birthday: Birthday?, southern: Bool = false) -> Bool {
        switch self {
        case .solstice: return WorldClock.solstice(date: d, southern: southern).isSolstice
        case .fireworks: return d.month == 1 && d.day == 1 && hour < 0.25
        case .halloween: return d.month == 10 && d.day >= 24
        case .holidays: return d.month == 12 && (10...26).contains(d.day)
        case .newYear: return (d.month == 12 && d.day == 31 && hour >= 18) || (d.month == 1 && d.day == 1 && hour < 2)
        case .meteors: return WorldClock.meteorShower(on: d) != nil
        case .birthday:
            // A 29 February birthday is kept on the 28th in other years.
            let leap = d.year % 4 == 0 && (d.year % 100 != 0 || d.year % 400 == 0)
            return birthday.map { b in b.month == d.month && (b.day == d.day || (b.month == 2 && b.day == 29 && d.day == 28 && !leap)) } ?? false
        }
    }
}

/// Local hours, `from` included, `to` excluded. `{22, 5}` runs across midnight.
public struct HourRange: Hashable, Codable, Sendable {
    public var from: Double
    public var to: Double
    public init(from: Double, to: Double) { self.from = from; self.to = to }
    public func contains(_ hour: Double) -> Bool { from < to ? hour >= from && hour < to : hour >= from || hour < to }
    var isValid: Bool { (0...24).contains(from) && (0...24).contains(to) && from != to }
}

/// A sound that belongs to an event. `name` is a one-shot layer of Audio/manifest.json.
public struct EventSound: Hashable, Codable, Sendable {
    public static let speedOfSound = 343.0

    public var name: String
    /// Metres from the car to the source. Sets the level and adds the time sound needs to arrive.
    public var distance: Double
    /// Seconds from the event's first frame to the moment the source makes the sound.
    public var delay: Double
    /// Extra level, 1 is as authored.
    public var gain: Double

    public init(name: String, distance: Double = 0, delay: Double = 0, gain: Double = 1) {
        self.name = name; self.distance = distance; self.delay = delay; self.gain = gain
    }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        self.init(name: try c.decode(String.self, forKey: .name), distance: try c.decodeIfPresent(Double.self, forKey: .distance) ?? 0,
                  delay: try c.decodeIfPresent(Double.self, forKey: .delay) ?? 0, gain: try c.decodeIfPresent(Double.self, forKey: .gain) ?? 1)
    }

    /// Seconds after the event's first frame at which it is heard at the car.
    public var heardAfter: Double { delay + distance / Self.speedOfSound }
    /// Level at the car: full within 30 m, then falling with the square root of distance so far sounds stay audible.
    public var level: Double { gain * (30 / max(30, distance)).squareRoot() }

    var isValid: Bool {
        !name.isEmpty && name.count <= 64 && name.allSatisfy { $0.isASCII && ($0.isLetter || $0.isNumber || $0 == "_" || $0 == "-") }
            && (0...20_000).contains(distance) && (0...60).contains(delay) && gain > 0 && gain <= 2
    }
}

/// Pixels of the delivered loop picture, origin top left.
public struct PixelRect: Hashable, Codable, Sendable {
    public var x: Int, y: Int, width: Int, height: Int
    public init(x: Int, y: Int, width: Int, height: Int) { self.x = x; self.y = y; self.width = width; self.height = height }
    public func intersects(_ o: PixelRect) -> Bool { x < o.x + o.width && o.x < x + width && y < o.y + o.height && o.y < y + height }
}

/// `event` of a segment whose kind is `event`. Frames are frames of the base loop named by `loop`.
public struct EventSpec: Hashable, Codable, Sendable {
    public static let branchSeconds = 4.0...30.0

    public var form: EventForm
    /// Base loop this was rendered against.
    public var loop: String
    public var kind: EventKind
    public var rarity: EventRarity
    public var tags: [String]
    /// Branch: the clip's first frame replaces this loop frame.
    public var exitFrame: Int?
    /// Branch: the loop frame that follows the clip's last one.
    public var rejoinFrame: Int?
    /// Patch: loop frames `f0..<f1`. `f1` may pass the end of the loop, up to `f0` plus one loop; the patch then runs across the seam.
    public var f0: Int?
    public var f1: Int?
    public var rect: PixelRect?
    /// Width in pixels over which the patch fades in from the edge of `rect`. Edges on the picture's own border do not fade.
    public var feather: Int?
    public var hours: HourRange?
    /// 1...12, empty means all year.
    public var months: [Int]
    /// Seconds before this same event may return.
    public var minimumGap: Double
    /// Own probability at every opportunity, in place of the share of its rarity.
    public var chance: Double?
    public var occasion: Occasion?
    /// Moon phases the picture shows; empty means any.
    public var moon: [MoonPhase]
    /// Seasons at the place itself, so June is winter south of the equator; empty means any.
    public var seasons: [Season]
    /// Chain: seeing this event stores this name on the Mac.
    public var unlocks: String?
    /// Chain: shown only when the event that `unlocks` this name was seen at another place within `requiresWithin` hours.
    public var requires: String?
    public var requiresWithin: Double?
    /// The place's one secret: legendary unless stated, and at most once in 30 days.
    public var secret: Bool
    public var sound: EventSound?

    public init(form: EventForm, loop: String, kind: EventKind = .ordinary, rarity: EventRarity? = nil, tags: [String] = [],
                exitFrame: Int? = nil, rejoinFrame: Int? = nil, f0: Int? = nil, f1: Int? = nil, rect: PixelRect? = nil, feather: Int? = nil,
                hours: HourRange? = nil, months: [Int] = [], minimumGap: Double = 0, chance: Double? = nil, occasion: Occasion? = nil,
                moon: [MoonPhase] = [], seasons: [Season] = [], unlocks: String? = nil, requires: String? = nil, requiresWithin: Double? = nil,
                secret: Bool = false, sound: EventSound? = nil) {
        self.form = form; self.loop = loop; self.kind = kind
        self.rarity = rarity ?? (secret ? .legendary : kind == .rare ? .rare : .common); self.tags = tags
        self.moon = moon; self.seasons = seasons; self.unlocks = unlocks; self.requires = requires; self.requiresWithin = requiresWithin
        self.secret = secret; self.sound = sound
        self.exitFrame = exitFrame; self.rejoinFrame = rejoinFrame; self.f0 = f0; self.f1 = f1; self.rect = rect; self.feather = feather
        self.hours = hours; self.months = months; self.minimumGap = minimumGap; self.chance = chance; self.occasion = occasion
    }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        func maybe<T: Decodable>(_ key: CodingKeys) throws -> T? { try c.decodeIfPresent(T.self, forKey: key) }
        self.init(form: try c.decode(EventForm.self, forKey: .form), loop: try c.decode(String.self, forKey: .loop),
                  kind: try maybe(.kind) ?? .ordinary, rarity: try maybe(.rarity), tags: try maybe(.tags) ?? [],
                  exitFrame: try maybe(.exitFrame), rejoinFrame: try maybe(.rejoinFrame), f0: try maybe(.f0), f1: try maybe(.f1),
                  rect: try maybe(.rect), feather: try maybe(.feather), hours: try maybe(.hours), months: try maybe(.months) ?? [],
                  minimumGap: try maybe(.minimumGap) ?? 0, chance: try maybe(.chance), occasion: try maybe(.occasion),
                  moon: try maybe(.moon) ?? [], seasons: try maybe(.seasons) ?? [], unlocks: try maybe(.unlocks), requires: try maybe(.requires),
                  requiresWithin: try maybe(.requiresWithin), secret: try maybe(.secret) ?? false, sound: try maybe(.sound))
    }

    /// Rare and legendary events, and anything of kind rare: once per visit, well apart from each other.
    /// A crash and a secret always count among them, whatever rarity the pack wrote.
    public var isMajor: Bool { rarity.isMajor || kind == .rare || secret || isCrash }
    public var isCrash: Bool { tags.contains("crash") }

    /// Rare-event odds per opportunity for places whose pack states none. Only the three values that the location data in this
    /// repository records from the brief (Locations/<slug>/events.json); every other place uses the rarity classes.
    public static let briefRareChance: [String: Double] = ["iceland": 0.03, "swiss-alps": 0.04, "tokyo": 0.04]

    /// First loop frame concerned.
    var start: Int { (form == .branch ? exitFrame : f0) ?? 0 }

    /// Loop frames that pass in the picture meanwhile. For a branch this may differ from the clip's own length.
    func covered(loopFrames n: Int) -> Int {
        switch form {
        case .patch: return (f1 ?? 0) - (f0 ?? 0)
        case .branch:
            let d = (rejoinFrame ?? 0) - (exitFrame ?? 0)
            return d > 0 ? d : d + n
        }
    }

    /// Why this clip cannot be used with its loop, or nil.
    func problem(_ clip: Segment, loop: Segment?) -> String? {
        guard let loop, loop.kind.isRoad else { return "no loop or chapter \(self.loop)" }
        guard clip.frameRate == loop.frameRate, clip.frameRate.isValid else { return "frame rate differs from the loop's" }
        let n = loop.frameCount
        if loop.kind == .chapter {
            // A chapter does not repeat, and the chapters after it must still end on time.
            if start + covered(loopFrames: n) > n { return "runs past the end of its chapter" }
            if form == .branch, (rejoinFrame ?? 0) <= (exitFrame ?? 0) || (exitFrame ?? 0) == 0 || clip.frameCount != covered(loopFrames: n) {
                return "a branch of a chapter must last exactly as long as the frames it replaces"
            }
        }
        if let hours, !hours.isValid { return "hours must be two different values in 0...24" }
        if months.contains(where: { !(1...12).contains($0) }) { return "months are 1...12" }
        if !(minimumGap >= 0) || !minimumGap.isFinite { return "minimumGap must not be negative" }
        if let chance, !(chance > 0 && chance <= 1) { return "chance must be above 0 and at most 1" }
        if let sound, !sound.isValid { return "sound needs a plain name, distance 0...20000 m, delay 0...60 s and gain up to 2" }
        if let requiresWithin, !(requiresWithin > 0 && requiresWithin <= 72) { return "requiresWithin is 0...72 hours" }
        if [unlocks, requires].contains(where: { $0?.isEmpty ?? false }) { return "unlocks and requires must not be empty" }
        if let requires, requires == unlocks { return "an event cannot unlock itself" }
        switch form {
        case .branch:
            guard let exitFrame, let rejoinFrame, (0..<n).contains(exitFrame), (0..<n).contains(rejoinFrame) else {
                return "a branch needs exitFrame and rejoinFrame inside the loop"
            }
            if !Self.branchSeconds.contains(clip.duration) { return "a branch lasts \(Int(Self.branchSeconds.lowerBound)) to \(Int(Self.branchSeconds.upperBound)) s" }
            let end = exitFrame + covered(loopFrames: n)
            for stop in loop.stops {
                for turn in [0, n] where exitFrame < stop.start + turn + stop.count && stop.start + turn < end {
                    return "replaces a stop of the loop"
                }
            }
        case .patch:
            if kind != .ordinary && kind != .rare { return "only a branch can be spirited" }
            guard let f0, let f1, let rect, let feather else { return "a patch needs f0, f1, rect and feather" }
            guard (0..<n).contains(f0), f1 > f0, f1 <= f0 + n, clip.frameCount == f1 - f0 else {
                return "f0..<f1 must start inside the loop, last at most one loop and match frameCount"
            }
            guard rect.x >= 0, rect.y >= 0, rect.width > 0, rect.height > 0, [rect.x, rect.y, rect.width, rect.height].allSatisfy({ $0 % 2 == 0 }),
                  rect.x + rect.width <= loop.media.width ?? .max, rect.y + rect.height <= loop.media.height ?? .max else {
                return "rect must use even pixels inside the loop's picture"
            }
            guard feather >= 0, 2 * feather <= min(rect.width, rect.height) else { return "feather must fit twice into rect" }
            if clip.media.status == .available, clip.media.width != rect.width || clip.media.height != rect.height {
                return "media size differs from rect"
            }
        }
        return nil
    }
}

/// What the host allows right now.
public struct EventPolicy: Hashable, Sendable {
    /// Scheduled events of any form.
    public var occasional = true
    /// Stronger acceleration, scheduled or cued.
    public var spirited = true
    /// Events tied to a date.
    public var calendar = true
    public var birthday: Birthday?
    public var pace = EventPace.normal
    public init() {}
}

/// One event placed in a block of whole loop cycles. Frames count from the start of the block.
struct PlacedEvent: Hashable, Sendable {
    let segment: Segment
    let spec: EventSpec
    /// Shown from this frame up to `end`, in real playback time.
    let start: Int
    /// The same instant measured along the loops.
    let content: Int
    let covered: Int
    var end: Int { start + segment.frameCount }
    /// Frames the loops arrive later than without it. Always 0 for a patch.
    var shift: Int { segment.frameCount - covered }
}

/// Fills one block with events so that the loops still end exactly where the block ends.
///
/// A branch whose clip is longer or shorter than the piece of loop it replaces moves the loops by `shift` frames. The shifts of
/// a block therefore add up to nothing or, with a single loop, to whole loops: one loop more or fewer is then played.
struct EventBlock {
    private var gap: ClosedRange<Double> { policy.pace.gap }
    /// A cued acceleration comes within this time, whatever the pace.
    static let cueSeconds = 180.0
    /// Quiet time after an arrival's join and before the tunnel.
    static let clear = 12.0
    static let majorGap = 720.0

    struct Clock { let date: CivilDate, hour: Double; var southern = false }

    let rate: Double
    let loops: [Segment]
    /// Loop index of every pass in the block and one cycle beyond it.
    let passes: [Int]
    let length: Int
    /// Usable event clips of this visit; light, weather and loop already match.
    let pool: [Segment]
    let policy: EventPolicy
    let clock: (_ frame: Int) -> Clock
    let random: (_ name: String, _ salt: Int) -> StableRandom
    /// Event that opens this block and the next one, so the last of one never equals the first of the other.
    let opener: String?
    let nextOpener: String?
    /// Odds of a rare event whose pack states none; nil leaves it to the rarity classes.
    var rareChance: Double?
    /// Frame at which the visit itself begins, when that is later than a whole slot before the end.
    var begins = 0
    /// Chapters: the stretches of road in this block in place of `passes`, which always start a loop at frame 0.
    var spans: [Span]?
    struct Span { let loop: Int, begin: Int, from: Int, to: Int }

    static func odds(_ e: EventSpec, _ rareChance: Double?) -> Double? { e.chance ?? (e.rarity == .rare && !e.secret ? rareChance : nil) }
    private func odds(_ e: EventSpec) -> Double? { Self.odds(e, rareChance) }

    private var first: Int { spans != nil ? begins : max(max(0, length - frames(RouteSchedule.slotSeconds)) + frames(RouteSchedule.arrivalJoinSeconds), begins) }
    private var last: Int { length - frames(Self.clear) }
    private func frames(_ seconds: Double) -> Int { Int((seconds * rate).rounded()) }
    private func covered(_ s: Segment) -> Int { s.event!.covered(loopFrames: loops.first { $0.id == s.event!.loop }!.frameCount) }

    static func allows(_ e: EventSpec, _ now: Clock, _ policy: EventPolicy, cue: Bool = false) -> Bool {
        if e.kind == .spirited, !policy.spirited { return false }
        // The brief keeps evenings and nights calm. A cue from the person at the Mac may still ask for it.
        if e.kind == .spirited, !cue, !(5..<20).contains(now.hour) { return false }
        if let hours = e.hours, !hours.contains(now.hour) { return false }
        if !e.months.isEmpty, !e.months.contains(now.date.month) { return false }
        if let o = e.occasion, !policy.calendar || !o.includes(now.date, hour: now.hour, birthday: policy.birthday, southern: now.southern) { return false }
        if !e.moon.isEmpty, !e.moon.contains(WorldClock.moonPhase(date: now.date, hour: now.hour)) { return false }
        if !e.seasons.isEmpty, !e.seasons.contains(WorldClock.season(date: now.date, southern: now.southern)) { return false }
        return true
    }

    /// Candidate that can stand on either side of a block boundary. Nil when there is no real choice.
    static func opener(_ pool: [Segment], loops: [Segment], at clock: (Double) -> Clock, _ policy: EventPolicy, _ random: StableRandom,
                       rareChance: Double? = nil) -> String? {
        guard policy.occasional else { return nil }
        let free = pool.filter { s in
            guard let e = s.event, !e.isMajor, odds(e, rareChance) == nil, let loop = loops.first(where: { $0.id == e.loop }) else { return false }
            return e.covered(loopFrames: loop.frameCount) == s.frameCount
                && [60, 180, 360, 600].allSatisfy { allows(e, clock($0), policy) }
        }
        guard free.count > 1 else { return nil }
        var random = random
        return free[random.int(below: free.count)].id
    }

    func plan() -> [PlacedEvent] {
        guard policy.occasional, !pool.isEmpty else { return [] }
        return fill([], salt: 0) ?? []
    }

    /// `plan` with a spirited clip at the first exit after frame `now`; nil when none fits or the loops could not land on time.
    func plan(_ base: [PlacedEvent], cue id: String, now: Int) -> [PlacedEvent]? {
        guard policy.spirited, let s = pool.first(where: { $0.id == id }), let e = s.event else { return nil }
        let before = base.filter { $0.start <= now }
        guard before.last?.segment.id != id else { return nil }
        let from = max(now + frames(2), (before.map(\.end).max() ?? first) + frames(20))
        guard let placed = place(s, after: from, target: from, until: from + frames(Self.cueSeconds), shift: shift(before)),
              placed.end <= length - frames(240), Self.allows(e, clock(placed.start), policy, cue: true),
              !tooSoon(s, placed.start, before) else { return nil }
        return fill(before + [placed], salt: now + 1)
    }

    private func shift(_ list: [PlacedEvent]) -> Int { list.reduce(0) { $0 + $1.shift } }

    private func fill(_ prefix: [PlacedEvent], salt: Int) -> [PlacedEvent]? {
        let pool = policy.occasional ? self.pool : []
        let moving = Set(pool.map { $0.frameCount - covered($0) }).subtracting([0])
        let modulus = loops.count == 1 ? loops[0].frameCount : 1 << 16
        // Fewest further events that bring a shift back to nothing.
        var cost = [Int: Int](), edge = [0]
        cost[0] = 0
        while !moving.isEmpty, !edge.isEmpty {
            var following: [Int] = []
            for r in edge where cost[r]! < 40 {
                for s in moving {
                    let p = Num.wrap(r - s, modulus)
                    if cost[p] == nil { cost[p] = cost[r]! + 1; following.append(p) }
                }
            }
            edge = following
        }
        func price(_ shift: Int) -> Int { cost[Num.wrap(shift, modulus)] ?? .max }

        if !moving.isEmpty {
            for attempt in 0..<12 {
                if let list = draw(prefix, pool, salt: salt &* 16 + attempt, price) { return list }
            }
        }
        // Clips that take exactly as long as the loop they replace always fit.
        return draw(prefix, pool.filter { $0.frameCount == covered($0) }, salt: salt &* 16 + 15) { Num.wrap($0, modulus) == 0 ? 0 : .max }
    }

    private func draw(_ prefix: [PlacedEvent], _ pool: [Segment], salt: Int, _ price: (Int) -> Int) -> [PlacedEvent]? {
        var list = prefix
        var ordinary = random("events", salt), rare = random("rare", salt)
        var from = prefix.map(\.end).max() ?? first
        let shortest = frames(gap.lowerBound), longest = frames(policy.pace.latest)
        let memory = min(3, max(0, pool.filter { !$0.event!.isMajor }.count - 1))
        // Every second event at the widest spacing is what can be relied on for corrections.
        let step = 2 * (longest + (pool.map(\.frameCount).max() ?? 0))

        while from + shortest < last {
            let wait = frames(ordinary.uniform(in: gap)), pick = ordinary.uniform(), company = ordinary.uniform()
            let tier = rare.uniform(), rolls = pool.map { odds($0.event!) == nil ? 1 : rare.uniform() }
            let shifted = shift(list)
            let opening = list.isEmpty && opener != nil && from < first + frames(600)

            var options: [(segment: Segment, placed: PlacedEvent, roll: Double)] = []
            for (i, s) in pool.enumerated() {
                let e = s.event!
                if opening ? s.id != opener : s.id == list.last?.segment.id { continue }
                guard let p = place(s, after: from + shortest, target: from + wait, until: from + longest, shift: shifted), p.end <= last,
                      Self.allows(e, clock(p.start), policy), !tooSoon(s, p.start, list),
                      price(shifted + p.shift) <= max(0, last - p.end) / step else { continue }
                if e.isMajor {
                    // Half the pause at either end also keeps major events apart across blocks.
                    guard p.start >= first + frames(Self.majorGap / 2), p.end <= length - frames(Self.majorGap / 2),
                          !list.contains(where: { $0.segment.id == s.id || ($0.spec.isMajor && p.start - $0.end < frames(Self.majorGap)) })
                    else { continue }
                }
                if e.isCrash, list.contains(where: { $0.spec.isCrash }) { continue }
                options.append((s, p, rolls[i]))
            }
            guard let chosen = choose(options, tier: tier, pick: pick, recent: Set(list.suffix(memory).map(\.segment.id))) else {
                // This opportunity passes unused.
                if price(shifted) > max(0, last - from - wait) / step { return nil }
                from += wait
                continue
            }
            list.append(chosen)
            from = chosen.end
            if company < 0.25, chosen.spec.form == .patch, !chosen.spec.isMajor,
               let second = companion(chosen, options.map(\.segment), list, shifted, pick) {
                list.append(second)
                from = max(from, second.end)
            }
        }
        if list.count > max(1, prefix.count), let end = list.last, end.segment.id == nextOpener, end.shift == 0 { list.removeLast() }
        return price(shift(list)) == 0 ? list : nil
    }

    private func choose(_ options: [(segment: Segment, placed: PlacedEvent, roll: Double)], tier: Double, pick: Double,
                        recent: Set<String>) -> PlacedEvent? {
        // Events with their own chance come first, the least likely one leading.
        let lucky = options.filter { o in odds(o.segment.event!).map { o.roll < $0 } ?? false }
        if let o = lucky.min(by: { odds($0.segment.event!)! < odds($1.segment.event!)! }) { return o.placed }
        let shared = options.filter { odds($0.segment.event!) == nil }
        let fresh = shared.filter { !recent.contains($0.segment.id) }
        var edge = 0.0, wanted = EventRarity.common
        for r in EventRarity.allCases.reversed() {
            edge += r.share
            if tier < edge { wanted = r; break }
        }
        let falling = EventRarity.allCases.reversed().drop { $0 != wanted }
        for pool in [fresh, shared] {
            for r in Array(falling) + (wanted == .common ? [.uncommon] : []) {
                let same = pool.filter { $0.segment.event!.rarity == r }
                if !same.isEmpty { return same[min(same.count - 1, Int(pick * Double(same.count)))].placed }
            }
        }
        return nil
    }

    /// A second patch elsewhere in the picture, starting while the first one runs.
    private func companion(_ a: PlacedEvent, _ pool: [Segment], _ list: [PlacedEvent], _ shifted: Int, _ pick: Double) -> PlacedEvent? {
        let recent = Set(list.suffix(3).map(\.segment.id))
        let found = pool.compactMap { s -> PlacedEvent? in
            guard let e = s.event, e.form == .patch, !e.isMajor, odds(e) == nil, !recent.contains(s.id), !e.rect!.intersects(a.spec.rect!),
                  let p = place(s, after: a.start + 1, target: a.start + 1, until: a.end - 1, shift: shifted), p.end <= last,
                  Self.allows(e, clock(p.start), policy), !tooSoon(s, p.start, list),
                  !(e.isCrash && list.contains { $0.spec.isCrash }) else { return nil }
            return p
        }
        return found.isEmpty ? nil : found[min(found.count - 1, Int(pick * Double(found.count)))]
    }

    private func tooSoon(_ s: Segment, _ start: Int, _ list: [PlacedEvent]) -> Bool {
        list.last { $0.segment.id == s.id }.map { Double(start - $0.end) < s.event!.minimumGap * rate } ?? false
    }

    /// Place at the first pass of its frame from `target` on, or else the last one from `after` on.
    private func place(_ s: Segment, after: Int, target: Int, until: Int, shift: Int) -> PlacedEvent? {
        let e = s.event!
        var begin = 0, found: PlacedEvent?
        if let spans {
            let n = e.start, length = s.frameCount
            for x in spans where loops[x.loop].id == e.loop && n >= x.from && n + length <= x.to {
                let start = x.begin + n - x.from
                if start > until { break }
                if start < after { continue }
                found = PlacedEvent(segment: s, spec: e, start: start, content: start, covered: length)
                if start >= target { break }
            }
            return found
        }
        for i in passes {
            let loop = loops[i]
            defer { begin += loop.frameCount }
            let start = begin + e.start + shift
            if start > until { break }
            guard loop.id == e.loop, start >= after else { continue }
            let length = e.covered(loopFrames: loop.frameCount)
            // Another loop follows the seam, so an event may only run across it when there is one loop.
            if loops.count > 1, e.start + length > loop.frameCount { continue }
            found = PlacedEvent(segment: s, spec: e, start: start, content: begin + e.start, covered: length)
            if start >= target { break }
        }
        return found
    }
}
