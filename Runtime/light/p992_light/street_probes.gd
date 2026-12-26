class_name P992StreetProbes
extends Node3D
## Bounce light and reflections of the street: a chain of reflection probes that travels along the route.
## Chosen by test against a path tracer (see API.md, "Global light"). One probe is drawn at a time, far ahead, and cross-faded, so nothing pops.
## Call update() every frame, shift() when the world origin moves, cut() after a jump.
## Pictures are taken one face a frame (probe_eye.gd); each says how far the houses stand, and the box that bends the reflection to the street is as wide as the street.
## The Porsche has a probe of its own: taken at its height, box exactly between the houses, so that what passes slides over the paint at the right speed.

@export var spacing := 30.0          ## metres between probes
@export var ahead := 6               ## stations in front of the car
@export var behind := 1
@export var width := 64.0            ## covers the facades on both sides
@export var height := 4.0            ## of the capture point above the road
@export var hide_layers := 2         ## render layers left out (car and traffic)
@export var hide_people := 0x3000    ## and the people (core/shadow_plan.gd): standing still in a mirror for seconds, they look like ghosts
@export var refresh_s := 20.0        ## a probe older than this is redrawn when nothing else waits (standing at a red light); with a light rig above it only when the light has changed
@export var mirror := true           ## one half-size planar shop front; only at high / photo / ultra unless P992_GLASS_MIRROR=1
@export var car_step := -1.0         ## metres between two pictures for the car's own probe; 0 = none, -1 = by quality (CAR_STEP)
@export var spread := false          ## true (P992_PROBE=spread): one face a frame, measured walls, a probe for the car. false: the engine draws all six faces in one frame, as before

var later := false                   ## a tile is coming in or the sea takes its mirror picture: no new picture in this frame. Stations are drawn 180 m ahead, so there is time
var just := false                    ## a picture was asked for in this frame (without `spread` that is all six faces at once): nothing else heavy should be

const BLEND := 9.0
const COOK_FRAMES := 10              # one frame for the box (or the six faces: the engine draws them all at once), then the blurred copies, one a frame. Do not start a second probe before this.
const MOST := 12                     # probes ever made. Each keeps about 10 MB of the engine's atlas; project.godot (reflection_count) has room for these and one of the passages. More than fit would not be drawn at all.
const MIRROR_LAYER := 1 << 19        # chosen front, hidden from its own mirror camera only (visual layer 20)
const CAR_STEP := {"test": 12.0, "low": 0.0, "medium": 30.0, "high": 14.0, "photo": 9.0}      # worked out in a street of blocks (test/mirror_plan.py): the lacquer is wrong by .041 of white without a probe of its own, by .012 / .010 / .009 with one, and only with one it moves as the true reflection does
const CAR_HEIGHT := 1.0
const HALF := 27.0                   # half the length of a station's box

var _live := {}                      # station -> {p, age, fade, light}
var _old: Array = []                 # fading out: {p, fade}
var _car: Array = []                 # pictures for the car, newest first: {p, fade, s, age, light}
var _free: Array[ReflectionProbe] = []
var _job := {}                       # being photographed: {station or car, s, at, ready}
var _cook := {}                      # being blurred: {p, station or car, s, wait, light}
var _eye: P992ProbeEye
var _warm: ReflectionProbe
var _warm_n := 0
var _serial := 0
var _speed := 0.0
var _env_mirror := OS.get_environment("P992_GLASS_MIRROR")
var _env_glass := OS.get_environment("P992_GLASS")
var _made := 0
var _travel := 0.0
var _last := Vector3.INF
var _vp: SubViewport
var _mcam: Camera3D
var _menv: Environment
var _host: MeshInstance3D
var _host_layers := 1
var _orig_mat: Material
var _gmat: ShaderMaterial
var _plane := Vector4()
var _pick := 0.0
var _scan := 0
var _mirroring := false
var _flattened := false
var _wins: Array[MeshInstance3D] = []

func _init() -> void:
	if OS.has_environment("P992_PROBE"): spread = OS.get_environment("P992_PROBE") == "spread"

func _seen() -> int: return 0xFFFFF & ~hide_layers & ~hide_people & ~P992Light.LAYER_EYE & ~MIRROR_LAYER

