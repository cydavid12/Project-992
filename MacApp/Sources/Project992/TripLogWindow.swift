import AppKit
import P992Core
import P992Host
import SwiftUI

struct TripPage: Equatable {
    var log = TripLog()
    var streak = 0
    var album: [AlbumPlace] = []
    var miles = false
}

@MainActor
final class TripWindow: NSWindow {
    fileprivate final class Source: ObservableObject { @Published var page = TripPage() }
    private let source = Source()

    init(reset: @escaping () -> Void) {
        super.init(contentRect: NSRect(x: 0, y: 0, width: 560, height: 620), styleMask: [.titled, .closable, .resizable, .miniaturizable],
                   backing: .buffered, defer: false)
        title = "Trip Log"
        isReleasedWhenClosed = false
        contentMinSize = NSSize(width: 420, height: 360)
        contentView = NSHostingView(rootView: TripLogView(source: source, reset: reset))
        center()
    }
    func show(_ page: TripPage) { if source.page != page { source.page = page } }
}

private struct TripLogView: View {
    @ObservedObject var source: TripWindow.Source
    let reset: () -> Void
    @State private var confirms = false
    private var log: TripLog { source.page.log }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 20) {
                VStack(alignment: .leading, spacing: 2) {
                    Text(TripText.distance(log.metres, miles: source.page.miles, estimated: log.estimatedMetres > 0))
                        .font(.system(size: 34, weight: .light)).monospacedDigit()
                    Text(TripText.summary(log, streak: source.page.streak)).foregroundStyle(.secondary)
                    if log.estimatedMetres > 0 {
                        Text("Some scenes have no speed data. Their distance is an estimate.").font(.caption).foregroundStyle(.secondary)
                    }
                }
                section("Places") {
                    ForEach(RouteSchedule.defaultOrder, id: \.self) { id in
                        HStack {
                            Text(MenuText.place(id))
                            Spacer()
                            if let p = log.places[id] {
                                Text("\(TripText.visits(p.visits)), \(TripText.distance(p.metres, miles: source.page.miles, estimated: false)), since \(p.first.formatted(date: .abbreviated, time: .omitted))")
                                    .foregroundStyle(.secondary).monospacedDigit()
                            } else { Text("Not visited yet").foregroundStyle(.secondary) }
                        }
                    }
                }
                section("Collection") {
                    if source.page.album.isEmpty { Text("No event scenes are installed yet.").foregroundStyle(.secondary) }
                    ForEach(source.page.album) { AlbumPage(place: $0) }
                }
                if confirms {
                    HStack {
                        Text("Set distance, visits and streaks back to zero? The collection stays.")
                        Button("Reset", role: .destructive) { reset(); confirms = false }
                        Button("Cancel", role: .cancel) { confirms = false }
                    }
                } else { Button("Reset Trip Log…") { confirms = true }.disabled(log.isEmpty) }
            }
            .padding(24)
            .frame(maxWidth: .infinity, alignment: .leading)
        }
    }

    private func section<Content: View>(_ title: String, @ViewBuilder _ content: () -> Content) -> some View {
        VStack(alignment: .leading, spacing: 8) { Text(title).font(.headline); content() }
    }
}

private struct AlbumPage: View {
    let place: AlbumPlace
    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack {
                Text(MenuText.place(place.locationID)).fontWeight(.semibold)
                Spacer()
                Text("\(place.seen) of \(place.entries.count)").foregroundStyle(.secondary).monospacedDigit()
            }
            ProgressView(value: place.completion).accessibilityHidden(true)
            LazyVGrid(columns: [GridItem(.adaptive(minimum: 116), alignment: .top)], alignment: .leading, spacing: 12) {
                ForEach(place.entries) { Card(entry: $0) }
            }
        }
        .padding(.bottom, 8)
    }

    private struct Card: View {
        let entry: AlbumEntry
        var body: some View {
            VStack(alignment: .leading, spacing: 3) {
                Image(systemName: TripText.symbol(entry))
                    .font(.system(size: 24)).frame(height: 32)
                    .foregroundStyle(entry.isLocked ? AnyShapeStyle(.quaternary) : AnyShapeStyle(.primary))
                    .accessibilityHidden(true)
                Text(TripText.title(entry)).font(.callout).fixedSize(horizontal: false, vertical: true)
                if let first = entry.first {
                    Text("First seen \(first.formatted(date: .abbreviated, time: .omitted))").font(.caption).foregroundStyle(.secondary)
                    if entry.count > 1 { Text("\(entry.count) times").font(.caption).foregroundStyle(.secondary) }
                }
            }
            .foregroundStyle(entry.isLocked ? .secondary : .primary)
            .accessibilityElement(children: .combine)
        }
    }
}
