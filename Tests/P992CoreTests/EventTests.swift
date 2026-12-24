import XCTest
@testable import P992Core

private func branch(_ id: String, exit: Int, frames: Int, rejoin: Int, kind: EventKind = .ordinary, loop: String = "a",
                    edit: (inout EventSpec) -> Void = { _ in }) -> Segment {
    var e = EventSpec(form: .branch, loop: loop, kind: kind, exitFrame: exit, rejoinFrame: rejoin)
    edit(&e)
    var s = clip(id, .event, seam: nil)
    s.frameCount = frames; s.event = e
    return s
}
private func patch(_ id: String, _ f0: Int, _ f1: Int, x: Int = 0, _ rarity: EventRarity = .common, loop: String = "a",
                   edit: (inout EventSpec) -> Void = { _ in }) -> Segment {
    var e = EventSpec(form: .patch, loop: loop, rarity: rarity, f0: f0, f1: f1, rect: PixelRect(x: x, y: 200, width: 400, height: 300), feather: 24)
    edit(&e)
    var s = clip(id, .event, seam: nil)
    s.frameCount = f1 - f0; s.media.width = 400; s.media.height = 300; s.event = e
    return s
}

final class EventTests: XCTestCase {
    let schedule = RouteSchedule()
    /// End of the New York slot.
    let end = instant(2027, 1, 15, 21, 36)

    func at(_ p: PlaybackPlanner, _ date: Date) -> PlaybackMoment? {
        p.moment(at: schedule.position(at: date, timeZone: utc, playable: p.playableLocationIDs))
    }
    struct Shown { let id: String, start: Double, end: Double, phase: Double, rect: PixelRect? }

    /// Plays from `from` for `seconds` by following each announced successor, checks every join, and returns the events shown.
    func drive(_ p: PlaybackPlanner, from: Date, seconds: Double, manual: String? = nil, file: StaticString = #filePath, line: UInt = #line) throws -> [Shown] {
        var out: [Shown] = [], keys = Set<UInt64>(), t = 0.001
        func moment(_ s: Double) -> PlaybackMoment? {
            guard let manual else { return at(p, from.addingTimeInterval(s)) }
            return p.moment(manual: manual, at: schedule.position(at: from.addingTimeInterval(s), timeZone: utc, playable: p.playableLocationIDs))
        }
        while t < seconds {
            let m = try XCTUnwrap(moment(t), file: file, line: line)
            for c in m.patches where keys.insert(c.key).inserted {
                let begin = t + c.startsIn
                out.append(Shown(id: c.segment.id, start: begin, end: begin + c.segment.duration, phase: 0, rect: c.segment.event?.rect))
                if begin > t {                                  // frame-locked: the loop shows f0 when it begins
                    let there = try XCTUnwrap(moment(begin + 1e-3))
                    XCTAssertEqual(there.frame, c.segment.event!.f0! % 1800, file: file, line: line)
                }
            }
            if m.segment.kind == .event { out.append(Shown(id: m.segment.id, start: t, end: t + m.secondsRemaining, phase: m.phase, rect: nil)) }
            guard let n = m.next else { break }
            let then = try XCTUnwrap(moment(t + n.startsIn), file: file, line: line)
            XCTAssertEqual(then.segment.id, n.segment.id, file: file, line: line)
            XCTAssertEqual(then.phase, n.phase, accuracy: 2e-3, file: file, line: line)
            if m.segment.kind == .loop, let e = n.segment.event { XCTAssertEqual(m.phase + n.startsIn, Double(e.exitFrame! == 0 ? 1800 : e.exitFrame!) / 30, accuracy: 2e-3) }
            t += n.startsIn + (n.segment.kind == .loop && m.segment.kind == .loop ? 0 : 1e-6)
        }
        return out.sorted { $0.start < $1.start }
    }

