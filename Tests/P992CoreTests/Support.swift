import Foundation
import XCTest
@testable import P992Core

let newYork = TimeZone(identifier: "America/New_York")!
let berlin = TimeZone(identifier: "Europe/Berlin")!
let utc = TimeZone(identifier: "UTC")!

func instant(_ y: Int, _ mo: Int, _ d: Int, _ h: Int, _ mi: Int, _ s: Double = 0, _ zone: TimeZone = utc) -> Date {
    var c = Calendar(identifier: .gregorian)
    c.timeZone = zone
    return c.date(from: DateComponents(year: y, month: mo, day: d, hour: h, minute: mi))!.addingTimeInterval(s)
}

let available = MediaSource(status: .available, path: "media/x.mov", sha256: String(repeating: "0", count: 64), bytes: 4, codec: "hevc",
                            width: 2560, height: 1664, sourceWidth: 2560, sourceHeight: 1664, color: ColorTags())

func clip(_ id: String, _ kind: SegmentKind = .loop, seconds: Int = 60, seam: String? = "main", weather: [WeatherKind] = [],
          bands: [LightBand] = [], media: MediaSource = available) -> Segment {
    Segment(id: id, kind: kind, recipe: "Tests/fixture", media: media, frameCount: seconds * 30, seam: seam, weather: weather, lightBands: bands)
}

func pack(_ id: String, _ segments: [Segment], fallback: String? = nil) -> LocationManifest {
    let l = Catalog.standard.location(id)!
    return LocationManifest(locationID: id, startMinute: l.startMinute, trafficSide: l.trafficSide, outgoingID: l.outgoingID,
                            segments: segments, fallbackSegmentID: fallback)
}

func planner(_ packs: [LocationManifest], seed: UInt64 = 7, lock: WeatherKind? = nil) -> PlaybackPlanner {
    var all = Dictionary(uniqueKeysWithValues: RouteSchedule.defaultOrder.map { ($0, LocationStatus.missing(reason: "test")) })
    for p in packs { all[p.locationID] = .ready(p) }
    return PlaybackPlanner(library: PackLibrary(locations: all), installationSeed: seed, weatherLock: lock)
}

/// Every place with the given loops and both tunnel halves.
func fullPlanner(_ loops: [Segment], tunnels: Bool = true) -> PlaybackPlanner {
    let ends = tunnels ? [clip("out", .departure, seconds: 12), clip("in", .arrival, seconds: 12)] : []
    return planner(RouteSchedule.defaultOrder.map { pack($0, loops + ends) })
}
