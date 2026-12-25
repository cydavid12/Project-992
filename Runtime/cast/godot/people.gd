class_name CastPeople extends Node3D
## The people of a place: walkers on the pavements, couples and groups, standing and sitting people, crossings of the director. Built around the car, in front first.
const Busy = preload("res://director/busy.gd")
const NEAR := 135.0; const BEHIND := 55.0; const CELL := 48.0; const MOST := 230
const HOURS := [.35, .25, .16, .08, .06, .10, .25, .45, .65, .80, .90, .95, 1.0, 1.0, .95, .95, 1.0, 1.0, 1.0, 1.0, .95, .85, .70, .50]
var crowd := CastCrowd.new()
var density := 1.0                       # of the preset and the place
var season := ""
var _p := PackedVector3Array()           # all walk points
var _from := PackedInt32Array(); var _len := PackedInt32Array(); var _busy := PackedFloat32Array()
var _cells := {}                         # Vector2i -> [walk index, first point] every 8 points
var _spots := {}; var _spot_p := PackedVector3Array(); var _spot_a := PackedFloat32Array()
var _seat_p := PackedVector3Array(); var _seat_yaw := PackedFloat32Array()
var walkers: Array = []
var still: Array = []
var _roll := {}                      # this street's crowd(), empty when street life is off
var _r := RandomNumberGenerator.new()
var _t := 0.0; var _ask := 0.0; var _fresh := true; var _last := Vector3.ZERO

func _init() -> void: add_child(crowd)

func open(world_dir: String, seed_: int) -> bool:
	_r.seed = seed_ ^ 0x5eed; walkers = []; still = []; _cells = {}; _spots = {}; _from = []; _len = []; _busy = []; _fresh = true
	var d := CastStore.read(world_dir.path_join("cast.p9ca"))
	if d.is_empty(): _p = []; return false
	_p = CastStore.vec3(d.walk_p); _spot_p = CastStore.vec3(d.spot_p); _spot_a = d.spot_a; _seat_p = CastStore.vec3(d.seat_p); _seat_yaw = d.seat_yaw
	var shop := {}
	for i in _spot_p.size():
		var c := _cell(_spot_p[i]); _spots.get_or_add(c, []).append(i); var s: Vector2 = shop.get(c, Vector2.ZERO); shop[c] = s + Vector2(_spot_a[i * 3 + 1], 1.0)
	var at := 0
	for n: int in d.walk_n:
		_from.append(at); _len.append(n); var c := _cell(_p[at + n / 2]); var s: Vector2 = shop.get(c, Vector2.ZERO); _busy.append(0.35 + 0.65 * minf(1.0, 2.0 * s.x / maxf(s.y, 1.0)) if s.y > 2.0 else 0.16)
		for k in range(0, n, 8): _cells.get_or_add(_cell(_p[at + k]), []).append(Vector2i(_len.size() - 1, k))
		at += n
	return true

static func _cell(p: Vector3) -> Vector2i: return Vector2i(floori(p.x / CELL), floori(p.z / CELL))

static func season_for(temperature: float) -> String: return "summer" if temperature > 19.0 else "winter" if temperature < 6.0 else "autumn"

func dress(temperature: float) -> void:
	var s := season_for(temperature)
	if s != season and (season == "" or walkers.is_empty() or _fresh):
		if crowd.load_season(s): season = s; walkers = []; still = []; _fresh = true

func _body() -> Vector2i: return Vector2i(crowd.walkers[_r.randi() % crowd.walkers.size()], _r.randi() % int(crowd.info.colours))