    let mixed = [branch("overtake", exit: 600, frames: 360, rejoin: 960), branch("push", exit: 1200, frames: 450, rejoin: 1650, kind: .spirited),
                 branch("sight", exit: 300, frames: 450, rejoin: 750, kind: .rare)]

    func testBranchesFollowTheRules() throws {
        let quiet = fullPlanner([clip("a")]), p = fullPlanner([clip("a")] + mixed + [branch("yield", exit: 100, frames: 300, rejoin: 400)])
        var rares = 0
        for day in 0..<12 {
            // 12:00 to 14:24, then the tunnel.
            let from = instant(2027, 1, 15 + day, 12, 0), shown = try drive(p, from: from, seconds: 8640 - 24)
            XCTAssertGreaterThan(shown.count, 35)
            XCTAssertGreaterThan(shown[0].start, 35)
            XCTAssertLessThan(shown.last!.end, 8640 - 24 - 11)
            for (a, b) in zip(shown, shown.dropFirst()) {
                XCTAssertNotEqual(a.id, b.id)
                XCTAssertGreaterThan(b.start - a.end, 59.9)
                XCTAssertLessThan(b.start - a.end, 180.1)
            }
            rares += shown.filter { $0.id == "sight" }.count
            XCTAssertLessThanOrEqual(shown.filter { $0.id == "sight" }.count, 1)
            XCTAssertEqual(Set(shown.map(\.id)).isSuperset(of: ["overtake", "push", "yield"]), true)
            // Outside events the picture is the one an event-free pack shows, and the tunnel starts at the seam.
            for s in stride(from: 1.0, to: 8640, by: 97) {
                let date = from.addingTimeInterval(s), m = try XCTUnwrap(at(p, date))
                if m.segment.kind == .loop { XCTAssertEqual(m.frame, at(quiet, date)?.frame) }
                XCTAssertEqual(m, at(p, date))
            }
            XCTAssertEqual(at(p, from.addingTimeInterval(8640 - 24.5))?.next?.segment.id, "out")
        }
        XCTAssertGreaterThan(rares, 3)
        XCTAssertNotEqual(try drive(p, from: end.addingTimeInterval(-6000), seconds: 3000).map(\.id),
                          try drive(p, from: end.addingTimeInterval(80_400), seconds: 3000).map(\.id))
    }

    /// Clips of another length than the loop they replace: the loops still end on the tunnel, with one loop more or fewer.
    func testShiftedBranchesStillLandOnTime() throws {
        let sets = [
            [branch("push", exit: 1200, frames: 450, rejoin: 1700), branch("yield", exit: 300, frames: 400, rejoin: 650), branch("pass", exit: 700, frames: 300, rejoin: 1000)],
            [branch("push", exit: 1200, frames: 300, rejoin: 1700), branch("pass", exit: 1600, frames: 300, rejoin: 100)],
        ]
        for (n, set) in sets.enumerated() {
            let p = fullPlanner([clip("a")] + set)
            var moved = 0, wholeLoops = Set<Int>()
            for day in 0..<8 {
                let from = instant(2027, 1, 15 + day, 12, 0), shown = try drive(p, from: from, seconds: 8640 - 24)
                let shift = shown.reduce(0) { sum, e in
                    let s = set.first { $0.id == e.id }!
                    return sum + s.frameCount - s.event!.covered(loopFrames: 1800)
                }
                XCTAssertEqual(shift % 1800, 0)
                wholeLoops.insert(shift / 1800)
                moved += shown.filter { $0.id == "push" }.count
                XCTAssertEqual(try XCTUnwrap(at(p, from.addingTimeInterval(24))).frame, 720, "joins the arrival")
                let last = try XCTUnwrap(at(p, from.addingTimeInterval(8640 - 25)))
                XCTAssertEqual(last.frame, 1770)
                XCTAssertEqual(last.next?.segment.id, "out")
            }
            XCTAssertGreaterThan(moved, 8, "set \(n)")
            if n == 1 { XCTAssertTrue(wholeLoops.contains(-1), "\(wholeLoops)") }
        }
        // One that nothing can make good is left out instead of missing the tunnel.
        let alone = fullPlanner([clip("a"), branch("push", exit: 1200, frames: 450, rejoin: 1700), branch("pass", exit: 700, frames: 300, rejoin: 1000)])
        XCTAssertFalse(try drive(alone, from: instant(2027, 1, 15, 12, 0), seconds: 8616).contains { $0.id == "push" })
    }

