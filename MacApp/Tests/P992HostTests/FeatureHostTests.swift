import P992Core
import XCTest
@testable import P992Host

final class FeatureHostTests: XCTestCase {
    func testDriveModes() {
        XCTAssertEqual(DriveControl.entering(.stay, from: .automatic), .stayHere)
        XCTAssertEqual(DriveControl.entering(.roadTrip, from: .calm), .stayHere)
        XCTAssertEqual(DriveControl.entering(.automatic, from: .show), .followClock)
        XCTAssertEqual(DriveControl.entering(.calm, from: .roadTrip), .followClock)
        XCTAssertNil(DriveControl.entering(.calm, from: .automatic))
        XCTAssertEqual(DriveMode.allCases.map(DriveControl.afterPick), [.stay, .stay, .roadTrip, .calm, .show])
        XCTAssertEqual(DriveMode.allCases.map(DriveControl.afterFollow), [.automatic, .automatic, .automatic, .calm, .show])
        XCTAssertEqual(DriveControl.atLaunch(.automatic, route: .manual(locationID: "miami")).mode, .stay)
        XCTAssertTrue(DriveControl.atLaunch(.stay, route: .automatic).lockFirst)
        XCTAssertFalse(DriveControl.atLaunch(.calm, route: .manual(locationID: "miami")).lockFirst)
        var m = DriveMode.automatic
        for _ in 0..<5 { m = DriveControl.next(after: m) }
        XCTAssertEqual(m, .automatic)
        XCTAssertLessThan(DriveMode.calm.volume, 1)
    }

    /// A road trip through the real director: ten places in route order, a few minutes each, whatever the clock says.
    func testRoadTripVisitsAllTenPlaces() {
        var r = Rig(library([seg("a")] + tunnels), 15 * 60, mode: .manual(locationID: "miami")), trip = RoadTrip(), order: [String] = []
        for _ in 0..<Int(10.5 * 4 * 60 * 2) {
            r.run(0.5, step: 0.5)
            let place = r.last.now?.locationID
            if let place, order.last != place { order.append(place) }
            if trip.step(place: place, travelling: r.last.pendingLocationID != nil || r.last.now?.segment.kind != .loop, playing: true, elapsed: 0.5,
                         minutes: 3, places: 10) { r.director.requestNext() }
        }
        XCTAssertEqual(Array(order.prefix(11)), ["miami", "dubai", "new-york", "tokyo", "nocturne", "norway", "iceland", "swiss-alps", "amalfi", "elysium", "miami"])
        XCTAssertEqual(Set(r.log.dropFirst()).filter { $0.hasSuffix("/a/crossfade") }, [], "every change uses the tunnels")

        var still = RoadTrip()
        XCTAssertFalse((0..<9999).contains { _ in still.step(place: "miami", travelling: false, playing: false, elapsed: 1, minutes: 3, places: 10) }, "paused")
        XCTAssertFalse((0..<9999).contains { _ in still.step(place: "miami", travelling: false, playing: true, elapsed: 1, minutes: 3, places: 1) }, "one place")
        // Unanswered requests are repeated, not lost and not fired every tick.
        let asked = (0..<600).filter { _ in still.step(place: "miami", travelling: false, playing: true, elapsed: 1, minutes: 3, places: 2) }
        XCTAssertEqual(asked.first, 179)
        XCTAssertTrue((4...6).contains(asked.count), "\(asked)")
    }

    func testSleepTimer() {
        var t = SleepTimer()
        XCTAssertEqual(t.volume(now: 5), 1); XCTAssertFalse(t.step(now: 5))
        t.start(minutes: 15, now: 100)
        XCTAssertEqual(t.remaining(now: 100), 900)
        XCTAssertEqual(t.volume(now: 100 + 850), 1)
        XCTAssertEqual(t.volume(now: 1000 - SleepTimer.fade / 2), 0.25, accuracy: 1e-9)
        XCTAssertFalse(t.step(now: 999)); XCTAssertTrue(t.step(now: 5000), "also after sleep"); XCTAssertFalse(t.step(now: 5001))
        XCTAssertFalse(t.isRunning)
        t.start(minutes: 15, now: 0); t.cancel()
        XCTAssertFalse(t.step(now: 9999))
    }

