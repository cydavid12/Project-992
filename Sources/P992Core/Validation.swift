import Foundation

public struct ValidationIssue: Hashable, Sendable, CustomStringConvertible {
    public enum Severity: String, Sendable {
        /// The pack cannot be imported.
        case error
        /// An optional cue was left out; the rest is usable.
        case omitted
    }
    public let severity: Severity
    /// Dotted location inside the document, for example `segments[3].media.path`.
    public let field: String
    public let message: String
    public init(_ severity: Severity, _ field: String, _ message: String) {
        self.severity = severity; self.field = field; self.message = message
    }
    public var description: String { "\(severity.rawValue): \(field): \(message)" }
}

public enum CatalogError: Error, Sendable { case invalid([ValidationIssue]) }

public enum SchemaError: Error, Hashable, Sendable {
    case notAnObject
    case missingVersion
    case unsupported(found: Int, supported: Int)
}

/// Reads only the version, so a newer file is reported as unsupported instead of as a confusing decoding failure.
public enum SchemaProbe {
    private struct Header: Decodable { let schemaVersion: Int? }

    public static func requireSupported(_ data: Data) throws {
        let header: Header
        do { header = try JSONDecoder().decode(Header.self, from: data) } catch { throw SchemaError.notAnObject }
        guard let found = header.schemaVersion else { throw SchemaError.missingVersion }
        guard found == P992Version.schema else { throw SchemaError.unsupported(found: found, supported: P992Version.schema) }
    }
}

public enum PathError: Error, Hashable, Sendable {
    case empty, absolute, traversal, forbiddenCharacter, escapesRoot
}

public enum RelativePath {
    /// Lexical check that needs no disk access.
    public static func check(_ path: String) throws {
        guard !path.isEmpty else { throw PathError.empty }
        guard !path.hasPrefix("/"), !path.hasPrefix("~") else { throw PathError.absolute }
        guard !path.contains("\\"), !path.contains(":"), !path.contains("%"),
              !path.unicodeScalars.contains(where: { $0.value < 0x20 || $0.value == 0x7F }) else {
            throw PathError.forbiddenCharacter
        }
        for part in path.split(separator: "/", omittingEmptySubsequences: false) where part.isEmpty || part == "." || part == ".." {
            throw PathError.traversal
        }
    }

    /// Resolves a manifest path under `root`, following symlinks, and rejects anything that ends up outside.
    public static func resolve(_ path: String, under root: URL) throws -> URL {
        try check(path)
        let base = root.standardizedFileURL.resolvingSymlinksInPath()
        let target = base.appendingPathComponent(path).standardizedFileURL.resolvingSymlinksInPath()
        let prefix = base.path.hasSuffix("/") ? base.path : base.path + "/"
        guard target.path.hasPrefix(prefix) else { throw PathError.escapesRoot }
        return target
    }
}

public struct ValidationReport: Sendable {
    /// Decoded manifest with broken optional cues removed. Nil when it could not be decoded.
    public let manifest: LocationManifest?
    public let issues: [ValidationIssue]
    public var errors: [ValidationIssue] { issues.filter { $0.severity == .error } }
    public var isImportable: Bool { manifest != nil && errors.isEmpty }
}

/// Collects findings with their field path.
struct IssueCollector {
    var issues: [ValidationIssue] = []

    mutating func error(_ field: String, _ message: String) { issues.append(.init(.error, field, message)) }

    mutating func finite(_ v: Double, _ field: String) {
        if !v.isFinite { error(field, "not finite") }
    }
    mutating func nonnegative(_ v: Double, _ field: String) {
        if !v.isFinite { error(field, "not finite") } else if v < 0 { error(field, "negative") }
    }
    mutating func positive(_ v: Double, _ field: String) {
        if !v.isFinite { error(field, "not finite") } else if v <= 0 { error(field, "must be greater than zero") }
    }
    mutating func unit(_ v: Double, _ field: String) {
        if !v.isFinite { error(field, "not finite") } else if v < 0 || v > 1 { error(field, "outside 0...1") }
    }
    mutating func finite(_ v: Vec3, _ field: String) {
        if !v.isFinite { error(field, "not finite") }
    }
    mutating func identifier(_ id: String, _ field: String) {
        let ok = !id.isEmpty && id.utf8.allSatisfy { c in
            (c >= 0x61 && c <= 0x7A) || (c >= 0x30 && c <= 0x39) || c == 0x2E || c == 0x2D
        }
        if !ok { error(field, "identifier may use a-z 0-9 . - only") }
    }
    mutating func unique(_ ids: [String], _ field: String) {
        var seen = Set<String>()
        for id in ids where !seen.insert(id).inserted { error(field, "duplicate id \(id)") }
    }
}

