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
    public var quietMode = false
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
    public var calmDriving: Bool
    public var secondaryEvents: Bool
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
        let saving = u.lowerPower || c.systemLowPower || onBattery
        let hot = c.thermal >= .serious

        var density = 1.0
        if c.thermal == .fair { density = 0.75 }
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
            calmDriving: batteryLow || (u.macReactions && saving) || u.quietMode,
            secondaryEvents: !(batteryLow || hot || u.quietMode))
    }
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
