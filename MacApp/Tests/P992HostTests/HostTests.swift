import P992Core
import XCTest
@testable import P992Host

let utc = TimeZone(identifier: "UTC")!
func file(_ path: String) -> MediaSource {
    MediaSource(status: .available, path: path, sha256: String(repeating: "0", count: 64), bytes: 4, codec: "hevc",
                width: 2560, height: 1664, sourceWidth: 2560, sourceHeight: 1664, color: ColorTags())
}
func seg(_ id: String, _ kind: SegmentKind = .loop, _ seconds: Int = 60, seam: String? = "main", weather: [WeatherKind] = []) -> Segment {
    Segment(id: id, kind: kind, recipe: "Tests/x", media: file("media/\(id).mov"), frameCount: seconds * 30, seam: seam, weather: weather)
}
func manifest(_ id: String, _ segments: [Segment], version: Int = 1) -> LocationManifest {
    let l = Catalog.standard.location(id)!
    return LocationManifest(packVersion: version, locationID: id, startMinute: l.startMinute, trafficSide: l.trafficSide,
                            outgoingID: l.outgoingID, segments: segments)
}
func library(_ segments: [Segment], places: [String] = RouteSchedule.defaultOrder) -> PackLibrary {
    var all: [String: LocationStatus] = [:]
    for id in RouteSchedule.defaultOrder { all[id] = places.contains(id) ? .ready(manifest(id, segments)) : .missing(reason: "test") }
    return PackLibrary(locations: all)
}
let tunnels = [seg("out", .departure, 12), seg("in", .arrival, 12)]

/// Runs a director as the app does and records every clip that becomes visible.
struct Rig {
    var director: ShowDirector
    var wall: Date, up = 1000.0, host = 50.0
    var seen: [ShowClip] = []
    var last = ShowState()
    var zone = utc
    init(_ library: PackLibrary, _ minute: Double, mode: RouteMode = .automatic) {
        director = ShowDirector(library: library, installationSeed: 7, mode: mode)
        wall = Date(timeIntervalSince1970: 1_800_000_000 - 1_800_000_000.truncatingRemainder(dividingBy: 86_400) + minute * 60)
    }
    mutating func run(_ seconds: Double, step: Double = 0.1, active: Bool = true) {
        for _ in 0..<Int((seconds / step).rounded()) {
            last = director.tick(wall: wall, zone: zone, uptime: up, host: host, active: active)
            if let now = last.now, seen.last?.clip.serial != now.clip.serial { seen.append(now) }
            else if let now = last.now { seen[seen.count - 1] = now }        // its end may move while it plays
            wall += step; up += step; host += step
        }
    }
    var log: [String] { seen.map { "\($0.locationID)/\($0.segment.id)/\($0.entry)" } }
}

final class HostTests: XCTestCase {
    func testScheduledChangeIsGaplessAndCutsAtEveryJoin() {
        var r = Rig(library([seg("a")] + tunnels), 15 * 60 + 0)
        r.run(6480 + 90)                                                    // to 16:49:30, across Miami to Dubai at 16:48
        XCTAssertEqual(r.log.first, "miami/a/appear")
        XCTAssertEqual(Set(r.log.dropFirst().filter { $0.hasPrefix("miami") }), ["miami/a/cut", "miami/out/cut"])
        XCTAssertEqual(Array(r.log.suffix(4)), ["miami/out/cut", "dubai/in/cut", "dubai/a/cut", "dubai/a/cut"])
        for (a, b) in zip(r.seen, r.seen.dropFirst()) { XCTAssertEqual(a.clip.end, b.clip.start, accuracy: 1e-6) }
        XCTAssertEqual(r.seen[r.seen.count - 2].clip.mediaStart, 24, accuracy: 1e-9)
    }

