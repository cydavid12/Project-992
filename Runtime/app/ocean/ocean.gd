class_name Ocean992 extends Node3D
## Sea with real wave physics on the GPU. Entry scene ocean.tscn; interface in Runtime/ocean/API.md.
## Four FFT patches (1021, 167, 39.7, 9.13 m) of one JONSWAP / TMA / swell spectrum, a shallow-water shore model on a moving 512 m window, foam carried by
## the flow, boat wakes as linear waves. All GPU work runs on the main rendering device, once per frame.
const N := 256; const M := 512; const F := 1024; const WK := 512; const SHORE_DX := 1.0; const WAKE_DX := 0.5; const MIPS := 7
const LOOKS := {
	"atlantic": {"deep": Vector3(.010, .026, .031), "surf": Vector3(.050, .068, .066), "k": Vector3(.42, .16, .14), "bed": Vector3(.016, .016, .017), "sand": Vector3(.020, .020, .021), "silt": .8},
	"miami": {"deep": Vector3(.006, .060, .095), "surf": Vector3(.09, .20, .21), "k": Vector3(.36, .045, .032), "bed": Vector3(.50, .46, .37), "sand": Vector3(.46, .41, .33), "silt": .12,
		"deep_in": Vector3(.020, .112, .112), "inlet_in": Vector3(.012, .078, .112), "k_in": Vector3(.50, .125, .135), "surf_in": Vector3(.055, .150, .140)},
	"amalfi": {"deep": Vector3(.003, .024, .052), "surf": Vector3(.06, .14, .15), "k": Vector3(.36, .050, .028), "bed": Vector3(.22, .21, .18), "sand": Vector3(.24, .22, .19), "silt": .05},
	"fjord": {"deep": Vector3(.0035, .0085, .0085), "surf": Vector3(.02, .035, .032), "k": Vector3(.55, .30, .38), "bed": Vector3(.05, .05, .045), "sand": Vector3(.06, .058, .052), "silt": .1}}
## Sea state. The wind follows the director (slowly, as a real sea does); the rest is set per place with configure().
const BASE := {"look": "atlantic", "fetch": 300000.0, "depth": 8.0, "chop": 1.0, "gain": 1.0, "swell": Vector4(0, 10, 0, .22), "swell2": Vector4(0, 10, 0, .3), "seed": 6.0, "wind_scale": 1.0, "fetch_in": 5000.0, "wake_sim": true, "solver": true}      # solver false: no computed surf (69 MB and its passes less), the water draws its own far surf
var sea := BASE.duplicate()
## Sea per place: what the open coast there usually looks like. Swell directions are atan2(z, x) of travel, x east, z south.
const PLACES := {
	"iceland": {"look": "atlantic", "fetch": 350000.0, "depth": 8.0, "swell": Vector4(2.1, 11.5, -1.35, .21), "swell2": Vector4(.6, 8, -.8, .35)},
	"miami": {"look": "miami", "fetch": 90000.0, "fetch_in": 4500.0, "wake_sim": false, "solver": false, "depth": 5.0, "swell": Vector4(.75, 8, 2.95, .25), "swell2": Vector4(0, 10, 0, .3)},
	"dubai": {"look": "miami", "fetch": 120000.0, "depth": 5.0, "swell": Vector4(.35, 6, .8, .3)},
	"amalfi": {"look": "amalfi", "fetch": 90000.0, "depth": 14.0, "swell": Vector4(.45, 6, -1.4, .35)},
	"norway": {"look": "fjord", "fetch": 5000.0, "depth": 40.0, "swell": Vector4(0, 10, 0, .2)},
	"new-york": {"look": "fjord", "fetch": 3000.0, "depth": 12.0, "swell": Vector4(0, 10, 0, .2)}}
