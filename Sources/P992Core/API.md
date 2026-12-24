# P992Core public API (v1)

`import P992Core`. Foundation only, Linux and macOS, Swift 5 mode. Metres, seconds, radians, linear colour.
Everything is a value type, `Sendable` and deterministic: nothing in here reads the clock, disk or random device unless you
pass it in (`CheckpointStore`, `PackLibrary` and `DirectoryMeter` are the only file-system users). Not thread-safe by magic:
own the mutable structs from one actor. Curvature is positive for a LEFT turn. World X is the car's right, Y forward, Z up.

## Typical host loop
```swift
let catalog  = try Catalog.load(from: catalogURL)                 // Shared/catalog.json, bundle as a resource
let library  = PackLibrary.load(root: mediaRoot, catalog: catalog) // never throws; broken or missing locations are listed
let schedule = RouteSchedule(catalog: catalog)
var clock    = ClockMonitor()                                      // sleep, wake, timezone, manual clock changes
var route    = RouteController(schedule: schedule)                 // automatic/manual, coalesced skips

let pos    = schedule.position(at: Date(), timeZone: .current)     // authoritative; recompute, never accumulate
let resync = clock.observe(wall: Date(), uptime: continuousSeconds, position: pos) // .steady / .resume / .fadeToCurrent
let cmds   = route.update(position: pos, monotonic: continuousSeconds, safeToJoin: atSafeJoin)
```
`continuousSeconds` must keep counting during sleep (mach_continuous_time). Use a non-sleeping clock for frame pacing.

## RouteSchedule.swift
- `CivilDate { year, month, day }`, `.dayOfYear`, `.weekday` (1 = Sunday).
- `RouteSchedule.slotMinutes = 144`, `.tunnelSeconds = 12`, `.darkZoneSeconds = 6`
- `schedule.slot(hour:minute:) -> Int`
- `schedule.position(at: Date, timeZone: TimeZone) -> SchedulePosition`
- `SchedulePosition { slot, locationID, nextLocationID, civilDate, secondOfDay, secondsIntoSlot, secondsUntilTransition,
   transitionDate, transitionKind (.scheduled | .clockChange), tunnel: TunnelState }`.
  `secondsUntilTransition` is REAL seconds and accounts for DST changes inside the slot.
- `TunnelState { phase: .open | .entering | .dark | .emerging, progress 0...1, secondsRemaining }`
- `ClockMonitor.observe(wall:uptime:position:) -> ResyncAction`. Both non-steady actions carry `elapsed`; feed it to the residue model.

## RouteController.swift
- `mode: .automatic | .manual(locationID)`; `requestNext()`, `requestPrevious()`, `request(locationID:)`, `restoreAutomatic()`.
  Rapid clicks coalesce to the last target. `pendingTarget` is what the menu should show as pending.
- `update(position:monotonic:safeToJoin:) -> [RouteCommand]`:
  `.enterNeutralTunnel(to:)`, `.arrive(locationID:)`, `.preload(locationID:)`, `.enterScheduledTunnel(to:)`.
- `activeLocationID`

## Manifest.swift, Validation.swift, PackLibrary.swift
- `Catalog { schemaVersion, units, locations: [LocationDefinition] }`, `catalog.location(id)`
- `LocationDefinition { id, agentID, name, startMinute, trafficSide, setting, outgoingID, latitude, districts, weather, climate, events, sound, ... }`
- `LocationManifest { schemaVersion, units, packVersion, locationID, startMinute, trafficSide, outgoingID, segments, fallbackSegmentID, eventAnchors }`
  lives at `<root>/<slug>/manifest.json`; `segment.media.path` is relative to that folder.
- `Segment { id, kind, district, media: MediaSource, durationFrames/frameRate, entry, exit: JoinState, successors, weatherIDs, lightBands, landmarks, ... }`
  `media.status` is `.missing` or `.available`. Missing stays missing. `segment.isPlayable` is true only for `.available`.
- `Rational { num, den }`, `segment.duration` seconds, `FrameInterval` is half-open: `frame(at:)` never returns the end frame.
- `ManifestValidator.validate(data:catalog:) -> ValidationReport { manifest?, issues }`; `report.isImportable`.
- `PackLibrary.load(root:catalog:checkFiles:)` -> `.locations: [String: LocationStatus]` (`.ready(manifest)`, `.missing`, `.broken([ValidationIssue])`),
  `.playableLocationIDs`, `.isEmpty` (leave the desktop visible and show `library.statusLine` in the menu).
