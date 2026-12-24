import XCTest
@testable import P992Core

final class PlannerTests: XCTestCase {
    let schedule = RouteSchedule()

    func at(_ p: PlaybackPlanner, _ date: Date, _ zone: TimeZone = utc) -> (SchedulePosition, PlaybackMoment?) {
        let pos = schedule.position(at: date, timeZone: zone, playable: p.playableLocationIDs)
        return (pos, p.moment(at: pos))
    }

    func testOneLoopRunsIntoTheTunnelAtItsSeam() throws {
        let p = fullPlanner([clip("a")])
        let end = instant(2027, 1, 15, 21, 36)
        let first = try XCTUnwrap(at(p, end.addingTimeInterval(-8640)).1)
        XCTAssertEqual(first.phase, RouteSchedule.arrivalJoinSeconds, accuracy: 1e-3, "8616 s is 143 whole loops after a last 36 s")
        XCTAssertEqual(first.frame, 720)
        XCTAssertEqual(first.next?.segment.id, "a")
        XCTAssertEqual(first.next?.join, .seamless)

        let last = try XCTUnwrap(at(p, end.addingTimeInterval(-24.5)).1)
        XCTAssertEqual(last.frame, 1785)
        XCTAssertEqual(last.next?.segment.id, "out")
        XCTAssertEqual(last.next?.join, .seamless)
        XCTAssertEqual(try XCTUnwrap(last.next).startsIn, 0.5, accuracy: 1e-3)

        let leaving = try XCTUnwrap(at(p, end.addingTimeInterval(-24)).1)
        XCTAssertEqual([leaving.locationID, leaving.segment.id], ["new-york", "out"])
        XCTAssertEqual(leaving.frame, 0)
        XCTAssertEqual(leaving.next?.locationID, "tokyo")
        let emerging = try XCTUnwrap(at(p, end.addingTimeInterval(-3)).1)
        XCTAssertEqual([emerging.locationID, emerging.segment.id], ["tokyo", "in"])
        XCTAssertEqual(emerging.frame, 270)
        XCTAssertEqual(try XCTUnwrap(at(p, end).1).segment.id, "a")
    }

    /// Simulates a day second by second for several loops of unequal length and checks every announced successor.
    func testDayIsContinuousAndVaried() throws {
        for loops in [[clip("a")], [clip("a"), clip("b")], [clip("a"), clip("b", seconds: 47), clip("c", seconds: 90), clip("d")]] {
            let p = fullPlanner(loops)
            let start = instant(2027, 3, 13, 12, 0, 0, newYork)       // includes the change to daylight saving time
            var seen: [String: Set<[String]>] = [:]
            var recent: [String] = []
            var jump = 0.0
            while jump < 86_400 {
                let date = start.addingTimeInterval(jump)
                let (pos, found) = at(p, date, newYork)
                let m = try XCTUnwrap(found)
                XCTAssertLessThan(m.phase, m.segment.duration)
                if m.segment.kind == .loop {
                    XCTAssertEqual(m.locationID, pos.locationID)
                    if loops.count > 1, let previous = recent.last { XCTAssertNotEqual(previous, m.segment.id) }
                    recent.append(m.segment.id)
                    if recent.count == loops.count { seen[pos.locationID, default: []].insert(recent) ; recent = [recent.last!] }
                } else {
                    recent = []
                }
                guard let next = m.next else {
                    recent = []
                    jump += pos.secondsUntilTransition + 1e-3
                    continue
                }
                jump += next.startsIn + 1e-3
                let after = try XCTUnwrap(at(p, start.addingTimeInterval(jump), newYork).1)
                XCTAssertEqual(after.segment.id, next.segment.id)
                XCTAssertEqual(after.locationID, next.locationID)
                XCTAssertEqual(after.phase, 0, accuracy: 0.002)
            }
            XCTAssertEqual(seen.count, 10)
            if loops.count > 2 { XCTAssertGreaterThan(seen["miami"]!.count, 5, "order varies") }
        }
    }

