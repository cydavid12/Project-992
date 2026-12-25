// HEVC Main10 through VideoToolbox (AVAssetWriter). Built by pack_encode.py on the Mac; not compiled or run anywhere else.
//   p992-hevc encode OUT.mp4 WIDTH HEIGHT FPS MBPS MAX_MBPS KEY_INTERVAL   < P010 pictures, rows packed
//   p992-hevc check FILE.mp4                                               > JSON; decodes every picture
//   p992-hevc decode FILE.mp4 FIRST COUNT                                  > P010 pictures, rows packed
//   p992-hevc join OUT.mp4 FPS PART.mp4 ...                               pieces of one film behind each other, not encoded again
//   p992-hevc displays                                                     > JSON; true pixels of every display
import AVFoundation
import CoreGraphics
import CoreMedia
import CoreVideo
import Foundation
import VideoToolbox

func fail(_ text: String) -> Never {
    FileHandle.standardError.write(Data((text + "\n").utf8))
    exit(1)
}

/// False at a clean end of input. A partial picture is an error.
func readFully(_ p: UnsafeMutableRawPointer, _ count: Int) -> Bool {
    var done = 0
    while done < count {
        let n = read(0, p + done, count - done)
        if n < 0 && errno == EINTR { continue }
        if n < 0 { fail("reading the pictures failed: \(String(cString: strerror(errno)))") }
        if n == 0 {
            if done == 0 { return false }
            fail("the last picture is incomplete")
        }
        done += n
    }
    return true
}

func encode(_ a: [String]) {
    guard a.count == 7, let w = Int(a[1]), let h = Int(a[2]), let fps = Int32(a[3]), let mbps = Double(a[4]), let peak = Double(a[5]),
          let gop = Int(a[6]) else { fail("encode OUT WIDTH HEIGHT FPS MBPS MAX_MBPS KEY_INTERVAL") }
    let url = URL(fileURLWithPath: a[0])
    try? FileManager.default.removeItem(at: url)
    let writer: AVAssetWriter
    do { writer = try AVAssetWriter(outputURL: url, fileType: .mp4) } catch { fail("\(error)") }
    writer.shouldOptimizeForNetworkUse = true
    writer.movieTimeScale = fps * 1000
    let settings: [String: Any] = [
        AVVideoCodecKey: AVVideoCodecType.hevc, AVVideoWidthKey: w, AVVideoHeightKey: h,
        AVVideoColorPropertiesKey: [AVVideoColorPrimariesKey: AVVideoColorPrimaries_ITU_R_709_2,
                                    AVVideoTransferFunctionKey: AVVideoTransferFunction_IEC_sRGB,
                                    AVVideoYCbCrMatrixKey: AVVideoYCbCrMatrix_ITU_R_709_2],
        AVVideoCompressionPropertiesKey: [
            AVVideoProfileLevelKey: kVTProfileLevel_HEVC_Main10_AutoLevel as String,
            AVVideoAverageBitRateKey: Int(mbps * 1e6),
            kVTCompressionPropertyKey_DataRateLimits as String: [NSNumber(value: Int(peak * 1e6 / 8)), NSNumber(value: 1)],
            AVVideoMaxKeyFrameIntervalKey: gop, AVVideoAllowFrameReorderingKey: false, AVVideoExpectedSourceFrameRateKey: Int(fps),
        ] as [String: Any],
    ]
    guard writer.canApply(outputSettings: settings, forMediaType: .video) else { fail("this Mac cannot encode HEVC Main10 at \(w)x\(h)") }
    let input = AVAssetWriterInput(mediaType: .video, outputSettings: settings)
    input.expectsMediaDataInRealTime = false
    input.mediaTimeScale = fps * 1000
    let adaptor = AVAssetWriterInputPixelBufferAdaptor(assetWriterInput: input, sourcePixelBufferAttributes: [
        kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_420YpCbCr10BiPlanarVideoRange,
        kCVPixelBufferWidthKey as String: w, kCVPixelBufferHeightKey as String: h,
        kCVPixelBufferIOSurfacePropertiesKey as String: [String: Any](),
    ])
    writer.add(input)
    guard writer.startWriting() else { fail("cannot write \(url.path): \(writer.error.map { "\($0)" } ?? "?")") }
    writer.startSession(atSourceTime: .zero)
    let packed = w * h * 3
    let bytes = UnsafeMutableRawPointer.allocate(byteCount: packed, alignment: 64)
    var n: Int64 = 0
    while readFully(bytes, packed) {
        autoreleasepool {
            while !input.isReadyForMoreMediaData {
                if writer.status != .writing { fail("encoding stopped: \(writer.error.map { "\($0)" } ?? "?")") }
                usleep(2000)
            }
            var made: CVPixelBuffer?
            guard let pool = adaptor.pixelBufferPool, CVPixelBufferPoolCreatePixelBuffer(nil, pool, &made) == kCVReturnSuccess, let b = made
            else { fail("no memory for a picture") }
            CVBufferSetAttachment(b, kCVImageBufferColorPrimariesKey, kCVImageBufferColorPrimaries_ITU_R_709_2, .shouldPropagate)
            CVBufferSetAttachment(b, kCVImageBufferTransferFunctionKey, kCVImageBufferTransferFunction_sRGB, .shouldPropagate)
            CVBufferSetAttachment(b, kCVImageBufferYCbCrMatrixKey, kCVImageBufferYCbCrMatrix_ITU_R_709_2, .shouldPropagate)
            CVPixelBufferLockBaseAddress(b, [])
            var from = UnsafeRawPointer(bytes)
            for plane in 0..<2 {
                let to = CVPixelBufferGetBaseAddressOfPlane(b, plane)!, stride = CVPixelBufferGetBytesPerRowOfPlane(b, plane)
                for y in 0..<(plane == 0 ? h : h / 2) { memcpy(to + y * stride, from, w * 2); from += w * 2 }
            }
            CVPixelBufferUnlockBaseAddress(b, [])
            guard adaptor.append(b, withPresentationTime: CMTime(value: n * 1000, timescale: fps * 1000))
            else { fail("picture \(n) was refused: \(writer.error.map { "\($0)" } ?? "?")") }
        }
        n += 1
    }
    guard n > 0 else { fail("no pictures arrived") }
    input.markAsFinished()
    writer.endSession(atSourceTime: CMTime(value: n * 1000, timescale: fps * 1000))
    let done = DispatchSemaphore(value: 0)
    writer.finishWriting { done.signal() }
    done.wait()
    guard writer.status == .completed else { fail("finishing failed: \(writer.error.map { "\($0)" } ?? "?")") }
}

