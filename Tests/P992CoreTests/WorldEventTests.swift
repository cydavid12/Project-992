import XCTest
@testable import P992Core

private func patch(_ id: String, _ f0: Int, _ f1: Int, x: Int = 0, _ rarity: EventRarity? = nil, edit: (inout EventSpec) -> Void = { _ in }) -> Segment {
    var e = EventSpec(form: .patch, loop: "a", rarity: rarity, f0: f0, f1: f1, rect: PixelRect(x: x, y: 200, width: 400, height: 300), feather: 24)
    edit(&e)
    var s = clip(id, .event, seam: nil)
    s.frameCount = f1 - f0; s.media.width = 400; s.media.height = 300; s.event = e
    return s
}

final class WorldEventTests: XCTestCase {
    let schedule = RouteSchedule()
    let ends = [clip("out", .departure, seconds: 12), clip("in", .arrival, seconds: 12)]
    struct Seen: Equatable { let id: String, place: String, at: Date }

    /// Looks every 8 s, as a host would, and returns each showing once. With `memory` the sightings are recorded and handed to the planner.
    func watch(_ p: inout PlaybackPlanner, from: Date, seconds: Double, manual: String? = nil, memory: UnsafeMutablePointer<EventMemory>? = nil) -> [Seen] {
        var out: [Seen] = [], keys = Set<UInt64>(), t = 0.0
        while t < seconds {
            let date = from.addingTimeInterval(t)
            let position = schedule.position(at: date, timeZone: utc, playable: p.playableLocationIDs)
            let m = manual.map { p.moment(manual: $0, at: position) } ?? p.moment(at: position)
            for c in m?.patches ?? [] where c.startsIn <= 0 && keys.insert(c.key).inserted { out.append(Seen(id: c.segment.id, place: m!.locationID, at: date)) }
            if let memory, memory.pointee.observe(m, at: date) { p.memory = memory.pointee }
            t += 8
        }
        return out
    }

