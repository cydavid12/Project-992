import Foundation
import XCTest
@testable import P992Core

func chapter(_ order: Int, seconds: Int, joins: Bool = true, leaves: Bool = false, arrival: Int? = nil, id: String? = nil, weather: [WeatherKind] = [],
             seam: String? = "street", calm: [FrameInterval] = []) -> Segment {
    var s = clip(id ?? String(format: "ch%02d", order), .chapter, seconds: seconds, seam: seam, weather: weather)
    s.chapter = ChapterSpec(order: order, title: "Stretch \(order)", joinsNext: joins, joinsDeparture: leaves, arrivalFrame: arrival, calm: calm)
    return s
}
func bridge(_ id: String, seconds: Int = 10, after: String? = nil, before: String? = nil) -> Segment {
    var s = clip(id, .bridge, seconds: seconds)
    s.bridge = BridgeSpec(after: after, before: before)
    return s
}
let halves = [clip("out", .departure, seconds: 12), clip("in", .arrival, seconds: 12)]
/// Uneven lengths of one to five minutes.
func route(_ n: Int, leaving: Int? = nil) -> [Segment] { (1...n).map { chapter($0, seconds: 61 + ($0 * 97) % 239, leaves: $0 == leaving) } }

final class ChapterTests: XCTestCase {
    let schedule = RouteSchedule()

    func at(_ p: PlaybackPlanner, _ date: Date, _ zone: TimeZone = utc) -> (SchedulePosition, PlaybackMoment?) {
        let pos = schedule.position(at: date, timeZone: zone, playable: p.playableLocationIDs)
        return (pos, p.moment(at: pos))
    }

    /// Walks from joint to joint and checks every announced successor, the exact departure, route order and repeats.
    @discardableResult
    func walk(_ p: PlaybackPlanner, from start: Date, seconds: Double, _ zone: TimeZone, _ note: String) throws -> (starts: [String: Set<String>], jumps: Int, visits: Int) {
        var t = 0.0, last: PlaybackMoment?, starts: [String: Set<String>] = [:], jumps = 0, visits = 0
        while t < seconds {
            let (pos, found) = at(p, start.addingTimeInterval(t), zone)
            let m = try XCTUnwrap(found, note), n = p.library.manifest(m.locationID)!.playableChapters.count
            if m.segment.kind == .chapter || m.segment.kind == .bridge {
                let c = try XCTUnwrap(m.chapter)
                XCTAssertEqual(m.locationID, pos.locationID, note)
                XCTAssertTrue((c.from..<c.to).contains(m.frame), "\(note): frame \(m.frame) outside \(c)")
                XCTAssertLessThanOrEqual(c.to, m.segment.frameCount, note)
                // Whatever is dissolved into runs on long enough under the new picture.
                if m.next?.join == .dissolve { XCTAssertGreaterThanOrEqual(m.segment.frameCount - c.to, 60, note) }
                if let before = last, before.locationID == m.locationID, before.segment.kind == .chapter, m.segment.kind == .chapter {
                    if n > 1 { XCTAssertNotEqual(before.segment.id, m.segment.id, "\(note): twice in a row at \(t)") }
                    let a = before.segment.chapter!, b = m.segment.chapter!
                    if c.dissolve == 0 {
                        XCTAssertTrue(a.joinsNext, note)
                        XCTAssertEqual(before.chapter!.to, before.segment.frameCount, note)
                        XCTAssertEqual(c.from, 0, note)
                    }
                    let inOrder = p.library.manifest(m.locationID)!.playableChapters.map { $0.chapter!.order }
                    let next = inOrder[(inOrder.firstIndex(of: a.order)! + 1) % n]
                    if next != b.order { jumps += 1 }
                }
            }
            if last?.locationID != m.locationID || last?.segment.kind == .arrival {
                if m.segment.kind == .chapter { visits += 1; starts[m.locationID, default: []].insert("\(m.segment.id) \(m.frame)") }
            }
            last = m
            guard let next = m.next else { t += pos.secondsUntilTransition + 1e-3; continue }
            XCTAssertGreaterThan(next.startsIn, 0, note)
            t += next.startsIn + 2e-3
            let (_, then) = at(p, start.addingTimeInterval(t), zone)
            XCTAssertEqual(then?.segment.id, next.segment.id, "\(note) at \(t)")
            XCTAssertEqual(try XCTUnwrap(then).phase, next.phase, accuracy: 0.01, "\(note) at \(t)")
            if next.segment.kind == .departure {
                let left = schedule.position(at: start.addingTimeInterval(t - 2e-3), timeZone: zone, playable: p.playableLocationIDs).secondsUntilTransition
                XCTAssertEqual(left, RouteSchedule.tunnelSeconds, accuracy: 1e-3, "\(note): leaves on time")
                if m.segment.chapter!.joinsDeparture { XCTAssertEqual(next.join, .seamless, note); XCTAssertEqual(m.chapter!.to, m.segment.frameCount, note) }
            }
        }
        return (starts, jumps, visits)
    }

