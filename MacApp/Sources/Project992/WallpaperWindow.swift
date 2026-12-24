import AppKit
import Metal
import P992Host
import P992Mac
import QuartzCore

/// Sits above the ordinary wallpaper and below the Finder's icons, on every Space, and never takes a click.
@MainActor
final class WallpaperWindow: NSWindow {
    let surface: SurfaceView
    let displayID: CGDirectDisplayID
    /// View shift with the pointer on this display.
    var parallax = PointerParallax()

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

    /// Pointer on this display, -1 to 1 from the middle with y downwards; nil when it is on another one.
    var pointer: (x: Double, y: Double)? {
        let p = NSEvent.mouseLocation, f = frame
        guard f.contains(p), f.width > 0, f.height > 0 else { return nil }
        return ((p.x - f.midX) / f.width * 2, (f.midY - p.y) / f.height * 2)
    }

    var isShowing: Bool { occlusionState.contains(.visible) }

    func place(on screen: NSScreen) {
        setFrame(screen.frame, display: false)
        surface.fit(scale: screen.backingScaleFactor)
        orderFrontRegardless()
    }
}
