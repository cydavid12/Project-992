import AppIntents
import P992Core
import P992Host

// Actions for the Shortcuts app and Siri. They run inside the wallpaper app and need no permission.
// macOS finds them only when the app bundle holds Metadata.appintents, which Xcode's appintentsmetadataprocessor writes.

enum PlaceChoice: String, AppEnum {
    case nocturne, norway, iceland, swissAlps = "swiss-alps", amalfi, elysium, miami, dubai, newYork = "new-york", tokyo
    static let typeDisplayRepresentation: TypeDisplayRepresentation = "Place"
    static let caseDisplayRepresentations: [PlaceChoice: DisplayRepresentation] = [
        .nocturne: "Nocturne", .norway: "Norway", .iceland: "Iceland", .swissAlps: "Swiss Alps", .amalfi: "Amalfi Coast",
        .elysium: "Elysium", .miami: "Miami", .dubai: "Dubai", .newYork: "New York", .tokyo: "Tokyo",
    ]
}

enum ModeChoice: String, AppEnum {
    case automatic, stay, roadTrip = "road-trip", calm, show
    static let typeDisplayRepresentation: TypeDisplayRepresentation = "Drive Mode"
    static let caseDisplayRepresentations: [ModeChoice: DisplayRepresentation] = [
        .automatic: "Automatic", .stay: "Stay in This Place", .roadTrip: "Road Trip", .calm: "Calm", .show: "Show",
    ]
}

enum MuteChoice: String, AppEnum {
    case toggle, on, off
    static let typeDisplayRepresentation: TypeDisplayRepresentation = "Mute"
    static let caseDisplayRepresentations: [MuteChoice: DisplayRepresentation] = [.toggle: "Toggle", .on: "Mute", .off: "Unmute"]
}

enum IntentProblem: Error, CustomLocalizedStringResourceConvertible {
    case notReady, notInstalled, noPicture
    var localizedStringResource: LocalizedStringResource {
        switch self {
        case .notReady: return "Project 992 is still starting."
        case .notInstalled: return "The scenes of this place are not installed."
        case .noPicture: return "There is no picture on screen."
        }
    }
}

@MainActor
private func model() throws -> AppModel {
    guard let m = AppModel.current else { throw IntentProblem.notReady }
    return m
}

struct NextPlaceIntent: AppIntent {
    static let title: LocalizedStringResource = "Next Place"
    static let description = IntentDescription("Drives the wallpaper on to the next place.")
    @MainActor func perform() async throws -> some IntentResult { try model().next(); return .result() }
}

struct ChoosePlaceIntent: AppIntent {
    static let title: LocalizedStringResource = "Choose Place"
    static let description = IntentDescription("Drives the wallpaper to a place and stays there.")
    @Parameter(title: "Place") var place: PlaceChoice
    static var parameterSummary: some ParameterSummary { Summary("Drive to \(\.$place)") }
    @MainActor func perform() async throws -> some IntentResult {
        let m = try model()
        guard m.menu.playable.contains(place.rawValue) else { throw IntentProblem.notInstalled }
        m.choose(location: place.rawValue)
        return .result()
    }
}

struct ChooseModeIntent: AppIntent {
    static let title: LocalizedStringResource = "Choose Drive Mode"
    static let description = IntentDescription("Changes how the wallpaper drives.")
    @Parameter(title: "Mode") var mode: ModeChoice
    static var parameterSummary: some ParameterSummary { Summary("Set the drive mode to \(\.$mode)") }
    @MainActor func perform() async throws -> some IntentResult {
        guard let mode = DriveMode(rawValue: mode.rawValue) else { throw IntentProblem.notReady }
        try model().choose(mode: mode)
        return .result()
    }
}

struct MuteIntent: AppIntent {
    static let title: LocalizedStringResource = "Mute Wallpaper"
    static let description = IntentDescription("Mutes or unmutes the wallpaper's sound.")
    @Parameter(title: "Action", default: .toggle) var choice: MuteChoice
    @MainActor func perform() async throws -> some IntentResult {
        let m = try model()
        switch choice {
        case .toggle: m.toggleMute()
        case .on: m.mute(true)
        case .off: m.mute(false)
        }
        return .result()
    }
}

struct PhotoIntent: AppIntent {
    static let title: LocalizedStringResource = "Photo Mode"
    static let description = IntentDescription("Holds the picture and shows the buttons to save it.")
    @MainActor func perform() async throws -> some IntentResult {
        guard try model().openPhoto() else { throw IntentProblem.noPicture }
        return .result()
    }
}

struct WallpaperShortcuts: AppShortcutsProvider {
    static var appShortcuts: [AppShortcut] {
        AppShortcut(intent: NextPlaceIntent(), phrases: ["Next place in \(.applicationName)"], shortTitle: "Next Place", systemImageName: "forward.fill")
        AppShortcut(intent: ChoosePlaceIntent(), phrases: ["Choose a place in \(.applicationName)"], shortTitle: "Choose Place", systemImageName: "map")
        AppShortcut(intent: ChooseModeIntent(), phrases: ["Change the drive mode in \(.applicationName)"], shortTitle: "Drive Mode", systemImageName: "steeringwheel")
        AppShortcut(intent: MuteIntent(), phrases: ["Mute \(.applicationName)"], shortTitle: "Mute", systemImageName: "speaker.slash.fill")
        AppShortcut(intent: PhotoIntent(), phrases: ["Take a photo in \(.applicationName)"], shortTitle: "Photo Mode", systemImageName: "camera")
    }
}
