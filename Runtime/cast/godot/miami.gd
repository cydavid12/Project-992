extends Node3D
## Small life of Miami in true shapes (life_mesh.gd, three draws, no texture, under 12,000 triangles). Everything has its own place and course in the world and the Porsche drives past it: nothing travels along with the camera.
## A lap is dealt like cards: lap() scatters moments along the 29.8 km with uneven gaps, another hand each lap; fits() says at which hour and in which weather a moment happens.
## Boats, dolphins and wakes sit on the computed waves when the ocean is there. Off: ON = false (everything else of the cast stays).
## Bicycles, walkers, joggers' places and the pavements belong to life.gd and people.gd (scanned poses); lightning belongs to the sky.
const ON := true
const LAP := 29825.0
const Fleet = preload("res://cast/life_fleet.gd")
## kind: [places in the fleet, model numbers start here, which draw]
const CREW := [["gull", 10, "air"], ["pelican", 5, "air"], ["frigate", 2, "air"], ["dolphin", 3, "air"], ["speedboat", 2, "air"], ["sail", 1, "air"], ["yacht", 1, "air"], ["taxi", 1, "air"], ["ski", 1, "air"], ["cruise", 2, "air"], ["airliner", 1, "air"], ["banner", 1, "air"], ["heli", 1, "air"], ["kite", 2, "air"],
	["pigeon", 8, "street"], ["scooter", 1, "street"], ["officer", 1, "street"], ["busker", 1, "street"], ["litter", 14, "street"], ["splash", 3, "air"], ["steam", 2, "air"], ["moths", 3, "air"]]
const OCEAN_DRIVE := [[0.0, 1240.0], [29730.0, 29825.0]]
const BAY := [[3600.0, 7900.0], [20900.0, 25350.0]]                                  # both causeways
const TOWN := [[0.0, 3400.0], [8900.0, 20300.0], [25500.0, 29825.0]]
const DOWNTOWN := [[8900.0, 14200.0]]
## Moments: metres between two of a kind on average, where, how far ahead it begins, how many at once (least, most).
const DEAL := {
	"gulls": {"kind": "gull", "every": 620.0, "in": [[0.0, 1240.0], [2300.0, 7900.0], [20900.0, 26600.0], [29730.0, 29825.0]], "lead": 270.0, "n": [2, 7]},
	"pelicans": {"kind": "pelican", "every": 2300.0, "in": [[2300.0, 7900.0], [20900.0, 25350.0]], "lead": 300.0, "n": [2, 5]},
	"frigate": {"kind": "frigate", "every": 5200.0, "in": [[0.0, 7900.0], [20900.0, 26600.0]], "lead": 900.0, "n": [1, 2]},
	"dolphins": {"kind": "dolphin", "every": 9500.0, "in": BAY, "lead": 330.0, "n": [2, 3]},
	"speedboat": {"kind": "speedboat", "every": 1700.0, "in": BAY, "lead": 1000.0, "n": [1, 2]},
	"sail": {"kind": "sail", "every": 3400.0, "in": BAY, "lead": 1100.0, "n": [1, 1]},
	"yacht": {"kind": "yacht", "every": 3900.0, "in": BAY, "lead": 1200.0, "n": [1, 1]},
	"taxi": {"kind": "taxi", "every": 4300.0, "in": BAY, "lead": 1000.0, "n": [1, 1]},
	"ski": {"kind": "ski", "every": 3600.0, "in": BAY, "lead": 650.0, "n": [1, 1]},
	"airliner": {"kind": "airliner", "every": 4200.0, "in": [[3600.0, 9000.0], [16500.0, 26500.0]], "lead": 2300.0, "n": [1, 1]},
	"banner": {"kind": "banner", "every": 900.0, "in": OCEAN_DRIVE, "lead": 900.0, "n": [1, 1]},
	"heli": {"kind": "heli", "every": 6200.0, "in": [[2300.0, 14000.0], [20000.0, 27000.0]], "lead": 1000.0, "n": [1, 1]},
	"kites": {"kind": "kite", "every": 700.0, "in": OCEAN_DRIVE, "lead": 330.0, "n": [1, 2]},
	"pigeons": {"kind": "pigeon", "every": 900.0, "in": TOWN, "lead": 85.0, "n": [4, 8]},
	"scooter": {"kind": "scooter", "every": 1300.0, "in": TOWN, "lead": 0.0, "n": [1, 1]},
	"police": {"kind": "officer", "every": 11000.0, "in": [[3900.0, 7300.0], [21600.0, 24800.0]], "lead": 260.0, "n": [1, 1]},
	"busker": {"kind": "busker", "every": 1500.0, "in": [[80.0, 1240.0]], "lead": 170.0, "n": [1, 1]},
	"steam": {"kind": "steam", "every": 1100.0, "in": DOWNTOWN, "lead": 120.0, "n": [1, 1]}}
const SHIPS := [5270.0, 5990.0]        # two berths of the port across the channel south of the MacArthur Causeway
const BERTH := -285.0                  # metres to the left of our way

## One lap's moments in order: [{id, m, r: four numbers 0..1, n}]. m: metre of the way where it happens.
static func lap(seed_: int) -> Array:
	var out := []
	for id: String in DEAL:
		var d: Dictionary = DEAL[id]; var h := RandomNumberGenerator.new(); h.seed = hash([seed_, id]); var m := h.randf() * float(d.every)
		while m < LAP:
			for b: Array in d.in:
				if m >= b[0] and m <= b[1]: out.append({"id": id, "m": m, "r": Vector4(h.randf(), h.randf(), h.randf(), h.randf()), "n": h.randi_range(d.n[0], d.n[1])})
			m += float(d.every) * (0.22 - 0.78 * log(maxf(h.randf(), 0.02)))          # most gaps short, some long, never the same
	out.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return a.m < b.m); return out