    func testLockedPlaceNeverRepeatsAcrossBlocks() throws {
        let p = fullPlanner([clip("a")] + mixed + [patch("cab", 100, 400), patch("steam", 900, 1100, x: 1600), patch("bus", 1700, 2000)])
        let shown = try drive(p, from: instant(2027, 5, 1, 0, 0), seconds: 4 * 86_400, manual: "tokyo")
        for (a, b) in zip(shown, shown.dropFirst()) { XCTAssertNotEqual(a.id, b.id) }
        XCTAssertGreaterThan(shown.count, 2000)
        let rares = shown.filter { $0.id == "sight" }
        for (a, b) in zip(rares, rares.dropFirst()) { XCTAssertGreaterThan(b.start - a.end, 719) }
    }

    func testPatches() throws {
        let set = [patch("cab", 100, 400), patch("steam", 150, 450, x: 1600), patch("bus", 1700, 2000, x: 800), patch("jet", 500, 800, x: 1200, .uncommon),
                   patch("hero", 900, 1100, .rare) { $0.tags = ["hero"] }, patch("dragon", 900, 1100, .legendary),
                   patch("spin", 300, 600, x: 1200) { $0.tags = ["crash"] }, patch("roll", 1300, 1500) { $0.tags = ["crash"] }]
        let p = fullPlanner([clip("a")] + set + mixed), quiet = fullPlanner([clip("a")])
        var count: [String: Int] = [:], together = 0, seam = 0
        for day in 0..<20 {
            let from = instant(2027, 1, 1 + day, 12, 0), shown = try drive(p, from: from, seconds: 8616)
            for e in shown { count[e.id, default: 0] += 1 }
            XCTAssertLessThanOrEqual(shown.filter { ["spin", "roll"].contains($0.id) }.count, 1, "one crash a drive")
            for (i, a) in shown.enumerated() {
                for b in shown[(i + 1)...] where b.start < a.end {
                    together += 1
                    XCTAssertFalse(try XCTUnwrap(a.rect, "a branch is alone").intersects(try XCTUnwrap(b.rect)))
                }
            }
            seam += shown.filter { $0.id == "bus" }.count
        }
        XCTAssertGreaterThan(together, 10)
        XCTAssertGreaterThan(seam, 10)
        XCTAssertGreaterThan(count["cab"]!, count["hero"]!)
        XCTAssertGreaterThan(count["hero"]!, 5)
        XCTAssertNotNil(count["dragon"])
        // Patches never move the loops.
        let only = fullPlanner([clip("a")] + set)
        for s in stride(from: 0.0, to: 8600, by: 7.3) {
            let date = instant(2027, 1, 2, 12, 0).addingTimeInterval(s)
            XCTAssertEqual(at(only, date)?.frame, at(quiet, date)?.frame)
        }
        // One showing keeps its key across the seam.
        let crossing = fullPlanner([clip("a"), patch("bus", 1700, 2000)])
        var pair: (PlaybackMoment, PlaybackMoment)?
        for s in stride(from: 55.0, to: 8600, by: 60) where pair == nil {
            let date = instant(2027, 1, 2, 12, 0, s - 24)
            if let m = at(crossing, date), !m.patches.isEmpty, let n = at(crossing, date.addingTimeInterval(m.secondsRemaining + 1)) { pair = (m, n) }
        }
        let (a, b) = try XCTUnwrap(pair)
        XCTAssertEqual(a.patches.map(\.key), b.patches.map(\.key))
        XCTAssertEqual(b.patches[0].startsIn, -(100.0 / 30 + b.phase), accuracy: 2e-3)
    }

