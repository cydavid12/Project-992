import Foundation
import P992Core

// MARK: Corner display

/// What the small instrument shows. Speed and gear appear only when the clip brought its own speed track.
public struct InstrumentReading: Sendable, Equatable {
    public static let ticks = 24
    /// Speed at the end of the scale, m/s (300 km/h).
    static let full = 300 / 3.6

    public let place: String
    /// Nil without a track; the display then shows a dash.
    public let speed: Int?
    public let unit: String
    public let gear: Int?
    /// Lit marks of the scale, 0...`ticks`.
    public let lit: Int

    public init(place: String, metresPerSecond: Double?, gear: Int?, unit choice: SpeedUnit, regionUsesMiles: Bool) {
        let miles = choice == .miles || (choice == .automatic && regionUsesMiles)
        let v = metresPerSecond.flatMap { $0.isFinite ? max(0, $0) : nil }
        self.place = place
        unit = miles ? "mph" : "km/h"
        speed = v.map { Int(($0 * (miles ? 2.236936 : 3.6)).rounded()) }
        self.gear = v == nil ? nil : gear
        // Root scale: town speeds use the first half.
        lit = v.map { Int((Num.clamp01($0 / Self.full).squareRoot() * Double(Self.ticks)).rounded()) } ?? 0
    }

    public var speedText: String { speed.map(String.init) ?? "–" }
    public var gearText: String { gear.map(String.init) ?? "–" }
    public var spoken: String {
        guard let speed, let gear else { return place }
        return "\(place), \(speed) \(unit == "mph" ? "miles" : "kilometres") per hour, gear \(gear)"
    }

    /// Lower left corner of the display in a visible area whose origin is at the bottom, as AppKit counts.
    public static func origin(_ corner: ScreenCorner, area: (x: Double, y: Double, width: Double, height: Double),
                              size: (width: Double, height: Double), margin: Double = 24) -> (x: Double, y: Double) {
        let left = corner == .topLeft || corner == .bottomLeft, top = corner == .topLeft || corner == .topRight
        return (left ? area.x + margin : area.x + area.width - size.width - margin,
                top ? area.y + area.height - size.height - margin : area.y + margin)
    }
}

extension SoundTrack {
    /// Speed in m/s and gear at a media second, as the track file states them.
    public func reading(at media: Double) -> (speed: Double, gear: Int) {
        let i = place(media), j = Int(i), k = min(j + 1, speed.count - 1)
        let v = speed[j] + (speed[k] - speed[j]) * (i - Double(j))
        return (v, gear?[j] ?? Self.gear(speed: v))
    }

    /// Pace used for the distance of a clip without a track file: the same as its sound.
    public static func pace(track: SoundTrack?, media: Double) -> Double { track?.reading(at: media).speed ?? cruise }
}

// MARK: Global shortcuts

public enum AppAction: String, Sendable, CaseIterable, Identifiable {
    case next, previous, pause, mute, mode, photo
    public var id: String { rawValue }
    public var title: String {
        switch self {
        case .next: return "Next place"
        case .previous: return "Previous place"
        case .pause: return "Pause or play"
        case .mute: return "Mute or unmute"
        case .mode: return "Next drive mode"
        case .photo: return "Photo mode"
        }
    }
}

extension KeyCombo {
    static let functionKeys: [Int: String] = [122: "F1", 120: "F2", 99: "F3", 118: "F4", 96: "F5", 97: "F6", 98: "F7", 100: "F8", 101: "F9",
                                              109: "F10", 103: "F11", 111: "F12", 105: "F13", 107: "F14", 113: "F15", 106: "F16", 64: "F17",
                                              79: "F18", 80: "F19", 90: "F20"]
    static let named: [Int: String] = [36: "↩", 48: "⇥", 49: "Space", 51: "⌫", 53: "⎋", 76: "⌤", 117: "⌦", 115: "↖", 119: "↘", 116: "⇞", 121: "⇟",
                                       123: "←", 124: "→", 125: "↓", 126: "↑"]

    /// As menus write it, for example ⌃⌥⌘N.
    public var text: String {
        var t = ""
        if modifiers.contains(.control) { t += "⌃" }
        if modifiers.contains(.option) { t += "⌥" }
        if modifiers.contains(.shift) { t += "⇧" }
        if modifiers.contains(.command) { t += "⌘" }
        return t + (Self.functionKeys[keyCode] ?? Self.named[keyCode] ?? label?.uppercased() ?? "Key \(keyCode)")
    }

    /// The same modifiers as the Carbon hot key call numbers them: cmdKey, shiftKey, optionKey, controlKey.
    public var carbonModifiers: UInt32 {
        (modifiers.contains(.command) ? 1 << 8 : 0) | (modifiers.contains(.shift) ? 1 << 9 : 0)
            | (modifiers.contains(.option) ? 1 << 11 : 0) | (modifiers.contains(.control) ? 1 << 12 : 0)
    }

    /// Combinations that macOS itself uses. A hot key would take them away from the system or never fire.
    static let system: [KeyCombo] = [
        .init(keyCode: 20, modifiers: [.command, .shift]), .init(keyCode: 21, modifiers: [.command, .shift]),
        .init(keyCode: 23, modifiers: [.command, .shift]), .init(keyCode: 12, modifiers: [.command, .shift]),
        .init(keyCode: 12, modifiers: [.command, .control]), .init(keyCode: 53, modifiers: [.command, .option]),
        .init(keyCode: 2, modifiers: [.command, .option]), .init(keyCode: 3, modifiers: [.command, .control]),
        .init(keyCode: 49, modifiers: [.command, .control]), .init(keyCode: 49, modifiers: [.command, .option]),
        .init(keyCode: 48, modifiers: [.command, .shift]), .init(keyCode: 12, modifiers: [.command, .shift, .option]),
    ]
}

