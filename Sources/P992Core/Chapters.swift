import Foundation

/// Where a chapter belongs on its place's route. Chapters are ordinary films that do not repeat: each begins and ends somewhere else.
public struct ChapterSpec: Hashable, Codable, Sendable {
    /// Position on the route, from 1. Chapters with the same number are versions of one stretch, for example wet and dry.
    public var order: Int
    public var title: String
    /// Filming order across all places, 1 first. The app does not use it.
    public var priority: Int
    /// The frame after the last one is the first frame of the chapter with the next number (the last number is followed by the first).
    public var joinsNext: Bool
    /// The frame after the last one is the first frame of the place's departure clip.
    public var joinsDeparture: Bool
    /// This chapter's frame that follows the last frame of the place's arrival clip.
    public var arrivalFrame: Int?
    /// Straight, even stretches in which a slow dissolve is noticed least.
    public var calm: [FrameInterval]

    public init(order: Int, title: String, priority: Int = 50, joinsNext: Bool = false, joinsDeparture: Bool = false,
                arrivalFrame: Int? = nil, calm: [FrameInterval] = []) {
        self.order = order; self.title = title; self.priority = priority; self.joinsNext = joinsNext
        self.joinsDeparture = joinsDeparture; self.arrivalFrame = arrivalFrame; self.calm = calm
    }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        self.init(order: try c.decode(Int.self, forKey: .order), title: try c.decode(String.self, forKey: .title),
                  priority: try c.decodeIfPresent(Int.self, forKey: .priority) ?? 50,
                  joinsNext: try c.decodeIfPresent(Bool.self, forKey: .joinsNext) ?? false,
                  joinsDeparture: try c.decodeIfPresent(Bool.self, forKey: .joinsDeparture) ?? false,
                  arrivalFrame: try c.decodeIfPresent(Int.self, forKey: .arrivalFrame),
                  calm: try c.decodeIfPresent([FrameInterval].self, forKey: .calm) ?? [])
    }
}

/// A short clip of a tunnel or underpass that stands in where the road between two chapters has not been filmed.
public struct BridgeSpec: Hashable, Codable, Sendable {
    /// Chapter whose last frame this clip continues exactly. Nil: any chapter, with a dissolve.
    public var after: String?
    /// Chapter whose first frame follows this clip exactly. Nil: any chapter, with a dissolve.
    public var before: String?
    /// Frames spent under the roof, for the sound.
    public var inside: FrameInterval?
    public init(after: String? = nil, before: String? = nil, inside: FrameInterval? = nil) {
        self.after = after; self.before = before; self.inside = inside
    }
}

/// The whole route as planned, filmed or not.
public struct RoutePlan: Hashable, Codable, Sendable {
    public var chapters: Int
    public var title: String?
    public init(chapters: Int, title: String? = nil) { self.chapters = chapters; self.title = title }
}

/// A chapter that is on screen at a known time. The rest of a visit is planned around it when the plan itself has to change,
/// for example because a new chapter was installed.
public struct ChapterAnchor: Hashable, Sendable {
    public let locationID: String
    public let segmentID: String
    /// When its frame 0 plays or would have played.
    public let origin: Date
    /// When the plan changed. Everything before stays as it was.
    public let since: Date
    public init(locationID: String, segmentID: String, origin: Date, since: Date) {
        self.locationID = locationID; self.segmentID = segmentID; self.origin = origin; self.since = since
    }
}

/// How a chapter or bridge lies in the plan.
public struct ChapterCue: Hashable, Sendable {
    /// Media frames shown, `from..<to`. Under a dissolve the clip runs on past `to`.
    public let from: Int
    public let to: Int
    /// Seconds of dissolve from the clip before; 0 is an exact cut.
    public let dissolve: Double
    /// Clip that comes before in the plan.
    public let after: String?
}