## Does it happen at this hour, in this rain (0 dry .. 1 downpour), in this wind (m/s), in this weather?
static func fits(id: String, hour: float, rain: float, state: String, wind: float) -> bool:
	var storm := state == "storm" or state == "heavy-rain"; var day := hour >= 6.8 and hour < 19.0; var fog := state == "mist" or state == "fog"
	match id:
		"gulls": return hour >= 6.3 and hour < 19.6 and rain < 0.6 and not storm
		"pelicans": return hour >= 6.5 and hour < 19.3 and rain < 0.6 and not storm
		"frigate": return hour >= 9.0 and hour < 18.0 and rain < 0.2 and not storm and not fog
		"dolphins": return day and rain < 0.5 and not storm and wind < 10.0
		"speedboat": return hour >= 7.5 and hour < 19.8 and rain < 0.4 and not storm and wind < 12.0
		"sail": return hour >= 9.0 and hour < 18.8 and rain < 0.3 and not storm and wind > 1.5 and wind < 12.0
		"yacht": return hour >= 8.0 and hour < 23.0 and rain < 0.6 and not storm
		"taxi": return hour >= 9.5 and hour < 21.0 and rain < 0.7 and not storm
		"ski": return hour >= 10.0 and hour < 18.0 and rain < 0.1 and not storm and wind < 9.0
		"airliner": return hour >= 6.0 or hour < 0.8
		"banner": return hour >= 11.0 and hour < 17.5 and rain < 0.05 and not storm and not fog and wind < 9.0
		"heli": return hour >= 8.0 and hour < 22.0 and rain < 0.4 and not storm and not fog
		"kites": return hour >= 10.5 and hour < 18.5 and rain < 0.05 and not storm and wind > 2.5 and wind < 12.0
		"pigeons": return hour >= 6.8 and hour < 18.8 and rain < 0.4 and not storm
		"scooter": return hour >= 8.5 and hour < 23.5 and rain < 0.12 and not storm
		"police": return rain < 0.7 and not storm
		"busker": return hour >= 17.0 and hour < 23.6 and rain < 0.05 and not storm
		"steam": return (hour >= 20.5 or hour < 7.5) and rain < 0.6
	return false

static func crew() -> Array:
	var out := []
	for c: Array in CREW: for k in int(c[1]): out.append([c[0], k + (1 if c[0] == "scooter" else 0), c[2]])
	return out

static func triangles() -> int:
	var f := Fleet.new(crew()); var n: int = f.total(); f.free(); return n

# ---------------------------------------------------------------- running
var fleet: Fleet
var acts: Array = []                    # what is going on: {id, slots, t, ...}
var boats: Array = []                   # for the ocean: their waves
var _free := {}; var _hand: Array = []; var _next := 0; var _lap := 0; var _day := 0; var _was := -1.0; var _t := 0.0; var _ev: Object; var _c := {}; var _old := {}
var _lamps: Array = []; var _look_at := 0; var _litter: Array = []; var _gust := 0.0; var _rng := RandomNumberGenerator.new()

func _ready() -> void: _rng.seed = 5

func clear() -> void:
	for a: Dictionary in acts: _strike(a)
	acts = []; _litter = []; _lamps = []; _hand = []; _was = -1.0; _old = {}; boats = []
	if fleet != null: fleet.queue_free(); fleet = null

func _hire(kind: String, n: int) -> Array:
	var f: Array = _free.get(kind, []); var got := []
	while got.size() < n and not f.is_empty(): got.append(f.pop_front())
	return got

func _strike(a: Dictionary) -> void:
	for i: int in a.slots: fleet.drop(i); _old.erase(i); _free[fleet_kind[i]].push_back(i)
	for n: Node in a.get("nodes", []): n.queue_free()
	if a.has("splash"): _strike({"slots": a.splash})
var fleet_kind := []

## c: the cast's context; ev: CastEvents or null (then a straight road is assumed); amount 0.3 .. 1.15 thins it out on battery
func step(delta: float, c: Dictionary, ev: Object, amount: float) -> void:
	if not ON: return
	_c = c; _ev = ev; _t += delta
	if fleet == null:
		fleet = Fleet.new(crew()); add_child(fleet); _free = {}; fleet_kind = []
		for q: Array in crew(): _free.get_or_add(q[0], []).append(fleet_kind.size()); fleet_kind.append(q[0])
	var m: float = c.get("km", -1.0) if ev == null else float(ev.at_m)
	if c.get("cut", false): for a: Dictionary in acts: _strike(a)
	if c.get("cut", false): acts = []; _was = -1.0
	if m >= 0.0: _deal(m, amount)
	var keep := []; boats = []
	for a: Dictionary in acts:
		a.t += delta
		if call("_run_" + a.id, a, delta): keep.append(a)
		else: _strike(a)
	acts = keep
	if m >= 0.0: _wind_play(delta, amount)
	_moths(delta)
	fleet.flush(_old.keys())
	var sea: Variant = c.get("ocean")
	if sea is Object and "boats" in sea: sea.boats = boats

func _deal(m: float, amount: float) -> void:
	var day := int(float(_c.get("now", 0.0)) / 86400.0)
	if _hand.is_empty() or m < _was - 15000.0: _lap += 1; _day = day; _hand = lap(hash([day, _lap, _c.get("seed", 0)])); _next = 0
	if _was < 0.0 or m < _was - 200.0 or m > _was + 1500.0: _next = 0
	var first := _was < 0.0; _was = m
	for e: Dictionary in _hand:
		if e.has("done"): continue
		var ahead: float = e.m - m; var lead := float(DEAL[e.id].lead)
		if ahead > lead: if ahead > 3000.0: break
		if ahead > lead: continue
		e.done = true
		if ahead < lead * (0.2 if first else 0.72) or e.r.w > clampf(amount * 1.15, 0.0, 1.0): continue        # nothing begins in the middle of the picture, except in the first one
		if not fits(e.id, _c.hour, _c.rain, _c.get("state", ""), _blow().length()): continue
		_start(e, ahead)
	for k in SHIPS.size():
		var id := "ship%d" % k; var near: float = SHIPS[k] - m
		if near < 2600.0 and near > -200.0 and not acts.any(func(a: Dictionary) -> bool: return a.get("tag", "") == id): var s := _hire("cruise", 1); if not s.is_empty(): var q := _way_at(SHIPS[k], BERTH); acts.append({"id": "ship", "tag": id, "slots": s, "t": 0.0, "p": q[0], "yaw": atan2(-q[1].x, -q[1].z), "m": SHIPS[k], "k": k})

