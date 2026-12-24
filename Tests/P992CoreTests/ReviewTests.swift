import XCTest
@testable import P992Core

private func branch(_ id: String, exit: Int, frames: Int, rejoin: Int, kind: EventKind = .ordinary, edit: (inout EventSpec) -> Void = { _ in }) -> Segment {
    var e = EventSpec(form: .branch, loop: "a", kind: kind, exitFrame: exit, rejoinFrame: rejoin)
    edit(&e)
    var s = clip(id, .event, seam: nil)
    s.frameCount = frames; s.event = e
    return s
}
private func patch(_ id: String, _ f0: Int, _ f1: Int, x: Int = 0, _ rarity: EventRarity? = nil, edit: (inout EventSpec) -> Void = { _ in }) -> Segment {
    var e = EventSpec(form: .patch, loop: "a", rarity: rarity, f0: f0, f1: f1, rect: PixelRect(x: x, y: 200, width: 400, height: 300), feather: 24)
    edit(&e)
    var s = clip(id, .event, seam: nil)
    s.frameCount = f1 - f0; s.media.width = 400; s.media.height = 300; s.event = e
    return s
}

/// Independent review: tries to break the planner and the calendar.
final class ReviewTests: XCTestCase {
    let schedule = RouteSchedule()
    let ends = [clip("out", .departure, seconds: 12), clip("in", .arrival, seconds: 12)]

    /// A 60 s loop with a red light, and events of every sort: patches, an even branch, two branches that only balance together,
    /// hour-gated ones around the clock change, crashes and a secret.
    var busy: [Segment] {
        var a = clip("a")
        a.stops = [FrameInterval(start: 900, count: 150)]
        return [a,
                patch("p1", 100, 400), patch("p2", 500, 800, x: 600), patch("p3", 1200, 1500, x: 1200, .uncommon),
                patch("night", 300, 500, x: 1800) { $0.hours = HourRange(from: 1, to: 2) },
                patch("late", 300, 500, x: 1800) { $0.hours = HourRange(from: 2, to: 3) },
                patch("rare1", 1300, 1600, x: 600, .rare), patch("crash1", 200, 500, x: 1200, .rare) { $0.tags = ["crash"]; $0.chance = 0.5 },
                patch("crash2", 1100, 1400, x: 0, .common) { $0.tags = ["crash"]; $0.chance = 0.5 },
                patch("secret", 1500, 1700, x: 1800) { $0.secret = true; $0.chance = 1 },
                branch("even", exit: 1100, frames: 300, rejoin: 1400),
                branch("long", exit: 100, frames: 400, rejoin: 400), branch("short", exit: 1200, frames: 200, rejoin: 1500),
                branch("go", exit: 1400, frames: 300, rejoin: 1700, kind: .spirited)]
    }

    struct Shown: Equatable { let id: String, place: String, start: Double }

