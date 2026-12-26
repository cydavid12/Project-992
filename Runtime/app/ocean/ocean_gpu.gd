class_name OceanGpu992 extends RefCounted
## The compute side of ocean.gd. Every function here runs on the render thread.
const N := 256; const FL := 256; const MIPS := 7; const MIRROR := Vector2i(768, 304)
var M := 512; var F := 1024; var WK := 512          ## set to 8 before setup() where the shore solver or the wake window never runs: 69 MB less
var dir := ""; var ready := false; var rd: RenderingDevice; var sh := {}; var pipe := {}; var own: Array[RID] = []; var disp: RID; var slope: RID; var flux: RID; var slope_v: Array[RID] = []; var state: Array[RID] = []; var foam: Array[RID] = []; var drift: Array[RID] = []; var wake: Array[RID] = []
## What the material reads. These never change identity: a texture swapped under a material leaves it with a dead uniform set. foam[1], drift[1], wake[1] are the scratch side.
var foam_i := 0; var wake_i := 0; var shown_foam := -1; var resting := false; var first := true; var lin: RID; var rep: RID; var h0: RID; var spec: RID; var kern: RID; var boat_buf: RID; var bed_seen: RID; var fresh := true; var acc := 0.0; var sets := {}; var cpu := []; var cpu_corner := Vector2.ZERO; var cap := .35; var wake_left := 0.0; var cpu_t := [0.0, 0.0]; var dist: Array[RID] = []; var bay: RID; var flow_bed: RID; var smear: RID; var smear_v: Array[RID] = []; var held := 0.0; var layers_seen := 0

func _tex(fmt: int, w: int, layers := 1, mips := 1, high := 0) -> RID:
	var f := RDTextureFormat.new(); f.format = fmt; f.width = w; f.height = high if high else w; f.array_layers = layers; f.mipmaps = mips; f.texture_type = RenderingDevice.TEXTURE_TYPE_2D_ARRAY if layers > 1 else RenderingDevice.TEXTURE_TYPE_2D
	f.usage_bits = RenderingDevice.TEXTURE_USAGE_SAMPLING_BIT | RenderingDevice.TEXTURE_USAGE_STORAGE_BIT | RenderingDevice.TEXTURE_USAGE_CAN_COPY_FROM_BIT | RenderingDevice.TEXTURE_USAGE_CAN_COPY_TO_BIT | RenderingDevice.TEXTURE_USAGE_CAN_UPDATE_BIT
	var r := rd.texture_create(f, RDTextureView.new())
	rd.texture_clear(r, Color(0, 0, 0, 0), 0, mips, 0, layers); own.append(r); return r
