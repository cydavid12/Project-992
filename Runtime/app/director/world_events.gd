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
	var wreck := float(visit.get("crash_at", -1e9))             # also over a restart: not a second one soon after
	visit = {"start": now, "major": -1e9, "crash_at": wreck if wreck <= now else -1e9, "ids": {}}
	active = []
	next_t = now + rng.randf_range(60.0, 180.0)


## A new lap in the same place: what the last one showed may come again. Without this a big moment came once and never again until the app was restarted.
func lap() -> void:
	visit.ids = {}
	for x in active:
		visit.ids[x.id] = true


## Not simply any of them: what was just there waits, and every lap has its own taste ("likes", from lap_plan.gd).
func _one(pool: Array, c: Dictionary) -> Dictionary:
	var w := PackedFloat32Array()
	for e in pool:
		var ago := maxf(c.now - float(seen[e.id][1]), 0.0) if seen.has(e.id) else 1e9
		w.append((1.0 - 0.85 * exp(-ago / (2700.0 if e.rarity == "common" else 10800.0))) * (c.likes.call(e.id) if c.has("likes") else 1.0))
	var t := 0.0
	for x in w:
		t += x
	var u := rng.randf() * t
	for i in w.size():
		u -= w[i]
		if u <= 0.0:
			return pool[i]
	return pool[pool.size() - 1]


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
	if not _metres(e, c):
		return false
	var crash: bool = "crash" in e.get("tags", [])
	if crash and c.now - float(visit.get("crash_at", -1e9)) < 2400.0: ## another wreck of someone else, not a second one on the same lap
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
	next_t = c.now + rng.randf_range(60.0, 180.0) * float(c.get("spacing", 1.0))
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
		var pool: Array = must if not must.is_empty() else fit
		if _big_on():                                         # one rare, legendary or crash at a time; the rest of the tier can still run
			var small := pool.filter(func(e): return not _is_big(e))
			if small.is_empty():
				continue
			pool = small
		var e: Dictionary = pool[0] if not must.is_empty() else _one(pool, c)
		if must.is_empty() and not _is_big(e):
			var wrecks := pool.filter(func(q): return "crash" in q.get("tags", []))
			if not wrecks.is_empty() and rng.randf() < 0.18: ## occasional; 2400 s already separates them
				e = _one(wrecks, c)
		if c.place == "miami" and "crash" in e.get("tags", []) and rng.randf() < 0.55:
			var calm: Array = pool.filter(func(q): return not ("crash" in q.get("tags", []))) ## rare slots were mostly wrecks, so a Miami lap saw one almost every time
			if calm.is_empty():
				continue
			e = _one(calm, c)
		var x := {"id": e.id, "rarity": e.rarity, "t0": c.now, "t1": c.now + e.seconds, "distance": exp(rng.randf_range(log(e.near), log(maxf(e.far, e.near + 1.0)))), "bearing": rng.randf_range(-0.38, 0.38), "side": -1 if rng.randf() < 0.5 else 1, "seed": rng.randi(), "tags": e.get("tags", []), "big": _is_big(e)}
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
			visit.crash_at = c.now
		if e.has("unlocks"):
			unlocked[e.unlocks] = c.now
		return x
	empty += 1
	return null


func _is_big(e: Dictionary) -> bool:
	return e.rarity in ["rare", "legendary"] or "crash" in e.get("tags", [])


func _big_on() -> bool:
	for x in active:
		if x.get("big", false) or x.rarity in ["rare", "legendary"] or "crash" in x.get("tags", []):
			return true
	return false


## Metres along the driven loop (context key "km"). Missing or -1 does not block, so a tool with no graph still runs.
func _metres(e: Dictionary, c: Dictionary) -> bool:
	if not e.has("metres"):
		return true
	var km := float(c.get("km", -1.0))
	if km < 0.0:
		return true
	for w in e.metres:
		if km >= float(w[0]) - 400.0 and km <= float(w[1]):
			return true
	return false


func save() -> Dictionary:
	return {"seen": seen, "unlocked": unlocked, "last": last, "crash_at": visit.get("crash_at", -1e9)}


func restore(d: Dictionary) -> void:
	seen = d.seen
	unlocked = d.unlocked
	last = d.last
	visit["crash_at"] = float(d.get("crash_at", -1e9))
