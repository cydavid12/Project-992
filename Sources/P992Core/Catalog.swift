import Foundation

public enum TrafficSide: String, Codable, Sendable, CaseIterable { case left, right }
public enum LocationSetting: String, Codable, Sendable, CaseIterable { case urban, nature }

/// Conditions shared by manifests, settings and the menu.
public enum WeatherKind: String, Codable, Sendable, CaseIterable {
    case clear, overcast, mist, rain, storm, snow, dust
    case brokenCloud = "broken-cloud"
    case heavyRain = "heavy-rain"
    /// Dry sky over a road that is still wet.
    case wet
}

public struct WeatherOption: Hashable, Sendable {
    public let kind: WeatherKind
    /// Wording for the menu.
    public let label: String
    /// Relative probability from the brief. The options of one place total 100.
    public let weight: Double
    /// Months in which it may be chosen automatically; nil means all year.
    public let months: Set<Int>?
}

public struct LocationDefinition: Hashable, Sendable, Identifiable {
    /// Stable slug, also the folder name of the pack.
    public let id: String
    public let name: String
    public let startMinute: Int
    public let trafficSide: TrafficSide
    public let setting: LocationSetting
    public let fictional: Bool
    public let outgoingID: String
    /// Radians. Used only for day length; an artistic choice for fictional places.
    public let latitude: Double
    public let weather: [WeatherOption]
}

/// The ten places in route order.
public struct Catalog: Hashable, Sendable {
    public let locations: [LocationDefinition]

    public func location(_ id: String) -> LocationDefinition? { locations.first { $0.id == id } }

    public static let standard: Catalog = {
        typealias Weather = (WeatherKind, String, Double)
        // Snow footage is held back outside these months; the brief asks for rain or residual snow instead.
        let snowMonths: Set<Int> = [11, 12, 1, 2, 3, 4]
        let rows: [(id: String, name: String, setting: LocationSetting, fictional: Bool, latitude: Double, weather: [Weather])] = [
            ("nocturne", "Nocturne", .urban, true, 41,
             [(.rain, "Steady rain", 40), (.overcast, "Damp overcast", 30), (.brokenCloud, "Broken clouds", 20), (.storm, "Thunderstorm", 10)]),
            ("norway", "Norway", .nature, false, 62,
             [(.clear, "Clear", 35), (.overcast, "Marine cloud", 30), (.rain, "Drizzle", 20), (.snow, "Snow", 15)]),
            ("iceland", "Iceland", .nature, false, 64,
             [(.brokenCloud, "Broken cloud", 35), (.mist, "Mist", 30), (.rain, "Wind-driven rain", 25), (.snow, "Snow showers", 10)]),
            ("swiss-alps", "Swiss Alps", .nature, false, 46.6,
             [(.clear, "Sun", 35), (.snow, "Light snow", 30), (.overcast, "Cloud", 25), (.mist, "Valley fog", 10)]),
            ("amalfi", "Amalfi Coast", .nature, false, 40.6,
             [(.clear, "Bright sun", 55), (.mist, "Sea haze", 25), (.rain, "Passing rain", 15), (.overcast, "Low coastal cloud", 5)]),
            ("elysium", "Elysium", .nature, true, 38,
             [(.clear, "High sun", 40), (.brokenCloud, "Broken cloud", 30), (.mist, "Drifting mist", 20), (.rain, "Warm shower", 10)]),
            ("miami", "Miami", .urban, false, 25.8,
             [(.clear, "Clear", 40), (.brokenCloud, "Humid broken cloud", 30), (.rain, "Tropical shower", 25), (.storm, "Distant storm", 5)]),
            ("dubai", "Dubai", .urban, false, 25.2,
             [(.clear, "Dry and clear", 50), (.mist, "High haze", 25), (.dust, "Windblown dust", 20), (.rain, "Brief rain", 5)]),
            ("new-york", "New York", .urban, false, 40.7,
             [(.clear, "Dry evening", 30), (.wet, "Recent rain", 30), (.rain, "Steady rain", 25), (.snow, "Snow", 15)]),
            ("tokyo", "Tokyo", .urban, false, 35.7,
             [(.rain, "Light rain", 35), (.heavyRain, "Heavy rain", 20), (.wet, "Recently wet", 30), (.clear, "Dry and clear", 15)]),
        ]
        return Catalog(locations: rows.enumerated().map { index, row in
            LocationDefinition(
                id: row.id, name: row.name, startMinute: index * RouteSchedule.slotMinutes,
                trafficSide: row.id == "tokyo" ? .left : .right, setting: row.setting, fictional: row.fictional,
                outgoingID: rows[(index + 1) % rows.count].id, latitude: row.latitude * .pi / 180,
                weather: row.weather.map { WeatherOption(kind: $0.0, label: $0.1, weight: $0.2, months: $0.0 == .snow ? snowMonths : nil) })
        })
    }()
}
