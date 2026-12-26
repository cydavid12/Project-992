class_name Rows extends RefCounted
## The instance rows of a MultiMesh that came from a file, without stopping the picture.
## Godot keeps them on the graphics chip only. `get_instance_transform`, `get_instance_custom_data`, `buffer`, `duplicate()` and the first `set_instance_...` of such a
## MultiMesh, and `duplicate()` or `surface_get_arrays` of a mesh, fetch them back with buffer_get_data (mesh_storage.cpp, _multimesh_make_local): the engine sends off what
## it has, waits until the chip has finished every picture in flight (rendering_device.cpp, _flush_and_stall_for_all_frames), and does that again for every single one.
## A tile of Brickell brings up to a hundred. Here the chip hands them over by itself, two or three pictures later.
static var asked := 0            # since the start: answers wanted and come, for tests and for core/hitches.gd
static var came := 0

## Calls then(rows: PackedFloat32Array): `stride(mm)` numbers an instance, the first twelve are its transform row by row. Never from inside this call when there is a graphics chip.
static func ask(mm: MultiMesh, then: Callable) -> void:
	asked += 1; var size := mm.instance_count * stride(mm) * 4; var rd := RenderingServer.get_rendering_device()
	if rd == null or size == 0: _give(PackedFloat32Array() if size == 0 else mm.buffer, then); return
	# The first half of the buffer: while the engine keeps the places of the picture before in a second half, both hold the same until somebody writes.
	if rd.buffer_get_data_async(RenderingServer.multimesh_get_buffer_rd_rid(mm.get_rid()), _come.bind(then), 0, size) != OK: _give(mm.buffer, then)

## Comes out of the engine's own wait for a finished picture: nothing may be asked of it here, so the answer is handed on at the next quiet moment.
static func _come(data: PackedByteArray, then: Callable) -> void: _give.call_deferred(data.to_float32_array(), then)
static func _give(rows: PackedFloat32Array, then: Callable) -> void:
	came += 1
	if then.is_valid(): then.call(rows)

static func stride(mm: MultiMesh) -> int: return 12 + 4 * int(mm.use_colors) + 4 * int(mm.use_custom_data)
static func at(rows: PackedFloat32Array, i: int) -> Transform3D:
	return Transform3D(Vector3(rows[i], rows[i + 4], rows[i + 8]), Vector3(rows[i + 1], rows[i + 5], rows[i + 9]), Vector3(rows[i + 2], rows[i + 6], rows[i + 10]), Vector3(rows[i + 3], rows[i + 7], rows[i + 11]))

## A MultiMesh of its own with these rows that may be read and written one by one at any time: the engine makes its copy in main memory while nothing is on the chip yet.
static func own(from: MultiMesh, rows: PackedFloat32Array) -> MultiMesh:
	var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.use_colors = from.use_colors; mm.use_custom_data = from.use_custom_data; mm.custom_aabb = from.custom_aabb; mm.mesh = from.mesh
	mm.instance_count = from.instance_count; mm.get_instance_transform(0); mm.buffer = rows; mm.visible_instance_count = from.visible_instance_count; return mm
