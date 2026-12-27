class_name CastStreet extends Node3D
## What goes on beside a Miami street: police stops, buskers, volleyball, film shoots, weddings, food trucks, exotic cars at the kerb, markets, yoga, beach parties. Its own chooser, by hour, day and
## weather: the director's rare moments (events.gd) stay as they are. Everything is set up 115-185 m ahead, out of sight, stands on the pavement, in a parking bay, on the sand or the hard shoulder,
## never in a lane, and is gone once it lies 40 m behind. Things: props.gd (one draw each); people go into the crowd's own draws. ON = false switches all of it off.
const ON := true
const PLACES := ["miami"]
const APART := 150.0                     # metres of road between two of them
const LIVE := 2                          # at once
const AHEAD := [115.0, 185.0]
enum {POLICE, BRIDE, SUIT, CREW, COOK}      # who somebody is: ROLE says which bodies of the cast wear that
const ROLE := {POLICE: "police", BRIDE: "evening", SUIT: "office"}
## What the recorded cast (export/folk.py) does in place of motions it has not learnt. Shows that cannot do without theirs name them in "acts" and stay away until the cast has them.
const INSTEAD := {"act_film": "photo", "act_clap": "laugh", "act_write": "phone", "act_camera": "crossed", "act_boom": "crossed", "act_serve": "chat", "act_dance": "dance", "act_run": "jog", "act_ready": "wait", "hips": "crossed"}
enum {SAND, GRASS, PLAZA, SHOULDER, BAY, WALL}
# at: kinds of place, first choice first; r: free radius it needs (the court reaches 7.86 m from its middle, the wedding 8.32); hours; wet: also in rain; wind: most m/s; warm: least degrees; w: weight; every: metres of driving before the same comes again; days: weight by weekday, Sunday first; dark: weight at night
const SHOWS := {
	"police_stop": {"at": [SHOULDER, BAY], "r": 0.0, "n": 3, "hours": [[0.0, 24.0]], "wet": true, "wind": 20.0, "warm": 0.0, "w": 0.8, "every": 7000.0},
	"busker": {"acts": "act_guitar", "at": [PLAZA, WALL], "r": 3.0, "hours": [[10.5, 14.0], [15.5, 23.9]], "wind": 11.0, "warm": 15.0, "w": 1.5, "every": 1800.0, "days": [1.4, 0.7, 0.7, 0.8, 1.0, 1.5, 1.6]},
	"dancers": {"at": [PLAZA, GRASS, WALL], "r": 3.6, "hours": [[16.0, 23.9]], "wind": 11.0, "warm": 17.0, "w": 0.8, "every": 5000.0, "days": [1.2, 0.5, 0.5, 0.7, 1.0, 1.6, 1.7]},
	"volleyball": {"acts": "act_dig", "at": [SAND], "r": 8.0, "hours": [[8.0, 20.3]], "wind": 10.0, "warm": 18.0, "w": 2.2, "every": 1500.0, "days": [1.6, 0.8, 0.8, 0.8, 0.9, 1.1, 1.6], "light": 0.75},
	"film_shoot": {"at": [PLAZA, GRASS, SAND, WALL], "r": 4.6, "hours": [[6.5, 23.9]], "wind": 9.0, "warm": 12.0, "w": 0.7, "every": 9000.0, "days": [0.3, 1.2, 1.2, 1.2, 1.2, 1.0, 0.5]},
	"photo_shoot": {"at": [SAND, GRASS, PLAZA, WALL], "r": 3.0, "hours": [[7.0, 10.5], [16.0, 20.2]], "wind": 9.0, "warm": 17.0, "w": 0.9, "every": 4500.0, "light": 0.8},
	"wedding": {"acts": "act_vows", "at": [SAND, GRASS], "r": 8.35, "hours": [[10.0, 11.5], [16.5, 19.6]], "wind": 8.0, "warm": 18.0, "w": 1.0, "every": 27000.0, "days": [1.2, 0.2, 0.2, 0.3, 0.5, 1.2, 2.2], "light": 0.8},
	"food_truck": {"at": [PLAZA, GRASS, BAY], "r": 5.0, "n": 2, "hours": [[11.0, 15.0], [17.5, 24.0], [0.0, 2.5]], "wet": true, "wind": 13.0, "warm": 10.0, "w": 1.5, "every": 3200.0, "days": [1.0, 0.8, 0.8, 0.9, 1.0, 1.4, 1.5]},
	"exotics": {"at": [BAY], "r": 0.0, "n": 3, "hours": [[11.0, 24.0], [0.0, 3.0]], "wind": 14.0, "warm": 12.0, "w": 1.2, "every": 5000.0, "days": [1.2, 0.6, 0.6, 0.7, 1.0, 1.6, 1.7]},
	"classics": {"at": [BAY], "r": 0.0, "n": 3, "hours": [[10.0, 19.0]], "wind": 11.0, "warm": 15.0, "w": 0.6, "every": 14000.0, "days": [1.8, 0.2, 0.2, 0.2, 0.3, 0.8, 1.8]},
	"yoga": {"acts": "act_yoga", "at": [SAND, GRASS], "r": 6.0, "hours": [[6.5, 9.5], [17.5, 19.2]], "wind": 7.0, "warm": 17.0, "w": 1.3, "every": 6000.0, "light": 0.9},
	"market": {"at": [PLAZA, GRASS], "r": 9.2, "hours": [[8.5, 14.5]], "wind": 9.0, "warm": 14.0, "w": 1.3, "every": 13000.0, "days": [2.0, 0.0, 0.0, 0.3, 0.3, 0.6, 1.8]},
	"beach_party": {"at": [SAND, GRASS], "r": 6.5, "hours": [[17.0, 23.9]], "wind": 9.0, "warm": 19.0, "w": 0.9, "every": 9000.0, "days": [1.2, 0.3, 0.3, 0.4, 0.8, 1.8, 2.0]},
}
const LONG_WALL := {"busker": 3.6, "dancers": 3.8, "film_shoot": 4.1, "photo_shoot": 2.7}      # metres of free pavement to either side when it stands before a wall
# how full the street is, hour by hour: the chance that a stretch of APART metres holds something
const RATE := [.34, .24, .14, .07, .05, .08, .26, .40, .46, .50, .54, .56, .58, .56, .52, .54, .60, .64, .66, .66, .64, .60, .52, .42]
var ctx := {}; var live: Array = []; var played := {}; var missed := {}; var forced := ""       # forced: tests and pictures, this one next, whatever the hour
var parked: CastParked; var people: CastPeople; var events: CastEvents
var _place := PackedVector3Array(); var _pa := PackedVector4Array(); var _cells := {}           # kind, radius, yaw to the road, first bay
var _r := RandomNumberGenerator.new(); var _odo := 0.0; var _next := 60.0; var _want := false; var _last := {}; var _wait := 0.0; var _here := Vector3.ZERO; var _t := 0.0
static var _mesh := {}; static var _task := -1; static var _lock := Mutex.new(); static var _livery: Texture2D

# ---------------------------------------------------------------- places
func _init() -> void: add_to_group("sounding")
static func _cell(p: Vector3) -> Vector2i: return Vector2i(floori(p.x / 64.0), floori(p.z / 64.0))
func clear() -> void:
	for s: Dictionary in live: _end(s)
	live = []; _tell()