    func testEveryCountOverDaysIncludingBothClockChanges() throws {
        for n in [1, 2, 3, 5, 20] {
            for (tunnels, leaving) in [(true, Optional(max(1, n / 2))), (true, nil), (false, nil)] {
                let p = planner(RouteSchedule.defaultOrder.map { pack($0, route(n, leaving: leaving) + (tunnels ? halves : [])) })
                // 14 March 2027 loses an hour, 7 November 2027 gains one.
                for (month, day) in [(3, 13), (11, 6)] {
                    let r = try walk(p, from: instant(2027, month, day, 12, 0, 0, newYork), seconds: 2 * 86_400, newYork, "\(n) chapters, tunnels \(tunnels), \(month)")
                    XCTAssertLessThanOrEqual(r.jumps, r.visits + 1, "at most one jump off the route a visit")
                }
            }
        }
    }

    func testMissingChaptersAreBridged() throws {
        let all = route(20, leaving: 9)
        for gone in [[4], [1, 20], [2, 3, 4, 5, 6, 7], Array(1...20).filter { ![3, 9, 17].contains($0) }, Array(1...19)] as [[Int]] {
            var here = all.filter { !gone.contains($0.chapter!.order) }
            // A chapter that is listed but not filmed is the same as one that is not listed.
            here += all.filter { gone.first == $0.chapter!.order }.map { var s = $0; s.media = .missing; return s }
            try walk(planner(RouteSchedule.defaultOrder.map { pack($0, here + halves) }), from: instant(2027, 6, 1, 0, 0), seconds: 86_400, utc, "without \(gone)")
        }
        // The tunnel clip made for the gap is used there exactly and nowhere else; a general one is used at any gap.
        let some = [1, 2, 4, 5].map { all[$0 - 1] }
        for (b, exact) in [(bridge("under", after: "ch02", before: "ch04"), true), (bridge("any"), false)] {
            let p = planner([pack("new-york", some + [b] + halves), pack("miami", route(3) + halves)])
            var seen: Set<[String]> = []
            var last = ""
            for s in stride(from: 0.0, to: 8600, by: 3) {
                let m = try XCTUnwrap(at(p, instant(2027, 6, 1, 19, 12, s)).1)
                if m.segment.kind == .bridge { XCTAssertEqual(m.chapter?.dissolve, exact ? 0 : 2); seen.insert([last, m.next!.segment.id]) }
                if m.segment.kind == .chapter { last = m.segment.id }
            }
            XCTAssertTrue(seen.contains(["ch02", "ch04"]))
            XCTAssertEqual(seen.count == 1, exact)
        }
    }

    func testStartsVaryByDayAndSeedAndAreRepeatable() throws {
        for n in [1, 2, 5, 20] {
            let packs = RouteSchedule.defaultOrder.map { pack($0, route(n, leaving: 1) + halves) }
            func first(_ seed: UInt64, _ day: Int) -> String {
                let m = at(planner(packs, seed: seed), instant(2027, 1, 1, 19, 12, 1).addingTimeInterval(Double(day) * 86_400)).1!
                return "\(m.segment.id) \(m.frame)"
            }
            let days = (0..<30).map { first(7, $0) }
            XCTAssertEqual(days, (0..<30).map { first(7, $0) }, "a relaunch lands on the same frame")
            XCTAssertGreaterThan(Set(days).count, 25, "\(n) chapters")
            XCTAssertNotEqual(days, (0..<30).map { first(8, $0) })
            if n == 20 { XCTAssertGreaterThan(Set(days.map { $0.prefix(4) }).count, 9) }
        }
        // An hour of route is really driven: most stretches are seen in every visit.
        let p = planner([pack("new-york", route(20, leaving: 9) + halves), pack("miami", route(3) + halves)])
        var seen: Set<String> = []
        for s in stride(from: 0.0, to: 8600, by: 20) { seen.insert(at(p, instant(2027, 6, 1, 19, 12, s)).1!.segment.id) }
        XCTAssertGreaterThanOrEqual(seen.filter { $0.hasPrefix("ch") }.count, 18)
    }

