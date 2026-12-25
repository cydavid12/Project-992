extends Node
## One 256^2 wave field for every puddle. Height and the previous height; the road shader takes three taps for the slope.
## Rain drops and passing tyres write into it. Off: set `on` false (the drawn rings in surface.gdshaderinc return).
const N := 256
const SIZE := 24.0
var on := true
var rain_amt := 0.0             # used when no sky rig is in the tree; the rig's weather wins when it is
var wheels: Array = []          # {x, z, vx, vz} in world metres, the same space as WORLD_POS
var shown: Texture2DRD
var win := Vector4(0, 0, SIZE, 0)
var _rd: RenderingDevice
var _sh: RID
var _pipe: RID
var _a: RID
var _b: RID
var _show: RID
var _lin: RID
var _buf: RID
var _sets := {}
var _i := 0
var _corner := Vector2(1e9, 0)
var _ready_gpu := false
var _own: Array[RID] = []
var _mats: Array[ShaderMaterial] = []
var _scan := 0

func _ready() -> void:
	if RenderingServer.get_rendering_device() == null: return
	shown = Texture2DRD.new(); RenderingServer.call_on_render_thread(_setup)

func _setup() -> void:
	_rd = RenderingServer.get_rendering_device()
	var src := RDShaderSource.new(); src.language = RenderingDevice.SHADER_LANGUAGE_GLSL; src.source_compute = _code()
	var sp := _rd.shader_compile_spirv_from_source(src)
	if sp.compile_error_compute != "": push_warning("ripple: " + sp.compile_error_compute); return
	_sh = _rd.shader_create_from_spirv(sp); _pipe = _rd.compute_pipeline_create(_sh); _own.append(_sh)
	var fmt := RDTextureFormat.new(); fmt.format = RenderingDevice.DATA_FORMAT_R16G16_SFLOAT; fmt.width = N; fmt.height = N
	fmt.usage_bits = RenderingDevice.TEXTURE_USAGE_SAMPLING_BIT | RenderingDevice.TEXTURE_USAGE_STORAGE_BIT | RenderingDevice.TEXTURE_USAGE_CAN_COPY_FROM_BIT | RenderingDevice.TEXTURE_USAGE_CAN_COPY_TO_BIT
	for i in 3:
		var t := _rd.texture_create(fmt, RDTextureView.new()); _rd.texture_clear(t, Color(0, 0, 0, 0), 0, 1, 0, 1); _own.append(t)
		if i == 0: _a = t
		elif i == 1: _b = t
		else: _show = t
	var s := RDSamplerState.new(); s.mag_filter = RenderingDevice.SAMPLER_FILTER_LINEAR; s.min_filter = RenderingDevice.SAMPLER_FILTER_LINEAR; _lin = _rd.sampler_create(s); _own.append(_lin)
	_buf = _rd.storage_buffer_create(8 * 16); _own.append(_buf)
	shown.texture_rd_rid = _show; _ready_gpu = true

func _process(delta: float) -> void:
	if not on or not _ready_gpu: win.w = 0; _push_win(); return
	var ctr := _centre(); var dx := SIZE / float(N); var c := ((ctr - Vector2(SIZE, SIZE) * .5) / dx).floor() * dx
	var shift := Vector2.ZERO; var reset := _corner.x > 1e8 or c.distance_to(_corner) > SIZE * .6
	if not reset: shift = (c - _corner) / dx
	_corner = c; win = Vector4(c.x, c.y, SIZE, 1)
	var use: Array = wheels.slice(0, 8)
	if use.is_empty(): use = _find_wheels(ctr)
	var pack := PackedFloat32Array(); pack.resize(8 * 4)
	for i in use.size():
		var w: Dictionary = use[i]; pack[i * 4] = w.x; pack[i * 4 + 1] = w.z; pack[i * 4 + 2] = w.get("vx", 0.0); pack[i * 4 + 3] = w.get("vz", 0.0)
	var rain := _rain()
	var drops := 0 if rain < .04 else 1 + int(rain * 1.5)
	var pc := PackedFloat32Array([c.x, c.y, shift.x, shift.y, dx, .984, .42, rain, float(Time.get_ticks_msec()) * .001]).to_byte_array()
	pc.append_array(PackedInt32Array([use.size(), drops, 1 if reset else 0]).to_byte_array())
	RenderingServer.call_on_render_thread(_step.bind(pc, pack, use.size()))
	_push_win()

