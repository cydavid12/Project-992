import Foundation

public struct Birthday: Hashable, Codable, Sendable {
    public var month: Int
    public var day: Int
    public init(month: Int, day: Int) { self.month = month; self.day = day }
}

/// Everything the menu and Settings can change. Missing or damaged fields take their default, so new fields never lose old ones.
public struct UserPreferences: Hashable, Codable, Sendable {
    public var muted = true
    /// Levels are 0...1.
    public var masterVolume = 0.5
    public var engineLevel = 1.0
    public var weatherLevel = 1.0
    public var ambienceLevel = 1.0
    /// A pause made by hand survives sleep and relaunch.
    public var paused = false
    /// Nil follows the schedule's own weather.
    public var weatherLock: WeatherKind?
    public var lowerPower = false
    public var allow60 = false
    /// Off: on battery the wallpaper keeps playing with fewer live extras.
    public var pauseOnBattery = false
    public var allDisplays = true
    public var macReactions = true
    public var launchAtLogin = false
    public var quietMode = false
    /// Overtakes, passing traffic, wildlife and rare sights.
    public var occasionalEvents = true
    /// Parts of `macReactions`.
    public var reactToPower = true
    public var reactToLowBattery = true
    public var reactToHeat = true
    public var calendarEvents = true
    public var birthday: Birthday?
    /// Lets the pipeline render extra loops while the Mac is idle.
    public var renderWhenIdle = false
    public var driveMode = DriveMode.automatic
    /// Minutes in each place on a road trip.
    public var roadTripMinutes = 10
    public var look = Look.natural
    /// 0 leaves the picture as rendered, 1 is the full look.
    public var lookIntensity = 0.7
    /// Drops, breath of fog and sun flare on the lens.
    public var lensEffects = false
    public var pointerParallax = false
    public var cornerDisplay = false
    public var corner = ScreenCorner.bottomLeft
    public var speedUnit = SpeedUnit.automatic
    /// By action name. Empty until the person records one.
    public var shortcuts: [String: KeyCombo] = [:]
    public var displayContent = DisplayContent.same
    /// Ambience timer, in minutes.
    public var workMinutes = 25
    public var restMinutes = 5

    public static let roadTripRange = 3...60, workRange = 5...120, restRange = 1...60

    public init() {}

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        func read<T: Decodable>(_ key: CodingKeys, _ standard: T) -> T {
            ((try? c.decodeIfPresent(T.self, forKey: key)) ?? nil) ?? standard
        }
        func level(_ key: CodingKeys, _ standard: Double) -> Double { Num.clamp01(read(key, standard)) }
        let d = UserPreferences()
        muted = read(.muted, d.muted)
        masterVolume = level(.masterVolume, d.masterVolume)
        engineLevel = level(.engineLevel, d.engineLevel)
        weatherLevel = level(.weatherLevel, d.weatherLevel)
        ambienceLevel = level(.ambienceLevel, d.ambienceLevel)
        paused = read(.paused, d.paused)
        weatherLock = read(.weatherLock, d.weatherLock)
        lowerPower = read(.lowerPower, d.lowerPower)
        allow60 = read(.allow60, d.allow60)
        pauseOnBattery = read(.pauseOnBattery, d.pauseOnBattery)
        allDisplays = read(.allDisplays, d.allDisplays)
        macReactions = read(.macReactions, d.macReactions)
        launchAtLogin = read(.launchAtLogin, d.launchAtLogin)
        quietMode = read(.quietMode, d.quietMode)
        occasionalEvents = read(.occasionalEvents, d.occasionalEvents)
        reactToPower = read(.reactToPower, d.reactToPower)
        reactToLowBattery = read(.reactToLowBattery, d.reactToLowBattery)
        reactToHeat = read(.reactToHeat, d.reactToHeat)
        calendarEvents = read(.calendarEvents, d.calendarEvents)
        birthday = read(.birthday, d.birthday).flatMap { (1...12).contains($0.month) && (1...31).contains($0.day) ? $0 : nil }
        renderWhenIdle = read(.renderWhenIdle, d.renderWhenIdle)
        func minutes(_ key: CodingKeys, _ standard: Int, _ range: ClosedRange<Int>) -> Int {
            min(max(read(key, standard), range.lowerBound), range.upperBound)
        }
        driveMode = read(.driveMode, d.driveMode)
        roadTripMinutes = minutes(.roadTripMinutes, d.roadTripMinutes, Self.roadTripRange)
        look = read(.look, d.look)
        lookIntensity = level(.lookIntensity, d.lookIntensity)
        lensEffects = read(.lensEffects, d.lensEffects)
        pointerParallax = read(.pointerParallax, d.pointerParallax)
        cornerDisplay = read(.cornerDisplay, d.cornerDisplay)
        corner = read(.corner, d.corner)
        speedUnit = read(.speedUnit, d.speedUnit)
        shortcuts = read(.shortcuts, d.shortcuts)
        displayContent = read(.displayContent, d.displayContent)
        workMinutes = minutes(.workMinutes, d.workMinutes, Self.workRange)
        restMinutes = minutes(.restMinutes, d.restMinutes, Self.restRange)
    }
}