/// Rules for the shortcuts a person records.
public enum ShortcutBook {
    /// Why this combination cannot be used, or nil.
    public static func problem(_ k: KeyCombo, for action: AppAction, in book: [String: KeyCombo]) -> String? {
        guard (0..<128).contains(k.keyCode) else { return "This key cannot be used." }
        if KeyCombo.functionKeys[k.keyCode] == nil {
            // One modifier belongs to the app in front (⌘C) or types a character (⌥E).
            let count = [KeyCombo.Modifiers.command, .shift, .option, .control].filter(k.modifiers.contains).count
            guard count >= 2, k.modifiers.contains(.command) || k.modifiers.contains(.control) else {
                return "Use at least two of ⌃ ⌥ ⇧ ⌘, with ⌃ or ⌘ among them."
            }
        }
        if KeyCombo.system.contains(where: k.matches) { return "macOS uses \(k.text)." }
        if let other = AppAction.allCases.first(where: { $0 != action && book[$0.rawValue].map(k.matches) ?? false }) {
            return "\(k.text) is already used for \(other.title)."
        }
        return nil
    }

    /// Usable shortcuts from the settings file. Unknown names, broken entries and doubles are left out.
    public static func usable(_ book: [String: KeyCombo]) -> [(action: AppAction, combo: KeyCombo)] {
        var kept: [String: KeyCombo] = [:]
        return AppAction.allCases.compactMap { a in
            guard let k = book[a.rawValue], problem(k, for: a, in: kept) == nil else { return nil }
            kept[a.rawValue] = k
            return (a, k)
        }
    }
}

// MARK: Photo mode

/// Holds one frame while photo mode is open and gives the drive back as it was.
public struct PhotoSession: Sendable, Equatable {
    private var wasPaused: Bool?
    public init() {}
    public var isOpen: Bool { wasPaused != nil }
    /// The drive is paused from now on.
    public mutating func open(paused: Bool) { if wasPaused == nil { wasPaused = paused } }
    /// - Returns: whether the drive stays paused; nil when photo mode was not open.
    public mutating func close() -> Bool? { defer { wasPaused = nil }; return wasPaused }

    /// Remembers the person's own desktop picture before a photo takes its place. The first one counts: a second photo must not
    /// make the first photo the picture to go back to.
    public static func remember(_ current: String?, display: String, in replaced: [String: String]?, photos: String) -> [String: String]? {
        guard let current, replaced?[display] == nil, !current.hasPrefix(photos) else { return replaced }
        return (replaced ?? [:]).merging([display: current]) { old, _ in old }
    }

    /// `Project 992 Norway 2026-12-24 at 14.05.09`, without characters that a file name cannot hold.
    public static func name(locationID: String, date: Date, zone: TimeZone) -> String {
        let local = Int((date.timeIntervalSince1970 + Double(zone.secondsFromGMT(for: date))).rounded(.down))
        let second = ((local % 86_400) + 86_400) % 86_400, d = CivilDate(dayNumber: (local - second) / 86_400)
        func two(_ v: Int) -> String { v < 10 ? "0\(v)" : "\(v)" }
        let place = MenuText.place(locationID).filter { $0 != "/" && $0 != ":" }
        return "Project 992 \(place) \(d.year)-\(two(d.month))-\(two(d.day)) at \(two(second / 3600)).\(two(second / 60 % 60)).\(two(second % 60))"
    }
}

// MARK: Displays

public enum DisplayPlan {
    /// Place for a further display (`index` from 1) while the main one shows `main`: as many steps ahead on the route, among the
    /// places that can play. With fewer places than displays the row starts again; with one place all show it.
    public static func companion(_ index: Int, of main: String, playable: [String]) -> String {
        guard let i = playable.firstIndex(of: main), !playable.isEmpty else { return main }
        return playable[(i + index) % playable.count]
    }

    /// Whether displays may run their own scenes now. Each one decodes a film of its own, so saving power shows one picture everywhere.
    public static func runsSeparately(_ content: DisplayContent, displays: Int, playable: Int, plan: RenderPlan) -> Bool {
        content == .different && displays > 1 && playable > 1 && plan.preloadSuccessor && !plan.isSaving
    }
}

/// How the screen saver starts. It only reads the wallpaper's settings file, so both show the same place and moment.
public struct SaverSetup: Sendable {
    public let seed: UInt64
    public let mode: RouteMode
    public let weatherLock: WeatherKind?
    public let look: Look
    public let lookIntensity: Double
    public let lensEffects: Bool
    public let displays: DisplayContent
    public let memory: EventMemory
    public let policy: EventPolicy

    public init(_ load: CheckpointLoad) {
        var c = RuntimeCheckpoint(installationSeed: 992)
        if case .restored(let saved) = load { c = saved }
        let p = c.preferences
        seed = c.installationSeed; weatherLock = p.weatherLock; look = p.look; lookIntensity = p.lookIntensity
        lensEffects = p.lensEffects; displays = p.displayContent; memory = c.eventMemory ?? EventMemory()
        // A road trip moves on by itself in the wallpaper; the saver has no timer and follows the clock instead.
        mode = p.driveMode == .roadTrip ? .automatic : c.mode
        var e = EventPolicy()
        e.occasional = p.occasionalEvents && !p.quietMode; e.spirited = p.driveMode != .calm && !p.quietMode
        e.calendar = p.calendarEvents; e.birthday = p.birthday; e.pace = p.driveMode.pace
        policy = e
    }
}
