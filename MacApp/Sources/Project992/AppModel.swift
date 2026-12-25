import AppKit
import P992Core
import P992Host
import P992Mac
import QuartzCore
import ServiceManagement

/// What the menu shows. Published only when it changes.
struct MenuState: Equatable {
    var place = "Project 992"
    var condition: String?
    /// Stretch of the route, for a place that has chapters.
    var chapter: String?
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
    /// Sleep timer and ambience timer, when one runs.
    var timers: [String] = []
    var hasDisplays = false
    var hasDepth = false
    var canRestoreWallpaper = false
}

/// One controller for the schedule, the players, the sound and every display.
@MainActor
final class AppModel: NSObject, ObservableObject {
    @Published private(set) var menu = MenuState()
    @Published var showsSettings = false
    @Published private(set) var preferences = UserPreferences()
    /// For App Intents, which macOS creates by itself.
    static private(set) weak var current: AppModel?

    private let support = SupportFolder.standard()
    private let store: CheckpointStore
    private var saved = RuntimeCheckpoint(installationSeed: .random(in: .min ... .max))
    private var library = PackLibrary(locations: [:])
    private var libraryStamp: [Date?] = []
    /// The main drive: every display unless each has its own place, and always the one that is heard and logged.
    private var stage: Stage?
    /// Drives of further displays, by position in `windows`.
    private var companions: [Int: (stage: Stage, asked: String)] = [:]
    private var state: ShowState { stage?.state ?? ShowState() }

    private var compositor: Compositor?
    private var windows: [WallpaperWindow] = []
    private var link: CADisplayLink?
    private var timer: Timer?
    private var plug = PlugCue()
    private var power: PowerObserver?

    private var conditions = HostConditions()
    private var policy = PowerPolicy()
    private var gate = VisibilityGate()
    private var plan: RenderPlan?
    private var pressure: DispatchSourceMemoryPressure?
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
    private var eventSounds = EventSoundCues()
    /// One-shots asked for by the launch cue, started with the next sound update.
    private var startCues: [String] = []

    private var trip = TripLog()
    private var lastDrive: Double?
    private var roadTrip = RoadTrip()
    private var lastSlow: Double?
    private var sleepTimer = SleepTimer()
    private var ambience = AmbienceTimer()
    /// Stay or a road trip was saved without a place: hold the first one that appears.
    private var locksFirstPlace = false
    private var photo = PhotoSession()
    private var photoPanel: PhotoPanel?
    private var corner: CornerWindow?
    private var tripWindow: TripWindow?
    private let hotKeys = HotKeys()

    override init() {
        store = CheckpointStore(url: support.state)
        super.init()
        Self.current = self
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
        trip = saved.tripLog ?? TripLog()
        let launch = DriveControl.atLaunch(preferences.driveMode, route: saved.mode)
        preferences.driveMode = launch.mode; locksFirstPlace = launch.lockFirst
        lightCue.begin(.startup)
        preferences.launchAtLogin = SMAppService.mainApp.status == .enabled
        do { compositor = try Compositor(shader: Bundle.main.url(forResource: "Compositor", withExtension: "metal")) } catch {
            problem = "This Mac's graphics could not be started"
            publish()
            return
        }
        loadLibrary()
        stage?.director.remember(memory)
        observe()
        hotKeys.action = { [weak self] in self?.perform($0) }
        updateHotKeys()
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
        timer?.invalidate(); link?.invalidate(); pressure?.cancel(); power?.stop()
        NotificationCenter.default.removeObserver(self)
        NSWorkspace.shared.notificationCenter.removeObserver(self)
        save()
        sound?.close(); sound = nil
        hotKeys.clear()
        photoPanel?.close(); corner?.close(); tripWindow?.close()
        closeStages()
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
        pressure = source
        power = SystemSignals.observePower { [weak self] in self?.readSignals() }
    }