/// Small state file. The picture itself is derived from the clock and `installationSeed`, so slot, segment and offset are
/// only a record of what was last shown.
public struct RuntimeCheckpoint: Hashable, Codable, Sendable {
    public var schemaVersion = P992Version.checkpoint
    /// Private to this installation. Draw it once with `UInt64.random(in: .min ... .max)`.
    public var installationSeed: UInt64
    public var mode = RouteMode.automatic
    public var preferences = UserPreferences()
    public var slot: Int?
    public var locationID: String?
    public var segmentID: String?
    public var segmentOffset: Double?
    /// Last pack version that played, by location.
    public var packVersions: [String: Int] = [:]
    public var savedAt: Date?
    /// Collection, chains and secrets. Nil in files written before they existed.
    public var eventMemory: EventMemory?
    /// Distance, visits and streaks. Nil in files written before it existed.
    public var tripLog: TripLog?
    /// Desktop picture files that photo mode replaced, by display. Nil when it never did or they were put back.
    public var replacedWallpapers: [String: String]?

    public init(installationSeed: UInt64) { self.installationSeed = installationSeed }

    public mutating func record(_ moment: PlaybackMoment, at position: SchedulePosition, packVersion: Int?) {
        slot = position.slot
        locationID = moment.locationID
        segmentID = moment.segment.id
        segmentOffset = moment.phase
        savedAt = position.date
        if let packVersion { packVersions[moment.locationID] = packVersion }
    }
}

public enum CheckpointLoad: Sendable {
    case restored(RuntimeCheckpoint)
    case absent
    /// Unreadable or from another version. Start fresh and say so once.
    case rejected(reason: String)
}

public struct CheckpointStore: Sendable {
    public let url: URL
    public init(url: URL) { self.url = url }

    public func load() -> CheckpointLoad {
        guard FileManager.default.fileExists(atPath: url.path) else { return .absent }
        do {
            let data = try Data(contentsOf: url)
            try SchemaProbe.require(P992Version.checkpoint, in: data)
            return .restored(try JSONDecoder().decode(RuntimeCheckpoint.self, from: data))
        } catch let schema as SchemaError {
            return .rejected(reason: "\(schema)")
        } catch {
            return .rejected(reason: "unreadable settings file")
        }
    }

    /// Replaces the file in one step, so an interruption leaves the previous one intact.
    public func save(_ checkpoint: RuntimeCheckpoint) throws {
        try FileManager.default.createDirectory(at: url.deletingLastPathComponent(), withIntermediateDirectories: true)
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
        try encoder.encode(checkpoint).write(to: url, options: .atomic)
    }
}