func open(dir: String, slug: String, seed_: int) -> void:
	clear(); _place = []; _pa = []; _cells = {}; _r.seed = seed_ ^ 0x57ee7; _odo = 0.0; _next = 60.0; _want = false; _last = {}; _here = Vector3.ZERO
	if not ON or slug not in PLACES: return
	take(CastStore.read(dir.path_join("cast.p9ca")))
	if _task < 0 and not _place.is_empty(): _task = WorkerThreadPool.add_task(_build_all, false, "street things")

func take(d: Dictionary) -> void:
	if d.is_empty(): return
	if d.has("stage_p"):
		var p := CastStore.vec3(d.stage_p); var a: PackedFloat32Array = d.stage_a
		for i in p.size(): _add(p[i], int(a[i * 4]), a[i * 4 + 1], a[i * 4 + 2], -1)
	var sp := CastStore.vec3(d.get("spot_p", PackedFloat32Array())); var sa: PackedFloat32Array = d.get("spot_a", PackedFloat32Array())
	var sw: PackedInt32Array = d.get("spot_wide", PackedInt32Array())
	for i in sp.size(): if sa[i * 3 + 1] > 0.0 and sa[i * 3 + 2] < 0.25: var r := sw[i] * 0.01 if i < sw.size() else 4.2; if r >= 2.7: _add(sp[i], WALL, r, sa[i * 3], -1)
	# rows of parallel bays: bay_n free ones nose to tail; the kerb is on the side where the walks are
	var b := CastStore.vec3(d.get("bay_p", PackedFloat32Array())); var by: PackedFloat32Array = d.get("bay_yaw", PackedFloat32Array()); var near := {}
	for i in b.size(): near.get_or_add(_cell(b[i]), []).append(i)
	var walk := {}; for p in CastStore.vec3(d.get("walk_p", PackedFloat32Array())): walk[Vector2i(floori(p.x / 3.0), floori(p.z / 3.0))] = true
	for i in b.size():
		var f := Vector3(-sin(by[i]), 0, -cos(by[i])); var right := Vector3(-f.z, 0, f.x); var side := 0
		for k: float in [3.0, 4.5, 6.0]: side += int(walk.has(Vector2i(floori((b[i] + right * k).x / 3.0), floori((b[i] + right * k).z / 3.0)))) - int(walk.has(Vector2i(floori((b[i] - right * k).x / 3.0), floori((b[i] - right * k).z / 3.0))))
		if side == 0: continue
		var yaw := by[i] if side > 0 else by[i] + PI; f = Vector3(-sin(yaw), 0, -cos(yaw)); var row := bay_row(b, near, i, f)
		if row.size() >= 2: _add((b[row[0]] + b[row[-1]]) * 0.5, BAY, float(row.size()), yaw, i)
	_bays = b; _bay_yaw = by; _bay_near = near
var _bays := PackedVector3Array(); var _bay_yaw := PackedFloat32Array(); var _bay_near := {}

## Up to three bays from i onward along f, each 4.5-8 m after the other in the same line.
static func bay_row(b: PackedVector3Array, near: Dictionary, i: int, f: Vector3) -> Array:
	var out := [i]
	while out.size() < 3:
		var at := b[out[-1]]; var hit := -1; var c := _cell(at)
		for x in range(-1, 2): for y in range(-1, 2): for j: int in near.get(c + Vector2i(x, y), []): var v := b[j] - at; var a := v.dot(f); if a > 4.5 and a < 8.0 and absf(v.dot(Vector3(-f.z, 0, f.x))) < 0.7: hit = j
		if hit < 0: break
		out.append(hit)
	return out

func _add(p: Vector3, kind: int, r: float, yaw: float, bay: int) -> void: _cells.get_or_add(_cell(p), []).append(_place.size()); _place.append(p); _pa.append(Vector4(kind, r, yaw, bay))

# ---------------------------------------------------------------- choice
static func rate(hour: float) -> float: return lerpf(RATE[int(hour) % 24], RATE[(int(hour) + 1) % 24], fposmod(hour, 1.0))
## Weight of a show now; 0: not at this hour, day or weather.
static func weight(id: String, c: Dictionary) -> float:
	var s: Dictionary = SHOWS[id]; var on := false; for h: Array in s.hours: on = on or c.hour >= h[0] and c.hour < h[1]
	if not on or c.rain > 0.08 and not s.get("wet", false) or c.rain > 0.6 and id != "police_stop" or c.state == "hurricane" or (c.wind as Vector2).length() > s.wind or c.temperature < s.warm: return 0.0
	if s.has("light") and c.night > s.light: return 0.0
	var day := (int(floor(c.now / 86400.0)) + 4) % 7; return float(s.w) * (float(s.days[day]) if s.has("days") else 1.0)

func step(delta: float, c: Dictionary, ahead: PackedVector3Array) -> void:
	ctx = c; _t += delta
	if not ON or _place.is_empty(): return
	var here := Vector3(c.x, c.y, c.z); var moved := Vector2(here.x - _here.x, here.z - _here.z).length()
	if c.cut or moved > 60.0: clear(); _want = false; _next = _odo
	else: _odo += moved
	_here = here; var gone := false
	for s: Dictionary in live:
		if along(s.p) < -40.0 or far(s.p) > 330.0: _end(s); s.over = true; gone = true
	if gone: live = live.filter(func(s: Dictionary) -> bool: return not s.has("over")); _tell()
	_wait -= delta
	if _wait <= 0.0:
		_wait = 0.35
		if _odo >= _next and not _want: _next += APART; _want = _r.randf() < rate(c.hour) or forced != ""
		if _odo > _next + APART: _next = _odo
		if _want and live.size() < LIVE and ahead.size() > 8 and _things_ready(): _look_for(ahead, c.cut)
	for s: Dictionary in live: _run(s, delta)

## For the sound (venue/sound.gd), as events.gd heard(): the loudspeaker of the dancers and of a party on the beach.
func heard() -> Array: return live.filter(func(s: Dictionary) -> bool: return s.id in ["dancers", "beach_party"]).map(func(s: Dictionary) -> Array: return ["show%d" % s.seed, s.p, "speaker", false, s.id])

## What the shows have at the kerb or on the hard shoulder, and who stands beside it: [place, yaw, half length, half width]. An accident stays clear of it (crash.gd).
func stands() -> Array:
	var out := []
	for s: Dictionary in live:
		if s.kind != BAY and s.kind != SHOULDER: continue
		for c: Array in s.cars: out.append([s.p + (s.b as Basis) * (c[1] as Vector3), s.yaw + float(c[2]), 2.8, 1.1])
		for m: Dictionary in s.men: if not m.has("gone"): out.append([s.p + (s.b as Basis) * (m.at as Vector3), 0.0, 0.4, 0.4])
	return out

func far(p: Vector3) -> float: return Vector2(p.x - ctx.x, p.z - ctx.z).length()
func along(p: Vector3) -> float: return Vector2(p.x - ctx.x, p.z - ctx.z).dot(ctx.fwd)

