extends Node3D
## Far Miami, loaded once for the place. Vertices stay in absolute metres; follow() carries the floating origin.
## One material, up to four meshes. A tower's tile in the streamer fades it out, so the near city does not pop.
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
var _code := ""

func _dir() -> String:
	if FileAccess.file_exists("res://skyline/pack.bin"): return "res://skyline"      # plugged into the app; the only way inside an exported one
	if FileAccess.file_exists("res://pack.bin"): return ProjectSettings.globalize_path("res://")
	return ProjectSettings.globalize_path("res://").path_join("../skyline")

func setup(main: Node = null) -> bool:
	_main = main
	var dir := _dir()
	var path := dir.path_join("pack.bin")
	if not FileAccess.file_exists(path): push_warning("skyline: no pack"); return false
	_code = FileAccess.get_file_as_string(dir.path_join("facade.gdshader"))
	var sh := Shader.new(); sh.code = _code
	_mat = ShaderMaterial.new(); _mat.shader = sh
	var images: Array[Image] = []
	for i in 8:
		var file := dir.path_join("tex/%d.png" % i); var im: Image = null
		if ResourceLoader.exists(file, "Texture2D"): im = (load(file) as Texture2D).get_image()      # an exported app holds the imported picture, not the PNG
		elif FileAccess.file_exists(file): im = Image.load_from_file(file)
		if im == null: push_warning("skyline: texture %d" % i); return false
		im.generate_mipmaps(); images.append(im)
	var arr := Texture2DArray.new()
	if arr.create_from_images(images) != OK: return false
	var f := FileAccess.open(path, FileAccess.READ)
	if f.get_buffer(4).get_string_from_ascii() != "SKY1": return false
	if _s32(f.get_32()) != 1: return false
	var nsec := f.get_32(); var nbuild := f.get_32(); tris = _s32(f.get_32())
	_x0 = _s32(f.get_32()); _y0 = _s32(f.get_32()); _nx = _s32(f.get_32()); _ny = _s32(f.get_32())
	if _nx < 1 or _ny < 1 or _nx * _ny > 200000: return false
	var verts := 0
	for s in nsec:
		var nv := f.get_32(); var ni := f.get_32()
		if nv == 0: continue
		var all := f.get_buffer(nv * 48).to_float32_array()
		var idx := f.get_buffer(ni * 4).to_int32_array()
		var P := PackedVector3Array(); var N := PackedVector3Array(); var U := PackedVector2Array(); var C := PackedFloat32Array()
		P.resize(nv); N.resize(nv); U.resize(nv); C.resize(nv * 4)
		for i in nv:
			var o := i * 12
			P[i] = Vector3(all[o], all[o + 1], all[o + 2]); N[i] = Vector3(all[o + 3], all[o + 4], all[o + 5]); U[i] = Vector2(all[o + 6], all[o + 7])
			C[i * 4] = all[o + 8]; C[i * 4 + 1] = all[o + 9]; C[i * 4 + 2] = all[o + 10]; C[i * 4 + 3] = all[o + 11]
		var arrays: Array = []; arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX] = P; arrays[Mesh.ARRAY_NORMAL] = N; arrays[Mesh.ARRAY_TEX_UV] = U; arrays[Mesh.ARRAY_CUSTOM0] = C; arrays[Mesh.ARRAY_INDEX] = idx
		var mesh := ArrayMesh.new()
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays, [], {}, Mesh.ARRAY_CUSTOM_RGBA_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT)
		mesh.surface_set_material(0, _mat)
		var mi := MeshInstance3D.new(); mi.mesh = mesh; mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; mi.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
		add_child(mi)
		verts += nv
	buildings.clear()
	for i in nbuild:
		buildings.append({"id": _s32(f.get_32()), "tx": _s16(f.get_16()), "ty": _s16(f.get_16()), "h": f.get_float(), "cx": f.get_float(), "cz": f.get_float(), "style": f.get_8(), "sec": f.get_8(), "mark": f.get_8(), "scan": f.get_8()})
	_hide = Image.create(_nx, _ny, false, Image.FORMAT_R8); _hide.fill(Color(0, 0, 0))
	_hide_tex = ImageTexture.create_from_image(_hide)
	_fade = PackedFloat32Array(); _fade.resize(_nx * _ny); _fade.fill(0.0)
	_mat.set_shader_parameter("facade", arr)
	_mat.set_shader_parameter("hide_map", _hide_tex)
	_mat.set_shader_parameter("hide_origin", Vector2(_x0, _y0))
	_mat.set_shader_parameter("extra_refl", 0.15)
	_mat.set_shader_parameter("sun_dir", Vector3.UP)
	# vertices 48 B, indices 4 B, eight 512×256 layers plus mips. The PNGs on disk are smaller.
	gpu_bytes = verts * 48 + tris * 3 * 4 + int(512.0 * 256.0 * 4.0 * 8.0 * 1.33)
	var mj := dir.path_join("meta.json")
	if FileAccess.file_exists(mj): meta = JSON.parse_string(FileAccess.get_file_as_string(mj))
	return buildings.size() > 0