func _make() -> ReflectionProbe:
	var r := ReflectionProbe.new()
	r.max_distance = 220.0
	r.mesh_lod_threshold = 4.0
	r.box_projection = true          # the street stays stuck to the glass as the car moves between stations
	r.ambient_mode = ReflectionProbe.AMBIENT_ENVIRONMENT
	r.update_mode = ReflectionProbe.UPDATE_ONCE
	r.intensity = 0.001
	add_child(r); _made += 1
	return r

func cut() -> void:
	for s in _live: _free.append(_live[s].p)
	for o in _old + _car: _free.append(o.p)
	if not _cook.is_empty(): _free.append(_cook.p)
	for r in _free: r.visible = false
	_live.clear(); _old.clear(); _car.clear(); _cook = {}; _job = {}
	if _eye: _eye.stop()
	_last = Vector3.INF
	_glass_off()

## A probe that is moved is drawn again by the engine, now, wherever its box of pictures stands: those already up photograph the street itself this once.
func shift(d: Vector3) -> void:
	for l in _live.values() + _old + _car: l.p.enable_shadows = true; l.p.cull_mask = _seen()
	for c in get_children():
		if c is Node3D: c.position += d   # GlassMirror is a SubViewport, not a probe
	if _eye: _eye.moved(d)
	if not _job.is_empty(): _job.at.origin += d
	if not _cook.is_empty(): _cook.wait = COOK_FRAMES
	if _last != Vector3.INF: _last += d

## car: position now (drawing space). route: points ahead in drawing space, near to far (about every 10 m or finer is best).
func update(car: Vector3, route: PackedVector3Array, dt: float) -> void:
	if _last == Vector3.INF: _travel = 0.0; _speed = 0.0
	else:
		var went := minf(car.distance_to(_last), 60.0)
		_travel += went
		if dt > 0.0: _speed = lerpf(_speed, went / dt, minf(1.0, dt * 4.0))
	_last = car; just = false
	if not _warmed(car): return
	# Stations are fixed marks on the driven line, so a probe stays where it was drawn.
	var here := int(floor(_travel / spacing))
	for s in _live.keys():
		if s < here - behind:
			_old.append({"p": _live[s].p, "fade": 1.0}); _live.erase(s)
	if not _cook.is_empty():
		_cook.wait -= 1
		if _cook.wait <= 0: _done()
	if _job.is_empty() and not later:
		if _cook.is_empty() or spread and _cook.wait <= COOK_FRAMES - 2: _next(car, route, here)     # the box has been photographed: its six pictures may be painted over
	elif not _job.is_empty() and not _job.ready and _eye.step(): _job.ready = true
	if not _job.is_empty() and _job.ready and _cook.is_empty(): _place()
	for s in _live:
		var e: Dictionary = _live[s]
		e.age += dt
		e.fade = minf(1.0, e.fade + dt / 0.6)
		e.p.intensity = maxf(e.fade, 0.001)
	for o in _old.duplicate():
		if o.get("hold", 0.0) > 0.0: o.hold -= dt; continue
		o.fade -= dt / 0.6
		o.p.intensity = maxf(o.fade, 0.001)
		if o.fade <= 0.0: _drop(o.p); _old.erase(o)
	var full := false
	for c in _car.duplicate():
		if full: _drop(c.p); _car.erase(c); continue
		c.age += dt; c.fade = minf(1.0, c.fade + dt / fade_s(_speed)); c.p.intensity = maxf(c.fade, 0.001)
		full = c.fade >= 1.0
	_glass(dt)

## Seconds in which a new picture of the car takes over: over about nine metres, never slower than the next one comes.
static func fade_s(speed: float) -> float: return clampf(9.0 / maxf(speed, 0.1), 0.35, 0.8)

func _drop(p: ReflectionProbe) -> void: p.visible = false; _free.append(p)

## The engine throws away every probe picture when a probe that is drawn every frame turns up later (the tunnel's), unless the first of all was one.
func _warmed(car: Vector3) -> bool:
	if _warm_n > 4: return true
	if _warm_n == 0:
		_warm = ReflectionProbe.new(); _warm.update_mode = ReflectionProbe.UPDATE_ALWAYS; _warm.cull_mask = 0; _warm.size = Vector3(80, 80, 80); _warm.intensity = 0.001; _warm.ambient_mode = ReflectionProbe.AMBIENT_DISABLED; add_child(_warm)
	_warm.position = car; _warm_n += 1
	if _warm_n > 4: _warm.queue_free(); _warm = null
	return _warm_n > 4