func _start(e: Dictionary, ahead: float) -> void:
	var a := {"id": e.id, "t": 0.0, "r": e.r, "ahead": ahead, "m": e.m, "slots": _hire(DEAL[e.id].kind, e.n)}
	if a.slots.is_empty(): return
	var q := _way_at(e.m, 0.0); a.o = q[0]; a.d = q[1]; a.x = Vector3(-q[1].z, 0, q[1].x)
	if not call("_open_" + String(e.id), a): _strike(a); return
	acts.append(a)

# ---------------------------------------------------------------- where things are
func _blow() -> Vector2: return _c.get("wind", Vector2(3, 1))
func _night() -> float: return float(_c.get("night", 1.0 if _c.hour >= 19.5 or _c.hour < 6.3 else 0.0))
func _here() -> Vector3: return Vector3(_c.get("x", 0.0), _c.get("y", 0.0), _c.get("z", 0.0))
func _fwd() -> Vector3: var f: Vector2 = _c.get("fwd", Vector2(0, -1)); return Vector3(f.x, 0, f.y)
func _rel(p: Vector3) -> Vector3: var o: Variant = _c.get("origin"); return p if o == null else Vector3(p.x - o[0], p.y - o[1], p.z - o[2])
func _along(p: Vector3) -> float: return (p - _here()).dot(_fwd())
func _far(p: Vector3) -> float: var v := p - _here(); return Vector2(v.x, v.z).length()
func _level() -> float: return float(_c.get("sea", 0.0))
func _wet(p: Vector3) -> bool: return true if _ev == null or not "_water" in _ev or _ev._water.is_empty() else _ev.wet(p)
## Point of the set way at metre m, `side` metres to the right of it, and its direction there
func _way_at(m: float, side: float) -> Array:
	if _ev != null and "_line" in _ev and _ev._line.size() > 4:
		var n: int = _ev._line.size(); var i := posmod(int(m / 5.0), n); var a: Vector2 = _ev._line[i]; var b: Vector2 = _ev._line[(i + 1) % n]; var g: Vector2 = _ev._line[posmod(i - 3, n)]; var h: Vector2 = _ev._line[(i + 4) % n]; var d := (h - g).normalized(); var p := a.lerp(b, fposmod(m / 5.0, 1.0))
		return [Vector3(p.x - d.y * side, _ev._height[i], p.y + d.x * side), Vector3(d.x, 0, d.y)]
	var f := _fwd(); return [_here() + f * (m - _was) + Vector3(-f.z, 0, f.x) * side, f]
## Still in the picture, or about to come into it?
func _seen(p: Vector3, reach: float, behind := 12.0) -> bool:
	var u := _along(p); return u > -behind and _far(p) < reach

func _put(i: int, p: Vector3, b: Basis, moving := Vector4.ZERO, look := Vector4.ZERO) -> void: fleet.put(i, Transform3D(b, _rel(p)), moving, look, not _old.has(i)); _old[i] = true
static func _face(d: Vector3, bank := 0.0, up := Vector3.UP) -> Basis:       # nose along d, leaning
	var z := -d.normalized(); var x := up.cross(z).normalized(); var b := Basis(x, z.cross(x), z); return b * Basis(Vector3.BACK, bank)
static func _h(i: int, k: int) -> float: return float(hash([i, k]) & 0xffff) / 65536.0
static func _grow(t: float, s: float) -> float: return smoothstep(0.0, s, t) * 0.999 + 0.001

# ---------------------------------------------------------------- birds
## Wing beat: angles of shoulder and wrist. on: 0 glide .. 1 full beat
static func _beat(phase: float, on: float, wide: float) -> Vector4:
	var s := sin(phase); return Vector4(lerpf(0.10, 0.10 + s * wide, on), lerpf(-0.16, -0.10 + sin(phase - 1.15) * wide * 0.75, on), 0.0, on * maxf(cos(phase - 0.3), 0.0) * 0.35)
static func _spells(t: float, i: int, beat: float, rest: float) -> float:      # how much it beats its wings now: some strokes, then a long glide
	var len_ := (beat + rest) * (0.7 + 0.6 * _h(i, 3)); var u := fposmod(t + _h(i, 4) * len_, len_); return smoothstep(0.0, 0.4, u) * smoothstep(beat + 0.5, beat, u)

func _open_gulls(a: Dictionary) -> bool:
	a.side = (1.0 if a.r.x < 0.62 else -1.0) * lerpf(15.0, 34.0, a.r.y); a.high = lerpf(9.5, 17.0, a.r.z); a.go = lerpf(-3.5, 4.5, a.r.y); a.c = a.o + a.x * a.side; return true
func _run_gulls(a: Dictionary, _d: float) -> bool:
	var seen := false
	for k in a.slots.size():
		var h := int(a.m) * 7 + k; var big := lerpf(8.0, 17.0, _h(h, 0)); var w := (8.6 / big) * (1.0 if _h(h, 1) < 0.5 else -1.0); var q := Vector3.ZERO; var v := Vector3.ZERO; var off := Vector3((_h(h, 2) - 0.5) * 20.0, (_h(h, 5) - 0.3) * 7.0, (_h(h, 6) - 0.5) * 60.0)
		var way := func(t: float) -> Vector3: var u: float = t * w + _h(h, 7) * TAU; return a.c + a.d * (a.go * t + off.z + sin(u) * big * 1.35 + sin(u * 0.37 + k) * 9.0) + a.x * (off.x + cos(u) * big) + Vector3(0, a.high + off.y + sin(t * 0.43 + k * 2.0) * 1.3 + sin(u) * 0.8, 0)
		q = way.call(a.t); v = (way.call(a.t + 0.08) - way.call(a.t - 0.08)) / 0.16; var turn: Vector3 = way.call(a.t + 0.25) - 2.0 * q + way.call(a.t - 0.25); var bank := clampf(-turn.dot(v.normalized().cross(Vector3.UP)) / 0.0625 / 9.8, -0.9, 0.9); var on := _spells(a.t, h, 2.2, 3.6)
		_put(a.slots[k], q, _face(v, bank * 0.9).scaled(Vector3.ONE * _grow(a.t, 1.2) * lerpf(0.94, 1.08, _h(h, 8))), _beat(a.t * TAU * 3.0 + k * 1.7, on, 0.62)); if _seen(q, 420.0): seen = true
	return seen or a.t < 1.0

