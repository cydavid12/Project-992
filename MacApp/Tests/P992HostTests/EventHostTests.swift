import P992Core
import XCTest
@testable import P992Host

private let branches = [branch("pass", 600, 360, 960), branch("push", 1200, 450, 1650, .spirited)]
private func branch(_ id: String, _ exit: Int, _ frames: Int, _ rejoin: Int, _ kind: EventKind = .ordinary) -> Segment {
    var s = seg(id, .event, 1, seam: nil)
    s.frameCount = frames
    s.event = EventSpec(form: .branch, loop: "a", kind: kind, exitFrame: exit, rejoinFrame: rejoin)
    return s
}
private func patch(_ id: String, _ f0: Int, _ f1: Int) -> Segment {
    var s = seg(id, .event, 1, seam: nil)
    s.frameCount = f1 - f0; s.media.width = 400; s.media.height = 300
    s.event = EventSpec(form: .patch, loop: "a", f0: f0, f1: f1, rect: PixelRect(x: 0, y: 200, width: 400, height: 300), feather: 20)
    return s
}

final class EventHostTests: XCTestCase {
    /// Every branch is cut in at its exit frame and out at its rejoin frame, and the tunnel still starts on time.
    func testBranchesCutBothWays() {
        for extra in [branches, [branch("pass", 600, 360, 910), branch("push", 1200, 450, 1700, .spirited)]] {
            var r = Rig(library([seg("a")] + tunnels + extra), 14 * 60 + 25)
            r.run(8580 + 60)                                                // across Miami to Dubai at 16:48
            XCTAssertGreaterThan(r.seen.filter { $0.segment.kind == .event }.count, 30)
            XCTAssertEqual(Set(r.seen.dropFirst().map(\.entry)), [.cut])
            for (a, b) in zip(r.seen, r.seen.dropFirst()) {
                XCTAssertEqual(a.clip.end, b.clip.start, accuracy: 1e-6)
                if let e = b.segment.event {
                    XCTAssertEqual(a.clip.mediaEnd * 30, Double(e.exitFrame!), accuracy: 1e-6)
                    XCTAssertEqual(b.clip.mediaStart, 0)
                }
                if let e = a.segment.event { XCTAssertEqual(b.clip.mediaStart * 30, Double(e.rejoinFrame!), accuracy: 1e-6) }
                if b.segment.id == "out" { XCTAssertEqual(a.clip.mediaEnd, 60, accuracy: 1e-6) }
            }
            let arrival = r.seen.last { $0.segment.id == "in" }!
            XCTAssertEqual(r.seen.filter { $0.segment.id == "out" }.count, 1)
            XCTAssertEqual(arrival.locationID, "dubai")
        }
    }

    func testPatchesAreLockedToTheLoopFrame() {
        var r = Rig(library([seg("a")] + tunnels + [patch("bus", 1700, 2000), patch("cab", 300, 600)]), 14 * 60 + 25)
        var last: [UInt64: Int] = [:], whole = 0, crossed = false
        for _ in 0..<Int(2000 * 30) {
            r.run(1.0 / 30, step: 1.0 / 30)
            let loop = Int(r.last.media * 30 + 1e-6)
            for p in r.last.patches {
                guard let f = p.frame else { continue }
                XCTAssertEqual(loop, (p.segment.event!.f0! + f) % 1800)
                if let before = last[p.key] { XCTAssertTrue((0...2).contains(f - before)) } else { XCTAssertLessThan(f, 2) }
                if p.segment.id == "bus", loop < 200 { crossed = true }
                if f == p.segment.frameCount - 1 { whole += 1 }
                last[p.key] = f
                XCTAssertLessThan(p.clip.serial, 0)
            }
        }
        XCTAssertTrue(crossed)
        XCTAssertGreaterThan(whole, 8)

        // Coming in halfway shows no half patch, and a dropped one stays away.
        for offset in 0..<40 {
            var late = Rig(library([seg("a"), patch("bus", 1700, 2000)]), 14 * 60 + 25 + Double(offset) * 0.5)
            late.run(0.2)
            XCTAssertFalse(late.last.patches.contains { ($0.frame ?? 0) > 5 })
        }
        while r.last.patches.first?.frame == nil { r.run(0.1) }
        let key = r.last.patches[0].key
        r.director.dropPatch(key: key)
        r.run(1)
        XCTAssertFalse(r.last.patches.contains { $0.key == key })
    }

