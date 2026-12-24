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

    /// Conditions for which this place has a loop, in the catalog's order.
    public static func conditions(at id: String, in library: PackLibrary) -> [WeatherKind] {
        let shown = Set((library.manifest(id)?.playableLoops ?? []).flatMap(\.weather))
        return WeatherKind.allCases.filter(shown.contains)
    }
}
