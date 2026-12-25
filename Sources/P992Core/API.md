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

## Chapters: a route in films (fallback; the real-time app does not need them)
A place with a playable segment of kind `chapter` plays its route in place of its loops. `manifest.route {chapters, title?}` is the planned length.
- **chapter**, 40 to 600 s: `chapter {order, title, priority, joinsNext, joinsDeparture, arrivalFrame?, calm[] {start, end}}`. Equal `order` means versions of one stretch. An exact cut also needs equal `seam`.
- **bridge**, 6 to 60 s: `bridge {after?, before?, inside?}` for a gap; a named neighbour joins exactly. Without one both films run on through a 2 s dissolve.
- **Visit** (`ChapterRow.layVisit`): laid backwards from the tunnel in whole frames, opening at a point drawn for the day and changing over once by a dissolve. Pure, so relaunch, sleep and clock changes need nothing.
  A locked place drives round for ever. `ChapterAnchor` lays the rest of a visit around the chapter on screen after a pack changed; `ShowDirector` does this itself.
- `moment.chapter` (`ChapterCue`), join `.dissolve`; host: `ShowClip.Entry.dissolve`, `ShowState.leaving` and `leavingMedia`. `event.loop` names the chapter; patches end inside it, a branch lasts as long as what it replaces.
- `RouteSchedule.visitStart(of:playable:)`: when the place on screen came up, also across several slots.

## Events
Optional segments of kind `event`; a pack without them plays exactly as before. All frame numbers are frames of the base loop
named by `event.loop`, at the same frame rate. A bad event is left out, the pack stays usable.
- **patch** `f0, f1, rect {x, y, width, height}, feather`: a cropped clip of loop frames `f0..<f1`, drawn over the loop. The loop
  never stops, so the schedule is untouched. `f1` may pass the end of the loop (`f0` 1700, `f1` 2000 of 1800 runs over the seam).
- **branch** `exitFrame, rejoinFrame`, 4 to 30 s: the clip's first frame replaces loop frame `exitFrame`; the frame after its last
  one is loop frame `rejoinFrame`. For what changes the car or the camera.
- Both: `kind (ordinary|spirited|rare)`, `rarity (common|uncommon|rare|legendary)`, `tags[]`, `hours {from, to}`, `months[]`,
  `minimumGap` s, `chance`, `occasion (halloween|holidays|new-year|new-year-fireworks|meteors|solstice|birthday)`, and the
  segment's `weather`, `lightBands`. More optional fields are listed under "World clock, chains, secrets and sound" below.

Planning (seeded, repeatable, per 144-minute block):
- One opportunity every 60 to 180 s: common 60 %, uncommon 28 %, rare 10 %, legendary 2 % (Shared/EVENTS.md). A tier with nothing
  suitable passes its turn on. `chance` gives an event its own odds instead, for example 0.04 from the brief.
- Never the same one twice in a row; the last three are avoided when there is a choice. Rare and legendary: once per visit, 12 min
  apart, not in the first or last 6 min. One event tagged `crash` per drive (144 min), and a crash always counts as rare or
  rarer, whatever the pack wrote. A second patch may join a patch in another rectangle.
  A branch is always alone. Planned `spirited` clips only 05:00 to 20:00; no spirited clip on a wet road.
- Nothing during departure, arrival or the 12 s before the tunnel; no branch over a loop's `stops`.
- Clock changes: a visit shortened or lengthened by daylight saving begins part way into a block; nothing is placed before
  `SchedulePosition.slotStartDate`, and event hours are dated with `SchedulePosition.timeZone`, so the plan never moves that night.
  A 29 February birthday is kept on 28 February in other years.
- A branch moves the loops by `frameCount - covered`. The planner only picks sets whose sum is zero or, with one loop, whole
  loops, so the tunnel still starts on the seam. A clip that nothing else balances is never shown.
- `planner.events` (`EventPolicy`): what is allowed now. `planner.cueSpirited(at:...)`: next spirited exit within 3 min, or false.
- `moment.patches`: `PatchCue` with a `key` per showing. Draw the frame that belongs to the loop frame, never to a clock.
- During a branch `moment.withoutBranch` is the loop for a host that did not enter through the exit frame.