    func testEachCyclePlaysEveryLoopOnce() {
        let p = fullPlanner(["a", "b", "c", "d", "e"].map { clip($0) })
        let end = instant(2027, 1, 15, 16, 48).addingTimeInterval(-24)
        for cycle in 1...28 {
            let ids = (0..<5).compactMap { at(p, end.addingTimeInterval(Double(-300 * cycle + 60 * $0) + 1)).1?.segment.id }
            XCTAssertEqual(Set(ids).count, 5)
        }
    }

    func testDeterministicAndSeeded() {
        let loops = ["a", "b", "c", "d"].map { clip($0) }
        let packs = [pack("miami", loops), pack("tokyo", loops)]
        let times = (0..<100).map { instant(2027, 1, 15, 14, 24, Double($0) * 61) }
        func run(_ seed: UInt64) -> [PlaybackMoment?] { let p = planner(packs, seed: seed); return times.map { at(p, $0).1 } }
        XCTAssertEqual(run(1), run(1))
        XCTAssertNotEqual(run(1).map { $0?.segment.id }, run(2).map { $0?.segment.id })
        // Pinned so that a changed generator cannot slip through without a new version number.
        var r = StableRandom(seed: 0)
        XCTAssertEqual([r.next(), r.next()], [0x99EC_5F36_CB75_F2B4, 0xBF6E_1F78_4956_452A])
    }

    func testMissingMedia() throws {
        XCTAssertTrue(planner([]).playableLocationIDs.isEmpty)
        XCTAssertNil(at(planner([]), instant(2027, 1, 15, 12, 0)).1)
        XCTAssertNil(at(planner([pack("miami", [clip("a", media: .missing)])]), instant(2027, 1, 15, 15, 0)).1)

        var p = planner([pack("miami", [clip("a"), clip("b")]), pack("tokyo", [clip("t")])])
        let noon = instant(2027, 1, 15, 15, 0)
        p.markFailed(locationID: "miami", segmentID: "a")
        XCTAssertEqual(at(p, noon).1?.segment.id, "b")
        p.markFailed(locationID: "miami", segmentID: "b")
        let (pos, m) = at(p, noon)
        XCTAssertEqual([pos.scheduledLocationID, m?.locationID], ["miami", "tokyo"])
        XCTAssertNotNil(m?.next)

        // Without tunnel clips the loop simply carries on to the boundary.
        let bare = fullPlanner([clip("a")], tunnels: false)
        let edge = try XCTUnwrap(at(bare, instant(2027, 1, 15, 16, 48, -3)).1)
        XCTAssertEqual(edge.segment.id, "a")
        XCTAssertEqual(edge.phase, 21, accuracy: 1e-3)
        XCTAssertNil(edge.next)
    }

    func testLightWeatherAndFallbackSelection() {
        let night = instant(2027, 1, 15, 22, 0), summer = instant(2027, 7, 15, 3, 0), winter = instant(2027, 1, 15, 3, 0)
        let bands = [clip("day", bands: [.day]), clip("night", bands: [.night])]
        XCTAssertEqual(at(planner([pack("tokyo", bands)]), night).1?.segment.id, "night")
        let wrong = [clip("day", bands: [.day]), clip("gold", bands: [.golden])]
        XCTAssertEqual(at(planner([pack("tokyo", wrong, fallback: "gold")]), night).1?.segment.id, "gold")

        let mixed = [clip("rain", weather: [.rain]), clip("dry", weather: [.clear])]
        XCTAssertEqual(at(planner([pack("tokyo", mixed)], lock: .clear), night).1?.segment.id, "dry")
        XCTAssertEqual(at(planner([pack("tokyo", mixed)], lock: .snow), night).1?.loopCount, 1)
        let picks = (0..<400).map { seed in at(planner([pack("tokyo", mixed)], seed: UInt64(seed)), night).1?.weather }
        XCTAssertEqual(Double(picks.filter { $0 == .rain }.count) / 400, 0.7, accuracy: 0.08, "35 against 15")

        let snow = [clip("snow", weather: [.snow]), clip("rain", weather: [.rain])]
        XCTAssertTrue((0..<50).allSatisfy { at(planner([pack("norway", snow)], seed: $0), summer).1?.weather == .rain })
        XCTAssertTrue((0..<50).contains { at(planner([pack("norway", snow)], seed: $0), winter).1?.weather == .snow })
        XCTAssertEqual(at(planner([pack("norway", [snow[0]])]), summer).1?.segment.id, "snow", "one loop always plays")
    }