func _look_for(ahead: PackedVector3Array, cut: bool) -> void:
	var near := {}; var from: float = 45.0 if cut else AHEAD[0]; var c0 := _cell(_here)
	for x in range(-3, 4):
		for y in range(-3, 4):
			for i: int in _cells.get(c0 + Vector2i(x, y), []):
				var p := _place[i]; var d := far(p); var kind := int(_pa[i].x)
				if d < from or d > AHEAD[1]: continue
				var off := 1e9; for k in range(2, ahead.size()): off = minf(off, Vector2(p.x - ahead[k].x, p.z - ahead[k].z).length())
				if off < (3.0 if kind == SHOULDER else 3.2) or off > (13.0 if kind == BAY else 16.0 if kind == WALL else 76.0 if kind == SAND else 48.0): continue
				if kind == BAY and not _bays_clear(i, ahead): continue
				if absf(p.y - ahead[mini(int(d / 4.0), ahead.size() - 1)].y) > 5.0: continue                       # another level of the road
				if not live.any(func(s: Dictionary) -> bool: return Vector2(s.p.x - p.x, s.p.z - p.z).length() < APART * 0.8): near.get_or_add(kind, []).append(i)
	if events: for g: Dictionary in events.guests: if String(g.id).begins_with("wreck") or g.id in ["police", "lorry"]: for k: int in near.keys(): near[k] = near[k].filter(func(i: int) -> bool: return Vector2(_place[i].x - g.x, _place[i].z - g.z).length() > 40.0); if near[k].is_empty(): near.erase(k)
	if near.is_empty(): return
	var list := []; var sum := 0.0
	for id: String in SHOWS:
		var w := weight(id, ctx) if forced == "" else float(id == forced)
		if not able(id): continue
		if w <= 0.0 or forced == "" and _last.has(id) and _odo - _last[id] < SHOWS[id].every: continue
		for kind: int in SHOWS[id].at:
			var fit := (near.get(kind, []) as Array).filter(func(i: int) -> bool: return _pa[i].y >= (float(SHOWS[id].get("n", 1)) if kind == BAY else float(LONG_WALL.get(id, 3.0)) if kind == WALL else float(SHOWS[id].r)))
			if not fit.is_empty(): list.append([id, fit[_r.randi() % fit.size()], w]); sum += w; break
	if list.is_empty(): return
	var u := _r.randf() * sum
	for q: Array in list:
		u -= q[2]
		if u <= 0.0 or q == list[-1]: _begin(q[0], q[1]); return

## Every bay of the row at least 2.9 m beside the middle of our lane.
func _bays_clear(i: int, ahead: PackedVector3Array) -> bool:
	var f: Vector3 = -Basis(Vector3.UP, _pa[i].z).z
	for b: int in bay_row(_bays, _bay_near, int(_pa[i].w), f):
		var p := Vector2(_bays[b].x, _bays[b].z)
		for k in range(1, ahead.size()): if Geometry2D.get_closest_point_to_segment(p, Vector2(ahead[k - 1].x, ahead[k - 1].z), Vector2(ahead[k].x, ahead[k].z)).distance_to(p) < 2.9: return false
	return true

## The cast knows the motions this show lives on.
func able(id: String) -> bool:
	if not SHOWS[id].has("acts"): return true
	if not _able.has(id): var b := people.crowd.bodies; if b.is_empty(): return false
	else: _able[id] = b.any(func(q: Dictionary) -> bool: return q.clips.has(SHOWS[id].acts))
	return _able[id]
var _able := {}

func _begin(id: String, i: int) -> void:
	var a := _pa[i]; var s := {"id": id, "p": _place[i], "yaw": a.z, "kind": int(a.x), "bay": int(a.w), "seed": _r.randi() & 0xffffff, "t": 0.0, "nodes": [], "men": [], "cars": [], "held": []}
	s.b = Basis(Vector3.UP, s.yaw); s.r = RandomNumberGenerator.new(); s.r.seed = s.seed; s.shut = [s.p, maxf(float(SHOWS[id].r), 3.0) + 0.6]; call("_open_" + id, s); live.append(s); _last[id] = _odo; _want = false; played[id] = int(played.get(id, 0)) + 1; _tell()
	if people: for m: Dictionary in s.men: _foot(s, m)
	for m: Dictionary in s.men: if m.clip != "" and not people.crowd.info.is_empty(): m.clip = _can(m.body, m.clip)
	_run(s, 0.0)

## Everybody of a show stands on the ground that is drawn there and clear of walls, posts and trees: half a step aside, or he is not there. Not those in a van.
func _foot(s: Dictionary, m: Dictionary) -> void:
	if m.at.y > 0.3: return
	for k in 25:
		var a := k * TAU / 8.0; var q: Vector3 = m.at + (Vector3(cos(a), 0, sin(a)) * (0.3 * ceilf(k / 8.0)) if k > 0 else Vector3.ZERO); var y := people.foot(s.p + (s.b as Basis) * q)
		if y == -INF and k == 0: return                                      # nobody has measured there: a stage, free as a whole
		if is_finite(y): m.at = Vector3(q.x, y - s.p.y, q.z); return
	m.gone = true

func _end(s: Dictionary) -> void:
	for n: Node in s.nodes: n.queue_free()
	for i: int in s.held: parked.held.erase(i)
func _tell() -> void: people.shut = live.map(func(s: Dictionary) -> Array: return s.shut) if people else []

# ---------------------------------------------------------------- parts of a show
static func _build_all() -> void:
	for n: String in CastProps.ALL: var k := CastProps.build(n); var m := k.mesh(); _lock.lock(); _mesh[n] = m; _lock.unlock()
	var t := livery(); _lock.lock(); _mesh.livery = t; _lock.unlock()
## For events.gd (police): starts the drawing of the things when no street show has done it yet; true once they are there.
static func ready_things() -> bool:
	if _task == -1 and not _mesh.has("livery"): _task = WorkerThreadPool.add_task(_build_all, false, "street things")
	return _things_ready()
static func _things_ready() -> bool:
	_lock.lock(); var ok := _mesh.has("livery"); _lock.unlock()
	if ok and _task >= 0: WorkerThreadPool.wait_for_task_completion(_task); _task = -2
	return ok

## A thing at a place of the show: local x right, -z towards the road (bays: forward), turned by yaw.
func _thing(s: Dictionary, n: String, at := Vector3.ZERO, yaw := 0.0, shadow := true) -> MeshInstance3D:
	var m := MeshInstance3D.new(); m.mesh = _mesh[n]; m.material_override = matter(); m.gi_mode = GeometryInstance3D.GI_MODE_DISABLED; m.visibility_range_end = 200.0
	m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if shadow else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; add_child(m); s.nodes.append(m); m.set_meta("at", Transform3D(Basis(Vector3.UP, yaw), at)); return m
static var _mat: ShaderMaterial
static func matter() -> ShaderMaterial:
	if _mat == null: _mat = ShaderMaterial.new(); _mat.shader = load("res://cast/shaders/street.gdshader")
	return _mat
func _lamp(s: Dictionary, at: Vector3, c: Color, energy: float, reach: float) -> OmniLight3D:
	var l := OmniLight3D.new(); l.light_color = c; l.light_energy = energy; l.omni_range = reach; l.shadow_enabled = false; l.light_specular = 0.5; l.distance_fade_enabled = true; l.distance_fade_begin = 90.0; l.distance_fade_length = 40.0; add_child(l); s.nodes.append(l); l.set_meta("at", Transform3D(Basis.IDENTITY, at)); return l

func _can(body: int, clip: String) -> String:
	var c := people.crowd
	if c.has_clip(body, clip): return clip
	clip = INSTEAD.get(clip, "chat"); return clip if c.has_clip(body, clip) else "wait"
