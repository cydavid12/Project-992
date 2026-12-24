import Foundation

// MARK: - Shared enumerations

public enum TrafficSide: String, Codable, Sendable, CaseIterable { case left, right }
public enum LocationSetting: String, Codable, Sendable, CaseIterable { case urban, nature }
public enum LightBand: String, Codable, Sendable, CaseIterable { case day, golden, twilight, night }
public enum AcousticZone: String, Codable, Sendable, CaseIterable { case open, urban, bridge, gallery, tunnel }
public enum EventTier: String, Codable, Sendable, CaseIterable { case ordinary, rare }
public enum MediaStatus: String, Codable, Sendable, CaseIterable { case missing, available }

public enum SegmentKind: String, Codable, Sendable, CaseIterable {
    /// First stretch after a tunnel mouth.
    case arrival
    /// Ordinary drivable stretch.
    case route
    /// Declared joining piece, used only when no ordinary successor fits.
    case connector
    /// Scheduled outgoing tunnel, owned by this location up to the dark middle.
    case departure
    /// Location-neutral tunnel for manual changes.
    case neutralTunnel
}

/// Explicit declaration of the internal conventions; any other value is rejected.
public struct Units: Hashable, Codable, Sendable {
    public var length: String
    public var time: String
    public var angle: String
    public var color: String
    public var axes: String
    public init(length: String = "m", time: String = "s", angle: String = "rad", color: String = "linear",
                axes: String = "x-right,y-forward,z-up") {
        self.length = length; self.time = time; self.angle = angle; self.color = color; self.axes = axes
    }
    public static let standard = Units()
}

// MARK: - Catalog

public struct Catalog: Hashable, Codable, Sendable {
    public var schemaVersion: Int
    public var units: Units
    /// Label for every weight and climate number in the file.
    public var note: String
    /// Exactly ten entries ordered by `startMinute`.
    public var locations: [LocationDefinition]

    public init(schemaVersion: Int = P992Version.schema, units: Units = .standard, note: String = "",
                locations: [LocationDefinition]) {
        self.schemaVersion = schemaVersion; self.units = units; self.note = note; self.locations = locations
    }

    public func location(_ id: String) -> LocationDefinition? { locations.first { $0.id == id } }

    public static func decode(_ data: Data) throws -> Catalog {
        try SchemaProbe.requireSupported(data)
        let catalog = try JSONDecoder().decode(Catalog.self, from: data)
        let issues = CatalogValidator.validate(catalog)
        guard issues.isEmpty else { throw CatalogError.invalid(issues) }
        return catalog
    }

    public static func load(from url: URL) throws -> Catalog { try decode(Data(contentsOf: url)) }
}

public struct LocationDefinition: Hashable, Codable, Sendable, Identifiable {
    /// Stable slug, for example `swiss-alps`.
    public var id: String
    /// Two-digit role from the brief, for example `10`.
    public var agentID: String
    public var name: String
    public var startMinute: Int
    public var trafficSide: TrafficSide
    public var setting: LocationSetting
    public var fictional: Bool
    public var outgoingID: String
    /// Radians. Artistic latitude for fictional places.
    public var latitude: Double
    public var character: String
    public var districts: [District]
    public var weather: [WeatherOption]
    public var climate: ClimateProfile
    public var events: [EventDefinition]
    public var sound: SoundProfile
    public var departure: DepartureProfile
    /// Season tags this place may show, see `SeasonTag`.
    public var seasonalDetails: [SeasonTag]
}

public struct District: Hashable, Codable, Sendable, Identifiable {
    public var id: String
    public var summary: String
    /// The path around a repeated landmark, when the section names one.
    public var alternate: String?
}

public struct SoundProfile: Hashable, Codable, Sendable {
    public var ambient: [String]
}

public struct DepartureProfile: Hashable, Codable, Sendable {
    public var tunnel: String
    /// True when the traffic side changes behind a partition in this tunnel.
    public var changesTrafficSide: Bool
}

/// Monthly air temperature means (Celsius) plus daily swing. Art-direction values, not forecasts.
public struct ClimateProfile: Hashable, Codable, Sendable {
    public var monthlyMeanCelsius: [Double]
    public var diurnalAmplitudeCelsius: Double
    public var haze: Double
    public var cloudTint: Vec3
}