    func testAPlaceThatFillsSeveralSlotsKeepsItsPlan() throws {
        // Two places installed: each covers the slots of those without media, so a visit lasts many hours.
        let p = planner([pack("miami", route(5, leaving: 2) + halves), pack("tokyo", route(4) + halves)])
        try walk(p, from: instant(2027, 3, 13, 0, 0, 0, berlin), seconds: 3 * 86_400, berlin, "merged slots")
        // One place: no change ever comes, the circuit just repeats.
        try walk(planner([pack("miami", route(5) + halves)]), from: instant(2027, 3, 13, 0, 0, 0, berlin), seconds: 86_400, berlin, "alone")
    }

    func testClosedRouteNeedsNoDissolveAtItsEnd() throws {
        var m = pack("miami", (1...4).map { chapter($0, seconds: 90) })
        m.route = RoutePlan(chapters: 4)
        func joins(_ m: LocationManifest) -> Set<Join> {
            let p = planner([m])
            return Set((0..<360).map { at(p, instant(2027, 6, 1, 14, 30, Double($0))).1!.next!.join })
        }
        XCTAssertEqual(joins(m), [.seamless])
        m.route = RoutePlan(chapters: 9)
        XCTAssertEqual(joins(m), [.seamless, .dissolve], "5 to 9 are not filmed")
        m.segments[1].seam = "wet"
        m.route = RoutePlan(chapters: 4)
        XCTAssertTrue(joins(m).contains(.dissolve), "versions that do not match are not cut together")
    }

    func testAnchorKeepsTheChapterOnScreenAndStillLeavesOnTime() throws {
        let old = planner([pack("new-york", [1, 2, 5, 6].map { route(20)[$0 - 1] } + halves), pack("miami", route(3) + halves)])
        let new = planner([pack("new-york", route(20, leaving: 9) + halves), pack("miami", route(3) + halves)])
        for minutes in stride(from: 1.0, to: 140, by: 7) {
            let now = instant(2027, 6, 1, 19, 12, minutes * 60), before = at(old, now).1!
            let a = ChapterAnchor(locationID: "new-york", segmentID: before.segment.id, origin: now.addingTimeInterval(-before.phase), since: now)
            var t = 0.0, last = before.segment.id, clips = 0
            while true {
                let pos = schedule.position(at: now.addingTimeInterval(t), timeZone: utc, playable: new.playableLocationIDs)
                let m = try XCTUnwrap(new.moment(at: pos, anchor: a))
                if t == 0 { XCTAssertEqual(m.segment.id, before.segment.id); XCTAssertEqual(m.frame, before.frame) }
                else if m.segment.kind == .chapter { XCTAssertNotEqual(m.segment.id, last, "after \(minutes) min") }
                last = m.segment.id; clips += 1
                let next = try XCTUnwrap(m.next)
                t += next.startsIn + 2e-3
                if next.segment.kind == .departure { XCTAssertEqual(pos.secondsUntilTransition - next.startsIn, 24, accuracy: 1e-3); break }
            }
            XCTAssertGreaterThan(clips, 0)
        }
    }

    func testLockedPlace() throws {
        let p = planner([pack("miami", route(5) + halves), pack("tokyo", [chapter(1, seconds: 80), chapter(2, seconds: 90, arrival: 300)] + halves)])
        let now = instant(2027, 6, 1, 14, 30)
        let pos = schedule.position(at: now, timeZone: utc, playable: p.playableLocationIDs)
        XCTAssertEqual(p.moment(manual: "tokyo", at: pos, landed: now)?.segment.id, "ch02")
        XCTAssertEqual(p.moment(manual: "tokyo", at: pos, landed: now)?.frame, 300, "carries on from the arrival")
        let other = try XCTUnwrap(p.moment(manual: "miami", at: pos, landed: now, visit: 3))
        XCTAssertEqual(other.frame, 60, "two seconds in, for a dissolve out of the arrival")
        XCTAssertGreaterThan(Set((0..<40).map { p.moment(manual: "miami", at: pos, landed: now, visit: $0)!.segment.id }).count, 3)
    }

    func testVersionsFollowTheWeatherAndNoStretchIsLost() throws {
        let segments = [chapter(1, seconds: 60, id: "a-dry", weather: [.clear]), chapter(1, seconds: 70, id: "a-wet", weather: [.rain]), chapter(2, seconds: 80, id: "b-dry", weather: [.clear])]
        for (lock, first) in [(WeatherKind.rain, "a-wet"), (.clear, "a-dry")] {
            let p = planner([pack("tokyo", segments)], lock: lock)
            let ids = Set((0..<200).map { at(p, instant(2027, 6, 1, 22, 0, Double($0))).1!.segment.id })
            XCTAssertEqual(ids, [first, "b-dry"])
        }
    }