## Bodies fit for a part, grown up. who: "skirt" a woman, "trousers" a man, "shorts" somebody of the beach, "" any; dress: a role; clip: must know it if anybody does.
func _who(s: Dictionary, who := "", dress := -1, clip := "") -> int:
	var c := people.crowd; var b := c.bodies; var l := []; var act: String = clip if b.any(func(q: Dictionary) -> bool: return q.clips.has(clip)) else INSTEAD.get(clip, "")
	if ROLE.has(dress): l = (c.roles.get(ROLE[dress], []) as Array).filter(func(i: int) -> bool: return dress != BRIDE or b[i].female)
	if l.is_empty(): l = range(b.size()).filter(func(i: int) -> bool: return b[i].kind == "adult" and not i in c.roles.get("police", []) and not i in c.roles.get("guard", []) and (who == "" or (b[i].female == true if who == "skirt" else b[i].female == false if who == "trousers" else "s" in String(b[i].tags) or "b" in String(b[i].tags))))
	var know := l.filter(func(i: int) -> bool: return b[i].clips.has(act)) if act != "" else l
	if know.is_empty() and act == "dance": know = range(b.size()).filter(func(i: int) -> bool: return b[i].clips.has("dance"))
	if not know.is_empty(): l = know
	return l[s.r.randi() % l.size()] if not l.is_empty() else 0
func _man(s: Dictionary, at: Vector3, yaw: float, clip: String, who := "", dress := -1) -> Dictionary:
	var c := people.crowd; var m := {"at": at, "yaw": yaw, "clip": clip, "body": _who(s, who, dress, clip) if not c.info.is_empty() else 0, "col": 0 if ROLE.has(dress) else s.r.randi() % maxi(int(c.info.get("colours", 16)), 1), "phase": s.r.randf() * 15.0}; s.men.append(m); return m
static func _to(a: Vector3, b: Vector3) -> float: return atan2(a.x - b.x, a.z - b.z)          # the yaw in which a looks at b
## Lookers-on in a bow round a point, open towards the road so that the car sees what they see.
func _ring(s: Dictionary, mid: Vector3, r: float, n: int, clips: Array, open_ := 0.75) -> void:
	for k in n: var a := lerpf(open_, TAU - open_, (k + s.r.randf_range(0.15, 0.85)) / n); var p: Vector3 = mid + Vector3(sin(a), 0, -cos(a)) * (r + s.r.randf_range(-0.25, 0.5)); if s.kind == WALL and p.z > 0.0: p = mid + Vector3(signf(sin(a)) * (r + s.r.randf_range(0.0, 1.0)), 0, -0.1 - s.r.randf() * 0.9); _man(s, p, _to(p, mid) + s.r.randf_range(-0.2, 0.2), clips[s.r.randi() % clips.size()])

func _run(s: Dictionary, delta: float) -> void:
	s.t += delta; var o: Vector3 = s.p - Vector3(ctx.origin[0], ctx.origin[1], ctx.origin[2]); var f := Transform3D(s.b, o); s.f = f
	for n: Node3D in s.nodes: if n.has_meta("at"): n.transform = f * (n.get_meta("at") as Transform3D)
	for c: Array in s.cars: c[0].position = f * (c[1] as Vector3); c[0].rotation.y = s.yaw + float(c[2]); c[0].drive(c[3], delta); if c[4] != null and not c[0].has_meta("painted"): c[0].set_meta("painted", true); c[0]._put("paint", c[4])
	if has_method("_run_" + s.id): call("_run_" + s.id, s, delta)

## Called by the crowd just before it draws.
func add_people(crowd: CastCrowd) -> void:
	if crowd.bodies.is_empty(): return
	var eye: Vector3 = ctx.eye; var wet: bool = ctx.rain > 0.12
	for s: Dictionary in live:
		if not s.has("f"): continue
		var who := 0
		for m: Dictionary in s.men:
			who += 1
			if m.body >= crowd.bodies.size() or m.has("gone"): continue
			var p: Vector3 = s.f * (m.at as Vector3); var clip: String = m.clip; if wet and clip in ["wait", "look", "chat", "act_film", "act_clap"] and crowd.has_clip(m.body, "umbrella"): clip = "umbrella"
			crowd.add(m.body, m.col, p, s.yaw + m.yaw, crowd.row(m.body, clip, m.get("when", _t + m.phase), m.col), 0.0, 0.0, p.distance_to(eye), clip == "umbrella", 0x40000000 + (int(s.seed) & 0xfffff) * 64 + who)
## A thing in somebody's hands: f(left, right) -> Transform3D in the person's frame.
func _held(s: Dictionary, n: Node3D, m: Dictionary, f: Callable) -> void:
	var c := people.crowd; var clip: Dictionary = c.bodies[m.body].clips.get(m.clip, {}) if m.body < c.bodies.size() else {}; n.visible = clip.has("grip") and (clip.grip[0] as Array).size() >= 6      # both hands known: only in motions made for holding things
	if not n.visible: return
	var at: float = fposmod(m.get("when", _t + m.phase) * float(clip.fps), float(clip.frames)); var a: Array = clip.grip[int(at)]
	n.transform = (s.f as Transform3D) * Transform3D(Basis(Vector3.UP, m.yaw), m.at) * (f.call(Vector3(a[0], a[1], a[2]), Vector3(a[3], a[4], a[5])) as Transform3D)

class NoCar extends Node3D:             # where the vehicles are not built (tests)
	func drive(_s: Dictionary, _d: float) -> void: pass
	func _put(_k: String, _v: Vector4) -> void: pass
func _car(s: Dictionary, kind: String, at: Vector3, yaw: float, paint: Variant = null, state := {}) -> Node3D:
	var c: Node3D = NoCar.new()
	if FileAccess.file_exists(TrafficCar.DIR + "traffic.json"): c.free(); c = TrafficCar.new(); c.kinds = PackedStringArray([kind])
	add_child(c); s.nodes.append(c); var id: int = s.r.randi() & 0x7fffff; var st := {"id": id, "seed": id, "speed": 0.0, "night": 0.0, "wetness": ctx.wetness}; st.merge(state, true); s.cars.append([c, at, yaw, st, paint]); return c
func _hold(s: Dictionary, n: int) -> Array:                     # the bays, in the frame of the show, first (rearmost) to last
	var f: Vector3 = -(s.b as Basis).z; var row := bay_row(_bays, _bay_near, s.bay, f).slice(0, n); var out := []; s.p = _bays[row[0]]; s.shut[0] = s.p
	for i: int in row: parked.hold(i); s.held.append(i); out.append((s.b as Basis).inverse() * (_bays[i] - s.p))
	return out

# ---------------------------------------------------------------- shows
func _open_police_stop(s: Dictionary) -> void:                  # frame: forward -z, kerb +x
	var at := [Vector3.ZERO, Vector3(0, 0, -7.5)]; if s.kind == BAY: at = _hold(s, 3); at = [at[0], at[-1] if absf(at[-1].z) < 9.5 else at[1]]
	s.shut = [s.p, 2.2]; var kinds := ["roadster", "gt", "sedan", "suv", "wedge"]; _car(s, kinds[s.r.randi() % 5], at[1], 0.0, null, {"night": ctx.night, "hazard": true, "indicator": 2})
	var c := _car(s, "suv", at[0], 0.0, Vector4(0.010, 0.011, 0.013, 0.1), {"night": ctx.night, "lights": true}); s.police = c
	CastStreet.police_sides(c)
	var side: Vector3 = at[1] + Vector3(1.42, 0, 0.35); s.officer = _man(s, side, _to(side, at[1] + Vector3(0, 0, 0.1)), "act_write", "trousers", POLICE)
	if s.r.randf() < 0.6: var q: Vector3 = at[0] + Vector3(1.55, 0, -2.6); _man(s, q, _to(q, side) + 0.2, "hips", "trousers", POLICE)
	# caps
	s.caps = []; for m: Dictionary in s.men: s.caps.append(_cap(s))