    func testMoonSeasonsShowersAndHolidayWindows() {
        // Two eclipses fix the phase: a solar one is a new moon, a lunar one a full moon.
        XCTAssertEqual(WorldClock.moonPhase(date: CivilDate(year: 2024, month: 4, day: 8), hour: 18), .new)
        XCTAssertEqual(WorldClock.moonPhase(date: CivilDate(year: 2025, month: 3, day: 14), hour: 7), .full)
        XCTAssertLessThan(WorldClock.moonIllumination(date: CivilDate(year: 2024, month: 4, day: 8), hour: 18), 0.02)
        XCTAssertGreaterThan(WorldClock.moonIllumination(date: CivilDate(year: 2025, month: 3, day: 14), hour: 7), 0.98)
        XCTAssertEqual(WorldClock.moonPhase(date: CivilDate(year: 2025, month: 3, day: 7)), .firstQuarter)
        XCTAssertEqual(WorldClock.moonPhase(date: CivilDate(year: 2025, month: 3, day: 22)), .lastQuarter)
        // All eight phases come once in a lunation, in order.
        var run: [MoonPhase] = []
        for day in 0..<30 {
            let phase = WorldClock.moonPhase(date: CivilDate(dayNumber: CivilDate(year: 2027, month: 1, day: 8).dayNumber + day))
            if run.last != phase { run.append(phase) }
        }
        XCTAssertEqual(Set(run).count, 8)
        XCTAssertEqual(run.count, run.first == run.last ? 9 : 8)

        let june = CivilDate(year: 2027, month: 6, day: 21), march = CivilDate(year: 2027, month: 3, day: 19)
        XCTAssertEqual(WorldClock.season(date: june, southern: false), .summer)
        XCTAssertEqual(WorldClock.season(date: june, southern: true), .winter)
        XCTAssertEqual(WorldClock.season(date: march, southern: false), .winter)
        XCTAssertEqual(WorldClock.season(date: CivilDate(year: 2027, month: 3, day: 20), southern: false), .spring)
        XCTAssertEqual(WorldClock.season(date: CivilDate(year: 2027, month: 10, day: 1), southern: true), .spring)
        XCTAssertEqual(WorldClock.season(date: CivilDate(year: 2027, month: 12, day: 25), southern: false), .winter)
        XCTAssertTrue(WorldClock.solstice(date: june, southern: false).longestDay == true)
        XCTAssertTrue(WorldClock.solstice(date: june, southern: true).longestDay == false)
        XCTAssertFalse(WorldClock.solstice(date: march, southern: false).isSolstice)
        XCTAssertTrue(WorldClock.isSouthern(latitude: -0.6))
        XCTAssertFalse(WorldClock.isSouthern(latitude: 0.6))

        XCTAssertEqual(WorldClock.meteorShower(on: CivilDate(year: 2027, month: 8, day: 12))?.name, "Perseids")
        XCTAssertEqual(WorldClock.meteorShower(on: CivilDate(year: 2027, month: 12, day: 14))?.name, "Geminids")
        XCTAssertNil(WorldClock.meteorShower(on: CivilDate(year: 2027, month: 9, day: 1)))
        XCTAssertEqual(WorldClock.meteorShowers.count, 7)

        func on(_ o: Occasion, _ m: Int, _ d: Int, _ hour: Double, birthday: Birthday? = nil) -> Bool {
            o.includes(CivilDate(year: 2027, month: m, day: d), hour: hour, birthday: birthday)
        }
        XCTAssertTrue(on(.fireworks, 1, 1, 0))
        XCTAssertTrue(on(.fireworks, 1, 1, 0.24))
        XCTAssertFalse(on(.fireworks, 1, 1, 0.26))
        XCTAssertFalse(on(.fireworks, 12, 31, 23.99))
        XCTAssertTrue(on(.newYear, 12, 31, 23.5))
        XCTAssertTrue(on(.halloween, 10, 31, 20))
        XCTAssertFalse(on(.halloween, 11, 1, 0))
        XCTAssertTrue(on(.holidays, 12, 24, 12))
        XCTAssertFalse(on(.holidays, 12, 27, 12))
        XCTAssertTrue(on(.meteors, 4, 22, 2))
        XCTAssertTrue(on(.solstice, 12, 21, 12))
        XCTAssertFalse(on(.birthday, 5, 5, 12))
        XCTAssertTrue(on(.birthday, 5, 5, 12, birthday: Birthday(month: 5, day: 5)))
        XCTAssertEqual(Occasion(rawValue: "new-year-fireworks"), .fireworks)
    }

