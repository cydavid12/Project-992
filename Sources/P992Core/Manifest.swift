import Foundation

public enum MediaStatus: String, Codable, Sendable, CaseIterable { case missing, available }

public enum SegmentKind: String, Codable, Sendable, CaseIterable {
    /// Seamless: the frame after the last one is the first one.
    case loop
    /// This place's own half of the change of place, 12 s: 6 s of open road from the loop seam to the portal, then 6 s inside, ending in the dark.
    case departure
    /// This place's own half of the change of place, 12 s: 6 s inside from the dark, then 6 s of open road, ending where the loop is at 24 s.
    /// Its `seam` names the loop seam it joins; leave it out if the last frame does not match and the host will fade.
    case arrival
    /// Optional extra described by `Segment.event`.
    case event
    /// One stretch of the place's route, described by `Segment.chapter`. It does not repeat.
    case chapter
    /// Tunnel or underpass between two chapters whose own road is not filmed, described by `Segment.bridge`.
    case bridge

    /// The drive itself, which events may be drawn over.
    public var isRoad: Bool { self == .loop || self == .chapter }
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

/// `<media root>/<locationID>/manifest.json`, schema 2.
public struct LocationManifest: Hashable, Codable, Sendable {
    public var schemaVersion: Int
    public var units: Units
    /// Increases with every imported pack.
    public var packVersion: Int
    public var locationID: String
    public var startMinute: Int
    public var trafficSide: TrafficSide
    public var outgoingID: String
    /// Any number of loops, at most one departure and one arrival.
    public var segments: [Segment]
    /// Loop to use when no other matches the light and weather. Without one, any playable loop is used.
    public var fallbackSegmentID: String?
    /// Length of the route in chapters, filmed or not.
    public var route: RoutePlan?

    public init(schemaVersion: Int = P992Version.manifest, units: Units = .standard, packVersion: Int = 1, locationID: String,
                startMinute: Int, trafficSide: TrafficSide, outgoingID: String, segments: [Segment], fallbackSegmentID: String? = nil,
                route: RoutePlan? = nil) {
        self.schemaVersion = schemaVersion; self.units = units; self.packVersion = packVersion; self.locationID = locationID
        self.startMinute = startMinute; self.trafficSide = trafficSide; self.outgoingID = outgoingID
        self.segments = segments; self.fallbackSegmentID = fallbackSegmentID; self.route = route
    }

    public func segment(_ id: String) -> Segment? { segments.first { $0.id == id } }
    public var playableLoops: [Segment] { segments.filter { $0.kind == .loop && $0.isPlayable } }
    /// In route order.
    public var playableChapters: [Segment] {
        segments.filter { $0.kind == .chapter && $0.isPlayable && $0.chapter != nil }.sorted { ($0.chapter!.order, $0.id) < ($1.chapter!.order, $1.id) }
    }
    /// What the place plays: its chapters as soon as there is one, until then its loops.
    public var playableRoad: [Segment] { let c = playableChapters; return c.isEmpty ? playableLoops : c }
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

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        func side(_ key: CodingKeys) throws -> MediaSource? { try c.decodeIfPresent(MediaSource.self, forKey: key) }
        self.init(depthConvention: try c.decodeIfPresent(String.self, forKey: .depthConvention), depth: try side(.depth),
                  vehicleMask: try side(.vehicleMask), glassMask: try side(.glassMask), roadMask: try side(.roadMask),
                  skyMask: try side(.skyMask), occluderMask: try side(.occluderMask), motionVectors: try side(.motionVectors),
                  motionTrack: try side(.motionTrack), bakedEffects: try c.decodeIfPresent([String].self, forKey: .bakedEffects) ?? [])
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
    public static let minimumLoopSeconds = 5.0
    /// Chapters are meant to last 1 to 5 minutes; these are the outer limits.
    public static let chapterSeconds = 40.0...600.0
    public static let bridgeSeconds = 6.0...60.0

