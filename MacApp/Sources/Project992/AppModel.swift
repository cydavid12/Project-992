import AppKit
import P992Core
import P992Host
import QuartzCore
import ServiceManagement

/// What the menu shows. Published only when it changes.
struct MenuState: Equatable {
    var place = "Project 992"
    var condition: String?
    var symbol = "car"
    var pending: String?
    /// Missing scenes, damaged files and similar.
    var notice: String?
    var manualLocationID: String?
    var playable: [String] = []
    var conditions: [WeatherKind] = []
    var hasFastScenes = false
    /// What the event switches cannot show yet.
    var missingEvents: String?
    /// Events seen so far, per place and in total. Nil while there is nothing to collect.
    var collection: MenuText.CollectionLines?
}

/// One controller for the schedule, the players, the sound and every display.
@MainActor
final class AppModel: NSObject, ObservableObject {
    @Published private(set) var menu = MenuState()
    @Published var showsSettings = false
    @Published private(set) var preferences = UserPreferences()

    private let support = SupportFolder.standard()
    private let store: CheckpointStore
    private var saved = RuntimeCheckpoint(installationSeed: .random(in: .min ... .max))
    private var library = PackLibrary(locations: [:])
    private var libraryStamp: [Date?] = []
    private var director: ShowDirector?
    private var state = ShowState()

    private var compositor: Compositor?
    private var windows: [WallpaperWindow] = []
    private var link: CADisplayLink?
    private var timer: Timer?
    private var players: [Int: SegmentPlayer] = [:]
    private var fader = CrossFader()
    /// Picture that stays up while the next one opens and blends in.
    private var held: FrameTextures?
    private var shown: FrameTextures?
    private var drawn: (serial: Int, frame: Int, weight: Double, windows: Int, patches: [Double])?
    private struct PatchPicture { let frame: FrameTextures, place: PatchFrame, opacity: Double }
    private var patchGate = PatchGate()
    /// Patches over `shown` and over `held`.
    private var overlays: [PatchPicture] = [], heldOverlays: [PatchPicture] = []
    private var plug = PlugCue()
    private var power: PowerObserver?

    private var conditions = HostConditions()
    private var policy = PowerPolicy()
    private var gate = VisibilityGate()
    private var plan: RenderPlan?
    private var memory: DispatchSourceMemoryPressure?
    private var asleep = false
    private var slowTick = 0
    private var needsSave = false
    private var problem: String?

    private var sound: SoundOutput?
    private var soundFailed = false
    private var lastSound = 0.0
    private var lastAudible = 0.0

    /// Collection, chains and secrets; a copy lives in the settings file.
    private var memory = EventMemory()
    private var lightCue = LightCue()
    private var cueFrame = LightCue.Frame()
    private var lastExposure = 1.0
    private var eventSounds = EventSoundCues()
    /// One-shots asked for by the launch cue, started with the next sound update.
    private var startCues: [String] = []

    override init() {
        store = CheckpointStore(url: support.state)
        super.init()
    }

    // MARK: Lifecycle