public struct WeatherGate: Hashable, Codable, Sendable {
    public var minAirCelsius: Double?
    public var maxAirCelsius: Double?
    public var months: [Int]?
    public init(minAirCelsius: Double? = nil, maxAirCelsius: Double? = nil, months: [Int]? = nil) {
        self.minAirCelsius = minAirCelsius; self.maxAirCelsius = maxAirCelsius; self.months = months
    }
}

/// One weighted primary condition. Weights of a location total 100.
public struct WeatherOption: Hashable, Codable, Sendable, Identifiable {
    public var id: String
    public var label: String
    public var weight: Double
    public var gate: WeatherGate?
    /// What the brief says to show instead when `gate` fails. Without one, the weight is redistributed.
    public var substitute: WeatherSubstitute?
    public var look: WeatherLook
}

public struct WeatherSubstitute: Hashable, Codable, Sendable {
    public var label: String
    public var look: WeatherLook
}

/// Physical targets of a condition. Rates are 0...1 visual intensities.
public struct WeatherLook: Hashable, Codable, Sendable {
    public var rain: Double
    public var snow: Double
    public var cloud: Double
    public var fog: Double
    public var dust: Double
    /// Metres per second.
    public var wind: Double
    /// Metres.
    public var visibility: Double
    /// Standing road wetness this condition starts from, for "recently wet" states.
    public var roadWetness: Double
    public var lightning: Bool
    public var airOffsetCelsius: Double
}

// MARK: - Events

public struct EventFilter: Hashable, Codable, Sendable {
    /// Allowed weather option IDs; nil allows all.
    public var weatherIDs: [String]?
    public var lightBands: [LightBand]?
    public var months: [Int]?
    public var minAirCelsius: Double?
    public var maxAirCelsius: Double?
    /// The cue needs precipitation to have ended within this many seconds.
    public var afterRainWithinSeconds: Double?
    /// Upper bound on cloud cover, 0...1.
    public var maxCloud: Double?
    /// Lower bound on wind, m/s.
    public var minWind: Double?
}

public struct EventDefinition: Hashable, Codable, Sendable, Identifiable {
    public var id: String
    public var summary: String
    public var tier: EventTier
    /// Eligible districts; empty means every district.
    public var routeGroups: [String]
    public var anchors: [String]
    public var filter: EventFilter
    /// Relative weight among ordinary events.
    public var weight: Double
    /// Chance per opportunity for rare events, 0...1.
    public var probability: Double?
    public var minDuration: Double
    public var maxDuration: Double
    /// Seconds before the same event may return.
    public var cooldown: Double
    public var exclusionGroup: String
    /// A major spectacle, spaced at least twelve minutes from any other.
    public var major: Bool
    public var occluders: [String]
    public var sound: String?
    public var fallback: String?
}

// MARK: - Location manifest

public struct LocationManifest: Hashable, Codable, Sendable {
    public var schemaVersion: Int
    public var units: Units
    /// Increases with every imported pack.
    public var packVersion: Int
    public var locationID: String
    public var agentID: String
    public var startMinute: Int
    public var trafficSide: TrafficSide
    public var outgoingID: String
    public var segments: [Segment]
    /// Weather-safe segment that needs no rare asset; nil while none has been authored.
    public var fallbackSegmentID: String?
    /// Event anchors actually built in this pack, keyed by event ID. An absent event is omitted, never faked.
    public var eventAnchors: [String: [EventAnchor]]

    public func segment(_ id: String) -> Segment? { segments.first { $0.id == id } }
}

public struct EventAnchor: Hashable, Codable, Sendable {
    public var id: String
    public var segmentID: String
    /// Seconds from the segment's first frame.
    public var opensAt: Double
    public var closesAt: Double
    public var position: Vec3
}

public struct ColorTags: Hashable, Codable, Sendable {
    public var primaries: String
    public var transfer: String
    public var matrix: String
    public var fullRange: Bool
    public init(primaries: String = "bt709", transfer: String = "bt709", matrix: String = "bt709", fullRange: Bool = false) {
        self.primaries = primaries; self.transfer = transfer; self.matrix = matrix; self.fullRange = fullRange
    }
}