    /// Follows every announced successor through `seconds`, checks that each promise is kept, and returns what was shown.
    func follow(_ p: PlaybackPlanner, from: Date, seconds: Double, zone: TimeZone = utc, file: StaticString = #filePath, line: UInt = #line) -> [Shown] {
        var out: [Shown] = [], keys = [UInt64: Double](), t = 0.004
        func moment(_ s: Double) -> (PlaybackMoment, SchedulePosition)? {
            let pos = schedule.position(at: from.addingTimeInterval(s), timeZone: zone, playable: p.playableLocationIDs)
            return p.moment(at: pos).map { ($0, pos) }
        }
        while t < seconds {
            guard let (m, pos) = moment(t) else { XCTFail("nothing to play at \(t)", file: file, line: line); return out }
            let tunnel = m.segment.kind == .departure || m.segment.kind == .arrival
            for c in m.patches {
                let start = t + c.startsIn
                if let known = keys[c.key] {
                    XCTAssertEqual(known, start, accuracy: 0.02, "\(c.segment.id) moved", file: file, line: line)
                } else {
                    keys[c.key] = start
                    out.append(Shown(id: c.segment.id, place: m.locationID, start: start))
                    // Nothing in the tunnel or in the 12 s before it, nor before the arrival has joined.
                    let endsAt = start + c.segment.duration
                    XCTAssertLessThanOrEqual(endsAt, t + pos.secondsUntilTransition - 24 - 12 + 0.05, "\(c.segment.id) runs into the tunnel", file: file, line: line)
                }
            }
            XCTAssertTrue(!tunnel || m.patches.isEmpty, "patch in a tunnel", file: file, line: line)
            if m.segment.kind == .event {
                if out.last?.start != t - m.phase { out.append(Shown(id: m.segment.id, place: m.locationID, start: t - m.phase)) }
                XCTAssertGreaterThan(pos.secondsUntilTransition - m.secondsRemaining, 24 + 12 - 0.05, "branch too close to the tunnel", file: file, line: line)
                // The loop frames it replaces hold no stop.
                let e = m.segment.event!, loop = m.loopInstead!.segment
                let covered = e.covered(loopFrames: loop.frameCount)
                for stop in loop.stops { for turn in [0, loop.frameCount] {
                    XCTAssertFalse(e.exitFrame! < stop.start + turn + stop.count && stop.start + turn < e.exitFrame! + covered, "branch over a stop", file: file, line: line)
                } }
            }
            // Step to the end of this clip and see that the promised one is there at its promised frame.
            let step = max(m.secondsRemaining, 0.002)
            if let next = m.next, abs(next.startsIn - step) < 0.01, t + step < seconds {
                guard let (n, _) = moment(t + step + 0.004) else { XCTFail("gap", file: file, line: line); return out }
                XCTAssertEqual(n.segment.id, next.segment.id, "promise broken at \(t + step) after \(m.segment.id)", file: file, line: line)
                XCTAssertEqual(n.phase, next.phase + 0.004, accuracy: 0.02, "wrong frame at \(t + step) in \(n.segment.id)", file: file, line: line)
                if next.segment.kind == .departure {
                    // The loop ends on its seam exactly where the tunnel begins.
                    XCTAssertEqual(m.segment.kind, .loop, file: file, line: line)
                    XCTAssertEqual(m.phase + m.secondsRemaining, m.segment.duration, accuracy: 0.02, "loop does not land on the seam", file: file, line: line)
                }
            } else if m.segment.kind == .arrival, t + step < seconds, let (n, _) = moment(t + step + 0.004) {
                XCTAssertEqual(n.segment.kind, .loop, file: file, line: line)
                XCTAssertEqual(n.phase, 24.004, accuracy: 0.02, "arrival does not join at 24 s", file: file, line: line)
            }
            t += step
        }
        return out
    }

    func testADayWithEverythingLandsOnTimeAndIsRepeatable() {
        let start = instant(2027, 5, 10, 0, 0, 30)
        let p = fullPlanner(busy)
        let day = follow(p, from: start, seconds: 86_400)
        XCTAssertGreaterThan(day.count, 300)
        XCTAssertTrue(Set(["p1", "p2", "p3", "even", "rare1"]).isSubset(of: Set(day.map(\.id))), "\(Set(day.map(\.id)))")
        // Same seed, new planner, started in the middle: the same showings (sleep, wake and relaunch).
        let again = follow(fullPlanner(busy), from: start.addingTimeInterval(40_000), seconds: 20_000)
        let window = day.filter { $0.start > 40_100 && $0.start < 59_000 }.map { Shown(id: $0.id, place: $0.place, start: (($0.start - 40_000) * 10).rounded() / 10) }
        let seen = again.filter { $0.start > 100 && $0.start < 19_000 }.map { Shown(id: $0.id, place: $0.place, start: ($0.start * 10).rounded() / 10) }
        XCTAssertEqual(window.sorted { $0.start < $1.start }, seen.sorted { $0.start < $1.start })
        // Another installation gets another day.
        let other = follow(planner(RouteSchedule.defaultOrder.map { pack($0, busy + ends) }, seed: 8), from: start, seconds: 9000)
        XCTAssertNotEqual(other.map(\.id), day.prefix(other.count).map(\.id))

        for place in RouteSchedule.defaultOrder {
            let here = day.filter { $0.place == place }.sorted { $0.start < $1.start }
            // Never the same one twice running.
            for (a, b) in zip(here, here.dropFirst()) { XCTAssertNotEqual(a.id, b.id, "\(a.id) twice running at \(place) \(a.start) \(b.start)") }
            XCTAssertLessThanOrEqual(here.filter { $0.id.hasPrefix("crash") }.count, 1, "crashes at \(place)")
            XCTAssertLessThanOrEqual(here.filter { $0.id == "secret" }.count, 1)
            XCTAssertLessThanOrEqual(here.filter { $0.id == "rare1" }.count, 1)
            // Shifting branches only in sets that balance.
            XCTAssertEqual(here.filter { $0.id == "long" }.count, here.filter { $0.id == "short" }.count, place)
        }
        // Hour gates and the calm night.
        for s in day {
            let hour = (30 + s.start) / 3600
            if s.id == "night" { XCTAssertTrue((1..<2).contains(hour), "night at \(hour)") }
            if s.id == "late" { XCTAssertTrue((2..<3).contains(hour), "late at \(hour)") }
            if s.id == "go" { XCTAssertTrue((5..<20).contains(hour), "spirited at \(hour)") }
        }
    }

