extends RefCounted
## Trains, boats, aircraft and birds. Every position is a pure function of time and seed, so nothing is stored and nothing drifts apart after a restart.
const Seeds := preload("seeds.gd")
const TRAIN := {"subway": [13.0, 130.0, 300.0], "light_rail": [9.0, 40.0, 240.0], "monorail": [9.0, 24.0, 150.0], "rail": [19.0, 180.0, 900.0], "tram": [8.0, 32.0, 360.0], "metromover": [9.0, 24.0, 150.0], "metrorail": [13.0, 130.0, 300.0]}   # speed, length, gap in seconds
const CAR := {"metromover": [12.4, 7.0, 1, 18.0], "metrorail": [23.2, 15.6, 4, 24.0]}            # built lines: metres per car, between its bogies, cars, seconds in a station
const NEAR := 920.0              # metres: a train farther away is not worked out (movers.gd draws to 900)
const ON_TRACK := ["miami"]      # places whose trains run only on what the city really built: paths/<place>.guideway.json (worldgen/wg_rail.py)
var rails: Array = []
var boats: Array = []
var air: Array = []
var place := ""
var drives := {}                # the set drive that was made together with this graph (""), and "winter"
var bays := {}                  # painted parking bays: road -> [metres along it, metres beside its kerb lane, ..]


func load_file(path: String, slug: String) -> void:
	place = slug
	rails = []
	boats = []
	air = []
	bays = {}
	drives = {}
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null:
		return
	var d: Dictionary = JSON.parse_string(f.get_as_text())
	for r in d.rails:
		rails.append(_line(r))
	if slug in ON_TRACK:                     # never a train without rails below it
		rails = _built(slug)
	for b in d.boats:
		boats.append(_line(b))
	air = d.approaches
	drives = d.get("drives", {})
	for e in d.get("bays", {}):
		bays[int(e)] = PackedFloat32Array(d.bays[e])


## Lines with a built guideway or track, each point with its own height. No file: no trains.
func _built(slug: String) -> Array:
	var d: Variant = JSON.parse_string(FileAccess.get_file_as_string("res://director/paths/%s.guideway.json" % slug)) if FileAccess.file_exists("res://director/paths/%s.guideway.json" % slug) else null
	if not d is Dictionary: return []
	var out := []
	for q: Dictionary in d.lines:
		var l := _line(q); var y := PackedFloat32Array()
		for a: Array in q.xy: y.append(a[2])
		l.y = y; l.legs = _legs(l, q.get("stops", []), q.get("closed", false)); l.loop = bool(q.get("closed", false)) or q.name == "brickell"; out.append(l)
	return out


## The way of one train as [start of the leg in seconds, seconds it takes, from metre, to metre]; it stands between two legs. Lines that end where they began run without a gap: `period` seconds later the same train is back.
func _legs(l: Dictionary, stops: Array, closed: bool) -> Array:
	var c: Array = CAR[l.kind]; var v: float = TRAIN[l.kind][0]; var at_ := []; var t := 0.0; var out := []
	if closed:
		at_ = stops.duplicate()
		while at_.size() > 1 and stops[0] + l.len - at_[-1] < 30.0: at_.pop_back()      # the station at the seam is found twice
		at_.append(stops[0] + l.len)
	elif l.p[0].distance_to(l.p[-1]) < 1.0:                           # turns round behind the last station: in over one track, out over the other, from the same place
		at_ = stops.duplicate(); at_[-1] = l.len - at_[0]
	else: at_ = [c[0] * c[2]] + stops.filter(func(s: float) -> bool: return s > 200.0 and s < l.len - 200.0) + [l.len - 1.0]
	for i in at_.size() - 1:
		var run: float = at_[i + 1] - at_[i]
		if run < 30.0: continue
		var dur := run / v + v / 0.9; out.append([t, dur, at_[i], at_[i + 1]]); t += dur + c[3]
	l.period = t
	return out


## Metre of its middle (one car) or nose (several) after t seconds.
static func _along(l: Dictionary, t: float) -> float:
	var a := 0; var b: int = l.legs.size() - 1
	while a < b:
		var m := (a + b + 1) >> 1
		if l.legs[m][0] <= t: a = m
		else: b = m - 1
	var q: Array = l.legs[a]
	return q[2] + _ease(minf(t - q[0], q[1]), q[3] - q[2], TRAIN[l.kind][0], 0.9)