    private func readSignals() {
        SystemSignals.update(&conditions)
        // Low Power Mode, heat, quiet mode and Reduce Motion are already part of the plan and win over a cue.
        guard !asleep, plug.observe(conditions, now: CACurrentMediaTime()), preferences.macReactions, preferences.reactToPower,
              policy.plan(conditions, choices, contentFPS: 30).calmDriving == false else { return }
        guard preferences.driveMode != .calm else { return }
        stage?.director.cueSpirited()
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
        trip.interrupt(); lastDrive = nil; lastSlow = nil
        stage?.director.restart()
        step(host: CACurrentMediaTime())
        closeStages()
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
        for (i, c) in companions where i >= windows.count { c.stage.close(picture: true); companions[i] = nil }
        stage?.redraw(); companions.values.forEach { $0.stage.redraw() }
        placeCorner()
    }

    // MARK: Ticks

    /// Keeps time while no display link runs: covered, asleep or paused.
    @objc private func slow() {
        slowTick += 1
        if slowTick % 10 == 0 { readSignals() }
        if slowTick % 40 == 0 { loadLibrary() }
        if slowTick % 600 == 0, !trip.isEmpty { needsSave = true }   // the odometer moves all the time; five minutes at most are lost
        if slowTick % 10 == 0, needsSave { save() }
        let host = CACurrentMediaTime()
        step(host: host)
        steer(host: host)
        updateCorner()
        publish()
    }

    @objc private func refresh(_ link: CADisplayLink) { step(host: link.targetTimestamp) }

    private var pictureChoices: PictureChoices {
        var c = PictureChoices()
        c.look = preferences.look
        c.lookIntensity = preferences.look == .natural ? 0 : preferences.lookIntensity
        c.lensEffects = preferences.lensEffects && !conditions.reduceMotion
        c.parallax = preferences.pointerParallax && !conditions.reduceMotion && !(plan?.isSaving ?? false)
        return c
    }

    private func step(host: Double) {
        guard let stage, let compositor else { return }
        let now = CACurrentMediaTime()
        conditions.allDesktopsHidden = gate.isHidden(anyVisible: windows.contains { $0.isShowing }, now: now)
        let rate = state.now.map { Int($0.segment.frameRate.value.rounded()) } ?? 30
        let plan = policy.plan(conditions, choices, contentFPS: rate)
        if plan != self.plan {
            self.plan = plan
            let fps = Float(plan.framesPerSecond)
            link?.preferredFrameRateRange = CAFrameRateRange(minimum: fps, maximum: fps, preferred: fps)
        }
        var events = EventPolicy()
        events.occasional = plan.secondaryEvents; events.spirited = !plan.calmDriving && preferences.driveMode != .calm
        events.calendar = preferences.calendarEvents; events.birthday = preferences.birthday
        events.pace = preferences.driveMode.pace

        let active = plan.decode && !preferences.paused && !asleep
        link?.isPaused = !plan.decode || asleep
        func tick(_ s: Stage) {
            s.director.preloadLead = plan.preloadSuccessor ? 10 : 3
            s.director.allow(events)
            s.tick(host: host, active: active)
        }
        tick(stage)
        if asleep { updateSound(host: host, active: active); return }
        followMain(plan)
        companions.values.forEach { tick($0.stage) }

        // Every event that reaches a screen goes into the collection once; chains and secrets follow from it.
        var showings = state.eventShowings.map(\.showing)
        for (i, c) in companions {
            showings += c.stage.state.eventShowings.map { .init(key: "display \(i) \($0.showing.key)", locationID: $0.showing.locationID, segment: $0.showing.segment) }
        }
        if memory.observe(showings, at: Date()) {
            stage.director.remember(memory)
            companions.values.forEach { $0.stage.director.remember(memory) }
            needsSave = true
        }

        let picture = pictureChoices
        for (i, w) in windows.enumerated() where !preferences.paused {
            let own = companions[i]?.stage ?? stage
            w.parallax.step(pointer: picture.parallax ? w.pointer : nil, allowed: picture.parallax && own.hasDepth, elapsed: 1 / Double(plan.framesPerSecond))
        }
        func show(_ s: Stage, on list: [WallpaperWindow], exposure: (Bool) -> Double) {
            s.sync(host: host, plan: plan, choices: picture)
            if s.skippedFile { s.skippedFile = false; problem = "A scene file could not be played and was skipped" }
            s.draw(host: host, plan: plan, choices: picture,
                   targets: list.filter(\.isShowing).map { .init(layer: $0.surface.metal, shift: SIMD2(Float($0.parallax.x), Float($0.parallax.y))) },
                   everyLayer: list.map(\.surface.metal), compositor: compositor, exposure: exposure)
        }
        show(stage, on: windows.enumerated().filter { companions[$0.offset] == nil }.map(\.element)) { ready in
            // Launch and wake: the light comes up on the picture that is already at the right place.
            let cue = lightCue.step(host: host, pictureReady: ready, reduceMotion: conditions.reduceMotion)
            cueFrame = cue
            if let name = cue.trigger { startCues.append(name) }
            return cue.exposure
        }
        for (i, c) in companions where i < windows.count { show(c.stage, on: [windows[i]]) { _ in 1 } }
        log(host: host, active: active)
        updateSound(host: host, active: active)
    }