    func testAmbienceTimer() {
        var t = AmbienceTimer()
        XCTAssertNil(t.reading(now: 0)); XCTAssertFalse(t.wantsTunnel(now: 0, clipEndsIn: 1))
        t.start(work: 25, rest: 5, now: 0)
        XCTAssertEqual(t.reading(now: 60), .init(phase: .work, remaining: 1440, round: 1))
        XCTAssertEqual(t.reading(now: 1500), .init(phase: .rest, remaining: 300, round: 1))
        XCTAssertEqual(t.reading(now: 1800), .init(phase: .work, remaining: 1500, round: 2))
        let asked = (0..<36_000).map { Double($0) / 10 }.filter { t.wantsTunnel(now: $0, clipEndsIn: nil) }
        XCTAssertEqual(asked.count, 4)
        for (a, change) in zip(asked, [1500.0, 1800, 3300, 3600]) { XCTAssertEqual(change - a, 13, accuracy: 0.11) }
        // Changes that passed in sleep ask for nothing afterwards.
        t.start(work: 25, rest: 5, now: 0)
        XCTAssertFalse(t.wantsTunnel(now: 5000, clipEndsIn: nil))
        t.stop(); XCTAssertNil(t.reading(now: 10))
    }

    /// At each change of the interval the car is inside the place's own tunnel, and comes out in the same place.
    func testTheDriveIsInATunnelWhenAnIntervalEnds() {
        for (mode, offset) in [(RouteMode.manual(locationID: "miami"), 0.0), (.manual(locationID: "miami"), 23.0), (.automatic, 7.0), (.automatic, 41.0)] {
            var r = Rig(library([seg("a")] + tunnels), 14 * 60 + 40, mode: mode), t = AmbienceTimer(), depth: [Double] = [], phase: AmbienceTimer.Phase?
            r.run(offset)
            t.start(work: 5, rest: 2, now: r.up)
            for _ in 0..<Int(15 * 60 * 10) {
                r.run(0.1)
                let left = r.last.now.map { $0.clip.mediaEnd - r.last.media }
                if t.wantsTunnel(now: r.up, clipEndsIn: left) { r.director.enterTunnel() }
                let now = t.reading(now: r.up)?.phase
                if let phase, phase != now { depth.append(r.last.now!.enclosure(atMedia: r.last.media)) }
                phase = now
            }
            XCTAssertEqual(depth.count, 4)
            XCTAssertTrue(depth.allSatisfy { $0 > 0.9 }, "\(mode) \(offset) \(depth)")
            XCTAssertEqual(Set(r.seen.map(\.locationID)), ["miami"])
            XCTAssertEqual(r.seen.filter { $0.segment.id == "in" }.count, 4)
            XCTAssertEqual(r.director.route.mode, mode)
            // A loop that gives way early was recorded before it was cut, so it may only end sooner than planned.
            for (a, b) in zip(r.seen, r.seen.dropFirst()) {
                if b.segment.id == "out" { XCTAssertLessThanOrEqual(b.clip.start, a.clip.end + 1e-6) } else { XCTAssertEqual(a.clip.end, b.clip.start, accuracy: 1e-6) }
            }
            if mode != .automatic { XCTAssertFalse(zip(r.seen, r.seen.dropFirst()).contains { $0.segment.id == "in" && $1.entry != .cut }) }
        }
    }

    func testOwnTunnelNeverDisturbsTheRoute() {
        // No clips: nothing happens.
        var r = Rig(library([seg("a")]), 15 * 60)
        r.run(5); XCTAssertFalse(r.director.hasOwnTunnel); r.director.enterTunnel(); r.run(90)
        XCTAssertEqual(Set(r.log.dropFirst()), ["miami/a/cut"])
        // Just before the clock's own tunnel: only that one is shown.
        r = Rig(library([seg("a")] + tunnels), 16 * 60 + 47)
        r.run(5); r.director.enterTunnel(); r.run(120)
        XCTAssertEqual(r.seen.filter { $0.segment.id == "out" }.count, 1)
        XCTAssertEqual(r.last.now?.locationID, "dubai")
        // A pick made inside the tunnel waits for its end and then takes a tunnel of its own.
        r = Rig(library([seg("a")] + tunnels), 15 * 60)
        r.run(5); r.director.enterTunnel(); r.run(20); r.director.request(locationID: "tokyo"); r.run(90)
        XCTAssertEqual(r.last.now?.locationID, "tokyo")
        XCTAssertEqual(r.seen.filter { $0.segment.id == "in" }.map(\.locationID), ["miami", "tokyo"])
    }