## The waves repeat after so many seconds (the same number in fft.glsl). A clock that only grows makes them tremble after some hours: 29 rad/s times 36000 s has no exact sine in 32 bits.
## A multiple of 72 keeps the foam's own cycles (8 s, nine places) whole.
const LOOP := 1152.0
var place := ""; var wind := Vector2(6, 0); var level := 0.0; var clock := 0.0; var origin := Vector3.ZERO; var eye := Vector2.ZERO
var bed_rect := Rect2(); var bed_tex: Texture2D; var open_tex: Texture2D; var boats: Array = []            ## each: {x, z, yaw, speed, length, beam, draught}
var mesh_node := Node3D.new(); var mat := ShaderMaterial.new()
var _gpu: OceanGpu992; var _disp := Texture2DArrayRD.new(); var _slope := Texture2DArrayRD.new(); var _state := Texture2DRD.new(); var _foam := Texture2DRD.new(); var _drift := Texture2DRD.new(); var _wake := Texture2DRD.new()
var _spec_wind := Vector2(1e9, 0); var _last := -1.0; var _corner := Vector2(1e9, 0); var _wcorner := Vector2(1e9, 0); var _fcorner := Vector2(1e9, 0); var _bed_im: Image; var _open_im: Image; var _read_wait := 0; var _asked := 0; var _shore_on := true; var _surf := true; var _bound := false; var bay := Vector2.ONE; var _shore_at := Vector2(1e9, 0)
var _bay := Texture2DRD.new(); var _smear := Texture2DArrayRD.new(); var _dir := (get_script() as Script).resource_path.get_base_dir()

func _ready() -> void:
	_clipmap(64, 10, .5); mesh_node.visible = false; add_child(mesh_node); configure({})
	if RenderingServer.get_rendering_device() == null: push_warning("Ocean: no rendering device (headless): still water, buoyancy at the mean level"); return
	_start_ripple()
## The graphics side starts with the first state, when the place is known, and starts again if a later place needs the solver that this one went without.
func _need_gpu() -> void:
	if RenderingServer.get_rendering_device() == null or (_gpu and (_gpu.M > 8 or not sea.solver) and (_gpu.WK > 8 or not sea.wake_sim)): return
	if _gpu: _exit_tree()
	_gpu = OceanGpu992.new(); _gpu.dir = _dir; _bound = false; mesh_node.visible = false; _corner = Vector2(1e9, 0); _wcorner = _corner; _fcorner = _corner; _spec_wind = _corner
	if not sea.solver: _gpu.M = 8; _gpu.F = 8
	if not sea.wake_sim: _gpu.WK = 8
	RenderingServer.call_on_render_thread(_gpu.setup)

## Place settings: any key of `sea`. swell = Vector4(height m, period s, direction it runs to (radians, atan2(z, x)), spread radians).
func configure(d: Dictionary) -> void:
	sea.merge(d, true); var k: Dictionary = LOOKS[sea.look]; mat.shader = load(_dir + ("/ocean.gdshader" if sea.solver else "/ocean_bay.gdshader"))
	mat.set_shader_parameter("inlet_in", k.get("inlet_in", k.deep))
	for c in ["deep", "surf", "k"]: mat.set_shader_parameter(c + "_in", k.get(c + "_in", k[c]))
	for c in k: if not c.ends_with("_in"): mat.set_shader_parameter(c + ("_c" if k[c] is Vector3 else ""), k[c])
	mat.set_shader_parameter("shore_depth", minf(sea.depth, 14.0)); mat.set_shader_parameter("wake_sim", sea.wake_sim); mat.set_shader_parameter("sea_lift", float(sea.get("lift", 1.0))); mat.set_shader_parameter("flow_on", 1.0 if sea.get("flow", true) else 0.0); _spec_wind = Vector2(1e9, 0)

## Depth map: heights in metres (one float channel) over a world rectangle, x east, y = world z. Without it there is open sea everywhere and no shore.
## A second channel is the exposure to the open sea. It is smooth over tens of metres, so it gets a texture of its own at a quarter of the size: for Miami 41 MB instead of 72.
func set_bed(img: Image, rect: Rect2) -> void:
	var i := img.duplicate() as Image; var two := i.get_format() in [Image.FORMAT_RGF, Image.FORMAT_RGH]; _open_im = null; open_tex = null
	if two: _open_im = i.duplicate(); _open_im.resize(maxi(1, i.get_width() / 4), maxi(1, i.get_height() / 4), Image.INTERPOLATE_BILINEAR); _open_im.convert(Image.FORMAT_RGH); open_tex = ImageTexture.create_from_image(_open_im)
	i.convert(Image.FORMAT_RH)
	_bed_im = i; _count_water(i); bed_tex = ImageTexture.create_from_image(i); bed_rect = rect; _corner = Vector2(1e9, 0)
	for q in [["has_exposure", two], ["bed", bed_tex], ["open_map", open_tex], ["bed_rect", Vector4(rect.position.x, rect.position.y, rect.size.x, rect.size.y)], ["has_shore", true]]: mat.set_shader_parameter(q[0], q[1])

