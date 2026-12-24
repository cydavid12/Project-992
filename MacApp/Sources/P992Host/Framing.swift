import Foundation
import P992Core

/// Where the picture goes on a display. Normalised, origin top left. The car is never stretched.
public struct Framing: Sendable, Equatable {
    public var cropX = 0.0, cropY = 0.0, cropWidth = 1.0, cropHeight = 1.0
    public var fitX = 0.0, fitY = 0.0, fitWidth = 1.0, fitHeight = 1.0

    /// Scenes are composed so that a centred 2560x1440 part of 2560x1664 is safe (Effects/settings.json, protected_crop_16x9).
    public static let smallestCrop = 1440.0 / 1664.0

    /// Fills the display by cropping as far as is safe. A more extreme shape gets a centred picture with the desktop beside it.
    public init(sourceWidth: Double, sourceHeight: Double, displayWidth: Double, displayHeight: Double) {
        guard sourceWidth > 0, sourceHeight > 0, displayWidth > 0, displayHeight > 0 else { return }
        let source = sourceWidth / sourceHeight, display = displayWidth / displayHeight
        if display >= source {
            cropHeight = max(source / display, Self.smallestCrop - 1e-6)
            fitWidth = min(1, source / cropHeight / display)
        } else {
            cropWidth = max(display / source, Self.smallestCrop - 1e-6)
            fitHeight = min(1, display / (source * cropWidth))
        }
        cropX = (1 - cropWidth) / 2; cropY = (1 - cropHeight) / 2
        fitX = (1 - fitWidth) / 2; fitY = (1 - fitHeight) / 2
    }
}

/// Part of the source picture that a patch covers. Normalised, origin top left.
public struct PatchFrame: Sendable, Equatable {
    public let x, y, width, height: Double
    /// Pixels over which each edge fades; 0 for an edge that lies on the picture's own border.
    public let left, top, right, bottom: Double

    public init?(_ event: EventSpec?, sourceWidth w: Double, sourceHeight h: Double) {
        guard let r = event?.rect, let f = event?.feather, w > 0, h > 0, Double(r.x + r.width) <= w, Double(r.y + r.height) <= h else { return nil }
        x = Double(r.x) / w; y = Double(r.y) / h; width = Double(r.width) / w; height = Double(r.height) / h
        let f0 = Double(f)
        left = r.x == 0 ? 0 : f0; top = r.y == 0 ? 0 : f0
        right = Double(r.x + r.width) == w ? 0 : f0; bottom = Double(r.y + r.height) == h ? 0 : f0
    }

    /// Weight at a point inside the patch, in pixels from its top left corner. Compositor.metal repeats this formula.
    public static func weight(x: Double, y: Double, width: Double, height: Double, edges f: PatchFrame) -> Double {
        func ramp(_ d: Double, _ f: Double) -> Double {
            guard f > 0 else { return 1 }
            let t = min(max(d / f, 0), 1)
            return t * t * (3 - 2 * t)
        }
        return ramp(x, f.left) * ramp(width - x, f.right) * ramp(y, f.top) * ramp(height - y, f.bottom)
    }
}