func _cap(s: Dictionary) -> MeshInstance3D: var m := _thing(s, "cap", Vector3.ZERO, 0.0, false); m.visible = people.crowd.roles.get("police", []).is_empty(); return m      # the officer of the cast wears his own
func _run_police_stop(s: Dictionary, _d: float) -> void:
	var c: Node3D = s.police
	if not s.has("bar"):
		var h: float = float(c._now.info.H) if c.get("_now") is Dictionary and c._now.has("info") else 1.75; s.bar = _thing(s, "lightbar"); s.bar.remove_meta("at"); s.bar.reparent(c, false); s.bar.position = Vector3(0, h + 0.03, 0.15); s.glow = CastFx.Points.new(12); c.add_child(s.glow); s.lamp = _lamp(s, Vector3.ZERO, Color.WHITE, 0.0, 22.0); s.lamp.remove_meta("at"); s.lamp.reparent(c, false); s.lamp.position = Vector3(0, h + 0.4, 0.15); s.y = h + 0.09
	var a := fmod(_t * 1.7, 1.0); var red := a < 0.5; var on := fmod(a * 6.0, 1.0) < 0.55; var k: float = 1.0 + 1.5 * ctx.night
	for i in 12: s.glow.put(i, Vector3((i % 6 - 2.5) * 0.2, s.y, 0.15 + (0.19 if i < 6 else -0.19)), 0.38 if on and (i % 6 < 3) == red else 0.0001, (Color(5, 0.16, 0.10) if i % 6 < 3 else Color(0.14, 0.4, 6)) * k)
	s.lamp.light_color = Color(1, 0.08, 0.05) if red else Color(0.1, 0.3, 1.0); s.lamp.light_energy = (0.15 + 2.0 * ctx.night) if on else 0.0
	for i in s.men.size(): if s.men[i].has("gone"): s.caps[i].visible = false; continue
	for i in s.men.size(): var m: Dictionary = s.men[i]; var tall: float = people.crowd.bodies[m.body].height if not people.crowd.bodies.is_empty() else 1.75; s.caps[i].transform = (s.f as Transform3D) * Transform3D(Basis(Vector3.UP, m.yaw) * Basis(Vector3.RIGHT, -0.22 if m.clip == "act_write" else 0.0), m.at + Vector3(0, tall - 0.075, 0) + Basis(Vector3.UP, m.yaw) * Vector3(0, 0, -0.045 if m.clip == "act_write" else -0.01))

func _open_busker(s: Dictionary) -> void:
	var mid := Vector3(0, 0, -0.35 if s.kind == WALL else 0.0); var u: float = s.r.randf(); s.play = "guitar" if u < 0.42 else "sax" if u < 0.72 else "drum"
	s.man = _man(s, mid, s.r.randf_range(-0.2, 0.2), "act_" + s.play, "trousers" if s.play != "drum" else "shorts"); _thing(s, "case", mid + Vector3(0.15, 0, -1.35), PI + s.r.randf_range(-0.2, 0.2))
	if s.play == "drum": _thing(s, "drums", mid, s.man.yaw); _thing(s, "stool", mid + Basis(Vector3.UP, s.man.yaw) * Vector3(0, 0, 0.12), s.man.yaw)
	else: s.hand = _thing(s, s.play, Vector3.ZERO); s.hand.remove_meta("at"); _thing(s, "amp", mid + Vector3(-0.95, 0, 0.15), PI + 0.3)
	_ring(s, mid + Vector3(0, 0, -0.2), 2.5, 3 + s.r.randi() % (3 if s.kind == WALL else 7), ["act_film", "act_clap", "act_clap", "look", "crossed", "chat"], 0.95)
func _run_busker(s: Dictionary, _d: float) -> void:
	if s.play == "guitar": _held(s, s.hand, s.man, _as_guitar)
	elif s.play == "sax": _held(s, s.hand, s.man, _as_sax)
static func _as_guitar(l: Vector3, r: Vector3) -> Transform3D: var x := (l - r).normalized(); var z := Vector3(0, 0.12, 1.0); z = (z - x * z.dot(x)).normalized(); return Transform3D(Basis(x, z.cross(x), z), r - x * 0.04 + z * 0.085)
static func _as_sax(l: Vector3, r: Vector3) -> Transform3D: var y := (l - r).normalized(); y = Vector3(y.x * 0.5, maxf(y.y, 0.5), y.z * 0.5).normalized(); var x := y.cross(Vector3(0, 0, 1)).normalized(); return Transform3D(Basis(x, y, x.cross(y)), (l + r) * 0.5 + Vector3(0, 0.02, 0.0))

func _open_dancers(s: Dictionary) -> void:
	var mid := Vector3(0, 0, -0.6 if s.kind == WALL else 0.0); _thing(s, "speaker", mid + Vector3(-1.9, 0, 0.5), PI + 0.5); _thing(s, "case", mid + Vector3(1.0, 0, -1.3), PI + 0.2)
	for k in 2: _man(s, mid + Vector3(0.45 * (1 if k else -1), 0, 0.15 * (1 if k else -1)), PI / 2 * (1 if k else -1), "act_dance", "skirt" if k else "trousers"); s.men[-1].phase = 0.0 if k else 1.33
	s.pair = s.men.slice(0, 2); _ring(s, mid, 2.7, 5 + s.r.randi() % 6, ["act_clap", "act_clap", "act_film", "look", "act_dance"], 0.9)
func _run_dancers(s: Dictionary, _d: float) -> void:            # they turn about each other
	var a: float = _t * 0.55; var c: Vector3 = (s.pair[0].at + s.pair[1].at) * 0.5
	for k in 2: var o := Vector3(cos(a + PI * k), 0, sin(a + PI * k)) * 0.46; s.pair[k].at = c + o; s.pair[k].yaw = _to(o, Vector3.ZERO)

# ---- volleyball: a rally of six touches, over and over, each with real flight between (g = 9.81)
const TOUCH := [0.0, 1.30, 2.50, 3.10, 4.40, 5.60]; const ROUND := 6.2; const KINDS := ["act_dig", "act_set", "act_spike"]; const HIT := [0.45, 0.50, 0.62]; const LONG := [1.1, 1.1, 1.3]
static func _rnd(a: int, b: int, c: int) -> float: return fposmod(sin(float(a) * 12.9898 + float(b) * 78.233 + float(c) * 37.719) * 43758.5453, 1.0)
static func touch_time(i: int) -> float: return floorf(i / 6.0) * ROUND + TOUCH[posmod(i, 6)]
## Where the ball is hit the i-th time.
static func touch(sd: int, i: int) -> Vector3:
	var half := posmod(i, 6) / 3; var side := -1.0 if half == 0 else 1.0; var g := floori(i / 3.0); var z := (_rnd(sd, g, 1) - 0.5) * 4.2
	match posmod(i, 3):
		0: return Vector3(side * lerpf(3.8, 5.4, _rnd(sd, g, 2)), 0.78, z)
		1: return Vector3(side * lerpf(1.5, 2.1, _rnd(sd, g, 3)), 2.05, z * 0.35)
	return Vector3(side * 0.95, 2.88, z * 0.35 + (-0.9 if z < 0.0 else 0.9))      # on the side the digger comes from: he runs past his setter, not through him
static func ball_at(sd: int, t: float) -> Vector3:
	var i := floori(t / ROUND) * 6; while touch_time(i + 1) <= t: i += 1
	var a := touch(sd, i); var b := touch(sd, i + 1); var T := touch_time(i + 1) - touch_time(i); var u := (t - touch_time(i)) / T; return a.lerp(b, u) + Vector3(0, 0.5 * 9.81 * T * T * u * (1.0 - u), 0)