func set_state(s: Dictionary) -> void:
	_find_place(s); level = s.get("level", 0.0); origin = Vector3(s.get("origin_x", 0.0), s.get("origin_y", 0.0), s.get("origin_z", 0.0)); var c: Vector3 = s.get("camera", Vector3.ZERO); eye = Vector2(c.x + origin.x, c.z + origin.z); var t: float = s.get("time", 0.0)
	var dt := clampf(t - _last, 0.0, .1) if _last >= 0.0 else .033; _last = t; clock = fposmod(clock + dt, LOOP); var w: Vector2 = s.get("wind", wind); wind = w if _spec_wind.x > 1e8 else wind.lerp(w, 1.0 - exp(-dt / 40.0))
	# the mesh stays near the drawing origin; the shader snaps every ring to the world grid
	mesh_node.position = Vector3(c.x, level - origin.y, c.z)
	var p := {"eye": eye, "draw_origin": Vector2(origin.x, origin.z), "now": clock, "wind_ms": wind.length() * sea.wind_scale, "wind_to": wind.normalized(), "sea_depth": sea.depth, "level": level, "sun_to": s.get("sun_dir", Vector3.DOWN)}
	for k: String in p: mat.set_shader_parameter(k, p[k])
	_need_gpu(); _see()
	if _ripple: _ripple.step(dt, float(s.get("wetness", 0.0)), origin, get_tree().get_nodes_in_group("agents"))
	var all := _all_boats(s); _tell_boats(all)
	if _gpu == null: return
	_look_far(c); _read_wait -= 1; _asked -= 1                                  # nobody asks for heights: nothing is read back (see ocean_gpu.gd)
	# What the nearest water in the picture needs: ripples within 90 m, waves of 2 to 8 m within 260 m, beyond that only the long ones, every second frame. None in the picture and no
	# boat asking: the sea rests. In most streets of Miami that is the normal state.
	_beat += 1; var lay := 4 if near_wet < 90.0 else 3 if near_wet < 260.0 else 2 if near_wet < INF else 0
	if lay == 2 and _beat % 2 == 1: lay = 0
	if lay == 0 and _asked > 0 and _beat % 2 == 0: lay = 2
	if not sea.solver and not sea.wake_sim and lay == 0 and _bound: held_dt += dt; return
	dt += held_dt; held_dt = 0.0
	var job := {"layers": lay, "t": clock, "dt": dt, "wind": wind * float(sea.wind_scale), "sea": sea, "spectrum": false, "level": level, "shore": bed_tex != null and bool(sea.solver) and _near_surf(), "boats": [] if not sea.wake_sim else all.filter(func(q: Dictionary) -> bool: return Vector2(q.x, q.z).distance_to(eye) < 150.0), "exposed": 1.0 if open_tex else 0.0, "rect": Vector4(bed_rect.position.x, bed_rect.position.y, bed_rect.size.x, bed_rect.size.y)}
	if (_spec_wind - wind).length() > .15: _spec_wind = wind; job.spectrum = true; _bay_waves()
	if job.shore != _shore_on: _shore_on = job.shore; _corner = Vector2(1e9, 0); mat.set_shader_parameter("shore_on", _shore_on)
	if bed_tex != null and bool(sea.get("flow", true)):
		var fc := (eye / 32.0).round() * 32.0 - Vector2(256.0, 256.0); var td := wind; if td.length() < .25: td = Vector2(.2, 1.0); td = td.normalized().lerp(Vector2(.2, 1.0).normalized(), .35).normalized()
		job["bed"] = bed_tex.get_rid(); job["open"] = (open_tex if open_tex else bed_tex).get_rid(); job["flow"] = true; job["frebuild"] = _fcorner.distance_squared_to(fc) > .01; _fcorner = fc; job["fcorner"] = fc; job["fdx"] = 2.0; job["ftide"] = td; mat.set_shader_parameter("flow_corner", fc); mat.set_shader_parameter("flow_on", 1.0)
	else: mat.set_shader_parameter("flow_on", 0.0)
	if job.shore:
		job.bed = bed_tex.get_rid(); job.open = (open_tex if open_tex else bed_tex).get_rid(); var a := ((eye - Vector2.ONE * M * SHORE_DX * .5) / (32.0 * SHORE_DX)).round() * 32.0 * SHORE_DX; job.shift = Vector2i(99999, 0) if _corner.x > 1e8 else Vector2i(((a - _corner) / SHORE_DX).round()); _corner = a; job.corner = a; mat.set_shader_parameter("shore_corner", a)
	var b := ((eye - Vector2.ONE * WK * WAKE_DX * .5) / (16.0 * WAKE_DX)).round() * 16.0 * WAKE_DX; job.wshift = Vector2i(99999, 0) if _wcorner.x > 1e8 else Vector2i(((b - _wcorner) / WAKE_DX).round()); _wcorner = b; job.wcorner = b; mat.set_shader_parameter("wake_corner", b)
	job.read = _read_wait <= 0 and _asked > 0
	if job.read: _read_wait = 2
	RenderingServer.call_on_render_thread(_gpu.frame.bind(job)); _bind()