func _step_m() -> float:
	if not spread: return 0.0
	var p := get_parent()
	if p and "enclosed" in p and p.enclosed > 0.95: return 0.0       # the tunnel brings its own
	return maxf(car_step if car_step >= 0.0 else CAR_STEP.get(_tier(), 14.0), 0.0)

## How bright the street is, to see that a picture is out of date. 0 = no light rig above.
func _light() -> float:
	var p := get_parent()
	if p == null or not ("sky_klux" in p and "sun_for_probes" in p): return 0.0
	return p.sky_klux.y + p.sun_for_probes.light_intensity_lux * 0.0005 + p.lamp_level * 0.01 + 1e-5

func _stale(e: Dictionary) -> bool:
	if e.light <= 0.0: return e.age > refresh_s
	return e.age > 5.0 and absf(log(_light() / e.light)) > 0.18 or e.age > 1e5

## What to photograph next: the nearest place without a picture, then the car's own, then the rest of the chain, then what the light has left behind.
func _next(car: Vector3, route: PackedVector3Array, here: int) -> void:
	if _made >= MOST and _free.is_empty(): return
	var want := -999999
	for s in range(here, here + ahead + 1):
		if not _live.has(s) and not (_cook.get("station", want) == s): want = s; break
	if want == -999999 or want > here + 1 or _car.is_empty() and not _cook.has("car"):      # the car first: until it has a picture it mirrors only the sky
		var step := _step_m(); var had: Dictionary = _car[0] if not _car.is_empty() else {}
		if _cook.has("car"): had = {"s": _cook.s, "light": _cook.light, "age": 0.0}
		if step > 0.0:
			step = maxf(step, _speed * 1.2)
			var s := _travel + (_speed * 0.6 + step * 0.5 if _speed > 0.5 else 0.0)      # its middle day is when the car passes the spot
			if had.is_empty() or s - had.s >= step or _stale(had):
				if _begin(car, route, s, CAR_HEIGHT, {"car": true}): return
	if want == -999999:
		var oldest := 0.0
		for s in _live:
			if s >= here and _stale(_live[s]) and _live[s].age > oldest: oldest = _live[s].age; want = s
	if want != -999999: _begin(car, route, want * spacing, height, {"station": want})

func _begin(car: Vector3, route: PackedVector3Array, s: float, up: float, job: Dictionary) -> bool:
	var at := _point(car, route, s - _travel)
	if not at[2]: return false
	var b := Basis()
	if absf(at[1].x) + absf(at[1].z) > 0.01: b = Basis.looking_at(Vector3(at[1].x, 0, at[1].z).normalized())
	job.merge({"s": s, "at": Transform3D(b, at[0] + Vector3.UP * up), "ready": not spread, "light": _light()}); _job = job
	if spread:
		if _eye == null: _eye = P992ProbeEye.new(); add_child(_eye)
		_eye.start(job.at, _seen())
	return true

static func _near(v: float, more: float, lo: float, hi: float) -> float: return hi if v < 0.0 else clampf(v + more, lo, hi)

## The box in the space of the picture: x from -a.x to b.x and so on. w: metres to the houses left, right, ahead, behind, above (-1 unknown).
static func box_of(w: PackedFloat32Array, for_car: bool, serial: int) -> Array:
	if not for_car: return [Vector3(_near(w[0], 8.0, 20.0, 32.0), 24.0, HALF), Vector3(_near(w[1], 8.0, 20.0, 32.0), 60.0, HALF)]
	var a := Vector3(_near(w[0], 0.0, 5.0, 45.0), CAR_HEIGHT + 0.4, 0); var b := Vector3(_near(w[1], 0.0, 5.0, 45.0), _near(w[4], 0.0, 4.0, 45.0), 0)
	# The engine sorts probes by size and its shader starts with the SMALLEST box; what that leaves over goes to the next. So every new picture of the car is a hair smaller than the one before and fades in on top.
	# (A station's box is smaller still, so stations are hidden from cars, see _place. Not switched while they stand: the engine draws a probe again when its mask changes.)
	var half := 130.0 - (serial % 2000) * 0.005; var x := (a.x + b.x) * 0.5; var y := (a.y + b.y) * 0.5; var z := 2.0 * sqrt(half * half - x * x - y * y)
	a.z = _near(w[2], 0.0, 75.0, 130.0); b.z = z - a.z
	return [a, b]

