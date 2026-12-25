import AppKit
import P992Core
import P992Host
import SwiftUI

struct MenuView: View {
    @ObservedObject var model: AppModel

    var body: some View {
        Group {
            if model.showsSettings { ScrollView { SettingsView(model: model) }.frame(height: 560) } else { main }
        }
        .padding(16)
        .frame(width: 316)
        .animation(NSWorkspace.shared.accessibilityDisplayShouldReduceMotion ? nil : .easeOut(duration: 0.15), value: model.showsSettings)
        .onExitCommand { NSApp.keyWindow?.close() }
    }

    private var main: some View {
        VStack(alignment: .leading, spacing: 12) {
            VStack(alignment: .leading, spacing: 4) {
                HStack {
                    Text(model.menu.place).font(.system(size: 16, weight: .semibold))
                    Spacer()
                    if model.menu.manualLocationID != nil {
                        Image(systemName: "hand.raised").foregroundStyle(.secondary).accessibilityLabel("Chosen by hand")
                    }
                }
                HStack(spacing: 6) {
                    if let condition = model.menu.condition {
                        Image(systemName: model.menu.symbol).accessibilityHidden(true)
                        Text(condition)
                    }
                    TimelineView(.everyMinute) { Text($0.date, style: .time) }
                }
                .font(.callout).foregroundStyle(.secondary)
                if let chapter = model.menu.chapter { Text(chapter).font(.callout).foregroundStyle(.secondary) }
                if let pending = model.menu.pending {
                    Label("Next: \(pending)", systemImage: "arrow.triangle.turn.up.right.diamond").font(.callout).foregroundStyle(.secondary)
                }
                ForEach(model.menu.timers, id: \.self) { Text($0).font(.callout).foregroundStyle(.secondary) }
                if let notice = model.menu.notice {
                    Text(notice).font(.callout).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
                }
                if model.menu.playable.isEmpty { Button("Open Scenes Folder") { model.showScenesFolder() } }
            }

            HStack(spacing: 24) {
                Spacer()
                icon("backward.fill", "Previous place", size: 16, model.previous).disabled(model.menu.playable.count < 2)
                icon(model.preferences.paused ? "play.fill" : "pause.fill", model.preferences.paused ? "Play" : "Pause", size: 22, model.togglePause)
                    .disabled(model.menu.playable.isEmpty)
                icon("forward.fill", "Next place", size: 16, model.next).disabled(model.menu.playable.count < 2)
                Spacer()
            }

            HStack(spacing: 8) {
                icon(model.preferences.muted ? "speaker.slash.fill" : "speaker.wave.2.fill",
                     model.preferences.muted ? "Unmute" : "Mute", size: 14, model.toggleMute)
                Slider(value: level(\.masterVolume), in: 0...1).accessibilityLabel("Volume")
            }

            Picker("Drive", selection: Binding(get: { model.preferences.driveMode }, set: { model.choose(mode: $0) })) {
                ForEach(DriveMode.allCases, id: \.self) { Text(DriveControl.title($0)).tag($0) }
            }

            HStack {
                Button { NSApp.keyWindow?.close(); model.openPhoto() } label: { Label("Photo", systemImage: "camera") }
                    .disabled(model.menu.playable.isEmpty)
                Button { NSApp.keyWindow?.close(); model.showTripLog() } label: { Label("Trip Log", systemImage: "road.lanes") }
            }

            Divider()
            HStack {
                Button("Settings") { model.showsSettings = true }
                Spacer()
                Button("Quit") { NSApp.terminate(nil) }.keyboardShortcut("q")
            }
        }
    }

    private func icon(_ name: String, _ label: String, size: CGFloat, _ action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Image(systemName: name).font(.system(size: size)).frame(width: 32, height: 28).contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityLabel(label)
        .help(label)
    }

    private func level(_ key: WritableKeyPath<UserPreferences, Double>) -> Binding<Double> { model.binding(key) }
}

extension AppModel {
    func binding<T>(_ key: WritableKeyPath<UserPreferences, T>) -> Binding<T> {
        Binding(get: { self.preferences[keyPath: key] }, set: { value in self.change { $0[keyPath: key] = value } })
    }
}

struct SettingsView: View {
    @ObservedObject var model: AppModel
    @State private var confirmsReset = false
    /// Action whose shortcut is being recorded, and what was wrong with the last keys.
    @State private var recording: AppAction?
    @State private var shortcutProblem: String?
    @State private var keyMonitor: Any?

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            Button { model.showsSettings = false } label: { Label("Back", systemImage: "chevron.left") }
                .buttonStyle(.plain).frame(minHeight: 28)