/// A file inside the pack folder. `path` is relative to the folder that holds manifest.json.
public struct MediaSource: Hashable, Codable, Sendable {
    public var status: MediaStatus
    public var path: String?
    /// 64 lowercase hexadecimal digits.
    public var sha256: String?
    public var bytes: Int64?
    public var codec: String?
    public var bitDepth: Int?
    public var width: Int?
    public var height: Int?
    /// Rendered size before any upscale. Reported separately from the delivered size.
    public var sourceWidth: Int?
    public var sourceHeight: Int?
    public var color: ColorTags?
    public var audioSampleRate: Int?

    public init(status: MediaStatus, path: String? = nil, sha256: String? = nil, bytes: Int64? = nil, codec: String? = nil,
                bitDepth: Int? = nil, width: Int? = nil, height: Int? = nil, sourceWidth: Int? = nil, sourceHeight: Int? = nil,
                color: ColorTags? = nil, audioSampleRate: Int? = nil) {
        self.status = status; self.path = path; self.sha256 = sha256; self.bytes = bytes; self.codec = codec
        self.bitDepth = bitDepth; self.width = width; self.height = height
        self.sourceWidth = sourceWidth; self.sourceHeight = sourceHeight; self.color = color
        self.audioSampleRate = audioSampleRate
    }

    public static let missing = MediaSource(status: .missing)
}

public struct CameraState: Hashable, Codable, Sendable {
    /// Relative to the car datum of the same frame.
    public var position: Vec3
    public var rotation: Quaternion
    public var horizontalFOV: Double
    /// Metres.
    public var focalLength: Double
    public init(position: Vec3, rotation: Quaternion, horizontalFOV: Double, focalLength: Double) {
        self.position = position; self.rotation = rotation
        self.horizontalFOV = horizontalFOV; self.focalLength = focalLength
    }
}

public struct ClosedRange01: Hashable, Codable, Sendable {
    public var min: Double
    public var max: Double
    public init(min: Double, max: Double) { self.min = min; self.max = max }
    public static let any = ClosedRange01(min: 0, max: 1)
    public func contains(_ v: Double) -> Bool { v >= min && v <= max }
    public func overlaps(_ o: ClosedRange01) -> Bool { min <= o.max && o.min <= max }
}

/// Everything two clips must agree on where they meet.
public struct JoinState: Hashable, Codable, Sendable {
    /// Zero is the lane next to the centre line, counting outward.
    public var lane: Int
    /// Compass direction of travel on the route map, for example `north`.
    public var direction: String
    /// Position on the route map.
    public var position: Vec3
    public var tangent: Vec3
    /// 1/m, positive left.
    public var curvature: Double
    /// Rise over run.
    public var grade: Double
    public var speed: Double
    public var camera: CameraState
    public var sunElevation: Double
    public var sunAzimuth: Double
    public var roadWetness: Double
    public var carWetness: ClosedRange01
    public var carSnow: ClosedRange01
    /// Tag that both sides share when nearby traffic must match; `clear` means none nearby.
    public var trafficContinuity: String
    public var acousticZone: AcousticZone
    /// Set inside the common dark tunnel section, where position and sun need not match.
    public var darkZone: Bool

    public init(lane: Int, direction: String, position: Vec3, tangent: Vec3, curvature: Double, grade: Double, speed: Double,
                camera: CameraState, sunElevation: Double, sunAzimuth: Double, roadWetness: Double,
                carWetness: ClosedRange01, carSnow: ClosedRange01, trafficContinuity: String,
                acousticZone: AcousticZone, darkZone: Bool) {
        self.lane = lane; self.direction = direction; self.position = position; self.tangent = tangent
        self.curvature = curvature; self.grade = grade; self.speed = speed; self.camera = camera
        self.sunElevation = sunElevation; self.sunAzimuth = sunAzimuth; self.roadWetness = roadWetness
        self.carWetness = carWetness; self.carSnow = carSnow; self.trafficContinuity = trafficContinuity
        self.acousticZone = acousticZone; self.darkZone = darkZone
    }
}

