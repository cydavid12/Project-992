import Foundation
import P992Core
import P992Host

let usage = """
usage: p992-import [--move] [--replace] <pack folder> ...
       p992-import --list

Checks each folder (manifest.json plus its files) against its SHA-256 checksums and installs it for the wallpaper.
  --move      move the files instead of copying them
  --replace   install even if packVersion was not raised
  --list      show what is installed
"""

func fail(_ text: String) { FileHandle.standardError.write(Data((text + "\n").utf8)) }

let support = SupportFolder.standard()
var importer = PackImporter(mediaRoot: support.media)
importer.progress = { print($0) }
var folders: [String] = []
var list = false
for argument in CommandLine.arguments.dropFirst() {
    switch argument {
    case "--move": importer.moves = true
    case "--replace": importer.replaces = true
    case "--list": list = true
    case "-h", "--help": print(usage); exit(0)
    case let option where option.hasPrefix("-"): fail("unknown option \(option)\n\(usage)"); exit(64)
    default: folders.append(argument)
    }
}
guard list || !folders.isEmpty else { fail(usage); exit(64) }

var failures: Int32 = 0
for folder in folders {
    do {
        switch try importer.importPack(from: URL(fileURLWithPath: folder, isDirectory: true)) {
        case .installed(let id, let version, let files, let bytes):
            print("\(id): installed version \(version), \(files) files, \(bytes) bytes")
        case .alreadyInstalled(let id, let version):
            print("\(id): version \(version) is already installed")
        }
    } catch {
        fail("\(folder): \(error)")
        failures = 1
    }
}
if list {
    let library = PackLibrary.load(root: support.media)
    for id in library.order {
        switch library.locations[id] {
        case .ready(let m)?: print("\(id): version \(m.packVersion), \(m.playableLoops.count) loops, \(m.playableChapters.count) chapters")
        case .broken(let issues)?: print("\(id): damaged: \(issues.first?.description ?? "")")
        case .missing(let reason)?: print("\(id): \(reason)")
        case nil: break
        }
        for issue in library.omissions[id] ?? [] { print("  \(issue)") }
    }
}
exit(failures)