    private func closeStages() {
        stage?.close(picture: true)
        companions.values.forEach { $0.stage.close(picture: true) }
        companions = [:]
    }

    /// Gives further displays their own places, a step ahead of the main one, or takes them back to the main picture.
    private func followMain(_ plan: RenderPlan) {
        guard let stage else { return }
        let playable = playablePlaces
        guard DisplayPlan.runsSeparately(preferences.displayContent, displays: windows.count, playable: playable.count, plan: plan),
              let main = state.pendingLocationID ?? state.now?.locationID else {
            if !companions.isEmpty {
                companions.values.forEach { $0.stage.close(picture: true) }
                companions = [:]
                stage.redraw()
            }
            return
        }
        for i in 1..<windows.count {
            let place = DisplayPlan.companion(i, of: main, playable: playable)
            if let c = companions[i] {
                if c.asked != place { c.stage.director.request(locationID: place); companions[i]!.asked = place }
            } else {
                let own = Stage(library: library, seed: saved.installationSeed &+ UInt64(i), mode: .manual(locationID: place),
                                weatherLock: preferences.weatherLock, media: support.media)
                own.director.remember(memory)
                companions[i] = (own, place)
            }
        }
    }

    private var playablePlaces: [String] {
        guard let ids = stage?.director.planner.playableLocationIDs else { return [] }
        return library.order.filter(ids.contains)
    }

    // MARK: Trip log and timers

    private func log(host: Double, active: Bool) {
        guard active, state.running, let show = state.now, let stage, stage.hasPicture else { lastDrive = nil; return }
        guard let last = lastDrive else { lastDrive = host; return }
        guard host - last >= 0.5 else { return }
        lastDrive = host
        let own = stage.ownTrack, now = Date(), c = Calendar(identifier: .gregorian).dateComponents([.year, .month, .day], from: now)
        if trip.drive(speed: SoundTrack.pace(track: own ?? stage.soundTrack, media: state.media), measured: own != nil, elapsed: host - last,
                      at: show.locationID, on: now, day: CivilDate(year: c.year ?? 1970, month: c.month ?? 1, day: c.day ?? 1)) { needsSave = true }
    }

    /// Twice a second: whatever moves the drive on by itself.
    private func steer(host: Double) {
        guard let stage, !asleep else { return }
        let now = Stage.uptime(), elapsed = host - (lastSlow ?? host)
        lastSlow = host
        if sleepTimer.step(now: now) { preferences.paused = true; needsSave = true }
        guard let show = state.now else { return }
        if locksFirstPlace { locksFirstPlace = false; stage.director.request(locationID: show.locationID); needsSave = true }
        let playing = state.running
        let travelling = state.pendingLocationID != nil || show.segment.kind == .departure || show.segment.kind == .arrival
        if preferences.driveMode == .roadTrip,
           roadTrip.step(place: show.locationID, travelling: travelling, playing: playing, elapsed: elapsed,
                         minutes: preferences.roadTripMinutes, places: playablePlaces.count) {
            stage.director.requestNext(); needsSave = true
        }
        if ambience.wantsTunnel(now: now, clipEndsIn: show.clip.mediaEnd - state.media), playing { stage.director.enterTunnel() }
    }

    // MARK: Corner display

    private func placeCorner() {
        guard preferences.cornerDisplay, let screen = NSScreen.screens.first else { corner?.close(); corner = nil; return }
        if corner == nil { corner = CornerWindow() }
        corner?.place(preferences.corner, on: screen)
        updateCorner()
    }

