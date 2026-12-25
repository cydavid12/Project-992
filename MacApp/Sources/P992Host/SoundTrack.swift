import Foundation
import P992Core

/// What the car does during a clip, for the mixer. Shared/schema/sound-track.schema.json; named by `layers.motionTrack`.
public struct SoundTrack: Codable, Sendable, Equatable {
    public var schema: String
    /// Values a second; the first belongs to the clip's first frame.
    public var rate: Double?
    /// Instead of `rate`: the media second of each value, increasing.
    public var time: [Double]?
    /// Optional: follows from speed and gear.
    public var rpm: [Double]?
    public var speed: [Double]
    public var throttle: [Double]?
    public var gear: [Int]?
    public var tunnel: [Double]?

    public static func load(_ url: URL) -> SoundTrack? {
        guard let data = try? Data(contentsOf: url), let t = try? JSONDecoder().decode(SoundTrack.self, from: data) else { return nil }
        return t.isValid ? t : nil
    }

    var isValid: Bool {
        let t = self, n = speed.count
        let clocked = t.time.map { v in v.count == n && t.rate == nil && zip(v, v.dropFirst()).allSatisfy { $0 < $1 } } ?? t.rate.map { $0 > 0 && $0 <= 60 } ?? false
        return t.schema == "p992.sound-track/1" && clocked && n > 0 && t.speed.allSatisfy { $0 >= 0 }
            && t.rpm.map { $0.count == n } ?? (t.gear != nil) && (t.gear?.allSatisfy { (1...Self.ratios.count).contains($0) } ?? true)
            && t.throttle.map({ $0.count == n }) ?? true && t.gear.map({ $0.count == n }) ?? true
            && t.tunnel.map({ $0.count == n }) ?? true
    }

    /// Stand-in gearbox of Motion/constants.json: animation values, not manufacturer data.
    static let ratios = [3.75, 2.38, 1.72, 1.34, 1.11, 0.96, 0.84], finalDrive = 4.54, idle = 900.0
    static let rollingRadius = 0.355

    static func rpm(speed: Double, gear: Int) -> Double {
        max(idle, speed / rollingRadius * 60 / (2 * .pi) * ratios[min(max(gear, 1), ratios.count) - 1] * finalDrive)
    }

    /// Lowest gear that keeps the engine at or below a relaxed 3800 rpm.
    static func gear(speed: Double) -> Int { (1...ratios.count).first { rpm(speed: speed, gear: $0) <= 3800 } ?? ratios.count }

    /// Stand-in pace of a loop that came without a track.
    public static let cruise = 14.0
    static let braking = 3.5, pulling = 2.8

    /// For a loop without a track file: the car slows for each of the loop's `stops`, waits and pulls away, so the engine idles
    /// and the tyres fall silent at a red light. Nil when the loop has no stops; a steady cruise is right then.
    public static func standIn(for segment: Segment) -> SoundTrack? {
        guard segment.kind.isRoad, !segment.stops.isEmpty, segment.frameRate.isValid, segment.frameCount > 0 else { return nil }
        let rate = 10.0, length = segment.duration, fps = segment.frameRate.value
        let n = max(2, Int((length * rate).rounded(.up)))
        var speed = [Double](repeating: cruise, count: n)
        for i in 0..<n {
            let t = Double(i) / rate
            for stop in segment.stops {
                let a = Double(stop.start) / fps, b = Double(stop.end) / fps
                // The loop repeats, so a stop also acts across the seam.
                for turn in segment.kind == .loop ? [-length, 0, length] : [0] {
                    let before = a + turn - t, after = t - (b + turn)
                    let v = before > 0 ? braking * before : after > 0 ? pulling * after : 0
                    speed[i] = min(speed[i], v)
                }
            }
        }
        let gears = speed.map(gear(speed:))
        let throttle = speed.indices.map { i -> Double in
            let slope = (speed[min(i + 1, n - 1)] - speed[max(i - 1, 0)]) * rate / Double(min(i + 1, n - 1) - max(i - 1, 0))
            return speed[i] < 0.05 ? 0 : min(1, max(0, 0.22 + slope / 4.5))
        }
        return SoundTrack(schema: "p992.sound-track/1", rate: rate, time: nil, rpm: nil, speed: speed, throttle: throttle, gear: gears, tunnel: nil)
    }

    /// The clip's own track, or the stand-in for a loop with stops.
    public static func track(for segment: Segment, folder: URL) -> SoundTrack? {
        own(for: segment, folder: folder) ?? standIn(for: segment)
    }

    /// Only the clip's own track file: real speeds, for the odometer and the corner display.
    public static func own(for segment: Segment, folder: URL) -> SoundTrack? {
        segment.layers.motionTrack?.path.flatMap { try? RelativePath.resolve($0, under: folder) }.flatMap(load)
    }

    /// Load from the change of speed, for a track that gives none: cruising at 0.22, lifted when slowing.
    private func load(_ seconds: Double) -> Double {
        let v = sample(speed, seconds)
        guard v > 0.05 else { return 0 }
        return min(1, max(0, 0.22 + (sample(speed, seconds + 0.25) - sample(speed, max(0, seconds - 0.25))) / 0.5 / 4.5))
    }

    /// Position in the arrays, with a fraction between two values.
    func place(_ seconds: Double) -> Double {
        guard let time else { return min(max(seconds * (rate ?? 1), 0), Double(speed.count - 1)) }
        guard let after = time.firstIndex(where: { $0 > seconds }) else { return Double(time.count - 1) }
        return after == 0 ? 0 : Double(after - 1) + (seconds - time[after - 1]) / (time[after] - time[after - 1])
    }

    private func sample(_ values: [Double], _ seconds: Double) -> Double {
        let x = place(seconds), i = Int(x)
        let j = min(i + 1, values.count - 1)
        return values[i] + (values[j] - values[i]) * (x - Double(i))
    }

    /// Without a track: a steady cruise at the loops' average pace.
    public static func scene(for show: ShowClip, track: SoundTrack?, media: Double) -> SoundScene {
        var s = SoundScene()
        s.locationID = show.locationID
        s.rpm = 2700; s.speed = 14; s.throttle = 0.25; s.gear = 4
        s.tunnel = show.enclosure(atMedia: media)
        if let track {
            s.speed = track.sample(track.speed, media)
            s.throttle = track.throttle.map { track.sample($0, media) } ?? track.load(media)
            if let v = track.tunnel { s.tunnel = track.sample(v, media) }
            if let g = track.gear { s.gear = g[Int(track.place(media))] }
            s.rpm = track.rpm.map { track.sample($0, media) } ?? rpm(speed: s.speed, gear: s.gear)
        }
        switch show.weather {
        case .rain?: s.rain = 0.45; s.roadWetness = 0.9
        case .heavyRain?, .storm?: s.rain = 0.9; s.roadWetness = 1; s.windSpeed = 6
        case .wet?: s.roadWetness = 0.7
        case .snow?: s.roadWetness = 0.3; s.windSpeed = 3
        case .dust?: s.windSpeed = 7
        default: s.windSpeed = 2
        }
        return s
    }
}
