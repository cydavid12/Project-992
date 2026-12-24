import XCTest
@testable import P992Core

private func patch(_ id: String, _ f0: Int, _ f1: Int, x: Int = 0, _ rarity: EventRarity? = nil, edit: (inout EventSpec) -> Void = { _ in }) -> Segment {
    var e = EventSpec(form: .patch, loop: "a", rarity: rarity, f0: f0, f1: f1, rect: PixelRect(x: x, y: 200, width: 400, height: 300), feather: 24)
    edit(&e)
    var s = clip(id, .event, seam: nil)
    s.frameCount = f1 - f0; s.media.width = 400; s.media.height = 300; s.event = e
    return s
}

final class FeatureTests: XCTestCase {
    let day = CivilDate(year: 2027, month: 3, day: 1), start = instant(2027, 3, 1, 12, 0)

    func testOdometerCountsOnlyRealDriving() {
        var log = TripLog()
        XCTAssertTrue(log.isEmpty)
        for i in 0..<100 { log.drive(speed: 20, measured: true, elapsed: 0.5, at: "norway", on: start + Double(i) / 2, day: day) }
        XCTAssertEqual(log.metres, 1000, accuracy: 1e-9)
        XCTAssertEqual(log.places["norway"]!.metres, 1000, accuracy: 1e-9)
        XCTAssertEqual(log.places["norway"]!.seconds, 50, accuracy: 1e-9)
        XCTAssertEqual(log.estimatedMetres, 0)
        let before = log
        XCTAssertFalse(log.drive(speed: 20, measured: true, elapsed: 3600, at: "norway", on: start, day: day), "sleep is not road")
        log.drive(speed: .nan, measured: true, elapsed: 1, at: "norway", on: start, day: day)
        log.drive(speed: 20, measured: true, elapsed: -1, at: "norway", on: start, day: day)
        XCTAssertEqual(log, before)
        log.drive(speed: 14, measured: false, elapsed: 1, at: "norway", on: start, day: day)
        XCTAssertEqual(log.estimatedMetres, 14)
        XCTAssertEqual(log.metres, 1014, accuracy: 1e-9)
        log.drive(speed: 5000, measured: true, elapsed: 1, at: "norway", on: start, day: day)
        XCTAssertEqual(log.metres, 1104, accuracy: 1e-9, "a damaged track cannot run away")
    }

    func testVisits() {
        var log = TripLog(), at = start
        func go(_ place: String, _ seconds: Int) { for _ in 0..<seconds { log.drive(speed: 10, measured: true, elapsed: 1, at: place, on: at, day: day); at += 1 } }
        go("tokyo", 10); go("miami", 30)
        XCTAssertNil(log.places["tokyo"], "passing through is not a visit")
        XCTAssertEqual(log.places["miami"]?.visits, 1)
        log.interrupt(); at += 60
        go("miami", 30)
        XCTAssertEqual(log.places["miami"]?.visits, 1, "a short break belongs to the same visit")
        go("tokyo", 30); at += 7200; go("miami", 30)
        XCTAssertEqual(log.places["miami"]?.visits, 2)
        XCTAssertEqual(log.places["miami"]!.first.timeIntervalSince(start), 29, accuracy: 1)
    }

