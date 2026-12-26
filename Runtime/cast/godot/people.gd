class_name CastPeople extends Node3D
## The people of a place: walkers on the pavements, couples and groups, standing and sitting people, crossings of the director. Built around the car, in front first.
const NEAR := 135.0; const BEHIND := 55.0; const CELL := 48.0; const MOST := 245
const HOURS := [.35, .25, .16, .08, .06, .10, .25, .45, .65, .80, .90, .95, 1.0, 1.0, .95, .95, 1.0, 1.0, 1.0, 1.0, .95, .85, .70, .50]
var crowd := CastCrowd.new()
var density := 1.0                       # of the preset and the place
var season := ""
var _p := PackedVector3Array()           # all walk points
var _from := PackedInt32Array(); var _len := PackedInt32Array(); var _busy := PackedFloat32Array()
var _cells := {}                         # Vector2i -> [walk index, first point] every 8 points
var _d := PackedFloat32Array(); var _w := PackedByteArray(); var _link := PackedInt32Array()      # export/ways.py: across the line, how far to either side is free (cm), where the ends go on
var _room := PackedByteArray(); var _foot := PackedByteArray(); var _foot_y := PackedFloat32Array(); var _block := {}
var _spots := {}; var _spot_p := PackedVector3Array(); var _spot_a := PackedFloat32Array()
var _seat_p := PackedVector3Array(); var _seat_yaw := PackedFloat32Array()
var walkers: Array = []
var still: Array = []
var _r := RandomNumberGenerator.new()
var _dogs := 0.0                         # share of single walkers with a dog now
var _runs := 0.0; var _kids := 0.0       # share of joggers, of families with children among those who come along
var _id := 0; var _cross := {}            # number of the next person; crossing groups: how much they stand (1) or walk (0)
var _street := {}                       # Busy.pavement() of the street we are on; empty: the same everywhere
var _t := 0.0; var _ask := 0.0; var _step := 0.0; var _fresh := true; var _last := Vector3.ZERO

func _init() -> void: add_child(crowd)

func open(world_dir: String, seed_: int) -> bool:
	_r.seed = seed_ ^ 0x5eed; walkers = []; still = []; _cells = {}; _spots = {}; _from = []; _len = []; _busy = []; _fresh = true
	var d := CastStore.read(world_dir.path_join("cast.p9ca"))
	if d.is_empty(): _p = []; return false
	_p = CastStore.vec3(d.walk_p); _spot_p = CastStore.vec3(d.spot_p); _spot_a = d.spot_a; _seat_p = CastStore.vec3(d.seat_p); _seat_yaw = d.seat_yaw
	_d = d.get("walk_d", PackedFloat32Array()); _w = d.get("walk_w", PackedByteArray()); _link = d.get("link", PackedInt32Array()); _room = d.get("spot_free", PackedByteArray()); _foot = d.get("foot", PackedByteArray()); _foot_y = d.get("foot_y", PackedFloat32Array()); _block = {}
	var fk: PackedInt32Array = d.get("foot_key", PackedInt32Array()); for i in _foot_y.size(): _block[Vector2i(fk[i * 2], fk[i * 2 + 1])] = i
	if _w.size() != _p.size() * 2: _old(d.walk_n)
	var shop := {}
	for i in _spot_p.size():
		var c := _cell(_spot_p[i]); _spots.get_or_add(c, []).append(i); var s: Vector2 = shop.get(c, Vector2.ZERO); shop[c] = s + Vector2(_spot_a[i * 3 + 1], 1.0)
	var at := 0
	for n: int in d.walk_n:
		_from.append(at); _len.append(n); var c := _cell(_p[at + n / 2]); var s: Vector2 = shop.get(c, Vector2.ZERO); _busy.append(0.35 + 0.65 * minf(1.0, 2.0 * s.x / maxf(s.y, 1.0)) if s.y > 2.0 else 0.16)
		for k in range(0, n, 8): _cells.get_or_add(_cell(_p[at + k]), []).append(Vector2i(_len.size() - 1, k))
		at += n
	return true