## Who plays the i-th ball: 0, 1 on the left, 2, 3 on the right. The digger also strikes.
static func player_of(sd: int, i: int) -> int:
	var g := floori(i / 3.0); var d := int(_rnd(sd, g, 1) > 0.5)      # whoever stands on that side of the court digs
	return (0 if posmod(i, 6) < 3 else 2) + (d if posmod(i, 3) != 1 else 1 - d)
static func _stand(sd: int, i: int) -> Vector3: var p := touch(sd, i); var k := posmod(i, 3); var s := signf(p.x); return Vector3(p.x + s * [0.42, 0.10, 0.38][k], 0, p.z)
## [place, yaw, clip, time in the clip or metres run, speed] of player n at time t.
static func player_at(sd: int, n: int, t: float) -> Array:
	var i := floori(t / ROUND) * 6 - 7; var none := -(1 << 30); var last := none; var next := none
	for k in range(i, i + 22):
		if player_of(sd, k) != n: continue
		if touch_time(k) - HIT[posmod(k, 3)] <= t: last = k
		elif next == none: next = k
	var side := -1.0 if n < 2 else 1.0; var home := Vector3(side * 4.3, 0, (1.7 if n % 2 else -1.7)); var a := home; var from := t - 9.0; var face := PI / 2 * side      # towards the net
	if last != none:
		var k := posmod(last, 3); var t0: float = touch_time(last) - HIT[k]; a = _stand(sd, last); from = t0 + LONG[k]
		if t < from: return [a, _to(a, Vector3(0, 0, touch(sd, last + 1).z)), KINDS[k], t - t0, 0.0]
	var b := home; var until := from + 1.6
	if next != none: until = touch_time(next) - HIT[posmod(next, 3)]; var b1 := _stand(sd, next); b = b1 if until - from < 2.9 or t > until - 1.3 else home; if b == b1 and until - from >= 2.9: a = home; from = until - 1.3
	if b == home: until = from + 1.5
	var u := clampf((t - from) / maxf(until - 0.12 - from, 0.2), 0.0, 1.0); var e := u * u * (3.0 - 2.0 * u); var dist := a.distance_to(b); var v := dist * 6.0 * u * (1.0 - u) / maxf(until - 0.12 - from, 0.2); var p := a.lerp(b, e)
	if v > 0.9: return [p, _to(a, b), "act_run", dist * e, v]
	return [p, face, "act_ready", t, v]

func _open_volleyball(s: Dictionary) -> void:
	_thing(s, "court"); s.ball = _thing(s, "ball"); s.ball.remove_meta("at"); s.play = []
	var q := QuadMesh.new(); q.size = Vector2(7.8, 0.92); var n := MeshInstance3D.new(); n.mesh = q; var mat := ShaderMaterial.new(); mat.shader = load("res://cast/shaders/net.gdshader"); mat.set_shader_parameter("mesh", 0.1); mat.set_shader_parameter("span", Vector2(7.8, 0.92)); n.material_override = mat; n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; n.visibility_range_end = 120.0; add_child(n); s.nodes.append(n); n.set_meta("at", Transform3D(Basis(Vector3.UP, PI / 2), Vector3(0, 1.91, 0)))
	for k in 4: s.play.append(_man(s, Vector3.ZERO, 0.0, "act_ready", "shorts"))
	for k in 2 + s.r.randi() % 4: var p := Vector3(-3.0 + k * 1.2 + s.r.randf() * 0.4, 0, 5.2 + s.r.randf() * 0.5); _man(s, p, s.r.randf_range(-0.4, 0.4), ["look", "act_clap", "act_film", "hips", "wait"][s.r.randi() % 5])
	for k in s.r.randi() % 3: _man(s, Vector3(-0.8 + k * 0.7, 0.02, 6.0), s.r.randf_range(-0.2, 0.2), "sit_sit")
func _run_volleyball(s: Dictionary, _d: float) -> void:
	s.ball.transform = (s.f as Transform3D) * Transform3D(Basis(Vector3(0.6, 0.2, 0.77).normalized(), _t * 7.0), ball_at(s.seed % 1000, _t + 600.0))
	for k in 4: var q := player_at(s.seed % 1000, k, _t + 600.0); var m: Dictionary = s.play[k]; m.at = q[0]; m.yaw = lerp_angle(m.yaw, q[1], 0.25); m.clip = q[2]; m.when = q[3]

func _open_film_shoot(s: Dictionary) -> void:                   # the camera looks along the front of the place, so both sides are seen from the road
	var wall: bool = s.kind == WALL; var z := -0.55 if wall else 0.0; var k := 0.7 if wall else 1.0; var star := Vector3(1.9 * k, 0, z)
	s.a = _man(s, star + Vector3(0.0, 0, -0.35 * k), PI / 2 + 0.5, "chat", "trousers"); s.b2 = _man(s, star + Vector3(0.1, 0, 0.55 * k), PI / 2 - 0.4, "chat", "skirt")
	var cam := Vector3(-1.3, 0, z); _thing(s, "camera", cam, -PI / 2); _man(s, cam + Vector3(-0.62, 0, 0.05), -PI / 2, "act_camera", "trousers", CREW)
	var bm := Vector3(0.45, 0, z + (0.35 if wall else 1.5)); s.boom_man = _man(s, bm, _to(bm, star), "act_boom", "trousers", CREW); s.hand = _thing(s, "boom"); s.hand.remove_meta("at")
	var sb := Vector3(0.6, 0, z - 1.25 * k); _thing(s, "softbox", sb, _to(sb, star)); var hm := Vector3(3.9 * k, 0, z + (0.2 if wall else 1.8)); _thing(s, "lamp", hm, _to(hm, star))
	if not wall: _thing(s, "chair_dir", Vector3(-2.6, 0, 1.2), -PI / 2); _man(s, Vector3(-2.6, 0.02, 1.2), -PI / 2, "sit_sit", "shorts"); _thing(s, "cart", Vector3(-1.9, 0, 1.75), -PI / 2); _thing(s, "cases", Vector3(-3.6, 0, -0.9), 0.3); for q in 3: _man(s, Vector3(-3.4 + q * 0.8, 0, 2.6 + s.r.randf() * 0.5), _to(Vector3(-3.4 + q * 0.8, 0, 2.6), star), ["crossed", "phone", "hips"][q], "", CREW if q else -1)
	else: _thing(s, "cases", Vector3(-3.2, 0, z + 0.15), 0.0); _man(s, Vector3(-2.4, 0, z - 0.7), _to(Vector3(-2.4, 0, z - 0.7), star), "crossed", "", CREW)
	_thing(s, "cones", Vector3(3.6 * k, 0, z - 2.0 * k))
	if not wall: _thing(s, "cones", Vector3(-3.6, 0, -2.0))
	s.key = _lamp(s, star + Vector3(-0.8, 2.3, -0.7), Color(1.0, 0.92, 0.82), 0.0, 9.0); s.shut[1] = 4.6
func _run_film_shoot(s: Dictionary, _d: float) -> void:
	_held(s, s.hand, s.boom_man, _as_boom)
	s.key.light_energy = 3.2 * ctx.night

static func _as_boom(l: Vector3, r: Vector3) -> Transform3D: var z := r - l; z = z if z.z >= 0.0 else -z; z = Vector3(z.x * 0.3, clampf(z.y, -0.1, 0.05), maxf(z.z, 0.3)).normalized(); var x := Vector3.UP.cross(z).normalized(); return Transform3D(Basis(x, z.cross(x), z), (l + r) * 0.5)

