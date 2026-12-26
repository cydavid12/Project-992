extends RefCounted
## What makes this lap another lap: temper, pulls, traffic, people, the side of the road it likes. Drawn 3 km before the seam, unlike the last laps, and blended in slowly, so that nobody
## sees where one lap ends. Not drawn here: hour (the Mac's clock), weather (weather.gd), special moments (world_events.gd takes what was not seen for longest). Off: world_director.gd `story_on`.
const Seeds := preload("seeds.gd")
const KEEP := 10
const APART := 0.62
## name: [from, to, reached at most this much a second]
const RANGE := {"pace": [0.90, 1.10, 0.002], "pulls": [0.45, 1.35, 0.01], "traffic": [0.70, 1.05, 0.002], "people": [0.65, 1.15, 0.003]}      # more cars than usual would cost pictures a second
var rng: RandomNumberGenerator
var plan := {}
var past: Array = []
var _is := {}


func _init(r: RandomNumberGenerator) -> void:
	rng = r


func _draw() -> Dictionary:
	var p := {"lane": [-1, 0, 1][rng.randi() % 3], "taste": rng.randi() & 0xffffff}
	for k in RANGE:
		p[k] = rng.randf_range(RANGE[k][0], RANGE[k][1])
	return p


## 0 the same .. about 2: how differently two laps are driven.
static func apart(a: Dictionary, b: Dictionary) -> float:
	var s := 0.0
	for k in RANGE:
		var x: float = (float(a[k]) - float(b[k])) / (RANGE[k][1] - RANGE[k][0])
		s += x * x
	return sqrt(s) + (0.25 if int(a.lane) != int(b.lane) else 0.0)


func next() -> void:
	var best := {}
	var far := -1.0
	for tries in 40:
		var p := _draw()
		var d := 9.0
		for q in past:
			d = minf(d, apart(p, q))
		if d > far:
			far = d
			best = p
		if d >= APART:
			break
	plan = best
	past.append(best)
	if past.size() > KEEP:
		past.pop_front()
	if _is.is_empty():
		settle()


func settle() -> void:
	for k in RANGE:
		_is[k] = float(plan[k])


func step(dt: float) -> void:
	for k in RANGE:
		_is[k] = move_toward(_is[k], float(plan[k]), RANGE[k][2] * dt)


func now(k: String) -> float:
	return _is.get(k, 1.0)


## This lap's own speed on stretch i of the drive.
func stretch(i: int) -> float:
	return now("pace") * lerpf(0.94, 1.06, Seeds.at(i, int(plan.get("taste", 0)), 7))


func save() -> Dictionary:
	return {"plan": plan, "past": past, "is": _is}


func restore(d: Dictionary) -> void:
	if not d.get("plan") is Dictionary or not (d.plan as Dictionary).has_all(RANGE.keys() + ["lane", "taste"]):
		return
	plan = d.plan
	past = d.past
	_is = d["is"]