## A place planned without export/ways.py (tests, other cities): lines as they are, 1.1 m free to either side, no way on at an end.
func _old(lens: PackedInt32Array) -> void:
	_d.resize(_p.size() * 2); _w.resize(_p.size() * 2); _w.fill(110); _link.resize(lens.size() * 6); _link.fill(-1); var at := 0
	for n: int in lens:
		for i in n: var v := _p[at + mini(i + 1, n - 1)] - _p[at + maxi(i - 1, 0)]; var h := Vector2(v.x, v.z).normalized(); _d[(at + i) * 2] = -h.y; _d[(at + i) * 2 + 1] = h.x
		at += n

## Height of the ground at p for somebody who stands there. NAN: something is in his way; INF: a kerb; -INF: nobody has looked there.
func foot(p: Vector3) -> float:
	var i: int = _block.get(Vector2i(floori(p.x / 16.0), floori(p.z / 16.0)), -1)
	if i < 0: return -INF
	var v := _foot[i * 4096 + (floori(p.x * 4.0) & 63) * 64 + (floori(p.z * 4.0) & 63)]; return NAN if v == 0 else INF if v == 255 else _foot_y[i] + (v - 1) * 0.02

static func _cell(p: Vector3) -> Vector2i: return Vector2i(floori(p.x / CELL), floori(p.z / CELL))

static func season_for(temperature: float) -> String: return "summer" if temperature > 19.0 else "winter" if temperature < 6.0 else "autumn"

func dress(temperature: float) -> void:
	var s := season_for(temperature)
	if s != season and (season == "" or walkers.is_empty() or _fresh):
		if crowd.load_season(s): season = s; walkers = []; still = []; _fresh = true

func _next() -> int: _id += 1; return _id

## Children are never alone: whoever asks for one person gets a grown one.
func _body(any := false) -> Vector2i:
	var b := _any(); var n := 0
	while not any and n < 20 and crowd.bodies[b.x].kind == "child": b = _any(); n += 1
	return b
func _any() -> Vector2i: return Vector2i(crowd.walkers[_r.randi() % crowd.walkers.size()], _r.randi() % int(crowd.info.colours))

## ctx: x, z of the car, fwd (Vector2), origin, eye (camera, relative to origin), hour, rain, cut, crossings
func step(delta: float, ctx: Dictionary) -> void:
	if crowd.info.is_empty() or _p.is_empty(): return
	_t += delta; _step = delta; _ask -= delta; var car := Vector3(ctx.x, 0.0, ctx.z); var o := Vector3(ctx.origin[0], ctx.origin[1], ctx.origin[2])
	if ctx.get("cut", false) or car.distance_to(_last) > 60.0: _fresh = true; walkers = []; still = []
	_last = car
	if _ask <= 0.0 or _fresh: _ask = 0.5; _fill(car, ctx.fwd, ctx, _fresh); _fresh = false
	var eye: Vector3 = ctx.eye; var open: float = ctx.get("umbrellas", 1.0 if ctx.rain > 0.12 else 0.0); var wet: bool = open > 0.5      # share of the umbrellas that are up (core/fall.gd): one after another, not all in one picture
	if not _out.is_empty() or not shut.is_empty():
		if not _out.is_empty() and Vector2(_out[0].x - car.x, _out[0].z - car.z).length() > 200.0: _out = []
		for w: Dictionary in walkers: if w.hop <= 0.0 and _blocked(_at(w.walk, clampf(w.s + w.dir * 2.0, 0.0, (_len[w.walk] - 1) * 2.0), w.side * w.dir)): _back(w)      # they turn round before it
	for w: Dictionary in walkers: _walk(w, delta, o, eye, open > 0.0 and float(absi(hash(int(float(w.v) * 9973.0))) % 97) / 97.0 < open)      # who walks together opens together
	if ctx.rain > 0.3: still = still.filter(func(s: Dictionary) -> bool: return not s.sit or (s.p - o - eye).length() < 45.0)      # terraces empty before we come, not while we look
	for s: Dictionary in still:
		if not s.has("id"): s.id = _next()
		var p: Vector3 = s.p - o; var clip: String = "umbrella" if wet and s.umb and not s.sit else s.clip; var t: Vector3 = s.get_or_add("track", crowd.track(s.body, s.clip)) if clip == s.clip else crowd.track(s.body, clip); crowd.add(s.body, s.col, p, s.yaw, t.x + fposmod((_t + s.phase) * t.z, 1.0) * t.y, 0.0, 0.0, p.distance_to(eye), clip == "umbrella", s.id, s.get("bag", 0))
		if s.has("dog"): _with_dog(s.dog, s, p, s.yaw, "wait", _t + s.phase, eye)
	_crossings(ctx.get("crossings", []), o, eye, wet)
	if extra.is_valid(): extra.call(crowd)                                       # those at an event (street.gd) go into the same draws
	crowd.flush()