func _step(pc: PackedByteArray, pack: PackedFloat32Array, n: int) -> void:
	if not _ready_gpu: return
	if n > 0: _rd.buffer_update(_buf, 0, n * 16, pack.to_byte_array().slice(0, n * 16))
	var src := _a if _i == 0 else _b; var dst := _b if _i == 0 else _a; _i = 1 - _i
	var key := "s%d" % _i
	if not _sets.has(key) or not _rd.uniform_set_is_valid(_sets[key]):
		var img := RenderingDevice.UNIFORM_TYPE_IMAGE; var buf := RenderingDevice.UNIFORM_TYPE_STORAGE_BUFFER
		var u0 := RDUniform.new(); u0.binding = 0; u0.uniform_type = img; u0.add_id(src)
		var u1 := RDUniform.new(); u1.binding = 1; u1.uniform_type = img; u1.add_id(dst)
		var u2 := RDUniform.new(); u2.binding = 2; u2.uniform_type = buf; u2.add_id(_buf)
		_sets[key] = _rd.uniform_set_create([u0, u1, u2], _sh, 0)
	var l := _rd.compute_list_begin(); _rd.compute_list_bind_compute_pipeline(l, _pipe); _rd.compute_list_bind_uniform_set(l, _sets[key], 0); _rd.compute_list_set_push_constant(l, pc, pc.size()); _rd.compute_list_dispatch(l, N / 8, N / 8, 1); _rd.compute_list_end()
	_rd.texture_copy(dst, _show, Vector3.ZERO, Vector3.ZERO, Vector3(N, N, 1), 0, 0, 0, 0)

func _centre() -> Vector2:
	var o := _origin()
	var car := get_tree().get_first_node_in_group("agents") if get_tree() else null
	if car is Node3D: return Vector2(car.global_position.x + o.x, car.global_position.z + o.z)
	var cam := get_viewport().get_camera_3d() if is_inside_tree() else null
	if cam: return Vector2(cam.global_position.x + o.x, cam.global_position.z + o.z)
	return Vector2(win.x + SIZE * .5, win.y + SIZE * .5)

func _origin() -> Vector3:                                  # same shift the road shader adds; the getter for the global is editor-only
	var n: Node = get_parent()
	while n:
		if n.get("origin") is Vector3: return n.origin
		n = n.get_parent()
	return Vector3.ZERO

func _rain() -> float:
	if rain_amt > 0.0: return clampf(rain_amt, 0.0, 1.0)
	var sc := get_tree()
	if sc and sc.get("rig") is Object and sc.rig.get("weather") is Dictionary: return clampf(float(sc.rig.weather.get("rain", 0.0)), 0.0, 1.0)
	var n: Node = self
	while n:
		if n.get("rig") is Object and n.rig.get("weather") is Dictionary: return clampf(float(n.rig.weather.get("rain", 0.0)), 0.0, 1.0)
		n = n.get_parent()
	return 0.0

func _find_wheels(ctr: Vector2) -> Array:
	var out: Array = []
	var tree := get_tree(); if tree == null: return out
	var o := _origin()
	for n in tree.get_nodes_in_group("agents"):
		if not n is Node3D: continue
		var car := n as Node3D; var b := car.global_basis; var p := car.global_position
		var spd := 0.0; var host := car.get_parent()
		if host and host.get("director") is Object and host.director.has_method("ego"): spd = float(host.director.ego().get("speed", 0.0))
		var fwd := -car.global_basis.z * spd
		for s in [Vector3(-.81, 0, -1.23), Vector3(.81, 0, -1.23), Vector3(-.8, 0, 1.23), Vector3(.8, 0, 1.23)]:
			var q: Vector3 = p + b * s; out.append({"x": q.x + o.x, "z": q.z + o.z, "vx": fwd.x, "vz": fwd.z})
	return out

func _push_win() -> void:
	_scan -= 1
	if _scan <= 0 and is_inside_tree(): _scan = 30; _mats.clear(); _walk(get_tree().root)
	for m in _mats:
		if is_instance_valid(m): m.set_shader_parameter("puddle_sim", shown); m.set_shader_parameter("puddle_win", win)

