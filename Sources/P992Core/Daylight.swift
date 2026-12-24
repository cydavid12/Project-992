import Foundation

public enum LightBand: String, Codable, Sendable, CaseIterable { case day, golden, twilight, night }

/// Artistic daylight: the Mac's own clock at the latitude of the place, with solar noon at 12:00 standard time.
public enum Daylight {
    /// Sun height in radians.
    public static func solarElevation(date: CivilDate, secondOfDay: Double, latitude: Double, daylightSavingOffset: Double) -> Double {
        let hourAngle = (secondOfDay - daylightSavingOffset - 43_200) / 86_400 * 2 * Double.pi
        let declination = -23.44 * Double.pi / 180 * cos(2 * .pi / 365.25 * Double(date.dayOfYear + 10))
        return asin(Num.clamp(sin(latitude) * sin(declination) + cos(latitude) * cos(declination) * cos(hourAngle), -1, 1))
    }

    public static func lightBand(elevation: Double) -> LightBand {
        let degrees = elevation * 180 / .pi
        if degrees > 6 { return .day }
        if degrees > -1 { return .golden }
        return degrees > -12 ? .twilight : .night
    }
}