public enum ManifestValidator {
    static let codecs: Set<String> = ["hevc", "prores", "exr", "png", "json", "csv", "npz", "aac", "alac", "pcm"]
    static let primaries: Set<String> = ["bt709", "p3-d65", "bt2020"]
    static let transfers: Set<String> = ["bt709", "iec61966-2-1", "pq", "hlg", "linear"]
    static let matrices: Set<String> = ["bt709", "bt2020-ncl", "identity"]

    public static func validate(data: Data, catalog: Catalog) -> ValidationReport {
        do {
            try SchemaProbe.requireSupported(data)
            return validate(try JSONDecoder().decode(LocationManifest.self, from: data), catalog: catalog)
        } catch let schema as SchemaError {
            return ValidationReport(manifest: nil, issues: [.init(.error, "schemaVersion", "\(schema)")])
        } catch let decoding as DecodingError {
            let (path, message) = describe(decoding)
            return ValidationReport(manifest: nil, issues: [.init(.error, path, message)])
        } catch {
            return ValidationReport(manifest: nil, issues: [.init(.error, "", "\(error)")])
        }
    }

    public static func validate(_ input: LocationManifest, catalog: Catalog) -> ValidationReport {
        var manifest = input
        var c = IssueCollector()

        if manifest.schemaVersion != P992Version.schema { c.error("schemaVersion", "unsupported \(manifest.schemaVersion)") }
        if manifest.units != .standard { c.error("units", "expected \(Units.standard)") }
        if manifest.packVersion < 1 { c.error("packVersion", "must be at least 1") }

        let definition = catalog.location(manifest.locationID)
        if let definition {
            if manifest.agentID != definition.agentID { c.error("agentID", "catalog says \(definition.agentID)") }
            if manifest.startMinute != definition.startMinute { c.error("startMinute", "catalog says \(definition.startMinute)") }
            if manifest.trafficSide != definition.trafficSide { c.error("trafficSide", "catalog says \(definition.trafficSide.rawValue)") }
            if manifest.outgoingID != definition.outgoingID { c.error("outgoingID", "catalog says \(definition.outgoingID)") }
        } else {
            c.error("locationID", "not in the catalog: \(manifest.locationID)")
        }

        c.unique(manifest.segments.map(\.id), "segments")
        let ids = Set(manifest.segments.map(\.id))
        let districts = Set((definition?.districts.map(\.id) ?? []) + ["tunnel"])
        let weather = Set(definition?.weather.map(\.id) ?? [])
        for index in manifest.segments.indices {
            check(&manifest.segments[index], at: "segments[\(index)]", ids: ids, districts: districts, weather: weather, &c)
        }

        if let fallback = manifest.fallbackSegmentID {
            if !ids.contains(fallback) { c.error("fallbackSegmentID", "no segment \(fallback)") }
        } else if manifest.segments.contains(where: \.isPlayable) {
            c.error("fallbackSegmentID", "a pack with media needs a weather-safe fallback")
        }

        manifest.eventAnchors = usableAnchors(manifest, definition: definition, &c)
        return ValidationReport(manifest: manifest, issues: c.issues)
    }