## Nobody stands or walks where a crash is about to play: on that side of the way, r metres along it, until we have passed.
var _out: Array = []
func keep_out(p: Vector3, r: float, d: Vector3, side: float) -> void:
	_out = [p, r, d, signf(side)]; walkers = walkers.filter(func(w: Dictionary) -> bool: return not _blocked(w.p)); still = still.filter(func(s: Dictionary) -> bool: return not _blocked(s.p))
var extra := Callable()
var shut: Array = []:                    # [place, radius]: an event stands there; walkers turn before it, nobody new comes. It opens out of sight: whoever is in the middle of it goes
	set(v): shut = v; walkers = walkers.filter(func(w: Dictionary) -> bool: return not _blocked(w.p)); still = still.filter(func(s: Dictionary) -> bool: return s.key < 0 or not _blocked(s.p))
func _blocked(p: Vector3) -> bool:
	for q: Array in shut: if Vector2(p.x - q[0].x, p.z - q[0].z).length_squared() < q[1] * q[1]: return true
	if _out.is_empty(): return false
	var v := p - (_out[0] as Vector3); var d: Vector3 = _out[2]; var across: float = (v.x * -d.z + v.z * d.x) * _out[3]
	return absf(v.x * d.x + v.z * d.z) < _out[1] and across > -2.5 and across < 9.0

