import CoreVideo
import Metal
import QuartzCore

/// Mirrors `Uniforms` in Compositor.metal.
struct CompositorUniforms {
    var cropOrigin = SIMD2<Float>(0, 0)
    var cropSize = SIMD2<Float>(1, 1)
    var fitOrigin = SIMD2<Float>(0, 0)
    var fitSize = SIMD2<Float>(1, 1)
    var sourcePixels = SIMD2<Float>(2560, 1664)
    var outputPixels = SIMD2<Float>(2560, 1664)
    var rainDrift = SIMD2<Float>(0, 1)
    var patchOrigin = SIMD2<Float>(0, 0)
    var patchSize = SIMD2<Float>(1, 1)
    /// Set by `draw` from the picture itself.
    var patchPixels = SIMD2<Float>(2560, 1664)
    var patchFeather = SIMD4<Float>(0, 0, 0, 0)
    var exposure: Float = 1
    var opacity: Float = 1
    var time: Float = 0
    var rainDensity: Float = 0
    var frame: UInt32 = 0
    var fullRange: UInt32 = 0
}

/// One decoded picture as Metal textures. The CoreVideo wrappers must outlive GPU use.
struct FrameTextures: @unchecked Sendable {
    let serial: Int
    let frameIndex: Int
    let size: CGSize
    let fullRange: Bool
    let luma: MTLTexture
    let chroma: MTLTexture
    let depth: MTLTexture?
    let carMask: MTLTexture?
    fileprivate let keepAlive: [CVMetalTexture]
}

enum CompositorError: Error { case noDevice, noShader }

/// One device, queue and pipeline shared by every display.
@MainActor
final class Compositor {
    static let layerFormat = MTLPixelFormat.bgr10a2Unorm
    let device: MTLDevice
    private let queue: MTLCommandQueue
    private let pipeline: MTLRenderPipelineState
    private var cache: CVMetalTextureCache?
    private let blank: MTLTexture

    init() throws {
        guard let device = MTLCreateSystemDefaultDevice(), let queue = device.makeCommandQueue() else {
            throw CompositorError.noDevice
        }
        guard let url = Bundle.main.url(forResource: "Compositor", withExtension: "metal"),
              let source = try? String(contentsOf: url, encoding: .utf8) else { throw CompositorError.noShader }
        let library = try device.makeLibrary(source: source, options: nil)
        let d = MTLRenderPipelineDescriptor()
        d.label = "P992 compositor"
        d.vertexFunction = library.makeFunction(name: "p992_vertex")
        d.fragmentFunction = library.makeFunction(name: "p992_fragment")
        d.colorAttachments[0].pixelFormat = Self.layerFormat
        // Premultiplied "over", so a new picture can rise above the held one.
        d.colorAttachments[0].isBlendingEnabled = true
        d.colorAttachments[0].sourceRGBBlendFactor = .one
        d.colorAttachments[0].sourceAlphaBlendFactor = .one
        d.colorAttachments[0].destinationRGBBlendFactor = .oneMinusSourceAlpha
        d.colorAttachments[0].destinationAlphaBlendFactor = .oneMinusSourceAlpha
        pipeline = try device.makeRenderPipelineState(descriptor: d)

        let t = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .r8Unorm, width: 1, height: 1, mipmapped: false)
        t.usage = .shaderRead
        guard let blank = device.makeTexture(descriptor: t) else { throw CompositorError.noDevice }
        blank.replace(region: MTLRegionMake2D(0, 0, 1, 1), mipmapLevel: 0, withBytes: [UInt8(0)], bytesPerRow: 1)
        self.device = device; self.queue = queue; self.blank = blank
        CVMetalTextureCacheCreate(kCFAllocatorDefault, nil, device, nil, &cache)
    }

    func textures(color: CVPixelBuffer, depth: CVPixelBuffer?, carMask: CVPixelBuffer?, serial: Int, frameIndex: Int) -> FrameTextures? {
        guard let y = plane(color, 0, .r16Unorm), let c = plane(color, 1, .rg16Unorm) else { return nil }
        let d = depth.flatMap { plane($0, 0, .r16Unorm) }
        let m = carMask.flatMap { plane($0, 0, .r16Unorm) }
        return FrameTextures(
            serial: serial, frameIndex: frameIndex,
            size: CGSize(width: CVPixelBufferGetWidth(color), height: CVPixelBufferGetHeight(color)),
            fullRange: CVPixelBufferGetPixelFormatType(color) == kCVPixelFormatType_420YpCbCr10BiPlanarFullRange,
            luma: y.1, chroma: c.1, depth: d?.1, carMask: m?.1, keepAlive: [y.0, c.0] + [d?.0, m?.0].compactMap { $0 })
    }

    private func plane(_ b: CVPixelBuffer, _ index: Int, _ format: MTLPixelFormat) -> (CVMetalTexture, MTLTexture)? {
        guard let cache else { return nil }
        var out: CVMetalTexture?
        CVMetalTextureCacheCreateTextureFromImage(kCFAllocatorDefault, cache, b, nil, format,
                                                  CVPixelBufferGetWidthOfPlane(b, index), CVPixelBufferGetHeightOfPlane(b, index),
                                                  index, &out)
        guard let out, let t = CVMetalTextureGetTexture(out) else { return nil }
        return (out, t)
    }

    /// Returns false when no drawable was free; the previous picture simply stays up.
    /// Pictures are drawn in order, the first at the back. A patch takes depth and car mask from the loop picture under it.
    func draw(_ pictures: [(frame: FrameTextures, uniforms: CompositorUniforms, under: FrameTextures?)], in layer: CAMetalLayer, at present: CFTimeInterval) -> Bool {
        guard let drawable = layer.nextDrawable(), let commands = queue.makeCommandBuffer() else { return false }
        let pass = MTLRenderPassDescriptor()
        pass.colorAttachments[0].texture = drawable.texture
        pass.colorAttachments[0].loadAction = .clear
        pass.colorAttachments[0].clearColor = MTLClearColor(red: 0, green: 0, blue: 0, alpha: 0)
        pass.colorAttachments[0].storeAction = .store
        guard let e = commands.makeRenderCommandEncoder(descriptor: pass) else { return false }
        e.setRenderPipelineState(pipeline)
        for (frame, uniforms, under) in pictures {
            var u = uniforms
            let side = under ?? frame
            u.patchPixels = SIMD2(Float(frame.size.width), Float(frame.size.height))
            if side.depth == nil || side.carMask == nil { u.rainDensity = 0 }     // a live layer never draws without its masks
            u.fullRange = frame.fullRange ? 1 : 0
            e.setFragmentBytes(&u, length: MemoryLayout<CompositorUniforms>.stride, index: 0)
            e.setFragmentTexture(frame.luma, index: 0)
            e.setFragmentTexture(frame.chroma, index: 1)
            e.setFragmentTexture(side.depth ?? blank, index: 2)
            e.setFragmentTexture(side.carMask ?? blank, index: 3)
            e.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 3)
        }
        e.endEncoding()
        let frames = pictures.map(\.frame) + pictures.compactMap(\.under)
        commands.addCompletedHandler { @Sendable _ in withExtendedLifetime(frames) {} }
        commands.present(drawable, atTime: present)
        commands.commit()
        return true
    }

    func flushCache() {
        if let cache { CVMetalTextureCacheFlush(cache, 0) }
    }
}