func setup() -> void:
	rd = RenderingServer.get_rendering_device()
	for k in ["fft", "mip", "shore", "foam", "wake", "flow", "blur"]: sh[k] = rd.shader_create_from_spirv((load(dir + "/" + k + ".glsl") as RDShaderFile).get_spirv()); own.append(sh[k]); pipe[k] = rd.compute_pipeline_create(sh[k])
	var H := RenderingDevice.DATA_FORMAT_R16G16B16A16_SFLOAT; disp = _tex(H, N, 4); slope = _tex(H, N, 4, MIPS); flux = _tex(H, N); for i in 3: state.append(_tex(RenderingDevice.DATA_FORMAT_R32G32B32A32_SFLOAT, M))
	for i in 3: foam.append(_tex(H, F)); drift.append(_tex(H, F)); wake.append(_tex(H, WK))          # two to work in, the third for the material
	for i in 2: dist.append(_tex(H, FL))
	bay = _tex(H, FL); smear = _tex(H, MIRROR.x, 4, 1, MIRROR.y)
	for i in 4: smear_v.append(rd.texture_create_shared_from_slice(RDTextureView.new(), smear, i, 0))
	for m in MIPS: var v := rd.texture_create_shared_from_slice(RDTextureView.new(), slope, 0, m, 1, RenderingDevice.TEXTURE_SLICE_2D_ARRAY); slope_v.append(v)
	h0 = rd.storage_buffer_create(4 * N * N * 16); spec = rd.storage_buffer_create(4 * N * N * 32); own.append_array([h0, spec]); boat_buf = rd.storage_buffer_create(16 * 32); own.append(boat_buf)
	var s := RDSamplerState.new(); s.mag_filter = RenderingDevice.SAMPLER_FILTER_LINEAR; s.min_filter = RenderingDevice.SAMPLER_FILTER_LINEAR; lin = rd.sampler_create(s); s.repeat_u = RenderingDevice.SAMPLER_REPEAT_MODE_REPEAT; s.repeat_v = RenderingDevice.SAMPLER_REPEAT_MODE_REPEAT; rep = rd.sampler_create(s); own.append_array([lin, rep])
	# |k| as a convolution, in cell units: G(r) = 1 / 2 pi * integral q^2 exp(-.35 q^2) J0(q r) dq. (The published iWave normalises G(0) to 1, which makes waves run too fast.)
	var g := PackedFloat32Array(); var total := 0.0
	for j in range(-6, 7): for i in range(-6, 7):
		var r := sqrt(float(i * i + j * j)); var a := 0.0
		for n in 400: var q := (n + .5) * .025; a += q * q * exp(-.35 * q * q) * _j0(q * r)
		g.append(a * .025 / TAU); total += a * .025 / TAU
	for i in g.size(): g[i] -= total / g.size()                              # a flat surface feels no force
	kern = rd.storage_buffer_create(g.size() * 4, g.to_byte_array()); own.append(kern); ready = true
func _j0(x: float) -> float:                                              # integral form, good to 1e-6 here
	var s := 0.0
	for k in 64: s += cos(x * sin(PI * (k + .5) / 64.0))
	return s / 64.0
func _u(b: int, type: int, ids: Array) -> RDUniform:
	var u := RDUniform.new(); u.binding = b; u.uniform_type = type as RenderingDevice.UniformType; for i in ids: u.add_id(i)
	return u
func _uset(key: String, shader: String, us: Array) -> RID:
	if not sets.has(key) or not rd.uniform_set_is_valid(sets[key]): sets[key] = rd.uniform_set_create(us, sh[shader], 0)
	return sets[key]
func _run(l: int, k: String, us: RID, pc: PackedByteArray, x: int, y: int, z := 1) -> void:
	rd.compute_list_bind_compute_pipeline(l, pipe[k]); rd.compute_list_bind_uniform_set(l, us, 0); if pc.size() > 0: rd.compute_list_set_push_constant(l, pc, pc.size())
	rd.compute_list_dispatch(l, x, y, z); rd.compute_list_add_barrier(l)
func _pc(ints: Array, fl: Array) -> PackedByteArray:                        # leading ints, then floats, padded to 16 bytes
	var b := PackedInt32Array(ints).to_byte_array(); b.append_array(PackedFloat32Array(fl).to_byte_array()); while b.size() % 16: b.append_array([0, 0, 0, 0])
	return b

