import Foundation
import P992Core

/// What sits on or in front of the lens in one frame. All zero draws nothing.
public struct LensFrame: Sendable, Equatable {
    public struct Drop: Sendable, Equatable {
        /// Centre in the picture, 0...1 from the top left, and radius in picture heights.
        public var x, y, radius: Double
        /// 0...1
        public var strength: Double
    }
    /// At most `LensState.mostDrops`.
    public var drops: [Drop] = []
    /// Share of the picture's edge that turns to mist, 0...`LensState.mostFog`.
    public var fog = 0.0
    public var flareX = 0.0, flareY = 0.0
    /// 0...`LensState.mostFlare`
    public var flare = 0.0
    public init() {}
    public var isEmpty: Bool { drops.isEmpty && fog == 0 && flare == 0 }
}

public struct LensInput: Sendable {
    /// The switch in Settings, Reduce Motion and the power plan together.
    public var enabled = false
    public var weather: WeatherKind?
    public var locationID = ""
    /// 0 open, 1 inside a tunnel.
    public var enclosure = 0.0
    /// Tunnel clips name no weather; the last known one then holds until the portal.
    public var inTransit = false
    public var month = 1
    public var sun: (x: Double, y: Double, strength: Double)?
    /// `bakedEffects` of the clip. An effect that is already in the picture is not drawn twice.
    public var baked: [String] = []
    public init() {}
}

/// Rare drops in rain, a light breath of fog in the cold and a gentle flare. It runs on playing time only, so a paused picture
/// keeps still.
public struct LensState: Sendable {
    public static let mostDrops = 6, mostFog = 0.12, mostFlare = 0.30
    static let coldPlaces: Set<String> = ["norway", "iceland", "swiss-alps"]
    static let coldMonths: Set<Int> = [10, 11, 12, 1, 2, 3, 4]

    private struct Falling: Sendable { let x, y, radius, born, life, slide: Double }
    private var random: StableRandom
    private var time = 0.0
    private var falling: [Falling] = []
    private var nextDrop: Double?
    private var breath: (from: Double, peak: Double)?
    private var nextBreath: Double?
    private var weather: WeatherKind?
    private var flare = LensFrame()
    public private(set) var frame = LensFrame()

    public init(seed: UInt64) { random = StableRandom(seed: seed ^ 0x4C45_4E53) }

    /// - Parameter elapsed: seconds of playing time since the last call; 0 while paused.
    public mutating func step(_ i: LensInput, elapsed: Double) -> LensFrame {
        guard i.enabled else { clear(); return frame }
        guard elapsed > 0 else { return frame }
        if elapsed > 2 { clear() }                                                  // sleep or a covered desktop
        let dt = min(elapsed, 0.25)
        time += dt
        if !i.inTransit || i.enclosure > 0.5 { weather = i.weather }

        // Drops: about one in 16 s of rain, one in 8 s of heavy rain, none under a roof.
        let pause: Double?
        switch weather {
        case .rain?: pause = 16
        case .heavyRain?, .storm?: pause = 8
        default: pause = nil
        }
        falling.removeAll { time - $0.born >= $0.life }
        if let pause, i.enclosure < 0.3, !i.baked.contains("lens-drops") {
            let due = nextDrop ?? time + random.uniform(in: 0.3...1) * pause
            nextDrop = due
            if time >= due {
                nextDrop = time + random.uniform(in: 0.5...1.5) * pause
                if falling.count < Self.mostDrops { falling.append(drop()) }
            }
        } else { nextDrop = nil }

        // Breath of fog: every four to eight minutes in the cold, gone after about 12 s.
        let cold = weather == .snow || (Self.coldPlaces.contains(i.locationID) && Self.coldMonths.contains(i.month) && pause == nil)
        if cold, i.enclosure < 0.3, !i.baked.contains("lens-fog") {
            let due = nextBreath ?? time + random.uniform(in: 40...200)
            nextBreath = due
            if time >= due {
                breath = (time, random.uniform(in: 0.5...1) * Self.mostFog)
                nextBreath = time + random.uniform(in: 240...480)
            }
        } else { nextBreath = nil }

        var f = LensFrame()
        f.drops = falling.map { d in
            let age = time - d.born
            return .init(x: d.x, y: d.y + d.slide * age, radius: d.radius,
                         strength: SoundDirector.smooth(0, 0.12, age) * (1 - SoundDirector.smooth(d.life - 4, d.life, age)))
        }
        if let b = breath {
            let age = time - b.from
            if age >= 12 { breath = nil } else { f.fog = b.peak * SoundDirector.smooth(0, 2.5, age) * (1 - SoundDirector.smooth(3.5, 12, age)) }
        }
        // The flare follows the sun at once but brightens and fades over a moment.
        var goal = 0.0
        if let sun = i.sun, !i.baked.contains("lens-flare") {
            goal = Self.mostFlare * Num.clamp01(sun.strength) * (1 - Num.clamp01(i.enclosure))
            flare.flareX = sun.x; flare.flareY = sun.y
        }
        flare.flare += (goal - flare.flare) * (1 - exp(-dt / 0.3))
        if goal == 0, flare.flare < 0.002 { flare.flare = 0 }
        f.flare = flare.flare; f.flareX = flare.flareX; f.flareY = flare.flareY
        frame = f
        return f
    }

