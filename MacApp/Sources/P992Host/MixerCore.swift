import Foundation

public enum SoundBus: Int, Sendable, CaseIterable { case engine, weather, environment }

public struct SoundClip: Sendable {
    public let id: String
    public let bus: SoundBus
    public let loops: Bool
    public let left: [Float]
    public let right: [Float]
    public init(id: String, bus: SoundBus, loops: Bool, left: [Float], right: [Float]) {
        self.id = id; self.bus = bus; self.loops = loops; self.left = left; self.right = right
    }
}

/// What the controller wants to hear. The audio thread glides to it, so every change is click-free.
public struct MixTargets: Sendable {
    public var gain: [String: Float] = [:]
    public var rate: [String: Float] = [:]
    public var bus: [Float] = [1, 1, 1]
    public var master: Float = 0
    /// 0 outside, 1 deep inside a tunnel.
    public var tunnel: Float = 0
    public init() {}
}

/// One mixer, one clock, one stereo master. Portable so the shipping code can be exercised off the Mac.
/// Control calls come from one thread; `render` runs on the audio thread and never allocates or waits.
public final class MixerCore: @unchecked Sendable {
    private struct Voice {
        let bus: Int, loops: Bool, frames: Int
        let left: UnsafeMutablePointer<Float>, right: UnsafeMutablePointer<Float>
        var position = 0.0
        var gain: Float = 0, rate: Float = 1
        var playing: Bool
    }
    private struct Goal { var gain: Float = 0; var rate: Float = 1; var trigger = 0 }

    public static let ceiling: Float = 0.7079          // -3 dBFS leaves room for inter-sample peaks below -2 dBTP
    private static let chunk = 64

    public let sampleRate: Double
    private let index: [String: Int]
    private let voices: UnsafeMutablePointer<Voice>
    private let goals: UnsafeMutablePointer<Goal>      // written under `lock`
    private let live: UnsafeMutablePointer<Goal>       // audio thread copy
    private let count: Int
    private let lock = NSLock()
    private var busGoal: (Float, Float, Float) = (1, 1, 1)
    private var masterGoal: Float = 0, tunnelGoal: Float = 0

    // audio thread state
    private var busLive: (Float, Float, Float) = (1, 1, 1)
    private var busNow: (Float, Float, Float) = (1, 1, 1)
    private var masterLive: Float = 0, masterNow: Float = 0
    private var tunnelLive: Float = 0, tunnelNow: Float = 0
    private let mix: UnsafeMutablePointer<Float>, held: UnsafeMutablePointer<Float>, send: UnsafeMutablePointer<Float>
    private var fill = MixerCore.chunk
    private var need: Float = 1, boundary: Float = 1, nextBoundary: Float = 1
    private let convolver: Convolver?
    private let convIn: UnsafeMutablePointer<Float>, wetL: UnsafeMutablePointer<Float>, wetR: UnsafeMutablePointer<Float>
    private var convFill = 0
    private var convActive = false
    private var quietBlocks = 0
    private let smooth: Float, gainStep: Float, tunnelStep: Float

    public init(clips: [SoundClip], impulse: (left: [Float], right: [Float])?, sampleRate: Double) {
        self.sampleRate = sampleRate
        count = clips.count
        voices = .allocate(capacity: max(1, clips.count))
        goals = .allocate(capacity: max(1, clips.count)); goals.initialize(repeating: Goal(), count: max(1, clips.count))
        live = .allocate(capacity: max(1, clips.count)); live.initialize(repeating: Goal(), count: max(1, clips.count))
        var map: [String: Int] = [:]
        for (i, c) in clips.enumerated() {
            let frames = min(c.left.count, c.right.count)
            // Three wrapped guard samples let the interpolator read across the loop point.
            let l = UnsafeMutablePointer<Float>.allocate(capacity: frames + 4)
            let r = UnsafeMutablePointer<Float>.allocate(capacity: frames + 4)
            for k in 0..<(frames + 4) {
                let s = k - 1
                let inside = s >= 0 && s < frames
                let w = frames > 0 ? ((s % frames) + frames) % frames : 0
                l[k] = inside || (c.loops && frames > 0) ? c.left[w] : 0
                r[k] = inside || (c.loops && frames > 0) ? c.right[w] : 0
            }
            (voices + i).initialize(to: Voice(bus: c.bus.rawValue, loops: c.loops, frames: frames,
                                              left: l, right: r, playing: c.loops && frames > 0))
            map[c.id] = i
        }
        index = map
        func zeros(_ n: Int) -> UnsafeMutablePointer<Float> {
            let p = UnsafeMutablePointer<Float>.allocate(capacity: n); p.initialize(repeating: 0, count: n); return p
        }
        mix = zeros(Self.chunk * 2); held = zeros(Self.chunk * 2); send = zeros(Self.chunk)
        convIn = zeros(Convolver.block); wetL = zeros(Convolver.block); wetR = zeros(Convolver.block)
        convolver = impulse.map { Convolver(left: $0.left, right: $0.right, maximumSeconds: 2.0, sampleRate: sampleRate) }
        let dt = Float(Double(Self.chunk) / sampleRate)
        smooth = 1 - expf(-dt / 0.05)
        gainStep = dt / 0.06                            // master: 60 ms ramp for mute, pause and sleep
        tunnelStep = dt / 0.5                           // tunnel acoustics arrive over half a second
    }