## Place settings and depth map load by themselves: from s.slug / s.world_dir if the app passes them, else from the parent node's properties of the same names.
func _find_place(s: Dictionary) -> void:
	var up := get_parent(); var slug: Variant = s.get("slug", up.get("slug") if up else null); var dir: Variant = s.get("world_dir", up.get("world_dir") if up else null)
	if not slug is String or slug == place: return
	place = slug; sea = BASE.duplicate(); configure(PLACES.get(place, {})); mat.set_shader_parameter("has_shore", false); bed_tex = null; open_tex = null; _last = -1.0
	if not dir is String or dir == "": var o: Variant = up.get("opt") if up else null; var w := WorldSource.find(place, o.text("world-root") if o is Options else ""); dir = w.dir if w else ""
	for q: String in [str(dir) + "/ocean_bed.f32", "res://world/%s/ocean_bed.f32" % place]:
		if FileAccess.file_exists(q): load_bed(q); return
func load_bed(path: String) -> void:
	var d := FileAccess.get_file_as_bytes(path); var h := d.slice(0, 24).to_float32_array(); d = d.slice(24); var two := d.size() == int(h[0]) * int(h[1]) * 8; set_bed(Image.create_from_data(int(h[0]), int(h[1]), false, Image.FORMAT_RGF if two else Image.FORMAT_RF, d), Rect2(h[2], h[3], h[4], h[5]))

## The material gets its textures once, when all of them exist, and the sea is hidden until then. They never change afterwards (see ocean_gpu.gd).
func _bind() -> void:
	if _bound or not _gpu.ready: return
	for q in [["disp", _disp, _gpu.disp], ["slope", _slope, _gpu.slope], ["shore", _state, _gpu.state[0]], ["foam", _foam, _gpu.foam[2]], ["drift", _drift, _gpu.drift[2]], ["wake", _wake, _gpu.wake[2]]]: q[1].texture_rd_rid = q[2]; mat.set_shader_parameter(q[0], q[1])
	_bay.texture_rd_rid = _gpu.bay; mat.set_shader_parameter("walls", _bay); _smear.texture_rd_rid = _gpu.smear; mat.set_shader_parameter("mirror", _smear)
	_bound = true; mesh_node.visible = true

## The shore solver and its foam only run while open coast is inside their window; in the bay there is no surf to compute.
func _near_surf() -> bool:
	if bed_tex == null or open_tex == null: return bed_tex != null
	if _shore_at.distance_to(eye) < 16.0: return _surf
	_shore_at = eye; _surf = false
	for j in range(-4, 5): for i in range(-4, 5): _surf = _surf or _px(_open_im, eye + Vector2(i, j) * 70.0).g > .03
	return _surf

## Which blocks of the mesh lie over water, and how near the nearest of them in the picture is. From the depth map: a count of cells below 1 m in squares of 16 cells, summed up so that
## any rectangle is four reads. Filled by a worker thread; until then, and outside the map, everything counts as water.
var near_wet := 0.0; var held_dt := 0.0; var _sum := PackedInt32Array(); var _sw := 0; var _seen_at := Vector2(1e9, 0); var _look := 0; var _beat := 0; var _blocks: Array = []; var _task := -1
func _count_water(im: Image) -> void:
	_sum = PackedInt32Array(); _seen_at = Vector2(1e9, 0)
	if _task >= 0: WorkerThreadPool.wait_for_task_completion(_task); _task = -1
	if absf(level) > .3: return
	_task = WorkerThreadPool.add_task(func() -> void: _water_counted.call_deferred(water_sum(im), (im.get_width() >> 4) + 1, im))
static func water_sum(im: Image) -> PackedInt32Array:
	var i := im.duplicate() as Image; i.convert(Image.FORMAT_R8); i.generate_mipmaps(); var w := im.get_width() >> 4; var h := im.get_height() >> 4   # R8 keeps 0 to 1 m, so any cell under 1 m pulls the mean below 255
	var d := i.get_data().slice(i.get_mipmap_offset(4)); var o := PackedInt32Array(); o.resize((w + 1) * (h + 1))
	for y in h: var row := 0; for x in w: row += 1 if d[y * w + x] < 255 else 0; o[(y + 1) * (w + 1) + x + 1] = o[y * (w + 1) + x + 1] + row
	return o
