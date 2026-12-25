import AppKit
import Metal
import P992Core
import P992Host
import QuartzCore

/// What the person chose for the picture.
package struct PictureChoices: Equatable {
    package var look = Look.natural
    package var lookIntensity = 0.0
    /// The switch and Reduce Motion together.
    package var lensEffects = false
    package var parallax = false
    package init() {}
}

/// One drive: its director, its players and the picture they make. The wallpaper has one, or one per display when each shows its
/// own place; the screen saver has one.
@MainActor
package final class Stage {
    package struct Target {
        package let layer: CAMetalLayer
        package let shift: SIMD2<Float>
        package init(layer: CAMetalLayer, shift: SIMD2<Float> = SIMD2(0, 0)) { self.layer = layer; self.shift = shift }
    }
    private struct PatchPicture { let frame: FrameTextures, place: PatchFrame, opacity: Double }
    private struct Drawn: Equatable {
        var serial: Int, frame: Int, weight: Double, exposure: Double, patches: [Double]
        var choices: PictureChoices, lens: LensFrame, targets: [ObjectIdentifier], shifts: [SIMD2<Float>]
    }

    package var director: ShowDirector
    package private(set) var state = ShowState()
    private let media: URL
    private var players: [Int: SegmentPlayer] = [:]
    private var fader = CrossFader()
    /// Picture that stays up while the next one opens and blends in.
    private var held: FrameTextures?
    private var shown: FrameTextures?
    private var drawn: Drawn?
    private var patchGate = PatchGate()
    /// Patches over `shown` and over `held`.
    private var overlays: [PatchPicture] = [], heldOverlays: [PatchPicture] = []
    private var lens: LensState
    private var lensFrame = LensFrame()
    private var lastDraw: Double?
    /// A file was skipped since the last look; the menu says so once.
    package var skippedFile = false

    package init(library: PackLibrary, seed: UInt64, mode: RouteMode, weatherLock: WeatherKind?, media: URL) {
        director = ShowDirector(library: library, installationSeed: seed, mode: mode, weatherLock: weatherLock)
        lens = LensState(seed: seed)
        self.media = media
    }

    /// The clip's own speed track, nil when the pack has none.
    package var ownTrack: SoundTrack? { state.now.flatMap { players[$0.clip.serial]?.ownTrack } }
    package var soundTrack: SoundTrack? { state.now.flatMap { players[$0.clip.serial]?.sound } }
    package var hasPicture: Bool { shown != nil }

    package func tick(host: Double, active: Bool) {
        state = director.tick(wall: Date().addingTimeInterval(host - CACurrentMediaTime()), zone: .current, uptime: Self.uptime(),
                              host: host, active: active)
    }

    /// Seconds that keep counting while the Mac sleeps.
    package static func uptime() -> Double {
        var t = timespec()
        clock_gettime(CLOCK_MONOTONIC, &t)
        return Double(t.tv_sec) + Double(t.tv_nsec) / 1e9
    }

    // MARK: Players

    package func sync(host: Double, plan: RenderPlan, choices: PictureChoices) {
        let wanted = Set(state.clips.map(\.clip.serial) + state.patches.map(\.clip.serial) + [state.leaving?.clip.serial].compactMap { $0 })
        for (serial, player) in players where !wanted.contains(serial) {
            player.close()
            players[serial] = nil
        }
        for show in state.clips {
            let serial = show.clip.serial
            if players[serial] == nil {
                let folder = media.appendingPathComponent(show.locationID, isDirectory: true)
                let live = (plan.particleDensity > 0 && liveRain(show) > 0) || choices.parallax
                guard let player = try? SegmentPlayer(clip: show.clip, segment: show.segment, folder: folder, wantSideData: live) else {
                    drop(serial); return
                }
                players[serial] = player
                Task { await player.prepare() }
            }
            guard let player = players[serial] else { continue }
            if player.hasFailed { drop(serial); return }
            if state.running, player.state == .ready, let begin = director.hostTime(ofStart: show) {
                // A file that opened late joins the running timeline; the others start exactly on their first frame.
                let at = max(begin, host + 0.05)
                player.start(media: show.clip.mediaStart + at - begin, host: at)
            } else if !state.running, player.state == .playing {
                player.pause(media: serial == state.now?.clip.serial ? state.media : show.clip.mediaStart)
            }
        }
        if !state.running, let l = state.leaving, let player = players[l.clip.serial], player.state == .playing {
            player.pause(media: state.leavingMedia)
        } else if state.running, let l = state.leaving, let player = players[l.clip.serial], player.state == .ready {
            player.start(media: state.leavingMedia + 0.05, host: host + 0.05)      // back from a pause in the middle of a dissolve
        }
        for patch in state.patches {
            let serial = patch.clip.serial
            if players[serial] == nil {
                let folder = media.appendingPathComponent(patch.locationID, isDirectory: true)
                guard let player = try? SegmentPlayer(clip: patch.clip, segment: patch.segment, folder: folder, wantSideData: false) else {
                    director.dropPatch(key: patch.key)
                    continue
                }
                players[serial] = player
                Task { await player.prepare() }
            }
            guard let player = players[serial] else { continue }
            // Follow the loop's own frame, also when that loop joined late.
            let media = Double(patch.frame ?? 0) * patch.clip.frameDuration
            if state.running, player.state == .ready {
                if patch.frame != nil {
                    player.start(media: media + 0.05, host: host + 0.05)
                } else if let begin = director.hostTime(ofStart: patch) {
                    let at = max(begin, host + 0.05)
                    player.start(media: at - begin, host: at)
                }
            } else if !state.running, player.state == .playing {
                player.pause(media: media)
            }
        }
    }

    private func drop(_ serial: Int) {
        players.removeValue(forKey: serial)?.close()
        director.fail(serial: serial)                        // the next tick chooses something else
        skippedFile = true
    }

    /// Lets go of every file. With `picture` false the last picture stays for the next clip to blend from.
    package func close(picture: Bool = false) {
        players.values.forEach { $0.close() }
        players = [:]
        drawn = nil
        if picture { shown = nil; held = nil; overlays = []; heldOverlays = [] }
    }

    /// The next `draw` paints even if nothing moved, for example after a window changed.
    package func redraw() { drawn = nil }

    // MARK: Picture

    private func liveRain(_ show: ShowClip) -> Double {
        guard show.segment.kind.isRoad || show.segment.kind == .event, !show.segment.layers.bakedEffects.contains("rain") else { return 0 }
        switch show.weather {
        case .rain?: return 0.5
        case .heavyRain?, .storm?: return 1
        default: return 0
        }
    }

    private func uniforms(_ frame: FrameTextures, width: Double, height: Double) -> CompositorUniforms {
        let w = frame.size.width, h = frame.size.height
        return CompositorUniforms(framing: Framing(sourceWidth: w, sourceHeight: h, displayWidth: width, displayHeight: height),
                                  sourceWidth: w, sourceHeight: h, displayWidth: width, displayHeight: height, frame: frame.frameIndex)
    }

    /// Whether the clip on screen has the depth that the pointer shift needs.
    package var hasDepth: Bool { state.now.flatMap { players[$0.clip.serial]?.hasDepth } ?? false }

    private func layers(_ choices: PictureChoices, plan: RenderPlan, weight: Double, exposure: Double, width: Double, height: Double,
                        shift: SIMD2<Float>) -> [Compositor.Layer] {
        guard let shown, let show = state.now else { return [] }
        func stack(_ base: FrameTextures, _ u: CompositorUniforms, _ patches: [PatchPicture]) -> [Compositor.Layer] {
            var u = u
            u.exposure = Float(exposure); u.lookIntensity = Float(choices.lookIntensity); u.parallax = shift
            u.set(lensFrame)
            return [(base, u, nil)] + patches.map { p in
                var v = u
                v.set(p.place, opacity: p.opacity)
                return (p.frame, v, base)
            }
        }
        var u = uniforms(shown, width: width, height: height)
        u.opacity = Float(weight)
        u.time = Float(state.media)
        u.rainDensity = Float(liveRain(show) * plan.particleDensity)
        let top = stack(shown, u, overlays)
        return held.map { stack($0, uniforms($0, width: width, height: height), heldOverlays) + top } ?? top
    }

    /// - Parameters:
    ///   - targets: the windows that can be seen.
    ///   - everyLayer: all windows of this stage, cleared when nothing can play.
    ///   - exposure: asked once per call with whether a picture is ready, for the launch and wake cue.
    package func draw(host: Double, plan: RenderPlan, choices: PictureChoices, targets: [Target], everyLayer: [CAMetalLayer],
                      compositor: Compositor, exposure: (Bool) -> Double) {
        guard let show = state.now else {
            // Nothing can play: uncover the ordinary desktop.
            if shown != nil || held != nil {
                close(picture: true)
                for l in everyLayer { _ = compositor.draw([], in: l, at: host) }
            }
            return
        }
        // Until the new file delivers its first picture the previous one stays up.
        guard let frame = players[show.clip.serial]?.textures(media: state.media, using: compositor) else { _ = exposure(false); return }
        let light = exposure(true)
        if let shown, shown.serial != frame.serial {
            held = show.entry == .cut ? nil : shown
            heldOverlays = show.entry == .crossfade ? overlays : []
        }
        // A dissolve is between two moving pictures: the clip before runs on underneath.
        if let l = state.leaving, let under = players[l.clip.serial]?.textures(media: state.leavingMedia, using: compositor) { held = under }
        let space = Self.space(show.segment)
        for l in everyLayer where l.colorspace != space { l.colorspace = space }
        shown = frame
        let weight = fader.weight(for: show, host: host, media: state.media)
        if weight >= 1 { held = nil; heldOverlays = [] }
        overlays = patchPictures(over: frame, using: compositor)
        stepLens(show, host: host, enabled: choices.lensEffects && plan.particleDensity > 0)

        // Which patches and how strong; their frames follow from the loop's frame. A late first picture changes the list.
        let now = Drawn(serial: frame.serial, frame: frame.frameIndex, weight: weight, exposure: light,
                        patches: overlays.flatMap { [Double($0.frame.serial), $0.opacity] }, choices: choices, lens: lensFrame,
                        targets: targets.map { ObjectIdentifier($0.layer) }, shifts: targets.map(\.shift))
        if now == drawn { return }
        var done = true
        for t in targets {
            let size = t.layer.drawableSize
            let pictures = layers(choices, plan: plan, weight: weight, exposure: light, width: size.width, height: size.height, shift: t.shift)
            done = compositor.draw(pictures, look: choices.look, in: t.layer, at: host) && done
        }
        drawn = done ? now : nil
    }

    private static func space(_ segment: Segment) -> CGColorSpace? {
        CGColorSpace(name: segment.media.color?.transfer == "bt709" ? CGColorSpace.itur_709 : CGColorSpace.sRGB)
    }

    private func stepLens(_ show: ShowClip, host: Double, enabled: Bool) {
        let elapsed = state.running ? max(0, host - (lastDraw ?? host)) : 0
        lastDraw = host
        var i = LensInput()
        i.enabled = enabled; i.weather = show.weather; i.locationID = show.locationID; i.enclosure = show.enclosure(atMedia: state.media)
        i.inTransit = show.segment.kind == .departure || show.segment.kind == .arrival
        i.month = Calendar.current.component(.month, from: Date())
        i.sun = show.segment.sun(atFrame: state.media / show.clip.frameDuration)
        i.baked = show.segment.layers.bakedEffects
        lensFrame = lens.step(i, elapsed: elapsed)
    }

    /// Patches that belong to this very loop frame. One whose file is late is left out for good.
    private func patchPictures(over loop: FrameTextures, using compositor: Compositor) -> [PatchPicture] {
        patchGate.keep(Set(state.patches.map(\.key)))
        return state.patches.compactMap { patch in
            guard let frame = patch.frame else { return nil }
            let media = Double(frame) * patch.clip.frameDuration
            let player = players[patch.clip.serial]
            let picture = player?.hasFailed == false ? player?.textures(media: media, using: compositor) : nil
            guard let place = PatchFrame(patch.segment.event, sourceWidth: loop.size.width, sourceHeight: loop.size.height),
                  let opacity = patchGate.opacity(key: patch.key, frame: frame,
                                                  hasPicture: picture?.frameIndex == frame && player?.isOnTime(media: media) == true) else {
                director.dropPatch(key: patch.key)
                return nil
            }
            return picture.map { PatchPicture(frame: $0, place: place, opacity: opacity) }
        }
    }

    /// The whole picture on screen at the size of its file, with the chosen look and what is on the lens.
    package func photo(choices: PictureChoices, plan: RenderPlan, compositor: Compositor) -> CGImage? {
        guard let shown, let show = state.now, let space = Self.space(show.segment) else { return nil }
        let w = shown.size.width, h = shown.size.height
        let pictures = layers(choices, plan: plan, weight: 1, exposure: 1, width: w, height: h, shift: SIMD2(0, 0))
        return compositor.photo(pictures, look: choices.look, width: Int(w), height: Int(h), space: space)
    }
}
