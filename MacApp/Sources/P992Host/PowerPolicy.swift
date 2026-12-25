import Foundation

public enum ThermalLevel: Int, Sendable, Comparable {
    case nominal, fair, serious, critical
    public static func < (a: Self, b: Self) -> Bool { a.rawValue < b.rawValue }
}

public struct HostConditions: Sendable, Equatable {
    public var onExternalPower = true
    /// Nil on a Mac without a battery.
    public var batteryFraction: Double?
    public var systemLowPower = false
    public var thermal = ThermalLevel.nominal
    public var memoryPressure = false
    /// True only when every wallpaper window has been reported fully covered.
    public var allDesktopsHidden = false
    public var displaysAsleep = false
    public var reduceMotion = false
    public init() {}
}

public struct HostChoices: Sendable, Equatable {
    public var lowerPower = false
    public var allow60 = false
    public var pauseOnBattery = false
    public var macReactions = true
    /// Parts of `macReactions`.
    public var reactToPower = true
    public var reactToLowBattery = true
    public var reactToHeat = true
    public var quietMode = false
    public var occasionalEvents = true
    public init() {}
}

public struct RenderPlan: Sendable, Equatable {
    public var framesPerSecond: Int
    /// Live particle layers, 0...1. Baked imagery is never degraded.
    public var particleDensity: Double
    /// Live reflection refresh divisor: 1 every frame, 2 every other frame.
    public var reflectionDivisor: Int
    public var preloadSuccessor: Bool
    public var decode: Bool
    /// No spirited acceleration, planned or cued.
    public var calmDriving: Bool
    /// Occasional events of any kind.
    public var secondaryEvents: Bool
    /// Battery, heat or Lower power: no second film, no pointer parallax.
    public var isSaving = false
}

/// Protects battery and responsiveness first, then trims live extras. Clarity is the last thing to go,
/// so this never asks for a lower-resolution picture.
public struct PowerPolicy: Sendable {
    private var batteryLow = false
    public init() {}

    public mutating func plan(_ c: HostConditions, _ u: HostChoices, contentFPS: Int) -> RenderPlan {
        if let b = c.batteryFraction, !c.onExternalPower {
            // Hysteresis: enter below 20 %, leave at 23 %, so the mode does not chatter.
            if b < 0.20 { batteryLow = true } else if b >= 0.23 { batteryLow = false }
        } else {
            batteryLow = false
        }
        let onBattery = c.batteryFraction != nil && !c.onExternalPower
        // Critical heat always counts; everything else can be switched off.
        let heat = u.macReactions && u.reactToHeat
        let hot = c.thermal == .critical || (heat && c.thermal >= .serious)
        let lowPowerMode = heat && c.systemLowPower
        let unplugged = u.macReactions && u.reactToPower && onBattery
        let low = u.macReactions && u.reactToLowBattery && batteryLow
        let saving = u.lowerPower || lowPowerMode || unplugged || low

        var density = 1.0
        if heat, c.thermal == .fair { density = 0.75 }
        if saving { density = min(density, 0.5) }
        if hot { density = 0.25 }
        if c.thermal == .critical || c.memoryPressure { density = 0 }
        if c.reduceMotion { density = 0 }

        let want60 = u.allow60 && contentFPS >= 60 && !saving && c.thermal == .nominal && c.onExternalPower
        return RenderPlan(
            framesPerSecond: want60 ? 60 : min(30, max(contentFPS, 1)),
            particleDensity: density,
            reflectionDivisor: (hot || saving) ? 2 : 1,
            preloadSuccessor: !c.memoryPressure,
            decode: !(c.allDesktopsHidden || c.displaysAsleep || (u.pauseOnBattery && (onBattery || c.systemLowPower))),
            calmDriving: saving || hot || u.quietMode || c.reduceMotion,
            secondaryEvents: u.occasionalEvents && !(low || hot || lowPowerMode || u.quietMode || c.reduceMotion || c.memoryPressure),
            isSaving: saving || hot)
    }
}

/// Notices the moment the charger is connected. Launch, waking and a Mac without a battery never count.
public struct PlugCue: Sendable {
    /// A loose plug must not cue again and again.
    public var pause = 600.0
    private var external: Bool?
    private var last = -Double.infinity
    public init() {}

    /// Forget the state before sleep, so that a charger connected meanwhile is not news.
    public mutating func reset() { external = nil }

    public mutating func observe(_ c: HostConditions, now: Double) -> Bool {
        guard c.batteryFraction != nil else { external = nil; return false }
        defer { external = c.onExternalPower }
        guard external == false, c.onExternalPower, now - last >= pause else { return false }
        last = now
        return true
    }
}

/// Decides how strongly a patch is drawn, so that one with late or broken media leaves without a jump.
/// A patch's first and last frames equal the loop, which is why the first few may be missed.
public struct PatchGate: Sendable {
    public static let grace = 3, fade = 8
    private struct Entry: Sendable { var frame = 0, missing = 0, leaving: Int? }
    private var shown: [UInt64: Entry] = [:]
    public init() {}

    /// - Returns: opacity 0...1, or nil when this showing is over and must be dropped.
    public mutating func opacity(key: UInt64, frame: Int, hasPicture: Bool) -> Double? {
        guard var e = shown[key] else {
            if hasPicture, frame <= Self.grace { shown[key] = Entry(frame: frame); return 1 }
            return frame < Self.grace ? 0 : nil
        }
        defer { if shown[key] != nil { shown[key] = e } }
        let passed = max(0, frame - e.frame)
        e.frame = max(e.frame, frame)
        e.missing = hasPicture ? 0 : e.missing + passed
        if e.leaving == nil, e.missing > Self.grace { e.leaving = frame }
        guard let since = e.leaving else { return 1 }
        let left = 1 - Double(frame - since) / Double(Self.fade)
        if left <= 0 { shown[key] = nil; return nil }
        return left
    }

    public mutating func keep(_ keys: Set<UInt64>) { shown = shown.filter { keys.contains($0.key) } }
}

/// Occlusion reports flicker during Mission Control and Space changes, so hiding needs to persist
/// before decoding stops, while becoming visible takes effect at once.
public struct VisibilityGate: Sendable {
    public var holdSeconds = 2.0
    private var hiddenSince: Double?
    public init() {}
    public mutating func isHidden(anyVisible: Bool, now: Double) -> Bool {
        guard !anyVisible else { hiddenSince = nil; return false }
        if hiddenSince == nil { hiddenSince = now }
        return now - hiddenSince! >= holdSeconds
    }
}