func _fill(car: Vector3, fwd: Vector2, ctx: Dictionary, everywhere: bool) -> void:
	var keep := func(p: Vector3) -> bool:
		var d := Vector2(p.x - car.x, p.z - car.z); return d.length() < NEAR + 12.0 and d.dot(fwd) > -BEHIND
	walkers = walkers.filter(func(w: Dictionary) -> bool: return keep.call(w.p)); still = still.filter(func(s: Dictionary) -> bool: return keep.call(s.p))
	var hour: float = ctx.hour; _street = ctx.get("pavement", {}); var busy := lerpf(HOURS[int(hour) % 24], HOURS[(int(hour) + 1) % 24], fposmod(hour, 1.0)) * density * float(_street.get("crowd", 0.45 if ctx.rain > 0.12 else 1.0)); var have := {}; _dogs = 0.0 if ctx.rain > 0.12 or crowd.roles.dog.is_empty() else lerpf(0.02, 0.10, clampf(minf(hour - 5.5, 23.0 - hour), 0.0, 1.0)); _ways(String(ctx.get("klass", "other")), hour, ctx.rain > 0.12); var c0 := _cell(car); var reach := ceili(NEAR / CELL)
	for w: Dictionary in walkers: var k := Vector2i(w.walk, int(w.s / 16.0)); have[k] = int(have.get(k, 0)) + 1
	var held := {}
	for s: Dictionary in still: held[s.key] = true
	for x in range(c0.x - reach, c0.x + reach + 1):
		for y in range(c0.y - reach, c0.y + reach + 1):
			var c := Vector2i(x, y)
			for q: Vector2i in _cells.get(c, []):
				var p := _p[_from[q.x] + q.y]; var d := Vector2(p.x - car.x, p.z - car.z); var along := d.dot(fwd); var far := d.length()
				if far > NEAR or along < -BEHIND + 8.0 or walkers.size() >= MOST or have.has(Vector2i(q.x, q.y / 8)): continue
				if not everywhere and far < NEAR - 22.0 and along > -12.0: continue          # nobody appears in view
				have[Vector2i(q.x, q.y / 8)] = 1
				if _r.randf() < 0.62 * busy * _busy[q.x]: _spawn(q.x, q.y * 2.0 + _r.randf() * 14.0, car, Vector2.ZERO if everywhere else fwd)
			for i: int in _spots.get(c, []):
				if held.has(i): continue
				var p := _spot_p[i]; var d := Vector2(p.x - car.x, p.z - car.z); var u := _spot_a[i * 3 + 2]; var shop := _spot_a[i * 3 + 1]; var far := d.length()
				if u > (0.34 if shop > 0.0 else 0.06) * busy or far > NEAR or d.dot(fwd) < -BEHIND + 8.0 or not everywhere and far < NEAR - 22.0: continue
				if not _blocked(p): _group(i, p, _spot_a[i * 3], fposmod(u * 7919.0, 1.0))
	for i in _seat_p.size():
		var p := _seat_p[i]; var d := Vector2(p.x - car.x, p.z - car.z)
		if held.has(-1 - i) or d.length() > NEAR or d.dot(fwd) < -BEHIND + 8.0 or not everywhere and d.length() < NEAR - 22.0 or ctx.rain > 0.12: continue
		var u := fposmod(sin(float(i) * 12.9898) * 43758.5453, 1.0)
		if u > (float(_street.seats) * minf(density, 1.0) if _street.has("seats") else 0.55 * busy): held[-1 - i] = true; continue
		var two := fposmod(u * 97.0, 1.0) < 0.45; var side := Vector3(cos(_seat_yaw[i]), 0.0, -sin(_seat_yaw[i])); var clips := ["sit_sit", "sit_phone", "sit_chat"]
		for k in (2 if two else 1): var b := _body(); still.append({"key": -1 - i, "p": p + side * ((0.38 if k == 0 else -0.38) if two else 0.15), "yaw": _seat_yaw[i], "body": b.x, "col": b.y, "clip": clips[2] if two else clips[_r.randi() % 2], "phase": _r.randf() * 15.0, "sit": true, "umb": false})

## Joggers in the cool of the morning and a few before dusk, beside the bay and on Ocean Drive; children by day, most of them near the beach (about every fifteenth walker there).
func _ways(klass: String, h: float, wet: bool) -> void:
	var cool := maxf(smoothstep(5.2, 6.2, h) * (1.0 - smoothstep(9.0, 10.5, h)), 0.45 * smoothstep(16.5, 17.5, h) * (1.0 - smoothstep(19.3, 20.3, h))); var few: float = {"causeway": 0.34, "ocean": 0.13, "avenue": 0.10, "brickell_side": 0.06, "collins": 0.06}.get(klass, 0.02)
	_runs = 0.0 if wet or crowd.roles.jog.is_empty() or walkers.reduce(func(n: int, w: Dictionary) -> int: return n + int(w.has("home")), 0) >= 6 else few * cool
	var light := smoothstep(8.0, 9.5, h) * (1.0 - smoothstep(19.5, 21.0, h)); _kids = 0.0 if crowd.roles.child.is_empty() else ({"ocean": 0.088, "collins": 0.06} as Dictionary).get(klass, 0.035) * light
func _kid() -> Vector2i: return Vector2i(crowd.roles.child[_r.randi() % crowd.roles.child.size()], _r.randi() % int(crowd.info.colours))

