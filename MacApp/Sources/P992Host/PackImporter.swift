import Foundation
import P992Core

public struct ImportError: Error, CustomStringConvertible, Sendable {
    public let description: String
    init(_ text: String) { description = text }
}

/// Fixed places on disk. Everything the app keeps lives below one folder.
public struct SupportFolder: Sendable {
    public let root: URL
    public var media: URL { root.appendingPathComponent("Media", isDirectory: true) }
    public var state: URL { root.appendingPathComponent("state.json") }
    public init(root: URL) { self.root = root }

    /// `P992_HOME` if set, else Application Support. Tools/pack_common.py uses the same rule.
    public static func standard(environment: [String: String] = ProcessInfo.processInfo.environment) -> SupportFolder {
        if let home = environment["P992_HOME"], !home.isEmpty {
            return SupportFolder(root: URL(fileURLWithPath: (home as NSString).expandingTildeInPath, isDirectory: true))
        }
        let user = FileManager.default.homeDirectoryForCurrentUser
        #if os(macOS)
        return SupportFolder(root: user.appendingPathComponent("Library/Application Support/Project992", isDirectory: true))
        #else
        return SupportFolder(root: user.appendingPathComponent(".local/share/Project992", isDirectory: true))
        #endif
    }
}

/// Copies a finished pack into the media folder. Every file is checked against its SHA-256 before the pack becomes visible, and
/// the switch from old to new is two renames, so an interruption leaves either the old pack or the new one.
public struct PackImporter {
    public enum Outcome: Equatable {
        case installed(locationID: String, packVersion: Int, files: Int, bytes: Int64)
        case alreadyInstalled(locationID: String, packVersion: Int)
    }

    public let mediaRoot: URL
    /// Space that must remain free afterwards.
    public var reserve: Int64 = 5_000_000_000
    /// Move files instead of copying them: no second copy on disk, but the source folder is used up.
    public var moves = false
    /// Install even when the version number was not raised.
    public var replaces = false
    public var progress: (String) -> Void = { _ in }
    private let fm = FileManager.default

    public init(mediaRoot: URL) { self.mediaRoot = mediaRoot }

    public func importPack(from folder: URL) throws -> Outcome {
        guard let data = try? Data(contentsOf: folder.appendingPathComponent("manifest.json")) else {
            throw ImportError("no readable manifest.json in \(folder.lastPathComponent)")
        }
        let report = ManifestValidator.validate(data: data)
        // At playback a bad side file is skipped; here it can still be fixed, so it is refused.
        guard let manifest = report.manifest, report.issues.isEmpty else {
            throw ImportError(report.issues.map { "\($0.field): \($0.message)" }.joined(separator: "\n"))
        }
        guard !manifest.playableRoad.isEmpty else { throw ImportError("the pack has no finished loop or chapter") }
        let id = manifest.locationID
        let installed = mediaRoot.appendingPathComponent(id, isDirectory: true)
        guard folder.standardizedFileURL.resolvingSymlinksInPath() != installed.standardizedFileURL.resolvingSymlinksInPath() else {
            throw ImportError("this folder is already the installed pack")
        }

        try fm.createDirectory(at: mediaRoot, withIntermediateDirectories: true)
        let lock = open(mediaRoot.appendingPathComponent(".import.lock").path, O_CREAT | O_RDWR, 0o644)
        guard lock >= 0 else { throw ImportError("cannot write to the media folder") }
        defer { close(lock) }
        guard flock(lock, LOCK_EX | LOCK_NB) == 0 else { throw ImportError("another import is running") }
        try recover(id)

        if let old = try? Data(contentsOf: installed.appendingPathComponent("manifest.json")),
           let current = ManifestValidator.validate(data: old).manifest, !replaces {
            let healthy = PackLibrary.load(root: mediaRoot).omissions[id]?.isEmpty ?? false
            if current == manifest, healthy { return .alreadyInstalled(locationID: id, packVersion: current.packVersion) }
            guard current != manifest else { return try install(manifest, data, folder, installed) }
            guard manifest.packVersion > current.packVersion else {
                throw ImportError("version \(current.packVersion) of \(id) is installed and this pack is version \(manifest.packVersion); raise packVersion or use --replace")
            }
        }
        return try install(manifest, data, folder, installed)
    }