func _water_counted(o: PackedInt32Array, w: int, im: Image) -> void:
	if im == _bed_im: _sum = o; _sw = w; _seen_at = Vector2(1e9, 0)
func has_water(r: Rect2) -> bool:                                           # world rectangle, y = world z
	if _sum.is_empty() or not bed_rect.encloses(r): return true
	var q := bed_rect.size / Vector2(_bed_im.get_size()) * 16.0; var a := Vector2i(((r.position - bed_rect.position) / q).floor()); var b := Vector2i(((r.end - bed_rect.position) / q).ceil()); var h := _sum.size() / _sw
	if b.x >= _sw or b.y >= h: return true
	return _sum[b.y * _sw + b.x] - _sum[a.y * _sw + b.x] - _sum[b.y * _sw + a.x] + _sum[a.y * _sw + a.x] > 0
func _see() -> void:
	if eye.distance_to(_seen_at) > 16.0:
		_look = 0 if eye.distance_to(_seen_at) > 60.0 else _look; _seen_at = eye
		for b: Array in _blocks: var r: Rect2 = b[1]; b[0].visible = has_water(Rect2(eye + r.position, r.size).grow(16.0))
	_look -= 1
	if _look > 0: return
	_look = 3; near_wet = INF; var cam := get_viewport().get_camera_3d() if is_inside_tree() else null
	if cam == null: near_wet = 0.0; return
	var planes := cam.get_frustum(); var o := mesh_node.global_position
	for b: Array in _blocks:
		if not b[0].visible: continue
		var bb: AABB = b[2]; var d := Vector2(bb.position.x, bb.position.z).max(-Vector2(bb.end.x, bb.end.z)).max(Vector2.ZERO).length()
		if d >= near_wet: continue
		bb.position += o; if planes.all(func(p: Plane) -> bool: return not p.is_point_over(bb.get_support(-p.normal))): near_wet = d

