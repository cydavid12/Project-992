extends RefCounted
## The ten-place day: Sources/P992Core/RouteSchedule.swift and RouteController.swift for the live world. Pure functions of the clock; nothing adds up.
## `t` is Unix time (UTC), `zone` a zone.gd, `playable` the places with a built world (empty: all).
const Zone := preload("zone.gd")
const ORDER := ["nocturne", "norway", "iceland", "swiss-alps", "amalfi", "elysium", "miami", "dubai", "new-york", "tokyo"]
const SLOT := 8640.0
const SLOTS := 10
const TUNNEL := 24.0             # whole change of place in the films; the live tunnel takes what its length takes
const DARK := 1.0

static func slot_of(second: float) -> int: return clampi(int(second / SLOT), 0, SLOTS - 1)
static func civil(t: float, zone: Zone) -> float: return fposmod(t + zone.offset(t), 86400.0)

## The place shown in a slot: its own, else the next one in route order that is built, under that place's own name.
static func shown(slot: int, playable: Array) -> String:
	for k in SLOTS:
		var s: String = ORDER[posmod(slot + k, SLOTS)]
		if s in playable: return s
	return ORDER[posmod(slot, SLOTS)]

## Next instant at which the clock's slot changes: [t, slot, by a clock change]
static func next_slot(t: float, zone: Zone) -> Array:
	var now := slot_of(civil(t, zone)); var after := (now + 1) % SLOTS; var c := t
	for k in 4:
		var end := c + (now + 1) * SLOT - civil(c, zone); var change := zone.next_change(c)
		if change > end: return [end, after, false]
		var there := slot_of(civil(change, zone))
		if there != now: return [change, there, not (change == end and there == after)]
		c = change
	return [c + (now + 1) * SLOT - civil(c, zone), after, false]

static func position(t: float, zone: Zone, playable: Array = []) -> Dictionary:
	var s := civil(t, zone); var slot := slot_of(s); var here := shown(slot, playable)
	var n := next_slot(t, zone); var next := shown(n[1], playable); var hops := 0
	while next == here and hops < 2 * SLOTS:                  # skipped places join their slots
		n = next_slot(n[0], zone); next = shown(n[1], playable); hops += 1
	var left := maxf(0.0, n[0] - t) if next != here else INF
	return {"slot": slot, "scheduled": ORDER[slot], "place": here, "next": next, "substitute": here != ORDER[slot], "second_of_day": s, "into_slot": s - slot * SLOT,
		"left": left, "at": n[0] if next != here else INF, "clock_change": n[2], "tunnel": tunnel(left)}

static func tunnel(left: float) -> String:
	if left > TUNNEL: return "open"
	return "entering" if left > TUNNEL * 0.5 + DARK else "dark" if left >= TUNNEL * 0.5 - DARK else "emerging"

## Road trip: every built place in turn, `minutes` each, counted from `start`.
static func road_trip(t: float, start: float, playable: Array, minutes := 6.0) -> Dictionary:
	var row: Array = ORDER.filter(func(s: String) -> bool: return playable.is_empty() or s in playable)
	var k := maxi(0, int((t - start) / (minutes * 60.0)))
	return {"place": row[k % row.size()], "next": row[(k + 1) % row.size()], "left": INF if row.size() == 1 else (k + 1) * minutes * 60.0 + start - t}


## Compares the wall clock with a running clock: sleep, a corrected clock, a new time zone. Never sets anything.
class Monitor:
	const SHORT := 120.0
	const STEADY := 5.0
	const DRIFT := 2.0
	var _last := {}
	## Returns [what, seconds]: "steady", "resume" (short gap, same place) or "jump" (go to the place the clock names now, without a tunnel).
	func observe(wall: float, uptime: float, p: Dictionary) -> Array:
		var was := _last; _last = {"wall": wall, "up": uptime, "p": p}
		if was.is_empty(): return ["steady", 0.0]
		var gone := maxf(0.0, uptime - was.up); var even := absf(wall - was.wall - gone) <= DRIFT
		var announced: bool = even and wall >= was.p.at and p.place == was.p.next
		var same: bool = p.place == was.p.place
		if gone <= STEADY and even and (same or announced): return ["steady", gone]
		return ["resume" if same and gone <= SHORT else "jump", gone]


## Which place to drive to. The clock decides in "auto"; a chosen place holds until "auto" comes back. Every change goes through a tunnel;
## only the first start and a jump of the clock cut.
class Controller:
	var _s: GDScript = load("res://venue/schedule.gd")
	var mode := "auto"           # auto, trip, or a place
	var trip_start := 0.0
	var trip_minutes := 6.0
	func target(t: float, zone: Zone, playable: Array) -> Dictionary:
		if mode == "trip":
			var r: Dictionary = _s.road_trip(t, trip_start, playable, trip_minutes); r.why = "trip"; return r
		if mode != "auto" and (playable.is_empty() or mode in playable): return {"place": mode, "next": mode, "left": INF, "why": "chosen"}
		var p: Dictionary = _s.position(t, zone, playable); p.why = "clock"; return p       # also when the chosen place is no longer there
	func step(from: String, by: int, playable: Array) -> String:
		var i := ORDER.find(from)
		for k in range(1, SLOTS + 1):
			var s: String = ORDER[posmod(i + by * k, SLOTS)]
			if playable.is_empty() or s in playable: return s
		return from
