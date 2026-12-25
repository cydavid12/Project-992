import Foundation

/// The part of the planner for places with chapters. As for loops, everything follows from the date, the packs and the seed, so a
/// relaunch, a wake and a second display land on the same frame.
extension PlaybackPlanner {
    /// Chapters replace a place's loops as soon as one can be played.
    public func plays(chaptersOf id: String) -> Bool { usable(id, .chapter).contains { $0.chapter != nil } }

    /// One version of every stretch, in route order. Weather and light choose between versions; they never remove a stretch.
    private func stretches(_ id: String, _ position: SchedulePosition, manual: Bool) -> (chapters: [Segment], weather: WeatherKind?, band: LightBand) {
        let all = usable(id, .chapter).filter { $0.chapter != nil }.sorted { ($0.chapter!.order, $0.id) < ($1.chapter!.order, $1.id) }
        let choice = rotation(id, position, manual: manual, kind: .chapter), wanted = Set(choice.loops.map(\.id))
        var out: [Segment] = []
        for order in Set(all.map { $0.chapter!.order }).sorted() {
            let versions = all.filter { $0.chapter!.order == order }
            out.append(versions.first { wanted.contains($0.id) }
                ?? versions.first { $0.lightBands.isEmpty || $0.lightBands.contains(choice.band) } ?? versions[0])
        }
        return (out, choice.weather, choice.band)
    }

