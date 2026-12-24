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

    /// Position in the arrays, with a fraction between two values.
    private func place(_ seconds: Double) -> Double {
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
            if let v = track.throttle { s.throttle = track.sample(v, media) }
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