## Point of a built line, x and z with the height of the running surface as y.
static func rail_at(l: Dictionary, s: float) -> Vector3:
	if l.loop: s = fposmod(s, l.len)
	var ss: PackedFloat32Array = l.s; var i := clampi(ss.bsearch(s) - 1, 0, ss.size() - 2); var u := (s - ss[i]) / maxf(ss[i + 1] - ss[i], 0.01); var p: Vector2 = l.p[i].lerp(l.p[i + 1], u)
	return Vector3(p.x, lerpf(l.y[i], l.y[i + 1], u), p.y)


## Trains of the built lines near c: every car stands on its own two bogies on the track.
func _on_rails(k: int, t: float, c: Vector2, hour: float, out: Array) -> void:
	var l: Dictionary = rails[k]; var q: Array = TRAIN[l.kind]; var car: Array = CAR[l.kind]; var gap: float = q[2] * (2.5 if hour < 5.0 else 1.0); var off := Seeds.at(k, 77) * gap; var first := 0; var last := 0
	if l.loop: last = maxi(1, roundi(l.period / gap)) - 1; gap = l.period / (last + 1)
	else: first = floori((t - l.period - off) / gap) + 1; last = floori((t - off) / gap)
	var look: bool = absf(t - float(l.get("seen_t", -1e9))) > 1.0 or not l.has("close")      # once a second all of them, in between only those that can be near
	if look: l.seen_t = t; l.close = []
	for n: int in range(first, last + 1) if look else l.close:
		var u: float = fposmod(t - off - n * gap, l.period) if l.loop else t - off - n * gap
		if u < 0.0 or u >= l.period: continue
		var s := _along(l, u); var p := rail_at(l, s); var far := Vector2(p.x, p.z).distance_to(c)
		if look and far < NEAR + 60.0: l.close.append(n)
		if far > NEAR: continue
		var cars := []
		for i: int in car[2]:
			var m: float = s - (i + 0.5) * car[0] if car[2] > 1 else s; var a := rail_at(l, m + car[1] * 0.5); var b := rail_at(l, m - car[1] * 0.5); cars.append([(a + b) * 0.5, (a - b).normalized()])
		var d: Vector3 = cars[0][1]
		out.append({"what": "train", "kind": l.kind, "xz": Vector2(p.x, p.z), "dir": Vector2(d.x, d.z).normalized(), "length": car[0] * car[2], "line": k, "s": s, "y": p.y, "raised": l.raised, "cars": cars, "id": k * 100000 + posmod(n, 100000)})


func _line(r: Dictionary) -> Dictionary:
	var p := PackedVector2Array()
	var s := PackedFloat32Array()
	var t := 0.0
	for q in r.xy:
		var v := Vector2(q[0], -q[1])
		if not p.is_empty():
			t += v.distance_to(p[p.size() - 1])
		p.append(v)
		s.append(t)
	return {"p": p, "s": s, "len": t, "kind": r.get("kind", ""), "raised": r.get("raised", 0.0), "name": r.get("name", "")}


static func at(l: Dictionary, s: float) -> Array:
	var ss: PackedFloat32Array = l.s
	var i := clampi(ss.bsearch(s) - 1, 0, ss.size() - 2)
	var a: Vector2 = l.p[i]
	var b: Vector2 = l.p[i + 1]
	return [a.lerp(b, (s - ss[i]) / maxf(ss[i + 1] - ss[i], 0.01)), (b - a).normalized()]


static func _ease(t: float, l: float, v: float, a: float) -> float:
	## Distance after t seconds on a run of length l that starts and ends at rest.
	var ta := v / a
	var tot := l / v + ta
	if t <= 0.0:
		return 0.0
	if t < ta:
		return 0.5 * a * t * t
	if t < tot - ta:
		return 0.5 * a * ta * ta + v * (t - ta)
	return l - 0.5 * a * maxf(tot - t, 0.0) * maxf(tot - t, 0.0)