    public var id: String
    public var kind: SegmentKind
    /// Repository-relative scene recipe that reproduces the clip.
    public var recipe: String
    public var media: MediaSource
    /// Playback rate of the delivered file, after any frame interpolation.
    public var frameRate: Rational
    public var frameCount: Int
    /// Name of the exact picture state at the first frame. Loops and departures that share a seam may follow a loop
    /// without a visible cut; anything else needs a short fade. Nil matches nothing but the clip itself.
    public var seam: String?
    /// Conditions the picture shows; empty means any.
    public var weather: [WeatherKind]
    public var lightBands: [LightBand]
    public var layers: CompositeLayers
    /// Present exactly when `kind` is `event`.
    public var event: EventSpec?
    /// Loop: frames in which the car waits, for example at a red light. No branch may replace them.
    public var stops: [FrameInterval]
    /// Loop: sky and date this picture belongs to. Nil plays always.
    public var gate: SkyGate?
    /// Where the sun is in view, for the live flare. Empty: no flare.
    public var sun: [SunMark]
    /// Present exactly when `kind` is `chapter`.
    public var chapter: ChapterSpec?
    /// Present exactly when `kind` is `bridge`.
    public var bridge: BridgeSpec?

    public init(id: String, kind: SegmentKind, recipe: String, media: MediaSource, frameRate: Rational = .fps30, frameCount: Int,
                seam: String? = nil, weather: [WeatherKind] = [], lightBands: [LightBand] = [], layers: CompositeLayers = .none,
                event: EventSpec? = nil, stops: [FrameInterval] = [], gate: SkyGate? = nil, sun: [SunMark] = [],
                chapter: ChapterSpec? = nil, bridge: BridgeSpec? = nil) {
        self.id = id; self.kind = kind; self.recipe = recipe; self.media = media
        self.frameRate = frameRate; self.frameCount = frameCount; self.seam = seam
        self.weather = weather; self.lightBands = lightBands; self.layers = layers
        self.event = event; self.stops = stops; self.gate = gate; self.sun = sun
        self.chapter = chapter; self.bridge = bridge
    }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        self.init(id: try c.decode(String.self, forKey: .id), kind: try c.decode(SegmentKind.self, forKey: .kind),
                  recipe: try c.decode(String.self, forKey: .recipe), media: try c.decode(MediaSource.self, forKey: .media),
                  frameRate: try c.decode(Rational.self, forKey: .frameRate), frameCount: try c.decode(Int.self, forKey: .frameCount),
                  seam: try c.decodeIfPresent(String.self, forKey: .seam),
                  weather: try c.decodeIfPresent([WeatherKind].self, forKey: .weather) ?? [],
                  lightBands: try c.decodeIfPresent([LightBand].self, forKey: .lightBands) ?? [],
                  layers: try c.decodeIfPresent(CompositeLayers.self, forKey: .layers) ?? .none,
                  event: try c.decodeIfPresent(EventSpec.self, forKey: .event),
                  stops: try c.decodeIfPresent([FrameInterval].self, forKey: .stops) ?? [],
                  gate: try c.decodeIfPresent(SkyGate.self, forKey: .gate),
                  sun: try c.decodeIfPresent([SunMark].self, forKey: .sun) ?? [],
                  chapter: try c.decodeIfPresent(ChapterSpec.self, forKey: .chapter),
                  bridge: try c.decodeIfPresent(BridgeSpec.self, forKey: .bridge))
    }

    private enum CodingKeys: String, CodingKey {
        case id, kind, recipe, media, frameRate, frameCount, seam, weather, lightBands, layers, event, stops, gate, sun, chapter, bridge
    }

    /// As synthesized, except that an absent sun is not written: older tools refuse fields they do not know.
    public func encode(to encoder: Encoder) throws {
        var c = encoder.container(keyedBy: CodingKeys.self)
        try c.encode(id, forKey: .id); try c.encode(kind, forKey: .kind); try c.encode(recipe, forKey: .recipe)
        try c.encode(media, forKey: .media); try c.encode(frameRate, forKey: .frameRate); try c.encode(frameCount, forKey: .frameCount)
        try c.encodeIfPresent(seam, forKey: .seam); try c.encode(weather, forKey: .weather); try c.encode(lightBands, forKey: .lightBands)
        try c.encode(layers, forKey: .layers); try c.encodeIfPresent(event, forKey: .event); try c.encode(stops, forKey: .stops)
        try c.encodeIfPresent(gate, forKey: .gate)
        if !sun.isEmpty { try c.encode(sun, forKey: .sun) }
        try c.encodeIfPresent(chapter, forKey: .chapter); try c.encodeIfPresent(bridge, forKey: .bridge)
    }

    public var duration: Double {
        frameRate.isValid ? Double(frameCount) * Double(frameRate.den) / Double(frameRate.num) : 0
    }
    public var frames: FrameInterval { FrameInterval(start: 0, count: frameCount) }
    public var isPlayable: Bool { media.status == .available && media.path != nil }
}