func _place() -> void:
	var p: ReflectionProbe = _free.pop_back() if not _free.is_empty() else _make()
	var own := _job.has("car"); var at: Transform3D = _job.at
	if spread:
		var c := box_of(_eye.place(), own, _serial); _serial += 1
		var mid: Vector3 = (c[1] - c[0]) * 0.5
		p.size = c[0] + c[1]; p.origin_offset = -mid; p.transform = at * Transform3D(Basis(), mid)
		p.cull_mask = P992ProbeEye.LAYER; p.enable_shadows = false
	else:
		p.size = Vector3(width, 110.0, HALF * 2.0); p.origin_offset = Vector3.ZERO; p.transform = at
		p.cull_mask = _seen(); p.enable_shadows = true          # without sun shadows the bounce is too strong in canyons
	p.blend_distance = 0.0 if own else BLEND
	p.reflection_mask = hide_layers if own else (0xFFFFF & ~hide_layers if _step_m() > 0.0 else 0xFFFFF)
	p.intensity = 0.001
	p.visible = true; just = true
	_cook = _job; _cook.p = p; _cook.wait = COOK_FRAMES; _job = {}

func _done() -> void:
	if _cook.has("car"): _car.push_front({"p": _cook.p, "fade": 0.0, "s": _cook.s, "age": 0.0, "light": _cook.light})
	else:
		var n: int = _cook.station
		if _live.has(n): _old.append({"p": _live[n].p, "fade": 1.0, "hold": 0.6})
		_live[n] = {"p": _cook.p, "age": 0.0, "fade": 0.0, "light": _cook.light}
	_cook = {}

func _point(car: Vector3, route: PackedVector3Array, d: float) -> Array:
	var a := car
	var left := d
	var dir := (route[0] - car) if route.size() > 0 else Vector3.FORWARD
	if d <= 0.0: return [car + dir.normalized() * d, dir, true]
	for q in route:
		var l := a.distance_to(q)
		if l > 0.01:
			dir = q - a
			if left <= l: return [a + dir * (left / l), dir, true]
			left -= l
		a = q
	return [a, dir, false]

## True once every wanted station is lit (for tests and stills).
func settled() -> bool:
	if not _cook.is_empty() or not _job.is_empty() or _live.size() < ahead + 1 or _step_m() > 0.0 and _car.is_empty(): return false
	for e in _live.values() + _car: if e.fade < 1.0: return false
	return true

func _tier() -> String:
	var p := get_parent()
	if p and "quality" in p: return str(p.quality)
	return OS.get_environment("P992_LIGHT") if OS.has_environment("P992_LIGHT") else ""

func _mirror_on() -> bool:
	if not mirror: return false
	if _env_mirror == "0": return false
	if _env_mirror == "1": return true
	return _tier() in ["high", "photo", "ultra"]

func _glass_off() -> void:
	_mirroring = false
	if _vp: _vp.render_target_update_mode = SubViewport.UPDATE_DISABLED
	if is_instance_valid(_gmat): _gmat.set_shader_parameter("mirror_on", 0.0)
	if is_instance_valid(_host):
		_host.layers = _host_layers
		if _orig_mat: _host.material_override = _orig_mat   # the shared pane must not sample the mirror, or the viewport goes black
	_host = null
	_orig_mat = null

func _glass(dt: float) -> void:
	if not is_inside_tree(): return
	if _env_glass == "0":
		if not _flattened:
			var m := _any_window()
			if m: m.set_shader_parameter("glass_on", 0.0); _flattened = true
		_glass_off(); return
	if not _mirror_on():
		if _mirroring or _vp: _glass_off()
		return
	var cam := get_viewport().get_camera_3d()
	if cam == null: return
	_ensure()
	_pick -= dt
	if _host == null or _pick <= 0.0:
		_pick = 0.45
		_choose(cam.global_position)
	if _host == null or _gmat == null:
		if _vp: _vp.render_target_update_mode = SubViewport.UPDATE_DISABLED
		return
	_aim(cam)

