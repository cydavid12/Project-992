import Foundation

public enum LocationStatus: Sendable {
    /// Decoded, validated and holding at least one playable loop or chapter.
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
    /// Clips and side files that were dropped from an otherwise usable pack, by location.
    public let omissions: [String: [ValidationIssue]]

    public init(locations: [String: LocationStatus], order: [String] = RouteSchedule.defaultOrder,
                omissions: [String: [ValidationIssue]] = [:]) {
        self.locations = locations; self.order = order; self.omissions = omissions
    }

    /// Reads `<root>/<slug>/manifest.json` for all ten places. Never throws.
    /// - Parameter checkFiles: also confirm that each available file exists with the recorded size. Hashes belong to import time.
    public static func load(root: URL, catalog: Catalog = .standard, checkFiles: Bool = true) -> PackLibrary {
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
            guard issues.isEmpty, var manifest = report.manifest else {
                result[location.id] = .broken(issues)
                continue
            }
            // One damaged file must not take the other loops of the place with it.
            let damaged = checkFiles ? dropDamagedFiles(&manifest, folder: folder) : []
            omissions[location.id] = report.issues.filter { $0.severity == .omitted } + damaged
            if !manifest.playableRoad.isEmpty {
                result[location.id] = .ready(manifest)
            } else if damaged.isEmpty {
                result[location.id] = .missing(reason: "media not produced")
            } else {
                result[location.id] = .broken(damaged)
            }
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

    private static func dropDamagedFiles(_ manifest: inout LocationManifest, folder: URL) -> [ValidationIssue] {
        var issues: [ValidationIssue] = []
        for (i, segment) in manifest.segments.enumerated() where segment.media.status == .available {
            guard let problem = problem(with: segment.media, folder: folder) else { continue }
            manifest.segments[i].media = .missing
            issues.append(.init(.omitted, "segments[\(i)].media.path", problem))
        }
        return issues
    }

    private static func problem(with media: MediaSource, folder: URL) -> String? {
        guard let path = media.path, let url = try? RelativePath.resolve(path, under: folder) else { return "leaves the pack folder" }
        guard let size = (try? FileManager.default.attributesOfItem(atPath: url.path))?[.size] as? NSNumber else { return "file not found" }
        return size.int64Value == media.bytes ? nil : "size differs from the manifest"
    }
}