    func testGates() throws {
        func ids(_ s: [Segment], _ month: Int, _ day: Int, _ hour: Int, _ edit: (inout EventPolicy) -> Void = { _ in }) throws -> Set<String> {
            var p = fullPlanner([clip("a")] + s)
            edit(&p.events)
            return Set(try drive(p, from: instant(2027, month, day, hour, 0), seconds: 3000).map(\.id))
        }
        let s = [branch("push", exit: 1200, frames: 450, rejoin: 1650, kind: .spirited), patch("bats", 100, 400) { $0.hours = HourRange(from: 22, to: 5) },
                 patch("petals", 600, 900) { $0.months = [3, 4] }, patch("pumpkin", 900, 1200) { $0.occasion = .halloween },
                 patch("cake", 1300, 1500) { $0.occasion = .birthday }]
        XCTAssertEqual(try ids(s, 1, 15, 12), ["push"])
        XCTAssertEqual(try ids(s, 4, 15, 23), ["bats", "petals"])
        XCTAssertEqual(try ids(s, 10, 28, 12), ["push", "pumpkin"])
        XCTAssertEqual(try ids(s, 10, 28, 12) { $0.calendar = false; $0.spirited = false }, [])
        XCTAssertEqual(try ids(s, 1, 15, 12) { $0.birthday = Birthday(month: 1, day: 15) }, ["push", "cake"])
        XCTAssertEqual(try ids(s, 1, 15, 12) { $0.occasional = false }, [])
        // Light, weather and a missing loop.
        let night = Set(try drive(fullPlanner([clip("a", weather: [.clear])] + [
            { var c = patch("lamp", 100, 400); c.lightBands = [.night]; return c }(), { var c = patch("shower", 100, 400); c.weather = [.rain]; return c }(),
            patch("lost", 100, 400, loop: "z"), patch("fine", 700, 900)]), from: instant(2027, 1, 15, 12, 0), seconds: 3000).map(\.id))
        XCTAssertEqual(night, ["fine"])
        // The gap of one event and its own chance.
        let slow = fullPlanner([clip("a"), patch("x", 0, 300) { $0.minimumGap = 1500 }, patch("y", 600, 900), patch("never", 600, 900) { $0.chance = 1e-9 }])
        let shown = try drive(slow, from: instant(2027, 1, 15, 12, 0), seconds: 8616), x = shown.filter { $0.id == "x" }
        XCTAssertGreaterThan(x.count, 1)
        for (a, b) in zip(x, x.dropFirst()) { XCTAssertGreaterThan(b.start - a.end, 1499) }
        XCTAssertFalse(shown.contains { $0.id == "never" })
    }

    func testCue() throws {
        for (rejoin, partner) in [(1650, 960), (1700, 910)] {
            var p = fullPlanner([clip("a"), branch("push", exit: 1200, frames: 450, rejoin: rejoin, kind: .spirited),
                                 branch("pass", exit: 600, frames: 360, rejoin: partner)])
            var cued = 0
            for minute in stride(from: 3, to: 120, by: 9) {
                let from = instant(2027, 1, 15, 21, minute % 36), pos = schedule.position(at: from, timeZone: utc)
                let before = at(p, from)
                guard p.cueSpirited(at: pos) else { continue }
                cued += 1
                XCTAssertEqual(at(p, from)?.phase, before?.phase, "what is on screen does not change")
                let shown = try drive(p, from: from, seconds: min(400, pos.secondsUntilTransition - 24))
                XCTAssertTrue(shown.contains { $0.id == "push" && $0.phase < 0.01 && $0.start < 200 }, "\(shown)")
                for (a, b) in zip(shown, shown.dropFirst()) { XCTAssertNotEqual(a.id, b.id) }
                XCTAssertEqual(try XCTUnwrap(at(p, end.addingTimeInterval(-25))).frame, 1770)
            }
            XCTAssertGreaterThan(cued, 2)
            p.events.spirited = false
            XCTAssertFalse(p.cueSpirited(at: schedule.position(at: end.addingTimeInterval(-3000), timeZone: utc)))
        }
        var none = fullPlanner([clip("a")])
        XCTAssertFalse(none.cueSpirited(at: schedule.position(at: end.addingTimeInterval(-3000), timeZone: utc)))
    }

