import P992Core
import XCTest
@testable import P992Host

private func patch(_ id: String, _ f0: Int, _ f1: Int, _ edit: (inout EventSpec) -> Void = { _ in }) -> Segment {
    var e = EventSpec(form: .patch, loop: "a", f0: f0, f1: f1, rect: PixelRect(x: 0, y: 200, width: 400, height: 300), feather: 24)
    edit(&e)
    var s = seg(id, .event, seam: nil)
    s.frameCount = f1 - f0; s.media.width = 400; s.media.height = 300; s.event = e
    return s
}

private func sounds(_ oneShots: [String]) -> SoundManifest {
    func layer(_ kind: String, loop: Bool) -> SoundManifest.Layer {
        .init(file: "x.wav", kind: kind, bus: "environment", loop: loop, frames: 1, bytes: 1, sha256: "", rpm: nil, throttle: nil, blend_rpm: nil,
              ref_speed_mps: nil, energy_gain_db: nil)
    }
    var layers = ["amb_city": layer("ambience", loop: true), "ir_tunnel": layer("impulse_response", loop: false)]
    for id in oneShots { layers[id] = layer("event", loop: false) }
    return SoundManifest(schema: "p992.audio.manifest/1", sample_rate_hz: 48_000, layers: layers)
}

final class CueTests: XCTestCase {
    func testStartupGoesFromBlackOverTheLampsToTheDrive() {
        var cue = LightCue()
        XCTAssertFalse(cue.isRunning)
        XCTAssertEqual(cue.step(host: 5, pictureReady: true), LightCue.Frame(), "no cue: full light, sound as the clip")
        cue.begin(.startup)
        // Black and idle until the first picture is there, however long the file takes to open.
        XCTAssertEqual(cue.step(host: 10, pictureReady: false).exposure, 0)
        XCTAssertEqual(cue.step(host: 13, pictureReady: false).drive, 0)
        var fired: [Double] = [], last = -1.0, frames: [(t: Double, f: LightCue.Frame)] = []
        for i in 0...330 {
            let t = Double(i) / 60, f = cue.step(host: 20 + t, pictureReady: true)
            XCTAssertGreaterThanOrEqual(f.exposure, last - 1e-12, "the light only rises")
            last = f.exposure
            if f.trigger != nil { fired.append(t); XCTAssertEqual(f.trigger, "engine_startup") }
            frames.append((t, f))
        }
        func at(_ t: Double) -> LightCue.Frame { frames.min { abs($0.t - t) < abs($1.t - t) }!.f }
        XCTAssertEqual(at(0.2).exposure, 0, "black")
        XCTAssertEqual(at(1.2).exposure, LightCue.lampExposure, accuracy: 1e-9, "only the lamps")
        XCTAssertEqual(at(2.5).exposure, LightCue.lampExposure, accuracy: 1e-9, "idling in the dark")
        XCTAssertEqual(at(2.5).drive, 0)
        XCTAssertGreaterThan(at(3.8).exposure, 0.3)
        XCTAssertLessThan(at(3.8).exposure, 0.7)
        XCTAssertEqual(at(5.2).exposure, 1)
        XCTAssertEqual(at(5.2).drive, 1)
        XCTAssertEqual(fired.count, 1, "the engine starts once")
        XCTAssertEqual(fired[0], LightCue.engineAt, accuracy: 0.02)
        XCTAssertFalse(cue.isRunning)

        // The engine idles at a standstill, then the sound joins the clip.
        var scene = SoundScene()
        scene.rpm = 3000; scene.speed = 14; scene.throttle = 0.3; scene.gear = 3
        let idle = scene.settled(drive: 0), half = scene.settled(drive: 0.5), whole = scene.settled(drive: 1)
        XCTAssertEqual([idle.rpm, idle.speed, idle.throttle], [900, 0, 0])
        XCTAssertEqual(idle.gear, 1)
        XCTAssertEqual([half.rpm, half.speed], [1950, 7])
        XCTAssertEqual([whole.rpm, whole.speed, whole.throttle], [3000, 14, 0.3])

        // Reduce Motion: the light does not move, the engine still starts.
        cue.begin(.startup)
        let still = cue.step(host: 0, pictureReady: true, reduceMotion: true)
        XCTAssertEqual(still.exposure, 1)
        XCTAssertEqual(still.trigger, "engine_startup")
        XCTAssertNil(cue.step(host: 0.1, pictureReady: true, reduceMotion: true).trigger)
    }

