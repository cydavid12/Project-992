import Foundation
import P992Core

/// The compositor's constants for one picture. Mirrors `Uniforms` in Compositor.metal byte for byte; the layout is tested on Linux.
public struct CompositorUniforms: Sendable {
    public var cropOrigin = SIMD2<Float>(0, 0)
    public var cropSize = SIMD2<Float>(1, 1)
    public var fitOrigin = SIMD2<Float>(0, 0)
    public var fitSize = SIMD2<Float>(1, 1)
    public var sourcePixels = SIMD2<Float>(2560, 1664)
    public var outputPixels = SIMD2<Float>(2560, 1664)
    public var rainDrift = SIMD2<Float>(0, 1)
    public var patchOrigin = SIMD2<Float>(0, 0)
    public var patchSize = SIMD2<Float>(1, 1)
    /// Set by the compositor from the picture itself.
    public var patchPixels = SIMD2<Float>(2560, 1664)
    public var patchFeather = SIMD4<Float>(0, 0, 0, 0)
    public var exposure: Float = 1
    public var opacity: Float = 1
    public var time: Float = 0
    public var rainDensity: Float = 0
    public var frame: UInt32 = 0
    public var fullRange: UInt32 = 0
    /// Shift of the far distance by the pointer, in picture widths and heights.
    public var parallax = SIMD2<Float>(0, 0)
    /// Sun in the picture: x, y, strength, unused.
    public var flare = SIMD4<Float>(0, 0, 0, 0)
    /// x, y, radius in picture heights, strength.
    public var drops: (SIMD4<Float>, SIMD4<Float>, SIMD4<Float>, SIMD4<Float>, SIMD4<Float>, SIMD4<Float>) = (.zero, .zero, .zero, .zero, .zero, .zero)
    public var fog: Float = 0
    /// 0 without a look.
    public var lookIntensity: Float = 0
    public var dropCount: UInt32 = 0
    public var lookSize: UInt32 = UInt32(LookTable.size)

    public init() {}

    /// Everything about the display and the frame; effects are off.
    public init(framing f: Framing, sourceWidth: Double, sourceHeight: Double, displayWidth: Double, displayHeight: Double, frame: Int) {
        func pair(_ x: Double, _ y: Double) -> SIMD2<Float> { SIMD2(Float(x), Float(y)) }
        cropOrigin = pair(f.cropX, f.cropY); cropSize = pair(f.cropWidth, f.cropHeight)
        fitOrigin = pair(f.fitX, f.fitY); fitSize = pair(f.fitWidth, f.fitHeight)
        sourcePixels = pair(sourceWidth, sourceHeight); outputPixels = pair(displayWidth, displayHeight)
        self.frame = UInt32(truncatingIfNeeded: frame)
    }

    public mutating func set(_ lens: LensFrame) {
        flare = SIMD4(Float(lens.flareX), Float(lens.flareY), Float(lens.flare), 0)
        fog = Float(lens.fog)
        let d = (0..<LensState.mostDrops).map { i -> SIMD4<Float> in
            guard i < lens.drops.count else { return .zero }
            let d = lens.drops[i]
            return SIMD4(Float(d.x), Float(d.y), Float(d.radius), Float(d.strength))
        }
        drops = (d[0], d[1], d[2], d[3], d[4], d[5])
        dropCount = UInt32(min(lens.drops.count, LensState.mostDrops))
    }

    public mutating func set(_ place: PatchFrame, opacity share: Double) {
        opacity *= Float(share)
        patchOrigin = SIMD2(Float(place.x), Float(place.y)); patchSize = SIMD2(Float(place.width), Float(place.height))
        patchFeather = SIMD4(Float(place.left), Float(place.top), Float(place.right), Float(place.bottom))
    }
}