/// Chapters laid end to end, in whole frames.
///
/// A visit ends exactly where the departure begins, so it is laid from that end backwards in route order. It opens somewhere
/// else every day: a second row starts at a drawn point of the route, and at one later joint, chosen where it shows least, the
/// opening gives way to the row that ends on time. Every other joint is the route's own.
struct ChapterRow {
    static let dissolveSeconds = RouteSchedule.dissolveSeconds
    /// Shortest useful stay in a chapter.
    static let staySeconds = 20.0

    struct Item: Hashable {
        /// Index into `clips`.
        var clip: Int
        var begin: Int
        var from: Int
        var to: Int
        /// Frames during which the clip before runs on underneath.
        var lead: Int
        var end: Int { begin + to - from }
    }

    let clips: [Segment]
    let chapterCount: Int
    let rate: Double
    let dissolve: Int
    let stay: Int
    private let routeLength: Int?
    private(set) var items: [Item] = []
    private(set) var length = 0

    /// - Parameter chapters: one version of each stretch, in route order.
    init(chapters: [Segment], bridges: [Segment], route: RoutePlan?) {
        clips = chapters + bridges
        chapterCount = chapters.count
        rate = chapters[0].frameRate.value
        dissolve = Int((Self.dissolveSeconds * rate).rounded())
        stay = Int((Self.staySeconds * rate).rounded())
        routeLength = route?.chapters
    }

    // MARK: Joints

    private func spec(_ i: Int) -> ChapterSpec { clips[i].chapter! }

    func isExact(_ a: Int, _ b: Int) -> Bool {
        guard spec(a).joinsNext, clips[a].seam == clips[b].seam else { return false }
        return spec(b).order == spec(a).order + 1 || (spec(a).order == routeLength && spec(b).order == 1)
    }

    private func isCalm(_ i: Int, _ frame: Int) -> Bool { spec(i).calm.contains { $0.start <= frame && frame + dissolve <= $0.end } }

    /// Frame at which a chapter without an exact successor is left: the last calm moment of its final seconds.
    func exit(_ i: Int) -> Int {
        let last = clips[i].frameCount - dissolve, reach = min(stay, clips[i].frameCount / 4)
        let calm = spec(i).calm.map { min(last, $0.end - dissolve) - max(0, $0.start) >= 0 ? min(last, $0.end - dissolve) : -1 }.max() ?? -1
        return calm >= last - reach ? calm : last
    }

    /// Frame at which a chapter without an exact predecessor is entered.
    func entry(_ i: Int) -> Int {
        let reach = min(stay / 2, clips[i].frameCount / 4)
        let calm = spec(i).calm.filter { $0.count >= dissolve }.map { max(0, $0.start) }.min() ?? 0
        return calm <= reach ? calm : 0
    }

    private struct Joint { var to: Int, bridge: Item?, from: Int, lead: Int }

    private func joint(_ a: Int, _ b: Int) -> Joint {
        if a != b || chapterCount == 1, isExact(a, b) { return Joint(to: clips[a].frameCount, bridge: nil, from: 0, lead: 0) }
        var best: (score: Int, index: Int)?
        for i in clips.indices.dropFirst(chapterCount) {
            let s = clips[i].bridge!
            guard s.after == nil || s.after == clips[a].id, s.before == nil || s.before == clips[b].id else { continue }
            let score = (s.after == nil ? 0 : 1) + (s.before == nil ? 0 : 1)
            if best == nil || score > best!.score { best = (score, i) }
        }
        guard let i = best?.index else { return Joint(to: exit(a), bridge: nil, from: entry(b), lead: dissolve) }
        let s = clips[i].bridge!, n = clips[i].frameCount
        return Joint(to: s.after == nil ? exit(a) : clips[a].frameCount,
                     bridge: Item(clip: i, begin: 0, from: 0, to: s.before == nil ? n - dissolve : n, lead: s.after == nil ? dissolve : 0),
                     from: s.before == nil ? entry(b) : 0, lead: s.before == nil ? dissolve : 0)
    }