func _walk(n: Node) -> void:
	if n is MeshInstance3D:
		var m := (n as MeshInstance3D).material_override
		if m is ShaderMaterial and m.shader and _has(m): _mats.append(m)
		var mesh := (n as MeshInstance3D).mesh
		if mesh:
			for s in mesh.get_surface_count():
				var sm := mesh.surface_get_material(s)
				if sm is ShaderMaterial and _has(sm) and not _mats.has(sm): _mats.append(sm)
	for c in n.get_children(): _walk(c)

func _has(m: ShaderMaterial) -> bool:
	for u in m.shader.get_shader_uniform_list():
		if u.name == "puddle_sim": return true
	return false

func bind(m: ShaderMaterial) -> void:
	if not _mats.has(m): _mats.append(m)
	if shown: m.set_shader_parameter("puddle_sim", shown)
	m.set_shader_parameter("puddle_win", win)

func _exit_tree() -> void:
	win.w = 0.0
	for m in _mats:
		if is_instance_valid(m): m.set_shader_parameter("puddle_win", win)
	if shown: shown.texture_rd_rid = RID()
	if _rd == null: return
	for r in _own: _rd.free_rid(r)
	_own.clear(); _ready_gpu = false

func _code() -> String:
	return """#version 450
layout(local_size_x = 8, local_size_y = 8) in;
layout(set = 0, binding = 0, rg16f) uniform restrict readonly image2D A;
layout(set = 0, binding = 1, rg16f) uniform restrict writeonly image2D B;
layout(set = 0, binding = 2, std430) restrict readonly buffer W { vec4 wheel[]; };
layout(push_constant, std430) uniform PC { vec2 corner; vec2 shift; float dx; float damp; float c2; float rain; float time; int wheels; int drops; int reset; } pc;
vec2 at(ivec2 p) { ivec2 q = p + ivec2(pc.shift); ivec2 M = imageSize(A); if (pc.reset > 0 || any(lessThan(q, ivec2(0))) || any(greaterThanEqual(q, M))) return vec2(0.0); return imageLoad(A, q).rg; }
float hh(float n) { return fract(sin(n * 127.1 + floor(pc.time * 30.0) * 19.0) * 43758.5); }
void main() {
	ivec2 p = ivec2(gl_GlobalInvocationID.xy); ivec2 M = imageSize(B); if (any(greaterThanEqual(p, M))) return;
	vec2 s = at(p), L = at(p + ivec2(-1, 0)), R = at(p + ivec2(1, 0)), U = at(p + ivec2(0, -1)), D = at(p + ivec2(0, 1));
	float h = s.x, prev = s.y, lap = L.x + R.x + U.x + D.x - 4.0 * h;
	float hn = h + pc.damp * ((h - prev) + pc.c2 * lap);
	vec2 w = pc.corner + (vec2(p) + .5) * pc.dx; float hold = 0.0;
	for (int i = 0; i < pc.drops; i++) { vec2 c = vec2(hh(float(i) + .3), hh(float(i) + 4.1)) * vec2(M); float r = distance(vec2(p), c); hn -= .01 * exp(-r * r * .04); }
	for (int i = 0; i < pc.wheels; i++) {
		vec4 b = wheel[i]; vec2 vel = b.zw; float sp = length(vel); vec2 fwd = sp > .2 ? vel / sp : vec2(0.0, 1.0); vec2 side = vec2(-fwd.y, fwd.x); vec2 d = w - b.xy;
		float along = dot(d, fwd), lat = dot(d, side); float trough = exp(-along * along / .16 - lat * lat / .07); float lobe = exp(-(along - .15) * (along - .15) / .22 - (abs(lat) - .38) * (abs(lat) - .38) / .06);
		float bow = exp(-(along - .7) * (along - .7) / .14 - lat * lat / .18); float k = smoothstep(.4, 4.0, sp);
		hn += (-.012 * trough + .008 * lobe + .01 * bow) * k; hold = max(hold, trough);
	}
	vec2 e = min(vec2(p), vec2(M - 1 - p)); hn *= smoothstep(0.0, 8.0, min(e.x, e.y)); hn = clamp(hn, -.04, .04);
	imageStore(B, p, vec4(hn, mix(h, hn, clamp(hold * 1.6, 0.0, .92)), 0.0, 0.0));
}
"""