- `RelativePath.resolve(_:under:) throws -> URL` rejects absolute, `..`, `~`, backslash and symlink escapes. Use it for every media path.

## SegmentSelector.swift
- `SegmentSelector.next(after:in:history:context:using:) -> Selection?`
  `Selection { segment, stage: .preferred | .agePenaltyRelaxed | .connector }`; nil means nothing is physically compatible.
- `SegmentSelector.opening(in:history:context:using:)` for launch, wake and neutral-tunnel exits.
- `SelectionContext { weatherID, lightBand, carWetness, requiredMaximumDuration }`; `SelectionHistory` is Codable, call `record(_:)`.

## SeededRandom.swift
- `StableRandom` (`RandomNumberGenerator`, Codable, `generatorVersion`), `uniform()`, `uniform(in:)`, `int(below:)`, `chance(_:)`, `weightedIndex(_:)`
- `RandomStreams(installationSeed:date:locationID:launchSecondsIntoSlot:)` -> `.scenery .weather .traffic .ordinaryEvents .rareEvents .signals`

## Climate.swift, VehicleResidue.swift, SeasonCalendar.swift
- `SeasonCalendar.solarElevation(date:secondOfDay:latitude:daylightSavingOffset:)`, `.lightBand(elevation:)`, `.tags(date:secondOfDay:birthday:)`
- `WeatherTimeline(location:date:random:)`, `.sample(at: secondsIntoSlot) -> WeatherSample` (pure lookup, safe after a jump)
  `WeatherSample { conditionID, label, upcomingConditionID, blend, airTemperature, roadTemperature, rain, snow, cloud, wind, visibility, dust, ... }`
- `VehicleResidue` (Codable, persistent for the life of the car): `advance(by: elapsed, exposure: Exposure)`.
  Never reset it at a seam. Channels 0...1: `bodyWetness, streaks, archSnow, panelSnow, dust, seamGrime, tireWetness, spray, wiper`.
- `RoadSurface.advance(by:exposure:)`: `wetness, puddles, snowCover, tracksCleared, dust`.
- `WeatherFrame(sample:residue:road:)` is the flat contract record for shaders. `AlpsToAmalfi.sequence()` is the fixed crossing.

## EventScheduler.swift
- `EventScheduler(definitions:ordinary:rare:)`, `beginVisit(locationID:)`, `advance(by: visibleMotionSeconds, context:) -> EventCue?`
  Call only while moving and visible. A gap over 30 s reschedules; it never queues missed events.
- `EventCue { eventID, tier, startOffset, duration, anchorID, soundID }`

## Motion.swift, Signals.swift, Traffic.swift, Chassis.swift, Gearbox.swift, CameraFraming.swift
- `PaceProfile.multiplier(secondOfDay:)`, `SurfaceGrip`, `StoppingModel`, `StopProfile`, `SpeedEnvelope`, `DriveSimulator` (1/120 s fixed step)
- `SignalPlan.state(at:)`, `StopSequence`, `ConflictZone`
- `TrafficGenerator`, `FollowingModel`
- `WheelKinematics`, `BodyDynamics`, `Gearbox` (`engineAudio` gives pitch ratio and load; idles independently of the wheels)
- `CameraFraming.solve(...)`, `PursuitCamera`, `CropSolver.crop(display:source:protected:)`

## StorageLedger.swift
- `StorageLedger.capBytes = 100_000_000_000`; `evaluate(_ batch:, freeDiskBytes:) -> BatchDecision` (`.approved(peak)`, `.shrink(toUnits:)`, `.blocked(requiredBytes, reason)`)
- `DirectoryMeter.bytes(under:)`

## Checkpoint.swift
- `RuntimeCheckpoint` (schema, seed, slot, segment and offset, recents, residue, road, mode, preferences, pack versions, savedAt)
- `CheckpointStore(url:)`: `load() -> CheckpointLoad` (`.restored/.absent/.rejected(reason)`), `save(_:) throws` (atomic)
- `UserPreferences.default`: muted, automatic schedule.