    deinit {
        for i in 0..<count { voices[i].left.deallocate(); voices[i].right.deallocate() }
        voices.deallocate(); goals.deallocate(); live.deallocate()
        for p in [mix, held, send, convIn, wetL, wetR] { p.deallocate() }
    }

    // MARK: control side

    public func set(_ t: MixTargets) {
        lock.lock(); defer { lock.unlock() }
        for (id, i) in index {
            goals[i].gain = Self.clean(t.gain[id] ?? 0, 0...2)
            goals[i].rate = Self.clean(t.rate[id] ?? 1, 0.25...4)
        }
        busGoal = (Self.clean(t.bus[0], 0...1), Self.clean(t.bus[1], 0...1), Self.clean(t.bus[2], 0...1))
        masterGoal = Self.clean(t.master, 0...1)
        tunnelGoal = Self.clean(t.tunnel, 0...1)
    }

    /// Starts a one-shot. Retriggering restarts it only once the previous one has finished.
    public func trigger(_ id: String) {
        guard let i = index[id] else { return }
        lock.lock(); goals[i].trigger &+= 1; lock.unlock()
    }

    private static func clean(_ v: Float, _ r: ClosedRange<Float>) -> Float {
        v.isFinite ? min(max(v, r.lowerBound), r.upperBound) : r.lowerBound
    }

    // MARK: audio thread

    public func render(left: UnsafeMutablePointer<Float>, right: UnsafeMutablePointer<Float>, frames: Int) {
        for i in 0..<frames {
            if fill == Self.chunk { nextChunk(); fill = 0 }
            // One chunk of look-ahead: both ends of this gain line are low enough for the chunk's own peak.
            let g = boundary + (nextBoundary - boundary) * Float(fill) / Float(Self.chunk)
            left[i] = held[fill * 2] * g
            right[i] = held[fill * 2 + 1] * g
            fill += 1
        }
    }

    private func pullTargets() {
        guard lock.try() else { return }                // contended: keep the last targets for one more chunk
        for i in 0..<count {
            if goals[i].trigger != live[i].trigger, !voices[i].loops, !voices[i].playing {
                voices[i].playing = voices[i].frames > 0
                voices[i].position = 0
                voices[i].gain = goals[i].gain          // its own attack is already shaped
            }
            live[i] = goals[i]
        }
        busLive = busGoal; masterLive = masterGoal; tunnelLive = tunnelGoal
        lock.unlock()
    }

    private func nextChunk() {
        let n = Self.chunk
        held.update(from: mix, count: n * 2)
        boundary = nextBoundary
        let heldNeed = need
        pullTargets()

        mix.update(repeating: 0, count: n * 2)
        send.update(repeating: 0, count: n)
        let bus0 = busNow
        busNow.0 += (busLive.0 - busNow.0) * smooth
        busNow.1 += (busLive.1 - busNow.1) * smooth
        busNow.2 += (busLive.2 - busNow.2) * smooth
        let master0 = masterNow
        masterNow += min(max(masterLive - masterNow, -gainStep), gainStep)
        let tunnel0 = tunnelNow
        tunnelNow += min(max(tunnelLive - tunnelNow, -tunnelStep), tunnelStep)

        if master0 > 0 || masterNow > 0 {
            for i in 0..<count where voices[i].playing {
                let b0: Float, b1: Float
                switch voices[i].bus {
                case 0: b0 = bus0.0; b1 = busNow.0
                case 1: b0 = bus0.1; b1 = busNow.1
                default: b0 = bus0.2; b1 = busNow.2
                }
                renderVoice(i, busStart: b0, busEnd: b1, frames: n)
            }
            addTunnel(from: tunnel0, to: tunnelNow, frames: n)
        }

        var peak: Float = 0
        let inv = 1 / Float(n)
        for k in 0..<n {
            // Squared fader law: fine control at the quiet end and a true zero.
            let m = master0 + (masterNow - master0) * Float(k) * inv
            let g = m * m
            mix[k * 2] *= g; mix[k * 2 + 1] *= g
            peak = max(peak, abs(mix[k * 2]), abs(mix[k * 2 + 1]))
        }
        need = peak > Self.ceiling ? Self.ceiling / peak : 1
        nextBoundary = min(min(heldNeed, need), nextBoundary + 0.01)     // slow release
    }

