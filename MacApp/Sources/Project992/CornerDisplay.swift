import AppKit
import P992Core
import P992Host
import SwiftUI

/// A small instrument on the desktop itself: below every window and every icon, and never in the way of a click.
@MainActor
final class CornerWindow: NSWindow {
    private final class Source: ObservableObject { @Published var reading: InstrumentReading? }
    private struct Holder: View {
        @ObservedObject var source: Source
        var body: some View { if let r = source.reading { InstrumentView(reading: r) } }
    }
    static let size = NSSize(width: 232, height: 84)
    private let source = Source()

    init() {
        super.init(contentRect: NSRect(origin: .zero, size: Self.size), styleMask: .borderless, backing: .buffered, defer: false)
        isReleasedWhenClosed = false
        // One step above the wallpaper window and below the Finder's icons.
        level = NSWindow.Level(rawValue: Int(CGWindowLevelForKey(.desktopWindow)) + 1)
        collectionBehavior = [.canJoinAllSpaces, .stationary, .ignoresCycle, .fullScreenNone]
        ignoresMouseEvents = true
        isOpaque = false
        backgroundColor = .clear
        hasShadow = false
        hidesOnDeactivate = false
        canHide = false
        isExcludedFromWindowsMenu = true
        animationBehavior = .none
        contentView = NSHostingView(rootView: Holder(source: source))
    }
    override var canBecomeKey: Bool { false }
    override var canBecomeMain: Bool { false }

    func place(_ corner: ScreenCorner, on screen: NSScreen) {
        let a = screen.visibleFrame
        let o = InstrumentReading.origin(corner, area: (a.minX, a.minY, a.width, a.height), size: (Self.size.width, Self.size.height))
        setFrame(NSRect(x: o.x, y: o.y, width: Self.size.width, height: Self.size.height), display: true)
    }
    func show(_ reading: InstrumentReading) { if source.reading != reading { source.reading = reading } }
}

/// Place and time over a row of slanted marks that light up with speed; the gear stands alone on the right.
struct InstrumentView: View {
    let reading: InstrumentReading
    @Environment(\.accessibilityReduceTransparency) private var solid
    @Environment(\.colorSchemeContrast) private var contrast

    var body: some View {
        HStack(alignment: .center, spacing: 12) {
            VStack(alignment: .leading, spacing: 5) {
                HStack(spacing: 6) {
                    Text(reading.place).fontWeight(.semibold).lineLimit(1)
                    Spacer(minLength: 0)
                    TimelineView(.everyMinute) { Text($0.date, style: .time).monospacedDigit() }
                }
                .font(.system(size: 11))
                HStack(alignment: .firstTextBaseline, spacing: 4) {
                    Text(reading.speedText).font(.system(size: 26, weight: .light)).monospacedDigit()
                    Text(reading.unit).font(.system(size: 10)).opacity(0.8)
                }
                Marks(lit: reading.lit, strong: contrast == .increased).frame(height: 6)
            }
            Text(reading.gearText).font(.system(size: 30, weight: .semibold)).monospacedDigit().frame(width: 26)
        }
        .foregroundStyle(.white)
        .padding(.horizontal, 14)
        .frame(width: CornerWindow.size.width, height: CornerWindow.size.height)
        .background(RoundedRectangle(cornerRadius: 12).fill(.black.opacity(solid || contrast == .increased ? 1 : 0.38)))
        .overlay { if contrast == .increased { RoundedRectangle(cornerRadius: 12).strokeBorder(.white) } }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(reading.spoken)
    }

    private struct Marks: View {
        let lit: Int, strong: Bool
        var body: some View {
            Canvas { context, size in
                let step = size.width / CGFloat(InstrumentReading.ticks), lean = size.height * 0.45
                for i in 0..<InstrumentReading.ticks {
                    let x = CGFloat(i) * step
                    var p = Path()
                    p.move(to: CGPoint(x: x, y: size.height)); p.addLine(to: CGPoint(x: x + lean, y: 0))
                    context.stroke(p, with: .color(.white.opacity(i < lit ? 1 : strong ? 0.5 : 0.25)), lineWidth: 2)
                }
            }
        }
    }
}
