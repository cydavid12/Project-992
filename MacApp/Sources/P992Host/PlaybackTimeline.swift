import Foundation

/// The one timeline every display and the audio mixer read.
/// Host seconds come from the non-sleeping clock; timeline seconds stop while paused.
/// Clip ranges are half-open, so a join never shows one frame twice.
public struct PlaybackTimeline: Sendable {
    public struct Clip: Sendable, Equatable {
        public let serial: Int
        public let segmentID: String
        /// Timeline second at which the clip becomes visible.
        public let start: Double
        /// Media second shown at `start` (non-zero when joining a clip part way through).
        public let mediaStart: Double
        public let mediaEnd: Double
        public let frameDuration: Double
        public var end: Double { start + (mediaEnd - mediaStart) }

        init(serial: Int, segmentID: String, start: Double, mediaStart: Double, mediaEnd: Double, frameDuration: Double) {
            self.serial = serial; self.segmentID = segmentID; self.start = start
            self.mediaStart = mediaStart; self.mediaEnd = mediaEnd; self.frameDuration = frameDuration
        }
        /// A patch, which lies beside the row of clips and not in it.
        init?(patch key: Int, segmentID: String, start: Double, frames: Int, frameDuration: Double) {
            guard frames > 0, frameDuration > 0 else { return nil }
            self.init(serial: -1 - key, segmentID: segmentID, start: start, mediaStart: 0, mediaEnd: Double(frames) * frameDuration,
                      frameDuration: frameDuration)
        }
    }

    public private(set) var clips: [Clip] = []
    public private(set) var isRunning = false
    private var anchorHost = 0.0
    private var anchorTime = 0.0
    private var nextSerial = 1

    public init() {}

    public func time(atHost host: Double) -> Double {
        isRunning ? anchorTime + max(0, host - anchorHost) : anchorTime
    }

    /// Nil while paused, because no host time corresponds to a future timeline second.
    public func host(forTime time: Double) -> Double? {
        isRunning ? anchorHost + (time - anchorTime) : nil
    }

    /// `host` may lie slightly in the future so players can be started on a shared instant.
    public mutating func start(atHost host: Double) {
        guard !isRunning else { return }
        anchorHost = host
        isRunning = true
    }

    public mutating func pause(atHost host: Double) {
        guard isRunning else { return }
        var frozen = time(atHost: host)
        // Freeze on an exact frame so resuming cannot skip or repeat one.
        if let clip = clip(at: frozen) {
            let frame = ((frozen - clip.start) / clip.frameDuration + 1e-6).rounded(.down)
            frozen = clip.start + frame * clip.frameDuration
        }
        anchorTime = frozen
        isRunning = false
    }

    /// Drops everything. The timeline second stays where it is.
    public mutating func reset() {
        clips.removeAll()
    }

    /// Follows the last clip directly; `time` is used only when there is none.
    @discardableResult
    public mutating func append(segmentID: String, mediaStart: Double = 0, mediaEnd: Double,
                                frameDuration: Double, startingAt time: Double) -> Clip? {
        guard mediaEnd > mediaStart, frameDuration > 0, mediaEnd.isFinite, mediaStart >= 0 else { return nil }
        let clip = Clip(serial: nextSerial, segmentID: segmentID, start: clips.last?.end ?? time,
                        mediaStart: mediaStart, mediaEnd: mediaEnd, frameDuration: frameDuration)
        nextSerial += 1
        clips.append(clip)
        return clip
    }

    /// Ends the clip early, on a frame boundary, so that something else can follow at about `time`. Later clips are dropped.
    public mutating func cut(serial: Int, at time: Double) {
        guard let i = clips.firstIndex(where: { $0.serial == serial }) else { return }
        let c = clips[i]
        clips.removeSubrange((i + 1)...)
        guard time < c.end else { return }
        let frames = max(1, ((time - c.start) / c.frameDuration).rounded())
        clips[i] = Clip(serial: c.serial, segmentID: c.segmentID, start: c.start, mediaStart: c.mediaStart,
                        mediaEnd: min(c.mediaEnd, c.mediaStart + frames * c.frameDuration), frameDuration: c.frameDuration)
    }

    public func clip(at time: Double) -> Clip? {
        clips.first { time >= $0.start && time < $0.end }
    }

    public func mediaTime(at time: Double, in clip: Clip) -> Double {
        min(max(clip.mediaStart + time - clip.start, clip.mediaStart), clip.mediaEnd - clip.frameDuration)
    }

    public func next(after clip: Clip) -> Clip? {
        guard let i = clips.firstIndex(of: clip), i + 1 < clips.count else { return nil }
        return clips[i + 1]
    }

    /// Removes a queued successor, for example after a manual destination change. The visible clip is kept.
    public mutating func dropClips(after clip: Clip) {
        clips.removeAll { $0.start >= clip.end - 1e-9 && $0.serial != clip.serial }
    }

    public mutating func retireClips(before time: Double) {
        clips.removeAll { $0.end <= time }
    }

    /// A clip that failed to decode after being queued.
    public mutating func remove(serial: Int) {
        clips.removeAll { $0.serial == serial }
    }
}