    func start() {
        switch store.load() {
        case .restored(let c): saved = c
        case .absent: needsSave = true
        case .rejected: problem = "Settings could not be read and were reset"; needsSave = true
        }
        preferences = saved.preferences
        memory = saved.eventMemory ?? EventMemory()
        lightCue.begin(.startup)
        preferences.launchAtLogin = SMAppService.mainApp.status == .enabled
        do { compositor = try Compositor() } catch {
            problem = "This Mac's graphics could not be started"
            publish()
            return
        }
        loadLibrary()
        director?.remember(memory)
        observe()
        SystemSignals.update(&conditions)
        rebuildWindows()
        let timer = Timer(timeInterval: 0.5, target: self, selector: #selector(slow), userInfo: nil, repeats: true)
        timer.tolerance = 0.1
        RunLoop.main.add(timer, forMode: .common)
        self.timer = timer
        step(host: CACurrentMediaTime())
    }

    /// Closing the windows uncovers the ordinary desktop, which was never changed.
    func stop() {
        timer?.invalidate(); link?.invalidate(); memory?.cancel(); power?.stop()
        NotificationCenter.default.removeObserver(self)
        NSWorkspace.shared.notificationCenter.removeObserver(self)
        save()
        sound?.close(); sound = nil
        closePlayers()
        windows.forEach { $0.close() }
        windows = []
    }

    private func observe() {
        let app = NotificationCenter.default, workspace = NSWorkspace.shared.notificationCenter
        app.addObserver(self, selector: #selector(displaysChanged), name: NSApplication.didChangeScreenParametersNotification, object: nil)
        workspace.addObserver(self, selector: #selector(willSleep), name: NSWorkspace.willSleepNotification, object: nil)
        workspace.addObserver(self, selector: #selector(didWake), name: NSWorkspace.didWakeNotification, object: nil)
        for name in [NSWorkspace.screensDidSleepNotification, NSWorkspace.sessionDidResignActiveNotification] {
            workspace.addObserver(self, selector: #selector(screensOff), name: name, object: nil)
        }
        for name in [NSWorkspace.screensDidWakeNotification, NSWorkspace.sessionDidBecomeActiveNotification] {
            workspace.addObserver(self, selector: #selector(screensOn), name: name, object: nil)
        }
        let source = DispatchSource.makeMemoryPressureSource(eventMask: [.normal, .warning, .critical], queue: .main)
        source.setEventHandler { [weak self, weak source] in
            MainActor.assumeIsolated {
                self?.conditions.memoryPressure = source.map { $0.data != .normal } ?? false
                self?.compositor?.flushCache()
            }
        }
        source.resume()
        memory = source
        power = SystemSignals.observePower { [weak self] in self?.readSignals() }
    }

    private func readSignals() {
        SystemSignals.update(&conditions)
        // Low Power Mode, heat, quiet mode and Reduce Motion are already part of the plan and win over a cue.
        guard !asleep, plug.observe(conditions, now: CACurrentMediaTime()), preferences.macReactions, preferences.reactToPower,
              policy.plan(conditions, choices, contentFPS: 30).calmDriving == false else { return }
        director?.cueSpirited()
    }

    private var choices: HostChoices {
        var c = HostChoices()
        c.lowerPower = preferences.lowerPower; c.allow60 = preferences.allow60
        c.pauseOnBattery = preferences.pauseOnBattery; c.quietMode = preferences.quietMode
        c.macReactions = preferences.macReactions; c.reactToPower = preferences.reactToPower
        c.reactToLowBattery = preferences.reactToLowBattery; c.reactToHeat = preferences.reactToHeat
        c.occasionalEvents = preferences.occasionalEvents
        return c
    }

    @objc private func willSleep() {
        asleep = true
        plug.reset()
        save()
        sound?.close(); sound = nil
        eventSounds.reset(); startCues = []
        director?.restart()
        step(host: CACurrentMediaTime())
        closePlayers()
        held = nil; shown = nil
    }
    @objc private func didWake() {
        asleep = false
        lightCue.begin(.wake)
        rebuildWindows()
        step(host: CACurrentMediaTime())
    }
    @objc private func screensOff() { conditions.displaysAsleep = true; step(host: CACurrentMediaTime()) }
    @objc private func screensOn() { conditions.displaysAsleep = false; step(host: CACurrentMediaTime()) }
    @objc private func displaysChanged() { rebuildWindows() }

    // MARK: Displays

    private func rebuildWindows() {
        guard let compositor else { return }
        let key = NSDeviceDescriptionKey("NSScreenNumber")
        // screens[0] is the display with the menu bar.
        let wanted = (preferences.allDisplays ? NSScreen.screens : Array(NSScreen.screens.prefix(1))).compactMap { screen in
            (screen.deviceDescription[key] as? NSNumber).map { (screen, CGDirectDisplayID($0.uint32Value)) }
        }
        for w in windows where !wanted.contains(where: { $0.1 == w.displayID }) { w.close() }
        windows = wanted.map { screen, id in
            if let w = windows.first(where: { $0.displayID == id }) { w.place(on: screen); return w }
            let w = WallpaperWindow(screen: screen, displayID: id, device: compositor.device)
            w.place(on: screen)
            return w
        }
        link?.invalidate()
        link = windows.first?.surface.displayLink(target: self, selector: #selector(refresh(_:)))
        link?.add(to: .main, forMode: .common)
        plan = nil                                           // sets the frame rate again
        drawn = nil
    }

    private var displayFramings: [(WallpaperWindow, (FrameTextures) -> CompositorUniforms)] {
        windows.map { w in
            let size = w.surface.metal.drawableSize
            return (w, { frame in
                let f = Framing(sourceWidth: frame.size.width, sourceHeight: frame.size.height,
                                displayWidth: size.width, displayHeight: size.height)
                var u = CompositorUniforms()
                u.cropOrigin = SIMD2(Float(f.cropX), Float(f.cropY)); u.cropSize = SIMD2(Float(f.cropWidth), Float(f.cropHeight))
                u.fitOrigin = SIMD2(Float(f.fitX), Float(f.fitY)); u.fitSize = SIMD2(Float(f.fitWidth), Float(f.fitHeight))
                u.sourcePixels = SIMD2(Float(frame.size.width), Float(frame.size.height))
                u.outputPixels = SIMD2(Float(size.width), Float(size.height))
                u.frame = UInt32(truncatingIfNeeded: frame.frameIndex)
                return u
            })
        }
    }

    // MARK: Ticks

    /// Keeps time while no display link runs: covered, asleep or paused.
    @objc private func slow() {
        slowTick += 1
        if slowTick % 10 == 0 { readSignals() }
        if slowTick % 40 == 0 { loadLibrary() }
        if slowTick % 10 == 0, needsSave { save() }
        step(host: CACurrentMediaTime())
        publish()
    }

    @objc private func refresh(_ link: CADisplayLink) { step(host: link.targetTimestamp) }

    private func step(host: Double) {
        guard director != nil else { return }
        let now = CACurrentMediaTime()
        conditions.allDesktopsHidden = gate.isHidden(anyVisible: windows.contains { $0.isShowing }, now: now)
        let rate = state.now.map { Int($0.segment.frameRate.value.rounded()) } ?? 30
        let plan = policy.plan(conditions, choices, contentFPS: rate)
        if plan != self.plan {
            self.plan = plan
            let fps = Float(plan.framesPerSecond)
            link?.preferredFrameRateRange = CAFrameRateRange(minimum: fps, maximum: fps, preferred: fps)
            director?.preloadLead = plan.preloadSuccessor ? 10 : 3
        }
        var events = EventPolicy()
        events.occasional = plan.secondaryEvents; events.spirited = !plan.calmDriving
        events.calendar = preferences.calendarEvents; events.birthday = preferences.birthday
        director?.allow(events)

        let active = plan.decode && !preferences.paused && !asleep
        link?.isPaused = !plan.decode || asleep
        state = director!.tick(wall: Date().addingTimeInterval(host - now), zone: .current, uptime: SystemSignals.uptime(),
                               host: host, active: active)
        if !asleep {
            // Every event that reaches the screen goes into the collection once; chains and secrets follow from it.
            if memory.observe(state.eventShowings.map(\.showing), at: Date()) {
                director?.remember(memory)
                needsSave = true
            }
            syncPlayers(host: host, plan: plan)
            draw(host: host, plan: plan)
        }
        updateSound(host: host, active: active)
    }

    private func syncPlayers(host: Double, plan: RenderPlan) {
        let wanted = Set(state.clips.map(\.clip.serial) + state.patches.map(\.clip.serial))
        for (serial, player) in players where !wanted.contains(serial) {
            player.close()
            players[serial] = nil
        }
        for show in state.clips {
            let serial = show.clip.serial
            if players[serial] == nil {
                let folder = support.media.appendingPathComponent(show.locationID, isDirectory: true)
                let live = plan.particleDensity > 0 && liveRain(show) > 0
                guard let player = try? SegmentPlayer(clip: show.clip, segment: show.segment, folder: folder, wantSideData: live) else {
                    drop(serial); return
                }
                players[serial] = player
                Task { await player.prepare() }
            }
            guard let player = players[serial] else { continue }
            if player.hasFailed { drop(serial); return }
            if state.running, player.state == .ready, let begin = director?.hostTime(ofStart: show) {
                // A file that opened late joins the running timeline; the others start exactly on their first frame.
                let at = max(begin, host + 0.05)
                player.start(media: show.clip.mediaStart + at - begin, host: at)
            } else if !state.running, player.state == .playing {
                player.pause(media: serial == state.now?.clip.serial ? state.media : show.clip.mediaStart)
            }
        }
        for patch in state.patches {
            let serial = patch.clip.serial
            if players[serial] == nil {
                let folder = support.media.appendingPathComponent(patch.locationID, isDirectory: true)
                guard let player = try? SegmentPlayer(clip: patch.clip, segment: patch.segment, folder: folder, wantSideData: false) else {
                    director?.dropPatch(key: patch.key)
                    continue
                }
                players[serial] = player
                Task { await player.prepare() }
            }
            guard let player = players[serial] else { continue }
            // Follow the loop's own frame, also when that loop joined late.
            let media = Double(patch.frame ?? 0) * patch.clip.frameDuration
            if state.running, player.state == .ready {
                if patch.frame != nil {
                    player.start(media: media + 0.05, host: host + 0.05)
                } else if let begin = director?.hostTime(ofStart: patch) {
                    let at = max(begin, host + 0.05)
                    player.start(media: at - begin, host: at)
                }
            } else if !state.running, player.state == .playing {
                player.pause(media: media)
            }
        }
    }

    private func drop(_ serial: Int) {
        players.removeValue(forKey: serial)?.close()
        director?.fail(serial: serial)                       // the next tick chooses something else
        problem = "A scene file could not be played and was skipped"
    }

    private func closePlayers() {
        players.values.forEach { $0.close() }
        players = [:]
        drawn = nil
    }

    // MARK: Picture

    private func liveRain(_ show: ShowClip) -> Double {
        guard show.segment.kind == .loop || show.segment.kind == .event, !show.segment.layers.bakedEffects.contains("rain") else { return 0 }
        switch show.weather {
        case .rain?: return 0.5
        case .heavyRain?, .storm?: return 1
        default: return 0
        }
    }

    private func draw(host: Double, plan: RenderPlan) {
        guard let compositor else { return }
        guard let show = state.now else {
            // Nothing can play: uncover the ordinary desktop.
            if shown != nil || held != nil {
                shown = nil; held = nil; drawn = nil; overlays = []; heldOverlays = []
                for w in windows { _ = compositor.draw([], in: w.surface.metal, at: host) }
            }
            return
        }
        // Until the new file delivers its first picture the previous one stays up.
        guard let frame = players[show.clip.serial]?.textures(media: state.media, using: compositor) else {
            cueFrame = lightCue.step(host: host, pictureReady: false, reduceMotion: conditions.reduceMotion)
            return
        }
        // Launch and wake: the light comes up on the picture that is already at the right place.
        let cue = lightCue.step(host: host, pictureReady: true, reduceMotion: conditions.reduceMotion)
        cueFrame = cue
        if let name = cue.trigger { startCues.append(name) }
        if let shown, shown.serial != frame.serial {
            held = show.entry == .crossfade ? shown : nil
            heldOverlays = held == nil ? [] : overlays
            let transfer = show.segment.media.color?.transfer
            let space = CGColorSpace(name: transfer == "bt709" ? CGColorSpace.itur_709 : CGColorSpace.sRGB)
            for w in windows where w.surface.metal.colorspace != space { w.surface.metal.colorspace = space }
        }
        shown = frame
        let weight = fader.weight(for: show, host: host)
        if weight >= 1 { held = nil; heldOverlays = [] }
        overlays = patchPictures(over: frame, using: compositor)
        // Which patches and how strong; their frames follow from the loop's frame. A late first picture changes the list.
        let look = overlays.flatMap { [Double($0.frame.serial), $0.opacity] }
        if cue.exposure == lastExposure, let drawn, drawn.serial == frame.serial, drawn.frame == frame.frameIndex, drawn.weight == weight,
           drawn.windows == windows.filter(\.isShowing).count, drawn.patches == look { return }

        var done = true
        for (window, uniforms) in displayFramings where window.isShowing {
            var u = uniforms(frame)
            u.opacity = Float(weight)
            u.exposure = Float(cue.exposure)
            u.time = Float(state.media)
            u.rainDensity = Float(liveRain(show) * plan.particleDensity)
            func layered(_ base: FrameTextures, _ u: CompositorUniforms, _ patches: [PatchPicture]) -> [(frame: FrameTextures, uniforms: CompositorUniforms, under: FrameTextures?)] {
                [(base, u, nil)] + patches.map { p in
                    var v = u
                    v.opacity = u.opacity * Float(p.opacity)
                    v.patchOrigin = SIMD2(Float(p.place.x), Float(p.place.y)); v.patchSize = SIMD2(Float(p.place.width), Float(p.place.height))
                    v.patchFeather = SIMD4(Float(p.place.left), Float(p.place.top), Float(p.place.right), Float(p.place.bottom))
                    return (p.frame, v, base)
                }
            }
            var pictures = layered(frame, u, overlays)
            if let held { pictures = layered(held, uniforms(held), heldOverlays) + pictures }
            done = compositor.draw(pictures, in: window.surface.metal, at: host) && done
        }
        drawn = done ? (frame.serial, frame.frameIndex, weight, windows.filter(\.isShowing).count, look) : nil
        if done { lastExposure = cue.exposure }
    }

    /// Patches that belong to this very loop frame. One whose file is late is left out for good.
    private func patchPictures(over loop: FrameTextures, using compositor: Compositor) -> [PatchPicture] {
        patchGate.keep(Set(state.patches.map(\.key)))
        return state.patches.compactMap { patch in
            guard let frame = patch.frame else { return nil }
            let player = players[patch.clip.serial]
            let picture = player?.hasFailed == false
                ? player?.textures(media: Double(frame) * patch.clip.frameDuration, using: compositor) : nil
            guard let place = PatchFrame(patch.segment.event, sourceWidth: loop.size.width, sourceHeight: loop.size.height),
                  let opacity = patchGate.opacity(key: patch.key, frame: frame, hasPicture: picture?.frameIndex == frame && player?.isOnTime(media: Double(frame) * patch.clip.frameDuration) == true) else {
                director?.dropPatch(key: patch.key)
                return nil
            }
            return picture.map { PatchPicture(frame: $0, place: place, opacity: opacity) }
        }
    }

    // MARK: Sound

    private func updateSound(host: Double, active: Bool) {
        if active { lastAudible = host }
        // The device is released after the fade, not held open behind a pause or a full-screen window.
        guard !preferences.muted, !asleep, !soundFailed, host - lastAudible < 2 else {
            sound?.close(); sound = nil
            eventSounds.reset(); startCues = []
            return
        }
        if sound == nil {
            guard active, let folder = Bundle.main.resourceURL?.appendingPathComponent("Audio", isDirectory: true) else { return }
            do { sound = try SoundOutput(folder: folder) } catch {
                soundFailed = true
                problem = "Sound is not available in this build"
                return
            }
            lastSound = host
        }
        guard host - lastSound >= 1.0 / 35 else { return }
        var scene = SoundScene()
        if let show = state.now { scene = SoundTrack.scene(for: show, track: players[show.clip.serial]?.sound, media: state.media) }
        // At launch the engine starts and idles before the sound joins the drive.
        scene = scene.settled(drive: cueFrame.drive)
        for name in startCues { sound?.cue(name, gain: 1) }
        startCues = []
        // Event sounds: each once, after its delay and the time the sound needs to arrive.
        for c in eventSounds.step(active ? state.eventShowings : [], host: host) { sound?.cue(c.name, gain: c.gain) }
        sound?.update(scene, elapsed: host - lastSound, volume: preferences.masterVolume * (preferences.quietMode ? 0.5 : 1),
                      levels: (preferences.engineLevel, preferences.weatherLevel, preferences.ambienceLevel),
                      audible: active && state.now != nil)
        lastSound = host
    }

    // MARK: Library and settings file

    /// Cheap check of the manifests' dates; packs are read again only when one changed.
    private func loadLibrary() {
        let stamp = RouteSchedule.defaultOrder.map { id in
            (try? FileManager.default.attributesOfItem(atPath: support.media.appendingPathComponent("\(id)/manifest.json").path))?[.modificationDate] as? Date
        }
        guard stamp != libraryStamp || director == nil else { return }
        libraryStamp = stamp
        if director != nil { problem = nil }
        library = PackLibrary.load(root: support.media)
        if director == nil {
            director = ShowDirector(library: library, installationSeed: saved.installationSeed, mode: saved.mode,
                                    weatherLock: preferences.weatherLock)
        } else {
            director?.replaceLibrary(library)
        }
    }

    private func save() {
        saved.preferences = preferences
        if let director {
            saved.mode = director.route.mode
            if let show = state.now {
                saved.locationID = show.locationID
                saved.segmentID = show.segment.id
                saved.segmentOffset = state.media
                saved.packVersions[show.locationID] = library.manifest(show.locationID)?.packVersion
            }
        }
        saved.eventMemory = memory.isEmpty ? nil : memory
        saved.savedAt = Date()
        do { try store.save(saved); needsSave = false } catch { problem = "Settings could not be saved" }
    }

    private func publish() {
        var m = MenuState()
        if let director {
            let show = state.now
            if case .manual(let id) = director.route.mode { m.manualLocationID = id }
            m.playable = library.order.filter(director.planner.playableLocationIDs.contains)
            if let show {
                m.place = MenuText.place(show.locationID)
                m.condition = MenuText.condition(show.weather, at: show.locationID)
                m.conditions = MenuText.conditions(at: show.locationID, in: library)
                let hour = Calendar.current.component(.hour, from: Date())
                m.symbol = MenuText.symbol(show.weather, night: hour < 6 || hour >= 20)
            }
            m.pending = state.pendingLocationID.map(MenuText.place)
            m.hasFastScenes = library.order.contains { id in
                library.manifest(id)?.playableLoops.contains { $0.frameRate.value > 31 } ?? false
            }
        }
        m.notice = problem ?? library.statusLine
        m.missingEvents = MenuText.missingEvents(in: library)
        m.collection = MenuText.collection(memory.collection(in: library))
        if m != menu { menu = m }
    }

    // MARK: Menu actions

    private func act(_ body: () -> Void) {
        body()
        needsSave = true
        step(host: CACurrentMediaTime())
        publish()
    }

    func next() { act { director?.requestNext() } }
    /// Every event counts as unseen again; chains and secrets start over.
    func resetCollection() { act { memory.reset(); director?.remember(memory) } }
    func previous() { act { director?.requestPrevious() } }
    func togglePause() { act { preferences.paused.toggle() } }
    func toggleMute() { act { preferences.muted.toggle(); soundFailed = false } }

    /// Nil follows the clock.
    func choose(location id: String?) {
        act { if let id { director?.request(locationID: id) } else { director?.followClock() } }
    }
    func choose(weather kind: WeatherKind?) {
        act { preferences.weatherLock = kind; director?.lockWeather(kind) }
    }
    /// Turning it on also releases the weather; turning it off keeps the place on screen.
    func follow(clock: Bool) {
        act {
            if clock {
                preferences.weatherLock = nil
                director?.lockWeather(nil)
                director?.followClock()
            } else if let id = state.now?.locationID {
                director?.request(locationID: id)
            }
        }
    }
    func change(_ edit: (inout UserPreferences) -> Void) {
        act {
            let displays = preferences.allDisplays
            edit(&preferences)
            if preferences.allDisplays != displays { rebuildWindows() }
        }
    }
    func launchAtLogin(_ on: Bool) {
        act {
            do {
                if on { try SMAppService.mainApp.register() } else { try SMAppService.mainApp.unregister() }
            } catch { problem = "macOS did not change the login item" }
            let status = SMAppService.mainApp.status
            preferences.launchAtLogin = status == .enabled
            if on, status == .requiresApproval { problem = "Allow Project 992 in System Settings, General, Login Items" }
        }
    }
    func showScenesFolder() {
        try? FileManager.default.createDirectory(at: support.media, withIntermediateDirectories: true)
        NSWorkspace.shared.open(support.media)
    }
}