    private mutating func clear() {
        falling = []; nextDrop = nil; breath = nil; nextBreath = nil; flare = LensFrame(); weather = nil
        frame = LensFrame()
    }

    /// Anywhere but over the car, which fills the lower middle of the picture.
    private mutating func drop() -> Falling {
        let side = random.uniform() < 0.65
        let x = side ? (random.uniform() < 0.5 ? random.uniform(in: 0.03...0.24) : random.uniform(in: 0.76...0.97)) : random.uniform(in: 0.24...0.76)
        let y = side ? random.uniform(in: 0.08...0.80) : random.uniform(in: 0.06...0.30)
        let radius = random.uniform(in: 0.010...0.028)
        // Only a large drop is heavy enough to creep down the glass.
        return Falling(x: x, y: y, radius: radius, born: time, life: random.uniform(in: 9...16), slide: radius > 0.020 ? 0.004 : 0)
    }
}

/// A small shift of the view with the pointer. The camera appears to move, so the road at the car stays put, far things move one
/// way and near things the other. Without a depth layer nothing moves.
public struct PointerParallax: Sendable, Equatable {
    /// Largest shift of the far distance, in picture widths: 9 pixels of 2560.
    public static let most = 0.0035
    /// Distance from the camera to the car in metres; what is there does not move. Compositor.metal repeats it.
    public static let focus = 7.0
    static let settle = 0.35

    public private(set) var x = 0.0, y = 0.0
    public init() {}

    /// - Parameters:
    ///   - pointer: position on this display from -1 to 1, nil when the pointer is elsewhere: the view returns to the middle.
    ///   - allowed: the switch, a depth layer, no Reduce Motion, no power saving.
    public mutating func step(pointer: (x: Double, y: Double)?, allowed: Bool, elapsed: Double) {
        guard allowed else { x = 0; y = 0; return }
        let k = 1 - exp(-min(max(elapsed, 0), 0.25) / Self.settle)
        let goal = pointer.map { (Num.clamp($0.x, -1, 1) * Self.most, Num.clamp($0.y, -1, 1) * Self.most / 2) } ?? (0, 0)
        x += (goal.0 - x) * k; y += (goal.1 - y) * k
        if pointer == nil, abs(x) < 1e-6, abs(y) < 1e-6 { x = 0; y = 0 }
    }

    /// Share of the shift for a point at this distance: -1 far away, 0 at the car, up to 1 close to the camera.
    public static func share(metres: Double) -> Double { Num.clamp(focus / max(metres, 1) - 1, -1, 1) }
}