func _any_window() -> ShaderMaterial:
	for n in get_tree().get_nodes_in_group("p992_glass_front"):
		var m := _mat_of(n)
		if m: return m
	_scan = 0; _wins.clear(); _walk(get_tree().root)
	for n in _wins:
		var m2 := _mat_of(n)
		if m2: return m2
	return null

func _ensure() -> void:
	if _vp: return
	_vp = SubViewport.new(); _vp.name = "GlassMirror"
	_vp.own_world_3d = false; _vp.use_hdr_2d = true; _vp.transparent_bg = false
	_vp.msaa_3d = Viewport.MSAA_DISABLED; _vp.screen_space_aa = Viewport.SCREEN_SPACE_AA_DISABLED
	_vp.positional_shadow_atlas_size = 0; _vp.mesh_lod_threshold = 2.0
	_vp.render_target_update_mode = SubViewport.UPDATE_DISABLED
	add_child(_vp)
	_vp.world_3d = get_viewport().world_3d
	_mcam = Camera3D.new(); _vp.add_child(_mcam); _mcam.current = true
	_menv = Environment.new()
	_menv.background_mode = Environment.BG_SKY
	_menv.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	_menv.tonemap_mode = Environment.TONE_MAPPER_LINEAR   # exposure comes from the world camera; AGX must not run twice
	_menv.ssr_enabled = false; _menv.ssao_enabled = false; _menv.ssil_enabled = false
	_menv.glow_enabled = false; _menv.fog_enabled = false; _menv.volumetric_fog_enabled = false
	_mcam.environment = _menv
	_mcam.compositor = Compositor.new()   # grain and aerial stay on the eye only
	_mcam.cull_mask = 0xFFFFF & ~MIRROR_LAYER & ~P992Light.LAYER_PROBE

func _is_win(m: Material, n: Node) -> bool:
	if not m is ShaderMaterial: return false
	if m.resource_name == "window": return true
	return n.is_in_group("p992_glass_front") and m.shader and "mirror_on" in m.shader.code

func _mat_of(n: Node) -> ShaderMaterial:
	if not n is MeshInstance3D: return null
	var mi := n as MeshInstance3D
	if _is_win(mi.material_override, n): return mi.material_override
	if mi.mesh:
		for i in mi.mesh.get_surface_count():
			var m: Material = mi.mesh.surface_get_material(i)
			if _is_win(m, n): return m
	return null

func _walk(n: Node) -> void:
	if n is MeshInstance3D and _mat_of(n): _wins.append(n)
	for c in n.get_children():
		if c is SubViewport: continue
		_walk(c)

func _candidates() -> Array:
	var g := get_tree().get_nodes_in_group("p992_glass_front")
	if not g.is_empty(): return g
	_scan -= 1
	if _scan <= 0:
		_scan = 8; _wins.clear(); _walk(get_tree().root)
	_wins = _wins.filter(func(w: Variant) -> bool: return is_instance_valid(w))   # their tile may have gone since the last walk
	return _wins

func _choose(eye: Vector3) -> void:
	var best: Dictionary = {}
	var mat: ShaderMaterial
	var cands := _candidates()
	for n in cands:
		mat = _mat_of(n)
		if mat == null: continue
		var f := _face(n, eye)
		if f.is_empty(): continue
		if best.is_empty() or f.d < best.d: best = f
	if best.is_empty(): _glass_off(); return
	var mi: MeshInstance3D = best.mi
	mat = _mat_of(mi)
	if mat == null: _glass_off(); return
	if _host != mi:
		if is_instance_valid(_host):
			_host.layers = _host_layers
			if _orig_mat: _host.material_override = _orig_mat
		_host = mi; _host_layers = mi.layers; _orig_mat = mi.material_override
		_gmat = (mat.duplicate() as ShaderMaterial)   # only this front reads the mirror picture
		mi.material_override = _gmat
		mi.layers = MIRROR_LAYER
	elif _gmat == null:
		_gmat = mat
	var nrm: Vector3 = best.n
	var pt: Vector3 = best.p
	_plane = Vector4(nrm.x, nrm.y, nrm.z, nrm.dot(pt))
	_gmat.set_shader_parameter("glass_on", 1.0)
	_gmat.set_shader_parameter("mirror_on", 1.0)
	_gmat.set_shader_parameter("mirror_plane", _plane)
	_gmat.set_shader_parameter("mirror_min", best.mn)
	_gmat.set_shader_parameter("mirror_max", best.mx)
	_gmat.set_shader_parameter("mirror_tex", _vp.get_texture())
	_gain()
	_mirroring = true