    /// The row of chapters, where the clock stands in it, and the events over it.
    func chapterTrack(_ id: String, _ position: SchedulePosition, manual: Bool, landed: Date? = nil, visit: Int = 0,
                      anchor: ChapterAnchor? = nil) -> (track: Track, row: ChapterRow, frame: Int, departs: Bool)? {
        let choice = stretches(id, position, manual: manual), chapters = choice.chapters
        guard let rate = chapters.first?.frameRate, rate.isValid, chapters.allSatisfy({ $0.frameRate == rate }) else { return nil }
        let bridges = usable(id, .bridge).filter { $0.bridge != nil && $0.frameRate == rate }
        let fps = rate.value, now = position.date
        func random(_ name: String, _ values: [Int]) -> StableRandom {
            var hash = StableHash()
            for v in values { hash.combine(UInt64(bitPattern: Int64(v))) }
            return StableRandom(name, installationSeed: installationSeed, locationID: id, key: Int(Int64(bitPattern: hash.value)))
        }
        var anchor = anchor?.locationID == id ? anchor : nil
        if let a = anchor, a.since > now.addingTimeInterval(1) || !chapters.contains(where: { $0.id == a.segmentID }) { anchor = nil }
        let clips = (chapters + bridges).map(\.id), route = library.manifest(id)?.route

        let row: ChapterRow, position0: Date, into: Double, seed: Int, departs: Bool
        var number = 0, turns = 1
        if manual {
            seed = visit
            departs = false
            var draw = random("circuit", [visit])
            // After an arrival the first chapter is the one that the arrival leads into, or else a drawn one under a dissolve.
            var first = draw.int(below: chapters.count), origin = Date(timeIntervalSince1970: Self.manualAnchor)
            if let a = anchor { first = chapters.firstIndex { $0.id == a.segmentID }!; origin = a.origin } else if let landed {
                let joined = chapters.firstIndex { $0.chapter!.arrivalFrame != nil }
                first = joined ?? first
                origin = landed.addingTimeInterval(-(joined.map { Double(chapters[$0].chapter!.arrivalFrame!) / fps } ?? ChapterRow.dissolveSeconds))
            }
            row = cache.row(RowKey(location: id, clips: clips, start: nil, end: origin, departs: false, seed: first, anchor: nil)) {
                var r = ChapterRow(chapters: chapters, bridges: bridges, route: route)
                r.layCircuit(first: first)
                return r
            }
            // The row is counted from the first chapter's frame 0, also when that chapter is entered a little later.
            let lead = Double(row.items[0].from) / fps, turn = Double(row.length) / fps
            let time = now.timeIntervalSince(origin) - lead
            turns = max(1, Int((RouteSchedule.slotSeconds / turn - 1e-9).rounded(.up)))
            let block = turn * Double(turns)
            number = Int(((time + Self.nudge) / block).rounded(.down))
            into = (time + Self.nudge - Double(number) * block) * fps
            position0 = origin.addingTimeInterval(lead + Double(number) * block)
        } else {
            seed = Int(position.transitionDate.timeIntervalSince1970.rounded())
            departs = hasTunnel(from: id, to: position.nextLocationID)
            let tail = departs ? RouteSchedule.tunnelSeconds : 0
            let start = schedule.visitStart(of: position, playable: playableLocationIDs)
            let end = position.transitionDate.addingTimeInterval(-tail)
            let length = max(1, Int((end.timeIntervalSince(start) * fps).rounded()))
            if let a = anchor, a.since < start { anchor = nil }
            row = cache.row(RowKey(location: id, clips: clips, start: start, end: end, departs: departs, seed: seed, anchor: anchor)) {
                var r = ChapterRow(chapters: chapters, bridges: bridges, route: route)
                func frame(_ d: Date) -> Int { length - Int((end.timeIntervalSince(d) * fps).rounded()) }
                r.layVisit(length: length, departs: departs, random: random("route", [seed]), anchor: anchor.map { a in
                    (clip: chapters.firstIndex { $0.id == a.segmentID }!, origin: frame(a.origin), since: frame(a.since))
                })
                return r
            }
            // Counted from the end, which must be met exactly.
            into = min(Double(length) - 1e-3, max(0, Double(length) - (position.secondsUntilTransition - tail - Self.nudge) * fps))
            position0 = end.addingTimeInterval(-Double(length) / fps)
        }

        let cycle = Double(row.length) / fps, key = BlockKey(location: id, visit: seed, block: number)
        let blockFrames = row.length * turns, inTurn = Int(into) % row.length
        func track(_ block: EventBlock?, _ plan: [PlacedEvent]) -> Track {
            Track(loops: chapters, weather: choice.weather, cycleLength: cycle, time: into / fps, key: key,
                  blockLength: Double(blockFrames) / fps, block: block, plan: plan, frame: into)
        }
        // Rounded like the loops' blocks, so the same event is judged by the same minute on every call.
        let blockStart = position0.timeIntervalSince1970.rounded(), zone = position.timeZone
        let opens = Date(timeIntervalSince1970: blockStart + RouteSchedule.arrivalJoinSeconds)
        let pool = eventPool(id, loops: chapters, band: choice.band, weather: choice.weather, opens: opens)
        guard !pool.isEmpty else { return (track(nil, []), row, inTurn, departs) }

        let southern = WorldClock.isSouthern(latitude: catalog.location(id)?.latitude ?? 0), rareChance = EventSpec.briefRareChance[id]
        func clock(_ block: Int, _ seconds: Double) -> EventBlock.Clock {
            let civil = RouteSchedule.civil(Date(timeIntervalSince1970: blockStart + (Double((block - number) * blockFrames) / fps + seconds).rounded()), zone)
            return .init(date: civil.date, hour: civil.second / 3600, southern: southern)
        }
        func opener(_ block: Int) -> String? {
            EventBlock.opener(pool, loops: chapters, at: { clock(block, $0) }, events, random("opener", [seed, block, 0]), rareChance: rareChance)
        }
        var shape = StableHash()
        for x in row.items { for v in [x.clip, x.begin, x.from, x.to] { shape.combine(UInt64(bitPattern: Int64(v))) } }
        let planKey = PlanKey(block: key, loops: chapters.map(\.id), pool: pool.map(\.id), policy: events, cues: cues.filter { $0.key == key },
                              start: blockStart, zone: zone, begins: 0, row: Int(Int64(bitPattern: shape.value)))
        let made = cache.value(planKey) {
            var spans: [EventBlock.Span] = []
            for turn in 0..<turns {
                for x in row.items where x.clip < chapters.count {
                    // Nothing happens under a dissolve.
                    spans.append(.init(loop: x.clip, begin: x.begin + x.lead + turn * row.length, from: x.from + x.lead, to: x.to))
                }
            }
            var block = EventBlock(rate: fps, loops: chapters, passes: [], length: blockFrames, pool: pool, policy: events,
                                   clock: { clock(number, Double($0) / fps) }, random: { random($0, [seed, number, $1]) },
                                   opener: opener(number), nextOpener: manual ? opener(number + 1) : nil, rareChance: rareChance,
                                   begins: Int(RouteSchedule.arrivalJoinSeconds * fps))
            block.spans = spans
            var plan = block.plan()
            for cue in cues where cue.key == key { plan = block.plan(plan, cue: cue.segment, now: cue.frame) ?? plan }
            return (block, plan)
        }
        return (track(made.0, made.1), row, inTurn, departs)
    }

