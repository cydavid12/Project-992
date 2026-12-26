extends Node3D
## Far Miami, loaded once for the place. Vertices stay in absolute metres; follow() carries the floating origin.
## One material, five meshes. When the streamer has a tile, what stands on it here draws back inside the real houses and is gone (FADE_S); no pop, no dither.
const FADE_S := 0.35
var enabled := true
var buildings: Array = []
var meta := {}
var tris := 0
var gpu_bytes := 0
var _mat: ShaderMaterial
var _hide: Image
var _hide_tex: ImageTexture
var _fade: PackedFloat32Array
var _x0 := 0
var _y0 := 0
var _nx := 1
var _ny := 1
var _main: Node
var _loaded := {}
var _moving := false
var _young := {}               # tiles whose near level also has the towers that are younger than the map

## Beside this script: res://skyline in the app and in the package, res:// in its own test project.
func _dir() -> String: return (get_script() as Script).resource_path.get_base_dir()

func setup(main: Node = null) -> bool:
	_main = main; var dir := _dir(); var f := FileAccess.open(dir.path_join("pack.bin"), FileAccess.READ)
	if f == null or f.get_buffer(4).get_string_from_ascii() != "SKY3": push_warning("skyline: no pack in " + dir); return false
	var nsec := f.get_32(); var nbuild := f.get_32(); tris = f.get_32(); _x0 = _s32(f.get_32()); _y0 = _s32(f.get_32()); _nx = f.get_32(); _ny = f.get_32()
	var b := _unpack(f, f.get_32())
	if b.is_empty() or _nx < 1 or _ny < 1 or _nx * _ny > 200000: push_warning("skyline: pack damaged"); return false
	var sh := load(dir.path_join("facade.gdshader")) as Shader
	if sh == null: push_warning("skyline: no shader"); return false
	_mat = ShaderMaterial.new(); _mat.shader = sh; var at := 0; gpu_bytes = 0
	for s in nsec:
		var nv := b.decode_u32(at); var ni := b.decode_u32(at + 4); at += 8; var a: Array = []; a.resize(Mesh.ARRAY_MAX); var cut := []
		for size: int in [12, 12, 8, 16, 4, 4, 4]: cut.append(b.slice(at, at + nv * size)); at += nv * size
		a[Mesh.ARRAY_VERTEX] = cut[0].to_vector3_array(); a[Mesh.ARRAY_NORMAL] = cut[1].to_vector3_array(); a[Mesh.ARRAY_TEX_UV] = cut[2].to_vector2_array()
		a[Mesh.ARRAY_CUSTOM0] = cut[3].to_float32_array(); a[Mesh.ARRAY_CUSTOM1] = cut[4]; a[Mesh.ARRAY_CUSTOM2] = cut[5]; a[Mesh.ARRAY_COLOR] = _colours(cut[6]); a[Mesh.ARRAY_INDEX] = b.slice(at, at + ni * 4).to_int32_array(); at += ni * 4
		var mesh := ArrayMesh.new(); mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a, [], {}, Mesh.ARRAY_CUSTOM_RGBA_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT | Mesh.ARRAY_CUSTOM_RGBA8_UNORM << Mesh.ARRAY_FORMAT_CUSTOM1_SHIFT | Mesh.ARRAY_CUSTOM_RGBA8_UNORM << Mesh.ARRAY_FORMAT_CUSTOM2_SHIFT)
		mesh.surface_set_material(0, _mat); mesh.custom_aabb = mesh.get_aabb().grow(6.0)
		var mi := MeshInstance3D.new(); mi.mesh = mesh; mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; mi.gi_mode = GeometryInstance3D.GI_MODE_DISABLED; add_child(mi)
		gpu_bytes += nv * 52 + ni * 4
	for slot: String in ["facade", "rooms"]:
		var side := b.decode_u32(at); var count := b.decode_u32(at + 4); var bytes := b.decode_u32(at + 8); at += 12; var images: Array[Image] = []
		for i in count: images.append(Image.create_from_data(side, side, true, Image.FORMAT_RGBA8, b.slice(at, at + bytes))); at += bytes; gpu_bytes += bytes
		var arr := Texture2DArray.new()
		if arr.create_from_images(images) != OK: return false
		_mat.set_shader_parameter(slot, arr)
	buildings.clear()
	for i in nbuild:
		buildings.append({"id": b.decode_s32(at), "tx": b.decode_s32(at + 4), "ty": b.decode_s32(at + 8), "h": b.decode_float(at + 12), "cx": b.decode_float(at + 16), "cz": b.decode_float(at + 20), "mark": b.decode_s32(at + 24), "scan": b.decode_s32(at + 28)}); at += 32
	_hide = Image.create(_nx, _ny, false, Image.FORMAT_RG8); _hide_tex = ImageTexture.create_from_image(_hide); _fade.resize(_nx * _ny); _fade.fill(0.0)
	_mat.set_shader_parameter("hide_map", _hide_tex); _mat.set_shader_parameter("hide_origin", Vector2(_x0, _y0))
	var text := FileAccess.get_file_as_string(dir.path_join("meta.json"))
	if text != "": meta = JSON.parse_string(text)
	return buildings.size() > 0

