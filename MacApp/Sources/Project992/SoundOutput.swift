import AVFoundation
import P992Host

/// Connects the portable mixer to the current output device. Exists only while sound is switched on.
@MainActor
final class SoundOutput {
    private let engine = AVAudioEngine()
    private let mixer: MixerCore
    private var director: SoundDirector
    private var observer: NSObjectProtocol?

    init(folder: URL) throws {
        let sounds = try SoundLibrary.load(folder: folder)
        let rate = Double(sounds.manifest.sample_rate_hz)
        let mixer = MixerCore(clips: sounds.clips, impulse: sounds.impulseLeft.isEmpty ? nil : (sounds.impulseLeft, sounds.impulseRight),
                              sampleRate: rate)
        self.mixer = mixer
        director = SoundDirector(manifest: sounds.manifest)
        director.beginQuietly()
        guard let format = AVAudioFormat(standardFormatWithSampleRate: rate, channels: 2) else { throw SoundError.unsupportedManifest }
        let source = Self.node(mixer, format)
        engine.attach(source)
        engine.connect(source, to: engine.mainMixerNode, format: format)
        try engine.start()
        // Headphones plugged in or an output changed: the engine stops itself and has to be started again.
        observer = NotificationCenter.default.addObserver(forName: .AVAudioEngineConfigurationChange, object: engine, queue: .main) { [weak self] _ in
            MainActor.assumeIsolated { try? self?.engine.start() }
        }
    }

    /// Outside the main actor, because the block runs on the audio thread.
    private nonisolated static func node(_ mixer: MixerCore, _ format: AVAudioFormat) -> AVAudioSourceNode {
        AVAudioSourceNode(format: format) { _, _, frames, list in
            let buffers = UnsafeMutableAudioBufferListPointer(list)
            guard buffers.count == 2, let l = buffers[0].mData?.assumingMemoryBound(to: Float.self),
                  let r = buffers[1].mData?.assumingMemoryBound(to: Float.self) else { return kAudioUnitErr_FormatNotSupported }
            mixer.render(left: l, right: r, frames: Int(frames))
            return noErr
        }
    }

    func update(_ scene: SoundScene, elapsed: Double, volume: Double, levels: (engine: Double, weather: Double, ambience: Double), audible: Bool) {
        let (targets, events) = director.targets(for: scene, elapsed: elapsed, volume: volume, muted: false, levels: levels, audible: audible)
        mixer.set(targets)
        events.forEach(mixer.trigger)
    }

    /// Starts a one-shot with the next update. A name the installed sounds do not have is ignored.
    func cue(_ name: String, gain: Double) { director.cue(name, gain: gain) }

    /// Fades out in 60 ms, then releases the device.
    func close() {
        mixer.set(MixTargets())
        if let observer { NotificationCenter.default.removeObserver(observer) }
        observer = nil
        let engine = engine
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.2) { engine.stop() }
    }
}