    func testMoonAndSeasonGateEventsAndLoops() throws {
        // Events: the planner's own check, north and south.
        let policy = EventPolicy()
        let full = EventBlock.Clock(date: CivilDate(year: 2025, month: 3, day: 14), hour: 7), dark = EventBlock.Clock(date: CivilDate(year: 2025, month: 3, day: 29), hour: 7)
        var e = EventSpec(form: .patch, loop: "a", moon: [.full])
        XCTAssertTrue(EventBlock.allows(e, full, policy))
        XCTAssertFalse(EventBlock.allows(e, dark, policy))
        e = EventSpec(form: .patch, loop: "a", seasons: [.winter])
        XCTAssertTrue(EventBlock.allows(e, full, policy))
        XCTAssertFalse(EventBlock.allows(e, .init(date: full.date, hour: 7, southern: true), policy))
        e = EventSpec(form: .patch, loop: "a", occasion: .fireworks)
        XCTAssertTrue(EventBlock.allows(e, .init(date: CivilDate(year: 2027, month: 1, day: 1), hour: 0.1), policy))
        XCTAssertFalse(EventBlock.allows(e, .init(date: CivilDate(year: 2027, month: 1, day: 1), hour: 1), policy))

        // In a drive: a full-moon patch plays on the full moon of 22 January 2027 and not two weeks earlier.
        XCTAssertEqual(WorldClock.moonPhase(date: CivilDate(year: 2027, month: 1, day: 22)), .full)
        var p = fullPlanner([clip("a"), patch("moonpath", 100, 400) { $0.moon = [.full] }, patch("gull", 700, 1000)])
        XCTAssertTrue(watch(&p, from: instant(2027, 1, 22, 2, 0), seconds: 3000).contains { $0.id == "moonpath" })
        XCTAssertEqual(Set(watch(&p, from: instant(2027, 1, 8, 2, 0), seconds: 3000).map(\.id)), ["gull"])

        // Loops: the one made for this sky wins, a shut one waits, and a place with nothing else still plays.
        var moonlit = clip("moonlit"), snowy = clip("snowy")
        moonlit.gate = SkyGate(moon: [.full]); snowy.gate = SkyGate(seasons: [.winter])
        func loops(_ segments: [Segment], _ m: Int, _ d: Int) -> Set<String> {
            let q = planner(RouteSchedule.defaultOrder.map { pack($0, segments) })
            var ids = Set<String>()
            for s in stride(from: 0.0, to: 8000, by: 20) {
                let pos = schedule.position(at: instant(2027, m, d, 0, 30, s), timeZone: utc, playable: q.playableLocationIDs)
                if let moment = q.moment(at: pos) { ids.insert(moment.segment.id) }
            }
            return ids
        }
        XCTAssertEqual(loops([clip("a"), moonlit], 1, 22), ["moonlit"])
        XCTAssertEqual(loops([clip("a"), moonlit], 1, 8), ["a"])
        XCTAssertEqual(loops([moonlit], 1, 8), ["moonlit"], "a gate only chooses among media that exists")
        XCTAssertEqual(loops([clip("a"), snowy], 7, 10), ["a"])
        XCTAssertEqual(loops([clip("a"), snowy], 1, 8), ["snowy"])
        var festive = clip("festive")
        festive.gate = SkyGate(occasion: .holidays)
        XCTAssertEqual(loops([clip("a"), festive], 12, 20), ["festive"])
        var off = planner(RouteSchedule.defaultOrder.map { pack($0, [clip("a"), festive]) })
        off.events.calendar = false
        XCTAssertEqual(off.moment(at: schedule.position(at: instant(2027, 12, 20, 0, 30), timeZone: utc, playable: off.playableLocationIDs))?.segment.id, "a")
        // A gate belongs to loops only, and survives the file.
        XCTAssertFalse(ManifestValidator.validate(pack("tokyo", [clip("a"), { var c = clip("out", .departure, seconds: 12); c.gate = SkyGate(moon: [.new]); return c }()])).isImportable)
        let copy = try JSONDecoder().decode(Segment.self, from: JSONEncoder().encode(moonlit))
        XCTAssertEqual(copy.gate, SkyGate(moon: [.full]))
    }

