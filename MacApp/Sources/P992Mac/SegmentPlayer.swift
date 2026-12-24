import AVFoundation
import CoreVideo
import P992Core
import P992Host

enum PlayerError: Error { case notPlayable, timedOut }

/// One video file driven by the shared host clock. The file's own sound is never used.
@MainActor
private final class Track {
    let player: AVPlayer
    let item: AVPlayerItem
    let output: AVPlayerItemVideoOutput
    private(set) var last: CVPixelBuffer?
    /// Media second of `last`.
    private(set) var lastMedia = -Double.infinity
    private var closed = false

    init(url: URL) {
        item = AVPlayerItem(asset: AVURLAsset(url: url, options: [AVURLAssetPreferPreciseDurationAndTimingKey: true]))
        output = AVPlayerItemVideoOutput(pixelBufferAttributes: [
            kCVPixelBufferPixelFormatTypeKey as String: Int(kCVPixelFormatType_420YpCbCr10BiPlanarVideoRange),
            kCVPixelBufferMetalCompatibilityKey as String: true,
        ])
        output.suppressesPlayerRendering = true
        item.add(output)
        item.preferredForwardBufferDuration = 2            // bounded: never cache decoded minutes
        player = AVPlayer(playerItem: item)
        player.isMuted = true
        player.automaticallyWaitsToMinimizeStalling = false
        player.actionAtItemEnd = .pause
        player.preventsDisplaySleepDuringVideoPlayback = false
        player.sourceClock = CMClockGetHostTimeClock()
    }

    func prepare(at media: Double) async throws {
        let asset = item.asset
        guard try await asset.load(.isPlayable), try await !asset.loadTracks(withMediaType: .video).isEmpty else {
            throw PlayerError.notPlayable
        }
        let deadline = ContinuousClock.now + .seconds(8)
        while item.status != .readyToPlay || player.status != .readyToPlay {
            if item.status == .failed || player.status == .failed || closed { throw item.error ?? PlayerError.notPlayable }
            guard ContinuousClock.now < deadline else { throw PlayerError.timedOut }
            try await Task.sleep(for: .milliseconds(20))
        }
        for t in item.tracks where t.assetTrack?.mediaType == .audio { t.isEnabled = false }
        await seek(to: media)
        guard !closed else { throw PlayerError.notPlayable }
        _ = await player.preroll(atRate: 1)
    }

    func seek(to media: Double) async {
        _ = await player.seek(to: Self.time(media), toleranceBefore: .zero, toleranceAfter: .zero)
    }

    func start(media: Double, host: Double) {
        player.setRate(1, time: Self.time(media), atHostTime: Self.time(host))
    }

    func buffer(media: Double) -> CVPixelBuffer? {
        let t = Self.time(media)
        var shown = CMTime.invalid
        if output.hasNewPixelBuffer(forItemTime: t), let b = output.copyPixelBuffer(forItemTime: t, itemTimeForDisplay: &shown) {
            last = b
            lastMedia = shown.isNumeric ? shown.seconds : media
        }
        return last
    }

    func close() {
        closed = true
        player.pause()
        item.remove(output)
        player.replaceCurrentItem(with: nil)
        last = nil
    }

    static func time(_ s: Double) -> CMTime { CMTime(seconds: s, preferredTimescale: 90_000) }
}

/// A clip on the timeline: the picture plus the optional side files live effects need.
@MainActor
final class SegmentPlayer {
    enum State { case loading, ready, playing, failed }

    let clip: PlaybackTimeline.Clip
    let segment: Segment
    /// The clip's own speed track; nil when the pack has none.
    let ownTrack: SoundTrack?
    /// For the mixer: the same, or a stand-in for a loop with stops.
    let sound: SoundTrack?
    private let color: Track
    private var depth: Track?
    private var mask: Track?
    private(set) var state = State.loading
    private var cached: FrameTextures?

    init(clip: PlaybackTimeline.Clip, segment: Segment, folder: URL, wantSideData: Bool) throws {
        guard let path = segment.media.path else { throw PlayerError.notPlayable }
        self.clip = clip; self.segment = segment
        ownTrack = SoundTrack.own(for: segment, folder: folder)
        sound = ownTrack ?? SoundTrack.standIn(for: segment)
        color = Track(url: try RelativePath.resolve(path, under: folder))
        // The pointer shift needs depth alone, live rain needs both.
        if wantSideData, let d = segment.layers.depth?.path, let depthURL = try? RelativePath.resolve(d, under: folder) {
            depth = Track(url: depthURL)
            mask = segment.layers.vehicleMask?.path.flatMap { try? RelativePath.resolve($0, under: folder) }.map { Track(url: $0) }
        }
    }

    var hasDepth: Bool { depth != nil }

    func prepare() async {
        do {
            try await color.prepare(at: clip.mediaStart)
            if let depth {
                do {
                    try await depth.prepare(at: clip.mediaStart)
                    try await mask?.prepare(at: clip.mediaStart)
                } catch {                                  // optional layer: drop it, keep the picture
                    dropSideData()
                }
            }
            if state == .loading { state = .ready }
        } catch {
            state = .failed
        }
    }

    func dropSideData() {
        depth?.close(); mask?.close(); depth = nil; mask = nil
    }

    private var tracks: [Track] { [color, depth, mask].compactMap { $0 } }

    func start(media: Double, host: Double) {
        guard state != .failed else { return }
        for t in tracks { t.start(media: media, host: host) }
        state = .playing
    }

    func pause(media: Double) {
        for t in tracks { t.player.pause() }
        if state == .playing { state = .ready }
        let held = tracks
        Task { for t in held { await t.seek(to: media) } }
    }

    /// Whether the picture last returned really belongs to this second, give or take one frame.
    func isOnTime(media: Double) -> Bool { abs(color.lastMedia - media) < 1.5 * clip.frameDuration }

    var hasFailed: Bool { state == .failed || color.item.status == .failed }

    /// Every display asks for the same frame index and gets the same decoded textures.
    func textures(media: Double, using compositor: Compositor) -> FrameTextures? {
        let index = Int(media / clip.frameDuration + 1e-6)
        if let cached, cached.frameIndex == index { return cached }
        // Ask for the middle of the frame so rounding can never select a neighbour.
        let t = (Double(index) + 0.5) * clip.frameDuration
        guard let picture = color.buffer(media: t) else { return cached }
        cached = compositor.textures(color: picture, depth: depth?.buffer(media: t), carMask: mask?.buffer(media: t),
                                     serial: clip.serial, frameIndex: index) ?? cached
        return cached
    }

    func close() {
        for t in tracks { t.close() }
        cached = nil
    }
}