### World clock, chains, secrets and sound (all optional; an old pack plays as before)
Everything comes from the Mac's own date and from a small local record (`RuntimeCheckpoint.eventMemory`). No network, no
location service, no new permission.
- **World clock** (`WorldClock`): `moonPhase(date:hour:)` in eight phases and `moonIllumination` (mean motion, right to about a
  day), `meteorShower(on:)` (Quadrantids 3-4 Jan, Lyrids 21-23 Apr, Eta Aquariids 5-7 May, Perseids 11-13 Aug, Orionids
  20-22 Oct, Leonids 17-18 Nov, Geminids 13-14 Dec), `season(date:southern:)` with turning days 20 Mar, 21 Jun, 22 Sep, 21 Dec,
  `solstice(date:southern:)` (the day before, of and after). The hemisphere is the place's own, from `Catalog` latitude.
- **Occasions**: `halloween` 24-31 Oct; `holidays` 10-26 Dec; `new-year` 31 Dec 18:00 to 1 Jan 02:00; `new-year-fireworks`
  00:00 to 00:15 on 1 Jan; `meteors`; `solstice`; `birthday` (typed in Settings, kept on the Mac). All on Mac-local time, and
  all off when Calendar dates is off.
- **Event gates**: `moon [new|waxing-crescent|first-quarter|waxing-gibbous|full|waning-gibbous|last-quarter|waning-crescent]`,
  `seasons [spring|summer|autumn|winter]` (June is winter south of the equator), next to `hours`, `months`, `occasion`.
- **Loop gate**: a loop may carry `gate {moon[], seasons[], occasion}`. For each visit a loop whose gate passes is preferred
  over ungated loops; a loop whose gate is shut waits while any other loop can play. **A gate only chooses among installed
  media**: a place whose only loops are gated still plays them. Light band and weather are chosen afterwards, as before.
  Render gated loops against the same seam as the others. Only loops may carry a gate.
- **Chains**: `unlocks "name"` on the first event, `requires "name"` (and `requiresWithin` hours, default 36, at most 72) on the
  follow-up in another pack. The follow-up is offered only at a *different* place and only when the first one reached the
  screen within that time before the drive began. Names are free text; use the same one in both packs
  (for example `acrobat`, `armoured-car`, `fireball`).
- **Secret**: `secret true` on one event per place (only the first in the manifest is used). Legendary unless `rarity` says
  otherwise, once per visit like any major event, and not again within 30 days of being seen.
- **Sound**: `sound {name, distance, delay, gain}`. `name` is a one-shot layer of Audio/manifest.json (kind `event`, not looping);
  an unknown name stays silent. `distance` in metres (0...20000) sets the level, full within 30 m and then
  `sqrt(30 / distance)`, and adds `distance / 343` s; `delay` (0...60 s) is from the event's first frame to the moment the
  source makes the sound. A far sound may arrive after its patch has ended. `gain` up to 2, default 1.
- **Rare odds**: a rare event without `chance` takes its place's figure where the repository records one from the brief
  (`EventSpec.briefRareChance`: iceland 0.03, swiss-alps 0.04, tokyo 0.04, from Locations/<slug>/events.json). No figure
  is recorded for the other seven places, so they use the rarity classes above. A pack's own `chance` always wins.
- **Collection** (`EventMemory`): `observe(_:at:)` about once a second with what is on screen counts each showing once;
  `collection(in:)` gives per place the events seen of those installed, all showings, the first date, the secret, and the
  totals; `reset()` empties it together with chains and secrets. Hand the memory to `planner.memory` (ShowDirector:
  `remember`) at launch and after each new sighting. A block reads only what was recorded before its own first event could
  start, so a sighting never changes the events of the drive that is playing.

Host side (MacApp/Sources/P992Host, portable): `LightCue` (launch: black, lamps only, engine start, idle, open; wake: short lift
after the resynchronised picture; Reduce Motion keeps the light still), `EventSoundCues` and `SoundDirector.cue` (event sounds into
the mixer), `ShowState.eventShowings`, `ShowClip.enclosure` (1.6 s tunnel crossfade centred on the portal),
`SoundTrack.standIn(for:)` (a loop with `stops` but no track still brakes, idles and pulls away) and `MenuText.collection`.

### What Motion and the locations must export
1. Base loop: 1800 frames, plus `stops` for every red light or other wait, from standstill to the first moving frame.
2. Branch: position, speed, wheel angles, steering, suspension, camera, lights and traffic equal the loop at `exitFrame` and at
   `rejoinFrame`; the clip has no copy of the rejoin frame. **Aim for `rejoinFrame = (exitFrame + frameCount) mod 1800`** (ease off
   first, then accelerate). Otherwise deliver a partner with the opposite difference, or it will not be shown or cued.
   Set `exitFrame` below `rejoinFrame` when a place has more than one loop. Export a sound track too.