    func testAPackWithoutEventsPlaysAsBeforeAndPatchesNeverMoveTheLoops() {
        var a = clip("a"); a.stops = [FrameInterval(start: 900, count: 150)]
        let plain = fullPlanner([a, clip("b")]), patched = fullPlanner([a, clip("b"), patch("p1", 100, 400), patch("p2", 500, 800, x: 600)])
        var off = fullPlanner(busy + [clip("b")]); off.events.occasional = false
        var some = 0
        for s in stride(from: 0.0, to: 86_400, by: 7.3) {
            let date = instant(2027, 5, 10, 0, 0, s)
            let pos = schedule.position(at: date, timeZone: utc, playable: plain.playableLocationIDs)
            let m = plain.moment(at: pos)!, q = patched.moment(at: pos)!, o = off.moment(at: pos)!
            XCTAssertTrue(m.patches.isEmpty && m.loopInstead == nil)
            some += q.patches.count
            for x in [q, o] {
                XCTAssertEqual(x.segment.id, m.segment.id); XCTAssertEqual(x.frame, m.frame); XCTAssertEqual(x.phase, m.phase)
                XCTAssertEqual(x.locationID, m.locationID); XCTAssertEqual(x.next, m.next); XCTAssertEqual(x.secondsRemaining, m.secondsRemaining)
            }
            XCTAssertTrue(o.patches.isEmpty)
        }
        XCTAssertGreaterThan(some, 100)
    }

    func testClockChangesMidnightAndLeapDay() {
        let p = fullPlanner(busy)
        // Berlin: back an hour on 31 October 2027, forward on 28 March 2027. New York: 7 November and 14 March 2027.
        _ = follow(p, from: instant(2027, 10, 30, 22, 0, 0, berlin), seconds: 30_000, zone: berlin)
        _ = follow(p, from: instant(2027, 3, 27, 22, 0, 0, berlin), seconds: 30_000, zone: berlin)
        _ = follow(p, from: instant(2027, 11, 6, 22, 0, 0, newYork), seconds: 30_000, zone: newYork)
        _ = follow(p, from: instant(2027, 3, 13, 22, 0, 0, newYork), seconds: 30_000, zone: newYork)

        // New Year: the fireworks only in the quarter hour after local midnight, the party from 18:00 to 02:00.
        let party = fullPlanner([clip("a"), patch("p1", 100, 400), patch("p2", 500, 800, x: 600),
                                 patch("fireworks", 900, 1200, x: 1200) { $0.occasion = .fireworks; $0.chance = 1 },
                                 patch("party", 1300, 1600, x: 1800) { $0.occasion = .newYear; $0.chance = 0.5 }])
        let from = instant(2027, 12, 31, 12, 0)
        let night = follow(party, from: from, seconds: 20 * 3600)
        let fire = night.filter { $0.id == "fireworks" }, feast = night.filter { $0.id == "party" }
        XCTAssertFalse(fire.isEmpty)
        for s in fire { XCTAssertTrue((12 * 3600..<12 * 3600 + 900).contains(s.start), "fireworks at \(s.start / 3600 + 12)") }
        XCTAssertTrue(feast.contains { $0.start < 12 * 3600 } && feast.contains { $0.start > 12 * 3600 })
        for s in feast { XCTAssertTrue((6 * 3600..<14 * 3600).contains(s.start), "party at \(s.start / 3600 + 12)") }

        // Leap day exists, and its birthday is not lost in other years.
        XCTAssertEqual(CivilDate(dayNumber: CivilDate(year: 2028, month: 2, day: 28).dayNumber + 1), CivilDate(year: 2028, month: 2, day: 29))
        XCTAssertEqual(CivilDate(dayNumber: CivilDate(year: 2027, month: 2, day: 28).dayNumber + 1), CivilDate(year: 2027, month: 3, day: 1))
        XCTAssertEqual(schedule.position(at: instant(2028, 2, 29, 23, 59, 59), timeZone: utc).civilDate, CivilDate(year: 2028, month: 2, day: 29))
        let leap = Birthday(month: 2, day: 29)
        XCTAssertTrue(Occasion.birthday.includes(CivilDate(year: 2028, month: 2, day: 29), hour: 12, birthday: leap))
        XCTAssertFalse(Occasion.birthday.includes(CivilDate(year: 2028, month: 2, day: 28), hour: 12, birthday: leap))
        XCTAssertTrue(Occasion.birthday.includes(CivilDate(year: 2027, month: 2, day: 28), hour: 12, birthday: leap))
        XCTAssertFalse(Occasion.birthday.includes(CivilDate(year: 2027, month: 3, day: 1), hour: 12, birthday: leap))
        _ = follow(p, from: instant(2028, 2, 28, 20, 0), seconds: 30 * 3600)
    }

