import Foundation
import P992Core

/// What the car does during a clip, for the mixer. Shared/schema/sound-track.schema.json; named by `layers.motionTrack`.
public struct SoundTrack: Codable, Sendable, Equatable {
    public var schema: String
    public var rate: Double
    public var rpm: [Double]
    public var speed: [Double]
    public var throttle: [Double]?
    public var gear: [Int]?
    public var tunnel: [Double]?

    public static func load(_ url: URL) -> SoundTrack? {
        guard let data = try? Data(contentsOf: url), let t = try? JSONDecoder().decode(SoundTrack.self, from: data) else { return nil }
        let n = t.rpm.count
        guard t.schema == "p992.sound-track/1", t.rate > 0, t.rate <= 60, n > 0, t.speed.count == n,
              t.throttle.map({ $0.count == n }) ?? true, t.gear.map({ $0.count == n }) ?? true,
              t.tunnel.map({ $0.count == n }) ?? true else { return nil }
        return t
    }

    private func sample(_ values: [Double], _ seconds: Double) -> Double {
        let x = min(max(seconds * rate, 0), Double(values.count - 1)), i = Int(x)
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
            s.rpm = track.sample(track.rpm, media)
            s.speed = track.sample(track.speed, media)
            if let v = track.throttle { s.throttle = track.sample(v, media) }
            if let v = track.tunnel { s.tunnel = track.sample(v, media) }
            if let g = track.gear { s.gear = g[min(max(Int(media * track.rate), 0), g.count - 1)] }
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