    func testChainsCarryToALaterPlaceAndExpire() throws {
        let start = instant(2027, 1, 15, 19, 12), slot = RouteSchedule.slotSeconds
        let first = schedule.position(at: start.addingTimeInterval(60), timeZone: utc, playable: Set(RouteSchedule.defaultOrder)).locationID
        let second = schedule.position(at: start.addingTimeInterval(slot + 60), timeZone: utc, playable: Set(RouteSchedule.defaultOrder)).locationID
        XCTAssertNotEqual(first, second)
        let packs = RouteSchedule.defaultOrder.map { id -> LocationManifest in
            var events = [patch("bird", 1300, 1600)]
            if id == first {
                events += [patch("acrobat", 100, 400) { $0.unlocks = "acrobat" }, patch("echo", 700, 1000) { $0.requires = "acrobat" }]
            }
            if id == second {
                events += [patch("rooftop", 100, 400) { $0.requires = "acrobat" }, patch("late", 700, 1000) { $0.requires = "other"; $0.requiresWithin = 2 }]
            }
            return pack(id, [clip("a")] + events + ends)
        }
        // Nothing remembered: the follow-up never plays.
        var blank = planner(packs)
        XCTAssertEqual(Set(watch(&blank, from: start, seconds: 2 * slot).map(\.id)), ["bird", "acrobat"])

        var p = planner(packs), memory = EventMemory()
        let night = watch(&p, from: start, seconds: 2 * slot, memory: &memory)
        XCTAssertTrue(night.contains { $0.id == "acrobat" && $0.place == first })
        XCTAssertTrue(night.contains { $0.id == "rooftop" && $0.place == second }, "the follow-up plays at the next place the same night")
        XCTAssertFalse(night.contains { $0.id == "echo" }, "never at the place that earned it")
        XCTAssertEqual(memory.tokens["acrobat"]?.place, first)

        // The same slot of the second place: next day still, three days later no more.
        var next = planner(packs), old = planner(packs)
        next.memory = memory; old.memory = memory
        let seenAt = try XCTUnwrap(memory.tokens["acrobat"]?.at)
        XCTAssertTrue(memory.holds("acrobat", for: second, before: seenAt.addingTimeInterval(30 * 3600)))
        XCTAssertFalse(memory.holds("acrobat", for: second, before: seenAt.addingTimeInterval(37 * 3600)))
        XCTAssertFalse(memory.holds("acrobat", for: first, before: seenAt.addingTimeInterval(3600)))
        XCTAssertFalse(memory.holds("acrobat", for: second, before: seenAt.addingTimeInterval(-1)))
        XCTAssertTrue(watch(&next, from: start.addingTimeInterval(slot + 86_400), seconds: slot).contains { $0.id == "rooftop" })
        XCTAssertFalse(watch(&old, from: start.addingTimeInterval(slot + 3 * 86_400), seconds: slot).contains { $0.id == "rooftop" })

        // A sighting recorded while a block plays does not rewrite that block.
        var steady = planner(packs)
        steady.memory = memory
        let before = watch(&steady, from: start.addingTimeInterval(slot), seconds: slot)
        var changed = memory
        changed.record(patch("x", 0, 300) { $0.unlocks = "other" }, at: first, on: start.addingTimeInterval(slot + 600))
        steady.memory = changed
        XCTAssertEqual(watch(&steady, from: start.addingTimeInterval(slot), seconds: slot), before)
        // The same token earned in time opens the short window.
        changed = memory
        changed.record(patch("x", 0, 300) { $0.unlocks = "other" }, at: first, on: start.addingTimeInterval(slot - 3600))
        steady.memory = changed
        XCTAssertTrue(watch(&steady, from: start.addingTimeInterval(slot), seconds: slot).contains { $0.id == "late" })
    }