    func testSeveralLoops() throws {
        let p = fullPlanner([clip("a"), clip("b"), clip("c", seconds: 47)] + [
            branch("one", exit: 600, frames: 300, rejoin: 900), branch("two", exit: 0, frames: 300, rejoin: 300, loop: "b"),
            branch("late", exit: 600, frames: 300, rejoin: 800), branch("early", exit: 600, frames: 300, rejoin: 1000, loop: "b"),
            branch("wrap", exit: 1700, frames: 300, rejoin: 200), patch("p", 100, 500, loop: "c")])
        let from = instant(2027, 1, 15, 12, 0), shown = try drive(p, from: from, seconds: 8616)
        XCTAssertTrue(Set(shown.map(\.id)).isSuperset(of: ["one", "two", "p"]))
        XCTAssertFalse(shown.contains { $0.id == "wrap" })
        XCTAssertEqual(shown.filter { $0.id == "late" }.count, shown.filter { $0.id == "early" }.count)
        XCTAssertEqual(try XCTUnwrap(at(p, from.addingTimeInterval(8640 - 24.5))).next?.startsIn ?? 0, 0.5, accuracy: 2e-3)
    }

    func testValidation() throws {
        var loop = clip("a")
        loop.stops = [FrameInterval(start: 1000, count: 200)]
        func omitted(_ s: Segment) -> Bool {
            let r = ManifestValidator.validate(pack("tokyo", [loop, s]))
            XCTAssertTrue(r.isImportable)
            return r.manifest!.segments.count == 1 && r.issues.contains { $0.severity == .omitted }
        }
        XCTAssertFalse(omitted(branch("x", exit: 600, frames: 360, rejoin: 1000)))
        XCTAssertFalse(omitted(patch("x", 1700, 2000)))
        XCTAssertFalse(omitted(patch("x", 1000, 1200)), "a cab may cross while the car waits")
        for bad in [branch("x", exit: 600, frames: 360, rejoin: 1001), branch("x", exit: 1500, frames: 900, rejoin: 1100), branch("x", exit: 1800, frames: 360, rejoin: 10),
                    branch("x", exit: 10, frames: 60, rejoin: 70), branch("x", exit: 10, frames: 360, rejoin: 370, loop: "b"),
                    patch("x", 0, 300, x: 2200), patch("x", 0, 300, x: 3), patch("x", 0, 1900), patch("x", 0, 300) { $0.feather = 151 }, patch("x", 0, 300) { $0.f1 = 299 },
                    patch("x", 0, 300) { $0.hours = HourRange(from: 3, to: 3) }, patch("x", 0, 300) { $0.months = [13] }, patch("x", 0, 300) { $0.chance = 0 },
                    clip("x", .event)] {
            XCTAssertTrue(omitted(bad), "\(bad.event as Any)")
        }
        loop.stops = [FrameInterval(start: 1700, count: 200)]
        XCTAssertFalse(ManifestValidator.validate(pack("tokyo", [loop])).isImportable)
        let text = #"{"form":"patch","loop":"a","rarity":"legendary","tags":["hero"],"f0":1,"f1":3,"rect":{"x":0,"y":0,"width":2,"height":2},"feather":0,"hours":{"from":22,"to":5},"occasion":"new-year"}"#
        let e = try JSONDecoder().decode(EventSpec.self, from: Data(text.utf8))
        XCTAssertTrue(e.isMajor && e.kind == .ordinary && e.occasion == .newYear)
    }
}
