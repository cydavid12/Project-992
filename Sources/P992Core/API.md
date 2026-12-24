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
- After a manual change pass the landing time: `planner.moment(manual:at:landed:visit:)` (`visit`: a fixed number per stay), so the loop continues from the arrival.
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
Segment: `id, kind (loop|departure|arrival|event), recipe, media, frameRate {num, den}, frameCount`, optional
`seam, weather[], lightBands[], layers`, for a loop `stops[] {start, end}`, for an event `event`. Clips with the same `seam` start on the same picture and may be cut together.
`media`: `status (missing|available)`, and when available `path` (relative to the folder), `sha256, bytes, codec, width, height,
sourceWidth, sourceHeight, color`. Loops last 5 s or more; tunnel halves exactly 12 s (360 frames at 30 fps).
Load checks path and size; checksums are checked for form only, so verify the hash at import. A damaged file drops its clip.
`p992-import <folder>` (MacApp) checks SHA-256 and installs; `Tools/pack_common.py` has the same rules (`location_header`, `media_entry`,
`validate_manifest`, `verify_pack`). JSON Schemas: `Shared/schema/`. `layers.motionTrack` (codec json) is a sound-track file, below.
The Mac app does not run the host loop above itself; it uses `ShowDirector` in MacApp/Sources/P992Host.

## Events
Optional segments of kind `event`; a pack without them plays exactly as before. All frame numbers are frames of the base loop
named by `event.loop`, at the same frame rate. A bad event is left out, the pack stays usable.
- **patch** `f0, f1, rect {x, y, width, height}, feather`: a cropped clip of loop frames `f0..<f1`, drawn over the loop. The loop
  never stops, so the schedule is untouched. `f1` may pass the end of the loop (`f0` 1700, `f1` 2000 of 1800 runs over the seam).
- **branch** `exitFrame, rejoinFrame`, 4 to 30 s: the clip's first frame replaces loop frame `exitFrame`; the frame after its last
  one is loop frame `rejoinFrame`. For what changes the car or the camera.
- Both: `kind (ordinary|spirited|rare)`, `rarity (common|uncommon|rare|legendary)`, `tags[]`, `hours {from, to}`, `months[]`,
  `minimumGap` s, `chance`, `occasion (halloween|holidays|new-year|meteors|birthday)`, and the segment's `weather`, `lightBands`.

Planning (seeded, repeatable, per 144-minute block):
- One opportunity every 60 to 180 s: common 60 %, uncommon 28 %, rare 10 %, legendary 2 % (Shared/EVENTS.md). A tier with nothing
  suitable passes its turn on. `chance` gives an event its own odds instead, for example 0.04 from the brief.
- Never the same one twice in a row; the last three are avoided when there is a choice. Rare and legendary: once per visit, 12 min
  apart, not in the first or last 6 min. One event tagged `crash` per visit. A second patch may join a patch in another rectangle.
  A branch is always alone. Planned `spirited` clips only 05:00 to 20:00; no spirited clip on a wet road.
- Nothing during departure, arrival or the 12 s before the tunnel; no branch over a loop's `stops`.
- A branch moves the loops by `frameCount - covered`. The planner only picks sets whose sum is zero or, with one loop, whole
  loops, so the tunnel still starts on the seam. A clip that nothing else balances is never shown.
- `planner.events` (`EventPolicy`): what is allowed now. `planner.cueSpirited(at:...)`: next spirited exit within 3 min, or false.
- `moment.patches`: `PatchCue` with a `key` per showing. Draw the frame that belongs to the loop frame, never to a clock.
- During a branch `moment.withoutBranch` is the loop for a host that did not enter through the exit frame.

### What Motion and the locations must export
1. Base loop: 1800 frames, plus `stops` for every red light or other wait, from standstill to the first moving frame.
2. Branch: position, speed, wheel angles, steering, suspension, camera, lights and traffic equal the loop at `exitFrame` and at
   `rejoinFrame`; the clip has no copy of the rejoin frame. **Aim for `rejoinFrame = (exitFrame + frameCount) mod 1800`** (ease off
   first, then accelerate). Otherwise deliver a partner with the opposite difference, or it will not be shown or cued.
   Set `exitFrame` below `rejoinFrame` when a place has more than one loop. Export a sound track too.
3. Patch: re-render loop frames `f0..<f1` with the loop's camera, car, seed and grain. First and last three frames must equal the
   loop inside `rect`, and so must the feather band in all frames. Include shadow, light and reflections in `rect`. Even pixels.
4. Render every event against one loop; a loop in another light or weather needs its own. At least two ordinary events per loop.

### Sound track, `p992.sound-track/1` (Shared/schema/sound-track.schema.json)
`{"schema": "p992.sound-track/1", "rate": 10, "speed": [m/s], "throttle": [0...1], "gear": [1...7]}`. All arrays have one value every
`1/rate` s from the clip's first frame; `"time": [s]` may stand in place of `rate`. `rpm[]` is optional and otherwise follows from speed
and gear; without `gear` it is required. `tunnel[]` is optional. No file: a steady cruise.

## Other types
- `RouteController`: `requestNext/requestPrevious/request(locationID:)/restoreAutomatic`, `pendingTarget`, `activeLocationID`, `mode`.
- `Catalog.standard.location(id)`: name, setting, latitude and weather labels for the menu.
- `UserPreferences`: every setting; muted on first run; levels clamped to 0...1; damaged fields fall back to defaults.
- `RelativePath.resolve(_:under:)`: use for every media path. `Daylight`: sun height and light band.