## What the water mirrors. Screen-space reflections march 64 pixels at most, so of a skyline only a stub showed under the shore, and nothing of what is off the screen. A small wide
## picture of everything beyond 25 m (768 x 304, 90 degrees wide, 3 degrees below to 41 above the horizon, ocean and cars left out) is taken from the eye, by day and by night, smeared
## as waves smear it (blur.glsl), and stands for the sky's reflection where it reaches; screen-space reflections of near things lie on top. It is taken again only when the eye has moved
## or turned enough to tell, and never without water in the picture.
const MIRROR := Vector2i(768, 304); const LAYER := 1 << 14                 ## the sea's own render layer, left out of the mirror picture
var _mirror: SubViewport; var _mcam: Camera3D; var _mwait := 0; var _mold := 0; var _mtaken := false; var mirror_n := 0
func _look_far(c: Vector3) -> void:
	var up := get_parent(); var rig: Variant = up.get("rig") if up else null
	if not (rig is Object and rig.has_method("kcd_to_picture")): var sc := get_tree(); rig = sc.get("rig") if sc else null
	if rig == null or not rig is Object or not rig.has_method("kcd_to_picture") or not _gpu.ready: return
	if _mtaken:                                                            # the picture asked for last time is there now
		_mtaken = false; _mgain = _mnext; RenderingServer.call_on_render_thread(_gpu.smear_mirror.bind(_mirror.get_texture().get_rid())); mat.set_shader_parameter("mirror_view", _mcam.global_basis.inverse()); mat.set_shader_parameter("mirror_at", eye_of_picture); mat.set_shader_parameter("mirror_on", 1.0 if sea.get("mirror", true) else 0.0)
	if near_wet == INF or not sea.get("mirror", true): return
	var dark: float = smoothstep(.25, .8, float(rig.get("night")))
	var open := dark <= .2 and bed_tex != null and _near_surf()            # by day the open sea mirrors nothing but sky: a picture without any things in it
	if _mirror == null:
		_mirror = SubViewport.new(); _mirror.size = MIRROR; _mirror.use_hdr_2d = true; _mirror.msaa_3d = Viewport.MSAA_DISABLED; _mirror.positional_shadow_atlas_size = 0; _mirror.name = "SeaMirror"; _mirror.mesh_lod_threshold = 4.0; _mirror.render_target_update_mode = SubViewport.UPDATE_DISABLED
		_mcam = Camera3D.new(); _mirror.add_child(_mcam); add_child(_mirror); _mirror.world_3d = get_world_3d(); var e := Environment.new(); var m: Environment = rig.env
		e.background_mode = Environment.BG_SKY; e.sky = m.sky; e.ambient_light_source = Environment.AMBIENT_SOURCE_SKY; e.tonemap_mode = Environment.TONE_MAPPER_LINEAR; _mcam.environment = e; _mcam.compositor = Compositor.new()
		e.fog_enabled = true; e.fog_aerial_perspective = 1.0; e.fog_sky_affect = 0.0; e.fog_sun_scatter = 0.0             # far towers stand in the air of the sky behind them
		_mcam.keep_aspect = Camera3D.KEEP_WIDTH; _mcam.set_perspective(90.0, 25.0, 12000.0)
	_mcam.environment.background_intensity = rig.env.background_intensity; mat.set_shader_parameter("mirror_gain", float(rig.kcd_to_picture()) / _mgain)            # the exposure may have moved since the picture
	_mwait -= 1; _mold += 1; var cam := get_viewport().get_camera_3d(); var f := -cam.global_basis.z if cam else Vector3.FORWARD; var yaw := atan2(-f.x, -f.z)
	var moved := eye.distance_to(eye_of_picture); var far := near_wet > 250.0; var due := moved > (25.0 if far else 10.0) * (1.0 if dark > .2 else 3.0) or absf(angle_difference(yaw, _myaw)) > (.09 if dark > .2 else .16) or _mold > (60 if dark > .2 else 300) or absf(log(maxf(float(rig.kcd_to_picture()), 1e-9) / maxf(_mnext, 1e-9))) > .25      # one picture in 1.5 to 4 s by day
	var chain: Variant = rig.get("probes")
	if _mwait > 0 or not due or chain is Object and chain.get("just") == true: return      # a street probe draws its six faces in this frame: the mirror takes the next one
	_mwait = 6; _mold = 0; _myaw = yaw; eye_of_picture = eye; _mtaken = true; mirror_n += 1; _mnext = float(rig.kcd_to_picture()); _mcam.environment.fog_density = 3.0 / maxf(float(rig.get("vis")) if rig.get("vis") is float else 16000.0, 200.0)
	# by day the light comes from the probes' sun: one short shadow map instead of the eye's cascades. After dark the far lamps' glow lies on the eye's layer.
	_mcam.cull_mask = 0xFFFFF & ~LAYER & ~2 & ~((1 << 17) if dark > .2 else (1 << 18)); _mcam.near = 60.0 if far or dark <= .2 else 25.0
	if open: _mcam.cull_mask = 0
	_mcam.global_transform = Transform3D(Basis(Vector3.UP, yaw) * Basis(Vector3.RIGHT, .333), c); _mirror.render_target_update_mode = SubViewport.UPDATE_ONCE
var eye_of_picture := Vector2(1e9, 0); var _myaw := 0.0; var _mgain := 1.0; var _mnext := 1.0

## Boats set by others (`boats`) and those the director moves; both leave wakes.
const HULL := {"yacht": [20.0, 5.2], "motorboat": [9.0, 2.8], "speedboat": [9.0, 2.6], "sailboat": [11.0, 3.2], "ferry": [32.0, 9.0], "cruise": [290.0, 32.0]}
func _all_boats(s: Dictionary) -> Array:
	var out := boats.duplicate(); var up := get_parent(); var d: Variant = s.get("movers", null)
	if d == null and up and up.get("director") is Object and up.get("director").has_method("movers"): d = up.get("director").movers()
	if d is Array:
		for m: Dictionary in d:
			if m.get("what", "") == "boat": var k: Array = HULL.get(m.kind, HULL.motorboat); out.append({"x": m.xz.x, "z": m.xz.y, "yaw": atan2(-m.dir.x, -m.dir.y), "speed": m.get("speed", 6.0), "length": k[0], "beam": k[1], "draught": .4 + k[1] * .06})
	for n in (get_tree().get_nodes_in_group("wakes") if is_inside_tree() else []):            # boats and dolphins of the events: meta "wake" = [m/s, length, beam], the bow looks to -z
		if n is Node3D and n.is_visible_in_tree() and n.has_meta("wake"): out.append(hull_of(n.global_transform, n.get_meta("wake"), origin))
	out.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return Vector2(a.x, a.z).distance_squared_to(eye) < Vector2(b.x, b.z).distance_squared_to(eye)); return out.slice(0, 16)
