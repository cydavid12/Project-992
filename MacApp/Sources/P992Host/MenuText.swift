import Foundation
import P992Core

/// Wording and symbol names for the menu.
public enum MenuText {
    public static func place(_ id: String) -> String { Catalog.standard.location(id)?.name ?? id }

    public static func condition(_ kind: WeatherKind?, at id: String) -> String? {
        guard let kind else { return nil }
        if let option = Catalog.standard.location(id)?.weather.first(where: { $0.kind == kind }) { return option.label }
        return kind.rawValue.replacingOccurrences(of: "-", with: " ").capitalized
    }

    public static func symbol(_ kind: WeatherKind?, night: Bool) -> String {
        switch kind {
        case .clear?, nil: return night ? "moon.stars" : "sun.max"
        case .overcast?: return "cloud"
        case .brokenCloud?: return night ? "cloud.moon" : "cloud.sun"
        case .mist?: return "cloud.fog"
        case .rain?: return "cloud.rain"
        case .heavyRain?: return "cloud.heavyrain"
        case .storm?: return "cloud.bolt.rain"
        case .snow?: return "cloud.snow"
        case .dust?: return "sun.dust"
        case .wet?: return "drop"
        }
    }

    /// Says plainly what the installed scenes cannot show yet. Nil when there is something for every switch.
    public static func missingEvents(in library: PackLibrary) -> String? {
        let clips = library.order.flatMap { library.manifest($0)?.segments.filter { $0.kind == .event && $0.isPlayable } ?? [] }.compactMap(\.event)
        guard !clips.isEmpty else { return "No event scenes are installed yet, so these switches have nothing to show." }
        var missing: [String] = []
        if !clips.contains(where: { $0.kind == .spirited }) { missing.append("acceleration when plugged in") }
        if !clips.contains(where: { $0.occasion != nil && $0.occasion != .birthday }) { missing.append("calendar dates") }
        if !clips.contains(where: { $0.occasion == .birthday }) { missing.append("a birthday") }
        return missing.isEmpty ? nil : "No scenes are installed yet for \(missing.joined(separator: ", "))."
    }

    public struct CollectionLines: Equatable, Sendable {
        public var title: String
        /// One line per place that has events installed.
        public var rows: [String]
        public var secrets: String
        public var isComplete: Bool
    }

    /// The collection for the menu. Nil while no event scene is installed and nothing was ever seen.
    public static func collection(_ c: EventCollection) -> CollectionLines? {
        guard c.total > 0 || c.seen > 0 else { return nil }
        let rows = c.places.map { p -> String in
            let times = p.showings == 1 ? "1 showing" : "\(p.showings) showings"
            return "\(place(p.locationID)): \(p.seen) of \(p.total), \(times)" + (p.secretSeen ? ", secret found" : "")
        }
        return CollectionLines(title: c.isComplete ? "Collection complete: \(c.seen) of \(c.total) events" : "Collection: \(c.seen) of \(c.total) events",
                               rows: rows, secrets: "Secrets: \(c.secretsSeen) of \(c.secretTotal)", isComplete: c.isComplete)
    }

    /// "Stretch 3 of 40, Brooklyn Bridge" while a chapter is on screen, nil otherwise.
    public static func chapter(_ show: ShowClip?, in library: PackLibrary) -> String? {
        guard let show, let c = show.segment.chapter, let m = library.manifest(show.locationID) else { return nil }
        let filmed = Set(m.playableChapters.map { $0.chapter!.order }).count, planned = max(m.route?.chapters ?? 0, filmed)
        return "\(c.title), stretch \(c.order) of \(planned)" + (filmed < planned ? " (\(filmed) filmed)" : "")
    }

    /// Conditions for which this place has a loop, in the catalog's order.
    public static func conditions(at id: String, in library: PackLibrary) -> [WeatherKind] {
        let shown = Set((library.manifest(id)?.playableRoad ?? []).flatMap(\.weather))
        return WeatherKind.allCases.filter(shown.contains)
    }
}
