import AppKit
import Metal
import P992Host
import QuartzCore

/// Sits above the ordinary wallpaper and below the Finder's icons, on every Space, and never takes a click.
@MainActor
final class WallpaperWindow: NSWindow {
    let surface: SurfaceView
    let displayID: CGDirectDisplayID

    init(screen: NSScreen, displayID: CGDirectDisplayID, device: MTLDevice) {
        self.displayID = displayID
        surface = SurfaceView(device: device)
        super.init(contentRect: screen.frame, styleMask: .borderless, backing: .buffered, defer: false)
        isReleasedWhenClosed = false
        level = NSWindow.Level(rawValue: Int(CGWindowLevelForKey(.desktopWindow)))
        collectionBehavior = [.canJoinAllSpaces, .stationary, .ignoresCycle, .fullScreenNone]
        ignoresMouseEvents = true
        isOpaque = false
        backgroundColor = .clear
        hasShadow = false
        hidesOnDeactivate = false
        canHide = false
        isExcludedFromWindowsMenu = true
        animationBehavior = .none
        setAccessibilityElement(false)
        contentView = surface
        place(on: screen)
    }

    override var canBecomeKey: Bool { false }
    override var canBecomeMain: Bool { false }
    /// AppKit would otherwise push the window below the menu bar.
    override func constrainFrameRect(_ frameRect: NSRect, to screen: NSScreen?) -> NSRect { frameRect }

    var isShowing: Bool { occlusionState.contains(.visible) }

    func place(on screen: NSScreen) {
        setFrame(screen.frame, display: false)
        surface.fit(scale: screen.backingScaleFactor)
        orderFrontRegardless()
    }
}

final class SurfaceView: NSView {
    let metal = CAMetalLayer()

    init(device: MTLDevice) {
        super.init(frame: .zero)
        metal.device = device
        metal.pixelFormat = Compositor.layerFormat
        metal.framebufferOnly = true
        metal.isOpaque = false
        metal.colorspace = CGColorSpace(name: CGColorSpace.sRGB)
        layer = metal                                       // set before wantsLayer: this view hosts its own layer
        wantsLayer = true
    }
    required init?(coder: NSCoder) { nil }

    override func hitTest(_ point: NSPoint) -> NSView? { nil }

    func fit(scale: CGFloat) {
        guard let size = superview?.bounds.size ?? window?.frame.size, size.width > 0 else { return }
        metal.contentsScale = scale
        metal.frame = CGRect(origin: .zero, size: size)
        metal.drawableSize = CGSize(width: (size.width * scale).rounded(), height: (size.height * scale).rounded())
    }
}