    func testMoonAgainstKnownDates() {
        // Total solar eclipse of 11 August 1999 and annular one of 1 June 2030: new. Lunar eclipse of 21 January 2000,
        // full moons of 17 October 2024 (11:26 UTC) and 24 December 2026 (01:28 UTC): full.
        XCTAssertEqual(WorldClock.moonPhase(date: CivilDate(year: 1999, month: 8, day: 11), hour: 11), .new)
        XCTAssertEqual(WorldClock.moonPhase(date: CivilDate(year: 2030, month: 6, day: 1), hour: 6.5), .new)
        XCTAssertEqual(WorldClock.moonPhase(date: CivilDate(year: 2000, month: 1, day: 21), hour: 4.7), .full)
        XCTAssertEqual(WorldClock.moonPhase(date: CivilDate(year: 2024, month: 10, day: 17), hour: 11.4), .full)
        XCTAssertEqual(WorldClock.moonPhase(date: CivilDate(year: 2026, month: 12, day: 24), hour: 1.5), .full)
        for (y, m, d, h) in [(2000, 1, 21, 4.7), (2024, 10, 17, 11.4), (2026, 12, 24, 1.5)] {
            let age = WorldClock.moonAge(date: CivilDate(year: y, month: m, day: d), hour: h)
            XCTAssertEqual(age, WorldClock.synodicMonth / 2, accuracy: 1.0, "\(y)")
        }
    }

    func testSecretOnceAMonthAcrossRestartsAndClockTrouble() throws {
        // Nocturne, 00:00 to 02:24 each night. The app is quit and relaunched every 20 minutes, also in the middle of the secret.
        let segments = [clip("a"), patch("p1", 100, 400), patch("p2", 500, 800, x: 600), patch("secret", 1500, 1700, x: 1800) { $0.secret = true; $0.chance = 1 }] + ends
        var stored = try JSONEncoder().encode(EventMemory())
        var seen: [Date] = []
        for day in 0..<64 {
            for part in 0..<8 {
                var memory = try JSONDecoder().decode(EventMemory.self, from: stored)
                var p = planner([pack("nocturne", segments), pack("norway", [clip("a")] + ends)])
                p.memory = memory
                var keys = Set<UInt64>()
                for s in stride(from: Double(part) * 1080, to: Double(part + 1) * 1080, by: 3) {
                    let date = instant(2027, 3, 1, 0, 0, Double(day) * 86_400 + s)
                    let m = p.moment(at: schedule.position(at: date, timeZone: utc, playable: p.playableLocationIDs))
                    for c in m?.patches ?? [] where c.segment.id == "secret" && c.startsIn <= 0 && keys.insert(c.key).inserted {
                        if seen.last.map({ date.timeIntervalSince($0) > 60 }) ?? true { seen.append(date) }
                    }
                    if memory.observe(m, at: date) { p.memory = memory }
                }
                stored = try JSONEncoder().encode(memory)
            }
        }
        XCTAssertEqual(seen.count, 3, "\(seen)")
        for (a, b) in zip(seen, seen.dropFirst()) { XCTAssertGreaterThanOrEqual(b.timeIntervalSince(a), 30 * 86_400 - 1) }
        let memory = try JSONDecoder().decode(EventMemory.self, from: stored)
        XCTAssertEqual(memory.seen["nocturne"]?["secret"]?.count, 3, "a relaunch during the secret must not count it again")
    }
}