    private static func check(_ s: inout Segment, at p: String, ids: Set<String>, districts: Set<String>,
                              weather: Set<String>, _ c: inout IssueCollector) {
        c.identifier(s.id, "\(p).id")
        if !districts.contains(s.district) { c.error("\(p).district", "unknown district \(s.district)") }
        do { try RelativePath.check(s.recipe.isEmpty ? "/" : s.recipe) } catch { c.error("\(p).recipe", "\(error)") }
        if !s.frameRate.isValid { c.error("\(p).frameRate", "numerator and denominator must be positive") }
        if s.frameCount <= 0 { c.error("\(p).frameCount", "must be greater than zero") }
        if s.estimatedBytes < 0 { c.error("\(p).estimatedBytes", "negative") }
        if s.estimatedMemoryBytes < 0 { c.error("\(p).estimatedMemoryBytes", "negative") }
        c.nonnegative(s.preloadSeconds, "\(p).preloadSeconds")
        if s.lightBands.isEmpty { c.error("\(p).lightBands", "name at least one") }

        check(s.entry, at: "\(p).entry", &c)
        check(s.exit, at: "\(p).exit", &c)

        if s.successors.isEmpty { c.error("\(p).successors", "missing") }
        c.unique(s.successors, "\(p).successors")
        for next in s.successors {
            if next == Segment.nextLocationToken {
                if s.kind != .departure { c.error("\(p).successors", "only a departure may leave for the next location") }
            } else if !ids.contains(next) {
                c.error("\(p).successors", "no segment \(next)")
            }
        }
        if s.kind == .departure, !s.successors.contains(Segment.nextLocationToken) {
            c.error("\(p).successors", "a departure must lead to \(Segment.nextLocationToken)")
        }
        for id in s.weatherIDs where !weather.contains(id) { c.error("\(p).weatherIDs", "unknown weather \(id)") }

        check(s.media, at: "\(p).media", video: true, &c)

        // Side files are optional: a bad one is dropped, the picture stays usable.
        func keep(_ source: inout MediaSource?, _ name: String) {
            guard let value = source else { return }
            var side = IssueCollector()
            check(value, at: "\(p).layers.\(name)", video: false, &side)
            guard !side.issues.isEmpty else { return }
            source = nil
            for issue in side.issues { c.issues.append(.init(.omitted, issue.field, issue.message)) }
        }
        keep(&s.layers.depth, "depth")
        keep(&s.layers.vehicleMask, "vehicleMask")
        keep(&s.layers.glassMask, "glassMask")
        keep(&s.layers.roadMask, "roadMask")
        keep(&s.layers.skyMask, "skyMask")
        keep(&s.layers.occluderMask, "occluderMask")
        keep(&s.layers.motionVectors, "motionVectors")
        keep(&s.layers.motionTrack, "motionTrack")
        if s.layers.depth != nil, s.layers.depthConvention != "linear-metres-from-camera" {
            s.layers.depth = nil
            c.issues.append(.init(.omitted, "\(p).layers.depth", "depthConvention must be linear-metres-from-camera"))
        }
    }

    private static func check(_ j: JoinState, at p: String, _ c: inout IssueCollector) {
        if j.lane < 0 { c.error("\(p).lane", "negative") }
        if j.direction.isEmpty { c.error("\(p).direction", "missing") }
        c.finite(j.position, "\(p).position")
        c.finite(j.tangent, "\(p).tangent")
        if j.tangent.isFinite, abs(j.tangent.length - 1) > 0.01 { c.error("\(p).tangent", "not a unit vector") }
        c.finite(j.curvature, "\(p).curvature")
        c.finite(j.grade, "\(p).grade")
        c.nonnegative(j.speed, "\(p).speed")
        c.finite(j.camera.position, "\(p).camera.position")
        if !j.camera.rotation.isFinite || abs(j.camera.rotation.norm - 1) > 0.01 {
            c.error("\(p).camera.rotation", "not a unit quaternion")
        }
        c.positive(j.camera.horizontalFOV, "\(p).camera.horizontalFOV")
        if j.camera.horizontalFOV >= .pi { c.error("\(p).camera.horizontalFOV", "must be below pi") }
        c.positive(j.camera.focalLength, "\(p).camera.focalLength")
        c.finite(j.sunElevation, "\(p).sunElevation")
        c.finite(j.sunAzimuth, "\(p).sunAzimuth")
        c.unit(j.roadWetness, "\(p).roadWetness")
        for (range, name) in [(j.carWetness, "carWetness"), (j.carSnow, "carSnow")] {
            c.unit(range.min, "\(p).\(name).min")
            c.unit(range.max, "\(p).\(name).max")
            if range.min > range.max { c.error("\(p).\(name)", "min is above max") }
        }
        if j.trafficContinuity.isEmpty { c.error("\(p).trafficContinuity", "missing, use clear when no traffic is near") }
    }

