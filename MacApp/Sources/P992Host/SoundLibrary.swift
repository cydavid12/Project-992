import Foundation

/// Audio/manifest.json as written by Audio/synth.py. Only the fields the app uses.
public struct SoundManifest: Codable, Sendable {
    public struct Layer: Codable, Sendable {
        public var file: String
        public var kind: String
        public var bus: String
        public var loop: Bool
        public var frames: Int
        public var bytes: Int
        public var sha256: String
        public var rpm: Double?
        public var throttle: String?
        public var blend_rpm: [Double]?
        public var ref_speed_mps: Double?
        public var energy_gain_db: Double?
    }
    public var schema: String
    public var sample_rate_hz: Int
    public var layers: [String: Layer]
}

public enum SoundError: Error, Sendable {
    case unsupportedManifest
    case unreadable(String)
}

public struct SoundLibrary: Sendable {
    public let manifest: SoundManifest
    public let clips: [SoundClip]
    public let impulseLeft: [Float], impulseRight: [Float]

    /// `folder` holds the WAV files plus manifest.json. A broken optional layer is left out; a broken engine idle is an error.
    public static func load(folder: URL) throws -> SoundLibrary {
        let data = try Data(contentsOf: folder.appendingPathComponent("manifest.json"))
        let m = try JSONDecoder().decode(SoundManifest.self, from: data)
        guard m.schema == "p992.audio.manifest/1", m.sample_rate_hz == 48_000 else { throw SoundError.unsupportedManifest }
        var clips: [SoundClip] = []
        var il: [Float] = [], ir: [Float] = []
        for (id, layer) in m.layers.sorted(by: { $0.key < $1.key }) {
            guard !layer.file.contains("/"), !layer.file.hasPrefix("."),
                  let wav = try? WAV.read(folder.appendingPathComponent(layer.file)),
                  wav.sampleRate == m.sample_rate_hz, wav.left.count == layer.frames else { continue }
            if layer.kind == "impulse_response" {
                let g = Float(pow(10, -(layer.energy_gain_db ?? 0) / 20))
                il = wav.left.map { $0 * g }; ir = wav.right.map { $0 * g }
                continue
            }
            let bus: SoundBus = layer.bus == "engine" ? .engine : layer.bus == "weather" ? .weather : .environment
            clips.append(SoundClip(id: id, bus: bus, loops: layer.loop, left: wav.left, right: wav.right))
        }
        guard clips.contains(where: { $0.id == "engine_idle" }) else { throw SoundError.unreadable("engine_idle") }
        return SoundLibrary(manifest: m, clips: clips, impulseLeft: il, impulseRight: ir)
    }
}

enum WAV {
    struct Sound { var sampleRate: Int; var left: [Float]; var right: [Float] }

    /// Little-endian PCM, 16 or 24 bit, one or two channels.
    static func read(_ url: URL) throws -> Sound {
        let d = try Data(contentsOf: url, options: .mappedIfSafe)
        let bad = SoundError.unreadable(url.lastPathComponent)
        return try d.withUnsafeBytes { (b: UnsafeRawBufferPointer) in
            func u16(_ i: Int) -> Int { Int(b[i]) | Int(b[i + 1]) << 8 }
            func u32(_ i: Int) -> Int { u16(i) | u16(i + 2) << 16 }
            func tag(_ i: Int) -> String { String(decoding: b[i..<(i + 4)], as: UTF8.self) }
            guard b.count > 44, tag(0) == "RIFF", tag(8) == "WAVE" else { throw bad }
            var at = 12, channels = 0, rate = 0, bits = 0
            while at + 8 <= b.count {
                let size = u32(at + 4), body = at + 8
                if tag(at) == "fmt ", size >= 16, body + 16 <= b.count {
                    channels = u16(body + 2); rate = u32(body + 4); bits = u16(body + 14)
                } else if tag(at) == "data" {
                    guard channels == 1 || channels == 2, bits == 16 || bits == 24 else { throw bad }
                    let width = bits / 8, stride = width * channels
                    let frames = min(size, b.count - body) / stride
                    let scale = 1 / Float(1 << (bits - 1))
                    var l = [Float](repeating: 0, count: frames), r = l
                    for f in 0..<frames {
                        for c in 0..<channels {
                            let p = body + f * stride + c * width
                            let v = width == 3
                                ? Int32(bitPattern: UInt32(b[p]) << 8 | UInt32(b[p + 1]) << 16 | UInt32(b[p + 2]) << 24) >> 8
                                : Int32(Int16(bitPattern: UInt16(b[p]) | UInt16(b[p + 1]) << 8))
                            if c == 0 { l[f] = Float(v) * scale } else { r[f] = Float(v) * scale }
                        }
                    }
                    return Sound(sampleRate: rate, left: l, right: channels == 2 ? r : l)
                }
                at = body + size + (size & 1)
            }
            throw bad
        }
    }
}