func frame(j: Dictionary) -> void:
	if not ready: return
	var IMG := RenderingDevice.UNIFORM_TYPE_IMAGE; var BUF := RenderingDevice.UNIFORM_TYPE_STORAGE_BUFFER; var SMP := RenderingDevice.UNIFORM_TYPE_SAMPLER_WITH_TEXTURE; var s: Dictionary = j.sea; var w: Vector2 = j.wind
	# Asked for BEFORE a compute list is open: every question to the RenderingServer first carries out what the loading threads have ordered (rendering_server_default.h, FUNC2RC:
	# command_queue.flush_if_pending). Inside a list the instances of a tile loading just then were refused ("Updating buffers is forbidden during creation of a compute list") and lost.
	var bed := RID(); var open := RID()
	if j.shore or (j.get("flow", false) and j.get("frebuild", false)): bed = RenderingServer.texture_get_rd_texture(j.bed); open = RenderingServer.texture_get_rd_texture(j.open)
	var us := _uset("fft", "fft", [_u(0, BUF, [h0]), _u(1, BUF, [spec]), _u(2, IMG, [disp]), _u(3, IMG, [slope_v[0]]), _u(4, IMG, [flux])]); var l := rd.compute_list_begin()
	# whitecap threshold: calibrated so that coverage follows 3.84e-6 U^3.41
	cap = clampf(.30 + .018 * w.length(), .3, .62) if w.length() > 3.0 else -1.0
	held += j.dt; var fdt := held; var lay: int = 4 if first else int(j.get("layers", 4)); layers_seen = lay; if lay > 0: held = 0.0
	var fp := func(m: int) -> PackedByteArray: return _pc([m], [j.t, fdt, w.length(), w.angle(), s.fetch, s.depth, s.chop, s.swell.x, s.swell.y, s.swell.z, s.swell.w, s.swell2.x, s.swell2.y, s.swell2.z, s.swell2.w, cap, s.seed, s.gain, 0.0])
	if j.spectrum or first: _run(l, "fft", us, fp.call(0), 1, N, 4)
	# The patches of short waves (2, then 3) come last in the arrays: with the nearest water far away they rest, and the dispatch simply ends earlier.
	if lay > 0: for m in [1, 2, 3, 4]: _run(l, "fft", us, fp.call(m), 1, N, lay)
	if lay > 0: for m in range(1, MIPS): var d := (N >> m); _run(l, "mip", _uset("mip%d" % m, "mip", [_u(0, IMG, [slope_v[m - 1]]), _u(1, IMG, [slope_v[m]])]), PackedByteArray(), (d + 7) / 8, (d + 7) / 8, lay)
	if j.shore:
		if bed_seen != j.bed: bed_seen = j.bed; fresh = true; for k in sets.keys(): if k.begins_with("sh"): sets.erase(k)
		if resting: resting = false; fresh = true
		var c: Vector2 = j.corner; var sf: Vector2i = j.shift; var re: Vector4 = j.rect; if fresh: sf = Vector2i(99999, 0)
		var sp := func(st: int, dt: float, q: Vector2i) -> PackedByteArray: var b := _pc([st], [dt, 1.0, j.level, c.x, c.y]); b.resize(24); b.append_array(PackedInt32Array([q.x, q.y]).to_byte_array()); b.append_array(PackedFloat32Array([re.x, re.y, re.z, re.w, minf(s.depth, 14.0), j.t, j.exposed, 0]).to_byte_array()); return b
		var st := func(a: int, b: int, d: int) -> RID: return _uset("sh%d%d%d" % [a, b, d], "shore", [_u(0, IMG, [state[a]]), _u(1, IMG, [state[b]]), _u(2, IMG, [state[d]]), _u(3, SMP, [lin, bed]), _u(4, SMP, [rep, flux]), _u(5, SMP, [lin, open])])
		var g := M / 8
		if sf != Vector2i.ZERO: _run(l, "shore", st.call(1, 0, 2), sp.call(0, 0.0, sf), g, g); _copy(l, 2, 0, st, sp, g)
		var steps := clampi(ceili(j.dt * (sqrt(9.81 * 1.25 * minf(s.depth, 14.0)) + 2.0) / .42), 1, 6); var dt: float = j.dt / steps
		if dt > 1e-5:
			for i in steps: _run(l, "shore", st.call(1, 0, 2), sp.call(1, dt, Vector2i.ZERO), g, g); _run(l, "shore", st.call(0, 2, 1), sp.call(2, dt, Vector2i.ZERO), g, g); _copy(l, 1, 0, st, sp, g)
		var o := foam_i; foam_i = 1 - o; var fs := _uset("foam%d" % o, "foam", [_u(0, SMP, [lin, state[0]]), _u(1, SMP, [lin, foam[o]]), _u(2, SMP, [lin, drift[o]]), _u(3, IMG, [foam[1 - o]]), _u(4, IMG, [drift[1 - o]])]); var big := sf.x > 9999; var sv := Vector2.ZERO if big else Vector2(sf) / M
		shown_foam = 1 - o; _run(l, "foam", fs, _pc([], [j.dt, 1.0, j.t, 8.0, c.x, c.y, sv.x, sv.y, 1.0 if big else 0.0, 0, 0, 0]), F / 8, F / 8)
	var bt := PackedFloat32Array(); var n := mini(j.boats.size(), 16)
	for i in n: var b: Dictionary = j.boats[i]; bt.append_array([b.x, b.z, -sin(b.yaw), -cos(b.yaw), b.get("length", 9.0) * .5, b.get("beam", 2.8) * .5, b.get("draught", .5), b.get("speed", 0.0)])
	_flow(l, j, bed, open); rd.compute_list_end(); if n: rd.buffer_update(boat_buf, 0, bt.size() * 4, bt.to_byte_array())
	acc = minf(acc + j.dt, .1); l = rd.compute_list_begin(); var ws: Vector2i = j.wshift; var wc: Vector2 = j.wcorner                # fixed 60 Hz steps keep the wake model stable
	var was := wake_i; wake_left = 45.0 if n > 0 else maxf(wake_left - j.dt, 0.0)
	if wake_left <= 0.0: acc = 0.0; ws = Vector2i.ZERO                                  # no boat for 45 s: the wake model sleeps
	while acc > 1.0 / 60.0 or ws != Vector2i.ZERO:
		var o := wake_i; wake_i = 1 - o; var b := PackedFloat32Array([wc.x, wc.y]).to_byte_array(); b.append_array(PackedInt32Array([ws.x, ws.y]).to_byte_array()); b.append_array(PackedFloat32Array([1.0 / 60.0, .5]).to_byte_array()); b.append_array(PackedInt32Array([n, 0]).to_byte_array())
		_run(l, "wake", _uset("wake%d" % o, "wake", [_u(0, IMG, [wake[o]]), _u(1, IMG, [wake[1 - o]]), _u(2, BUF, [kern]), _u(3, BUF, [boat_buf])]), b, WK / 8, WK / 8); acc = maxf(acc - 1.0 / 60.0, 0.0); ws = Vector2i.ZERO
	rd.compute_list_end(); fresh = fresh and not j.shore; first = false
	if shown_foam >= 0: _show(foam[shown_foam], foam[2], F); _show(drift[shown_foam], drift[2], F); shown_foam = -1
	if wake_i != was: _show(wake[wake_i], wake[2], WK)
	if not j.shore: resting = true
	if j.read: _readback(j)