    private func next(_ i: Int) -> Int { (i + 1) % chapterCount }
    private func previous(_ i: Int) -> Int { (i + chapterCount - 1) % chapterCount }

    // MARK: Rows

    /// Route order from a chapter whose media frame `from` plays at `begin`, until `end` is covered.
    private func forward(_ first: Int, from: Int, begin: Int, until end: Int) -> [Item] {
        var out: [Item] = [], here = Item(clip: first, begin: begin, from: from, to: 0, lead: 0)
        while true {
            let j = joint(here.clip, next(here.clip))
            here.to = max(here.from + 1, j.to)
            out.append(here)
            if here.end >= end { return out }
            var at = here.end
            if var b = j.bridge { b.begin = at; out.append(b); at = b.end }
            here = Item(clip: next(here.clip), begin: at, from: j.from, to: 0, lead: j.lead)
        }
    }

    /// Route order that leaves `last` at its frame `to` exactly at `end`, reaching back to frame 0.
    private func backward(_ last: Int, to: Int, end: Int) -> [Item] {
        var out: [Item] = [], clip = last, to = to, end = end
        while true {
            let p = previous(clip), j = joint(p, clip)
            let here = Item(clip: clip, begin: end - (to - j.from), from: j.from, to: to, lead: j.lead)
            out.append(here)
            if here.begin <= 0 { break }
            end = here.begin
            if var b = j.bridge { b.begin = end - (b.to - b.from); out.append(b); end = b.begin; if end <= 0 { break } }
            clip = p; to = j.to
        }
        return out.reversed()
    }

    private struct Switch { var at: Int, target: Int, score: Int }

    /// Best joint of `b` at which `a` can give way to it. `late` prefers the last of equals. Nil when none is acceptable.
    private func change(_ a: [Item], _ b: [Item], after: Int, before: Int, late: Bool) -> Switch? {
        var best: Switch?, i = 0
        for (j, g) in b.enumerated() where g.clip < chapterCount && g.begin > after && g.begin <= before {
            while i < a.count - 1, a[i].end <= g.begin { i += 1 }
            let x = a[i], media = x.from + g.begin - x.begin
            guard x.begin <= g.begin, x.clip < chapterCount, x.clip != g.clip || chapterCount == 1,
                  media - x.from >= stay, media + dissolve <= clips[x.clip].frameCount else { continue }
            var score = g.lead > 0 ? 4 : 0
            if isCalm(x.clip, media) { score += 2 }
            if x.clip < g.clip { score += 1 }
            if best == nil || score > best!.score || (late && score == best!.score) { best = Switch(at: g.begin, target: j, score: score) }
        }
        return best
    }

    private func spliced(_ a: [Item], _ b: [Item], _ s: Switch) -> [Item] {
        var out = a.filter { $0.begin < s.at }
        out[out.count - 1].to = out[out.count - 1].from + s.at - out[out.count - 1].begin
        var rest = Array(b[s.target...])
        rest[0].lead = dissolve
        return out + rest
    }