func check(_ path: String) async throws {
    let asset = AVURLAsset(url: URL(fileURLWithPath: path))
    guard let track = try await asset.loadTracks(withMediaType: .video).first, let format = try await track.load(.formatDescriptions).first
    else { fail("no video track") }
    let size = CMVideoFormatDescriptionGetDimensions(format)
    let code = CMFormatDescriptionGetMediaSubType(format)
    let ext = CMFormatDescriptionGetExtensions(format) as? [String: Any] ?? [:]
    func name(_ key: CFString, _ known: [(CFString, String)]) -> String {
        let v = ext[key as String] as? String ?? "missing"
        return known.first { $0.0 as String == v }?.1 ?? v
    }
    // Compressed pass: times and key frames. Decoded pass: every picture must come out in 10 bit.
    var times: [Double] = [], keys: [Int] = []
    let raw = try AVAssetReader(asset: asset), rawOut = AVAssetReaderTrackOutput(track: track, outputSettings: nil)
    raw.add(rawOut)
    guard raw.startReading() else { fail("cannot read: \(raw.error.map { "\($0)" } ?? "?")") }
    while let s = rawOut.copyNextSampleBuffer() {
        guard CMSampleBufferGetNumSamples(s) > 0 else { continue }
        let info = (CMSampleBufferGetSampleAttachmentsArray(s, createIfNecessary: false) as? [[String: Any]])?.first
        if (info?[kCMSampleAttachmentKey_NotSync as String] as? Bool ?? false) == false { keys.append(times.count) }
        times.append(CMSampleBufferGetPresentationTimeStamp(s).seconds)
    }
    guard raw.status == .completed else { fail("reading failed: \(raw.error.map { "\($0)" } ?? "?")") }
    let reader = try AVAssetReader(asset: asset)
    let out = AVAssetReaderTrackOutput(track: track, outputSettings: [
        kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_420YpCbCr10BiPlanarVideoRange])
    reader.add(out)
    guard reader.startReading() else { fail("cannot decode: \(reader.error.map { "\($0)" } ?? "?")") }
    var decoded = 0
    while let s = out.copyNextSampleBuffer() { if CMSampleBufferGetImageBuffer(s) != nil { decoded += 1 } }
    guard reader.status == .completed, decoded == times.count else { fail("\(decoded) of \(times.count) pictures decode") }
    let fourcc = String(bytes: [24, 16, 8, 0].map { UInt8((code >> UInt32($0)) & 255) }, encoding: .ascii) ?? "?"
    let bits = ext[kCMFormatDescriptionExtension_BitsPerComponent as String] as? Int
    var atom: [UInt8] = []   // hvcC byte 17 holds the luma depth minus 8; used when the extension is absent
    if let atoms = ext[kCMFormatDescriptionExtension_SampleDescriptionExtensionAtoms as String] as? [String: Any], let d = atoms["hvcC"] as? Data { atom = [UInt8](d) }
    let report: [String: Any] = [
        "codec": fourcc, "tenBit": atom.count > 17 ? Int(atom[17] & 7) + 8 == 10 : bits == 10, "width": Int(size.width), "height": Int(size.height),
        "primaries": name(kCMFormatDescriptionExtension_ColorPrimaries, [(kCMFormatDescriptionColorPrimaries_ITU_R_709_2, "bt709")]),
        "transfer": name(kCMFormatDescriptionExtension_TransferFunction, [(kCMFormatDescriptionTransferFunction_sRGB, "iec61966-2-1")]),
        "matrix": name(kCMFormatDescriptionExtension_YCbCrMatrix, [(kCMFormatDescriptionYCbCrMatrix_ITU_R_709_2, "bt709")]),
        "fullRange": ext[kCMFormatDescriptionExtension_FullRangeVideo as String] as? Bool ?? false,
        "frames": times.count, "times": times, "keys": keys,
    ]
    FileHandle.standardOutput.write(try JSONSerialization.data(withJSONObject: report))
}