func _flow(l: int, j: Dictionary, bed: RID, open: RID) -> void:
	if not j.get("flow", false) or not j.get("frebuild", false) or not j.get("bed", null): return
	if bed != flow_bed: flow_bed = bed; for k in sets.keys(): if str(k).begins_with("fl"): sets.erase(k)
	var SMP := RenderingDevice.UNIFORM_TYPE_SAMPLER_WITH_TEXTURE; var IMG := RenderingDevice.UNIFORM_TYPE_IMAGE
	var pc := func(mode: int, step: int) -> PackedByteArray:
		var rect: Vector4 = j.get("rect", Vector4()); var c: Vector2 = j.get("fcorner", Vector2.ZERO); var td: Vector2 = j.get("ftide", Vector2(.2, 1.0))
		var b := PackedFloat32Array([rect.x, rect.y, rect.z, rect.w, c.x, c.y, td.x, td.y, j.level, j.fdx]).to_byte_array(); b.append_array(PackedInt32Array([mode, step]).to_byte_array()); return b
	var us := func(key: String, a: RID, b: RID) -> RID: return _uset(key, "flow", [_u(0, SMP, [lin, bed]), _u(1, IMG, [a]), _u(2, IMG, [b]), _u(3, SMP, [lin, open])])
	_run(l, "flow", us.call("fli", dist[1], dist[0]), pc.call(0, 0), FL / 8, FL / 8)
	var src_i := 0
	for step in [128, 64, 32, 16, 8, 4, 2, 1]: var dst_i := 1 - src_i; _run(l, "flow", us.call("flj%d" % src_i, dist[src_i], dist[dst_i]), pc.call(1, step), FL / 8, FL / 8); src_i = dst_i
	_run(l, "flow", us.call("flf", dist[0], bay), pc.call(2, 0), FL / 8, FL / 8)