## ctx: x, z of the car, fwd (Vector2), origin, eye (camera, relative to origin), hour, rain, cut, crossings
func step(delta: float, ctx: Dictionary) -> void:
	if crowd.info.is_empty() or _p.is_empty(): return
	_t += delta; _ask -= delta; var car := Vector3(ctx.x, 0.0, ctx.z); var o := Vector3(ctx.origin[0], ctx.origin[1], ctx.origin[2])
	if ctx.get("cut", false) or car.distance_to(_last) > 60.0: _fresh = true; walkers = []; still = []
	_last = car
	if _ask <= 0.0 or _fresh: _ask = 0.5; _fill(car, ctx.fwd, ctx, _fresh); _fresh = false
	var eye: Vector3 = ctx.eye; var wet: bool = ctx.rain > 0.12
	if not _out.is_empty():
		if Vector2(_out[0].x - car.x, _out[0].z - car.z).length() > 200.0: _out = []
		for w: Dictionary in walkers: if _blocked(w.p + (Vector3(_p[_from[w.walk] + 1].x - _p[_from[w.walk]].x, 0, _p[_from[w.walk] + 1].z - _p[_from[w.walk]].z)).normalized() * w.dir * 2.0): w.dir = -w.dir      # they turn round before it
	for w: Dictionary in walkers: _walk(w, delta, o, eye, wet)
	for s: Dictionary in still:
		var p: Vector3 = s.p - o; var clip: String = "umbrella" if wet and s.umb and not s.sit else s.clip; crowd.add(s.body, s.col, p, s.yaw, crowd.row(s.body, clip, _t + s.phase), 0.0, 0.0, p.distance_to(eye), clip == "umbrella")
	_crossings(ctx.get("crossings", []), o, eye, wet)
	crowd.flush()

## Nobody stands or walks where a crash is about to play: on that side of the way, r metres along it, until we have passed.
var _out: Array = []
func keep_out(p: Vector3, r: float, d: Vector3, side: float) -> void:
	_out = [p, r, d, signf(side)]; walkers = walkers.filter(func(w: Dictionary) -> bool: return not _blocked(w.p)); still = still.filter(func(s: Dictionary) -> bool: return not _blocked(s.p))
func _blocked(p: Vector3) -> bool:
	if _out.is_empty(): return false
	var v := p - (_out[0] as Vector3); var d: Vector3 = _out[2]; var across: float = (v.x * -d.z + v.z * d.x) * _out[3]
	return absf(v.x * d.x + v.z * d.z) < _out[1] and across > -2.5 and across < 9.0

func _fill(car: Vector3, fwd: Vector2, ctx: Dictionary, everywhere: bool) -> void:
	var keep := func(p: Vector3) -> bool:
		var d := Vector2(p.x - car.x, p.z - car.z); return d.length() < NEAR + 12.0 and d.dot(fwd) > -BEHIND
	walkers = walkers.filter(func(w: Dictionary) -> bool: return keep.call(w.p)); still = still.filter(func(s: Dictionary) -> bool: return keep.call(s.p))
	var hour: float = ctx.hour
	_roll = {}
	var boost := 1.0
	var wet_m := 0.45 if ctx.rain > 0.12 else 1.0
	if Busy.life:
		_roll = Busy.crowd(String(ctx.get("klass", "other")), hour, float(ctx.rain))
		boost = clampf(float(_roll.walkers) / 4.5, 0.45, 1.45)
		wet_m = 1.0                    # crowd() already thins rain; ped_rate has the other cut
	var busy := lerpf(HOURS[int(hour) % 24], HOURS[(int(hour) + 1) % 24], fposmod(hour, 1.0)) * density * wet_m; var have := {}; var c0 := _cell(car); var reach := ceili(NEAR / CELL)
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
				if _r.randf() < 0.62 * busy * _busy[q.x] * boost: _spawn(q.x, q.y * 2.0 + _r.randf() * 14.0)
			for i: int in _spots.get(c, []):
				if held.has(i): continue
				var p := _spot_p[i]; var d := Vector2(p.x - car.x, p.z - car.z); var u := _spot_a[i * 3 + 2]; var shop := _spot_a[i * 3 + 1]; var far := d.length()
				if u > (0.17 if shop > 0.0 else 0.035) * busy or far > NEAR or d.dot(fwd) < -BEHIND + 8.0 or not everywhere and far < NEAR - 22.0: continue
				if not _blocked(p): _group(i, p, _spot_a[i * 3], fposmod(u * 7919.0, 1.0))
	var seat_p := 0.55
	if Busy.life:
		var seated := float(_roll.get("seated", 0.0))
		seat_p = 0.15 if seated < 0.2 else clampf(seated / 3.2, 0.35, 0.92)
	for i in _seat_p.size():
		var p := _seat_p[i]; var d := Vector2(p.x - car.x, p.z - car.z)
		if held.has(-1 - i) or d.length() > NEAR or d.dot(fwd) < -BEHIND + 8.0 or not everywhere and d.length() < NEAR - 22.0 or ctx.rain > 0.12: continue
		var u := fposmod(sin(float(i) * 12.9898) * 43758.5453, 1.0)
		if u > seat_p * busy: held[-1 - i] = true; continue
		var two := fposmod(u * 97.0, 1.0) < 0.45; var side := Vector3(cos(_seat_yaw[i]), 0.0, -sin(_seat_yaw[i])); var clips := ["sit_sit", "sit_phone", "sit_chat"]
		for k in (2 if two else 1): var b := _body(); still.append({"key": -1 - i, "p": p + side * ((0.38 if k == 0 else -0.38) if two else 0.15), "yaw": _seat_yaw[i], "body": b.x, "col": b.y, "clip": clips[2] if two else clips[_r.randi() % 2], "phase": _r.randf() * 15.0, "sit": true, "umb": false})
		var wk := -100000 - i
		if Busy.life and not held.has(wk) and float(_roll.get("waiters", 0.0)) > 0.4 and fposmod(u * 13.0, 1.0) < float(_roll.waiters):
			held[wk] = true; var wb := _body(); var wc := "coffee" if crowd.has_clip(wb.x, "coffee") else "wait"
			still.append({"key": wk, "p": p - side * 0.9, "yaw": _seat_yaw[i] + PI, "body": wb.x, "col": wb.y, "clip": wc, "phase": _r.randf() * 15.0, "sit": false, "umb": false})