func _colours(b: PackedByteArray) -> PackedColorArray:
	var out := PackedColorArray(); out.resize(b.size() / 4)
	for i in out.size(): out[i] = Color8(b[i * 4], b[i * 4 + 1], b[i * 4 + 2], b[i * 4 + 3])
	return out

func _unpack(f: FileAccess, size: int) -> PackedByteArray:
	return f.get_buffer(f.get_length() - f.get_position()).decompress(size, FileAccess.COMPRESSION_DEFLATE) if size > 0 and size < 200000000 else PackedByteArray()

func follow(origin: PackedFloat64Array, loaded: Dictionary, delta := 0.0) -> void:
	if origin.size() >= 3: position = Vector3(-origin[0], -origin[1], -origin[2])
	if not enabled or _mat == null: return
	if _main != null and _main.get("rig") != null and _main.rig.get("sun_dir") != null: _mat.set_shader_parameter("sun_dir", _main.rig.sun_dir)
	var near := {}
	for t: Vector2i in loaded:
		if not _left_out(t, loaded[t]): near[t] = _knows(t, loaded[t])
	var same := near.size() == _loaded.size() and _loaded.has_all(near.keys())
	if same and not _moving: return
	_loaded = near
	var step := 1.0 if delta <= 0.0 or delta >= FADE_S else delta / FADE_S; _moving = false
	for i in _fade.size():
		var goal := 1.0 if _loaded.has(Vector2i(_x0 + i % _nx, _y0 + i / _nx)) else 0.0
		if _fade[i] == goal: continue
		_fade[i] = move_toward(_fade[i], goal, step); var at := Vector2i(_x0 + i % _nx, _y0 + i / _nx); if goal > 0.0: _young[at] = _loaded[at]
		_hide.set_pixel(i % _nx, i / _nx, Color(_fade[i], _fade[i] if _young.get(at, false) else 0.0, 0)); _moving = _moving or _fade[i] != goal
	_hide_tex.update(_hide)

## worldgen marks near levels that hold the towers built after the map was drawn (`known_towers`); without the mark those stay ours.
func _knows(t: Vector2i, held: Variant) -> bool:
	if _main == null or not held is Dictionary or _main.get("tiles") == null or _main.tiles.source == null: return false
	var lods: Array = _main.tiles.source.lods(t); var n := int(held.get("lod", 0))
	return n < lods.size() and bool((lods[n] as Dictionary).get("known_towers", false))