func _face(mi: MeshInstance3D, eye: Vector3) -> Dictionary:
	var ab := mi.get_aabb()
	var xf := mi.global_transform
	var c := xf * ab.get_center()
	var he := ab.size * 0.5
	var hs: Array[float] = [he.x, he.y, he.z]
	var bx: Array[Vector3] = [xf.basis.x, xf.basis.y, xf.basis.z]
	var to := eye - c
	if to.length_squared() < 1e-4: return {}
	var tn := to.normalized()
	var best := -1.0
	var n := Vector3.ZERO
	var along := 0.0
	var area := 0.0
	for i in 3:   # the glass is a flat sheet: take the big face that looks toward the street, not the thin edge that happens to point at the car
		var dl: float = bx[i].length()
		if dl < 1e-8: continue
		var dir: Vector3 = bx[i] / dl
		var facing: Vector3 = dir if dir.dot(tn) >= 0.0 else -dir
		var al: float = facing.dot(tn)
		var j := (i + 1) % 3
		var k := (i + 2) % 3
		var face: float = 4.0 * bx[j].length() * hs[j] * bx[k].length() * hs[k]
		if face < 6.0 or al < 0.12 or absf(facing.y) > 0.35: continue
		if al > best:
			best = al; n = facing; along = dl * hs[i]; area = face
	if area < 6.0: return {}
	var point := c + n * along
	var d := eye.distance_to(point)
	if d > 18.0 or d < 0.2: return {}
	var mn := Vector3(INF, INF, INF)
	var mx := Vector3(-INF, -INF, -INF)
	var h := ab.position
	var s := ab.size
	for corner in [h, h + Vector3(s.x, 0, 0), h + Vector3(0, s.y, 0), h + Vector3(0, 0, s.z), h + Vector3(s.x, s.y, 0), h + Vector3(s.x, 0, s.z), h + Vector3(0, s.y, s.z), h + s]:
		var w: Vector3 = xf * corner
		mn = mn.min(w); mx = mx.max(w)
	return {"mi": mi, "n": n, "p": point, "d": d, "mn": mn, "mx": mx}

func _gain() -> void:
	var par := get_parent()
	if _gmat and par and par.has_method("kcd_to_picture"):
		var k: float = par.kcd_to_picture()
		if k > 1e-8: _gmat.set_shader_parameter("mirror_gain", 1000.0 / k)

func _aim(cam: Camera3D) -> void:
	var sz: Vector2i = get_viewport().size
	var half := Vector2i(maxi(sz.x >> 1, 16), maxi(sz.y >> 1, 16))
	if _vp.size != half: _vp.size = half
	var par := get_parent()
	if par and "env" in par and par.env:
		var e: Environment = par.env
		_menv.sky = e.sky
		_menv.background_mode = Environment.BG_SKY
		_menv.background_intensity = e.background_intensity
		_menv.ambient_light_energy = e.ambient_light_energy
		_menv.ambient_light_sky_contribution = e.ambient_light_sky_contribution
	var n := Vector3(_plane.x, _plane.y, _plane.z)
	if n.length_squared() < 1e-6: return
	var eye := cam.global_position
	var dist := n.dot(eye) - _plane.w
	if dist < 0.15:
		_vp.render_target_update_mode = SubViewport.UPDATE_DISABLED
		return
	var f := -cam.global_basis.z
	var u := cam.global_basis.y
	var rf := f - 2.0 * f.dot(n) * n
	var ru := u - 2.0 * u.dot(n) * n
	if rf.length_squared() < 1e-8: return
	rf = rf.normalized(); ru = ru.normalized()
	if absf(rf.dot(ru)) > 0.98: ru = Vector3.UP
	if absf(rf.dot(ru)) > 0.98: ru = Vector3.RIGHT
	_mcam.fov = cam.fov; _mcam.near = cam.near; _mcam.far = minf(cam.far, 140.0); _mcam.keep_aspect = cam.keep_aspect
	_mcam.global_transform = Transform3D(Basis.looking_at(rf, ru), eye - 2.0 * dist * n)
	_gain()
	_vp.render_target_update_mode = SubViewport.UPDATE_ONCE