func _open_pelicans(a: Dictionary) -> bool:
	a.side = (1.0 if a.r.x < 0.65 else -1.0) * lerpf(17.0, 30.0, a.r.y); a.way = 1.0 if a.r.z < 0.45 else -1.0; a.high = lerpf(8.5, 12.0, a.r.w); a.c = a.o + a.x * a.side - a.d * a.way * (30.0 if a.way > 0.0 else 60.0); return true
func _run_pelicans(a: Dictionary, _d: float) -> bool:                           # in line astern; the leader's strokes run down the line
	var seen := false
	for k in a.slots.size():
		var lag: float = a.t - k * 0.36; var q: Vector3 = a.c + a.d * a.way * (10.5 * a.t - k * 3.6) + a.x * (sin(a.t * 0.21) * 3.0 + k * 0.8) + Vector3(0, a.high + sin(lag * 0.5) * 0.7 + sin(k * 2.1) * 0.2, 0); var u := fposmod(lag, 7.5); var on := smoothstep(0.0, 0.5, u) * smoothstep(3.0, 2.4, u)
		_put(a.slots[k], q, _face(a.d * a.way + Vector3(0, 0.07 * cos(lag * 0.5) * 0.5, 0) + a.x * 0.06 * cos(a.t * 0.21), 0.05 * sin(lag * 0.7)).scaled(Vector3.ONE * _grow(a.t, 1.2)), _beat(lag * TAU * 1.9, on, 0.50)); if _seen(q, 450.0): seen = true
	return seen or a.t < 1.0

func _open_frigate(a: Dictionary) -> bool: a.c = a.o + a.x * (a.r.x - 0.5) * 320.0; a.high = lerpf(62.0, 105.0, a.r.y); return true
func _run_frigate(a: Dictionary, _d: float) -> bool:
	var seen := false; var blow := _blow()
	for k in a.slots.size():
		var big := 34.0 + k * 17.0; var w := 9.5 / big; var u: float = a.t * w + k * 2.0 + a.r.z * TAU; var q: Vector3 = a.c + Vector3(blow.x, 0, blow.y) * a.t * 0.35 + Vector3(cos(u) * big + k * 40.0, a.high + k * 14.0 + sin(u) * 3.0 + a.t * 0.12, sin(u) * big)
		_put(a.slots[k], q, _face(Vector3(-sin(u), 0.0, cos(u)), -0.32).scaled(Vector3.ONE * _grow(a.t, 1.5)), Vector4(0.05 + sin(a.t * 0.9 + k) * 0.03, -0.10, 0, 0)); if _seen(q, 1400.0, 30.0): seen = true
	return seen

func _open_pigeons(a: Dictionary) -> bool:
	var best := Vector3.INF
	if _ev != null and "_walk" in _ev:
		var score := 1e9; var w: PackedVector3Array = _ev._walk
		for i in range(int(a.r.x * 5.0), w.size(), 5):
			var u := _along(w[i]); if u < 48.0 or u > 95.0: continue
			var s := absf((w[i] - _here()).dot(a.x)); if s < 5.0 or s > 16.0: continue
			var q := absf(u - 72.0) + absf(s - 8.0) * 3.0; if q < score: score = q; best = w[i]
	else: best = a.o + a.x * (8.0 if a.r.x > 0.5 else -8.0)
	if best == Vector3.INF: return false
	var out := signf((best - _here()).dot(a.x)); a.c = best - a.x * out * 1.1; a.out = out; a.up = -1.0; return true
func _run_pigeons(a: Dictionary, _d: float) -> bool:                             # pecking on the pavement until the car is near, then away along the street, never across the bonnet
	var close: float = _along(a.c)
	if a.up < 0.0 and close < 13.0 + 6.0 * a.r.y + float(_c.get("speed", 10.0)) * 0.9: a.up = a.t
	var seen := false
	for k in a.slots.size():
		var h := int(a.m) * 5 + k; var at_: Vector3 = a.c + a.d * (_h(h, 0) - 0.5) * 3.4 + a.x * (_h(h, 1) - 0.5) * 1.5; var go: float = a.t - a.up - _h(h, 2) * 0.55 if a.up >= 0.0 else -1.0; var turn := _h(h, 3) * TAU
		if go < 0.0:
			var peck := maxf(sin(a.t * (3.0 + _h(h, 4)) + k * 2.0), 0.0) * step_(sin(a.t * 0.7 + k * 1.3)); var walk := sin(a.t * 0.5 + k) * 0.35
			_put(a.slots[k], at_ + Vector3(cos(turn), 0, sin(turn)) * walk + Vector3(0, 0.105, 0), _face(Vector3(cos(turn), -0.9 * peck + 0.12, sin(turn)) * (1.0 if cos(a.t * 0.5 + k) > -0.2 else 1.0)).scaled(Vector3.ONE * _grow(a.t, 0.8)), Vector4(0, 0, 1, 0))
		else:
			var away: Vector3 = (a.d * (0.55 + 0.9 * _h(h, 5)) + a.x * a.out * (0.02 + 0.16 * _h(h, 6))); var s := 3.2 * go + 2.4 * go * go; s = minf(s, 9.5 * go); var up := 3.9 * go - 0.27 * go * go; var q: Vector3 = at_ + away * s + a.x * sin(go * 1.9 + k) * 0.4 + Vector3(0, 0.12 + minf(up, 13.0), 0); var v: Vector3 = away * (3.2 + 2.4 * go) + Vector3(0, maxf(3.9 - 0.54 * go, 0.2), 0)
			_put(a.slots[k], q, _face(v, sin(go * 1.9 + k) * 0.35), Vector4(0.25 + sin(go * TAU * 7.5 + k) * 1.05, sin(go * TAU * 7.5 + k - 0.9) * 0.55, maxf(0.0, 1.0 - go * 9.0), 0.15)); at_ = q
		if _seen(at_, 170.0, 4.0): seen = true
	return seen and (a.up < 0.0 or a.t - a.up < 11.0)
static func step_(x: float) -> float: return smoothstep(0.1, 0.4, x)