static func hull_of(at: Transform3D, k: Array, o: Vector3) -> Dictionary: return {"x": at.origin.x + o.x, "z": at.origin.z + o.z, "yaw": atan2(at.basis.z.x, at.basis.z.z), "speed": k[0], "length": k[1], "beam": k[2], "draught": .3 + k[2] * .06}
func _tell_boats(all: Array) -> void:                                      # the eight nearest, for the wakes beyond the computed window
	var a := PackedVector4Array(); var b := PackedVector4Array(); a.resize(8); b.resize(8); var n := mini(all.size(), 8)
	for i in n: var q: Dictionary = all[i]; a[i] = Vector4(q.x, q.z, -sin(q.yaw), -cos(q.yaw)); b[i] = Vector4(q.get("speed", 0.0), q.get("length", 9.0) * .5, q.get("beam", 2.8) * .5, q.get("draught", .5))
	mat.set_shader_parameter("boat_n", n); mat.set_shader_parameter("boat_a", a); mat.set_shader_parameter("boat_b", b)

## Sheltered water has the same wind but only a few kilometres to raise waves: share of the open sea's wave height that remains in patch 1 (8 to 26 m) and patch 2 (2 to 8 m).
func _bay_waves() -> void:
	var u := maxf(wind.length() * float(sea.wind_scale), 1.0); var o := []
	for c in 2:
		var lo: float = [26.0, 7.94][c]; var hi: float = [7.94, 1.83][c]; var e := [0.0, 0.0]
		for f in 2:
			var x: float = 9.81 * float([sea.fetch, sea.fetch_in][f]) / (u * u); var wp := maxf(22.0 * 9.81 / u * pow(x, -1.0 / 3.0), .855 * 9.81 / u); var al := minf(.076 * pow(x, -.22), .02) if x < 2.2e4 else .0081
			var w0 := sqrt(TAU * 9.81 / lo); var w1 := sqrt(TAU * 9.81 / hi)
			for i in 40: var w := lerpf(w0, w1, (i + .5) / 40.0); var q := (w - wp) / ((.07 if w < wp else .09) * wp); e[f] += al * pow(w, -5.0) * exp(-1.25 * pow(wp / w, 4.0)) * pow(3.3 if x < 2.2e4 else 1.0, exp(-.5 * q * q))
		o.append(clampf(sqrt(e[1] / maxf(e[0], 1e-12)), 0.0, 1.4))
	bay = Vector2(o[0], o[1]); mat.set_shader_parameter("bay", bay)

## Water height above datum at world (x, z), from the last read-back (two to four frames old; the first question starts the reading, until then the still level). Waves shorter than about 4 m are left out: they do not move a boat.
func height_at(x: float, z: float) -> float:
	_asked = 60
	if _gpu == null or _gpu.cpu.is_empty(): return level
	var h := 0.0; var short := 0.0; var p := Vector2(x, z); var ex := _open(p)
	for c in 2:                                                              # undo the horizontal displacement: two fixed-point steps
		var L: float = [1021.0, 167.0][c]; var q := p
		for k in 2: var d := _tex(_gpu.cpu[c], q / L); q = p - Vector2(d.x, d.z)
		var y := _tex(_gpu.cpu[c], q / L).y
		if c == 0: h = y * ex
		else: short = y * lerpf(bay.x, 1.0, ex)
	if _gpu.cpu.size() > 2 and _gpu.cpu[2] is Image:
		var u := (p - _gpu.cpu_corner) / (M * SHORE_DX)
		if u.x > .01 and u.y > .01 and u.x < .99 and u.y < .99:
			var i := Vector2i(u * M); var s: Color = _gpu.cpu[2].get_pixelv(i); var b: float = _bed(p); var sd := minf(sea.depth, 14.0); var deep := smoothstep(.72 * sd, sd, level - b); h = lerpf(maxf(s.r + maxf(b - level, -1.25 * sd), b - level), h, deep); short *= smoothstep(.12, 2.4, s.r)
	return level + h + short
## Share of the ocean swell that reaches a point
func _open(p: Vector2) -> float:
	return _px(_open_im, p).g if bed_tex and open_tex else 1.0
## Height and surface normal under a hull: samples along the length and the beam. Returns {y, pitch, roll} in the app's convention (nose up, right side up positive).
func float_pose(x: float, z: float, yaw: float, length := 8.0, beam := 2.6) -> Dictionary:
	var f := Vector2(-sin(yaw), -cos(yaw)); var r := Vector2(cos(yaw), -sin(yaw)); var g := func(m: float, n: float) -> float: return height_at(x + f.x * m + r.x * n, z + f.y * m + r.y * n)
	var bow: float = g.call(length * .35, 0.0); var st: float = g.call(-length * .35, 0.0); var a: float = g.call(0.0, beam * .5); var b: float = g.call(0.0, -beam * .5)
	return {"y": (bow + st + a + b + g.call(0.0, 0.0)) / 5.0, "pitch": atan2(bow - st, length * .7), "roll": atan2(a - b, beam)}