## fwd: nobody of a group may appear in view of the car, the scatter along the line included; zero: anywhere.
func _spawn(walk: int, s: float, car := Vector3.ZERO, fwd := Vector2.ZERO) -> void:
	var before := walkers.size()
	var n := 1; var u := _r.randf()
	var g: float = _street.get("groups", 0.40)                       # share that is not alone; one group in six is a three
	if u < g * 0.85: n = 2
	elif u < g: n = 3
	var run := _r.randf() < _runs; var small := 0
	if run: n = 2 if _r.randf() < 0.15 else 1
	elif _r.randf() < _kids: n = 2 if _r.randf() < 0.4 else 3 if _r.randf() < 0.85 else 4; small = 1 if n < 4 and _r.randf() < 0.75 or n == 2 else 2
	var dir := 1.0 if _r.randf() < 0.5 else -1.0; var pace := 0.0; var umb := _r.randf() < 0.6; s = clampf(s, 0.5, (_len[walk] - 1) * 2.0 - 0.5); var mid := _r.randf_range(-0.42, 0.42)      # the lines are 0.9 m apart: nobody walks in a file
	for k in n:
		var b := _kid() if k >= n - small else _body()
		if run: b.x = crowd.roles.jog[_r.randi() % crowd.roles.jog.size()]
		var clips: Dictionary = crowd.bodies[b.x].clips; var c: String = ["walk_talk", "walk_talk", "walk_walk"][_r.randi() % 3] if n > 1 else ["walk_walk", "walk_walk", "walk_walk", "walk_phone", "walk_walk", "walk_coffee", "walk_pockets"][_r.randi() % 7]
		if run: c = "jog"
		var bag := 0; var girl: bool = crowd.bodies[b.x].female
		if crowd.bodies[b.x].kind == "adult" and not run and _r.randf() < maxf(0.30, float(_street.get("bags", 0.0))): bag = 2 if _r.randf() < (0.75 if girl else 0.15) else 1      # to or from the beach, more
		if not clips.has(c): c = "walk_walk"
		if pace == 0.0: pace = clampf(float(clips[c].speed) * _r.randf_range(0.97, 1.14), 2.7, clampf(1.53 / crowd.track(b.x, c, b.y).z, 2.7, 3.3)) if run else minf(float(clips[c].speed) * _r.randf_range(0.92, 1.08), 1.15 if small > 0 else 9.0)      # small legs set the pace; nobody runs above 184 steps a minute
		var w := {"walk": walk, "s": s, "dir": dir, "v": pace, "side": mid + (k - (n - 1) * 0.5) * _r.randf_range(0.58, 0.70), "bag": bag, "body": b.x, "col": b.y, "clip": c, "dist": _r.randf() * 2.0, "yaw": 0.0, "p": Vector3.ZERO, "umb": umb, "new": true, "lag": 0.0, "want": 0.0, "hop": 0.0}
		w.s += _r.randf_range(-0.22, 0.22) if n > 1 else 0.0
		if run: w.home = w.side
		elif n == 1 and _dogs > 0.0 and _r.randf() < _dogs: w.clip = "walk_walk"; w.v = float(clips.walk_walk.speed) * _r.randf_range(0.86, 0.98); w.dog = _dog(); w.s = clampf(w.s, 0.5, (_len[walk] - 1) * 2.0 - 0.5)
		w.lag = minf(_tight(w), w.s if dir > 0.0 else (_len[walk] - 1) * 2.0 - w.s); w.s -= w.lag * dir; _where(w)
		var d := Vector2(w.p.x - car.x, w.p.z - car.z)
		if fwd != Vector2.ZERO and d.length() < NEAR - 22.0 and d.dot(fwd) > -12.0: walkers.resize(before); return
		if not _blocked(w.p): walkers.append(w)

func _dog() -> Vector2i: return Vector2i(crowd.roles.dog[_r.randi() % crowd.roles.dog.size()], _r.randi() % int(crowd.info.colours))