# ---------------------------------------------------------------- water
## Open water near our way at the metre of this moment, between a and b metres to one side; the course along which most water lies ahead for `run` metres. False: none.
func _berth(a: Dictionary, from: float, to: float, run: float, course: float) -> bool:
	for tries in 8:
		var s: float = (1.0 if (tries % 2 == 0) == (a.r.x < 0.7) else -1.0) * lerpf(from, to, fposmod(a.r.y + tries * 0.31, 1.0)); var p: Vector3 = a.o + a.x * s + a.d * (tries / 2) * 45.0; p.y = _level()
		if not _wet(p): continue
		for turn: float in [course, -course, course * 0.5, 0.0, PI, PI - course]:
			var d: Vector3 = (a.d as Vector3).rotated(Vector3.UP, turn * signf(s)); var ok := true; var u := 0.0
			while u <= run: if not _wet(p + d * u): ok = false; break
			else: u += 45.0
			if ok: a.p = p; a.go = d; return true
	return false

func _float(p: Vector3, yaw: float, length: float, beam: float, plane := 0.0) -> Array:       # height and lean of the sea under a hull
	var sea: Variant = _c.get("ocean"); if sea is Object and sea.has_method("float_pose") and _far(p) < 420.0: var f: Dictionary = sea.float_pose(p.x, p.z, yaw, length, beam); return [f.y, f.pitch * (1.0 - plane * 0.4), f.roll]
	var k := 0.035 * _blow().length() * 8.0 / maxf(length, 6.0); return [_level() + sin(_t * 1.3 + p.x * 0.1) * k * 0.35, sin(_t * 1.1 + p.z * 0.1) * k * 0.12, sin(_t * 0.9 + p.x * 0.07) * k * 0.14]

func _sail_on(a: Dictionary, k: int, delta: float, v: float, length: float, beam: float, draught: float, lean: Basis, lift: float, tint: float, mist: float, reach: float) -> bool:
	var d: Vector3 = a.go; a.p += d * v * delta; var p: Vector3 = a.p; var yaw := atan2(-d.x, -d.z); var f := _float(p, yaw, length, beam, clampf(v / 14.0, 0.0, 1.0)); var b := Basis(Vector3.UP, yaw) * Basis(Vector3.RIGHT, f[1]) * Basis(Vector3.BACK, f[2]) * lean; var g := _grow(a.t, 2.5)
	_put(a.slots[k], Vector3(p.x, f[0] + lift, p.z), b.scaled(Vector3(1, g, 1)), Vector4(0, a.t * 5.0, 0, mist), Vector4(tint, _night(), _t, 0)); boats.append({"x": p.x, "z": p.z, "yaw": yaw, "speed": v, "length": length, "beam": beam, "draught": draught}); return _seen(p, reach, 40.0) and _wet(p + d * v * 1.5)

func _open_speedboat(a: Dictionary) -> bool:
	if not _berth(a, 75.0, 330.0, 700.0, 0.35 + a.r.z * 0.5): return false
	a.v = lerpf(12.0, 18.0, a.r.w); a.p -= a.go * 60.0 * a.r.z
	if a.slots.size() > 1: var mate := a.duplicate(); mate.slots = [a.slots.pop_back()]; mate.p = a.p - a.go * 95.0 + a.x * 55.0; mate.t = -2.0; mate.v = a.v * 0.93; if _wet(mate.p): acts.append(mate)
	else: _strike(mate)
	return true
func _run_speedboat(a: Dictionary, d: float) -> bool:                             # planing: bow up, slaps on the waves
	var slap := absf(sin(_t * 2.3 + a.r.x * 9.0)) * 0.035 + sin(_t * 5.1) * 0.008; return _sail_on(a, 0, d, a.v, 8.6, 2.7, 0.35, Basis(Vector3.RIGHT, 0.055 + slap), 0.22 + slap * 2.0, a.r.y * 3.7, 1.0, 1700.0) or a.t < 1.0
func _open_sail(a: Dictionary) -> bool: return _berth(a, 130.0, 520.0, 240.0, 0.9)
func _run_sail(a: Dictionary, d: float) -> bool:                                 # heels away from the wind; with the wind from the other side the whole boat is mirrored, sails and all
	var w := _blow(); var lee := signf(Vector3(w.x, 0, w.y).dot(Vector3(-a.go.z, 0, a.go.x))); if lee == 0.0: lee = 1.0
	return _sail_on(a, 0, d, clampf(w.length() * 0.42, 1.2, 3.6), 10.8, 3.4, 1.6, Basis(Vector3.BACK, -lee * clampf(w.length() * 0.035, 0.03, 0.30)) * Basis.from_scale(Vector3(lee, 1, 1)), 0.0, 0.1, 0.0, 1900.0) or a.t < 1.0
func _open_yacht(a: Dictionary) -> bool: return _berth(a, 150.0, 480.0, 420.0, 0.45)
func _run_yacht(a: Dictionary, d: float) -> bool: return _sail_on(a, 0, d, 5.2 if a.r.z > 0.35 else 0.0, 27.0, 6.4, 1.6, Basis(), 0.0, 0.0, 0.0, 2100.0) or a.t < 1.0
func _open_taxi(a: Dictionary) -> bool: return _berth(a, 80.0, 300.0, 380.0, 0.3)
func _run_taxi(a: Dictionary, d: float) -> bool: return _sail_on(a, 0, d, 7.0, 14.0, 4.2, 0.6, Basis(Vector3.RIGHT, 0.012), 0.0, 0.0, 0.7, 1500.0) or a.t < 1.0
func _open_ski(a: Dictionary) -> bool: a.c = 0.0; return _berth(a, 65.0, 170.0, 380.0, 0.3)
func _run_ski(a: Dictionary, d: float) -> bool:                                  # long swinging turns, leaning in; now and then clear of a wave
	var w := cos(_t * 0.8 + a.r.y * 6.0) * 0.55; a.go = (a.go as Vector3).rotated(Vector3.UP, w * d); var hop := pow(maxf(sin(_t * 1.9 + sin(_t * 0.7) * 2.0), 0.0), 6.0); return _sail_on(a, 0, d, 13.0, 3.2, 1.1, 0.25, Basis(Vector3.RIGHT, 0.10 + hop * 0.12) * Basis(Vector3.BACK, w * 0.62), 0.12 + hop * 0.45, a.r.z * 3.0, 1.0 - hop * 0.6, 900.0) or a.t < 1.0

