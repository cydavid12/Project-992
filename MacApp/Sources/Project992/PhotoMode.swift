import AppKit
import ImageIO
import SwiftUI
import UniformTypeIdentifiers

enum PhotoFile {
    /// Writes a 16-bit PNG in one step, so a full disk never leaves half a picture.
    static func write(_ image: CGImage, to url: URL) -> Bool {
        let data = NSMutableData()
        guard let d = CGImageDestinationCreateWithData(data, UTType.png.identifier as CFString, 1, nil) else { return false }
        CGImageDestinationAddImage(d, image, nil)
        guard CGImageDestinationFinalize(d) else { return false }
        do { try (data as Data).write(to: url, options: .atomic); return true } catch { return false }
    }
}

/// Three buttons at the bottom of the screen while a frame is held. Nothing else of the app is visible then.
@MainActor
final class PhotoPanel: NSPanel {
    private final class Note: ObservableObject { @Published var text = "" }
    private struct Bar: View {
        @ObservedObject var note: Note
        let place: String
        let save: () -> Void, wallpaper: () -> Void, done: () -> Void
        var body: some View {
            VStack(spacing: 8) {
                Text(note.text.isEmpty ? place : note.text).font(.callout).foregroundStyle(.secondary)
                HStack {
                    Button("Save Picture…", action: save).keyboardShortcut("s")
                    Button("Set as Desktop Picture", action: wallpaper)
                    Button("Done", action: done).keyboardShortcut(.cancelAction)
                }
            }
            .padding(14)
            .fixedSize()
        }
    }
    private let note = Note()

    init(place: String, save: @escaping () -> Void, wallpaper: @escaping () -> Void, done: @escaping () -> Void) {
        super.init(contentRect: .zero, styleMask: [.titled, .fullSizeContentView, .nonactivatingPanel], backing: .buffered, defer: false)
        title = "Photo mode"
        titleVisibility = .hidden
        titlebarAppearsTransparent = true
        isFloatingPanel = true
        isReleasedWhenClosed = false
        hidesOnDeactivate = false
        collectionBehavior = [.canJoinAllSpaces]
        contentView = NSHostingView(rootView: Bar(note: note, place: place, save: save, wallpaper: wallpaper, done: done))
    }
    override var canBecomeKey: Bool { true }

    func present() {
        guard let area = NSScreen.screens.first?.visibleFrame, let content = contentView else { return }
        setContentSize(content.fittingSize)
        setFrameOrigin(NSPoint(x: area.midX - frame.width / 2, y: area.minY + 32))
        makeKeyAndOrderFront(nil)
    }
    func say(_ text: String) { note.text = text }
}