    private func install(_ manifest: LocationManifest, _ data: Data, _ folder: URL, _ installed: URL) throws -> Outcome {
        let id = manifest.locationID
        let staging = mediaRoot.appendingPathComponent(".incoming-\(id)", isDirectory: true)
        try fm.createDirectory(at: staging, withIntermediateDirectories: true)

        var files: [String: MediaSource] = [:]
        for s in manifest.segments {
            for m in [s.media] + s.layers.sources.map(\.source) where m.status == .available {
                guard let path = m.path else { continue }
                if let other = files[path], other.sha256 != m.sha256 { throw ImportError("\(path) is listed with two different checksums") }
                files[path] = m
            }
        }
        // A route grows chapter by chapter. Films that are installed already were checked then: they are taken over without a
        // second copy, and the new pack need not bring them along. The old folder keeps its own names until the switch.
        if !replaces, let old = try? Data(contentsOf: installed.appendingPathComponent("manifest.json")), let current = ManifestValidator.validate(data: old).manifest {
            for s in current.segments {
                for m in [s.media] + s.layers.sources.map(\.source) where m.status == .available {
                    guard let path = m.path, files[path]?.sha256 == m.sha256, files[path]?.bytes == m.bytes,
                          let from = try? RelativePath.resolve(path, under: installed), size(from) == m.bytes else { continue }
                    let to = staging.appendingPathComponent(path)
                    if size(to) == m.bytes { continue }
                    try fm.createDirectory(at: to.deletingLastPathComponent(), withIntermediateDirectories: true)
                    try? fm.removeItem(at: to)
                    try? fm.linkItem(at: from, to: to)
                }
            }
        }
        // Files checked by an interrupted run are recognised by their final name.
        let open = files.filter { size(staging.appendingPathComponent($0.key)) != $0.value.bytes }
        if !moves {
            let need = open.values.reduce(Int64(0)) { $0 + ($1.bytes ?? 0) }
            let free = (try fm.attributesOfFileSystem(forPath: mediaRoot.path)[.systemFreeSize] as? NSNumber)?.int64Value ?? 0
            guard free - need >= reserve else {
                throw ImportError("not enough space: the pack needs \(need) bytes, \(free) are free and \(reserve) must stay free")
            }
        }

        var total: Int64 = 0
        for (path, media) in files.sorted(by: { $0.key < $1.key }) {
            let source: URL
            do { source = try RelativePath.resolve(path, under: folder) } catch { throw ImportError("\(path): \(error)") }
            total += media.bytes ?? 0
            let target = staging.appendingPathComponent(path)
            if open[path] == nil { continue }
            guard size(source) == media.bytes else { throw ImportError("\(path): missing, or its size differs from the manifest") }
            progress("\(id): checking \(path)")
            try fm.createDirectory(at: target.deletingLastPathComponent(), withIntermediateDirectories: true)
            let part = target.appendingPathExtension("part")
            try? fm.removeItem(at: part)
            guard try transfer(source, to: moves ? nil : part) == media.sha256 else {
                try? fm.removeItem(at: part)
                throw ImportError("\(path): damaged, its checksum differs from the manifest. Nothing was installed.")
            }
            try? fm.removeItem(at: target)
            try fm.moveItem(at: moves ? source : part, to: target)
        }
        try data.write(to: staging.appendingPathComponent("manifest.json"), options: .atomic)

        let old = mediaRoot.appendingPathComponent(".old-\(id)", isDirectory: true)
        if fm.fileExists(atPath: installed.path) { try fm.moveItem(at: installed, to: old) }
        do { try fm.moveItem(at: staging, to: installed) } catch {
            if fm.fileExists(atPath: old.path) { try? fm.moveItem(at: old, to: installed) }
            throw error
        }
        try? fm.removeItem(at: old)
        return .installed(locationID: id, packVersion: manifest.packVersion, files: files.count, bytes: total)
    }

    /// Finishes or undoes a switch that was interrupted between its two renames.
    private func recover(_ id: String) throws {
        let old = mediaRoot.appendingPathComponent(".old-\(id)"), installed = mediaRoot.appendingPathComponent(id)
        guard fm.fileExists(atPath: old.path) else { return }
        if fm.fileExists(atPath: installed.path) { try fm.removeItem(at: old) } else { try fm.moveItem(at: old, to: installed) }
    }

    private func size(_ url: URL) -> Int64? {
        guard let a = try? fm.attributesOfItem(atPath: url.path), a[.type] as? FileAttributeType == .typeRegular else { return nil }
        return (a[.size] as? NSNumber)?.int64Value
    }

    /// Reads once, hashing and optionally writing the same bytes.
    private func transfer(_ source: URL, to target: URL?) throws -> String {
        let input = try FileHandle(forReadingFrom: source)
        defer { try? input.close() }
        var output: FileHandle?
        if let target {
            guard fm.createFile(atPath: target.path, contents: nil) else { throw ImportError("cannot write to the media folder") }
            output = try FileHandle(forWritingTo: target)
        }
        defer { try? output?.close() }
        var hash = Checksum()
        while true {
            let more: Bool = try autoreleasing {
                guard let block = try input.read(upToCount: 4 << 20), !block.isEmpty else { return false }
                hash.update(block)
                try output?.write(contentsOf: block)
                return true
            }
            if !more { break }
        }
        try output?.synchronize()
        return hash.finish()
    }

    private func autoreleasing<T>(_ body: () throws -> T) rethrows -> T {
        #if canImport(ObjectiveC)
        return try autoreleasepool(invoking: body)
        #else
        return try body()
        #endif
    }
}