    func chapterMoment(_ id: String, _ position: SchedulePosition, manual: Bool, landed: Date? = nil, visit: Int = 0,
                       anchor: ChapterAnchor? = nil) -> PlaybackMoment? {
        guard let t = chapterTrack(id, position, manual: manual, landed: landed, visit: visit, anchor: anchor) else { return nil }
        let row = t.row, fps = row.rate, i = row.index(at: t.frame), item = row.items[i], segment = row.clips[item.clip]
        let part = t.track.frame - t.track.frame.rounded(.down)                       // place inside the frame
        let phase = max(0, (Double(item.from + t.frame - item.begin) + part) / fps - Self.nudge)
        let left = (Double(item.end - t.frame) - part) / fps + Self.nudge
        func cue(_ x: ChapterRow.Item, after: String?) -> ChapterCue {
            ChapterCue(from: x.from, to: x.to, dissolve: Double(x.lead) / fps, after: after)
        }
        let before = i > 0 ? row.clips[row.items[i - 1].clip].id : manual ? row.clips[row.items[row.items.count - 1].clip].id : nil
        let own = cue(item, after: before), shown = t.track.loops.count
        let index = item.clip < shown ? item.clip : nil, light = light(at: id, position)

        let now = t.track.frame, branches = t.track.plan.filter { $0.spec.form == .branch }
        if let running = branches.first(where: { Double($0.start) <= now && now < Double($0.end) }) {
            let into = max(0, (now - Double(running.start)) / fps - Self.nudge), remaining = Double(running.end - running.start) / fps - into
            var m = PlaybackMoment(
                locationID: id, segment: running.segment, loopIndex: nil, loopCount: shown, phase: into,
                frame: Self.frame(running.segment, into), secondsRemaining: remaining,
                next: UpcomingClip(locationID: id, segment: segment, startsIn: remaining, join: .seamless, phase: Double(running.spec.rejoinFrame!) / fps),
                weather: t.track.weather ?? segment.weather.first, lightBand: light,
                loopInstead: LoopPoint(segment: segment, phase: phase, secondsRemaining: left))
            m.chapter = own
            return m
        }

        var next: UpcomingClip?, until = left
        if let exit = branches.first(where: { Double($0.start) > now }), (Double(exit.start) - now) / fps < left {
            until = (Double(exit.start) - now) / fps + Self.nudge
            next = UpcomingClip(locationID: id, segment: exit.segment, startsIn: until, join: .seamless)
        } else if i + 1 < row.items.count || manual {
            let y = row.items[(i + 1) % row.items.count]
            next = UpcomingClip(locationID: id, segment: row.clips[y.clip], startsIn: left, join: y.lead == 0 ? .seamless : .dissolve, phase: Double(y.from) / fps)
        } else if t.departs, let departure = usable(id, .departure).first {
            let exact = segment.chapter?.joinsDeparture ?? false && item.to == segment.frameCount
            next = UpcomingClip(locationID: id, segment: departure, startsIn: left, join: exact ? .seamless : .dissolve)
        }
        var m = PlaybackMoment(locationID: id, segment: segment, loopIndex: index, loopCount: shown, phase: phase, frame: Self.frame(segment, phase),
                               secondsRemaining: until, next: next, weather: t.track.weather ?? segment.weather.first, lightBand: light)
        m.chapter = own
        let horizon = now + until * fps
        m.patches = t.track.plan.filter { $0.spec.form == .patch && Double($0.end) > now && Double($0.start) < horizon }.map { p in
            var hash = StableHash()
            for v in [t.track.key.visit, t.track.key.block, p.start] { hash.combine(UInt64(bitPattern: Int64(v))) }
            hash.combine(id)
            return PatchCue(key: hash.value, segment: p.segment, startsIn: (Double(p.start) - now) / fps + Self.nudge)
        }
        return m
    }
}