    func testLookTables() throws {
        XCTAssertNil(LookTable(.natural))
        let n = LookTable.size
        for look in Look.allCases where look != .natural {
            let v = try XCTUnwrap(LookTable(look)).values
            XCTAssertEqual(v.count, n * n * n * 4)
            func at(_ r: Int, _ g: Int, _ b: Int) -> [Double] { (0..<3).map { Double(v[((b * n + g) * n + r) * 4 + $0]) / 65535 } }
            func luma(_ c: [Double]) -> Double { 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2] }
            let greys = (0..<n).map { luma(at($0, $0, $0)) }
            for (a, b) in zip(greys, greys.dropFirst()) {
                XCTAssertGreaterThan(b, a, "\(look) keeps the order of greys")
                XCTAssertLessThan(b - a, 2.0 / Double(n - 1), "\(look) has no step that would band")
            }
            XCTAssertLessThan(greys[0], 0.04); XCTAssertGreaterThan(greys[n - 1], 0.9)
            let red = at(24, 6, 6), warm = at(16, 16, 16)
            switch look {
            case .noir: XCTAssertEqual(red[0], red[2])
            case .neon: XCTAssertGreaterThan(red[0] - red[2], 18.0 / 32)
            case .golden: XCTAssertGreaterThan(warm[0], warm[2] + 0.05)
            default: XCTAssertGreaterThan(red[0], red[2])
            }
        }
    }

    func testLensEffects() {
        func run(_ minutes: Int, _ edit: (inout LensInput) -> Void) -> (frames: [LensFrame], new: Int) {
            var s = LensState(seed: 3), i = LensInput(), out: [LensFrame] = [], new = 0
            i.enabled = true; i.month = 1; edit(&i)
            for _ in 0..<(minutes * 60 * 10) {
                let before = out.last?.drops.count ?? 0
                out.append(s.step(i, elapsed: 0.1))
                new += max(0, out.last!.drops.count - before)
            }
            return (out, new)
        }
        let rain = run(20) { $0.weather = .rain; $0.locationID = "tokyo" }
        XCTAssertTrue((40...110).contains(rain.new), "rare: \(rain.new) in 20 minutes")
        for f in rain.frames { for d in f.drops {
            XCTAssertTrue((0...1).contains(d.x) && (0...0.95).contains(d.y) && d.radius <= 0.028 && (0...1).contains(d.strength))
            XCTAssertFalse((0.24...0.76).contains(d.x) && d.y > 0.40, "never over the car")
        } }
        XCTAssertTrue(rain.frames.allSatisfy { $0.drops.count <= LensState.mostDrops && $0.fog == 0 && $0.flare == 0 })
        XCTAssertGreaterThan(run(20) { $0.weather = .storm }.new, rain.new)
        XCTAssertTrue(run(20) { $0.weather = .rain; $0.enclosure = 1 }.frames.allSatisfy(\.isEmpty), "dry under a roof")
        XCTAssertTrue(run(20) { $0.weather = .rain; $0.baked = ["lens-drops"] }.frames.allSatisfy(\.isEmpty))
        XCTAssertTrue(run(20) { $0.weather = .clear; $0.locationID = "dubai" }.frames.allSatisfy(\.isEmpty))
        XCTAssertTrue(run(20) { $0.weather = .snow; $0.enabled = false; $0.sun = (0.5, 0.2, 1) }.frames.allSatisfy(\.isEmpty))

        let cold = run(20) { $0.weather = .clear; $0.locationID = "norway" }.frames.map(\.fog)
        XCTAssertGreaterThan(cold.max()!, 0.03); XCTAssertLessThanOrEqual(cold.max()!, LensState.mostFog)
        XCTAssertLessThan(Double(cold.filter { $0 > 0 }.count) / Double(cold.count), 0.1, "clear nearly all the time")
        XCTAssertTrue(run(20) { $0.weather = .clear; $0.locationID = "norway"; $0.month = 7 }.frames.allSatisfy(\.isEmpty))

        let sun = run(1) { $0.weather = .clear; $0.sun = (0.3, 0.2, 1) }.frames.map(\.flare)
        XCTAssertLessThan(sun[0], 0.1); XCTAssertEqual(sun.last!, LensState.mostFlare, accuracy: 1e-3)

        var s = LensState(seed: 3), i = LensInput()
        i.enabled = true; i.weather = .heavyRain
        while s.frame.drops.isEmpty { _ = s.step(i, elapsed: 0.1) }
        let held = s.frame
        XCTAssertEqual(s.step(i, elapsed: 0), held, "a paused picture keeps still")
        // The tunnel clip names no weather; the drops must not vanish at the cut.
        i.weather = nil; i.inTransit = true
        XCTAssertEqual(s.step(i, elapsed: 0.1).drops.count, held.drops.count)
    }

    func testParallax() {
        var p = PointerParallax()
        p.step(pointer: (1, 1), allowed: false, elapsed: 1)
        XCTAssertEqual(p, PointerParallax())
        for _ in 0..<100 { p.step(pointer: (5, -5), allowed: true, elapsed: 0.05) }
        XCTAssertEqual(p.x, PointerParallax.most, accuracy: 1e-5); XCTAssertEqual(p.y, -PointerParallax.most / 2, accuracy: 1e-5)
        for _ in 0..<200 { p.step(pointer: nil, allowed: true, elapsed: 0.05) }
        XCTAssertEqual(p, PointerParallax())
        XCTAssertEqual(PointerParallax.share(metres: 7), 0); XCTAssertEqual(PointerParallax.share(metres: 1000), -0.993, accuracy: 1e-9)
        XCTAssertEqual(PointerParallax.share(metres: 0), 1)
    }

    func testInstrument() {
        let a = InstrumentReading(place: "Norway", metresPerSecond: 25, gear: 4, unit: .automatic, regionUsesMiles: false)
        XCTAssertEqual([a.speedText, a.unit, a.gearText], ["90", "km/h", "4"])
        XCTAssertEqual(a.spoken, "Norway, 90 kilometres per hour, gear 4")
        XCTAssertEqual(InstrumentReading(place: "x", metresPerSecond: 25, gear: 4, unit: .automatic, regionUsesMiles: true).speedText, "56")
        XCTAssertEqual(InstrumentReading(place: "x", metresPerSecond: 25, gear: 4, unit: .kilometres, regionUsesMiles: true).unit, "km/h")
        let none = InstrumentReading(place: "Norway", metresPerSecond: nil, gear: 3, unit: .miles, regionUsesMiles: false)
        XCTAssertEqual([none.speedText, none.gearText, none.spoken], ["–", "–", "Norway"], "nothing is made up without a track")
        XCTAssertEqual(none.lit, 0)
        XCTAssertEqual(InstrumentReading(place: "x", metresPerSecond: 500, gear: 7, unit: .miles, regionUsesMiles: false).lit, InstrumentReading.ticks)
        let o = InstrumentReading.origin(.topRight, area: (100, 50, 1000, 800), size: (200, 80))
        XCTAssertEqual([o.x, o.y], [876, 746])
        let t = SoundTrack(schema: "p992.sound-track/1", rate: 1, time: nil, rpm: nil, speed: [10, 20], throttle: nil, gear: [2, 3], tunnel: nil)
        XCTAssertEqual(t.reading(at: 0.5).speed, 15); XCTAssertEqual(t.reading(at: 9).gear, 3)
        XCTAssertEqual(SoundTrack.pace(track: nil, media: 3), SoundTrack.cruise)
    }

    func testShortcuts() {
        let n = KeyCombo(keyCode: 45, modifiers: [.control, .option, .command], label: "n")
        XCTAssertEqual(n.text, "⌃⌥⌘N"); XCTAssertEqual(n.carbonModifiers, 0x1900)
        XCTAssertNil(ShortcutBook.problem(n, for: .next, in: [:]))
        XCTAssertNil(ShortcutBook.problem(n, for: .next, in: ["next": n]), "recording the same again")
        XCTAssertEqual(ShortcutBook.problem(n, for: .photo, in: ["next": n]), "⌃⌥⌘N is already used for Next place.")
        for m: KeyCombo.Modifiers in [[], .command, .option, [.option, .shift]] {
            XCTAssertNotNil(ShortcutBook.problem(KeyCombo(keyCode: 8, modifiers: m), for: .next, in: [:]))
        }
        XCTAssertNil(ShortcutBook.problem(KeyCombo(keyCode: 105, modifiers: []), for: .next, in: [:]), "F13 alone")
        XCTAssertNotNil(ShortcutBook.problem(KeyCombo(keyCode: 21, modifiers: [.command, .shift]), for: .photo, in: [:]), "screenshots")
        XCTAssertNotNil(ShortcutBook.problem(KeyCombo(keyCode: 900, modifiers: [.command, .shift]), for: .photo, in: [:]))
        let kept = ShortcutBook.usable(["photo": n, "next": n, "unknown": n, "mute": KeyCombo(keyCode: 1, modifiers: [])])
        XCTAssertEqual(kept.map(\.action), [.next])
    }

    func testPhotoMode() {
        var p = PhotoSession()
        XCTAssertNil(p.close())
        p.open(paused: false); p.open(paused: true)
        XCTAssertTrue(p.isOpen); XCTAssertEqual(p.close(), false, "the drive goes on"); XCTAssertFalse(p.isOpen)
        p.open(paused: true); XCTAssertEqual(p.close(), true)
        XCTAssertEqual(PhotoSession.name(locationID: "new-york", date: Date(timeIntervalSince1970: 1_798_121_109), zone: utc),
                       "Project 992 New York 2026-12-24 at 14.05.09")
        var kept = PhotoSession.remember("/a.heic", display: "1", in: nil, photos: "/Support/Photos")
        kept = PhotoSession.remember("/Support/Photos/x.png", display: "1", in: kept, photos: "/Support/Photos")
        kept = PhotoSession.remember("/b.heic", display: "1", in: kept, photos: "/Support/Photos")
        kept = PhotoSession.remember(nil, display: "2", in: kept, photos: "/Support/Photos")
        XCTAssertEqual(kept, ["1": "/a.heic"])
        XCTAssertEqual(PhotoSession.name(locationID: "a/b:c", date: Date(timeIntervalSince1970: -1), zone: utc), "Project 992 abc 1969-12-31 at 23.59.59")
    }

    func testDisplaysAndSaver() {
        let all = RouteSchedule.defaultOrder
        XCTAssertEqual((1...3).map { DisplayPlan.companion($0, of: "new-york", playable: all) }, ["tokyo", "nocturne", "norway"])
        XCTAssertEqual(DisplayPlan.companion(1, of: "miami", playable: ["miami"]), "miami")
        for main in all { XCTAssertEqual(Set([main] + (1...2).map { DisplayPlan.companion($0, of: main, playable: all) }).count, 3) }
        var policy = PowerPolicy(), c = HostConditions(), u = HostChoices()
        XCTAssertTrue(DisplayPlan.runsSeparately(.different, displays: 2, playable: 3, plan: policy.plan(c, u, contentFPS: 30)))
        XCTAssertFalse(DisplayPlan.runsSeparately(.different, displays: 1, playable: 3, plan: policy.plan(c, u, contentFPS: 30)))
        XCTAssertFalse(DisplayPlan.runsSeparately(.same, displays: 2, playable: 3, plan: policy.plan(c, u, contentFPS: 30)))
        c.thermal = .serious
        XCTAssertFalse(DisplayPlan.runsSeparately(.different, displays: 2, playable: 3, plan: policy.plan(c, u, contentFPS: 30)))
        c.thermal = .nominal; u.lowerPower = true
        XCTAssertFalse(DisplayPlan.runsSeparately(.different, displays: 2, playable: 3, plan: policy.plan(c, u, contentFPS: 30)))

        var saved = RuntimeCheckpoint(installationSeed: 5)
        saved.mode = .manual(locationID: "tokyo"); saved.preferences.driveMode = .stay; saved.preferences.look = .film
        var s = SaverSetup(.restored(saved))
        XCTAssertEqual(s.mode, .manual(locationID: "tokyo")); XCTAssertEqual(s.seed, 5); XCTAssertEqual(s.look, .film)
        saved.preferences.driveMode = .roadTrip
        s = SaverSetup(.restored(saved)); XCTAssertEqual(s.mode, .automatic)
        s = SaverSetup(.absent); XCTAssertEqual(s.mode, .automatic); XCTAssertEqual(s.look, .natural)
    }
}

