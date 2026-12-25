import Foundation
import P992Core
import XCTest
@testable import P992Host

private func chapter(_ order: Int, _ seconds: Int, joins: Bool = true, leaves: Bool = false, arrival: Int? = nil) -> Segment {
    var s = seg("ch\(order)", .chapter, seconds)
    s.chapter = ChapterSpec(order: order, title: "Stretch \(order)", joinsNext: joins, joinsDeparture: leaves, arrivalFrame: arrival)
    return s
}
private func library(_ chapters: [Segment], of planned: Int, places: [String] = RouteSchedule.defaultOrder) -> PackLibrary {
    var all: [String: LocationStatus] = [:]
    for id in RouteSchedule.defaultOrder {
        var m = manifest(id, chapters + tunnels)
        m.route = RoutePlan(chapters: planned)
        all[id] = places.contains(id) ? .ready(m) : .missing(reason: "test")
    }
    return PackLibrary(locations: all)
}
private let five = [chapter(1, 90), chapter(2, 150), chapter(3, 75, leaves: true), chapter(4, 200), chapter(5, 120)]

final class ChapterHostTests: XCTestCase {
    /// Every join must be gapless; an exact cut is only allowed on matching frames; a dissolve needs both pictures.
    private func inspect(_ seen: [ShowClip], of count: Int = 5, file: StaticString = #filePath, line: UInt = #line) {
        for (a, b) in zip(seen, seen.dropFirst()) {
            XCTAssertEqual(a.clip.end, b.clip.start, accuracy: 1e-6, file: file, line: line)
            switch b.entry {
            case .cut:
                if a.segment.kind == .chapter, b.segment.kind == .chapter, a.segment.id != b.segment.id {
                    XCTAssertEqual(a.segment.chapter!.order % count + 1, b.segment.chapter!.order, file: file, line: line)
                    XCTAssertEqual(a.clip.mediaEnd, a.segment.duration, accuracy: 1e-6, file: file, line: line)
                    XCTAssertEqual(b.clip.mediaStart, 0, file: file, line: line)
                }
            case .dissolve(let s):
                XCTAssertGreaterThan(s, 0.3, file: file, line: line)
                XCTAssertLessThanOrEqual(a.clip.mediaEnd + s, a.segment.duration + 1e-6, "\(a.segment.id) must run on", file: file, line: line)
            case .crossfade: XCTFail("a hard blend from \(a.segment.id) to \(b.segment.id)", file: file, line: line)
            case .appear: break
            }
            if a.segment.kind == .chapter, b.segment.kind == .chapter, a.segment.id == b.segment.id {
                XCTAssertEqual(b.entry, .cut, "twice in a row", file: file, line: line)
                XCTAssertEqual(a.clip.mediaEnd, b.clip.mediaStart, accuracy: 1e-6, file: file, line: line)
            }
        }
    }

    func testAWholeVisitArrivesDissolvesAndLeavesExactlyOnTime() throws {
        var r = Rig(library(five, of: 5), 14 * 60 + 23)                     // a minute before Miami begins at 14:24
        let start = r.wall
        r.run(60 + 8640 + 30, step: 0.25)
        inspect(r.seen)
        let arrival = try XCTUnwrap(r.seen.firstIndex { $0.segment.id == "in" })
        XCTAssertEqual(r.seen[arrival + 1].entry, .dissolve(2))
        XCTAssertEqual(r.seen[arrival].clip.mediaEnd, 10, accuracy: 1e-6, "the arrival runs on under the first chapter")
        let out = try XCTUnwrap(r.seen.last { $0.segment.id == "out" })
        XCTAssertEqual(out.locationID, "miami")
        XCTAssertEqual(out.entry, .cut, "chapter 3 leads into the tunnel")
        XCTAssertEqual(r.seen[r.seen.count - 3].segment.id == "out" || r.seen[r.seen.count - 4].segment.id == "out", true)
        XCTAssertEqual(start.timeIntervalSince(r.wall) + 60 + 8640 + 30, 0, accuracy: 0.01)
        XCTAssertEqual(out.clip.start - r.seen[0].clip.start, 60 + 8640 - 24, accuracy: 0.05)
        XCTAssertEqual(MenuText.chapter(r.last.now, in: r.director.planner.library)?.contains("of 5"), true)
    }