func _spawn(walk: int, s: float) -> void:
	var n := 1; var u := _r.randf()
	var town := Busy.life and float(_roll.get("groups", 0.0)) > 1.2
	if town:
		if u < 0.42: n = 2
		elif u < 0.55: n = 3
	elif u < 0.34: n = 2
	elif u < 0.40: n = 3
	var dir := 1.0 if _r.randf() < 0.5 else -1.0; var pace := 0.0; var umb := _r.randf() < 0.6; s = clampf(s, 0.5, (_len[walk] - 1) * 2.0 - 0.5); var mid := _r.randf_range(-0.2, 0.2)
	var dog := Busy.life and _r.randf() < clampf(float(_roll.get("dogs", 0.0)) / 6.0, 0.0, 0.4)
	for k in n:
		var b := _body(); var clips: Dictionary = crowd.bodies[b.x].clips; var c: String = "walk_talk" if n > 1 else ["walk_walk", "walk_walk", "walk_walk", "walk_phone", "walk_strap", "walk_coffee", "walk_pockets"][_r.randi() % 7]
		if n == 1 and float(_roll.get("beach", 0.0)) > 0.5 and _r.randf() < 0.6: c = "walk_strap"   # a bag, the clip the crowd already has
		if not clips.has(c): c = "walk_walk"
		if pace == 0.0: pace = float(clips[c].speed) * _r.randf_range(0.92, 1.08)
		var w := {"walk": walk, "s": s, "dir": dir, "v": pace, "side": mid + (k - (n - 1) * 0.5) * 0.66, "body": b.x, "col": b.y, "clip": c, "dist": _r.randf() * 2.0, "yaw": 0.0, "p": Vector3.ZERO, "umb": umb, "new": true, "dog": dog and k == 0}
		_where(w)
		if not _blocked(w.p): walkers.append(w)

func _where(w: Dictionary) -> Vector3:
	var f: float = w.s * 0.5; var last: int = _len[w.walk] - 1; var i := clampi(int(f), 0, last - 1); var a := _p[_from[w.walk] + i]; var b := _p[_from[w.walk] + i + 1]; var d: Vector3 = (b - a) * float(w.dir); var h := Vector3(d.x, 0.0, d.z).normalized()
	w.p = a.lerp(b, clampf(f - i, 0.0, 1.0)) + Vector3(-h.z, 0.0, h.x) * w.side; return h