    private static func check(_ m: MediaSource, at p: String, video: Bool, _ c: inout IssueCollector) {
        if let path = m.path {
            do { try RelativePath.check(path) } catch { c.error("\(p).path", "\(error)") }
        }
        if let bytes = m.bytes, bytes <= 0 { c.error("\(p).bytes", "must be greater than zero") }
        for (value, name) in [(m.width, "width"), (m.height, "height"), (m.sourceWidth, "sourceWidth"),
                              (m.sourceHeight, "sourceHeight"), (m.audioSampleRate, "audioSampleRate"), (m.bitDepth, "bitDepth")] {
            if let value, value <= 0 { c.error("\(p).\(name)", "must be greater than zero") }
        }
        if let codec = m.codec, !codecs.contains(codec) { c.error("\(p).codec", "unknown codec \(codec)") }
        if let color = m.color {
            if !primaries.contains(color.primaries) { c.error("\(p).color.primaries", "unknown \(color.primaries)") }
            if !transfers.contains(color.transfer) { c.error("\(p).color.transfer", "unknown \(color.transfer)") }
            if !matrices.contains(color.matrix) { c.error("\(p).color.matrix", "unknown \(color.matrix)") }
        }
        guard m.status == .available else {
            if m.path != nil || m.sha256 != nil || m.bytes != nil {
                c.error("\(p).status", "marked missing but names a file")
            }
            return
        }
        if m.path == nil { c.error("\(p).path", "available media needs a path") }
        if m.bytes == nil { c.error("\(p).bytes", "available media needs its size") }
        if let hash = m.sha256 {
            let hex = hash.utf8.allSatisfy { ($0 >= 0x30 && $0 <= 0x39) || ($0 >= 0x61 && $0 <= 0x66) }
            if hash.utf8.count != 64 || !hex { c.error("\(p).sha256", "expected 64 lowercase hex digits") }
        } else {
            c.error("\(p).sha256", "available media needs a checksum")
        }
        guard video else { return }
        if m.codec == nil { c.error("\(p).codec", "missing") }
        if m.width == nil || m.height == nil { c.error("\(p).width", "delivered size missing") }
        if m.sourceWidth == nil || m.sourceHeight == nil { c.error("\(p).sourceWidth", "rendered size missing") }
        if m.color == nil { c.error("\(p).color", "missing") }
    }

    /// Broken event anchors are optional cues, so they are dropped and reported.
    private static func usableAnchors(_ m: LocationManifest, definition: LocationDefinition?,
                                      _ c: inout IssueCollector) -> [String: [EventAnchor]] {
        var result: [String: [EventAnchor]] = [:]
        for (eventID, anchors) in m.eventAnchors.sorted(by: { $0.key < $1.key }) {
            guard definition?.events.contains(where: { $0.id == eventID }) ?? false else {
                c.issues.append(.init(.omitted, "eventAnchors.\(eventID)", "no such event in the catalog"))
                continue
            }
            let good = anchors.filter { a in
                guard let segment = m.segment(a.segmentID) else { return false }
                return a.opensAt.isFinite && a.closesAt.isFinite && a.position.isFinite
                    && a.opensAt >= 0 && a.closesAt > a.opensAt && a.closesAt <= segment.duration
            }
            if good.count < anchors.count {
                c.issues.append(.init(.omitted, "eventAnchors.\(eventID)", "\(anchors.count - good.count) unusable anchor(s)"))
            }
            if !good.isEmpty { result[eventID] = good }
        }
        return result
    }

    private static func describe(_ error: DecodingError) -> (String, String) {
        func join(_ path: [CodingKey]) -> String {
            path.reduce(into: "") { text, key in
                if let i = key.intValue { text += "[\(i)]" } else { text += (text.isEmpty ? "" : ".") + key.stringValue }
            }
        }
        switch error {
        case .keyNotFound(let key, let ctx): return (join(ctx.codingPath + [key]), "missing")
        case .typeMismatch(_, let ctx), .valueNotFound(_, let ctx), .dataCorrupted(let ctx):
            return (join(ctx.codingPath), ctx.debugDescription)
        @unknown default: return ("", "\(error)")
        }
    }
}

