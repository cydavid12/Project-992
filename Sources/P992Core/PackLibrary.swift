import Foundation

public enum LocationStatus: Sendable {
    /// Decoded, validated and holding at least one playable segment.
    case ready(LocationManifest)
    /// No manifest, or a valid one whose media has not been produced.
    case missing(reason: String)
    /// Reported and skipped. Never replaced by another city under this name.
    case broken([ValidationIssue])
}

/// State of every installed location pack.
public struct PackLibrary: Sendable {
    public let locations: [String: LocationStatus]
    /// Catalog order, for stable reporting.
    public let order: [String]
    /// Optional cues that were dropped, by location.
    public let omissions: [String: [ValidationIssue]]

    /// Reads `<root>/<slug>/manifest.json` for all ten places. Never throws.
    /// - Parameter checkFiles: also confirm that each available file exists with the recorded size. Hashes belong to import time.
    public static func load(root: URL, catalog: Catalog, checkFiles: Bool = true) -> PackLibrary {
        var result: [String: LocationStatus] = [:]
        var omissions: [String: [ValidationIssue]] = [:]
        for location in catalog.locations {
            let folder = root.appendingPathComponent(location.id, isDirectory: true)
            let file = folder.appendingPathComponent("manifest.json")
            guard FileManager.default.fileExists(atPath: file.path) else {
                result[location.id] = .missing(reason: "no pack installed")
                continue
            }
            guard let data = try? Data(contentsOf: file) else {
                result[location.id] = .broken([.init(.error, "manifest.json", "unreadable")])
                continue
            }
            let report = ManifestValidator.validate(data: data, catalog: catalog)
            var issues = report.errors
            if let manifest = report.manifest, manifest.locationID != location.id {
                issues.append(.init(.error, "locationID", "folder is \(location.id)"))
            }
            if checkFiles, issues.isEmpty, let manifest = report.manifest {
                issues += fileIssues(manifest, folder: folder)
            }
            guard issues.isEmpty, let manifest = report.manifest else {
                result[location.id] = .broken(issues)
                continue
            }
            omissions[location.id] = report.issues.filter { $0.severity == .omitted }
            result[location.id] = manifest.segments.contains(where: \.isPlayable)
                ? .ready(manifest) : .missing(reason: "media not produced")
        }
        return PackLibrary(locations: result, order: catalog.locations.map(\.id), omissions: omissions)
    }

    public func manifest(_ id: String) -> LocationManifest? {
        if case .ready(let manifest)? = locations[id] { return manifest }
        return nil
    }

    public var playableLocationIDs: [String] { order.filter { manifest($0) != nil } }

    /// Nothing can play: leave the desktop visible.
    public var isEmpty: Bool { playableLocationIDs.isEmpty }

    /// One line for the menu, or nil when all ten are ready.
    public var statusLine: String? {
        let ready = playableLocationIDs.count
        guard ready < order.count else { return nil }
        if ready == 0 { return "No scenes installed" }
        let broken = order.filter { if case .broken? = locations[$0] { return true } else { return false } }.count
        let missing = order.count - ready - broken
        var parts = ["\(ready) of \(order.count) scenes ready"]
        if broken > 0 { parts.append("\(broken) damaged") }
        if missing > 0 { parts.append("\(missing) not installed") }
        return parts.joined(separator: ", ")
    }

    private static func fileIssues(_ manifest: LocationManifest, folder: URL) -> [ValidationIssue] {
        var issues: [ValidationIssue] = []
        for (i, segment) in manifest.segments.enumerated() where segment.media.status == .available {
            guard let path = segment.media.path else { continue }
            let field = "segments[\(i)].media.path"
            guard let url = try? RelativePath.resolve(path, under: folder) else {
                issues.append(.init(.error, field, "leaves the pack folder"))
                continue
            }
            let size = (try? FileManager.default.attributesOfItem(atPath: url.path))?[.size] as? NSNumber
            if size == nil {
                issues.append(.init(.error, field, "file not found"))
            } else if let expected = segment.media.bytes, size?.int64Value != expected {
                issues.append(.init(.error, field, "size differs from the manifest"))
            }
        }
        return issues
    }
}