func _run_ship(a: Dictionary, _d: float) -> bool: _put(a.slots[0], Vector3(a.p.x, _level(), a.p.z), Basis(Vector3.UP, a.yaw), Vector4.ZERO, Vector4(0.13 + a.k * 0.37, _night(), _t, 0)); return float(a.m) - _was < 2700.0 and _along(a.p) > -260.0

## Dolphins roll over the surface to breathe; now and then one leaves the water, a true throw: 9.81 m/s2, nose along its path
func _open_dolphins(a: Dictionary) -> bool:
	if not _berth(a, 48.0, 95.0, 90.0, 0.12): return false
	a.splash = _hire("splash", a.slots.size()); a.wet_ = [{}, {}, {}]; return true
static func arc(t: float, h: int, k: int) -> Array:                              # [height of the middle, slope of the path, bend of the body -1 .. 1, seconds since a splash or -1]
	var beat := 4.6 + _h(h, k) * 2.4; var x := t + _h(h, k + 9) * beat; var n := floori(x / beat); var u := x - n * beat; var leap := _h(h + n * 31, k + 20) < 0.40
	const LOW := -0.75; var v := 6.6 if leap else 3.1; var g := 9.81 if leap else 4.6; var span := 2.0 * v / g                     # from 0.75 m under the water to there again; a roll is slower than a fall because the water carries
	if u > span: var after := u - span; return [LOW - minf(after * 1.6, 1.6), -v / 5.0 * maxf(1.0 - after, 0.0), 0.0, after if leap and after < 0.85 else -1.0]
	return [LOW + v * u - 0.5 * g * u * u, (v - g * u) / 5.0, 1.0 - 2.0 * u / span, u - 0.12 if leap and u > 0.12 and u < 0.65 else -1.0]
func _run_dolphins(a: Dictionary, d: float) -> bool:
	a.p += a.go * 5.0 * d; var x := Vector3(-a.go.z, 0, a.go.x)
	for k in a.slots.size():
		var h := int(a.m); var s := arc(a.t, h, k); var q: Vector3 = a.p - a.go * k * 3.1 + x * (k % 2) * 2.6; var y: float = _float(q, 0.0, 6.0, 2.0)[0]
		_put(a.slots[k], Vector3(q.x, y + s[0], q.z), _face(a.go + Vector3(0, clampf(s[1], -1.3, 1.3), 0), 0.12 * sin(k * 2.0)), Vector4(-0.22 * (1.0 - absf(s[2])) + 0.05 * sin(a.t * 7.0), -0.10, 0, 0))
		if k < a.splash.size():
			if s[3] < 0.0: a.wet_[k] = {}; fleet.drop(a.splash[k]); _old.erase(a.splash[k])
			else:
				if a.wet_[k].is_empty(): a.wet_[k] = {"p": Vector3(q.x, y, q.z) + a.go * (0.9 if s[1] > 0.0 else 1.1), "t": a.t}
				_put(a.splash[k], a.wet_[k].p, Basis(), Vector4(0, 0, 0, 1), Vector4(0, 0, a.t - a.wet_[k].t, 0))
	return _seen(a.p, 700.0) and _wet(a.p)

# ---------------------------------------------------------------- air
func _open_airliner(a: Dictionary) -> bool:                                      # down to the airport in the west on a slope of three degrees, wheels out, lamps on
	a.go = Vector3(-1, 0, 0.05).normalized(); var gate: Vector3 = _here() + _fwd() * 2300.0 + a.x * (a.r.x - 0.5) * 900.0; a.p = gate - a.go * lerpf(2600.0, 4600.0, a.r.y); a.p.y = 330.0 + (a.p.x + 6500.0) * 0.0524 * 0.35 + a.r.z * 40.0; return true
func _run_airliner(a: Dictionary, d: float) -> bool: a.p += (a.go * 71.0 + Vector3(0, -3.2, 0)) * d; _put(a.slots[0], a.p, _face(a.go + Vector3(0, 0.035, 0), 0.012 * sin(a.t * 0.4)).scaled(Vector3.ONE * _grow(a.t, 2.0)), Vector4.ZERO, Vector4(0, 0.35 + 0.65 * _night(), _t, 0)); return _seen(a.p, 7500.0, 60.0) and a.t < 130.0
func _open_banner(a: Dictionary) -> bool: a.go = Vector3(a.d) * (1.0 if a.r.x < 0.5 else -1.0); a.p = a.o - a.x * lerpf(165.0, 230.0, a.r.y) - a.go * (120.0 if a.r.x < 0.5 else 0.0) + Vector3(0, lerpf(62.0, 85.0, a.r.z), 0); return true
func _run_banner(a: Dictionary, d: float) -> bool: a.p += a.go * 24.0 * d; _put(a.slots[0], a.p + Vector3(0, sin(a.t * 0.5) * 1.2, 0), _face(a.go + Vector3(0, 0.02, 0), 0.03 * sin(a.t * 0.8)).scaled(Vector3.ONE * _grow(a.t, 2.0)), Vector4(0, a.t * 6.0, 0, 0), Vector4(0, 0, _t, 0)); return _seen(a.p, 1500.0, 90.0)
func _open_heli(a: Dictionary) -> bool: var s := 1.0 if a.r.x < 0.5 else -1.0; a.go = (a.d as Vector3).rotated(Vector3.UP, s * lerpf(0.9, 2.1, a.r.y)); a.p = a.o - a.go * 520.0 + Vector3(0, lerpf(105.0, 150.0, a.r.z), 0); return true
func _run_heli(a: Dictionary, d: float) -> bool: a.p += a.go * 46.0 * d; _put(a.slots[0], a.p, _face(a.go + Vector3(0, -0.09, 0), 0.05 * sin(a.t * 0.5)).scaled(Vector3.ONE * _grow(a.t, 2.0)), Vector4.ZERO, Vector4(a.r.z * 5.0, 0.25 + 0.75 * _night(), _t, 0)); return _seen(a.p, 2300.0, 60.0) and a.t < 60.0
func _open_kites(a: Dictionary) -> bool: a.c = a.o - a.x * lerpf(130.0, 185.0, a.r.x); return true
func _run_kites(a: Dictionary, _d: float) -> bool:
	var w := _blow(); var lee := Vector3(w.x, 0, w.y).normalized()
	for k in a.slots.size(): var u: float = a.t + k * 11.0; var q: Vector3 = a.c + a.d * k * 34.0 + lee * (22.0 + k * 9.0) + Vector3(sin(u * 0.41) * 5.0, 27.0 + k * 9.0 + sin(u * 0.63) * 2.6 + sin(u * 1.7) * 0.4, cos(u * 0.33) * 4.0); _put(a.slots[k], q, _face(-lee + Vector3(0, 0.55, 0), 0.25 * sin(u * 0.9)).scaled(Vector3.ONE * _grow(a.t, 1.5) * (1.0 if k else 1.25)), Vector4(0, u * 7.0, 0, 0))
	return _seen(a.c, 700.0)