## Dog d of the person at p: before the owner's right hand, on a lead.
func _with_dog(d: Vector2i, w: Dictionary, p: Vector3, yaw: float, clip: String, at: float, eye: Vector3) -> void:
	var f := Vector3(-sin(yaw), 0.0, -cos(yaw)); var r := Vector3(-f.z, 0.0, f.x); var b: Dictionary = crowd.bodies[d.x]; var walks := clip == "walk_walk"; var to := f * 0.55 + r * 0.55
	if walks:                                                                    # before him on the same free strip; at its end and on the step to the next it waits for him
		if w.hop > 0.0: to = (w.to as Vector3) - (w.p as Vector3); to *= minf(1.0, 0.8 / maxf(to.length(), 0.01))
		else: to = _at(w.walk, clampf(w.s + w.dir * (0.62 + float(b.height) * 0.45), 0.0, (_len[w.walk] - 1) * 2.0), (w.side + 0.42) * w.dir) - w.p
	w.lead = (w.get("lead", to) as Vector3).move_toward(to, _step * 3.4); var q := p + (w.lead as Vector3); var turn := yaw if walks else yaw + 0.9; var n: Array = b.neck
	crowd.add(d.x, d.y, q, turn, crowd.row(d.x, clip, at, d.y), 0.0, 0.0, q.distance_to(eye), false, -int(w.id) - 1000000)
	if q.distance_to(eye) < 26.0: crowd.lead(p + crowd.grip(w.body, clip, at, w.col, yaw), q + Vector3(n[0], n[1], n[2]).rotated(Vector3.UP, turn) * CastCrowd.size(d.x, d.y), w.id)

## A place on line walk, s metres along it and side metres to its right, or as far to that side as is free there.
func _at(walk: int, s: float, side: float) -> Vector3:
	var i := clampi(int(s * 0.5), 0, _len[walk] - 2); var k := _from[walk] + i; var a := clampf(side, _w[k * 2] * -0.01, _w[k * 2 + 1] * 0.01); var b := clampf(side, _w[k * 2 + 2] * -0.01, _w[k * 2 + 3] * 0.01)
	return (_p[k] + Vector3(_d[k * 2] * a, 0.0, _d[k * 2 + 1] * a)).lerp(_p[k + 1] + Vector3(_d[k * 2 + 2] * b, 0.0, _d[k * 2 + 3] * b), clampf(s * 0.5 - i, 0.0, 1.0))

## Where it is too narrow to walk abreast the outer ones fall behind, each side by another step: so many metres.
func _tight(w: Dictionary) -> float:
	var k: int = _from[w.walk] + clampi(int(w.s * 0.5 + 0.5), 0, _len[w.walk] - 1); var side: float = w.side * w.dir; var over := maxf(side - _w[k * 2 + 1] * 0.01, -side - _w[k * 2] * 0.01)
	return 0.0 if over <= 0.12 else over * (1.3 if w.side > 0.0 else 2.4)

func _where(w: Dictionary) -> Vector3:
	if w.hop > 0.0: w.p = (w.to as Vector3).lerp(w.off, w.hop / w.long); var v: Vector3 = w.to - w.off; return Vector3(v.x, 0.0, v.z).normalized()
	var i := clampi(int(w.s * 0.5), 0, _len[w.walk] - 2); var key := Vector4(w.walk, i, w.side, w.dir)
	if w.get("key") != key:                                                       # the two ends of his stretch hold for the next 2 m
		var side: float = w.side * w.dir; w.key = key; w.a = _at(w.walk, i * 2.0, side); w.b = _at(w.walk, i * 2.0 + 2.0, side); w.want = _tight(w); var d: Vector3 = (w.b - w.a) * float(w.dir); w.h = Vector3(d.x, 0.0, d.z).normalized()
	w.p = (w.a as Vector3).lerp(w.b, clampf(w.s * 0.5 - i, 0.0, 1.0)); return w.h

## Whoever runs goes round those who walk, in good time and back again.
func _round(w: Dictionary, delta: float) -> void:
	var at: float = w.side * w.dir; var to: float = w.home * w.dir
	for q: Dictionary in walkers:
		if q.walk != w.walk or is_same(q, w): continue
		var gap: float = (q.s - w.s) * w.dir; var side: float = q.side * q.dir
		if gap > -0.8 and gap < (7.0 if q.dir == w.dir else 13.0) and absf(side - to) < 0.75: to = side + (0.85 if at >= side else -0.85)
	w.side = move_toward(at, clampf(to, -1.1, 1.1), delta * 1.3) * w.dir