## The mirror picture, taken in the engine frame before, into its four smeared copies.
func smear_mirror(pic: RID) -> void:
	var src := RenderingServer.texture_get_rd_texture(pic); if not ready or not src.is_valid(): return
	var SMP := RenderingDevice.UNIFORM_TYPE_SAMPLER_WITH_TEXTURE; var IMG := RenderingDevice.UNIFORM_TYPE_IMAGE; var l := rd.compute_list_begin()
	for i in 4: _run(l, "blur", _uset("bl%d%d" % [i, src.get_id() if i == 0 else 0], "blur", [_u(0, SMP, [lin, src if i == 0 else smear_v[i - 1]]), _u(1, IMG, [smear_v[i]])]), PackedInt32Array([i, 0, 0, 0]).to_byte_array(), MIRROR.x / 8, MIRROR.y / 8)
	rd.compute_list_end()
func _show(a: RID, b: RID, w: int) -> void: rd.texture_copy(a, b, Vector3.ZERO, Vector3.ZERO, Vector3(w, w, 1), 0, 0, 0, 0)
func _copy(l: int, a: int, b: int, st: Callable, sp: Callable, g: int) -> void:   # state a to b with the shift pass (no shift)
	var other := 3 - a - b; _run(l, "shore", st.call(other, a, b), sp.call(0, 0.0, Vector2i.ZERO), g, g)
## Wave heights for the CPU. Crash of 25 December (index 1896 out of 64): `frame` can run many times without a drawn picture (loading, window not drawn), and every
## request then joined the same engine frame. Twenty of them (6.4 MB each) filled the engine's 128 MB for downloads; when that happens at the first piece of
## a request, Godot 4.8 empties its list but keeps the request's old place in it (rendering_device.cpp, texture_get_data_async: flush_frames asks for frame_local_count > 0).
## So: only when somebody asks (ocean.gd, height_at), and never before the last request has come back. At most 6.4 of 128 MB can then be waiting, drawn or not.
var waiting := 0; var asked_n := 0; var held_n := 0; var came_n := 0
func _readback(j: Dictionary) -> void:
	if waiting > 0: held_n += 1; return
	if cpu.is_empty(): cpu = [Image.create_empty(N, N, false, Image.FORMAT_RGBAH), Image.create_empty(N, N, false, Image.FORMAT_RGBAH), null]
	var at: float = j.t; asked_n += 1
	for c in 2: _fetch(disp, c, func(d: PackedByteArray) -> void: cpu[c] = Image.create_from_data(N, N, false, Image.FORMAT_RGBAH, d.slice(0, N * N * 8)); cpu_t[c] = at)
	if not j.shore: cpu[2] = null; return
	var k: Vector2 = j.corner; _fetch(state[0], 0, func(d: PackedByteArray) -> void: cpu[2] = Image.create_from_data(M, M, false, Image.FORMAT_RGBAF, d); cpu_corner = k)
func _fetch(t: RID, layer: int, then: Callable) -> void:
	waiting += 1
	if rd.texture_get_data_async(t, layer, func(d: PackedByteArray) -> void: waiting -= 1; came_n += 1; then.call(d)) != OK: waiting -= 1
func free_all() -> void:
	for r in slope_v + smear_v: rd.free_rid(r)
	for r in own: rd.free_rid(r)
	own.clear(); ready = false
