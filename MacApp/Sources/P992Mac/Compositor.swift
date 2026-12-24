import CoreGraphics
import CoreVideo
import Foundation
import Metal
import P992Core
import P992Host
import QuartzCore

/// One decoded picture as Metal textures. The CoreVideo wrappers must outlive GPU use.
package struct FrameTextures: @unchecked Sendable {
    package let serial: Int
    package let frameIndex: Int
    package let size: CGSize
    let fullRange: Bool
    let luma: MTLTexture
    let chroma: MTLTexture
    let depth: MTLTexture?
    let carMask: MTLTexture?
    fileprivate let keepAlive: [CVMetalTexture]
}

package enum CompositorError: Error { case noDevice, noShader }

/// One device, queue and pipeline shared by every display.
@MainActor
package final class Compositor {
    package static let layerFormat = MTLPixelFormat.bgr10a2Unorm
    package let device: MTLDevice
    private let queue: MTLCommandQueue
    private let pipeline: MTLRenderPipelineState
    private var cache: CVMetalTextureCache?
    private let blank: MTLTexture
    /// Stands in while no look is chosen; the shader does not read it then.
    private let blankTable: MTLTexture
    /// The same picture into a 16-bit file instead of a window.
    private let photoPipeline: MTLRenderPipelineState
    private static let photoFormat = MTLPixelFormat.rgba16Unorm
    private var table: (look: Look, texture: MTLTexture)?

    /// - Parameter shader: Compositor.metal inside the app or the screen saver.
    package init(shader: URL?) throws {
        guard let device = MTLCreateSystemDefaultDevice(), let queue = device.makeCommandQueue() else {
            throw CompositorError.noDevice
        }
        guard let shader, let source = try? String(contentsOf: shader, encoding: .utf8) else { throw CompositorError.noShader }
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
        d.colorAttachments[0].pixelFormat = Self.photoFormat
        photoPipeline = try device.makeRenderPipelineState(descriptor: d)

        let t = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .r8Unorm, width: 1, height: 1, mipmapped: false)
        t.usage = .shaderRead
        guard let blank = device.makeTexture(descriptor: t) else { throw CompositorError.noDevice }
        blank.replace(region: MTLRegionMake2D(0, 0, 1, 1), mipmapLevel: 0, withBytes: [UInt8(0)], bytesPerRow: 1)
        let t3 = MTLTextureDescriptor()
        t3.textureType = .type3D; t3.pixelFormat = .rgba16Unorm; t3.usage = .shaderRead
        guard let blankTable = device.makeTexture(descriptor: t3) else { throw CompositorError.noDevice }
        self.device = device; self.queue = queue; self.blank = blank; self.blankTable = blankTable
        CVMetalTextureCacheCreate(kCFAllocatorDefault, nil, device, nil, &cache)
    }

    package func textures(color: CVPixelBuffer, depth: CVPixelBuffer?, carMask: CVPixelBuffer?, serial: Int, frameIndex: Int) -> FrameTextures? {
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

    /// The colour table of a look, made once and kept while that look is chosen.
    private func lookTexture(_ look: Look) -> MTLTexture? {
        if let table, table.look == look { return table.texture }
        guard let values = LookTable(look)?.values else { table = nil; return nil }
        let n = LookTable.size, d = MTLTextureDescriptor()
        d.textureType = .type3D; d.pixelFormat = .rgba16Unorm; d.width = n; d.height = n; d.depth = n; d.usage = .shaderRead
        guard let t = device.makeTexture(descriptor: d) else { return nil }
        values.withUnsafeBytes {
            t.replace(region: MTLRegionMake3D(0, 0, 0, n, n, n), mipmapLevel: 0, slice: 0, withBytes: $0.baseAddress!,
                      bytesPerRow: n * 8, bytesPerImage: n * n * 8)
        }
        table = (look, t)
        return t
    }

    /// Pictures are drawn in order, the first at the back. A patch takes depth and car mask from the loop picture under it.
    package typealias Layer = (frame: FrameTextures, uniforms: CompositorUniforms, under: FrameTextures?)

    private func encode(_ pictures: [Layer], look: Look, with state: MTLRenderPipelineState, into target: MTLTexture, _ commands: MTLCommandBuffer) -> Bool {
        let pass = MTLRenderPassDescriptor()
        pass.colorAttachments[0].texture = target
        pass.colorAttachments[0].loadAction = .clear
        pass.colorAttachments[0].clearColor = MTLClearColor(red: 0, green: 0, blue: 0, alpha: 0)
        pass.colorAttachments[0].storeAction = .store
        guard let e = commands.makeRenderCommandEncoder(descriptor: pass) else { return false }
        e.setRenderPipelineState(state)
        let table = pictures.isEmpty ? nil : lookTexture(look)
        for (frame, uniforms, under) in pictures {
            var u = uniforms
            let side = under ?? frame
            u.patchPixels = SIMD2(Float(frame.size.width), Float(frame.size.height))
            if side.depth == nil || side.carMask == nil { u.rainDensity = 0 }     // a live layer never draws without its masks
            if side.depth == nil { u.parallax = SIMD2(0, 0) }
            if table == nil { u.lookIntensity = 0 }
            u.fullRange = frame.fullRange ? 1 : 0
            e.setFragmentBytes(&u, length: MemoryLayout<CompositorUniforms>.stride, index: 0)
            e.setFragmentTexture(frame.luma, index: 0)
            e.setFragmentTexture(frame.chroma, index: 1)
            e.setFragmentTexture(side.depth ?? blank, index: 2)
            e.setFragmentTexture(side.carMask ?? blank, index: 3)
            e.setFragmentTexture(table ?? blankTable, index: 4)
            e.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 3)
        }
        e.endEncoding()
        return true
    }

    /// Returns false when no drawable was free; the previous picture simply stays up.
    package func draw(_ pictures: [Layer], look: Look = .natural, in layer: CAMetalLayer, at present: CFTimeInterval) -> Bool {
        guard let drawable = layer.nextDrawable(), let commands = queue.makeCommandBuffer(),
              encode(pictures, look: look, with: pipeline, into: drawable.texture, commands) else { return false }
        let frames = pictures.map(\.frame) + pictures.compactMap(\.under)
        commands.addCompletedHandler { @Sendable _ in withExtendedLifetime(frames) {} }
        commands.present(drawable, atTime: present)
        commands.commit()
        return true
    }

    /// The same layers at the picture's own full size, 16 bit per channel. Waits for the GPU, a few hundredths of a second.
    package func photo(_ pictures: [Layer], look: Look, width: Int, height: Int, space: CGColorSpace) -> CGImage? {
        let d = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: Self.photoFormat, width: width, height: height, mipmapped: false)
        d.usage = .renderTarget; d.storageMode = .private
        let row = width * 8
        guard width > 0, height > 0, let target = device.makeTexture(descriptor: d),
              let buffer = device.makeBuffer(length: row * height, options: .storageModeShared),
              let commands = queue.makeCommandBuffer(), encode(pictures, look: look, with: photoPipeline, into: target, commands),
              let blit = commands.makeBlitCommandEncoder() else { return nil }
        blit.copy(from: target, sourceSlice: 0, sourceLevel: 0, sourceOrigin: MTLOrigin(x: 0, y: 0, z: 0),
                  sourceSize: MTLSize(width: width, height: height, depth: 1), to: buffer, destinationOffset: 0,
                  destinationBytesPerRow: row, destinationBytesPerImage: row * height)
        blit.endEncoding()
        commands.commit()
        withExtendedLifetime(pictures) { commands.waitUntilCompleted() }
        guard commands.status == .completed, let provider = CGDataProvider(data: Data(bytes: buffer.contents(), count: row * height) as CFData) else { return nil }
        let info = CGBitmapInfo(rawValue: CGImageAlphaInfo.noneSkipLast.rawValue | CGBitmapInfo.byteOrder16Little.rawValue)
        return CGImage(width: width, height: height, bitsPerComponent: 16, bitsPerPixel: 64, bytesPerRow: row, space: space, bitmapInfo: info,
                       provider: provider, decode: nil, shouldInterpolate: false, intent: .defaultIntent)
    }

    package func flushCache() {
        if let cache { CVMetalTextureCacheFlush(cache, 0) }
    }
}