            Picker("Location", selection: Binding(get: { model.menu.manualLocationID ?? "" },
                                                  set: { model.choose(location: $0.isEmpty ? nil : $0) })) {
                Text("Automatic").tag("")
                ForEach(model.menu.playable, id: \.self) { Text(MenuText.place($0)).tag($0) }
            }
            Picker("Weather", selection: Binding(get: { model.preferences.weatherLock }, set: { model.choose(weather: $0) })) {
                Text("Automatic").tag(WeatherKind?.none)
                ForEach(weathers, id: \.self) { Text(name($0)).tag(WeatherKind?.some($0)) }
            }

            if model.preferences.driveMode == .roadTrip {
                Stepper("Road trip: \(model.preferences.roadTripMinutes) min in each place", value: model.binding(\.roadTripMinutes),
                        in: UserPreferences.roadTripRange)
            }

            heading("Picture")
            Picker("Look", selection: model.binding(\.look)) {
                ForEach(Look.allCases, id: \.self) { Text(LookTable.title($0)).tag($0) }
            }
            if model.preferences.look != .natural { slider("Intensity", \.lookIntensity) }
            Toggle("Rain, mist and sun on the lens", isOn: model.binding(\.lensEffects)).disabled(reduceMotion)
            if model.menu.hasDepth { Toggle("View follows the pointer slightly", isOn: model.binding(\.pointerParallax)).disabled(reduceMotion) }
            if reduceMotion { note("Off while Reduce Motion is on.") }
            if model.menu.canRestoreWallpaper { Button("Put Back My Desktop Picture") { model.restoreWallpaper() } }

            heading("Timers")
            HStack {
                Menu("Sleep Timer") {
                    ForEach(SleepTimer.choices, id: \.self) { m in Button("\(m) minutes") { model.startSleepTimer(minutes: m) } }
                    Divider()
                    Button("Off") { model.startSleepTimer(minutes: nil) }
                }
                .fixedSize()
                Button(model.isAmbienceRunning ? "Stop Ambience Timer" : "Start Ambience Timer") { model.toggleAmbience() }
            }
            Stepper("Work: \(model.preferences.workMinutes) min", value: model.binding(\.workMinutes), in: UserPreferences.workRange, step: 5)
            Stepper("Rest: \(model.preferences.restMinutes) min", value: model.binding(\.restMinutes), in: UserPreferences.restRange)
            note("The drive goes through a tunnel at each change. New lengths apply from the next start.")

            heading("Audio")
            slider("Engine", \.engineLevel)
            slider("Weather", \.weatherLevel)
            slider("Ambience", \.ambienceLevel)
            Toggle("Quiet mode", isOn: model.binding(\.quietMode))

            heading("Display")
            Toggle("Show on all displays", isOn: model.binding(\.allDisplays))
            if model.menu.hasDisplays, model.preferences.allDisplays {
                Picker("Other displays", selection: model.binding(\.displayContent)) {
                    Text("Same picture").tag(DisplayContent.same)
                    Text("Their own place").tag(DisplayContent.different)
                }
                if model.preferences.displayContent == .different { note("Uses more power. All displays show one picture while the Mac saves power.") }
            }
            Toggle("Corner display", isOn: model.binding(\.cornerDisplay))
            if model.preferences.cornerDisplay {
                Picker("Corner", selection: model.binding(\.corner)) {
                    Text("Top left").tag(ScreenCorner.topLeft); Text("Top right").tag(ScreenCorner.topRight)
                    Text("Bottom left").tag(ScreenCorner.bottomLeft); Text("Bottom right").tag(ScreenCorner.bottomRight)
                }
            }
            Picker("Speed", selection: model.binding(\.speedUnit)) {
                Text("Automatic").tag(SpeedUnit.automatic); Text("km/h").tag(SpeedUnit.kilometres); Text("mph").tag(SpeedUnit.miles)
            }
            Toggle("Lower power", isOn: model.binding(\.lowerPower))
            Toggle("Pause on battery and in Low Power Mode", isOn: model.binding(\.pauseOnBattery))
            if model.menu.hasFastScenes { Toggle("60 frames per second", isOn: model.binding(\.allow60)) }

            heading("Mac Reactions")
            Toggle("React to this Mac", isOn: model.binding(\.macReactions))
            Group {
                Toggle("Charger: accelerate when connected, save power when not", isOn: model.binding(\.reactToPower))
                Toggle("Low battery: drive calmly", isOn: model.binding(\.reactToLowBattery))
                Toggle("Heat and Low Power Mode: do less", isOn: model.binding(\.reactToHeat))
            }
            .disabled(!model.preferences.macReactions)
            note("macOS does not tell apps about Focus without permission. Use Quiet mode instead.")