    func testManualPlaceAndTransit() throws {
        let p = fullPlanner([clip("a"), clip("b", seam: "other")])
        let pos = schedule.position(at: instant(2027, 1, 15, 14, 23, 55), timeZone: utc)
        let m = try XCTUnwrap(p.moment(manual: "tokyo", at: pos))
        XCTAssertEqual(m.locationID, "tokyo")
        XCTAssertEqual(m.next?.join, .fade, "different seams")
        let later = schedule.position(at: pos.date.addingTimeInterval(m.secondsRemaining + 0.01), timeZone: utc)
        XCTAssertEqual(p.moment(manual: "tokyo", at: later)?.segment.id, m.next?.segment.id)
        XCTAssertEqual(p.transit(from: "miami", to: "norway", secondsRemaining: 24, position: pos)?.segment.kind, .departure)
        XCTAssertEqual(p.transit(from: "miami", to: "norway", secondsRemaining: 12, position: pos)?.locationID, "norway")
        let landed = try XCTUnwrap(fullPlanner([clip("a")]).moment(manual: "tokyo", at: pos, landed: pos.date))
        XCTAssertEqual(landed.frame, 720, "carries on from the arrival")
    }

    func testController() {
        var c = RouteController(schedule: schedule, playable: ["miami", "dubai", "tokyo"])
        func pos(_ s: Double) -> SchedulePosition { schedule.position(at: instant(2027, 1, 15, 16, 48, s), timeZone: utc, playable: c.playable) }
        XCTAssertEqual(c.update(position: pos(-100), monotonic: 0, safeToJoin: true), [.arrive(locationID: "miami")])
        XCTAssertEqual(c.update(position: pos(-40), monotonic: 60, safeToJoin: true), [.preload(locationID: "dubai")])
        XCTAssertEqual(c.update(position: pos(-24), monotonic: 76, safeToJoin: true), [.enterScheduledTunnel(to: "dubai")])
        XCTAssertEqual(c.update(position: pos(-1), monotonic: 99, safeToJoin: true), [])
        XCTAssertEqual(c.update(position: pos(0), monotonic: 100, safeToJoin: true), [.arrive(locationID: "dubai")])
        c.request(locationID: "norway")
        XCTAssertNil(c.pendingTarget, "no media")
        c.requestNext(); c.requestNext()
        XCTAssertEqual(c.pendingTarget, .manual(locationID: "miami"), "new-york is stepped over, clicks coalesce")
        XCTAssertEqual(c.update(position: pos(5), monotonic: 105, safeToJoin: false), [])
        XCTAssertEqual(c.update(position: pos(6), monotonic: 106, safeToJoin: true, transitSeconds: 2), [.enterNeutralTunnel(to: "miami")])
        XCTAssertEqual(c.update(position: pos(8), monotonic: 108, safeToJoin: true), [.arrive(locationID: "miami")])
        XCTAssertEqual(c.update(position: pos(20_000), monotonic: 20_100, safeToJoin: true), [], "locked")
        c.restoreAutomatic()
        XCTAssertEqual(c.update(position: pos(20_001), monotonic: 20_101, safeToJoin: true), [.enterNeutralTunnel(to: "tokyo")])
        c.resynchronize()
        XCTAssertEqual(c.update(position: pos(20_002), monotonic: 20_102, safeToJoin: true), [.arrive(locationID: "tokyo")])
    }
}