/// Copies the compressed pictures of each piece, with their times moved behind the piece before.
func join(_ out: String, _ fps: Int32, _ parts: [String]) async throws {
    let url = URL(fileURLWithPath: out)
    try? FileManager.default.removeItem(at: url)
    let writer = try AVAssetWriter(outputURL: url, fileType: .mp4)
    writer.shouldOptimizeForNetworkUse = true
    writer.movieTimeScale = fps * 1000
    var input: AVAssetWriterInput?, total: Int64 = 0
    for part in parts {
        let asset = AVURLAsset(url: URL(fileURLWithPath: part))
        guard let track = try await asset.loadTracks(withMediaType: .video).first, let format = try await track.load(.formatDescriptions).first
        else { fail("no video track in \(part)") }
        if input == nil {
            let made = AVAssetWriterInput(mediaType: .video, outputSettings: nil, sourceFormatHint: format)
            made.expectsMediaDataInRealTime = false
            made.mediaTimeScale = fps * 1000
            writer.add(made)
            guard writer.startWriting() else { fail("cannot write \(out): \(writer.error.map { "\($0)" } ?? "?")") }
            writer.startSession(atSourceTime: .zero)
            input = made
        }
        let reader = try AVAssetReader(asset: asset), from = AVAssetReaderTrackOutput(track: track, outputSettings: nil)
        reader.add(from)
        guard reader.startReading() else { fail("cannot read \(part): \(reader.error.map { "\($0)" } ?? "?")") }
        while let s = from.copyNextSampleBuffer() {
            guard CMSampleBufferGetNumSamples(s) > 0 else { continue }
            // Pictures are stored in the order they are shown, so counting them gives exact times.
            var timing = CMSampleTimingInfo(duration: CMTime(value: 1000, timescale: fps * 1000),
                                            presentationTimeStamp: CMTime(value: total * 1000, timescale: fps * 1000), decodeTimeStamp: .invalid)
            var moved: CMSampleBuffer?
            guard CMSampleBufferCreateCopyWithNewTiming(allocator: nil, sampleBuffer: s, sampleTimingEntryCount: 1, sampleTimingArray: &timing,
                                                        sampleBufferOut: &moved) == noErr, let moved else { fail("picture \(total) cannot be copied") }
            while !input!.isReadyForMoreMediaData {
                if writer.status != .writing { fail("joining stopped: \(writer.error.map { "\($0)" } ?? "?")") }
                usleep(2000)
            }
            guard input!.append(moved) else { fail("picture \(total) was refused: \(writer.error.map { "\($0)" } ?? "?")") }
            total += 1
        }
        guard reader.status == .completed else { fail("reading \(part) failed") }
    }
    guard let input else { fail("no pieces") }
    input.markAsFinished()
    writer.endSession(atSourceTime: CMTime(value: total * 1000, timescale: fps * 1000))
    await writer.finishWriting()
    guard writer.status == .completed else { fail("finishing failed: \(writer.error.map { "\($0)" } ?? "?")") }
}