## Everything within `r` metres of `c` at Unix time t; hour 0..24 local; wind m/s.
func at_time(t: float, c: Vector2, r: float, hour: float, wind: float, vis: float) -> Array:
	var out := []
	for k in rails.size():
		var l: Dictionary = rails[k]
		if l.has("legs"):
			_on_rails(k, t, c, hour, out)
			continue
		var q: Array = TRAIN.get(l.kind, TRAIN["rail"])
		var gap: float = q[2] * (2.5 if hour < 5.0 else 1.0)
		var run: float = l.len / q[0] + q[0] / 0.9
		var off := Seeds.at(k, 77) * gap
		for n in range(floori((t - run - off) / gap) + 1, floori((t - off) / gap) + 1):
			var s := _ease(t - off - n * gap, l.len, q[0], 0.9)
			var x := at(l, s)
			if x[0].distance_to(c) < r:
				out.append({"what": "train", "kind": l.kind, "xz": x[0], "dir": x[1], "length": q[1], "line": k, "s": s, "raised": l.raised, "id": k * 100000 + posmod(n, 100000)})
	var calm := clampf(1.4 - wind / 11.0, 0.0, 1.0)
	for k in boats.size():
		var l: Dictionary = boats[k]
		var kind := "yacht" if k % 3 == 0 else "motorboat" if k % 3 == 1 else "sailboat"
		if (hour < 6.0 or hour > 21.0) and k % 3 != 0 or Seeds.at(k, int(t / 21600.0), 5) > calm * 0.8:
			continue
		var v := 4.5 if kind == "yacht" else 9.0 if kind == "motorboat" else 3.0
		var u := fposmod(t * v + Seeds.at(k, 3) * l.len * 2.0, l.len * 2.0)
		var x := at(l, u if u < l.len else 2.0 * l.len - u)
		if x[0].distance_to(c) < r:
			out.append({"what": "boat", "kind": kind, "xz": x[0], "dir": x[1] if u < l.len else -x[1], "speed": v, "id": 900000 + k})
	if vis > 1500.0:
		for k in air.size():
			var a: Dictionary = air[k]
			var gap := 150.0 if hour > 6.0 and hour < 24.0 else 900.0
			for n in 5:
				var i := floori(t / gap) - n
				if (i + k) % maxi(air.size(), 1) != 0:
					continue
				var left := 26000.0 - (t - (i + Seeds.at(i, k) * 0.4) * gap) * 75.0
				if left < 0.0 or left > 26000.0:
					continue
				var d := Vector2(a.dir[0], -a.dir[1])
				var p: Vector2 = Vector2(a.x, -a.y) - d * left
				out.append({"what": "aircraft", "kind": "airliner", "xz": p, "dir": d, "height": 15.0 + left * 0.0524, "speed": 75.0, "id": 800000 + k * 10000 + posmod(i, 10000)})
		if air.is_empty():
			var i := floori(t / 1400.0)                          # high traffic over the wild places
			var h := Seeds.at(i, 11) * TAU
			var d := Vector2(cos(h), sin(h))
			out.append({"what": "aircraft", "kind": "cruising", "xz": c.snapped(Vector2(20000, 20000)) + d * ((t - i * 1400.0) * 235.0 - 160000.0) + d.orthogonal() * (Seeds.at(i, 12) - 0.5) * 60000.0, "dir": d, "height": 10600.0, "speed": 235.0, "id": 850000 + posmod(i, 10000)})
	if hour > 5.5 and hour < 20.0 and wind < 14.0:                # flocks circle fixed homes in the world
		var g := 700.0
		for i in range(floori((c.x - 900.0) / g), floori((c.x + 900.0) / g) + 1):
			for j in range(floori((c.y - 900.0) / g), floori((c.y + 900.0) / g) + 1):
				if Seeds.at(i, j, 21) > 0.3:
					continue
				var w := t * 0.05 + Seeds.at(i, j, 22) * TAU
				var p := Vector2((i + 0.5) * g, (j + 0.5) * g) + Vector2(cos(w), sin(w * 0.73)) * (120.0 + 160.0 * Seeds.at(i, j, 23))
				out.append({"what": "birds", "kind": "flock", "xz": p, "dir": Vector2(-sin(w), cos(w)), "height": 25.0 + 60.0 * Seeds.at(i, j, 24), "count": 6 + int(40.0 * Seeds.at(i, j, 25)), "id": 700000 + posmod(i * 997 + j, 90000)})
	return out