    private func updateCorner() {
        guard let corner else { return }
        guard let show = state.now, !photo.isOpen, !asleep else { corner.orderOut(nil); return }
        let own = stage?.ownTrack?.reading(at: state.media)
        corner.show(InstrumentReading(place: MenuText.place(show.locationID), metresPerSecond: own?.speed, gear: own?.gear,
                                      unit: preferences.speedUnit, regionUsesMiles: Locale.current.measurementSystem != .metric))
        if !corner.isVisible { corner.orderFrontRegardless() }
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
        if let show = state.now { scene = SoundTrack.scene(for: show, track: stage?.soundTrack, media: state.media) }
        // At launch the engine starts and idles before the sound joins the drive.
        scene = scene.settled(drive: cueFrame.drive)
        for name in startCues { sound?.cue(name, gain: 1) }
        startCues = []
        // Event sounds: each once, after its delay and the time the sound needs to arrive.
        for c in eventSounds.step(active ? state.eventShowings : [], host: host) { sound?.cue(c.name, gain: c.gain) }
        sound?.update(scene, elapsed: host - lastSound, volume: preferences.masterVolume * (preferences.quietMode ? 0.5 : 1) * preferences.driveMode.volume
                          * sleepTimer.volume(now: Stage.uptime()),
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
        guard stamp != libraryStamp || stage == nil else { return }
        libraryStamp = stamp
        if stage != nil { problem = nil }
        library = PackLibrary.load(root: support.media)
        if let stage {
            stage.director.replaceLibrary(library)
            companions.values.forEach { $0.stage.director.replaceLibrary(library) }
        } else {
            stage = Stage(library: library, seed: saved.installationSeed, mode: saved.mode, weatherLock: preferences.weatherLock, media: support.media)
        }
    }

    private func save() {
        saved.preferences = preferences
        if let director = stage?.director {
            saved.mode = director.route.mode
            if let show = state.now {
                saved.locationID = show.locationID
                saved.segmentID = show.segment.id
                saved.segmentOffset = state.media
                saved.packVersions[show.locationID] = library.manifest(show.locationID)?.packVersion
            }
        }
        saved.eventMemory = memory.isEmpty ? nil : memory
        saved.tripLog = trip.isEmpty ? nil : trip
        saved.savedAt = Date()
        do { try store.save(saved); needsSave = false } catch { problem = "Settings could not be saved" }
    }

    private func publish() {
        var m = MenuState()
        if let director = stage?.director {
            let show = state.now
            if case .manual(let id) = director.route.mode { m.manualLocationID = id }
            m.playable = playablePlaces
            if let show {
                m.place = MenuText.place(show.locationID)
                m.condition = MenuText.condition(show.weather, at: show.locationID)
                m.chapter = MenuText.chapter(show, in: library)
                m.conditions = MenuText.conditions(at: show.locationID, in: library)
                let hour = Calendar.current.component(.hour, from: Date())
                m.symbol = MenuText.symbol(show.weather, night: hour < 6 || hour >= 20)
            }
            m.pending = state.pendingLocationID.map(MenuText.place)
            m.hasFastScenes = library.order.contains { id in
                library.manifest(id)?.playableRoad.contains { $0.frameRate.value > 31 } ?? false
            }
        }
        m.notice = problem ?? library.statusLine
        m.missingEvents = MenuText.missingEvents(in: library)
        m.collection = MenuText.collection(memory.collection(in: library))
        let now = Stage.uptime()
        func minutes(_ seconds: Double) -> String { "\(max(1, Int((seconds / 60).rounded(.up)))) min" }
        if let left = sleepTimer.remaining(now: now) { m.timers.append("Sleep timer: \(minutes(left)) left") }
        if let r = ambience.reading(now: now) { m.timers.append("\(r.phase == .work ? "Work" : "Rest"), round \(r.round): \(minutes(r.remaining)) left") }
        m.hasDisplays = NSScreen.screens.count > 1
        m.hasDepth = library.order.contains { id in library.manifest(id)?.playableRoad.contains { $0.layers.depth != nil } ?? false }
        m.canRestoreWallpaper = saved.replacedWallpapers != nil
        if m != menu { menu = m }
        if tripWindow?.isVisible == true { tripWindow?.show(tripPage) }
    }

    // MARK: Menu actions

    private func act(_ body: () -> Void) {
        body()
        needsSave = true
        step(host: CACurrentMediaTime())
        publish()
    }

    func next() { act { stage?.director.requestNext(); preferences.driveMode = DriveControl.afterPick(preferences.driveMode) } }
    func previous() { act { stage?.director.requestPrevious(); preferences.driveMode = DriveControl.afterPick(preferences.driveMode) } }
    /// Every event counts as unseen again; chains and secrets start over.
    func resetCollection() {
        act { memory.reset(); stage?.director.remember(memory); companions.values.forEach { $0.stage.director.remember(memory) } }
    }
    func resetTripLog() { act { trip.reset() } }
    /// Play from the menu or a shortcut also ends photo mode.
    func togglePause() { if photo.isOpen { closePhoto(play: true) } else { act { preferences.paused.toggle() } } }
    func toggleMute() { mute(!preferences.muted) }
    func mute(_ on: Bool) { act { preferences.muted = on; soundFailed = false } }

    /// Nil follows the clock.
    func choose(location id: String?) {
        act {
            if let id {
                stage?.director.request(locationID: id)
                preferences.driveMode = DriveControl.afterPick(preferences.driveMode)
            } else {
                stage?.director.followClock()
                preferences.driveMode = DriveControl.afterFollow(preferences.driveMode)
            }
        }
    }
    func choose(weather kind: WeatherKind?) {
        act {
            preferences.weatherLock = kind
            stage?.director.lockWeather(kind)
            companions.values.forEach { $0.stage.director.lockWeather(kind) }
        }
    }
    func choose(mode: DriveMode) {
        act {
            let action = DriveControl.entering(mode, from: preferences.driveMode)
            preferences.driveMode = mode
            roadTrip.reset(); locksFirstPlace = false
            switch action {
            case .followClock?: stage?.director.followClock()
            case .stayHere?:
                if let id = state.pendingLocationID ?? state.now?.locationID { stage?.director.request(locationID: id) } else { locksFirstPlace = true }
            case nil: break
            }
        }
    }

    // MARK: Timers

    func startSleepTimer(minutes: Int?) {
        act { if let minutes { sleepTimer.start(minutes: minutes, now: Stage.uptime()) } else { sleepTimer.cancel() } }
    }
    var isAmbienceRunning: Bool { ambience.isRunning }
    func toggleAmbience() {
        act {
            if ambience.isRunning { ambience.stop() } else { ambience.start(work: preferences.workMinutes, rest: preferences.restMinutes, now: Stage.uptime()) }
        }
    }

    // MARK: Shortcuts

    func perform(_ action: AppAction) {
        switch action {
        case .next: next()
        case .previous: previous()
        case .pause: togglePause()
        case .mute: toggleMute()
        case .mode: choose(mode: DriveControl.next(after: preferences.driveMode))
        case .photo: togglePhoto()
        }
    }
    /// - Returns: why the keys cannot be used, or nil once they are.
    func record(_ combo: KeyCombo?, for action: AppAction) -> String? {
        if let combo, let problem = ShortcutBook.problem(combo, for: action, in: preferences.shortcuts) { return problem }
        act { preferences.shortcuts[action.rawValue] = combo }
        updateHotKeys()
        return hotKeys.refused.contains(action) ? "Another app already uses \(combo?.text ?? "these keys")." : nil
    }
    /// While keys are being recorded the old shortcuts must not fire.
    func suspendHotKeys(_ on: Bool) { if on { hotKeys.clear() } else { updateHotKeys() } }
    private func updateHotKeys() { hotKeys.set(ShortcutBook.usable(preferences.shortcuts)) }

    // MARK: Photo mode

    func togglePhoto() { if photo.isOpen { closePhoto() } else { openPhoto() } }

    @discardableResult
    func openPhoto() -> Bool {
        guard let show = state.now, stage?.hasPicture == true else { return false }
        if photo.isOpen { return true }
        photo.open(paused: preferences.paused)
        act { preferences.paused = true }
        updateCorner()
        photoPanel = PhotoPanel(place: MenuText.place(show.locationID), save: { [weak self] in self?.savePhoto() },
                                wallpaper: { [weak self] in self?.photoAsWallpaper() }, done: { [weak self] in self?.closePhoto() })
        photoPanel?.present()
        return true
    }

    func closePhoto(play: Bool = false) {
        guard let paused = photo.close() else { return }
        photoPanel?.close(); photoPanel = nil
        act { preferences.paused = paused && !play }
        updateCorner()
    }

    private func photoFile() -> (image: CGImage, name: String)? {
        guard let stage, let compositor, let plan, let show = state.now,
              let image = stage.photo(choices: pictureChoices, plan: plan, compositor: compositor) else {
            photoPanel?.say("The picture could not be made.")
            return nil
        }
        return (image, PhotoSession.name(locationID: show.locationID, date: Date(), zone: .current))
    }

    private func savePhoto() {
        guard let photo = photoFile() else { return }
        let panel = NSSavePanel()
        panel.directoryURL = FileManager.default.urls(for: .picturesDirectory, in: .userDomainMask).first
        panel.nameFieldStringValue = photo.name + ".png"
        panel.allowedContentTypes = [.png]
        panel.canCreateDirectories = true
        NSApp.activate(ignoringOtherApps: true)
        panel.begin { [weak self] answer in
            MainActor.assumeIsolated {
                guard answer == .OK, let url = panel.url else { return }
                self?.photoPanel?.say(PhotoFile.write(photo.image, to: url) ? "Saved" : "The picture could not be saved there.")
            }
        }
    }

    /// The desktop picture under the live wallpaper. It is seen while the app is closed.
    private func photoAsWallpaper() {
        guard let photo = photoFile() else { return }
        let folder = support.root.appendingPathComponent("Photos", isDirectory: true)
        let url = folder.appendingPathComponent(photo.name + ".png")
        try? FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        guard PhotoFile.write(photo.image, to: url) else { photoPanel?.say("The picture could not be saved."); return }
        var done = true
        for (screen, key) in displayKeys {
            saved.replacedWallpapers = PhotoSession.remember(NSWorkspace.shared.desktopImageURL(for: screen)?.path, display: key,
                                                             in: saved.replacedWallpapers, photos: folder.path)
            do { try NSWorkspace.shared.setDesktopImageURL(url, for: screen, options: [:]) } catch { done = false }
        }
        save()
        photoPanel?.say(done ? "Set. You see it when Project 992 is closed." : "macOS did not accept the picture.")
    }

    func restoreWallpaper() {
        guard let old = saved.replacedWallpapers else { return }
        var left = old
        for (screen, key) in displayKeys {
            guard let path = old[key] else { continue }
            do {
                try NSWorkspace.shared.setDesktopImageURL(URL(fileURLWithPath: path), for: screen, options: [:])
                left[key] = nil
            } catch { problem = "The earlier desktop picture is no longer available" }
        }
        act { saved.replacedWallpapers = left.isEmpty ? nil : left }
    }

    private var displayKeys: [(NSScreen, String)] {
        NSScreen.screens.compactMap { s in (s.deviceDescription[NSDeviceDescriptionKey("NSScreenNumber")] as? NSNumber).map { (s, $0.stringValue) } }
    }

    // MARK: Trip log window

    private var tripPage: TripPage {
        let c = Calendar(identifier: .gregorian).dateComponents([.year, .month, .day], from: Date())
        return TripPage(log: trip, streak: trip.streak(on: CivilDate(year: c.year ?? 1970, month: c.month ?? 1, day: c.day ?? 1)),
                        album: memory.album(in: library), miles: usesMiles)
    }
    private var usesMiles: Bool {
        preferences.speedUnit == .miles || (preferences.speedUnit == .automatic && Locale.current.measurementSystem != .metric)
    }
    func showTripLog() {
        if tripWindow == nil { tripWindow = TripWindow(reset: { [weak self] in self?.resetTripLog() }) }
        tripWindow?.show(tripPage)
        NSApp.activate(ignoringOtherApps: true)
        tripWindow?.makeKeyAndOrderFront(nil)
    }

    func change(_ edit: (inout UserPreferences) -> Void) {
        act {
            let old = preferences
            edit(&preferences)
            if preferences.allDisplays != old.allDisplays { rebuildWindows() }
            if preferences.cornerDisplay != old.cornerDisplay || preferences.corner != old.corner { placeCorner() }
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