    /// - Parameters:
    ///   - length: frames from the start of the visit to the departure.
    ///   - departs: whether a departure clip follows. Without one the last chapter dissolves into the next place.
    ///   - anchor: chapter on screen, visit frame of its frame 0, and the visit frame from which the plan may differ.
    mutating func layVisit(length: Int, departs: Bool, random: StableRandom, anchor: (clip: Int, origin: Int, since: Int)? = nil) {
        self.length = length
        var random = random
        let joining = (0..<chapterCount).filter { departs && spec($0).joinsDeparture }
        let ends = joining.isEmpty ? Array(0..<chapterCount) : joining
        let last = ends[random.int(below: ends.count)]
        let base = backward(last, to: joining.isEmpty ? exit(last) : clips[last].frameCount, end: length)

        let total = clips[..<chapterCount].reduce(0) { $0 + $1.frameCount }
        /// A row that starts anywhere on the route at visit frame `begin`.
        func drawn(_ begin: Int) -> [Item] {
            var at = random.int(below: total), clip = 0
            while at >= clips[clip].frameCount { at -= clips[clip].frameCount; clip += 1 }
            // Enough behind for a dissolve out of the arrival, enough ahead for a proper stay.
            return forward(clip, from: max(dissolve, min(at, exit(clip) - stay)), begin: begin, until: length)
        }
        let quiet = length - max(stay, min(Int(600 * rate), length / 5))
        var best: (score: Int, row: [Item])?

        if let anchor, anchor.origin + clips[anchor.clip].frameCount > anchor.since {
            let held = forward(anchor.clip, from: 0, begin: anchor.origin, until: length)
            let since = max(anchor.since, anchor.origin)
            // Nothing to change when the running chapter is where the plan has it anyway.
            if let i = base.firstIndex(where: { $0.clip == anchor.clip && $0.begin - $0.from == anchor.origin }) {
                best = (100, held.prefix(1).map { var x = $0; x.to = base[i].to; return x } + base[(i + 1)...])
            } else {
                if let s = change(held, base, after: since, before: length - stay, late: true) { best = (s.score + 1, spliced(held, base, s)) }
                for _ in 0..<24 where (best?.score ?? 0) < 7 {
                    let middle = drawn(since)
                    guard let s = change(held, middle, after: since, before: length - 2 * stay, late: false) else { continue }
                    let first = spliced(held, middle, s)
                    guard let e = change(first, base, after: s.at + stay, before: length - stay, late: true) else { continue }
                    let score = min(s.score, e.score)
                    if best == nil || score > best!.score { best = (score, spliced(first, base, e)) }
                }
                if best == nil {
                    // Too little time left for a proper change: finish this chapter and go on with the row that ends on time.
                    let end = held[0].end
                    if end >= length { best = (0, [held[0]]) } else {
                        var rest = base.filter { $0.end > end }
                        if rest[0].begin < end { rest[0].from += end - rest[0].begin; rest[0].begin = end }
                        rest[0].lead = min(dissolve, rest[0].from)
                        best = (0, [held[0]] + rest)
                    }
                }
            }
        } else {
            for _ in 0..<24 {
                let opening = drawn(0)
                let s = change(opening, base, after: 0, before: quiet, late: true) ?? change(opening, base, after: 0, before: length - stay, late: true)
                guard let s else { continue }
                if best == nil || s.score > best!.score { best = (s.score, spliced(opening, base, s)) }
            }
        }
        items = trimmed(best?.row ?? base, to: length)
    }

    /// Cuts what lies before the start and after the end of the visit.
    private func trimmed(_ row: [Item], to length: Int) -> [Item] {
        var out = row.filter { $0.end > 0 && $0.begin < length }
        if let x = out.first, x.begin < 0 { out[0].from -= x.begin; out[0].begin = 0; out[0].lead = 0 }
        if let x = out.last, x.end > length { out[out.count - 1].to -= x.end - length }
        return out
    }

    /// One turn of the route for a place that is never left, beginning with chapter `first` at its frame 0 (or `entry`). It repeats for ever.
    mutating func layCircuit(first: Int) {
        items = []
        var at = 0, clip = first
        for _ in 0..<chapterCount {
            let before = joint(previous(clip), clip), j = joint(clip, next(clip))
            let here = Item(clip: clip, begin: at, from: before.from, to: j.to, lead: before.lead)
            items.append(here)
            at = here.end
            if var b = j.bridge { b.begin = at; items.append(b); at = b.end }
            clip = next(clip)
        }
        length = at
    }

    func index(at frame: Int) -> Int {
        var lo = 0, hi = items.count - 1
        while lo < hi { let mid = (lo + hi + 1) / 2; if items[mid].begin <= frame { lo = mid } else { hi = mid - 1 } }
        return lo
    }
}
