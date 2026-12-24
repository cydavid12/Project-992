import XCTest
@testable import P992Core

final class StorageTests: XCTestCase {
    var root: URL!
    override func setUpWithError() throws {
        root = FileManager.default.temporaryDirectory.appendingPathComponent("p992-\(UUID().uuidString)")
        try FileManager.default.createDirectory(at: root, withIntermediateDirectories: true)
    }
    override func tearDownWithError() throws { try FileManager.default.removeItem(at: root) }

    func fixture() throws -> Data {
        try Data(contentsOf: XCTUnwrap(Bundle.module.url(forResource: "manifest-minimal", withExtension: "json", subdirectory: "Fixtures")))
    }

    func testCatalog() {
        XCTAssertEqual(Catalog.standard.locations.map(\.id), RouteSchedule.defaultOrder)
        for l in Catalog.standard.locations { XCTAssertEqual(l.weather.reduce(0) { $0 + $1.weight }, 100, l.id) }
    }

    func testFixtureDecodesAndDropsBadSideFile() throws {
        let report = ManifestValidator.validate(data: try fixture())
        XCTAssertTrue(report.isImportable, "\(report.issues)")
        XCTAssertNil(report.manifest?.segment("loop.a")?.layers.depth)
        XCTAssertFalse(report.issues.isEmpty)
        XCTAssertEqual(report.manifest?.segment("tunnel.out")?.lightBands, [])
    }

    func testRejections() throws {
        func fields(_ m: LocationManifest) -> [String] { ManifestValidator.validate(m).errors.map(\.field) }
        XCTAssertEqual(fields(pack("miami", [clip("a")])), [])
        XCTAssertEqual(fields(pack("miami", [clip("a"), clip("a")])), ["segments"])
        XCTAssertEqual(fields(pack("miami", [clip("a", seconds: 2)])), ["segments[0].frameCount"])
        XCTAssertEqual(fields(pack("miami", [clip("a", .departure, seconds: 12)])), ["segments[0].frameCount"])
        XCTAssertEqual(fields(pack("miami", [clip("a")], fallback: "z")), ["fallbackSegmentID"])
        var bad = available
        for path in ["/etc/x", "../x", "a/../../x", "~/x", "a\\b", ""] {
            bad.path = path
            XCTAssertEqual(fields(pack("miami", [clip("a", media: bad)])), ["segments[0].media.path"], path)
        }
        bad = available; bad.sha256 = "abc"
        XCTAssertEqual(fields(pack("miami", [clip("a", media: bad)])), ["segments[0].media.sha256"])
        var other = pack("miami", [clip("a")]); other.startMinute = 0
        XCTAssertEqual(fields(other), ["startMinute"])
        let old = String(decoding: try fixture(), as: UTF8.self).replacingOccurrences(of: "\"schemaVersion\": 2", with: "\"schemaVersion\": 1")
        XCTAssertEqual(ManifestValidator.validate(data: Data(old.utf8)).errors.map(\.field), ["schemaVersion"])
        XCTAssertNil(ManifestValidator.validate(data: Data("[".utf8)).manifest)
    }

    func testLibraryKeepsHealthyLoops() throws {
        func install(_ m: LocationManifest, files: [String]) throws {
            let media = root.appendingPathComponent(m.locationID).appendingPathComponent("media")
            try FileManager.default.createDirectory(at: media, withIntermediateDirectories: true)
            for f in files { try Data("abcd".utf8).write(to: media.appendingPathComponent(f)) }
            try JSONEncoder().encode(m).write(to: root.appendingPathComponent("\(m.locationID)/manifest.json"))
        }
        var gone = available; gone.path = "media/gone.mov"
        try install(pack("miami", [clip("a"), clip("b", media: gone)]), files: ["x.mov"])
        try install(pack("dubai", [clip("b", media: gone)]), files: [])
        try install(pack("tokyo", [clip("b", media: .missing)]), files: [])
        // A link that leaves the pack must not be followed.
        try install(pack("norway", [clip("a")]), files: [])
        try Data("abcd".utf8).write(to: root.appendingPathComponent("outside.mov"))
        try FileManager.default.createSymbolicLink(at: root.appendingPathComponent("norway/media/x.mov"),
                                                   withDestinationURL: root.appendingPathComponent("outside.mov"))
        let library = PackLibrary.load(root: root)
        XCTAssertEqual(library.playableLocationIDs, ["miami"])
        XCTAssertEqual(library.manifest("miami")?.playableLoops.map(\.id), ["a"])
        XCTAssertEqual(library.omissions["miami"]?.count, 1)
        XCTAssertEqual(library.statusLine, "1 of 10 scenes ready, 2 damaged, 7 not installed")
    }

    func testCheckpoint() throws {
        let store = CheckpointStore(url: root.appendingPathComponent("state/checkpoint.json"))
        guard case .absent = store.load() else { return XCTFail("expected absent") }
        var c = RuntimeCheckpoint(installationSeed: .max - 1)
        XCTAssertTrue(c.preferences.muted)
        XCTAssertFalse(c.preferences.launchAtLogin)
        c.mode = .manual(locationID: "miami")
        c.preferences.weatherLock = .rain
        c.preferences.birthday = Birthday(month: 5, day: 6)
        let position = RouteSchedule().position(at: instant(2027, 1, 15, 15, 0), timeZone: utc)
        c.record(try XCTUnwrap(planner([pack("miami", [clip("a")])]).moment(at: position)), at: position, packVersion: 3)
        try store.save(c)
        guard case .restored(let back) = store.load() else { return XCTFail("expected restored") }
        XCTAssertEqual(back, c)

        try Data("{".utf8).write(to: store.url)
        guard case .rejected = store.load() else { return XCTFail("expected rejected") }
        let partial = try JSONDecoder().decode(UserPreferences.self, from: Data(#"{"masterVolume":7,"muted":"x","quietMode":true}"#.utf8))
        XCTAssertEqual(partial.masterVolume, 1)
        XCTAssertTrue(partial.muted)
        XCTAssertTrue(partial.quietMode)
    }
}