## A tile shown at a far level that worldgen built without these towers (`far_towers` in world.json) leaves them to us until its near level comes.
func _left_out(t: Vector2i, held: Variant) -> bool:
	if _main == null or not held is Dictionary or _main.get("tiles") == null or _main.tiles.source == null: return false
	var lods: Array = _main.tiles.source.lods(t); var n := int(held.get("lod", 0))
	return n < lods.size() and bool((lods[n] as Dictionary).get("far_towers", false))

## Empty string means the pack, the budget and the handover all hold. Headless: no picture.
func prove() -> String:
	if buildings.size() < 200 or buildings.size() > 640: return "count %d" % buildings.size()
	if tris > 120000 or tris < 1000: return "tris %d" % tris
	if gpu_bytes > 24 * 1048576: return "gpu %d" % gpu_bytes
	var draws := 0; var real_tris := 0
	for c in get_children():
		if c is MeshInstance3D: draws += 1; real_tris += (c.mesh as ArrayMesh).surface_get_array_index_len(0) / 3
	if draws < 1 or draws > 5: return "draws %d" % draws
	if real_tris != tris: return "triangles %d, the pack says %d" % [real_tris, tris]
	var marks := 0; var scanned := 0; var seen := {}
	for b in buildings:
		if b.h < 34.95: return "short %s" % b.h
		if b.tx < _x0 or b.ty < _y0 or b.tx >= _x0 + _nx or b.ty >= _y0 + _ny: return "tile outside"
		if Vector2i(floori(b.cx / 256.0), floori(b.cz / 256.0)) != Vector2i(b.tx, b.ty): return "tile of another place"
		marks += b.mark; scanned += b.scan; seen[Vector2i(b.tx, b.ty)] = true
	if marks < 6: return "landmarks %d" % marks
	if scanned < 1: return "no scanned roof"
	var credit := str(meta.get("credit", ""))
	if not ("OpenStreetMap" in credit and "ODbL" in credit): return "credit"
	if "discard" in _mat.shader.code.get_slice("shader_type", 1) or not "p992_night" in _mat.shader.code: return "shader"
	# every wall faces outward: Godot's front is clockwise, so the cross product points against the normal
	var arrays := (get_child(0) as MeshInstance3D).mesh.surface_get_arrays(0); var P: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]; var N: PackedVector3Array = arrays[Mesh.ARRAY_NORMAL]; var I: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
	for i in range(0, I.size(), 3):
		var c := (P[I[i + 1]] - P[I[i]]).cross(P[I[i + 2]] - P[I[i]])
		if c.length() > 0.5 and c.dot(N[I[i]]) > 0.0: return "wall %d inside out" % (i / 3)
	var keys := seen.keys(); var a: Vector2i = keys[0]; var other: Vector2i = keys[-1]
	if other == a: return "one tile"
	follow(PackedFloat64Array([128.0, 0.0, -64.0]), {a: true}, 1.0)
	if position.distance_to(Vector3(-128, 0, 64)) > 0.01: return "origin"
	if _hidden(a) < 0.99: return "hidden tile stayed"
	if _hidden(other) > 0.01: return "other tile hidden"
	follow(PackedFloat64Array([0, 0, 0]), {}, FADE_S * 0.5)
	if absf(_hidden(a) - 0.5) > 0.02: return "no soft change"
	for i in 3: follow(PackedFloat64Array([0, 0, 0]), {}, FADE_S * 0.5)
	return "did not return" if _hidden(a) > 0.01 or _moving else ""

## True once the near city stands on this tile: whoever keeps a finer model of a tower shows it then, never both.
func gives_way(t: Vector2i) -> bool: return not enabled or t.x < _x0 or t.y < _y0 or t.x >= _x0 + _nx or t.y >= _y0 + _ny or _hidden(t) > 0.5

func _hidden(t: Vector2i) -> float: return _hide.get_pixel(t.x - _x0, t.y - _y0).r
func _s32(u: int) -> int: return u - 4294967296 if u >= 2147483648 else u