    func testWakeCueWaitsForTheRightPictureAndIsSubtle() {
        var cue = LightCue()
        cue.begin(.wake)
        XCTAssertEqual(cue.step(host: 100, pictureReady: false).exposure, LightCue.wakeExposure)
        let first = cue.step(host: 103, pictureReady: true)
        XCTAssertEqual(first.exposure, LightCue.wakeExposure, accuracy: 1e-9, "counts from the resynchronised picture, not from the wake")
        XCTAssertNil(first.trigger, "no engine start on wake")
        XCTAssertEqual(first.drive, 1)
        let mid = cue.step(host: 103.75, pictureReady: true).exposure
        XCTAssertGreaterThan(mid, LightCue.wakeExposure)
        XCTAssertLessThan(mid, 1)
        XCTAssertEqual(cue.step(host: 104.5, pictureReady: true).exposure, 1)
        XCTAssertFalse(cue.isRunning)
        XCTAssertGreaterThanOrEqual(LightCue.wakeExposure, 0.5, "subtle")
        cue.begin(.wake)
        XCTAssertEqual(cue.step(host: 0, pictureReady: true, reduceMotion: true).exposure, 1)
        XCTAssertFalse(cue.isRunning)
        // A wake during launch leaves the launch alone.
        cue.begin(.startup)
        _ = cue.step(host: 0, pictureReady: true)
        cue.begin(.wake)
        XCTAssertEqual(cue.kind, .startup)
    }

    func testTunnelAcousticsCrossfadeAtThePortal() {
        var r = Rig(library([seg("a")] + tunnels), 16 * 60 + 47)
        r.run(60)
        let out = r.seen.first { $0.segment.kind == .departure }!, into = r.seen.first { $0.segment.kind == .arrival }!
        let open = RouteSchedule.openRoadSeconds, half = RouteSchedule.tunnelHalfSeconds
        XCTAssertEqual(out.enclosure(atMedia: 0), 0)
        XCTAssertEqual(out.enclosure(atMedia: open - 0.8), 0)
        XCTAssertEqual(out.enclosure(atMedia: open), 0.5, accuracy: 1e-9)
        XCTAssertEqual(out.enclosure(atMedia: open + 0.8), 1)
        XCTAssertEqual(out.enclosure(atMedia: half), 1)
        XCTAssertEqual(into.enclosure(atMedia: 0), 1, "both halves are enclosed where they meet")
        XCTAssertEqual(into.enclosure(atMedia: half - open), 0.5, accuracy: 1e-9)
        XCTAssertEqual(into.enclosure(atMedia: half - open + 0.8), 0)
        XCTAssertEqual(r.seen.first { $0.segment.kind == .loop }!.enclosure(atMedia: 3), 0)
        // No step anywhere, and the beds trade places at equal power.
        var director = SoundDirector(manifest: sounds([]))
        var before = 0.0
        for i in 0...360 {
            let media = Double(i) / 30, e = out.enclosure(atMedia: media)
            XCTAssertLessThan(abs(e - before), 0.05)
            XCTAssertGreaterThanOrEqual(e, before)
            before = e
            let (t, _) = director.targets(for: SoundTrack.scene(for: out, track: nil, media: media), elapsed: 1.0 / 30, volume: 1, muted: false,
                                          levels: (1, 1, 1), audible: true)
            let bed = Double(t.gain["amb_city"]! + t.gain["amb_nature"]! + t.gain["amb_coast"]!), tunnel = Double(t.gain["amb_tunnel"]!)
            XCTAssertEqual(bed * bed + tunnel * tunnel, 1, accuracy: 1e-5)
            XCTAssertEqual(Double(t.tunnel), e, accuracy: 1e-6)
        }
    }

