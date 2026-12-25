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

public enum SchemaError: Error, Hashable, Sendable {
    case notAnObject
    case missingVersion
    case unsupported(found: Int, supported: Int)
}

/// Reads only the version, so a newer file is reported as unsupported instead of as a confusing decoding failure.
public enum SchemaProbe {
    private struct Header: Decodable { let schemaVersion: Int? }

    public static func require(_ supported: Int, in data: Data) throws {
        let header: Header
        do { header = try JSONDecoder().decode(Header.self, from: data) } catch { throw SchemaError.notAnObject }
        guard let found = header.schemaVersion else { throw SchemaError.missingVersion }
        guard found == supported else { throw SchemaError.unsupported(found: found, supported: supported) }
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

    public static func validate(data: Data, catalog: Catalog = .standard) -> ValidationReport {
        do {
            try SchemaProbe.require(P992Version.manifest, in: data)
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

    public static func validate(_ input: LocationManifest, catalog: Catalog = .standard) -> ValidationReport {
        var manifest = input
        var c = IssueCollector()

        if manifest.schemaVersion != P992Version.manifest { c.error("schemaVersion", "unsupported \(manifest.schemaVersion)") }
        if manifest.units != .standard { c.error("units", "expected \(Units.standard)") }
        if manifest.packVersion < 1 { c.error("packVersion", "must be at least 1") }

        if let definition = catalog.location(manifest.locationID) {
            if manifest.startMinute != definition.startMinute { c.error("startMinute", "catalog says \(definition.startMinute)") }
            if manifest.trafficSide != definition.trafficSide { c.error("trafficSide", "catalog says \(definition.trafficSide.rawValue)") }
            if manifest.outgoingID != definition.outgoingID { c.error("outgoingID", "catalog says \(definition.outgoingID)") }
        } else {
            c.error("locationID", "not in the catalog: \(manifest.locationID)")
        }

        c.unique(manifest.segments.map(\.id), "segments")
        for index in manifest.segments.indices where ![.event, .chapter, .bridge].contains(manifest.segments[index].kind) { check(&manifest.segments[index], at: "segments[\(index)]", &c) }
        for kind in [SegmentKind.departure, .arrival] where manifest.segments.filter({ $0.kind == kind }).count > 1 {
            c.error("segments", "more than one \(kind.rawValue)")
        }
        if let route = manifest.route, route.chapters < 1 { c.error("route.chapters", "must be at least 1") }
        // Chapters arrive one by one over weeks: a bad one is left out and the rest of the route plays.
        let whole = manifest, pace = whole.segments.first { $0.kind == .chapter && $0.frameRate.isValid }?.frameRate
        manifest.segments = whole.segments.enumerated().compactMap { index, s in
            guard s.kind == .chapter || s.kind == .bridge else { return s }
            let p = "segments[\(index)]"
            var kept = s, own = IssueCollector()
            check(&kept, at: p, &own)
            if let problem = problem(s, in: whole) { own.error("\(p).\(s.kind.rawValue)", problem) }
            if let pace, s.frameRate != pace { own.error("\(p).frameRate", "all chapters and bridges of a place play at one rate") }
            c.issues += own.issues.map { .init(.omitted, $0.field, $0.message) }
            return own.issues.contains { $0.severity == .error } ? nil : kept
        }
        // An event is an extra: a bad one is left out and the drive stays usable.
        let drive = manifest
        manifest.segments = drive.segments.enumerated().compactMap { index, s in
            guard s.kind == .event else { return s }
            var kept = s, own = IssueCollector()
            check(&kept, at: "segments[\(index)]", &own)
            var reasons = own.issues
            if let problem = s.event.map({ $0.problem(s, loop: drive.segment($0.loop)) }) ?? "missing" {
                reasons.append(.init(.error, "segments[\(index)].event", problem))
            }
            c.issues += reasons.map { .init(.omitted, $0.field, $0.message) }
            return reasons.contains { $0.severity == .error } ? nil : kept
        }
        if let fallback = manifest.fallbackSegmentID, manifest.segment(fallback)?.kind != .loop {
            c.error("fallbackSegmentID", "no loop \(fallback)")
        }
        return ValidationReport(manifest: manifest, issues: c.issues)
    }

    private static func problem(_ s: Segment, in m: LocationManifest) -> String? {
        if s.kind == .bridge {
            guard let b = s.bridge else { return "missing" }
            // The neighbour may simply not be filmed yet, so an unknown name is no fault.
            if let i = b.inside, i.start < 0 || i.count <= 0 || i.end > s.frameCount { return "inside must lie in the clip" }
            return b.after != nil && b.after == b.before ? "after and before name the same chapter" : nil
        }
        guard let c = s.chapter else { return "missing" }
        if c.order < 1 || c.order > m.route?.chapters ?? .max { return "order \(c.order) is not on the route" }
        if c.title.isEmpty { return "title is empty" }
        if c.priority < 1 { return "priority starts at 1" }
        if let f = c.arrivalFrame, f < 0 || f >= s.frameCount - 60 { return "arrivalFrame must lie well inside the chapter" }
        if c.calm.contains(where: { $0.start < 0 || $0.count <= 0 || $0.end > s.frameCount }) { return "calm must lie inside the chapter" }
        return nil
    }

    private static func check(_ s: inout Segment, at p: String, _ c: inout IssueCollector) {
        c.identifier(s.id, "\(p).id")
        do { try RelativePath.check(s.recipe) } catch { c.error("\(p).recipe", "\(error)") }
        if !s.frameRate.isValid { c.error("\(p).frameRate", "numerator and denominator must be positive") }
        if s.frameCount <= 0 { c.error("\(p).frameCount", "must be greater than zero") }
        if s.frameRate.isValid, s.frameCount > 0 {
            switch s.kind {
            case .loop:
                if s.duration < Segment.minimumLoopSeconds { c.error("\(p).frameCount", "a loop lasts at least \(Segment.minimumLoopSeconds) s") }
            case .departure, .arrival:
                if abs(s.duration - RouteSchedule.tunnelHalfSeconds) > 0.5 / s.frameRate.value {
                    c.error("\(p).frameCount", "a \(s.kind.rawValue) lasts exactly \(RouteSchedule.tunnelHalfSeconds) s")
                }
            case .chapter:
                if !Segment.chapterSeconds.contains(s.duration) {
                    c.error("\(p).frameCount", "a chapter lasts \(Int(Segment.chapterSeconds.lowerBound)) to \(Int(Segment.chapterSeconds.upperBound)) s")
                }
            case .bridge:
                if !Segment.bridgeSeconds.contains(s.duration) {
                    c.error("\(p).frameCount", "a bridge lasts \(Int(Segment.bridgeSeconds.lowerBound)) to \(Int(Segment.bridgeSeconds.upperBound)) s")
                }
            case .event: break
            }
        }
        if s.kind != .event, s.event != nil { c.error("\(p).event", "only for kind event") }
        if s.kind != .chapter, s.chapter != nil { c.error("\(p).chapter", "only for kind chapter") }
        if s.kind != .bridge, s.bridge != nil { c.error("\(p).bridge", "only for kind bridge") }
        if s.kind != .loop, s.gate != nil { c.error("\(p).gate", "only for kind loop") }
        for stop in s.stops where !s.kind.isRoad || stop.start < 0 || stop.count <= 0 || stop.end > s.frameCount {
            c.error("\(p).stops", "must lie inside a loop or chapter")
        }
        if let seam = s.seam { c.identifier(seam, "\(p).seam") }

        check(s.media, at: "\(p).media", video: true, &c)

        if !SunMark.usable(s.sun) || (s.sun.last?.frame ?? 0) > s.frameCount {
            s.sun = []
            c.issues.append(.init(.omitted, "\(p).sun", "marks need rising frames inside the clip, positions near 0...1 and strength 0...1"))
        }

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