    func testWithoutTunnelsThePlaceCrossfadesAtTheBoundary() {
        var r = Rig(library([seg("a")]), 16 * 60 + 47)
        r.run(90)
        XCTAssertEqual(r.log, ["miami/a/appear", "miami/a/cut", "dubai/a/crossfade"])
        XCTAssertEqual(r.seen[2].clip.start - r.seen[0].clip.start, 60, accuracy: 0.05)
    }

    func testManualChangeUsesTheTunnelAndStaysUntilReleased() {
        var r = Rig(library([seg("a")] + tunnels), 15 * 60)
        r.run(5)
        r.director.requestNext(); r.director.requestNext()
        r.run(0.2)
        XCTAssertEqual(r.last.pendingLocationID, "new-york")
        r.run(200)
        XCTAssertNil(r.last.pendingLocationID)
        XCTAssertEqual(Array(r.log.prefix(5)).suffix(4), ["miami/out/crossfade", "new-york/in/cut", "new-york/a/cut", "new-york/a/cut"])
        r.run(7200)                                                         // the clock passes Dubai's boundary
        XCTAssertEqual(r.last.now?.locationID, "new-york")
        XCTAssertFalse(r.log.dropFirst(2).contains { $0.hasSuffix("crossfade") })
        r.director.followClock()
        r.run(60)
        XCTAssertEqual(r.last.now?.locationID, "dubai")
        XCTAssertEqual(r.director.route.mode, .automatic)
    }

    func testManualChangeWithoutTunnelsCrossfadesQuickly() {
        var r = Rig(library([seg("a")]), 15 * 60)
        r.run(5)
        r.director.request(locationID: "tokyo")
        r.run(3)
        XCTAssertEqual(r.log, ["miami/a/appear", "tokyo/a/crossfade"])
    }

    func testPauseHoldsOneFrameAndLaterReturnsToTheClock() {
        var r = Rig(library([seg("a")] + tunnels), 15 * 60)
        r.run(5)
        r.run(1, active: false)
        let held = r.last.media
        r.run(20, active: false)
        XCTAssertEqual(r.last.media, held)
        XCTAssertEqual((held * 30).rounded(), held * 30, accuracy: 1e-6)
        r.run(0.1)
        XCTAssertEqual(r.last.media, held, accuracy: 0.11)
        r.run(120)
        XCTAssertEqual(r.log.filter { $0 == "miami/a/crossfade" }.count, 1, "one correction at the next join")
        r.run(7000, step: 1, active: false)                                 // paused past the boundary
        XCTAssertEqual(r.last.now?.locationID, "miami")
        r.run(1)
        XCTAssertEqual(r.last.now?.locationID, "dubai")
    }

    func testSleepComesBackFromTheDesktopAtTheRightPlace() {
        var r = Rig(library([seg("a")] + tunnels), 15 * 60)
        r.run(5)
        r.wall += 5 * 3600; r.up += 5 * 3600                                // the host clock stands still in sleep
        r.director.restart()
        r.run(1)
        XCTAssertEqual(r.log, ["miami/a/appear", "new-york/a/appear"])
    }

    func testDamagedFilesAreReplacedAndAnEmptyLibraryIsQuiet() {
        var r = Rig(library([seg("a"), seg("b")], places: ["miami"]), 15 * 60)
        r.run(1)
        let first = r.last.now!
        r.director.fail(serial: first.clip.serial)
        r.run(1)
        XCTAssertNotEqual(r.last.now?.segment.id, first.segment.id)
        r.director.fail(serial: r.last.now!.clip.serial)
        r.run(1)
        XCTAssertNil(r.last.now)
        r.director.replaceLibrary(library([seg("a")]))
        r.run(1)
        XCTAssertEqual(r.log.last, "miami/a/appear")
    }