    func testSwitchingEventsNeverBreaksThePicture() {
        var r = Rig(library([seg("a")] + tunnels + branches), 14 * 60 + 25)
        var on = EventPolicy(), off = EventPolicy()
        on.occasional = true; off.occasional = false; off.spirited = false
        for i in 0..<105 {
            r.director.allow(i % 2 == 0 ? on : off)
            r.run(83.7)
            if i % 2 == 1 { XCTAssertNotEqual(r.last.now?.segment.kind, .event) }
        }
        XCTAssertEqual(Set(r.seen.dropFirst().map(\.entry)), [.cut])
        XCTAssertTrue(r.seen.contains { $0.segment.kind == .event })
        for s in r.seen where s.segment.kind == .event { XCTAssertEqual(s.clip.mediaStart, 0) }
        XCTAssertTrue(r.seen.contains { $0.segment.id == "out" })
    }

    func testCueReachesTheScreen() {
        for mode in [RouteMode.automatic, .manual(locationID: "tokyo")] {
            var r = Rig(library([seg("a")] + tunnels + branches), 14 * 60 + 40, mode: mode), policy = EventPolicy()
            policy.occasional = false                                       // only the person's own cue remains
            r.director.allow(policy)
            r.run(100)
            XCTAssertFalse(r.seen.contains { $0.segment.kind == .event })
            r.director.cueSpirited()
            r.run(75)
            XCTAssertEqual(r.seen.filter { $0.segment.id == "push" }.count, 1, "\(mode)")
            r.run(600)
            XCTAssertEqual(r.seen.filter { $0.segment.kind == .event }.count, 1)
            XCTAssertEqual(Set(r.seen.dropFirst().map(\.entry)), [.cut])
        }
    }

    func testMacReactions() {
        func plan(_ change: (inout HostConditions, inout HostChoices) -> Void) -> RenderPlan {
            var c = HostConditions(), u = HostChoices(), p = PowerPolicy()
            c.batteryFraction = 0.8
            change(&c, &u)
            return p.plan(c, u, contentFPS: 30)
        }
        func events(_ p: RenderPlan) -> [Bool] { [p.secondaryEvents, !p.calmDriving] }
        XCTAssertEqual(events(plan { _, _ in }), [true, true])
        XCTAssertEqual(events(plan { c, _ in c.onExternalPower = false }), [true, false])
        XCTAssertEqual(events(plan { c, _ in c.onExternalPower = false; c.batteryFraction = 0.19 }), [false, false])
        XCTAssertEqual(events(plan { c, u in c.onExternalPower = false; c.batteryFraction = 0.19; u.macReactions = false }), [true, true])
        XCTAssertEqual(events(plan { c, u in c.onExternalPower = false; c.batteryFraction = 0.19; u.reactToLowBattery = false }), [true, false])
        XCTAssertEqual(events(plan { c, _ in c.systemLowPower = true }), [false, false])
        XCTAssertEqual(events(plan { c, _ in c.thermal = .serious }), [false, false])
        XCTAssertEqual(events(plan { c, u in c.thermal = .serious; u.reactToHeat = false }), [true, true])
        XCTAssertEqual(events(plan { c, u in c.thermal = .critical; u.macReactions = false }), [false, false])
        XCTAssertEqual(events(plan { _, u in u.quietMode = true }), [false, false])
        XCTAssertEqual(events(plan { c, _ in c.reduceMotion = true }), [false, false])
        XCTAssertEqual(events(plan { _, u in u.occasionalEvents = false }), [false, true])

        var plug = PlugCue(), c = HostConditions()
        XCTAssertFalse(plug.observe(c, now: 0))
        c.batteryFraction = 0.5
        XCTAssertFalse(plug.observe(c, now: 1), "launch on power is not a cue")
        c.onExternalPower = false; XCTAssertFalse(plug.observe(c, now: 2))
        c.onExternalPower = true; XCTAssertTrue(plug.observe(c, now: 3)); XCTAssertFalse(plug.observe(c, now: 4))
        c.onExternalPower = false; _ = plug.observe(c, now: 5)
        c.onExternalPower = true; XCTAssertFalse(plug.observe(c, now: 6), "loose plug")
        c.onExternalPower = false; _ = plug.observe(c, now: 700)
        plug.reset(); c.onExternalPower = true; XCTAssertFalse(plug.observe(c, now: 1400), "connected while asleep")
    }