func decode(_ path: String, _ first: Int, _ count: Int) async throws {
    let asset = AVURLAsset(url: URL(fileURLWithPath: path))
    guard let track = try await asset.loadTracks(withMediaType: .video).first else { fail("no video track") }
    let fps = Double(try await track.load(.nominalFrameRate)).rounded()
    guard fps > 0 else { fail("no frame rate") }
    let reader = try AVAssetReader(asset: asset)
    let out = AVAssetReaderTrackOutput(track: track, outputSettings: [
        kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_420YpCbCr10BiPlanarVideoRange])
    out.alwaysCopiesSampleData = false
    reader.add(out)
    // Half a frame early and late, so that rounding cannot drop a picture; each one is then picked by its own number.
    reader.timeRange = CMTimeRange(start: CMTime(seconds: max(0, (Double(first) - 0.5) / fps), preferredTimescale: 600_000),
                                   duration: CMTime(seconds: Double(count + 1) / fps, preferredTimescale: 600_000))
    guard reader.startReading() else { fail("cannot decode: \(reader.error.map { "\($0)" } ?? "?")") }
    var next = first
    while next < first + count, let s = out.copyNextSampleBuffer() {
        guard let b = CMSampleBufferGetImageBuffer(s) else { continue }
        let n = Int((CMSampleBufferGetPresentationTimeStamp(s).seconds * fps).rounded())
        if n < next { continue }
        guard n == next else { fail("picture \(next) is missing") }
        CVPixelBufferLockBaseAddress(b, .readOnly)
        for plane in 0..<2 {
            let base = CVPixelBufferGetBaseAddressOfPlane(b, plane)!, stride = CVPixelBufferGetBytesPerRowOfPlane(b, plane)
            let bytes = CVPixelBufferGetWidth(b) * 2
            for y in 0..<CVPixelBufferGetHeightOfPlane(b, plane) { FileHandle.standardOutput.write(Data(bytes: base + y * stride, count: bytes)) }
        }
        CVPixelBufferUnlockBaseAddress(b, .readOnly)
        next += 1
    }
    guard next == first + count else { fail("only \(next - first) of \(count) pictures decode") }
}

/// The panel's own pixels, not the size macOS is set to draw. The native mode carries IOKit's kDisplayModeNativeFlag.
func displays() throws {
    var ids = [CGDirectDisplayID](repeating: 0, count: 16), count: UInt32 = 0
    guard CGGetActiveDisplayList(16, &ids, &count) == .success else { fail("macOS did not list the displays") }
    let all = [kCGDisplayShowDuplicateLowResolutionModes as String: true] as CFDictionary
    let found: [[String: Any]] = ids.prefix(Int(count)).compactMap { id in
        guard let now = CGDisplayCopyDisplayMode(id) else { return nil }
        let modes = CGDisplayCopyAllDisplayModes(id, all) as? [CGDisplayMode] ?? []
        let native = modes.filter { $0.ioFlags & 0x0200_0000 != 0 }.max { $0.pixelWidth < $1.pixelWidth }
            ?? modes.filter { $0.width == $0.pixelWidth }.max { $0.pixelWidth < $1.pixelWidth } ?? now
        return ["builtin": CGDisplayIsBuiltin(id) != 0, "main": id == CGMainDisplayID(), "native": [native.pixelWidth, native.pixelHeight],
                "drawn": [now.pixelWidth, now.pixelHeight]]
    }
    FileHandle.standardOutput.write(try JSONSerialization.data(withJSONObject: found))
}

let args = Array(CommandLine.arguments.dropFirst())
switch args.first {
case "encode": encode(Array(args.dropFirst()))
case "check" where args.count == 2: do { try await check(args[1]) } catch { fail("\(error)") }
case "decode" where args.count == 4:
    guard let first = Int(args[2]), let count = Int(args[3]), first >= 0, count > 0 else { fail("decode FILE FIRST COUNT") }
    do { try await decode(args[1], first, count) } catch { fail("\(error)") }
case "join" where args.count >= 4:
    guard let fps = Int32(args[2]), fps > 0 else { fail("join OUT FPS PART ...") }
    do { try await join(args[1], fps, Array(args.dropFirst(3))) } catch { fail("\(error)") }
case "displays" where args.count == 1: do { try displays() } catch { fail("\(error)") }
default: fail("usage: p992-hevc encode ... | check FILE | decode FILE FIRST COUNT | join OUT FPS PART ... | displays")
}