func _bed(p: Vector2) -> float: return _px(_bed_im, p).r
func _px(im: Image, p: Vector2) -> Color:
	var u := (p - bed_rect.position) / bed_rect.size * Vector2(im.get_size()); return im.get_pixelv(Vector2i(u).clamp(Vector2i.ZERO, im.get_size() - Vector2i.ONE))
func _tex(im: Image, u: Vector2) -> Vector3:
	var q := u * N - Vector2(.5, .5); var i := Vector2i(q.floor()); var f := q - Vector2(i); var g := func(a: int, b: int) -> Vector3: var c := im.get_pixel(posmod(i.x + a, N), posmod(i.y + b, N)); return Vector3(c.r, c.g, c.b)
	return (g.call(0, 0) as Vector3).lerp(g.call(1, 0), f.x).lerp((g.call(0, 1) as Vector3).lerp(g.call(1, 1), f.x), f.y)

## Nested square rings around the eye: ring l has cells of s0 * 2^l metres and (2n)^2 cells, ring 0 is full. UV = cell index, UV2 = (cell size, half count). Each ring is cut into 12
## blocks (ring 0 into 16), so the engine draws only those in the picture and _see() hides those over land.
func _clipmap(n: int, levels: int, s0: float) -> void:
	var hole := n / 2 - 2; var h := n / 2
	for l in levels:
		var s := s0 * pow(2, l); var parts: Array[Rect2i] = []
		if l == 0: for j in 4: for i in 4: parts.append(Rect2i(i * h - n, j * h - n, h, h))
		else:
			for i in 4: parts.append(Rect2i(i * h - n, -n, h, n - hole)); parts.append(Rect2i(i * h - n, hole, h, n - hole))
			for j in 2: parts.append(Rect2i(-n, -hole + j * hole, n - hole, hole)); parts.append(Rect2i(hole, -hole + j * hole, n - hole, hole))
		for q in parts:
			var V := PackedVector3Array(); var U := PackedVector2Array(); var U2 := PackedVector2Array(); var I := PackedInt32Array(); var w := q.size.x + 1
			for j in q.size.y + 1: for i in w: var c := q.position + Vector2i(i, j); V.append(Vector3(c.x * s, 0, c.y * s)); U.append(Vector2(c)); U2.append(Vector2(s, n))
			for j in q.size.y: for i in q.size.x: var a := j * w + i; I.append_array([a, a + 1, a + w, a + 1, a + w + 1, a + w])
			var A := []; A.resize(Mesh.ARRAY_MAX); A[Mesh.ARRAY_VERTEX] = V; A[Mesh.ARRAY_TEX_UV] = U; A[Mesh.ARRAY_TEX_UV2] = U2; A[Mesh.ARRAY_INDEX] = I; var m := ArrayMesh.new(); m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, A)
			var r := Rect2(Vector2(q.position) * s, Vector2(q.size) * s).grow(3.0 * s + 5.0); var bb := AABB(Vector3(r.position.x, -9, r.position.y), Vector3(r.size.x, 18, r.size.y))      # rings move in steps of two cells; waves lean 4 m at most
			var b := MeshInstance3D.new(); b.mesh = m; b.material_override = mat; b.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; b.custom_aabb = bb; b.layers = LAYER; b.gi_mode = GeometryInstance3D.GI_MODE_DISABLED; mesh_node.add_child(b); _blocks.append([b, r, bb])

## Waves in the puddles belong to the streets; the sea only starts them, because it runs in every place.
var _ripple: Node
func _start_ripple() -> void:
	var path := "res://streets/ripple.gd"
	if ResourceLoader.exists(path): var n: Node = (load(path) as Script).new(); n.name = "Ripple"; add_child(n); _ripple = n
func _exit_tree() -> void:
	if _task >= 0: WorkerThreadPool.wait_for_task_completion(_task); _task = -1
	if _gpu:
		for q in [_disp, _slope, _state, _foam, _drift, _wake, _bay, _smear]: q.texture_rd_rid = RID()
		RenderingServer.call_on_render_thread(_gpu.free_all); _gpu = null