    func testCrossFaderPowerAndFraming() {
        let plan = { (change: (inout HostConditions, inout HostChoices) -> Void) -> RenderPlan in
            var c = HostConditions(), u = HostChoices(), p = PowerPolicy()
            c.batteryFraction = 0.8
            change(&c, &u)
            return p.plan(c, u, contentFPS: 30)
        }
        XCTAssertTrue(plan { c, _ in c.onExternalPower = false }.decode, "keeps playing on battery")
        XCTAssertEqual(plan { c, _ in c.onExternalPower = false }.particleDensity, 0.5)
        XCTAssertFalse(plan { c, u in c.onExternalPower = false; u.pauseOnBattery = true }.decode)
        XCTAssertFalse(plan { c, u in c.systemLowPower = true; u.pauseOnBattery = true }.decode)
        XCTAssertFalse(plan { c, _ in c.allDesktopsHidden = true }.decode)
        XCTAssertFalse(plan { c, _ in c.displaysAsleep = true }.decode)

        let own = Framing(sourceWidth: 2560, sourceHeight: 1664, displayWidth: 2560, displayHeight: 1664)
        XCTAssertEqual(own.cropHeight, 1, accuracy: 1e-9)
        let tv = Framing(sourceWidth: 2560, sourceHeight: 1664, displayWidth: 3840, displayHeight: 2160)
        XCTAssertEqual(tv.fitWidth, 1, accuracy: 1e-5); XCTAssertEqual(tv.cropHeight, 1440.0 / 1664, accuracy: 1e-5)
        for (w, h) in [(3440.0, 1440.0), (1080.0, 1920.0), (1920.0, 1200.0)] {
            let f = Framing(sourceWidth: 2560, sourceHeight: 1664, displayWidth: w, displayHeight: h)
            XCTAssertEqual((f.fitWidth * w) / (f.cropWidth * 2560), (f.fitHeight * h) / (f.cropHeight * 1664), accuracy: 1e-5, "not stretched")
            XCTAssertGreaterThan(min(f.cropWidth, f.cropHeight), 0.865)
        }

        var r = Rig(library([seg("a")]), 16 * 60 + 47.5)
        r.run(60)
        var fader = CrossFader()
        XCTAssertEqual(fader.weight(for: r.seen[0], host: 10), 0)
        XCTAssertEqual(fader.weight(for: r.seen[0], host: 11), 1)
    }

