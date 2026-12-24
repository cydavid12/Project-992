import Foundation

/// Everything audible about the current moment, taken from the clip's motion track and the weather sample.
public struct SoundScene: Sendable {
    public var rpm = 960.0
    /// 0 lifted, 1 full load.
    public var throttle = 0.0
    public var speed = 0.0
    public var roadWetness = 0.0
    /// 0...1 rain intensity; ignored under a roof.
    public var rain = 0.0
    public var windSpeed = 0.0
    public var gear = 1
    /// 0 outside ... 1 fully enclosed.
    public var tunnel = 0.0
    public var locationID = ""
    public init() {}
}

/// Turns a scene into mixer targets. Call about 30 times a second with elapsed seconds.
public struct SoundDirector: Sendable {
    private struct EngineLayer { let id: String; let rpm: Double; let blend: [Double]; let throttle: String }
    private let engine: [EngineLayer]
    private var gear = 1
    private var cut = 0.0, blip = 0.0
    private var loadTime = 0.0, sinceTicks = 0.0
    private var firstEnable = 1.0
    /// One-shot layers of the sound manifest, the only names a cue can start.
    public let oneShots: Set<String>
    private var cueGain: [String: Float] = [:]
    private var cued: [String] = []

    public init(manifest: SoundManifest) {
        engine = manifest.layers.compactMap { id, l in
            guard l.kind == "engine", let rpm = l.rpm, rpm > 0, let b = l.blend_rpm, b.count == 4 else { return nil }
            return EngineLayer(id: id, rpm: rpm, blend: b, throttle: l.throttle ?? "any")
        }.sorted { $0.id < $1.id }
        oneShots = Set(manifest.layers.filter { !$0.value.loop && $0.value.kind != "impulse_response" }.keys)
    }

    /// Starts a one-shot with the next `targets`, for an event's sound or the engine start. False when the installed sounds
    /// have no layer of that name: the event then stays silent.
    @discardableResult
    public mutating func cue(_ name: String, gain: Double = 1) -> Bool {
        guard oneShots.contains(name), gain.isFinite else { return false }
        cueGain[name] = Float(min(2, max(0, gain)))
        if !cued.contains(name) { cued.append(name) }
        return true
    }

    /// Call when the user unmutes for the first time: the mix opens gently over a few seconds.
    public mutating func beginQuietly() { firstEnable = 0 }

    public mutating func targets(for s: SoundScene, elapsed: Double, volume: Double, muted: Bool,
                                 levels: (engine: Double, weather: Double, ambience: Double),
                                 audible: Bool) -> (MixTargets, triggers: [String]) {
        var t = MixTargets()
        let dt = min(max(elapsed, 0), 0.25)
        let on = audible && !muted
        if on { firstEnable = min(1, firstEnable + dt / 4) }

        // Gear changes: a short torque interruption going up, a restrained blip going down.
        if s.gear != gear {
            if s.gear > gear { cut = 0.09 } else if s.speed > 2 { blip = 0.18 }
            gear = s.gear
        }
        cut = max(0, cut - dt); blip = max(0, blip - dt)
        let throttle = min(1, max(0, s.throttle) + (blip > 0 ? 0.35 : 0))
        let rpm = min(max(s.rpm, 600), 9300)
        let torque = cut > 0 ? pow(10, -7.0 / 20) : 1

        let onLoad = Self.smooth(0.08, 0.45, throttle)
        for l in engine {
            var g = Self.trapezoid(rpm, l.blend)
            switch l.throttle {
            case "on": g *= onLoad.squareRoot()
            case "off": g *= (1 - onLoad).squareRoot()
            default: break
            }
            t.gain[l.id] = Float(g * torque * (0.72 + 0.28 * throttle))
            t.rate[l.id] = Float(rpm / l.rpm)
        }

        let v = max(0, s.speed), ref = 22.0
        let open = 1 - min(max(s.tunnel, 0), 1)
        let wet = min(max(s.roadWetness, 0), 1)
        // Tyre noise is silent at a standstill, so a red light leaves idle, rain and the street.
        t.gain["road_dry"] = Float(min(1.4, pow(v / ref, 1.5)) * (1 - 0.6 * wet))
        t.gain["road_wet"] = Float(min(1.4, pow(v / ref, 1.8)) * wet.squareRoot())
        t.gain["wind"] = Float(min(1.3, pow(v / ref, 2.2) * 0.8 + 0.35 * min(1, s.windSpeed / 12) * open))
        t.rate["road_dry"] = Float(min(1.25, max(0.8, 0.85 + 0.15 * v / ref)))

        let rain = min(max(s.rain, 0), 1)
        let heavy = Self.smooth(0.35, 0.85, rain)
        t.gain["rain_light"] = Float(rain.squareRoot() * (1 - heavy).squareRoot() * open)
        t.gain["rain_heavy"] = Float(heavy.squareRoot() * open)

        let bed: String
        switch s.locationID {
        case "tokyo", "nocturne", "new-york", "miami", "dubai": bed = "amb_city"
        case "amalfi": bed = "amb_coast"
        default: bed = "amb_nature"
        }
        for id in ["amb_city", "amb_coast", "amb_nature"] { t.gain[id] = id == bed ? Float(open.squareRoot()) : 0 }
        t.gain["amb_tunnel"] = Float((1 - open).squareRoot())
        for id in oneShots { t.gain[id] = cueGain[id] ?? 1 }

        // A cue that arrives while nothing is audible is dropped, not played late.
        var fire = cued
        cued = []
        if throttle > 0.5 { loadTime = min(120, loadTime + dt) }
        sinceTicks += dt
        if v < 0.2, loadTime > 30, sinceTicks > 240 {    // cooling metal, only when stopped after sustained load
            fire.append("evt_heat_ticks"); cueGain["evt_heat_ticks"] = nil; t.gain["evt_heat_ticks"] = 1; loadTime = 0; sinceTicks = 0
        }

        t.bus = [Float(levels.engine), Float(levels.weather), Float(levels.ambience)]
        t.master = on ? Float(volume * (0.35 + 0.65 * firstEnable)) : 0
        t.tunnel = Float(1 - open)
        return (t, on ? fire : [])
    }

    static func smooth(_ a: Double, _ b: Double, _ x: Double) -> Double {
        let t = min(max((x - a) / (b - a), 0), 1)
        return t * t * (3 - 2 * t)
    }

    /// Equal-power shoulders: neighbouring layers always sum to constant energy.
    static func trapezoid(_ x: Double, _ b: [Double]) -> Double {
        if x <= b[0] || x >= b[3] { return x <= b[0] && b[0] == 0 ? 1 : 0 }
        if x < b[1] { return sin((x - b[0]) / (b[1] - b[0]) * .pi / 2) }
        if x > b[2] { return cos((x - b[2]) / (b[3] - b[2]) * .pi / 2) }
        return 1
    }
}
