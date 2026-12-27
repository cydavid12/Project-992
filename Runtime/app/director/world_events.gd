extends RefCounted
## Special moments as scheduled world events. An opportunity every 60 to 180 s; most are common or uncommon, a big one (rare, legendary, a crash) about once a lap.
## Only what can really be shown here and now is chosen: hour, date, weather, stretch of the drive, and what the player of the scenes says (`can`). Nothing comes twice within an hour;
## what has not been seen for longest is preferred, and two of one kind (`group`: road, air, water, sky, crash ..) seldom follow each other.
const TIERS := ["common", "uncommon", "rare", "legendary"]
const ODDS := [0.50, 0.400, 0.095, 0.005]
const GAP := [60.0, 180.0]
const REST := {"common": 3600.0, "uncommon": 3600.0, "rare": 21600.0, "legendary": 21600.0}      # seconds before the same id may come again; "secret" ones 30 days
const SECRET := 30.0 * 86400.0
var all: Array = []
var rng: RandomNumberGenerator
var next_t := 0.0
var active: Array = []
var last: Array = []           # ids of the last three
var seen := {}                 # id -> [times, last Unix time]
var unlocked := {}             # name -> Unix time
var visit := {}                # what this visit has had: major (time), crash, ids
var tally := {}
var empty := 0
var can := Callable()          # can(id) -> bool, set by whoever plays them (cast/events.gd): false when the place in the street or the model is missing
var share := 1.0               # fewer on battery or in heat (core/reactions.gd): 0.3 = a third as many
var _tier := -1                # the kind drawn for this opportunity, kept until something of it fits
var _hungry := false           # nothing fitted for two minutes (rain at noon ..): longer rests count only as the hour that always holds
var _since := -1.0
var _group := ""
var _before := {}              # id -> what `seen` said before the running one, for failed()
var _avoid := {}               # id -> not again before (it found no place just now)


func _init(r: RandomNumberGenerator, path := "") -> void:
	rng = r
	var f := FileAccess.open(path if path != "" else get_script().resource_path.get_base_dir() + "/events.json", FileAccess.READ)
	all = JSON.parse_string(f.get_as_text()).events


func arrive(now: float) -> void:
	visit = {"start": now, "major": -1e9, "crash_at": -1e9, "ids": {}}
	active = []
	_tier = -1
	next_t = now + rng.randf_range(GAP[0], GAP[1])


func _open(e: Dictionary, c: Dictionary) -> bool:
	if e.place != "*" and e.place != c.place:
		return false
	if e.id in last or (e.get("always", false) and visit.ids.has(e.id)) or c.now < float(_avoid.get(e.id, -1e18)):
		return false
	if seen.has(e.id):
		var ago: float = c.now - float(seen[e.id][1])
		if ago >= 0.0 and ago < (SECRET if e.get("secret", false) else REST.common if _hungry and not _is_big(e) else float(e.get("rest", REST[e.rarity]))):     # below zero: the Mac's clock was set back
			return false
	if e.has("hours"):
		var h: float = c.hour
		if (h < e.hours[0] or h >= e.hours[1]) if e.hours[0] < e.hours[1] else (h < e.hours[0] and h >= e.hours[1]):
			return false
	if e.has("months") and not float(c.month) in e.months:
		return false
	if e.has("dates") and not c.date in e.dates:
		return false
	if e.has("weekdays") and not float(posmod(floori(float(c.now) / 86400.0) + 4, 7)) in e.weekdays and not c.date in e.get("or_dates", []):      # 0 = Sunday
		return false
	if e.has("weather") and not c.weather in e.weather:
		return false
	if e.has("wind") and c.wind < e.wind:
		return false
	if e.has("sun") and (c.sun < e.sun[0] or c.sun > e.sun[1]):
		return false
	if e.has("after_rain") and (c.wet < 0.15 or c.rain > 0.7 or c.cloud > 0.80):
		return false
	if e.has("lanes") and c.lanes < e.lanes:
		return false
	if e.has("road") and not (e.road in c.road or (e.road == "town" and c.urban)):
		return false
	if e.has("requires") and c.now - float(unlocked.get(e.requires, -1e18)) > 36.0 * 3600.0:
		return false
	if not _metres(e, c):
		return false
	var crash: bool = "crash" in e.get("tags", [])
	if crash and c.now - float(visit.get("crash_at", -1e9)) < 2400.0: ## another wreck of someone else, not a second one on the same lap
		return false
	var major: bool = e.rarity in ["rare", "legendary"]
	if major and (c.now - visit.major < 720.0 or c.now - visit.start < 360.0 or c.left < 360.0):
		return false
	if c.tunnel and e.near < 5000.0:
		return false
	return not can.is_valid() or can.call(e.id)


## c: place, now (Unix), hour, month, date "MM-DD", weather, wind, wet, rain, cloud, sun (degrees), lanes, road (names), urban, tunnel, left (seconds of this visit)
func step(c: Dictionary):
	var i := 0
	while i < active.size():
		if active[i].t1 < c.now:
			active.remove_at(i)
		else:
			i += 1
	if c.now < next_t or c.left < 40.0:
		return null
	if _tier < 0:
		var u := rng.randf()
		_tier = 0
		while _tier < 3 and u > ODDS[_tier]:
			u -= ODDS[_tier]
			_tier += 1
	_hungry = _since >= 0.0 and c.now - _since > 120.0
	var e := _pick(c)
	_since = -1.0 if not e.is_empty() else c.now if _since < 0.0 else _since
	if e.is_empty():                                         # nothing fits here: look again a few hundred metres on, the turn is not lost
		empty += 1
		next_t = c.now + rng.randf_range(8.0, 16.0)
		return null
	_tier = -1
	next_t = c.now + rng.randf_range(GAP[0], GAP[1]) / clampf(share, 0.2, 2.0)
	return _begin(e, c.now)