final class UniformsTests: XCTestCase {
    /// The shader reads the same bytes: every field of `Uniforms` in Compositor.metal, in order, at the offset Metal gives it.
    func testLayoutMatchesTheShader() throws {
        let file = URL(fileURLWithPath: #filePath).appendingPathComponent("../../../Shaders/Compositor.metal").standardizedFileURL
        let body = try XCTUnwrap(String(contentsOf: file, encoding: .utf8).components(separatedBy: "struct Uniforms {").last?.components(separatedBy: "};").first)
        let sizes = ["float": 4, "uint": 4, "float2": 8, "float4": 16]
        var offset = 0, metal: [String: Int] = [:]
        for line in body.split(separator: "\n").dropFirst() {
            let words = line.split(separator: ";")[0].split(separator: " ").map(String.init)
            guard words.count == 2, let size = sizes[words[0]] else { continue }
            let parts = words[1].split(separator: "[")
            offset = (offset + size - 1) / size * size
            metal[String(parts[0])] = offset
            offset += size * (parts.count == 2 ? Int(parts[1].dropLast())! : 1)
        }
        typealias U = CompositorUniforms
        let swift: [String: Int?] = [
            "cropOrigin": MemoryLayout<U>.offset(of: \.cropOrigin), "cropSize": MemoryLayout<U>.offset(of: \.cropSize),
            "fitOrigin": MemoryLayout<U>.offset(of: \.fitOrigin), "fitSize": MemoryLayout<U>.offset(of: \.fitSize),
            "sourcePixels": MemoryLayout<U>.offset(of: \.sourcePixels), "outputPixels": MemoryLayout<U>.offset(of: \.outputPixels),
            "rainDrift": MemoryLayout<U>.offset(of: \.rainDrift), "patchOrigin": MemoryLayout<U>.offset(of: \.patchOrigin),
            "patchSize": MemoryLayout<U>.offset(of: \.patchSize), "patchPixels": MemoryLayout<U>.offset(of: \.patchPixels),
            "patchFeather": MemoryLayout<U>.offset(of: \.patchFeather), "exposure": MemoryLayout<U>.offset(of: \.exposure),
            "opacity": MemoryLayout<U>.offset(of: \.opacity), "time": MemoryLayout<U>.offset(of: \.time),
            "rainDensity": MemoryLayout<U>.offset(of: \.rainDensity), "frame": MemoryLayout<U>.offset(of: \.frame),
            "fullRange": MemoryLayout<U>.offset(of: \.fullRange), "parallax": MemoryLayout<U>.offset(of: \.parallax),
            "flare": MemoryLayout<U>.offset(of: \.flare), "drops": MemoryLayout<U>.offset(of: \.drops), "fog": MemoryLayout<U>.offset(of: \.fog),
            "lookIntensity": MemoryLayout<U>.offset(of: \.lookIntensity), "dropCount": MemoryLayout<U>.offset(of: \.dropCount),
            "lookSize": MemoryLayout<U>.offset(of: \.lookSize),
        ]
        XCTAssertEqual(metal, swift.compactMapValues { $0 })
        XCTAssertEqual(metal.count, Mirror(reflecting: U()).children.count)
        XCTAssertEqual(MemoryLayout<U>.stride, (offset + 15) / 16 * 16)
    }
}

final class TripTextTests: XCTestCase {
    func testWording() {
        XCTAssertEqual(TripText.distance(12_340, miles: false, estimated: false), "12.3 km")
        XCTAssertEqual(TripText.distance(99_960, miles: false, estimated: true), "about 100 km")
        XCTAssertEqual(TripText.distance(1_234_567_800, miles: false, estimated: false), "1,234,568 km")
        XCTAssertEqual(TripText.distance(1609.344, miles: true, estimated: false), "1.0 mi")
        var log = TripLog()
        XCTAssertEqual(TripText.summary(log, streak: 0), "The log starts with the first drive.")
        for _ in 0..<60 { log.drive(speed: 10, measured: true, elapsed: 1, at: "miami", on: Date(timeIntervalSince1970: 0), day: CivilDate(dayNumber: 1)) }
        XCTAssertEqual(TripText.summary(log, streak: 1), "1 of 10 places, driven on 1 day, streak 1 day")

        var secret = seg("quiet", .event, 1, seam: nil), known = seg("night-train", .event, 1, seam: nil)
        secret.event = EventSpec(form: .patch, loop: "a", tags: ["figure"], secret: true)
        known.event = EventSpec(form: .patch, loop: "a")
        var memory = EventMemory()
        let installed = library([seg("a"), secret, known], places: ["tokyo"])
        XCTAssertEqual(memory.album(in: installed)[0].entries.map(TripText.title), ["Not seen yet (common)", "Secret"])
        XCTAssertEqual(memory.album(in: installed)[0].entries.map(TripText.symbol), ["tram.fill", "questionmark"])
        memory.record(secret, at: "tokyo", on: Date(timeIntervalSince1970: 0))
        XCTAssertEqual(memory.album(in: installed)[0].entries.map(TripText.title), ["Quiet", "Not seen yet (common)"])
    }
}
