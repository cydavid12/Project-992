import AppKit
import Metal
import QuartzCore

/// A view that shows the compositor's picture and never takes a click.
@MainActor
package final class SurfaceView: NSView {
    package let metal = CAMetalLayer()

    package init(device: MTLDevice) {
        super.init(frame: .zero)
        metal.device = device
        metal.pixelFormat = Compositor.layerFormat
        metal.framebufferOnly = true
        metal.isOpaque = false
        metal.colorspace = CGColorSpace(name: CGColorSpace.sRGB)
        layer = metal                                       // set before wantsLayer: this view hosts its own layer
        wantsLayer = true
    }
    package required init?(coder: NSCoder) { nil }

    package override func hitTest(_ point: NSPoint) -> NSView? { nil }

    package func fit(scale: CGFloat) {
        guard let size = superview?.bounds.size ?? window?.frame.size, size.width > 0 else { return }
        metal.contentsScale = scale
        metal.frame = CGRect(origin: .zero, size: size)
        metal.drawableSize = CGSize(width: (size.width * scale).rounded(), height: (size.height * scale).rounded())
    }
}