    func testSecretPlaysOnceAMonthAndTheCollectionCounts() throws {
        let from = instant(2027, 5, 1, 0, 0), days = 2.0 * 86_400
        let tokyo = pack("tokyo", [clip("a"), patch("x", 100, 400), patch("y", 700, 1000), patch("ghost", 1300, 1600) { $0.secret = true; $0.rarity = .legendary },
                                   patch("ghost2", 1300, 1600) { $0.secret = true }])
        XCTAssertEqual(EventSpec(form: .patch, loop: "a", secret: true).rarity, .legendary)
        XCTAssertTrue(tokyo.segments[3].event!.isMajor)
        var free = planner([tokyo])
        let unremembered = watch(&free, from: from, seconds: days, manual: "tokyo")
        XCTAssertGreaterThan(unremembered.filter { $0.id == "ghost" }.count, 1, "the test needs a secret that would otherwise return")
        XCTAssertFalse(unremembered.contains { $0.id == "ghost2" }, "one secret per place")

        var p = planner([tokyo]), memory = EventMemory()
        let shown = watch(&p, from: from, seconds: days, manual: "tokyo", memory: &memory)
        XCTAssertEqual(shown.filter { $0.id == "ghost" }.count, 1)
        let sighting = try XCTUnwrap(memory.seen["tokyo"]?["ghost"])
        XCTAssertEqual(sighting.count, 1)
        XCTAssertEqual(sighting.first, shown.first { $0.id == "ghost" }?.at)
        XCTAssertTrue(memory.rests("ghost", at: "tokyo", before: sighting.last.addingTimeInterval(29 * 86_400)))
        XCTAssertFalse(memory.rests("ghost", at: "tokyo", before: sighting.last.addingTimeInterval(31 * 86_400)))
        // A month on it may come back.
        var later = planner([tokyo])
        later.memory = memory
        XCTAssertTrue(watch(&later, from: from.addingTimeInterval(33 * 86_400), seconds: days, manual: "tokyo").contains { $0.id == "ghost" })

        // The log: what, when first, how often.
        let c = memory.collection(in: p.library)
        let place = try XCTUnwrap(c.places.first)
        XCTAssertEqual(c.places.count, 1)
        XCTAssertEqual(place.locationID, "tokyo")
        XCTAssertEqual(place.total, 4)
        XCTAssertEqual(place.seen, 3)
        XCTAssertEqual(place.showings, shown.count)
        XCTAssertEqual(place.first, shown.first?.at)
        XCTAssertEqual(memory.seen["tokyo"]?["x"]?.count, shown.filter { $0.id == "x" }.count)
        XCTAssertTrue(place.hasSecret && place.secretSeen)
        XCTAssertEqual([c.seen, c.total, c.secretsSeen, c.secretTotal], [3, 4, 1, 10])
        XCTAssertFalse(c.isComplete)

        // One showing counts once, also while it stays on screen or the picture is paused.
        var m = EventMemory()
        let showing = [EventMemory.Showing(key: "k1", locationID: "tokyo", segment: tokyo.segments[1])]
        XCTAssertTrue(m.observe(showing, at: from))
        XCTAssertFalse(m.observe(showing, at: from.addingTimeInterval(1)))
        XCTAssertFalse(m.observe([], at: from.addingTimeInterval(2)))
        XCTAssertTrue(m.observe([.init(key: "k2", locationID: "tokyo", segment: tokyo.segments[1])], at: from.addingTimeInterval(90)))
        XCTAssertEqual(m.seen["tokyo"]?["x"], .init(first: from, last: from.addingTimeInterval(90), count: 2))
        m.record(tokyo.segments[0], at: "tokyo", on: from)
        XCTAssertNil(m.seen["tokyo"]?["a"], "only events are collected")

        // Stored in the settings file; an older file without it still opens; reset empties it.
        var checkpoint = RuntimeCheckpoint(installationSeed: 5)
        checkpoint.eventMemory = memory
        let data = try JSONEncoder().encode(checkpoint)
        XCTAssertEqual(try JSONDecoder().decode(RuntimeCheckpoint.self, from: data).eventMemory, memory)
        let older = try JSONEncoder().encode(RuntimeCheckpoint(installationSeed: 5))
        XCTAssertNil(try JSONDecoder().decode(RuntimeCheckpoint.self, from: older).eventMemory)
        XCTAssertEqual(try JSONDecoder().decode(EventMemory.self, from: Data(#"{"seen": 3}"#.utf8)), EventMemory())
        memory.reset()
        XCTAssertTrue(memory.isEmpty)
        XCTAssertEqual(memory.collection(in: p.library).seen, 0)
        XCTAssertEqual(memory.collection(in: p.library).total, 4)
    }

    func testRareOddsFromTheBriefAndOneCrashADrive() throws {
        let rare = EventSpec(form: .patch, loop: "a", kind: .rare)
        XCTAssertEqual(EventBlock.odds(rare, EventSpec.briefRareChance["tokyo"]), 0.04)
        XCTAssertEqual(EventBlock.odds(rare, EventSpec.briefRareChance["iceland"]), 0.03)
        XCTAssertNil(EventBlock.odds(rare, EventSpec.briefRareChance["amalfi"]), "no figure recorded: the rarity classes decide")
        XCTAssertEqual(EventBlock.odds(EventSpec(form: .patch, loop: "a", kind: .rare, chance: 0.2), 0.04), 0.2, "the pack's own figure wins")
        XCTAssertNil(EventBlock.odds(EventSpec(form: .patch, loop: "a"), 0.04))
        XCTAssertNil(EventBlock.odds(EventSpec(form: .patch, loop: "a", rarity: .legendary), 0.04))
        XCTAssertNil(EventBlock.odds(EventSpec(form: .patch, loop: "a", rarity: .rare, secret: true), 0.04))
        for id in EventSpec.briefRareChance.keys { XCTAssertNotNil(Catalog.standard.location(id)) }
        // With the place's figure a rare sight still comes, and at most once a visit.
        var tokyo = planner([pack("tokyo", [clip("a"), patch("x", 100, 400), patch("y", 700, 1000), patch("sight", 1300, 1600, .rare)])])
        let sights = watch(&tokyo, from: instant(2027, 5, 1, 0, 0), seconds: 86_400, manual: "tokyo").filter { $0.id == "sight" }
        XCTAssertGreaterThan(sights.count, 0)
        XCTAssertLessThanOrEqual(sights.count, 10)
        for (a, b) in zip(sights, sights.dropFirst()) { XCTAssertGreaterThan(b.at.timeIntervalSince(a.at), 700) }

        // Crashes written as common are still held to one a drive, well inside it.
        let landed = instant(2027, 5, 1, 0, 0)
        let p = planner([pack("amalfi", [clip("a"), patch("x", 100, 400), patch("spin", 700, 1000, x: 1200) { $0.tags = ["crash"] },
                                           patch("roll", 1300, 1600) { $0.tags = ["crash"] }])])
        XCTAssertTrue(p.library.manifest("amalfi")!.segments[2].event!.isMajor)
        var crashes: [Double] = [], keys = Set<UInt64>()
        for s in stride(from: 0.0, to: 2 * 86_400, by: 8) {
            let pos = schedule.position(at: landed.addingTimeInterval(s), timeZone: utc, playable: p.playableLocationIDs)
            for c in p.moment(manual: "amalfi", at: pos, landed: landed)?.patches ?? [] where c.startsIn <= 0 && c.segment.event!.isCrash && keys.insert(c.key).inserted {
                crashes.append(s + RouteSchedule.arrivalJoinSeconds)
            }
        }
        XCTAssertGreaterThan(crashes.count, 2)
        let perDrive = Dictionary(grouping: crashes) { Int($0 / RouteSchedule.slotSeconds) }
        XCTAssertTrue(perDrive.values.allSatisfy { $0.count == 1 }, "\(perDrive)")
        for t in crashes {
            let into = t.truncatingRemainder(dividingBy: RouteSchedule.slotSeconds)
            XCTAssertGreaterThan(into, 350)
            XCTAssertLessThan(into, RouteSchedule.slotSeconds - 350)
        }
    }

    func testEventSoundCue() throws {
        let json = #"{"form": "patch", "loop": "a", "f0": 0, "f1": 300, "rect": {"x": 0, "y": 0, "width": 400, "height": 300}, "feather": 8, "secret": true, "unlocks": "slide", "moon": ["full"], "seasons": ["winter"], "sound": {"name": "evt_powder_rumble", "distance": 1715, "delay": 2}}"#
        let e = try JSONDecoder().decode(EventSpec.self, from: Data(json.utf8))
        let sound = try XCTUnwrap(e.sound)
        XCTAssertEqual(sound.heardAfter, 7, accuracy: 1e-9)
        XCTAssertEqual(sound.level, (30.0 / 1715).squareRoot(), accuracy: 1e-9)
        XCTAssertEqual(EventSound(name: "evt_horn", distance: 10).level, 1)
        XCTAssertEqual(EventSound(name: "evt_horn").heardAfter, 0)
        XCTAssertEqual(e.rarity, .legendary)
        XCTAssertEqual([e.moon, [.full]], [[.full], e.moon])
        XCTAssertEqual(try JSONDecoder().decode(EventSpec.self, from: JSONEncoder().encode(e)), e)
        XCTAssertNil(try JSONDecoder().decode(EventSpec.self, from: Data(#"{"form": "patch", "loop": "a"}"#.utf8)).sound)

        func omitted(_ edit: (inout EventSpec) -> Void) -> Bool {
            ManifestValidator.validate(pack("tokyo", [clip("a"), patch("p", 0, 300, edit: edit)])).issues.contains { $0.severity == .omitted }
        }
        XCTAssertFalse(omitted { $0.sound = EventSound(name: "evt_train_pass", distance: 400, delay: 1) })
        XCTAssertTrue(omitted { $0.sound = EventSound(name: "../x") })
        XCTAssertTrue(omitted { $0.sound = EventSound(name: "") })
        XCTAssertTrue(omitted { $0.sound = EventSound(name: "evt", distance: -1) })
        XCTAssertTrue(omitted { $0.sound = EventSound(name: "evt", delay: 61) })
        XCTAssertTrue(omitted { $0.requires = "t"; $0.unlocks = "t" })
        XCTAssertTrue(omitted { $0.requires = "t"; $0.requiresWithin = 100 })
        XCTAssertFalse(omitted { $0.requires = "t"; $0.requiresWithin = 12; $0.unlocks = "u" })
    }
}