func _walk(w: Dictionary, delta: float, o: Vector3, eye: Vector3, wet: bool) -> void:
	var go: float = w.v * delta; var end: float = (_len[w.walk] - 1) * 2.0
	if w.lag != w.want: var lag := move_toward(w.lag, w.want, delta * 0.45); go -= lag - w.lag; w.lag = lag
	if w.hop > 0.0: w.hop -= go
	else:
		w.s += w.dir * go
		if w.s < 0.0 or w.s > end: _turn(w, end)
	if w.has("home"): _round(w, delta)
	var h := _where(w); var yaw := atan2(-h.x, -h.z); w.yaw = yaw if w.new else lerp_angle(w.yaw, yaw, 1.0 - exp(-delta * 4.0)); w.dist += go; w.new = false
	var p: Vector3 = w.p - o; var umb: bool = wet and w.umb and crowd.has_clip(w.body, "walk_umbrella")
	if not w.has("id"): w.id = _next()
	if w.get("wet") != umb: w.wet = umb; w.track = crowd.track(w.body, "walk_umbrella" if umb else w.clip, w.col)
	var t: Vector3 = w.track; crowd.add(w.body, w.col, p, w.yaw, t.x + fposmod(w.dist * t.z, 1.0) * t.y, 0.0, 0.0, p.distance_to(eye), umb, w.id, w.bag)
	if w.has("dog"): _with_dog(w.dog, w, p, w.yaw, "walk_walk", w.dist, eye)

## At the end of a line: a straight step to the line that export/ways.py has found free, or round.
func _turn(w: Dictionary, end: float) -> void:
	var k: int = (int(w.walk) * 2 + int(w.s > 0.0)) * 3; w.s = clampf(w.s, 0.0, end)
	if _link[k] < 0 or not shut.is_empty() and _blocked(_p[_from[_link[k]] + _link[k + 1]]): _back(w); return
	w.off = _at(w.walk, w.s, w.side * w.dir); w.walk = _link[k]; w.s = _link[k + 1] * 2.0; w.dir = float(_link[k + 2]); w.to = _at(w.walk, w.s, w.side * w.dir); w.long = maxf((w.off as Vector3).distance_to(w.to), 0.001); w.hop = w.long
## Back the same way, on the same side of the pavement.
func _back(w: Dictionary) -> void:
	w.dir = -w.dir; w.side = -w.side; w.lag = -w.lag
	if w.has("home"): w.home = -w.home

func _group(i: int, p: Vector3, yaw: float, u: float) -> void:
	var out := Vector3(-sin(yaw), 0.0, -cos(yaw)); var n := 1 if u < 0.45 else 2 if u < 0.78 else 3 if u < 0.93 else 4; var room := _room[i] * 0.01 if i < _room.size() else 1.2; n = mini(n, 4 if room > 0.80 else 3 if room > 0.68 else 2 if room > 0.56 else 1)
	if n == 1:
		var b := _body(); var list := ["wait", "phone", "look", "coffee", "crossed", "call", "phone", "photo"]; var c: String = list[_r.randi() % list.size()]
		if not crowd.has_clip(b.x, c): c = "wait"
		var one := {"key": i, "p": p + out * _r.randf_range(0.0, minf(0.5, room)), "yaw": yaw + _r.randf_range(-0.9, 0.9), "body": b.x, "col": b.y, "clip": c, "phase": _r.randf() * 15.0, "sit": false, "umb": _r.randf() < 0.6, "bag": 0 if _r.randf() < 0.7 else 2 if crowd.bodies[b.x].female else 1}
		if _r.randf() < _dogs * 1.5 and room > 1.3: one.clip = "wait"; one.dog = _dog()
		still.append(one); return
	var mid := p; var rad := minf((0.40 + 0.11 * n) * _r.randf_range(0.92, 1.15), room / 1.12); var a0 := _r.randf() * TAU; var talk := ["chat", "chat", "laugh", "crossed", "look", "chat"]
	for k in n:
		var a := a0 + TAU * k / n + _r.randf_range(-0.3, 0.3); var b := _kid() if k > 0 and k == n - 1 and _r.randf() < _kids * 1.5 else _body(); var c: String = "chat" if k == 0 else talk[_r.randi() % talk.size()]
		if not crowd.has_clip(b.x, c): c = "wait"
		still.append({"key": i, "p": mid + Vector3(sin(a), 0.0, cos(a)) * rad * _r.randf_range(0.9, 1.12), "yaw": a + _r.randf_range(-0.22, 0.22), "body": b.x, "col": b.y, "clip": c, "phase": _r.randf() * 15.0, "sit": false, "umb": _r.randf() < 0.6, "bag": 2 if crowd.bodies[b.x].female and crowd.bodies[b.x].kind == "adult" and _r.randf() < 0.35 else 0})

