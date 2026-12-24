import Foundation
import P992Core

/// Wording and symbols of the trip log.
public enum TripText {
    /// One decimal below 100, whole numbers with thin groups above. `estimated` puts "about" in front.
    public static func distance(_ metres: Double, miles: Bool, estimated: Bool) -> String {
        let v = max(0, metres) / (miles ? 1609.344 : 1000), unit = miles ? "mi" : "km"
        var text: String
        if v < 99.95 {
            let tenths = Int((v * 10).rounded())
            text = "\(tenths / 10).\(tenths % 10)"
        } else {
            text = ""
            for (i, c) in String(Int(v.rounded())).reversed().enumerated() { if i > 0, i % 3 == 0 { text.append(",") }; text.append(c) }
            text = String(text.reversed())
        }
        return (estimated ? "about " : "") + "\(text) \(unit)"
    }

    public static func visits(_ n: Int) -> String { n == 1 ? "1 visit" : "\(n) visits" }

    public static func summary(_ log: TripLog, streak: Int) -> String {
        func days(_ n: Int) -> String { n == 1 ? "1 day" : "\(n) days" }
        guard !log.isEmpty else { return "The log starts with the first drive." }
        var parts = ["\(log.places.count) of \(RouteSchedule.slotCount) places", "driven on \(days(log.days))"]
        if streak > 0 { parts.append("streak \(days(streak))") }
        if log.longestStreak > streak { parts.append("longest \(days(log.longestStreak))") }
        return parts.joined(separator: ", ")
    }

    /// A locked card names only how rare it is.
    public static func title(_ e: AlbumEntry) -> String {
        if let title = e.title { return title }
        return e.isSecret ? "Secret" : "Not seen yet (\(e.rarity.rawValue))"
    }

    /// SF Symbol of a card. A locked secret does not even show its kind.
    public static func symbol(_ e: AlbumEntry) -> String {
        if e.isLocked, e.isSecret { return "questionmark" }
        switch e.subject {
        case .car: return "car.fill"
        case .rail: return "tram.fill"
        case .boat: return "ferry.fill"
        case .aircraft: return "airplane"
        case .animal: return "pawprint.fill"
        case .figure: return "figure.stand"
        case .sky: return "sparkles"
        case .crash: return "exclamationmark.triangle.fill"
        case .other: return "star.fill"
        }
    }
}
