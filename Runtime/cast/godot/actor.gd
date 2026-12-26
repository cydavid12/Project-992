class_name CastActor extends Node3D
## Plays one recorded actor (assets/<name>.res): at(seconds) shows that moment, any order. Origin and axes as in HEROES_API / INCIDENTS_API, front -Z.
var info := {}
var material: ShaderMaterial
var bent: ShaderMaterial
var seconds := 0.0
var far_level := 90.0
var _tracks: ImageTexture
var _pairs: Array = []        # [instance, near mesh, far mesh]
static var _kept := {}        # name -> [resource, textures], the last few

static func exists(n: String) -> bool: return ResourceLoader.exists("res://cast/assets/%s.res" % n)

## From a thread if wanted: prepare() reads the file, open() then costs little.
static func prepare(n: String) -> void:
	if not _kept.has(n) and exists(n): ResourceLoader.load_threaded_request("res://cast/assets/%s.res" % n)
static func ready_to_open(n: String) -> bool:
	return _kept.has(n) or ResourceLoader.load_threaded_get_status("res://cast/assets/%s.res" % n) == ResourceLoader.THREAD_LOAD_LOADED

func open(n: String, hologram := false) -> bool:
	if not _kept.has(n):
		if not exists(n): return false
		var p := "res://cast/assets/%s.res" % n; var got: Resource = ResourceLoader.load_threaded_get(p) if ResourceLoader.load_threaded_get_status(p) == ResourceLoader.THREAD_LOAD_LOADED else load(p); var tex: Dictionary = got.get_meta("tex", {})
		if tex.is_empty():
			for k in ["tracks", "look", "vat_p", "vat_n"]:
				if not got.has_meta(k): continue
				tex[k] = ImageTexture.create_from_image(got.get_meta(k))      # where() needs it here; asking the texture stops the picture until the chip is done
				if k == "tracks": got.set_meta("track_image", got.get_meta(k))
				got.remove_meta(k)
			got.set_meta("tex", tex)                         # the loader may hand out this same resource again
		_kept[n] = [got, tex]
		if _kept.size() > 6: _kept.erase(_kept.keys()[0])
	var r: Resource = _kept[n][0]; var t: Dictionary = _kept[n][1]; _tracks = t.tracks; _track = r.get_meta("track_image", null); info = r.get_meta("info"); seconds = (float(info.frames) - 1.0) / float(info.fps); var sh: Shader = load("res://cast/shaders/%s.gdshader" % ("hologram" if hologram else "actor"))
	for kind in ["rigid", "bend"]:
		var l: Array = r.get_meta(kind)
		if l.is_empty(): continue
		var m := ShaderMaterial.new(); m.shader = sh
		for k: String in t: m.set_shader_parameter(k, t[k])
		if kind == "bend": m.set_shader_parameter("bends", true); m.set_shader_parameter("rows", int(info.vat_rows)); m.set_shader_parameter("width", int(info.vat_width)); bent = m
		else: material = m
		var i := MeshInstance3D.new(); i.mesh = l[0]; i.material_override = m; i.gi_mode = GeometryInstance3D.GI_MODE_DISABLED; i.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF if hologram else GeometryInstance3D.SHADOW_CASTING_SETTING_ON; add_child(i); _pairs.append([i, l[0], l[1]])
	return true

func set_look(k: String, v: Variant) -> void:
	for m: ShaderMaterial in [material, bent]: if m: m.set_shader_parameter(k, v)

func at(t: float) -> void:
	var f := clampf(t * float(info.get("fps", 15.0)), 0.0, float(info.get("frames", 2)) - 1.002); set_look("frame", f)
	var cam := get_viewport().get_camera_3d() if is_inside_tree() else null
	if cam: for p: Array in _pairs: p[0].mesh = p[1] if cam.global_position.distance_to(global_position) < far_level else p[2]

## Where a named piece is at that moment (local), for smoke and lamps.
func piece(part: String) -> int: return (info.parts as Array).find(part)
var _track: Image
func where(p: int, t: float) -> Vector3:
	if _track == null: _track = _tracks.get_image()
	var f := clampi(int(t * float(info.fps)), 0, int(info.frames) - 1); return Vector3(_track.get_pixel(p * 3, f).a, _track.get_pixel(p * 3 + 1, f).a, _track.get_pixel(p * 3 + 2, f).a)

## False while that piece is hidden (its matrix is then empty).
func shows(p: int, t: float) -> bool:
	where(p, t); var f := clampi(int(t * float(info.fps)), 0, int(info.frames) - 1); var a := _track.get_pixel(p * 3, f); var b := _track.get_pixel(p * 3 + 1, f); return absf(a.r) + absf(a.g) + absf(a.b) + absf(b.r) + absf(b.g) + absf(b.b) > 0.01

## Which way that piece points (its front, local).
func points(p: int, t: float) -> Vector3:
	where(p, t); var f := clampi(int(t * float(info.fps)), 0, int(info.frames) - 1); return -Vector3(_track.get_pixel(p * 3, f).b, _track.get_pixel(p * 3 + 1, f).b, _track.get_pixel(p * 3 + 2, f).b).normalized()