public enum CatalogValidator {
    public static func validate(_ catalog: Catalog) -> [ValidationIssue] {
        var c = IssueCollector()
        if catalog.schemaVersion != P992Version.schema { c.error("schemaVersion", "unsupported") }
        if catalog.units != .standard { c.error("units", "expected \(Units.standard)") }
        let count = catalog.locations.count
        if count != RouteSchedule.slotCount { c.error("locations", "expected ten, found \(count)") }
        c.unique(catalog.locations.map(\.id), "locations")
        c.unique(catalog.locations.map(\.agentID), "locations.agentID")
        for (i, l) in catalog.locations.enumerated() {
            let p = "locations[\(i)]"
            c.identifier(l.id, "\(p).id")
            if l.startMinute != i * RouteSchedule.slotMinutes { c.error("\(p).startMinute", "expected \(i * RouteSchedule.slotMinutes)") }
            let next = catalog.locations[(i + 1) % count]
            if l.outgoingID != next.id { c.error("\(p).outgoingID", "expected \(next.id)") }
            if l.departure.changesTrafficSide != (l.trafficSide != next.trafficSide) {
                c.error("\(p).departure.changesTrafficSide", "disagrees with the traffic sides")
            }
            if !l.latitude.isFinite || abs(l.latitude) > .pi / 2 { c.error("\(p).latitude", "outside -pi/2...pi/2") }
            c.unique(l.districts.map(\.id), "\(p).districts")
            if l.districts.isEmpty { c.error("\(p).districts", "missing") }
            weather(l, p, &c)
            events(l, p, &c)
            if l.climate.monthlyMeanCelsius.count != 12 { c.error("\(p).climate.monthlyMeanCelsius", "expected 12 values") }
            for v in l.climate.monthlyMeanCelsius { c.finite(v, "\(p).climate.monthlyMeanCelsius") }
            c.nonnegative(l.climate.diurnalAmplitudeCelsius, "\(p).climate.diurnalAmplitudeCelsius")
            c.unit(l.climate.haze, "\(p).climate.haze")
            c.finite(l.climate.cloudTint, "\(p).climate.cloudTint")
        }
        return c.issues
    }

    private static func weather(_ l: LocationDefinition, _ p: String, _ c: inout IssueCollector) {
        c.unique(l.weather.map(\.id), "\(p).weather")
        let total = l.weather.reduce(0) { $0 + $1.weight }
        if abs(total - 100) > 1e-9 { c.error("\(p).weather", "weights total \(total), expected 100") }
        for (i, w) in l.weather.enumerated() {
            let q = "\(p).weather[\(i)]"
            c.identifier(w.id, "\(q).id")
            c.nonnegative(w.weight, "\(q).weight")
            look(w.look, "\(q).look", &c)
            if let s = w.substitute { look(s.look, "\(q).substitute.look", &c) }
        }
        if !l.weather.contains(where: { $0.gate == nil || $0.substitute != nil }) {
            c.error("\(p).weather", "at least one condition must be possible all year")
        }
    }

    private static func look(_ v: WeatherLook, _ p: String, _ c: inout IssueCollector) {
        for (value, name) in [(v.rain, "rain"), (v.snow, "snow"), (v.cloud, "cloud"), (v.fog, "fog"),
                              (v.dust, "dust"), (v.roadWetness, "roadWetness")] { c.unit(value, "\(p).\(name)") }
        c.nonnegative(v.wind, "\(p).wind")
        c.positive(v.visibility, "\(p).visibility")
        c.finite(v.airOffsetCelsius, "\(p).airOffsetCelsius")
    }

    private static func events(_ l: LocationDefinition, _ p: String, _ c: inout IssueCollector) {
        c.unique(l.events.map(\.id), "\(p).events")
        let ids = Set(l.events.map(\.id))
        let districts = Set(l.districts.map(\.id))
        let weather = Set(l.weather.map(\.id))
        if l.events.filter({ $0.tier == .ordinary }).count < 2 { c.error("\(p).events", "needs two ordinary events") }
        for (i, e) in l.events.enumerated() {
            let q = "\(p).events[\(i)]"
            c.identifier(e.id, "\(q).id")
            c.nonnegative(e.weight, "\(q).weight")
            c.positive(e.minDuration, "\(q).minDuration")
            if e.maxDuration < e.minDuration || !e.maxDuration.isFinite { c.error("\(q).maxDuration", "below minDuration") }
            c.nonnegative(e.cooldown, "\(q).cooldown")
            switch (e.tier, e.probability) {
            case (.rare, let chance?): c.unit(chance, "\(q).probability")
            case (.rare, nil): c.error("\(q).probability", "missing for a rare event")
            case (.ordinary, .some): c.error("\(q).probability", "only rare events use a probability")
            case (.ordinary, nil): break
            }
            for g in e.routeGroups where !districts.contains(g) { c.error("\(q).routeGroups", "unknown district \(g)") }
            for w in e.filter.weatherIDs ?? [] where !weather.contains(w) { c.error("\(q).filter.weatherIDs", "unknown \(w)") }
            for m in e.filter.months ?? [] where !(1...12).contains(m) { c.error("\(q).filter.months", "outside 1...12") }
            if let f = e.fallback, f == e.id || !ids.contains(f) { c.error("\(q).fallback", "no other event \(f)") }
        }
    }
}
