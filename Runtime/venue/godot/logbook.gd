extends RefCounted
## What this Mac has seen and driven: Sources/P992Core TripLog, EventMemory and WorldClock for the live world. Plain data and pure functions.
const LONGEST_STEP := 2.0            # a longer gap is sleep, not road
const VISIT := 20.0                  # seconds before a place counts as visited
const DAY := 60.0                    # seconds of driving that make a day
const TOP := 90.0                    # m/s
const LUNATION := 29.530588853
const NEW_MOON := 947182440.0        # 2000-01-06 18:14 UTC
const PHASES := ["new moon", "waxing crescent", "first quarter", "waxing gibbous", "full moon", "waning gibbous", "last quarter", "waning crescent"]
const SHOWERS := [["Quadrantids", 1, 3, 4], ["Lyrids", 4, 21, 23], ["Eta Aquariids", 5, 5, 7], ["Perseids", 8, 11, 13], ["Orionids", 10, 20, 22], ["Leonids", 11, 17, 18], ["Geminids", 12, 13, 14]]
var trip := {"metres": 0.0, "seconds": 0.0, "places": {}, "days": 0, "longest": 0, "run": 0, "last_day": -1000000, "today": -1000000, "today_seconds": 0.0}
var seen := {}                       # place -> {event id: [first, last, count]}
var _at := ""
var _stayed := 0.0
var _stayed_m := 0.0
var _showing := {}

## One step of driving. True when something worth saving at once happened: a visit or a new day. `day`: days since 1970 on the Mac's calendar.
func drive(speed: float, elapsed: float, place: String, now: float, day: int) -> bool:
	if elapsed <= 0.0 or elapsed > LONGEST_STEP or not is_finite(speed): return false
	var far := clampf(speed, 0.0, TOP) * elapsed; var news := false; trip.metres += far; trip.seconds += elapsed
	if _at != place: _at = place; _stayed = 0.0; _stayed_m = 0.0
	var before := _stayed; _stayed += elapsed; _stayed_m += far
	if trip.places.has(place):
		var p: Dictionary = trip.places[place]
		if before < VISIT and _stayed >= VISIT and (now - p.last > 3600.0 or now < p.last): p.visits += 1; news = true
		if _stayed >= VISIT: p.last = now
		p.metres += far; p.seconds += elapsed
	elif _stayed >= VISIT: trip.places[place] = {"first": now, "last": now, "visits": 1, "metres": _stayed_m, "seconds": _stayed}; news = true
	if trip.today != day: trip.today = day; trip.today_seconds = 0.0
	trip.today_seconds += elapsed
	if trip.today_seconds >= DAY and day > trip.last_day:             # a clock set back never counts a day twice
		trip.run = trip.run + 1 if trip.last_day == day - 1 else 1; trip.last_day = day; trip.days += 1; trip.longest = maxi(trip.longest, trip.run); news = true
	return news

func streak(day: int) -> int: return trip.run if day - int(trip.last_day) <= 1 else 0
func interrupt() -> void: _at = ""; _stayed = 0.0; _stayed_m = 0.0

## Everything on screen now, as {key: [place, id]}. Each showing counts once, however long it lasts.
func observe(now: Dictionary, t: float) -> bool:
	var fresh := false
	for k: String in now:
		if _showing.has(k): continue
		fresh = true; var m: Dictionary = seen.get_or_add(now[k][0], {}); var s: Array = m.get(now[k][1], [t, t, 0]); m[now[k][1]] = [minf(s[0], t), maxf(s[1], t), int(s[2]) + 1]
	_showing = now.duplicate(); return fresh

## [place, different events seen, events that can be seen there]
func collection(events: Array, places: Array) -> Array:
	return places.map(func(p: String) -> Array:
		var all := events.filter(func(e: Dictionary) -> bool: return e.place == p or e.place == "*").map(func(e: Dictionary) -> String: return e.id)
		return [p, all.filter(func(i: String) -> bool: return seen.get(p, {}).has(i)).size(), all.size()])

static func title(id: String) -> String: var s := id.replace("_", " ").replace("-", " "); return s.left(1).to_upper() + s.substr(1)

static func distance(m: float, miles: bool) -> String:
	var v := maxf(0.0, m) / (1609.344 if miles else 1000.0); var u := " mi" if miles else " km"
	if v < 99.95: return "%.1f" % (roundf(v * 10.0) / 10.0) + u
	var s := str(roundi(v)); var o := ""
	for i in s.length(): o += ("," if i > 0 and (s.length() - i) % 3 == 0 else "") + s[i]
	return o + u

static func moon_age(civil: float) -> float: return fposmod((civil - NEW_MOON) / 86400.0, LUNATION)
static func moon(civil: float) -> String: return PHASES[int(floorf(moon_age(civil) / LUNATION * 8.0 + 0.5)) % 8]
static func moon_lit(civil: float) -> float: return (1.0 - cos(TAU * moon_age(civil) / LUNATION)) / 2.0
static func season(month: int, day: int, south := false) -> String:
	var k := month * 100 + day; var i := 3 if k < 320 or k >= 1221 else 0 if k < 621 else 1 if k < 922 else 2
	return ["spring", "summer", "autumn", "winter"][(i + 2) % 4 if south else i]
static func shower(month: int, day: int) -> String:
	for s: Array in SHOWERS: if s[1] == month and day >= s[2] and day <= s[3]: return s[0]
	return ""

func save() -> Dictionary: return {"trip": trip, "seen": seen}
func restore(d: Dictionary) -> void:
	var t: Variant = d.get("trip"); if t is Dictionary:
		for k: String in trip:
			var v: Variant = t.get(k); if typeof(v) in [TYPE_INT, TYPE_FLOAT] and typeof(trip[k]) in [TYPE_INT, TYPE_FLOAT] and is_finite(float(v)): trip[k] = v if k in ["last_day", "today"] else maxf(0.0, v) if typeof(trip[k]) == TYPE_FLOAT else maxi(0, int(v))
			elif v is Dictionary and trip[k] is Dictionary: trip[k] = v
	trip.longest = maxi(trip.longest, trip.run); if d.get("seen") is Dictionary: seen = d.seen