    func testStreaks() throws {
        var log = TripLog()
        func drive(_ offset: Int, _ seconds: Int = 61) {
            for _ in 0..<seconds { log.drive(speed: 10, measured: true, elapsed: 1, at: "miami", on: start, day: CivilDate(dayNumber: day.dayNumber + offset)) }
        }
        drive(0); drive(1); drive(2)
        XCTAssertEqual(log.streak(on: CivilDate(dayNumber: day.dayNumber + 2)), 3)
        XCTAssertEqual(log.streak(on: CivilDate(dayNumber: day.dayNumber + 3)), 3, "alive until the day is over")
        XCTAssertEqual(log.streak(on: CivilDate(dayNumber: day.dayNumber + 4)), 0)
        drive(3, 30)
        XCTAssertEqual(log.days, 3, "half a minute is no day")
        drive(5); drive(1)                                                          // a gap, then a clock set back
        XCTAssertEqual([log.days, log.longestStreak, log.streak(on: CivilDate(dayNumber: day.dayNumber + 5))], [4, 3, 1])
        let copy = try JSONDecoder().decode(TripLog.self, from: JSONEncoder().encode(log))
        XCTAssertEqual(copy, log)
        let broken = try JSONDecoder().decode(TripLog.self, from: Data(#"{"metres": -4, "days": "x", "places": 3, "run": 2}"#.utf8))
        XCTAssertEqual([broken.metres, Double(broken.days), Double(broken.longestStreak)], [0, 0, 2])
        log.reset()
        XCTAssertTrue(log.isEmpty)
    }

    func testAlbumHidesWhatWasNotSeen() {
        let events = [patch("masked-acrobat", 0, 90, .legendary) { $0.tags = ["figure"] }, patch("night-train", 200, 290),
                      patch("gold-supercar", 400, 490, .uncommon), patch("quiet-one", 600, 690) { $0.secret = true }]
        let library = planner([pack("tokyo", [clip("a")] + events), pack("miami", [clip("a")])]).library
        var memory = EventMemory()
        XCTAssertEqual(memory.album(in: library).map(\.locationID), ["tokyo"], "a place without events has no page")
        XCTAssertTrue(memory.album(in: library)[0].entries.allSatisfy { $0.isLocked && $0.title == nil })
        memory.record(events[0], at: "tokyo", on: start)
        memory.record(events[0], at: "tokyo", on: start + 90)
        let page = memory.album(in: library)[0]
        XCTAssertEqual(page.entries.map(\.id), ["masked-acrobat", "night-train", "gold-supercar", "quiet-one"])
        XCTAssertEqual(page.entries[0].title, "Masked acrobat")
        XCTAssertEqual(page.entries[0].first, start)
        XCTAssertEqual(page.entries[0].count, 2)
        XCTAssertEqual(page.entries.map(\.subject), [.figure, .rail, .car, .other])
        XCTAssertEqual(page.completion, 0.25)
        XCTAssertEqual(AlbumSubject(id: "supercar-spins", tags: ["crash"]), .crash)
        XCTAssertEqual(AlbumSubject(id: "carnival", tags: []), .other, "whole words only")
    }

    /// The pace changes how many events there are and never breaks the rules between them.
    func testPaces() {
        let schedule = RouteSchedule()
        let events = (0..<8).map { patch("e\($0)", $0 * 200 + 40, $0 * 200 + 130) } + [patch("r1", 100, 200, .rare), patch("r2", 900, 1000, .legendary),
                     patch("c", 1200, 1290, .rare) { $0.tags = ["crash"] }]
        var counts: [EventPace: Int] = [:]
        for pace in EventPace.allCases {
            var p = planner(["miami", "dubai"].map { pack($0, [clip("a")] + events + [clip("out", .departure, seconds: 12), clip("in", .arrival, seconds: 12)]) })
            p.events.pace = pace
            var starts: [(id: String, at: Double, major: Bool)] = [], keys = Set<UInt64>(), t = 0.0
            let from = instant(2027, 3, 1, 14, 24)
            while t < 8630 {
                let pos = schedule.position(at: from + t, timeZone: utc, playable: p.playableLocationIDs)
                for c in p.moment(at: pos)?.patches ?? [] where keys.insert(c.key).inserted {
                    starts.append((c.segment.id, t + c.startsIn, c.segment.event!.isMajor))
                }
                t += 10
            }
            starts.sort { $0.at < $1.at }
            counts[pace] = starts.count
            let majors = starts.filter(\.major)
            for (a, b) in zip(majors, majors.dropFirst()) { XCTAssertGreaterThanOrEqual(b.at - a.at, 720) }
            XCTAssertLessThanOrEqual(starts.filter { $0.id == "c" }.count, 1)
            XCTAssertTrue(starts.allSatisfy { $0.at >= 24 && $0.at <= 8640 - 36 }, "quiet at both tunnels")
            for (a, b) in zip(starts, starts.dropFirst()) { XCTAssertNotEqual(a.id, b.id) }
            if pace == .calm { for (a, b) in zip(starts, starts.dropFirst()) where !a.major { XCTAssertTrue(b.at - a.at >= 240 || b.at - a.at < 4) } }
        }
        XCTAssertLessThan(Double(counts[.calm]!), 0.5 * Double(counts[.normal]!), "\(counts)")
        XCTAssertGreaterThan(Double(counts[.lively]!), 1.2 * Double(counts[.normal]!), "\(counts)")
    }

    func testNewPreferencesSurviveAndRepair() throws {
        var c = RuntimeCheckpoint(installationSeed: 1)
        c.preferences.driveMode = .roadTrip; c.preferences.look = .noir; c.preferences.corner = .topRight; c.preferences.restMinutes = 10
        c.preferences.shortcuts = ["next": KeyCombo(keyCode: 45, modifiers: [.command, .control], label: "n")]
        c.tripLog = TripLog()
        XCTAssertEqual(try JSONDecoder().decode(RuntimeCheckpoint.self, from: JSONEncoder().encode(c)), c)
        let old = try JSONDecoder().decode(UserPreferences.self, from: Data(#"{"muted": false}"#.utf8))
        XCTAssertFalse(old.muted || old.lensEffects || old.pointerParallax || old.cornerDisplay)
        XCTAssertEqual([old.driveMode == .automatic, old.look == .natural, old.shortcuts.isEmpty, old.displayContent == .same], [true, true, true, true])
        let bad = try JSONDecoder().decode(UserPreferences.self, from: Data(#"{"look": "sepia", "roadTripMinutes": 0, "workMinutes": 9999, "lookIntensity": 7, "shortcuts": [1]}"#.utf8))
        XCTAssertEqual([bad.roadTripMinutes, bad.workMinutes], [3, 120])
        XCTAssertEqual(bad.look, .natural); XCTAssertEqual(bad.lookIntensity, 1); XCTAssertTrue(bad.shortcuts.isEmpty)
    }

    func testSunMarks() throws {
        var s = clip("a")
        XCTAssertFalse(String(decoding: try JSONEncoder().encode(s), as: UTF8.self).contains("\"sun\""), "packs without a sun are written as before")
        XCTAssertNil(s.sun(atFrame: 0))
        s.sun = [SunMark(frame: 100, x: 0.2, y: 0.1, strength: 0), SunMark(frame: 200, x: 0.4, y: 0.3)]
        XCTAssertEqual(try JSONDecoder().decode(Segment.self, from: JSONEncoder().encode(s)), s)
        XCTAssertNil(s.sun(atFrame: 99)); XCTAssertNil(s.sun(atFrame: 100)); XCTAssertNil(s.sun(atFrame: 201))
        let half = try XCTUnwrap(s.sun(atFrame: 150))
        XCTAssertEqual(half.x, 0.3, accuracy: 1e-9); XCTAssertEqual(half.y, 0.2, accuracy: 1e-9); XCTAssertEqual(half.strength, 0.5, accuracy: 1e-9)
        XCTAssertEqual(s.sun(atFrame: 200)?.strength, 1)
        s.sun.reverse()
        let report = ManifestValidator.validate(pack("miami", [s]))
        XCTAssertTrue(report.isImportable)
        XCTAssertEqual(report.manifest?.segments[0].sun, [])
        XCTAssertEqual(report.issues.map(\.field), ["segments[0].sun"])
    }
}
