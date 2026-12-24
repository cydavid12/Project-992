import AppKit
import P992Core
import P992Host
import P992Mac
import QuartzCore
import ScreenSaver

/// The same drive as the wallpaper, as a screen saver. Silent, and it never writes anything.
@objc(P992SaverView)
final class SaverView: ScreenSaverView {
    private var compositor: Compositor?
    private var surface: SurfaceView?
    private var stage: Stage?
    private var policy = PowerPolicy()
    private var choices = PictureChoices()
    private var message: String?

    override init?(frame: NSRect, isPreview: Bool) {
        super.init(frame: frame, isPreview: isPreview)
        animationTimeInterval = 1 / 30
        wantsLayer = true
        // macOS 14 may keep the process alive after the saver ends without calling stopAnimation.
        DistributedNotificationCenter.default().addObserver(self, selector: #selector(ended), name: .init("com.apple.screensaver.willstop"), object: nil)
    }
    required init?(coder: NSCoder) { super.init(coder: coder) }
    deinit { DistributedNotificationCenter.default().removeObserver(self) }

    @objc private func ended() { tearDown() }

    override func startAnimation() {
        super.startAnimation()
        guard stage == nil else { return }
        do {
            let compositor = try Compositor(shader: Bundle(for: SaverView.self).url(forResource: "Compositor", withExtension: "metal"))
            let support = Self.support
            let library = PackLibrary.load(root: support.media)
            let setup = SaverSetup(CheckpointStore(url: support.state).load())
            var mode = setup.mode
            let playable = library.order.filter { !(library.manifest($0)?.playableLoops.isEmpty ?? true) }
            guard !playable.isEmpty else { return say("No scenes are installed for Project 992 yet.") }
            if setup.displays == .different, let screen = window?.screen, let index = NSScreen.screens.firstIndex(of: screen), index > 0 {
                let position = RouteSchedule().position(at: Date(), timeZone: .current, playable: Set(playable))
                var main = position.locationID
                if case .manual(let id) = setup.mode { main = id }
                mode = .manual(locationID: DisplayPlan.companion(index, of: main, playable: playable))
            }
            let stage = Stage(library: library, seed: setup.seed, mode: mode, weatherLock: setup.weatherLock, media: support.media)
            stage.director.remember(setup.memory)
            stage.director.allow(setup.policy)
            choices.look = setup.look; choices.lookIntensity = setup.lookIntensity
            choices.lensEffects = setup.lensEffects && !NSWorkspace.shared.accessibilityDisplayShouldReduceMotion
            let surface = SurfaceView(device: compositor.device)
            surface.frame = bounds
            surface.autoresizingMask = [.width, .height]
            addSubview(surface)
            self.compositor = compositor; self.stage = stage; self.surface = surface
            message = nil
            fit()
        } catch { say("This Mac's graphics could not be started.") }
    }

    override func stopAnimation() { super.stopAnimation(); tearDown() }

    override func animateOneFrame() {
        guard let stage, let surface, let compositor else { return }
        let host = CACurrentMediaTime() + animationTimeInterval
        var conditions = HostConditions()
        conditions.reduceMotion = NSWorkspace.shared.accessibilityDisplayShouldReduceMotion
        let plan = policy.plan(conditions, HostChoices(), contentFPS: 30)
        stage.tick(host: host, active: true)
        stage.sync(host: host, plan: plan, choices: choices)
        stage.draw(host: host, plan: plan, choices: choices, targets: [.init(layer: surface.metal)], everyLayer: [surface.metal],
                   compositor: compositor) { _ in 1 }
    }

    override func setFrameSize(_ size: NSSize) { super.setFrameSize(size); fit() }

    override func draw(_ rect: NSRect) {
        NSColor.black.setFill()
        rect.fill()
        guard let message else { return }
        let style: [NSAttributedString.Key: Any] = [.foregroundColor: NSColor.white, .font: NSFont.systemFont(ofSize: isPreview ? 10 : 20)]
        let size = message.size(withAttributes: style)
        message.draw(at: NSPoint(x: bounds.midX - size.width / 2, y: bounds.midY - size.height / 2), withAttributes: style)
    }

    override var hasConfigureSheet: Bool { false }

    private func fit() { surface?.fit(scale: window?.backingScaleFactor ?? 2) }
    private func say(_ text: String) { message = text; needsDisplay = true }

    private func tearDown() {
        stage?.close(picture: true)
        stage = nil
        surface?.removeFromSuperview(); surface = nil
        compositor = nil
    }

    /// Screen savers run in a container of their own, so the home folder comes from the user record.
    private static var support: SupportFolder {
        guard let home = getpwuid(getuid())?.pointee.pw_dir else { return .standard() }
        return SupportFolder(root: URL(fileURLWithPath: String(cString: home), isDirectory: true)
            .appendingPathComponent("Library/Application Support/Project992", isDirectory: true))
    }
}
