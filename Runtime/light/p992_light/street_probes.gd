class_name P992StreetProbes
extends Node3D
## Bounce light and reflections of the street: a chain of reflection probes that travels along the route.
## Chosen by test against a path tracer (see API.md, "Global light"). One probe is drawn at a time, far ahead, and cross-faded, so nothing pops.
## Call update() every frame, shift() when the world origin moves, cut() after a jump.

@export var spacing := 30.0          ## metres between probes
@export var ahead := 6               ## stations in front of the car
@export var behind := 1
@export var width := 64.0            ## covers the facades on both sides
@export var height := 4.0            ## of the capture point above the road
@export var hide_layers := 2         ## render layers left out (car and traffic)
@export var refresh_s := 20.0        ## a probe older than this is redrawn when nothing else waits (standing at a red light)
@export var mirror := true           ## one half-size planar shop front; only at high / photo / ultra unless P992_GLASS_MIRROR=1

const BLEND := 9.0
const COOK_FRAMES := 10              # six faces, then the blurred copies. Do not start a second probe before this: the engine draws one face a frame.
const MOST := 12                     # probes ever made. Each keeps about 10 MB of the engine's atlas; project.godot (reflection_count) has room for these and one of the passages. More than fit would not be drawn at all.
const MIRROR_LAYER := 1 << 19        # chosen front, hidden from its own mirror camera only (visual layer 20)

var _live := {}                      # station -> {p, age, fade}
var _old: Array = []                 # fading out: {p, fade}
var _free: Array[ReflectionProbe] = []
var _made := 0
var _cook := {}                      # {p, station, wait}
var _path := PackedVector3Array()    # one point per station, station index = _first + i
var _first := 0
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

func _make() -> ReflectionProbe:
	var r := ReflectionProbe.new()
	r.size = Vector3(width, 110.0, spacing + 2.0 * BLEND + 6.0)
	r.blend_distance = BLEND
	r.max_distance = 220.0
	r.mesh_lod_threshold = 4.0
	r.enable_shadows = true          # without sun shadows the bounce is too strong in canyons
	r.box_projection = true          # the street stays stuck to the glass as the car moves between stations
	r.ambient_mode = ReflectionProbe.AMBIENT_ENVIRONMENT
	r.cull_mask = 0xFFFFF & ~hide_layers & ~P992Light.LAYER_EYE & ~MIRROR_LAYER
	r.update_mode = ReflectionProbe.UPDATE_ONCE
	r.intensity = 0.001
	add_child(r); _made += 1
	return r

func cut() -> void:
	for s in _live: _free.append(_live[s].p)
	for o in _old: _free.append(o.p)
	if not _cook.is_empty(): _free.append(_cook.p)
	for r in _free: r.visible = false
	_live.clear(); _old.clear(); _cook = {}
	_last = Vector3.INF
	_glass_off()

func shift(d: Vector3) -> void:
	for c in get_children():
		if c is Node3D: c.position += d   # GlassMirror is a SubViewport, not a probe
	if _last != Vector3.INF: _last += d

## car: position now (drawing space). route: points ahead in drawing space, near to far (about every 10 m or finer is best).
func update(car: Vector3, route: PackedVector3Array, dt: float) -> void:
	if _last == Vector3.INF: _travel = 0.0
	else: _travel += minf(car.distance_to(_last), 60.0)
	_last = car
	# Stations are fixed marks on the driven line, so a probe stays where it was drawn.
	var here := int(floor(_travel / spacing))
	for s in _live.keys():
		if s < here - behind:
			_old.append({"p": _live[s].p, "fade": 1.0}); _live.erase(s)
	if _cook.is_empty() and (_made < MOST or not _free.is_empty()):
		var want := -999999
		for s in range(here, here + ahead + 1):
			if not _live.has(s): want = s; break
		if want == -999999:
			var oldest := refresh_s
			for s in _live:
				if _live[s].age > oldest and s >= here: oldest = _live[s].age; want = s
		if want != -999999:
			var at := _point(car, route, want * spacing - _travel)
			if at[2]:
				var p: ReflectionProbe = _free.pop_back() if not _free.is_empty() else _make()
				p.visible = true
				p.intensity = 0.001
				p.position = at[0] + Vector3.UP * height
				if absf(at[1].x) + absf(at[1].z) > 0.01: p.basis = Basis.looking_at(Vector3(at[1].x, 0, at[1].z).normalized())
				_cook = {"p": p, "station": want, "wait": COOK_FRAMES}
	elif not _cook.is_empty():
		_cook.wait -= 1
		if _cook.wait <= 0:
			if _live.has(_cook.station): _old.append({"p": _live[_cook.station].p, "fade": 1.0, "hold": 0.6})
			_live[_cook.station] = {"p": _cook.p, "age": 0.0, "fade": 0.0}
			_cook = {}
	for s in _live:
		var e: Dictionary = _live[s]
		e.age += dt
		e.fade = minf(1.0, e.fade + dt / 0.6)
		e.p.intensity = maxf(e.fade, 0.001)
	for o in _old.duplicate():
		if o.get("hold", 0.0) > 0.0: o.hold -= dt; continue
		o.fade -= dt / 0.6
		o.p.intensity = maxf(o.fade, 0.001)
		if o.fade <= 0.0:
			o.p.visible = false
			_free.append(o.p); _old.erase(o)
	_glass(dt)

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
	if not _cook.is_empty() or _live.size() < ahead + 1: return false
	for s in _live: if _live[s].fade < 1.0: return false
	return true

func _tier() -> String:
	var p := get_parent()
	if p and "quality" in p: return str(p.quality)
	return OS.get_environment("P992_LIGHT") if OS.has_environment("P992_LIGHT") else ""

func _mirror_on() -> bool:
	if not mirror: return false
	var e := OS.get_environment("P992_GLASS_MIRROR")
	if e == "0": return false
	if e == "1": return true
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
	if OS.get_environment("P992_GLASS") == "0":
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
