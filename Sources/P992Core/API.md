# P992Core public API (v2: seamless loops)

`import P992Core`. Foundation only, Linux and macOS. Value types, `Sendable`, deterministic. Nothing reads the clock; only
`PackLibrary.load` and `CheckpointStore` touch the disk. Own the mutable structs from one actor.

## Host loop
```swift
let store   = CheckpointStore(url: stateURL)            // .restored / .absent / .rejected(reason)
var state   = RuntimeCheckpoint(installationSeed: .random(in: .min ... .max))   // only when nothing was restored
let library = PackLibrary.load(root: mediaRoot)         // never throws; library.statusLine is the menu text
var planner = PlaybackPlanner(library: library, installationSeed: state.installationSeed, weatherLock: state.preferences.weatherLock)
let schedule = RouteSchedule()
var route   = RouteController(schedule: schedule, mode: state.mode, playable: planner.playableLocationIDs)
var clock   = ClockMonitor()

// About once a second, at each planned join, and on wake. Not per frame: run frames from the host clock between joins.
let pos     = schedule.position(at: Date(), timeZone: .current, playable: planner.playableLocationIDs)
let resync  = clock.observe(wall: Date(), uptime: continuousSeconds, position: pos)  // clock that keeps counting in sleep
if case .fadeToCurrent = resync { route.resynchronize() }
let cmds    = route.update(position: pos, monotonic: continuousSeconds, safeToJoin: true, transitSeconds: RouteSchedule.tunnelSeconds /* or fade */)
let moment  = route.mode == .automatic ? planner.moment(at: pos) : planner.moment(manual: id, at: pos)
```
- `moment.segment`, `.phase`, `.frame`: what to show now. Seek there at launch, wake and `.resume`/`.fadeToCurrent`.
- `moment.next`: clip to preload, `startsIn` real seconds, `join` `.seamless` (cut) or `.fade` (short dip through black).
  Nil means a change of place comes first: ask for the moment of `schedule.position(at: pos.transitionDate, ...)`.
- If a later moment names a clip you did not queue, fade to it (locked places re-choose light and weather every 144 minutes).
- File fails to open: `planner.markFailed(locationID:segmentID:)`, set `route.playable` again, ask again.
- `playableLocationIDs` empty: leave the desktop visible.
- After a manual change pass the landing time: `planner.moment(manual:at:landed:)`, so the loop continues from the arrival.
- Manual change: during `.enterNeutralTunnel(to:)` use `planner.transit(from:to:secondsRemaining:position:)` when
  `planner.hasTunnel(from:to:)`, otherwise fade and pass the fade length as `transitSeconds`.

## Rules
- Ten 144-minute slots on the local civil clock. `secondsUntilTransition` is real time and includes clock changes.
- A place without media is skipped in favour of the next playable one, under its own name (`scheduledLocationID`,
  `locationID`, `isSubstitute`). With one playable place nothing ever changes: `secondsUntilTransition` is infinite.
- Change of place: the last 24 s, `departure` of this place then `arrival` of the next, 12 s each
  (`RouteSchedule.tunnelHalfSeconds`, the only number to change). Departure: 6 s open road, 6 s inside. Arrival: 6 s inside,
  6 s open road. The cut between them is dark. If either is missing: fade.
- Loops are counted backwards from the start of the tunnel, so a seam falls on the departure. The arriving loop therefore
  starts part way in, at 24 s: **the frame after an `arrival`'s last one is loop frame 720 at 30 fps** (`arrivalJoinSeconds`;
  the arrival's own last frame, 359, matches loop frame 719). Put the loop's `seam` on the arrival only when this holds for every
  loop with that seam; otherwise leave it out and the host fades.
- Several loops: each cycle plays all of them once in a seeded order without back-to-back repeats.
- Choice of loops per visit: matching light, else `fallbackSegmentID`, else all; then one weather, locked or drawn by weight.

## manifest.json (schema 2), `<root>/<slug>/manifest.json`
`schemaVersion 2, units, packVersion, locationID, startMinute, trafficSide, outgoingID, segments[], fallbackSegmentID?`
Segment: `id, kind (loop|departure|arrival), recipe, media, frameRate {num, den}, frameCount`, optional
`seam, weather[], lightBands[], layers`. Clips with the same `seam` start on the same picture and may be cut together.
`media`: `status (missing|available)`, and when available `path` (relative to the folder), `sha256, bytes, codec, width, height,
sourceWidth, sourceHeight, color`. Loops last 5 s or more; tunnel halves exactly 12 s (360 frames at 30 fps).
Load checks path and size; checksums are checked for form only, so verify the hash at import. A damaged file drops its clip.
`p992-import <folder>` (MacApp) checks SHA-256 and installs; `Tools/pack_common.py` has the same rules (`location_header`, `media_entry`,
`validate_manifest`, `verify_pack`). JSON Schemas: `Shared/schema/`. `layers.motionTrack` (codec json) is a sound-track file: rpm and speed for the mixer.
The Mac app does not run the host loop above itself; it uses `ShowDirector` in MacApp/Sources/P992Host.

## Other types
- `RouteController`: `requestNext/requestPrevious/request(locationID:)/restoreAutomatic`, `pendingTarget`, `activeLocationID`, `mode`.
- `Catalog.standard.location(id)`: name, setting, latitude and weather labels for the menu.
- `UserPreferences`: every setting; muted on first run; levels clamped to 0...1; damaged fields fall back to defaults.
- `RelativePath.resolve(_:under:)`: use for every media path. `Daylight`: sun height and light band.