            heading("Events")
            Toggle("Occasional events", isOn: model.binding(\.occasionalEvents))
            Toggle("Calendar dates", isOn: model.binding(\.calendarEvents)).disabled(!model.preferences.occasionalEvents)
            Toggle("Birthday", isOn: Binding(
                get: { model.preferences.birthday != nil },
                set: { on in model.change { $0.birthday = on ? Birthday(month: 1, day: 1) : nil } }))
                .disabled(!model.preferences.occasionalEvents || !model.preferences.calendarEvents)
            if let birthday = model.preferences.birthday {
                HStack {
                    Picker("Month", selection: birthdayPart(\.month)) {
                        ForEach(1...12, id: \.self) { Text(Calendar.current.monthSymbols[$0 - 1]).tag($0) }
                    }
                    Picker("Day", selection: birthdayPart(\.day)) {
                        ForEach(1...Self.days[birthday.month - 1], id: \.self) { Text("\($0)").tag($0) }
                    }
                }
                .labelsHidden()
                note("Kept only on this Mac.")
            }
            if let missing = model.menu.missingEvents { note(missing) }

            if let collection = model.menu.collection {
                heading("Collection")
                Text(collection.title)
                ForEach(collection.rows, id: \.self) { note($0) }
                note(collection.secrets)
                if confirmsReset {
                    note("Every event counts as unseen again. Chains and secrets start over.")
                    HStack {
                        Button("Reset", role: .destructive) { model.resetCollection(); confirmsReset = false }
                        Button("Cancel", role: .cancel) { confirmsReset = false }
                    }
                } else {
                    Button("Reset Collection…") { confirmsReset = true }
                }
            }

            heading("Shortcuts")
            ForEach(AppAction.allCases) { action in
                HStack {
                    Text(action.title)
                    Spacer()
                    Button(recording == action ? "Press keys…" : model.preferences.shortcuts[action.rawValue]?.text ?? "Record") {
                        if recording == action { endRecording() } else { record(action) }
                    }
                    .accessibilityLabel("Shortcut for \(action.title)")
                    if model.preferences.shortcuts[action.rawValue] != nil {
                        Button { shortcutProblem = model.record(nil, for: action) } label: { Image(systemName: "xmark.circle") }
                            .buttonStyle(.plain).accessibilityLabel("Remove the shortcut for \(action.title)")
                    }
                }
            }
            note(shortcutProblem ?? "They work in every app. Press Escape to stop recording.")

            heading("Behavior")
            Toggle("Open at login", isOn: Binding(get: { model.preferences.launchAtLogin }, set: { model.launchAtLogin($0) }))
            Button("Open Scenes Folder") { model.showScenesFolder() }
        }
        .onDisappear { endRecording() }
    }

    private var reduceMotion: Bool { NSWorkspace.shared.accessibilityDisplayShouldReduceMotion }

    /// Reads the next key press in this window only, which needs no permission.
    private func record(_ action: AppAction) {
        endRecording()
        recording = action; shortcutProblem = nil
        model.suspendHotKeys(true)
        keyMonitor = NSEvent.addLocalMonitorForEvents(matching: .keyDown) { event in
            let flags = event.modifierFlags
            var m = KeyCombo.Modifiers()
            if flags.contains(.command) { m.insert(.command) }
            if flags.contains(.shift) { m.insert(.shift) }
            if flags.contains(.option) { m.insert(.option) }
            if flags.contains(.control) { m.insert(.control) }
            let combo = KeyCombo(keyCode: Int(event.keyCode), modifiers: m, label: event.charactersIgnoringModifiers)
            endRecording()
            if !(event.keyCode == 53 && m.rawValue == 0) { shortcutProblem = model.record(combo, for: action) }
            return nil
        }
    }

    private func endRecording() {
        guard recording != nil else { return }
        if let keyMonitor { NSEvent.removeMonitor(keyMonitor) }
        keyMonitor = nil; recording = nil
        model.suspendHotKeys(false)
    }

    /// Conditions this place can show, plus the locked one so the picker never loses its selection.
    private var weathers: [WeatherKind] {
        let lock = model.preferences.weatherLock
        return model.menu.conditions + (lock.map { model.menu.conditions.contains($0) ? [] : [$0] } ?? [])
    }
    private func name(_ kind: WeatherKind) -> String { MenuText.condition(kind, at: "") ?? kind.rawValue }
    private static let days = [31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    private func birthdayPart(_ key: WritableKeyPath<Birthday, Int>) -> Binding<Int> {
        Binding(get: { model.preferences.birthday?[keyPath: key] ?? 1 }, set: { value in
            model.change {
                guard var b = $0.birthday else { return }
                b[keyPath: key] = value
                b.day = min(b.day, Self.days[b.month - 1])
                $0.birthday = b
            }
        })
    }
    private func note(_ text: String) -> some View {
        Text(text).font(.caption).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
    }
    private func heading(_ text: String) -> some View { Text(text).font(.headline).padding(.top, 4) }
    private func slider(_ title: String, _ key: WritableKeyPath<UserPreferences, Double>) -> some View {
        HStack {
            Text(title).frame(width: 80, alignment: .leading)
            Slider(value: model.binding(key), in: 0...1).accessibilityLabel("\(title) level")
        }
    }
}