    private func renderVoice(_ i: Int, busStart: Float, busEnd: Float, frames n: Int) {
        let goal = live[i]
        let g0 = voices[i].gain * busStart
        if voices[i].loops { voices[i].gain += (goal.gain - voices[i].gain) * smooth }
        if goal.gain == 0, voices[i].gain < 1e-5 { voices[i].gain = 0 }
        let g1 = voices[i].gain * busEnd
        let r0 = voices[i].rate
        voices[i].rate += (goal.rate - voices[i].rate) * smooth
        let r1 = voices[i].rate
        let length = Double(voices[i].frames)
        if g0 == 0 && g1 == 0 {                         // keep the phase running so a returning layer is continuous
            var p = voices[i].position + Double(r0 + r1) * 0.5 * Double(n)
            if p >= length {
                if voices[i].loops { p = p.truncatingRemainder(dividingBy: length) } else { voices[i].playing = false; p = 0 }
            }
            voices[i].position = p
            return
        }
        let l = voices[i].left, r = voices[i].right, inv = 1 / Float(n)
        // Rain stops at the portal, so only the car and road excite the bore.
        let sends = voices[i].bus != SoundBus.weather.rawValue
        var p = voices[i].position
        for k in 0..<n {
            let a = Float(k) * inv
            let g = g0 + (g1 - g0) * a
            let base = Int(p), f = Float(p - Double(base))
            let x = Self.hermite(l + base, f) * g, y = Self.hermite(r + base, f) * g
            mix[k * 2] += x; mix[k * 2 + 1] += y
            if sends { send[k] += (x + y) * 0.5 }
            p += Double(r0 + (r1 - r0) * a)
            if p >= length {
                if voices[i].loops { p -= length } else { voices[i].playing = false; p = 0; break }
            }
        }
        voices[i].position = p
    }

    /// Four-point interpolation; `s` points one sample before the read position.
    @inline(__always)
    private static func hermite(_ s: UnsafePointer<Float>, _ f: Float) -> Float {
        let c1 = 0.5 * (s[2] - s[0])
        let c2 = s[0] - 2.5 * s[1] + 2 * s[2] - 0.5 * s[3]
        let c3 = 0.5 * (s[3] - s[0]) + 1.5 * (s[1] - s[2])
        return ((c3 * f + c2) * f + c1) * f + s[1]
    }

    private func addTunnel(from t0: Float, to t1: Float, frames n: Int) {
        guard let convolver else { return }
        if t0 > 0 || t1 > 0 {
            if !convActive { convolver.reset(); convActive = true; convFill = 0
                wetL.update(repeating: 0, count: Convolver.block); wetR.update(repeating: 0, count: Convolver.block) }
            quietBlocks = 0
        }
        guard convActive else { return }
        let inv = 1 / Float(n)
        for k in 0..<n {
            let t = t0 + (t1 - t0) * Float(k) * inv
            // The send closes at the mouth while the stored tail keeps decaying.
            convIn[convFill + k] = send[k] * t
            mix[k * 2] += wetL[convFill + k] * 1.1
            mix[k * 2 + 1] += wetR[convFill + k] * 1.1
        }
        convFill += n
        if convFill == Convolver.block {
            convolver.process(convIn, wetL, wetR)
            convFill = 0
            if t0 == 0 && t1 == 0 {
                quietBlocks += 1
                if Double(quietBlocks * Convolver.block) > 2.1 * sampleRate { convActive = false }
            }
        }
    }
}