    func testEngineFollowsTheSpeedTrackAndAStandInSlowsForStops() throws {
        // A track without throttle: load follows the change of speed.
        let json = #"{"schema": "p992.sound-track/1", "rate": 1, "speed": [10, 10, 10, 20, 30, 30, 30, 15, 0, 0], "gear": [2, 2, 2, 3, 4, 4, 4, 3, 1, 1]}"#
        let url = FileManager.default.temporaryDirectory.appendingPathComponent("\(UUID().uuidString).json")
        try Data(json.utf8).write(to: url)
        defer { try? FileManager.default.removeItem(at: url) }
        let track = try XCTUnwrap(SoundTrack.load(url))
        var r = Rig(library([seg("a")]), 10 * 60)
        r.run(1)
        let show = try XCTUnwrap(r.last.now)
        func scene(_ t: Double) -> SoundScene { SoundTrack.scene(for: show, track: track, media: t) }
        XCTAssertEqual(scene(1).speed, 10)
        XCTAssertEqual(scene(1).throttle, 0.22, accuracy: 1e-9, "steady")
        XCTAssertEqual(scene(3.5).throttle, 1, "pulling hard")
        XCTAssertEqual(scene(7).throttle, 0, "lifted while slowing")
        XCTAssertEqual(scene(8.5).throttle, 0)
        XCTAssertEqual(scene(8.5).rpm, 900, "idle at a standstill")
        XCTAssertEqual(scene(3.5).rpm, SoundTrack.rpm(speed: 25, gear: 3), accuracy: 1e-6)
        XCTAssertGreaterThan(scene(5).rpm, scene(1).rpm)

        // No track file: a loop with a red light still idles there.
        var light = seg("a")
        light.stops = [FrameInterval(start: 600, count: 150)]
        XCTAssertNil(SoundTrack.standIn(for: seg("a")), "no stops: the steady cruise stays")
        XCTAssertNil(SoundTrack.standIn(for: seg("out", .departure, 12)))
        let stand = try XCTUnwrap(SoundTrack.standIn(for: light))
        XCTAssertTrue(stand.isValid)
        XCTAssertEqual(stand.speed.count, 600)
        var waiting = Rig(library([light]), 10 * 60)
        waiting.run(1)
        let clip = try XCTUnwrap(waiting.last.now)
        func at(_ t: Double) -> SoundScene { SoundTrack.scene(for: clip, track: stand, media: t) }
        XCTAssertEqual(at(5).speed, 14)
        XCTAssertLessThan(at(19).speed, at(17).speed)
        XCTAssertEqual(at(19).throttle, 0, "off the throttle while braking")
        XCTAssertEqual([at(22).speed, at(22).rpm, at(22).throttle], [0, 900, 0])
        XCTAssertGreaterThan(at(26.5).throttle, 0.5, "pulling away")
        XCTAssertEqual(at(40).speed, 14)
        XCTAssertEqual(at(40).rpm, SoundTrack.rpm(speed: 14, gear: SoundTrack.gear(speed: 14)), accuracy: 1e-6)
        for (a, b) in zip(stand.speed, stand.speed.dropFirst()) { XCTAssertLessThan(abs(a - b), 0.6, "no jump in speed") }
        var director = SoundDirector(manifest: sounds([]))
        let stopped = director.targets(for: at(22), elapsed: 0.03, volume: 1, muted: false, levels: (1, 1, 1), audible: true).0
        XCTAssertEqual(stopped.gain["road_dry"], 0, "tyres are silent at the light")
        XCTAssertEqual(SoundTrack.track(for: light, folder: FileManager.default.temporaryDirectory), stand)
        // A stop at the very start of the loop is approached across the seam.
        var early = seg("a")
        early.stops = [FrameInterval(start: 0, count: 90)]
        let wrapped = try XCTUnwrap(SoundTrack.standIn(for: early))
        XCTAssertLessThan(wrapped.speed[599], 2)
        XCTAssertEqual(wrapped.speed[10], 0)
    }

    func testEventSoundsArriveOnceWithDelayAndDistance() throws {
        let rumble = patch("slide", 300, 600) { $0.sound = EventSound(name: "evt_rumble", distance: 3430, delay: 1) }
        let horn = patch("train", 300, 600) { $0.sound = EventSound(name: "evt_train_pass", distance: 20, delay: 0.5) }
        func showing(_ s: Segment, _ key: String, _ elapsed: Double) -> EventShowing {
            .init(showing: .init(key: key, locationID: "swiss-alps", segment: s), elapsed: elapsed)
        }
        var cues = EventSoundCues(), heard: [(t: Double, cue: EventSoundCues.Cue)] = []
        // The patch is on screen for 10 s; the rumble needs 1 s + 10 s of travel and arrives after its picture has gone.
        for i in 0..<400 {
            let t = Double(i) / 30
            let now = t < 10 ? [showing(rumble, "patch 1", t), showing(horn, "patch 2", t), showing(patch("quiet", 0, 300), "patch 3", t)] : []
            for c in cues.step(now, host: 500 + t) { heard.append((t, c)) }
        }
        XCTAssertEqual(heard.map(\.cue.name), ["evt_train_pass", "evt_rumble"])
        XCTAssertEqual(heard[0].t, 0.5 + 20 / 343, accuracy: 0.04)
        XCTAssertEqual(heard[0].cue.gain, 1)
        XCTAssertEqual(heard[1].t, 11, accuracy: 0.04)
        XCTAssertEqual(heard[1].cue.gain, (30.0 / 3430).squareRoot(), accuracy: 1e-9)
        // Paused on screen: the sound waits with the picture. Joined late: it is left out, not played out of place.
        var paused = EventSoundCues()
        XCTAssertTrue(paused.step([showing(horn, "k", 0.2)], host: 0).isEmpty)
        XCTAssertTrue(paused.step([showing(horn, "k", 0.2)], host: 30).isEmpty)
        XCTAssertEqual(paused.step([showing(horn, "k", 0.6)], host: 30.4).map(\.name), ["evt_train_pass"])
        XCTAssertTrue(paused.step([showing(horn, "k", 0.7)], host: 30.5).isEmpty)
        var late = EventSoundCues()
        XCTAssertTrue(late.step([showing(horn, "k", 6)], host: 0).isEmpty)
        XCTAssertTrue(late.step([showing(horn, "k", 6.1)], host: 0.1).isEmpty)
        var asleep = EventSoundCues()
        _ = asleep.step([showing(rumble, "k", 5)], host: 0)
        asleep.reset()
        XCTAssertTrue(asleep.step([], host: 6).isEmpty)

        // Into the mixer's targets: a known one-shot is started once at its level, an unknown name stays silent.
        var director = SoundDirector(manifest: sounds(["evt_train_pass", "engine_startup"]))
        XCTAssertEqual(director.oneShots, ["evt_train_pass", "engine_startup"])
        XCTAssertFalse(director.cue("evt_rumble", gain: 0.5))
        XCTAssertFalse(director.cue("amb_city"), "a loop is not a cue")
        XCTAssertTrue(director.cue("evt_train_pass", gain: 0.4))
        func targets(audible: Bool = true) -> (MixTargets, triggers: [String]) {
            director.targets(for: SoundScene(), elapsed: 0.03, volume: 1, muted: false, levels: (1, 1, 1), audible: audible)
        }
        var (t, fire) = targets()
        XCTAssertEqual(fire, ["evt_train_pass"])
        XCTAssertEqual(t.gain["evt_train_pass"], 0.4)
        XCTAssertEqual(t.gain["engine_startup"], 1)
        (t, fire) = targets()
        XCTAssertEqual(fire, [])
        XCTAssertEqual(t.gain["evt_train_pass"], 0.4, "the level holds while it rings out")
        XCTAssertTrue(director.cue("engine_startup"))
        XCTAssertEqual(targets(audible: false).triggers, [], "nothing starts while hidden")
        XCTAssertEqual(targets().triggers, [], "and it is not played late")
    }