    func testEventsLieOnTheirChapterFrames() throws {
        func patch(_ id: String, _ chapter: String, _ f0: Int) -> Segment {
            var m = available
            m.width = 640; m.height = 480
            var s = Segment(id: id, kind: .event, recipe: "Tests/fixture", media: m, frameCount: 150)
            s.event = EventSpec(form: .patch, loop: chapter, f0: f0, f1: f0 + 150, rect: PixelRect(x: 0, y: 0, width: 640, height: 480), feather: 32)
            return s
        }
        let events = [patch("bird", "ch02", 600), patch("train", "ch04", 900), patch("cat", "ch05", 300)]
        let m = pack("new-york", route(5, leaving: 3) + halves + events)
        XCTAssertTrue(ManifestValidator.validate(m).issues.isEmpty, "\(ManifestValidator.validate(m).issues)")
        let p = planner([m, pack("miami", route(3) + halves)])
        var shown: [UInt64: Set<Int>] = [:], ids: Set<String> = []
        for s in stride(from: 0.0, to: 8616, by: 0.5) {
            let now = at(p, instant(2027, 6, 1, 19, 12, s)).1!
            for x in now.patches where x.startsIn <= 0 {
                let e = x.segment.event!
                XCTAssertEqual(now.segment.id, e.loop)
                XCTAssertEqual(Double(now.frame) + x.startsIn * 30, Double(e.f0!), accuracy: 1.01, "bound to the chapter's frame")
                shown[x.key, default: []].insert(now.frame); ids.insert(x.segment.id)
            }
        }
        XCTAssertGreaterThan(shown.count, 15)
        XCTAssertEqual(ids.count, 3)
        // A patch may not run past the end of a chapter, and a branch may not move the chapters after it.
        var late = patch("late", "ch02", route(5)[1].frameCount - 100)
        XCTAssertNotNil(late.event!.problem(late, loop: route(5)[1]))
        late.event = EventSpec(form: .branch, loop: "ch02", exitFrame: 300, rejoinFrame: 460)
        XCTAssertNotNil(late.event!.problem(late, loop: route(5)[1]))
        late.event!.rejoinFrame = 450
        XCTAssertNil(late.event!.problem(late, loop: route(5)[1]))
    }

    func testCuedBranchKeepsTheDepartureOnTime() throws {
        let events = (1...5).map { n -> Segment in
            var s = clip("sprint\(n)", .event, seconds: 10)
            s.event = EventSpec(form: .branch, loop: String(format: "ch%02d", n), kind: .spirited, exitFrame: 900, rejoinFrame: 1200)
            return s
        }
        var p = planner([pack("dubai", route(5, leaving: 3) + halves + events), pack("miami", route(3) + halves)])
        var policy = EventPolicy(); policy.occasional = false
        p.events = policy
        let start = instant(2027, 6, 1, 17, 30)
        XCTAssertTrue(p.cueSpirited(at: at(p, start).0))
        var t = 0.0, met = false
        while true {
            let (pos, m) = at(p, start.addingTimeInterval(t)), next = try XCTUnwrap(m?.next)
            if m!.segment.kind == .event { met = true; XCTAssertEqual(next.phase, 40, accuracy: 0.01) }
            if next.segment.kind == .departure { XCTAssertEqual(pos.secondsUntilTransition - next.startsIn, 24, accuracy: 1e-3); break }
            t += next.startsIn + 2e-3
        }
        XCTAssertTrue(met)
    }

    func testValidationDropsOnlyTheBadChapter() throws {
        var bad = chapter(3, seconds: 90); bad.chapter!.calm = [FrameInterval(start: 2600, count: 200)]
        var m = pack("miami", [chapter(1, seconds: 60), chapter(2, seconds: 20), bad, chapter(5, seconds: 60), bridge("b", seconds: 90), clip("loop")] + halves)
        m.route = RoutePlan(chapters: 4)
        let r = ManifestValidator.validate(m)
        XCTAssertTrue(r.isImportable)
        XCTAssertEqual(r.manifest!.segments.map(\.id), ["ch01", "loop", "out", "in"])
        XCTAssertEqual(r.manifest!.playableRoad.map(\.id), ["ch01"], "chapters take the loop's place")
        let again = try JSONDecoder().decode(LocationManifest.self, from: JSONEncoder().encode(m))
        XCTAssertEqual(again, m)
        // The loop comes back when no chapter can be opened.
        var p = planner([r.manifest!])
        XCTAssertEqual(at(p, instant(2027, 6, 1, 14, 30)).1?.segment.id, "ch01")
        p.markFailed(locationID: "miami", segmentID: "ch01")
        XCTAssertEqual(at(p, instant(2027, 6, 1, 14, 30)).1?.segment.id, "loop")
    }
}
