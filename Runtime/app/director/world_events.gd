extends RefCounted
## Special moments as scheduled world events. One opportunity every 60 to 180 s: common 60 %, uncommon 28 %, rare 10 %, legendary 2 %.
const TIERS := ["common", "uncommon", "rare", "legendary"]
const ODDS := [0.60, 0.28, 0.10, 0.02]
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


func _init(r: RandomNumberGenerator, path := "") -> void:
	rng = r
	var f := FileAccess.open(path if path != "" else get_script().resource_path.get_base_dir() + "/events.json", FileAccess.READ)
	all = JSON.parse_string(f.get_as_text()).events


func arrive(now: float) -> void:
	visit = {"start": now, "major": -1e9, "crash": false, "ids": {}}
	active = []
	next_t = now + rng.randf_range(60.0, 180.0)


func _open(e: Dictionary, c: Dictionary) -> bool:
	if e.place != "*" and e.place != c.place:
		return false
	if e.id in last or (e.get("always", false) and visit.ids.has(e.id)):
		return false
	if e.has("hours"):
		var h: float = c.hour
		if (h < e.hours[0] or h >= e.hours[1]) if e.hours[0] < e.hours[1] else (h < e.hours[0] and h >= e.hours[1]):
			return false
	if e.has("months") and not float(c.month) in e.months:
		return false
	if e.has("dates") and not c.date in e.dates:
		return false
	if e.has("weather") and not c.weather in e.weather:
		return false
	if e.has("wind") and c.wind < e.wind:
		return false
	if e.has("sun") and (c.sun < e.sun[0] or c.sun > e.sun[1]):
		return false
	if e.has("after_rain") and (c.wet < 0.15 or c.rain > 0.4 or c.cloud > 0.85):
		return false
	if e.has("lanes") and c.lanes < e.lanes:
		return false
	if e.has("road") and not (e.road in c.road or (e.road == "town" and c.urban)):
		return false
	if e.has("requires") and c.now - float(unlocked.get(e.requires, -1e18)) > 36.0 * 3600.0:
		return false
	var crash: bool = "crash" in e.get("tags", [])
	if crash and visit.crash:
		return false
	var major: bool = e.rarity in ["rare", "legendary"]
	if major and (visit.ids.has(e.id) or c.now - visit.major < 720.0 or c.now - visit.start < 360.0 or c.left < 360.0):
		return false
	if e.get("secret", false) and seen.has(e.id) and c.now - float(seen[e.id][1]) < 30.0 * 86400.0:
		return false
	if c.tunnel and e.near < 5000.0:
		return false
	return true


## c: place, now (Unix), hour, month, date "MM-DD", weather, wind, wet, rain, cloud, sun (degrees), lanes, road (names), urban, tunnel, left (seconds of this visit)
func step(c: Dictionary):
	var i := 0
	while i < active.size():
		if active[i].t1 < c.now:
			active.remove_at(i)
		else:
			i += 1
	if c.now < next_t:
		return null
	next_t = c.now + rng.randf_range(60.0, 180.0)
	if c.left < 40.0:
		return null
	var u := rng.randf()
	var tier := 0
	while tier < 3 and u > ODDS[tier]:
		u -= ODDS[tier]
		tier += 1
	for k in range(tier, -1, -1):                            # a tier with nothing suitable passes its turn down
		var fit := all.filter(func(e): return e.rarity == TIERS[k] and _open(e, c))
		if fit.is_empty():
			continue
		var must := fit.filter(func(e): return e.get("always", false))
		var e: Dictionary = must[0] if not must.is_empty() else fit[rng.randi() % fit.size()]
		var x := {"id": e.id, "rarity": e.rarity, "t0": c.now, "t1": c.now + e.seconds, "distance": exp(rng.randf_range(log(e.near), log(maxf(e.far, e.near + 1.0)))), "bearing": rng.randf_range(-0.6, 0.6), "side": -1 if rng.randf() < 0.5 else 1, "seed": rng.randi(), "tags": e.get("tags", [])}
		active.append(x)
		last.append(e.id)
		if last.size() > 3:
			last.pop_front()
		seen[e.id] = [seen.get(e.id, [0, 0])[0] + 1, c.now]
		visit.ids[e.id] = true
		tally[e.rarity] = tally.get(e.rarity, 0) + 1
		if e.rarity in ["rare", "legendary"]:
			visit.major = c.now
		if "crash" in e.get("tags", []):
			visit.crash = true
		if e.has("unlocks"):
			unlocked[e.unlocks] = c.now
		return x
	empty += 1
	return null


func save() -> Dictionary:
	return {"seen": seen, "unlocked": unlocked, "last": last}


func restore(d: Dictionary) -> void:
	seen = d.seen
	unlocked = d.unlocked
	last = d.last
