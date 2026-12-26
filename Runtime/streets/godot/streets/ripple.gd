class_name Ripple992 extends Node
## Waves that tyres push through standing water: one field of 256 x 256 cells over 24 m round the camera's car, read by every road shader (`weather()` in surface.gdshaderinc) through two globals.
## Rain is not in it: a cell is 9 cm, a drop's ring is finer, so `ripple()` in the shader still draws those. Cost: one dispatch over 65,536 cells a frame and one copy (0.26 MB), only while
## water stands on the road and a car near it moves, and 2 s longer. Dry road: nothing runs. Off: `on = false`.
const N := 256; const SIZE := 24.0; const CELL := SIZE / N; const CARS := 4
const WHEELS := [Vector3(-.81, 0, -1.23), Vector3(.81, 0, -1.23), Vector3(-.8, 0, 1.23), Vector3(.8, 0, 1.23)]
var on := true; var steps := 0; var shown := Texture2DRD.new(); var corner := Vector2(1e9, 0); var stamps := PackedFloat32Array(); var left := 0.0
var _rd: RenderingDevice; var _sh: RID; var _pipe: RID; var _tex: Array[RID] = []; var _sets: Array[RID] = []; var _buf: RID; var _i := 0; var _ready_gpu := false; var _was := {}; var _told := false

func _ready() -> void:
	if RenderingServer.get_rendering_device(): RenderingServer.call_on_render_thread(_setup)
func _setup() -> void:
	_rd = RenderingServer.get_rendering_device(); var file := load((get_script() as Script).resource_path.get_base_dir() + "/ripple.glsl") as RDShaderFile
	if file == null: return
	_sh = _rd.shader_create_from_spirv(file.get_spirv()); _pipe = _rd.compute_pipeline_create(_sh); var f := RDTextureFormat.new(); f.format = RenderingDevice.DATA_FORMAT_R16G16_SFLOAT; f.width = N; f.height = N
	f.usage_bits = RenderingDevice.TEXTURE_USAGE_SAMPLING_BIT | RenderingDevice.TEXTURE_USAGE_STORAGE_BIT | RenderingDevice.TEXTURE_USAGE_CAN_COPY_FROM_BIT | RenderingDevice.TEXTURE_USAGE_CAN_COPY_TO_BIT
	for i in 3: _tex.append(_rd.texture_create(f, RDTextureView.new())); _rd.texture_clear(_tex[i], Color(0, 0, 0, 0), 0, 1, 0, 1)
	_buf = _rd.storage_buffer_create(CARS * 4 * 32)
	for i in 2:
		var us: Array[RDUniform] = []
		for q in [[0, RenderingDevice.UNIFORM_TYPE_IMAGE, _tex[i]], [1, RenderingDevice.UNIFORM_TYPE_IMAGE, _tex[1 - i]], [2, RenderingDevice.UNIFORM_TYPE_STORAGE_BUFFER, _buf]]: var u := RDUniform.new(); u.binding = q[0]; u.uniform_type = q[1]; u.add_id(q[2]); us.append(u)
		_sets.append(_rd.uniform_set_create(us, _sh, 0))
	shown.texture_rd_rid = _tex[2]; _ready_gpu = true

## Every frame. wet: the director's wetness (puddles stand from .45); origin: what the road shader adds to a position; cars: nodes, the first is the camera's car.
func step(delta: float, wet: float, origin: Vector3, cars: Array) -> void:
	stamps.clear(); left = maxf(left - delta, 0.0); var o := Vector2(origin.x, origin.z)
	if on and wet > .45 and delta > 0.0 and not cars.is_empty() and is_instance_valid(cars[0]):
		var c := _at(cars[0], o); var near := cars.filter(func(n: Variant) -> bool: return is_instance_valid(n) and n is Node3D and n.visible and _at(n, o).distance_to(c) < SIZE * .5 + 3.0); near.sort_custom(func(a: Node3D, b: Node3D) -> bool: return _at(a, o).distance_squared_to(c) < _at(b, o).distance_squared_to(c)); var now := {}
		for n: Node3D in near.slice(0, CARS):
			for k in 4:
				var p := n.global_transform * (WHEELS[k] as Vector3); var q := Vector2(p.x, p.z) + o; var id := [n.get_instance_id(), k]; now[id] = q; var b: Vector2 = _was.get(id, q)
				if b.distance_to(q) > .02 and b.distance_to(q) < 4.0: stamps.append_array([b.x, b.y, q.x, q.y, b.distance_to(q) / delta, 0, 0, 0])
		_was = now
		if not stamps.is_empty(): left = 2.0
		var a := (c / CELL).round() * CELL - Vector2.ONE * SIZE * .5; var shift := Vector2i(((a - corner) / CELL).round()) if corner.x < 1e8 and corner.distance_to(a) < SIZE else Vector2i(9999, 0)
		if left > 0.0 and _ready_gpu: corner = a; steps += 1; RenderingServer.call_on_render_thread(_gpu.bind(shift, a, minf(delta, .05), stamps.duplicate()))
	elif left <= 0.0: _was = {}
	var live := left > 0.0 and _ready_gpu and steps > 0
	if live and not _told: RenderingServer.global_shader_parameter_set("p992_puddle", shown)
	if live or _told: RenderingServer.global_shader_parameter_set("p992_puddle_win", Vector4(corner.x, corner.y, SIZE, 1.0 if live else 0.0))
	_told = live
	if not live: corner = Vector2(1e9, 0)
static func _at(n: Node3D, o: Vector2) -> Vector2: return Vector2(n.global_position.x, n.global_position.z) + o
func _gpu(shift: Vector2i, a: Vector2, dt: float, st: PackedFloat32Array) -> void:
	if not _ready_gpu: return
	if st.size(): _rd.buffer_update(_buf, 0, st.size() * 4, st.to_byte_array())
	var pc := PackedFloat32Array([a.x, a.y]).to_byte_array(); pc.append_array(PackedInt32Array([shift.x, shift.y]).to_byte_array()); pc.append_array(PackedFloat32Array([CELL, dt]).to_byte_array()); pc.append_array(PackedInt32Array([st.size() / 8, 0]).to_byte_array())
	var l := _rd.compute_list_begin(); _rd.compute_list_bind_compute_pipeline(l, _pipe); _rd.compute_list_bind_uniform_set(l, _sets[_i], 0); _rd.compute_list_set_push_constant(l, pc, pc.size()); _rd.compute_list_dispatch(l, N / 8, N / 8, 1); _rd.compute_list_end()
	_i = 1 - _i; _rd.texture_copy(_tex[_i], _tex[2], Vector3.ZERO, Vector3.ZERO, Vector3(N, N, 1), 0, 0, 0, 0)
func _exit_tree() -> void:
	if _told: RenderingServer.global_shader_parameter_set("p992_puddle_win", Vector4.ZERO)
	_told = false; shown.texture_rd_rid = RID(); if _ready_gpu: _ready_gpu = false; RenderingServer.call_on_render_thread(_free)
func _free() -> void:
	for r: RID in _tex + ([_buf, _sh] as Array[RID]): _rd.free_rid(r)