    func testDissolveKeepsBothPicturesMovingAndHoldsInAPause() throws {
        var r = Rig(library([chapter(1, 60, joins: false), chapter(2, 60, joins: false)], of: 9, places: ["miami"]), 15 * 60)
        while r.last.leaving == nil { r.run(0.1) }
        let a = r.last.leavingMedia, show = try XCTUnwrap(r.last.now)
        r.run(0.5)
        XCTAssertEqual(r.last.leavingMedia - a, 0.5, accuracy: 0.05)
        XCTAssertNotEqual(r.last.leaving?.segment.id, show.segment.id)
        var f = CrossFader()
        let w = f.weight(for: show, host: r.host, media: r.last.media)
        XCTAssertTrue((0.05..<0.6).contains(w), "\(w)")
        r.run(5, active: false)
        XCTAssertNotNil(r.last.leaving)
        XCTAssertEqual(f.weight(for: show, host: r.host, media: r.last.media), w, accuracy: 0.08)
        r.run(2)
        XCTAssertNil(r.last.leaving)
        inspect(r.seen)
    }

    func testNewChaptersArePickedUpWithoutAJump() {
        for wait in [35.0, 400, 3000, 8300] {
            var r = Rig(library([five[0], five[1], five[3]], of: 5), 14 * 60 + 24)
            r.run(wait)
            let before = r.last.now!.clip.serial
            r.director.replaceLibrary(library(five, of: 5))
            r.run(0.2)
            XCTAssertEqual(r.last.now?.clip.serial, before, "the film on screen goes on")
            r.run(8700 - wait, step: 0.25)
            inspect(r.seen)
            XCTAssertTrue(r.seen.contains { $0.segment.id == "ch3" } || wait > 8000)
            let out = r.seen.last { $0.segment.id == "out" }!
            XCTAssertEqual(out.clip.start - r.seen[0].clip.start, 8640 - 24, accuracy: 0.05)
        }
    }

    func testSleepDamageAndLockedPlace() throws {
        var r = Rig(library(five, of: 5), 14 * 60 + 30)
        r.run(100)
        r.wall += 1800; r.up += 1800                                       // asleep: the display clock stood still
        r.director.restart()
        r.run(1)
        var other = Rig(library(five, of: 5), 14 * 60 + 30)
        other.wall = r.wall - 1; other.run(1)
        XCTAssertEqual(r.last.now?.segment.id, other.last.now?.segment.id, "a relaunch lands on the same picture")
        XCTAssertEqual(r.last.media, other.last.media, accuracy: 0.3)

        // A film that cannot be opened is left out; the rest goes on to an exact departure.
        r.run(20)
        r.seen = []
        r.director.fail(serial: r.last.now!.clip.serial)
        r.run(200)
        inspect(Array(r.seen.dropFirst()))

        // Locked: the tunnel leads into the chapter that the arrival was filmed for, and the drive goes on for ever.
        var l = Rig(library([chapter(1, 90), chapter(2, 90, arrival: 360), chapter(3, 90)], of: 3), 14 * 60 + 30)
        l.run(5)
        l.director.request(locationID: "tokyo")
        l.run(9000, step: 0.25)
        inspect(l.seen.filter { $0.locationID == "tokyo" }, of: 3)
        let i = try XCTUnwrap(l.seen.firstIndex { $0.segment.id == "in" })
        XCTAssertEqual(l.seen[i + 1].segment.id, "ch2"); XCTAssertEqual(l.seen[i + 1].entry, .cut); XCTAssertEqual(l.seen[i + 1].clip.mediaStart, 12, accuracy: 1e-6)
        XCTAssertFalse(l.seen.dropFirst(i + 1).contains { $0.entry != .cut }, "a closed route needs no dissolve")
        l.director.followClock()
        l.run(60)
        XCTAssertEqual(l.last.now?.locationID, "dubai")
    }

    func testAcrossBothClockChanges() {
        let zone = TimeZone(identifier: "America/New_York")!
        var c = Calendar(identifier: .gregorian); c.timeZone = zone
        for (month, day) in [(3, 14), (11, 7)] {
            var r = Rig(library(five, of: 5), 0)
            r.wall = c.date(from: DateComponents(year: 2027, month: month, day: day, hour: 0, minute: 5))!
            r.zone = zone
            r.run(6 * 3600, step: 0.25)
            inspect(r.seen)
            XCTAssertEqual(r.seen.filter { $0.segment.id == "out" }.count, r.seen.filter { $0.segment.id == "in" }.count)
            XCTAssertGreaterThanOrEqual(r.seen.filter { $0.segment.id == "out" }.count, 2)
        }
    }
}