/// Side data that lets live effects sit behind geometry. All optional and all explicit.
public struct CompositeLayers: Hashable, Codable, Sendable {
    /// `linear-metres-from-camera` is the only supported convention.
    public var depthConvention: String?
    public var depth: MediaSource?
    public var vehicleMask: MediaSource?
    public var glassMask: MediaSource?
    public var roadMask: MediaSource?
    public var skyMask: MediaSource?
    public var occluderMask: MediaSource?
    public var motionVectors: MediaSource?
    public var motionTrack: MediaSource?
    /// Effects already in the picture; the host must not draw them again.
    public var bakedEffects: [String]

    public static let none = CompositeLayers(bakedEffects: [])

    public init(depthConvention: String? = nil, depth: MediaSource? = nil, vehicleMask: MediaSource? = nil,
                glassMask: MediaSource? = nil, roadMask: MediaSource? = nil, skyMask: MediaSource? = nil,
                occluderMask: MediaSource? = nil, motionVectors: MediaSource? = nil, motionTrack: MediaSource? = nil,
                bakedEffects: [String]) {
        self.depthConvention = depthConvention; self.depth = depth; self.vehicleMask = vehicleMask
        self.glassMask = glassMask; self.roadMask = roadMask; self.skyMask = skyMask
        self.occluderMask = occluderMask; self.motionVectors = motionVectors; self.motionTrack = motionTrack
        self.bakedEffects = bakedEffects
    }

    /// Every declared side file with its field name.
    public var sources: [(name: String, source: MediaSource)] {
        let all: [(String, MediaSource?)] = [
            ("depth", depth), ("vehicleMask", vehicleMask), ("glassMask", glassMask), ("roadMask", roadMask),
            ("skyMask", skyMask), ("occluderMask", occluderMask), ("motionVectors", motionVectors), ("motionTrack", motionTrack),
        ]
        return all.compactMap { entry in entry.1.map { (name: entry.0, source: $0) } }
    }
}

public struct Segment: Hashable, Codable, Sendable, Identifiable {
    /// Successor token that hands over to the outgoing location.
    public static let nextLocationToken = "next-location"

    public var id: String
    public var kind: SegmentKind
    /// A district ID from the catalog, or `tunnel`.
    public var district: String
    /// Repository-relative scene recipe that reproduces the clip.
    public var recipe: String
    public var media: MediaSource
    public var frameRate: Rational
    public var frameCount: Int
    public var entry: JoinState
    public var exit: JoinState
    /// Segment IDs in this manifest that may follow. A departure ends with `next-location`.
    public var successors: [String]
    /// Weather option IDs whose look matches the picture; empty means any.
    public var weatherIDs: [String]
    public var lightBands: [LightBand]
    /// Hero landmarks in view, used to space repeats.
    public var landmarks: [String]
    public var audioPhase: String?
    /// Planning values, present even while media is missing.
    public var estimatedBytes: Int64
    public var estimatedMemoryBytes: Int64
    public var preloadSeconds: Double
    public var layers: CompositeLayers

    public init(id: String, kind: SegmentKind, district: String, recipe: String, media: MediaSource,
                frameRate: Rational = .fps30, frameCount: Int, entry: JoinState, exit: JoinState, successors: [String],
                weatherIDs: [String] = [], lightBands: [LightBand], landmarks: [String] = [], audioPhase: String? = nil,
                estimatedBytes: Int64 = 0, estimatedMemoryBytes: Int64 = 0, preloadSeconds: Double = 2,
                layers: CompositeLayers = .none) {
        self.id = id; self.kind = kind; self.district = district; self.recipe = recipe; self.media = media
        self.frameRate = frameRate; self.frameCount = frameCount; self.entry = entry; self.exit = exit
        self.successors = successors; self.weatherIDs = weatherIDs; self.lightBands = lightBands
        self.landmarks = landmarks; self.audioPhase = audioPhase; self.estimatedBytes = estimatedBytes
        self.estimatedMemoryBytes = estimatedMemoryBytes; self.preloadSeconds = preloadSeconds; self.layers = layers
    }

    public var duration: Double {
        frameRate.isValid ? Double(frameCount) * Double(frameRate.den) / Double(frameRate.num) : 0
    }
    public var frames: FrameInterval { FrameInterval(start: 0, count: frameCount) }
    public var isPlayable: Bool { media.status == .available && media.path != nil }
}