func follow(origin: PackedFloat64Array, loaded: Dictionary, delta := 0.0) -> void:
	if origin.size() >= 3: position = Vector3(-origin[0], -origin[1], -origin[2])
	if not enabled or _mat == null: return
	if _main != null and _main.get("rig") != null and _main.rig.get("sun_dir") != null: _mat.set_shader_parameter("sun_dir", _main.rig.sun_dir)
	var step := 1.0 if delta <= 0.0 or delta >= FADE_S else delta / FADE_S
	var changed := false
	for i in _fade.size():
		var tx := _x0 + (i % _nx); var ty := _y0 + int(i / _nx)
		var goal := 1.0 if loaded.has(Vector2i(tx, ty)) else 0.0
		var nxt := goal if step >= 1.0 else move_toward(_fade[i], goal, step)
		if absf(nxt - _fade[i]) > 0.0005:
			_fade[i] = nxt; _hide.set_pixel(i % _nx, int(i / _nx), Color(nxt, 0, 0)); changed = true
	if changed: _hide_tex.update(_hide)

## Empty string means the pack, the budget and the handover all hold. Headless: no picture.
func prove() -> String:
	if buildings.size() < 200 or buildings.size() > 600: return "count %d" % buildings.size()
	if tris > 250000 or tris < 1000: return "tris %d" % tris
	if gpu_bytes > 60 * 1048576: return "gpu %d" % gpu_bytes
	var draws := 0
	for c in get_children():
		if c is MeshInstance3D: draws += 1
	if draws < 1 or draws > 4: return "draws %d" % draws
	var marks := 0; var scanned := 0
	var seen := {}
	for b in buildings:
		if b.h < 34.95: return "short %s" % b.h
		if b.tx < _x0 or b.ty < _y0 or b.tx >= _x0 + _nx or b.ty >= _y0 + _ny: return "tile outside"
		marks += int(b.mark); scanned += int(b.scan); seen[Vector2i(b.tx, b.ty)] = true
	if marks < 6: return "landmarks %d" % marks
	if scanned < 1: return "no scanned roof"
	var credit := str(meta.get("credit", ""))
	if not ("OpenStreetMap" in credit and "ODbL" in credit): return "credit"
	if not ("discard" in _code and "p992_night" in _code): return "shader"
	var a: Vector2i = seen.keys()[0]
	var other := Vector2i.ZERO
	for k in seen:
		if k != a: other = k; break
	if other == a: return "one tile"
	follow(PackedFloat64Array([128.0, 0.0, -64.0]), {a: true}, 1.0)
	if position.distance_to(Vector3(-128, 0, 64)) > 0.01: return "origin"
	if _hide.get_pixel(a.x - _x0, a.y - _y0).r < 0.99: return "hidden tile stayed"
	if _hide.get_pixel(other.x - _x0, other.y - _y0).r > 0.01: return "other tile hidden"
	# the same tile coming back in view must return, not stay discarded
	follow(PackedFloat64Array([0, 0, 0]), {}, 1.0)
	if _hide.get_pixel(a.x - _x0, a.y - _y0).r > 0.01: return "did not return"
	return ""

func _s16(u: int) -> int: return u - 65536 if u >= 32768 else u
func _s32(u: int) -> int: return u - 4294967296 if u >= 2147483648 else u