func _walk(w: Dictionary, delta: float, o: Vector3, eye: Vector3, wet: bool) -> void:
	w.s += w.dir * w.v * delta; var end: float = (_len[w.walk] - 1) * 2.0
	if w.s < 0.0 or w.s > end: _turn(w, end)
	var h := _where(w); var yaw := atan2(-h.x, -h.z); w.yaw = yaw if w.new else lerp_angle(w.yaw, yaw, 1.0 - exp(-delta * 4.0)); w.dist += w.v * delta
	if w.new: w.new = false; w.gap = Vector3.ZERO
	w.gap *= exp(-delta * 1.6); var p: Vector3 = w.p + w.gap - o; var umb: bool = wet and w.umb and crowd.has_clip(w.body, "walk_umbrella")
	crowd.add(w.body, w.col, p, w.yaw, crowd.row(w.body, "walk_umbrella" if umb else w.clip, w.dist), 0.0, 0.0, p.distance_to(eye), umb)

## At the end of a line: go on along the nearest other line, or turn round.
func _turn(w: Dictionary, end: float) -> void:
	w.s = clampf(w.s, 0.0, end); var at: Vector3 = w.p + w.gap; var best := -1; var best_d := 6.0; var best_k := 0
	for q: Vector2i in _cells.get(_cell(at), []):
		if q.x == w.walk: continue
		for k in range(0, _len[q.x], maxi(1, _len[q.x] - 1)):                    # its two ends
			var d := at.distance_to(_p[_from[q.x] + k])
			if d < best_d: best_d = d; best = q.x; best_k = k
	if best < 0: w.dir = -w.dir
	else: w.walk = best; w.s = best_k * 2.0; w.dir = 1.0 if best_k == 0 else -1.0
	_where(w); w.gap = at - w.p

func _group(i: int, p: Vector3, yaw: float, u: float) -> void:
	var out := Vector3(-sin(yaw), 0.0, -cos(yaw)); var n := 1 if u < 0.45 else 2 if u < 0.78 else 3 if u < 0.93 else 4
	if n == 1:
		var b := _body(); var list := ["wait", "phone", "look", "coffee", "crossed", "pockets", "hips"]; var c: String = list[_r.randi() % list.size()]
		if not crowd.has_clip(b.x, c): c = "wait"
		still.append({"key": i, "p": p, "yaw": yaw + _r.randf_range(-0.5, 0.5), "body": b.x, "col": b.y, "clip": c, "phase": _r.randf() * 15.0, "sit": false, "umb": _r.randf() < 0.6}); return
	var mid := p + out * 0.35; var rad := 0.42 + 0.12 * n; var a0 := _r.randf() * TAU
	for k in n: var a := a0 + TAU * k / n + _r.randf_range(-0.25, 0.25); var b := _body(); still.append({"key": i, "p": mid + Vector3(sin(a), 0.0, cos(a)) * rad, "yaw": a, "body": b.x, "col": b.y, "clip": "chat", "phase": _r.randf() * 15.0, "sit": false, "umb": _r.randf() < 0.6})

## The director's groups on the crossings. Nobody trails more than 0.9 m behind the group: it clears the road only a second before the cars go.
func _crossings(list: Array, o: Vector3, eye: Vector3, wet: bool) -> void:
	for g: Dictionary in list:
		var at := Vector3(g.at.x, g.get("y", g.at.y) if g.at is Vector3 else g.get("y", 0.0), g.at.z if g.at is Vector3 else g.at.y); var d := Vector3(g.dir.x, 0.0, g.dir.z if g.dir is Vector3 else g.dir.y).normalized(); var yaw := atan2(-d.x, -d.z); var side := Vector3(-d.z, 0.0, d.x)
		for k in int(g.count):
			var h := hash([g.seed, k]); var b: int = crowd.walkers[h % crowd.walkers.size()]; var p := at + side * (((h >> 8) % 100) * 0.028 - 1.4) - d * (((h >> 16) % 100) * 0.009) - o; var umb := wet and (h >> 5) % 10 < 6; var clip := ("walk_umbrella" if umb and crowd.has_clip(b, "walk_umbrella") else "walk_walk") if g.walking else ("umbrella" if umb and crowd.has_clip(b, "umbrella") else "wait")
			crowd.add(b, (h >> 11) % int(crowd.info.colours), p, yaw, crowd.row(b, clip, (at.dot(d) if g.walking else _t) + (h >> 20) % 7), 0.0, 0.0, p.distance_to(eye), umb and "umbrella" in clip)