# ---------------------------------------------------------------- street
func _open_scooter(a: Dictionary) -> bool:                                       # rides at the edge of the lane that comes towards us, like the cyclists of life.gd; the traffic hears of it
	if _ev == null: a.side = -4.6
	else:
		var on: float = _ev.oncoming(190.0); if on == 0.0 or absf(on) > 11.0: return false
		a.side = on + signf(on) * 0.95
	a.s = 200.0; return true
func _run_scooter(a: Dictionary, d: float) -> bool:
	a.s -= (5.6 + float(_c.get("speed", 0.0))) * d; var q: Array = _ev.way(a.s, a.side) if _ev != null else [_here() + _fwd() * a.s + Vector3(-_fwd().z, 0, _fwd().x) * a.side, _fwd()]; var sway := sin(a.t * 1.3) * 0.045
	_put(a.slots[0], q[0], _face(-q[1] + a.x * sway * 0.6, sway).scaled(Vector3.ONE * _grow(a.t, 0.8)), Vector4.ZERO, Vector4(0, maxf(_night(), 0.05), _t, 0))
	if _ev != null and "also" in _ev: _ev.also.append({"id": "scooter", "x": q[0].x, "y": q[0].y, "z": q[0].z, "yaw": atan2(q[1].x, q[1].z), "speed": 5.6, "length": 1.3, "width": 0.7, "hazard": false, "ahead_m": a.s})
	return a.s > -30.0

## A stop on the hard shoulder of a causeway: a car, behind it the patrol car with its lamps going, the officer at the window
func _open_police(a: Dictionary) -> bool:
	if _ev == null or _ev.ctx.get("graph") == null or not ClassDB.class_exists("Node3D") or not ResourceLoader.exists("res://vehicle/traffic/suv.tscn") and not ResourceLoader.exists("res://vehicle/traffic/suv.scn"): return false
	var edge := _shoulder(_ev, a.m - _was); if edge == 0.0: return false
	a.side = edge; a.nodes = [_ev._car("sedan", int(a.m)), _ev._car("suv", int(a.m) + 1)]; a.bar = {"t": 0.0}; for n: Node3D in a.nodes: n.reparent(self, false)
	return true
func _run_police(a: Dictionary, d: float) -> bool:
	var q := _way_at(a.m, a.side); a.bar.t += d; var x := Vector3(-q[1].z, 0, q[1].x)
	for k in 2:
		var n: Node3D = a.nodes[k]; var p: Vector3 = q[0] - q[1] * k * 9.5 + x * k * -0.35; n.position = _rel(p); n.rotation.y = atan2(-q[1].x, -q[1].z) + (0.05 if k else 0.0); n.drive({"id": int(a.m) + k, "seed": int(a.m) + k, "speed": 0.0, "steer": 0.0, "brake": 1.0 if k == 0 else 0.0, "night": _night(), "wetness": _c.get("wetness", 0.0), "indicator": 0}, d); if k: n._put("paint", Vector4(0.55, 0.55, 0.55, 0.0)); _ev._siren(a.bar, n, a.bar.t)
		_ev.also.append({"id": "stop%d" % k, "x": p.x, "y": p.y, "z": p.z, "yaw": n.rotation.y, "speed": 0.0, "length": 4.8, "width": 1.95, "hazard": false, "ahead_m": _along(p)})
	var at_: Vector3 = q[0] + q[1] * 0.1 + x * 1.35; _put(a.slots[0], at_, _face(-x + q[1] * 0.25, 0.0) * Basis(Vector3.RIGHT, -0.05 + 0.015 * sin(a.t * 0.9))); return _along(q[0]) > -25.0
## How far right of our way the middle of the hard shoulder lies there: right of the outermost lane that goes our way. 0: none known.
static func _shoulder(ev: Object, s: float) -> float:
	var g: Object = ev.ctx.graph; var q: Array = ev.way(s); var p: Vector3 = q[0]; var d: Vector3 = q[1]; var best := 0.0; var any := false
	for e: int in g.edges_near(p.x, p.z, 18.0):
		for l in range(g.edge_lane0[e], g.edge_lane0[e] + g.edge_lanes[e]):
			for u in range(0, int(g.lane_len[l]) + 1, 6):
				var y: Vector3 = g.pos(l, u); var v := Vector2(y.x - p.x, y.z - p.z); if absf(v.x * d.x + v.y * d.z) > 4.0 or absf(y.y - p.y) > 2.0: continue
				var h: Vector2 = g.dir(l, u); if h.x * d.x + h.y * d.z > 0.95: any = true; best = maxf(best, v.dot(Vector2(-d.z, d.x)))
	return best + 3.35 if any else 0.0

func _open_busker(a: Dictionary) -> bool:
	var best := Vector3.INF; var score := 1e9
	if _ev != null and "_walk" in _ev:
		for w: Vector3 in _ev._walk: var u := _along(w); var s := (w - _here()).dot(a.x); if u > 90.0 and u < 190.0 and absf(s) > 6.0 and absf(s) < 22.0: var q := absf(absf(s) - 13.0) + absf(u - 140.0) * 0.1; if q < score: score = q; best = w
	else: best = a.o - a.x * 9.0
	if best == Vector3.INF: return false
	a.p = best; a.face = -a.x * signf((best - _here()).dot(a.x)); return true