3. Patch: re-render loop frames `f0..<f1` with the loop's camera, car, seed and grain. First and last three frames must equal the
   loop inside `rect`, and so must the feather band in all frames. Include shadow, light and reflections in `rect`. Even pixels.
4. Render every event against one loop; a loop in another light or weather needs its own. At least two ordinary events per loop.
5. Per place: one `secret` event; `sound` on every event that should be heard, with its one-shot added to Audio/manifest.json;
   `unlocks`/`requires` on both ends of a chain; `tags ["crash"]` on every crash; `moon`, `seasons` or `occasion` on anything
   tied to the sky or a date, and a `gate` on a loop rendered for one (full-moon water, snow season, holiday lights).

### Sound track, `p992.sound-track/1` (Shared/schema/sound-track.schema.json)
`{"schema": "p992.sound-track/1", "rate": 10, "speed": [m/s], "throttle": [0...1], "gear": [1...7]}`. All arrays have one value every
`1/rate` s from the clip's first frame; `"time": [s]` may stand in place of `rate`. `rpm[]` is optional and otherwise follows from speed
and gear; without `gear` it is required. Without `throttle[]` the load follows the change of speed. `tunnel[]` (0 open ... 1
enclosed) is optional; without it the app crossfades over 1.6 s at the portal. No file: a steady cruise, or for a loop with
`stops` a stand-in that slows, idles and pulls away at each one.

## App features (no rendered footage needed)
- **`TripLog`** (`RuntimeCheckpoint.tripLog`): `drive(speed:measured:elapsed:at:on:day:)` for each step of playback, `interrupt()` on sleep,
  `streak(on:)`, `places`, `metres`, `estimatedMetres`. Steps over 2 s are ignored. A visit needs 20 s on screen, a new one an hour
  away; a day counts after a minute. `measured` is true only for a speed track that came with the clip.
- **`EventMemory.album(in:)`**: `AlbumPlace` pages of `AlbumEntry` cards. A locked card has no title. `AlbumSubject` picks the
  silhouette from tags and whole words of the id, so name events plainly (`night-train`, not `ev07`); the id is also the card's title.
- **`DriveMode`** `automatic, stay, roadTrip, calm, show`; **`EventPolicy.pace`** `calm` (240-480 s between opportunities), `normal`
  (60-180), `lively` (60-80, waiting up to 180 for a loop frame). All other event rules hold at every pace.
- **`Segment.sun`** (optional): `[{frame, x, y, strength}]`, rising frames, position 0...1 from the top left, strength 0...1. Only for
  frames with the disc in view. Between marks it is interpolated; without marks there is no flare; bad marks are dropped.
- **`layers.bakedEffects`** also understands `lens-drops`, `lens-fog` and `lens-flare`: the app then does not draw its own.
- **`layers.depth`** alone is enough for the pointer shift; live rain still needs `vehicleMask` too.
- New `UserPreferences`: `driveMode, roadTripMinutes, look, lookIntensity, lensEffects, pointerParallax, cornerDisplay, corner,
  speedUnit, shortcuts, displayContent, workMinutes, restMinutes`. All off or neutral by default.

Host side (MacApp/Sources/P992Host): `DriveControl`, `RoadTrip`, `SleepTimer`, `AmbienceTimer`, `ShowDirector.enterTunnel()` (through
this place's own tunnel and back into it), `LookTable` (33³), `LensState`, `PointerParallax`, `InstrumentReading`, `ShortcutBook`,
`PhotoSession`, `DisplayPlan`, `SaverSetup`, `TripText`, `CompositorUniforms`. `P992Mac.Stage` is one drive with its players and picture.

## Other types
- `RouteController`: `requestNext/requestPrevious/request(locationID:)/restoreAutomatic`, `pendingTarget`, `activeLocationID`, `mode`.
- `Catalog.standard.location(id)`: name, setting, latitude and weather labels for the menu.
- `UserPreferences`: every setting; muted on first run; levels clamped to 0...1; damaged fields fall back to defaults.
- `RelativePath.resolve(_:under:)`: use for every media path. `Daylight`: sun height and light band.