    func testShowingsFeedTheCollectionAndTheMenu() throws {
        let cab = patch("cab", 300, 600) { $0.unlocks = "cab"; $0.sound = EventSound(name: "evt_train_pass") }
        let lib = library([seg("a")] + tunnels + [patch("bus", 1700, 2000), cab, patch("ghost", 900, 1200) { $0.secret = true; $0.rarity = .legendary }])
        var r = Rig(lib, 14 * 60 + 25)
        var memory = EventMemory(), cues = EventSoundCues(), heard: [String] = [], saves = 0
        for _ in 0..<(40 * 60 * 4) {
            r.run(0.25, step: 0.25)
            let showings = r.last.eventShowings
            for s in showings { XCTAssertGreaterThanOrEqual(s.elapsed, 0); XCTAssertLessThan(s.elapsed, 10.01) }
            if memory.observe(showings.map(\.showing), at: r.wall) { r.director.remember(memory); saves += 1 }
            heard += cues.step(showings, host: r.host).map(\.name)
        }
        let place = try XCTUnwrap(r.last.now?.locationID)
        let c = memory.collection(in: lib)
        XCTAssertGreaterThan(c.seen, 1)
        XCTAssertEqual(c.total, 30)
        XCTAssertEqual(saves, c.places.reduce(0) { $0 + $1.showings }, "one save per showing")
        let cabs = memory.seen.values.reduce(0) { $0 + ($1["cab"]?.count ?? 0) }
        XCTAssertGreaterThan(cabs, 0)
        XCTAssertEqual(heard.count, cabs, "each showing is heard once")
        XCTAssertNotNil(memory.tokens["cab"])
        XCTAssertEqual(r.director.planner.memory, memory)
        // New packs keep what was seen.
        r.director.replaceLibrary(lib)
        XCTAssertEqual(r.director.planner.memory, memory)

        let lines = try XCTUnwrap(MenuText.collection(c))
        XCTAssertEqual(lines.title, "Collection: \(c.seen) of 30 events")
        XCTAssertEqual(lines.rows.count, 10)
        XCTAssertTrue(lines.rows.contains { $0.hasPrefix(MenuText.place(place) + ": ") && $0.contains(" of 3, ") })
        XCTAssertEqual(lines.secrets, "Secrets: \(c.secretsSeen) of 10")
        XCTAssertFalse(lines.isComplete)
        XCTAssertNil(MenuText.collection(EventMemory().collection(in: library([seg("a")]))), "nothing installed, nothing to collect")
        var all = EventMemory()
        let one = library([seg("a"), cab], places: ["tokyo"])
        all.record(cab, at: "tokyo", on: r.wall)
        let done = try XCTUnwrap(MenuText.collection(all.collection(in: one)))
        XCTAssertEqual(done.title, "Collection complete: 1 of 1 events")
        XCTAssertEqual(done.rows, ["Tokyo: 1 of 1, 1 showing"])
        all.reset()
        XCTAssertEqual(MenuText.collection(all.collection(in: one))?.title, "Collection: 0 of 1 events")
    }
}