func _run_busker(a: Dictionary, _d: float) -> bool: var s := sin(a.t * 2.6); _put(a.slots[0], a.p, _face(a.face + a.d * 0.2 * sin(a.t * 0.3), s * 0.022) * Basis(Vector3.RIGHT, 0.02 * cos(a.t * 2.6))); return _along(a.p) > -12.0

func _open_steam(a: Dictionary) -> bool:                                         # out of a cover in the lane beside ours; without one, none
	var s: float = -3.3 if _ev == null else (_ev.beside(110.0) if _ev.beside(110.0) != 0.0 else _ev.oncoming(110.0)); if s == 0.0: return false
	a.p = _way_at(a.m, s)[0]; return true
func _run_steam(a: Dictionary, _d: float) -> bool: _put(a.slots[0], a.p, Basis(), Vector4(0, 0, 0, 1), Vector4(0, 0, _t, 0)); return _along(a.p) > -8.0

# ---------------------------------------------------------------- what the wind plays with
## Leaflets of palms, a frond after a blow, paper: they lie, skip with a gust and roll on across the road. Under the car they go out of sight, beside it they are thrown up.
func _wind_play(delta: float, amount: float) -> void:
	var w := _blow(); var v := w.length(); var dir := Vector3(w.x, 0, w.y).normalized() if v > 0.1 else Vector3.RIGHT; _gust = 0.55 + 0.45 * sin(_t * 0.7) * sin(_t * 0.31 + 1.0) + 0.25 * sin(_t * 1.9); var me := _here(); var f := _fwd(); var x := Vector3(-f.z, 0, f.x); var speed := float(_c.get("speed", 0.0))
	var want := int(clampf((v - 1.5) * 2.2, 0.0, 14.0) * minf(amount, 1.0) * (0.35 if _c.rain > 0.3 else 1.0))
	if _litter.size() < want and _rng.randf() < delta * 2.4:
		var s := _hire("litter", 1)
		if not s.is_empty():
			var u := _rng.randf_range(34.0, 105.0); var side := -signf(dir.dot(x) if absf(dir.dot(x)) > 0.2 else _rng.randf() - 0.5) * _rng.randf_range(0.5, 9.0); var q: Array = _ev.way(u, side) if _ev != null else [me + f * u + x * side, f]
			_litter.append({"i": s[0], "p": q[0], "y": 0.0, "vy": 0.0, "t": 0.0, "spin": _rng.randf() * TAU, "k": _rng.randf()})
	for l: Dictionary in _litter.duplicate():
		l.t += delta; var push := maxf(_gust * v * 0.55 - 1.2 - l.k * 1.4, 0.0) if l.y < 0.05 else maxf(_gust, 0.3) * v * 0.6
		var rel_: Vector3 = l.p - me; var side: float = rel_.dot(x); var u: float = rel_.dot(f)
		if absf(u) < 3.6 and absf(side) < 2.4 and absf(side) > 1.0 and speed > 6.0 and l.y < 0.6: l.vy = maxf(l.vy, 1.6 + l.k); l.p += x * signf(side) * delta * 2.5             # the air at its flanks
		if push > 0.4 and l.y <= 0.0 and _rng.randf() < delta * 2.5: l.vy = 0.5 + _rng.randf() * 0.9
		l.vy -= 2.6 * delta; l.y = maxf(l.y + l.vy * delta, 0.0); if l.y == 0.0: l.vy = maxf(l.vy, 0.0)
		l.p += (dir * push + Vector3(sin(l.t * 2.0 + l.k * 9.0), 0, cos(l.t * 1.7 + l.k * 5.0)) * 0.25 * minf(push, 1.0)) * delta; l.spin += (push * 5.0 + l.y * 6.0) * delta
		if u < -9.0 or l.t > 26.0 or absf(side) > 15.0 or (absf(u) < 2.6 and absf(side) < 1.0): fleet.drop(l.i); _old.erase(l.i); _free.litter.push_back(l.i); _litter.erase(l); continue
		var roll := Basis(dir.cross(Vector3.UP).normalized(), -l.spin * (1.0 if l.y > 0.0 or push > 0.4 else 0.0)) if l.y > 0.01 else Basis(Vector3.UP, l.k * TAU + floorf(l.spin)); _put(l.i, l.p + Vector3(0, 0.035 + l.y, 0), (roll * Basis(Vector3.UP, l.k * 6.0)).scaled(Vector3.ONE * _grow(l.t, 0.6)))

## Moths at the three nearest lamp heads on warm dry nights. One tile's list of lamps is looked through per picture.
func _moths(_d: float) -> void:
	var slots: Array = []; for i in fleet_kind.size(): if fleet_kind[i] == "moths": slots.append(i)
	var on := _night() > 0.5 and _c.rain < 0.05 and _blow().length() < 5.5 and float(_c.get("temperature", 25.0)) > 17.0
	if on and is_inside_tree():
		var tiles := get_tree().get_nodes_in_group("p992_lamps"); if not tiles.is_empty():
			_look_at = (_look_at + 1) % tiles.size(); var n: Node3D = tiles[_look_at]; var eye: Vector3 = _rel(_here())
			for t: Transform3D in n.get_meta("lamps"): var p := n.global_transform * t.origin; var u := (p - eye).dot(_fwd()); if u > 6.0 and u < 46.0 and p.distance_to(eye) < 48.0: var w := _unrel(p); if not _lamps.any(func(q: Vector3) -> bool: return q.distance_to(w) < 1.0): _lamps.append(w)
	_lamps = _lamps.filter(func(q: Vector3) -> bool: var u := _along(q); return on and u > 4.0 and u < 55.0); _lamps.sort_custom(func(p: Vector3, q: Vector3) -> bool: return _far(p) < _far(q))
	for k in slots.size():
		if k < _lamps.size(): _put(slots[k], _lamps[k], Basis(), Vector4.ZERO, Vector4(0, 1, _t + k * 13.0, 0))
		elif _old.has(slots[k]): fleet.drop(slots[k]); _old.erase(slots[k])
func _unrel(p: Vector3) -> Vector3: var o: Variant = _c.get("origin"); return p if o == null else Vector3(p.x + o[0], p.y + o[1], p.z + o[2])