## A tier with nothing suitable passes its turn down; a common turn may also go to an uncommon one.
func _pick(c: Dictionary) -> Dictionary:
	var order := range(_tier, -1, -1)
	if _tier == 0:
		order = [0, 1]
	for e in all:                                             # what the sky offers for a few minutes only (rainbow, New Year) goes before everything
		if e.get("first", false) and _open(e, c):
			return e
	var big := _big_on()                                      # one rare, legendary or crash at a time; the rest can still run
	if not big:                                               # accidents of others find room on a sixth of the drive only and lost nearly every draw: after so many hours without one ("due") the first good place is theirs
		var ago := 1e9
		for e in all:
			if "crash" in e.get("tags", []) and seen.has(e.id) and c.now >= float(seen[e.id][1]):
				ago = minf(ago, c.now - float(seen[e.id][1]))
		var due := all.filter(func(e): return e.has("due") and ago > float(e.due) * 3600.0 and _open(e, c))
		var all_ := 0.0
		for e in due:
			all_ += float(e.get("weight", 1.0))
		var u := rng.randf() * all_ if not due.is_empty() else 0.0
		for e in due:
			u -= float(e.get("weight", 1.0))
			if u <= 0.0:
				return e
	for k: int in order:
		var fit := all.filter(func(e): return e.rarity == TIERS[k] and not (big and _is_big(e)) and _open(e, c))
		if fit.is_empty():
			continue
		for e in fit:
			if e.get("always", false):
				return e
		var sum := 0.0
		var weights := []
		for e in fit:
			var hours: float = (c.now - float(seen[e.id][1])) / 3600.0 if seen.has(e.id) else 48.0
			var w: float = float(e.get("weight", 1.0)) * clampf(hours / 6.0, 0.2, 4.0) * (0.15 if e.get("group", "") == _group and _group != "" else 1.0)
			if "crash" in e.get("tags", []):                       # brakes lock and cars swim in the wet
				w *= 1.0 + 5.0 * clampf(float(c.get("wet", 0.0)), 0.0, 1.0)
			weights.append(w)
			sum += w
		var u := rng.randf() * sum
		for n in fit.size():
			u -= weights[n]
			if u <= 0.0:
				return fit[n]
		return fit[-1]
	return {}


func _begin(e: Dictionary, now: float) -> Dictionary:
	var x := {"id": e.id, "rarity": e.rarity, "t0": now, "t1": now + e.seconds, "distance": exp(rng.randf_range(log(e.near), log(maxf(e.far, e.near + 1.0)))), "bearing": rng.randf_range(-0.38, 0.38), "side": -1 if rng.randf() < 0.5 else 1, "seed": rng.randi(), "tags": e.get("tags", []), "big": _is_big(e)}
	active.append(x)
	last.append(e.id)
	if last.size() > 3:
		last.pop_front()
	_before[e.id] = [seen.get(e.id), visit.get("major", -1e9), visit.get("crash_at", -1e9)]
	_group = e.get("group", "")
	seen[e.id] = [seen.get(e.id, [0, 0])[0] + 1, now]
	visit.get_or_add("ids", {})[e.id] = true
	tally[e.rarity] = tally.get(e.rarity, 0) + 1
	if e.rarity in ["rare", "legendary"]:
		visit.major = now
	if "crash" in e.get("tags", []):
		visit.crash_at = now
	if e.has("unlocks"):
		unlocked[e.unlocks] = now
	return x


## One by name, now, whatever hour or weather it is (tests, a birthday). {} when nobody knows it.
func play(id: String, now: float) -> Dictionary:
	for e in all:
		if e.id == id:
			return _begin(e, now)
	return {}


## The player found no place for it after all: it does not count as seen, and the next one comes soon.
func failed(id: String, now: float) -> void:
	for x in active.duplicate():
		if x.id == id:
			active.erase(x)
	if _before.has(id):
		var b: Array = _before[id]
		if b[0] == null:
			seen.erase(id)
		else:
			seen[id] = b[0]
		visit.major = b[1]
		visit.crash_at = b[2]
		_before.erase(id)
	last.erase(id)
	_avoid[id] = now + 240.0
	next_t = minf(next_t, now + rng.randf_range(5.0, 15.0))


func _is_big(e: Dictionary) -> bool:
	return e.rarity in ["rare", "legendary"] or "crash" in e.get("tags", [])


func _big_on() -> bool:
	for x in active:
		if x.get("big", false) or x.rarity in ["rare", "legendary"] or "crash" in x.get("tags", []):
			return true
	return false


## Metres along the driven loop (context key "km"). Missing or -1 does not block, so a tool with no graph still runs. Below zero: metres before the end of the loop (context key "loop", its length),
## for places in the last third, which move when something is built into the drive before them.
func _metres(e: Dictionary, c: Dictionary) -> bool:
	if not e.has("metres"):
		return true
	var km := float(c.get("km", -1.0))
	if km < 0.0:
		return true
	var loop := float(c.get("loop", 0.0))
	for w in e.metres:
		var a := float(w[0]); var b := float(w[1])
		if a < 0.0:
			if loop <= 0.0:
				return true
			a += loop; b += loop
		if km >= a - 60.0 and km <= b:
			return true
	return false


func save() -> Dictionary:
	return {"seen": seen, "unlocked": unlocked, "last": last}


func restore(d: Dictionary) -> void:
	seen = d.seen
	unlocked = d.unlocked
	last = d.last