func _open_photo_shoot(s: Dictionary) -> void:
	var m := Vector3(0, 0, -0.3 if s.kind == WALL else 0.4); var star := _man(s, m, -0.4, "hips" if s.r.randf() < 0.5 else "act_dance", "skirt"); star.phase = 0.0; var c := m + Vector3(-1.7 if s.kind == WALL else -1.5, 0, 0.0 if s.kind == WALL else -1.7); _man(s, c, _to(c, m), "act_film", "shorts"); star.yaw = _to(m, c) + 0.3
	var q := m + Vector3(1.15, 0, -0.55); s.hold = _man(s, q, _to(q, m), "act_boom", "trousers", CREW); s.hand = _thing(s, "reflector"); s.hand.remove_meta("at"); _thing(s, "stool", m + Vector3(-2.4, 0, 0.1), 0.4); _man(s, m + Vector3(-2.5, 0, -0.6), _to(m + Vector3(-2.5, 0, -0.6), m), "phone")
	if s.kind != WALL: _thing(s, "softbox", m + Vector3(1.6, 0, 1.0), _to(m + Vector3(1.6, 0, 1.0), m))
func _run_photo_shoot(s: Dictionary, _d: float) -> void: _held(s, s.hand, s.hold, func(l: Vector3, r: Vector3) -> Transform3D: return Transform3D(Basis(Vector3.RIGHT, 0.35), (l + r) * 0.5 + Vector3(0, 0.05, -0.05)))

func _open_wedding(s: Dictionary) -> void:                      # the sea behind the arch: the arch stands on the far side, guests with their backs to the road
	_thing(s, "arch", Vector3(0, 0, 4.0), PI); _thing(s, "chairs", Vector3(0, 0, 4.0), PI); var k := 0
	for x: float in [-0.42, 0.42]: _man(s, Vector3(x, 0.02, 3.35), PI / 2 * signf(x), "act_vows", "skirt" if x < 0.0 else "trousers", BRIDE if x < 0.0 else SUIT)
	_man(s, Vector3(0, 0.02, 4.15), 0.0, "act_write", "trousers", SUIT); _thing(s, "dress", Vector3(-0.42, 0.02, 3.35), -PI / 2)
	for q: Vector2 in CastProps.wedding_seats():
		k += 1; if s.r.randf() > 0.86: continue
		var m := _man(s, Vector3(-q.x, 0.03, 4.0 - q.y), PI, "sit_sit", "skirt" if s.r.randf() < 0.45 else "trousers"); if s.r.randf() < 0.45 and people.crowd.bodies.size() > 0 and not people.crowd.bodies[m.body].female: m.body = _who(s, "trousers", SUIT)
	for x: float in [-1.7, 1.7, 2.3]: _man(s, Vector3(x, 0.0, 3.6 + absf(x) * 0.12), _to(Vector3(x, 0, 3.6), Vector3(0, 0, 3.4)), "wait", "skirt" if x < 0.0 else "trousers", -1 if x < 0.0 else SUIT)
	_man(s, Vector3(-3.6, 0, 0.6), _to(Vector3(-3.6, 0, 0.6), Vector3(0, 0, 3.4)), "act_film", "trousers", CREW)

func _open_food_truck(s: Dictionary) -> void:
	var look: int = s.seed % 3; var b := Vector3.ZERO; var yaw := PI / 2       # beside the road: the hatch (+x of the van) faces it
	if s.kind == BAY: var at := _hold(s, 2); b = (at[0] + at[1]) * 0.5; yaw = 0.0
	var fr := Transform3D(Basis(Vector3.UP, yaw), b if s.kind == BAY else Vector3(0, 0, 1.4)); _thing(s, "truck%d" % look, fr.origin, yaw); s.shut = [s.p, 2.0 if s.kind == BAY else 5.6]
	var put := func(p: Vector3, ry: float, clip: String, who := "", dress := -1) -> Dictionary: return _man(s, fr * p, yaw + ry, clip, who, dress)
	s.cook = put.call(Vector3(0.62, 0.76, 0.35), -PI / 2, "act_serve", "trousers", COOK); put.call(Vector3(-0.15, 0.76, -0.75), PI / 2 + 0.3, "act_serve", "trousers", COOK)
	for k in 3 + s.r.randi() % 5: put.call(Vector3(1.95 + 0.12 * sin(k * 2.1), 0, 0.5 + k * 0.78 + s.r.randf() * 0.2), (0.0 if k else PI / 2) + s.r.randf_range(-0.25, 0.25), ["phone", "wait", "pockets", "chat", "look"][s.r.randi() % 5] if k else "coffee")
	if s.kind != BAY:
		for k in 2: var c := Vector3(3.6, 0, -2.0 - k * 1.9); var g: Vector3 = fr * c; _thing(s, "table", g); for j in 2 + s.r.randi() % 2: var a: float = j * 2.1 + s.r.randf(); var e := g + Vector3(cos(a), 0, sin(a)) * 0.72; _man(s, e, _to(e, g), "chat")
	var bl := _thing(s, "bulbs", Vector3.ZERO, 0.0, false); bl.set_meta("at", Transform3D(Basis(Vector3.UP, yaw + PI / 2) * Basis.from_scale(Vector3(0.92, 0.7, 1)), fr * Vector3(1.13, 2.98, 0.62)))
	s.lamp = _lamp(s, fr * Vector3(1.7, 2.35, 0.05), Color(1.0, 0.74, 0.46), 0.0, 8.0)
	var f := CastFx.cloud({"color": Color(0.9, 0.9, 0.9), "size": 1.0, "grow": 4.0, "life": 2.6, "n": 9, "speed": Vector3(0, 0.9, 0), "spread": 18.0, "alpha": 0.10, "reach": 6.0}); add_child(f); s.nodes.append(f); f.set_meta("at", Transform3D(Basis.IDENTITY, fr * Vector3(-0.6, 3.3, 0.4)))
func _run_food_truck(s: Dictionary, _d: float) -> void: s.lamp.light_energy = 2.4 * smoothstep(0.05, 0.6, ctx.night)

func _row_of_cars(s: Dictionary, kinds: Array, folk: int) -> void:
	var at := _hold(s, 3); var k := 0
	for p: Vector3 in at: _car(s, kinds[(s.seed + k) % kinds.size()], p, s.r.randf_range(-0.02, 0.02)); k += 1
	for j in folk: var p: Vector3 = at[s.r.randi() % at.size()] + Vector3(1.55 + s.r.randf() * 0.5, 0, s.r.randf_range(-2.4, 2.4)); _man(s, p, _to(p, p + Vector3(-1, 0, s.r.randf_range(-0.5, 0.5))), ["act_film", "act_film", "look", "chat", "crossed", "hips"][s.r.randi() % 6])
	s.shut = [s.p + (s.b as Basis) * (at[-1] * 0.5 + Vector3(1.6, 0, 0)), 1.4]
func _open_exotics(s: Dictionary) -> void:
	_row_of_cars(s, ["concept", "wedge", "gt", "tourer"], 4 + s.r.randi() % 4)
	if ctx.night > 0.3: var p: Vector3 = Vector3(2.9, 0, 3.2); _thing(s, "podium", p, -PI / 2); _man(s, p + Vector3(0.75, 0, 0), PI / 2, "wait", "trousers", SUIT)      # hotel drive: the car keepers' desk