    func testSound() throws {
        let folder = URL(fileURLWithPath: #filePath).appendingPathComponent("../../../../cache/audio").standardizedFileURL
        let source = folder.deletingLastPathComponent().deletingLastPathComponent().appendingPathComponent("Audio/manifest.json")
        guard FileManager.default.fileExists(atPath: folder.appendingPathComponent("engine_idle.wav").path) else {
            throw XCTSkip("run python3 Audio/synth.py first")
        }
        let work = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: work) }
        try FileManager.default.copyItem(at: folder, to: work)
        try? FileManager.default.removeItem(at: work.appendingPathComponent("manifest.json"))
        try FileManager.default.copyItem(at: source, to: work.appendingPathComponent("manifest.json"))
        let sounds = try SoundLibrary.load(folder: work)
        XCTAssertEqual(sounds.clips.count + (sounds.impulseLeft.isEmpty ? 0 : 1), sounds.manifest.layers.count)
        let mixer = MixerCore(clips: sounds.clips, impulse: (sounds.impulseLeft, sounds.impulseRight), sampleRate: 48_000)
        var director = SoundDirector(manifest: sounds.manifest)
        var r = Rig(library([seg("a", weather: [.rain])] + tunnels), 16 * 60 + 47)
        var left = [Float](repeating: 0, count: 1600), right = left
        /// Peak and largest step between neighbouring samples, over `seconds` of the show.
        func play(_ seconds: Double, muted: Bool) -> (peak: Float, step: Float) {
            var peak: Float = 0, step: Float = 0, before = left[1599]
            for _ in 0..<Int(seconds * 30) {
                r.run(1.0 / 30, step: 1.0 / 30)
                let scene = SoundTrack.scene(for: r.last.now!, track: nil, media: r.last.media)
                let (t, fire) = director.targets(for: scene, elapsed: 1.0 / 30, volume: 1, muted: muted, levels: (1, 1, 1), audible: true)
                mixer.set(t); fire.forEach(mixer.trigger)
                left.withUnsafeMutableBufferPointer { l in right.withUnsafeMutableBufferPointer { r in
                    mixer.render(left: l.baseAddress!, right: r.baseAddress!, frames: 1600) } }
                for v in left { peak = max(peak, abs(v)); step = max(step, abs(v - before)); before = v }
            }
            return (peak, step)
        }
        XCTAssertEqual(play(1, muted: true).peak, 0, "silent while muted")
        let loud = play(70, muted: false)                                   // through the tunnel into Dubai
        XCTAssertGreaterThan(loud.peak, 0.01)
        XCTAssertLessThanOrEqual(loud.peak, MixerCore.ceiling + 1e-4)
        XCTAssertLessThan(play(0.5, muted: true).step, loud.step * 1.5, "no click on mute")
        XCTAssertEqual(play(0.5, muted: true).peak, 0)
    }

    func testImport() throws {
        let work = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: work) }
        XCTAssertEqual(digest(""), "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855")
        XCTAssertEqual(digest("abc"), "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")

        func pack(_ name: String, version: Int, _ body: String) throws -> URL {
            let folder = work.appendingPathComponent(name)
            try FileManager.default.createDirectory(at: folder.appendingPathComponent("media"), withIntermediateDirectories: true)
            try Data(body.utf8).write(to: folder.appendingPathComponent("media/a.mov"))
            var s = seg("a")
            s.media.sha256 = digest(body); s.media.bytes = Int64(body.utf8.count)
            try JSONEncoder().encode(manifest("tokyo", [s], version: version)).write(to: folder.appendingPathComponent("manifest.json"))
            return folder
        }
        let root = work.appendingPathComponent("Media")
        var importer = PackImporter(mediaRoot: root)
        importer.reserve = 0
        let one = try pack("one", version: 1, String(repeating: "x", count: 100_000))
        XCTAssertEqual(try importer.importPack(from: one), .installed(locationID: "tokyo", packVersion: 1, files: 1, bytes: 100_000))
        XCTAssertEqual(try importer.importPack(from: one), .alreadyInstalled(locationID: "tokyo", packVersion: 1))
        XCTAssertEqual(PackLibrary.load(root: root).playableLocationIDs, ["tokyo"])

        let same = try pack("same", version: 1, "other")
        XCTAssertThrowsError(try importer.importPack(from: same)) { XCTAssertTrue("\($0)".contains("raise packVersion")) }
        let damaged = try pack("damaged", version: 2, "good")
        try Data("evil".utf8).write(to: damaged.appendingPathComponent("media/a.mov"))
        XCTAssertThrowsError(try importer.importPack(from: damaged)) { XCTAssertTrue("\($0)".contains("checksum")) }
        XCTAssertEqual(PackLibrary.load(root: root).manifest("tokyo")?.packVersion, 1, "the old pack is untouched")

        // Interrupted between the two renames.
        try FileManager.default.moveItem(at: root.appendingPathComponent("tokyo"), to: root.appendingPathComponent(".old-tokyo"))
        importer.moves = true
        let two = try pack("two", version: 2, "newer")
        XCTAssertEqual(try importer.importPack(from: two), .installed(locationID: "tokyo", packVersion: 2, files: 1, bytes: 5))
        XCTAssertFalse(FileManager.default.fileExists(atPath: two.appendingPathComponent("media/a.mov").path))
        XCTAssertEqual(try FileManager.default.contentsOfDirectory(atPath: root.path).sorted(), [".import.lock", "tokyo"])
        importer.moves = false; importer.reserve = .max
        XCTAssertThrowsError(try importer.importPack(from: try pack("three", version: 3, "three"))) { XCTAssertTrue("\($0)".contains("space")) }
    }

    private func digest(_ text: String) -> String {
        var h = PlainSHA256()
        for byte in text.utf8 { h.update(Data([byte])) }                    // one byte at a time also tests the buffering
        return h.finish()
    }
}