## The director's groups on the crossings. Nobody trails more than 0.9 m behind the group: it clears the road only a second before the cars go. Everybody has his own line across, clear of posts, and steps up and down the kerbs.
func _crossings(list: Array, o: Vector3, eye: Vector3, wet: bool) -> void:
	var now := {}
	for g: Dictionary in list:
		var at := Vector3(g.at.x, g.get("y", g.at.y) if g.at is Vector3 else g.get("y", 0.0), g.at.z if g.at is Vector3 else g.at.y); var d := Vector3(g.dir.x, 0.0, g.dir.z if g.dir is Vector3 else g.dir.y).normalized(); var yaw := atan2(-d.x, -d.z); var side := Vector3(-d.z, 0.0, d.x); var was: Array = _cross.get(g.seed, [])
		if was.is_empty():
			was = [0.0 if g.walking else 1.0, []]
			for k in int(g.count): var h := hash([g.seed, k]); was[1].append(_lane(at - d * (((h >> 16) % 100) * 0.009), d, side, ((h >> 8) % 100) * 0.028 - 1.4, was[1], float(g.get("far", 12.0)) + ((h >> 16) % 100) * 0.009))
		was[0] = move_toward(float(was[0]), 0.0 if g.walking else 1.0, _step / 0.45); var stand: float = was[0]; now[g.seed] = was      # from standing to walking within half a second
		for k in mini(int(g.count), was[1].size()):
			var me: Vector2 = was[1][k]
			if is_nan(me.x): continue
			var h := hash([g.seed, k]); var b: int = crowd.walkers[h % crowd.walkers.size()]; var p := at + side * me.x - d * (((h >> 16) % 100) * 0.009); var y := foot(p)
			if is_finite(y): me.y = y - at.y if is_inf(me.y) else move_toward(me.y, y - at.y, _step * 1.2); was[1][k] = me
			p.y += me.y if is_finite(me.y) else 0.0; p -= o; var umb := wet and (h >> 5) % 10 < 6; var c := (h >> 11) % int(crowd.info.colours); var ph := float((h >> 20) % 7)
			var go := crowd.row(b, "walk_umbrella" if umb and crowd.has_clip(b, "walk_umbrella") else "walk_walk", at.dot(d) + ph, c); var rest := crowd.row(b, "umbrella" if umb and crowd.has_clip(b, "umbrella") else "wait", _t + ph)
			crowd.add(b, c, p, yaw, go if stand < 1.0 else rest, rest, stand if stand < 1.0 else 0.0, p.distance_to(eye), umb, 1000000000 + h % 1000000000)
	_cross = now
## Metres to the side for one of a group, the nearest to his wish that is free from here to the far kerb (x; NAN: none) and the height still unknown (y).
func _lane(p: Vector3, d: Vector3, side: Vector3, wish: float, taken: Array, far: float) -> Vector2:
	for k: int in [0, 1, -1, 2, -2, 3, -3, 4, -4, 5, -5]:
		var x := wish + k * 0.32; var free := absf(x) < 2.2 and not taken.any(func(q: Vector2) -> bool: return absf(q.x - x) < 0.25)
		if free:
			for j in int(far * 4.0) + 2: if is_nan(foot(p + side * x + d * minf(j * 0.25, far))): free = false; break
		if free: return Vector2(x, INF)
	return Vector2(NAN, INF)