func _open_classics(s: Dictionary) -> void: _row_of_cars(s, ["cruiser", "classic", "cruiser", "cruiser"], 3 + s.r.randi() % 4)

func _open_yoga(s: Dictionary) -> void:
	_thing(s, "mats", Vector3.ZERO, 0.0, false); var ph: float = s.r.randf() * 10.0
	for q: Vector2 in CastProps.yoga_places(): if s.r.randf() < 0.9: var m := _man(s, Vector3(q.x, 0.015, q.y), PI + s.r.randf_range(-0.05, 0.05), "act_yoga", "trousers" if s.r.randf() < 0.6 else "shorts"); m.phase = ph + s.r.randf_range(-0.35, 0.35)
	_man(s, Vector3(0, 0, 3.6), 0.0, "act_yoga", "trousers").phase = ph + 0.4

func _open_market(s: Dictionary) -> void:                       # front tables towards the road
	_thing(s, "market", Vector3(0, 0, 0.8), PI)
	for t in 5:
		var x := (t - 2) * 3.35; _man(s, Vector3(x + s.r.randf_range(-0.5, 0.5), 0, 0.6), 0.0, "act_serve" if t % 2 else "wait", "", COOK if t % 2 else -1)
		for k in 1 + s.r.randi() % 3: var p := Vector3(x + s.r.randf_range(-1.2, 1.2), 0, -1.35 - s.r.randf() * 0.7); _man(s, p, PI + s.r.randf_range(-0.5, 0.5) if s.r.randf() < 0.7 else s.r.randf_range(-1.4, 1.4), ["look", "chat", "wait", "phone", "coffee"][s.r.randi() % 5])
	s.shut[1] = 8.8

func _open_beach_party(s: Dictionary) -> void:
	_thing(s, "decks", Vector3(0, 0, 2.6), PI); for x: float in [-2.9, 2.9]: _thing(s, "speaker", Vector3(x, 0, 2.2), PI)
	_man(s, Vector3(0, 0, 3.4), 0.0, "act_serve", "", CREW); for k in 2: _thing(s, "bulbs", Vector3(-3.0 + k * 6.0, 3.0, 1.2), 0.0, false)
	for x: float in [-6.0, 0.0, 6.0]: _thing(s, "pole", Vector3(x, 0, 1.2))
	for k in 20 + s.r.randi() % 10: var p := Vector3(s.r.randf_range(-4.4, 4.4), 0, s.r.randf_range(-3.6, 1.2)); var m := _man(s, p, _to(p, Vector3(0, 0, 2.6)) + s.r.randf_range(-0.9, 0.9), ["act_dance", "act_dance", "act_dance", "act_clap", "act_film", "chat"][s.r.randi() % 6]); if m.clip == "act_dance": m.phase = s.r.randi() % 3 * 0.667
	s.lamp = _lamp(s, Vector3(0, 2.6, 1.0), Color(1.0, 0.45, 0.6), 0.0, 10.0)
func _run_beach_party(s: Dictionary, _d: float) -> void: s.lamp.light_energy = 2.2 * ctx.night; s.lamp.light_color = [Color(1.0, 0.25, 0.5), Color(0.25, 0.5, 1.0), Color(1.0, 0.6, 0.25)][int(_t * 1.0) % 3]

# ---------------------------------------------------------------- the patrol car's side: white doors, a blue sweep and the word, drawn with round strokes, smooth at any size
## Blue band and letters on both flanks of a police car: two decals.
static func police_sides(c: Node3D) -> bool:
	_lock.lock(); var t: Texture2D = _mesh.get("livery"); _lock.unlock()
	if t == null: t = livery(); _lock.lock(); _mesh.livery = t; _lock.unlock()
	for x: float in [-1.0, 1.0]: var d := Decal.new(); d.texture_albedo = t; d.size = Vector3(3.3, 0.9, 1.05); d.basis = Basis(Vector3(0, 0, -x), Vector3(x, 0, 0), Vector3(0, -1, 0)); d.position = Vector3(x * 0.88, 0.83, 0.12); d.upper_fade = 0.0001; d.lower_fade = 0.0001; d.normal_fade = 0.35; d.distance_fade_enabled = true; d.distance_fade_begin = 90.0; c.add_child(d)
	return true
static func livery() -> Texture2D:
	var W := 1024; var H := 326; var im := Image.create_empty(W, H, true, Image.FORMAT_RGBA8); var px := 1024.0 / 3.3; var word := []; var x := 0.0
	var glyph := {"P": [[0, 0, 0, 1], [0, 1, .38, 1], [.38, 1, .56, .86], [.56, .86, .56, .62], [.56, .62, .38, .48], [.38, .48, 0, .48]], "O": [[.16, 0, .42, 0], [.42, 0, .58, .18], [.58, .18, .58, .82], [.58, .82, .42, 1], [.42, 1, .16, 1], [.16, 1, 0, .82], [0, .82, 0, .18], [0, .18, .16, 0]], "L": [[0, 1, 0, 0], [0, 0, .5, 0]], "I": [[0, 0, 0, 1]], "C": [[.58, .8, .42, 1], [.42, 1, .16, 1], [.16, 1, 0, .82], [0, .82, 0, .18], [0, .18, .16, 0], [.16, 0, .42, 0], [.42, 0, .58, .2]], "E": [[.52, 1, 0, 1], [0, 1, 0, 0], [0, 0, .52, 0], [0, .52, .42, .52]]}
	var wide := {"P": .56, "O": .58, "L": .5, "I": 0.0, "C": .58, "E": .52}
	for ch: String in ["P", "O", "L", "I", "C", "E"]:
		for g: Array in glyph[ch]: word.append([Vector2(g[0] + x, g[1]), Vector2(g[2] + x, g[3])])
		x += wide[ch] + .34
	x -= .34; var tall := 0.24; var x0 := 1.68 - x * tall * 0.5; var y0 := 0.45
	for j in H:
		for i in W:
			var p := Vector2(i / px, (H - j) / px); var c := Color(0.90, 0.90, 0.88, 0.0); var aa := px
			var door := minf(minf(p.x - 0.95, 2.42 - p.x), minf(p.y - 0.02, 0.76 - p.y)); c.a = clampf(door * aa + 0.5, 0.0, 1.0)
			var mid := 0.20 + 0.10 * smoothstep(0.2, 3.1, p.x); var band := 0.075 - absf(p.y - mid); var bl := clampf(band * aa + 0.5, 0.0, 1.0); c = Color(0.03, 0.12, 0.42, 1.0).lerp(c, 1.0 - bl) if bl > 0.0 else c; if bl > 0.0: c.a = maxf(c.a, bl)
			var thin := clampf((0.012 - absf(p.y - mid - 0.115)) * aa + 0.5, 0.0, 1.0); if thin > 0.0: c = c.lerp(Color(0.72, 0.55, 0.15, 1.0), thin)
			var q := (p - Vector2(x0, y0)) / tall
			if q.x > -0.3 and q.x < x + 0.3 and q.y > -0.3 and q.y < 1.3:
				var d := 1e9
				for l: Array in word: d = minf(d, q.distance_to(Geometry2D.get_closest_point_to_segment(q, l[0], l[1])))
				var ink := clampf((0.095 - d) * tall * aa + 0.5, 0.0, 1.0); c = c.lerp(Color(0.02, 0.06, 0.22, 1.0), ink)
			im.set_pixel(i, j, c)
	im.generate_mipmaps(); return ImageTexture.create_from_image(im)