    func testPatchGateAndEdges() {
        var g = PatchGate()
        XCTAssertEqual(g.opacity(key: 1, frame: 0, hasPicture: false), 0)
        XCTAssertEqual(g.opacity(key: 1, frame: 2, hasPicture: true), 1)
        XCTAssertEqual(g.opacity(key: 1, frame: 2, hasPicture: false), 1, "paused")
        XCTAssertEqual(g.opacity(key: 1, frame: 5, hasPicture: false), 1)
        var weights: [Double] = []
        for f in 6..<30 { if let w = g.opacity(key: 1, frame: f, hasPicture: false) { weights.append(w) } else { break } }
        XCTAssertEqual(weights.count, 8); XCTAssertEqual(weights, weights.sorted(by: >))
        XCTAssertNil(PatchGate().copy { $0.opacity(key: 2, frame: 3, hasPicture: false) }, "late from the start: never shown")
        XCTAssertNil(PatchGate().copy { $0.opacity(key: 2, frame: 40, hasPicture: true) })

        let f = PatchFrame(patch("x", 0, 300).event, sourceWidth: 2560, sourceHeight: 1664)!
        func w(_ x: Double, _ y: Double) -> Double { PatchFrame.weight(x: x, y: y, width: 400, height: 300, edges: f) }
        XCTAssertEqual([w(0, 150), w(200, 150), w(400, 150), w(200, 0), w(200, 10)], [1, 1, 0, 0, 0.5])
        XCTAssertNil(PatchFrame(patch("x", 0, 300).event, sourceWidth: 380, sourceHeight: 1664))
        XCTAssertNil(PatchFrame(nil, sourceWidth: 380, sourceHeight: 1664))
    }

    func testSoundFollowsSpeed() throws {
        func track(_ json: String) -> SoundTrack? {
            let url = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
            defer { try? FileManager.default.removeItem(at: url) }
            try? Data(json.utf8).write(to: url)
            return SoundTrack.load(url)
        }
        var r = Rig(library([seg("a")]), 14 * 60 + 25)
        r.run(0.1)
        let show = r.last.now!
        let t = try XCTUnwrap(track(#"{"schema":"p992.sound-track/1","time":[0,2,3],"speed":[10,20,30],"throttle":[0.2,1,0],"gear":[2,2,3]}"#))
        let a = SoundTrack.scene(for: show, track: t, media: 0), b = SoundTrack.scene(for: show, track: t, media: 1), c = SoundTrack.scene(for: show, track: t, media: 9)
        XCTAssertEqual([a.speed, b.speed, c.speed], [10, 15, 30])
        XCTAssertEqual(b.throttle, 0.6, accuracy: 1e-9)
        XCTAssertEqual([a.gear, c.gear], [2, 3])
        XCTAssertEqual(b.rpm / a.rpm, 1.5, accuracy: 1e-9)
        let old = try XCTUnwrap(track(#"{"schema":"p992.sound-track/1","rate":10,"rpm":[1000,3000],"speed":[1,2]}"#))
        XCTAssertEqual(SoundTrack.scene(for: show, track: old, media: 0.05).rpm, 2000, accuracy: 1e-6)
        for bad in [#""rate":10,"speed":[1]"#, #""speed":[1],"gear":[1]"#, #""time":[1,1],"speed":[1,2],"gear":[1,1]"#, #""rate":10,"speed":[1],"gear":[9]"#] {
            XCTAssertNil(track("{\"schema\":\"p992.sound-track/1\",\(bad)}"), bad)
        }
    }

    func testMenuIsHonestAboutMissingMedia() {
        XCTAssertEqual(MenuText.missingEvents(in: library([seg("a")]))?.hasPrefix("No event scenes"), true)
        XCTAssertEqual(MenuText.missingEvents(in: library([seg("a")] + branches)), "No scenes are installed yet for calendar dates, a birthday.")
        var cake = patch("cake", 0, 300), bats = patch("bats", 0, 300)
        cake.event?.occasion = .birthday; bats.event?.occasion = .halloween
        XCTAssertNil(MenuText.missingEvents(in: library([seg("a"), cake, bats] + branches)))
    }
}

private extension PatchGate {
    func copy(_ body: (inout PatchGate) -> Double?) -> Double? { var g = self; return body(&g) }
}
