class_name CastCrowd extends Node3D
## Draws people. add() everyone each frame, then flush(): one MultiMesh per body and detail level; poses come from a table (shaders/people.gdshader).
const REACH := [10.0, 26.0, 62.0, 170.0]
const STRIDE := 16
var info: Dictionary
var bodies: Array = []
var walkers := PackedInt32Array()        # bodies for the street; hikers are apart
var hikers := PackedInt32Array()
var count := 0
var _mm := []; var _buf := []; var _n := PackedInt32Array(); var _cap := PackedInt32Array()
var _umb: MultiMesh; var _umb_buf := PackedFloat32Array(); var _umb_n := 0

func load_season(season: String) -> bool:
	var p := "res://cast/assets/people_%s.res" % season
	if not ResourceLoader.exists(p): return false
	for c in get_children(): c.queue_free()
	_mm = []; _buf = []; walkers = []; hikers = []
	var r: Resource = load(p); info = r.get_meta("info"); bodies = info.bodies; var mat := ShaderMaterial.new(); mat.shader = load("res://cast/shaders/people.gdshader")
	var t := Texture2DArray.new(); t.create_from_images(r.get_meta("poses"))      # images, not textures: a bake without a display cannot save arrays
	mat.set_shader_parameter("poses", t); mat.set_shader_parameter("palette", ImageTexture.create_from_image(_dressed(r.get_meta("palette")))); mat.set_shader_parameter("colours", float(int(info.colours) + DRESS.size()))
	for i in bodies.size():
		(hikers if bodies[i].kind == "hiker" else walkers).append(i)
		for l in 4: _mm.append(_multi(r.get_meta("meshes")[i][l], mat, l)); _buf.append(PackedFloat32Array())
	_umb = _multi(r.get_meta("umbrella"), mat, 1); _n.resize(_mm.size()); _cap.resize(_mm.size()); _n.fill(0); _cap.fill(0); return true

func _multi(m: Mesh, mat: Material, l: int) -> MultiMesh:
	var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.use_custom_data = true; mm.mesh = m; var n := MultiMeshInstance3D.new(); n.multimesh = mm; n.material_override = mat; n.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
	n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if l < 3 else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; add_child(n); mm.set_meta("node", n); return mm

## Clothes with a meaning, after the 16 mixed sets of every body: set number = info.colours + place in this list. Skin and hair stay the person's own.
const DRESS := [{"Top": Color(0.010, 0.014, 0.032), "Bottom": Color(0.010, 0.013, 0.026), "Shoe": Color(0.01, 0.01, 0.01), "Accent": Color(0.4, 0.3, 0.05)}, {"Top": Color(0.74, 0.72, 0.68), "Bottom": Color(0.76, 0.74, 0.70), "Shoe": Color(0.7, 0.68, 0.64)}, {"Top": Color(0.022, 0.026, 0.040), "Bottom": Color(0.022, 0.026, 0.040), "Shoe": Color(0.015, 0.01, 0.008)}, {"Top": Color(0.012, 0.012, 0.013), "Bottom": Color(0.045, 0.045, 0.05), "Shoe": Color(0.02, 0.02, 0.02)}, {"Top": Color(0.62, 0.62, 0.60), "Bottom": Color(0.03, 0.03, 0.035), "Shoe": Color(0.02, 0.02, 0.02)}]
enum {POLICE, BRIDE, SUIT, CREW, COOK}
func dress(which: int) -> int: return int(info.colours) + which
func _dressed(pal: Image) -> Image:
	var n := int(info.colours); var m := n + DRESS.size(); var out := Image.create_empty(pal.get_width(), bodies.size() * m, false, pal.get_format())
	for b in bodies.size():
		out.blit_rect(pal, Rect2i(0, b * n, pal.get_width(), n), Vector2i(0, b * m))
		for d in DRESS.size():
			out.blit_rect(pal, Rect2i(0, b * n + d * 3, pal.get_width(), 1), Vector2i(0, b * m + n + d))
			for k: String in DRESS[d]: var x := (info.slots as Array).find(k); if x >= 0: var c: Color = DRESS[d][k]; c.a = pal.get_pixel(x, b * n).a; out.set_pixel(x, b * m + n + d, c)
	return out

## Where both wrists are in a clip that holds something: [left, right], relative to the person, front -Z.
func grip(body: int, clip: String, at: float) -> Array:
	var c: Dictionary = bodies[body].clips.get(clip, {})
	if not c.has("grip"): return []
	var f := fposmod(at * float(c.fps), float(c.frames)); var a: Array = c.grip[int(f)]; var b: Array = c.grip[(int(f) + 1) % int(c.frames)]; var u := f - int(f)
	return [Vector3(a[0], a[1], a[2]).lerp(Vector3(b[0], b[1], b[2]), u), Vector3(a[3], a[4], a[5]).lerp(Vector3(b[3], b[4], b[5]), u)]

func has_clip(body: int, clip: String) -> bool: return bodies[body].clips.has(clip)

## Row of the pose table. walk clips: at = metres walked; others: at = seconds.
func row(body: int, clip: String, at: float) -> float:
	var c: Dictionary = bodies[body].clips.get(clip, bodies[body].clips.values()[0]); var f := float(c.frames)
	return float(c.row) + (fposmod(at / float(c.stride), 1.0) * f if c.has("stride") else fposmod(at * float(c.fps), f))

## pos relative to the drawing origin; far = metres to the camera.
func add(body: int, colours: int, pos: Vector3, yaw: float, a: float, b: float, share: float, far: float, umbrella := false) -> void:
	if far > REACH[3]: return
	var l := 0 if far < REACH[0] else 1 if far < REACH[1] else 2 if far < REACH[2] else 3; var k := body * 4 + l; var n := _n[k]; var q: PackedFloat32Array = _buf[k]
	if (n + 1) * STRIDE > q.size(): q.resize((n + 8) * STRIDE); _buf[k] = q
	_n[k] = n + 1; _put(_buf[k], n * STRIDE, pos, yaw, a, b, share, float(body * 64 + colours)); count += 1
	if umbrella:
		if (_umb_n + 1) * STRIDE > _umb_buf.size(): _umb_buf.resize((_umb_n + 16) * STRIDE)
		_put(_umb_buf, _umb_n * STRIDE, pos, yaw, a, b, share, float(body * 64 + colours)); _umb_n += 1

static func _put(q: PackedFloat32Array, o: int, p: Vector3, yaw: float, a: float, b: float, share: float, who: float) -> void:
	var c := cos(yaw); var s := sin(yaw)
	q[o] = c; q[o + 1] = 0.0; q[o + 2] = s; q[o + 3] = p.x; q[o + 4] = 0.0; q[o + 5] = 1.0; q[o + 6] = 0.0; q[o + 7] = p.y; q[o + 8] = -s; q[o + 9] = 0.0; q[o + 10] = c; q[o + 11] = p.z
	q[o + 12] = a; q[o + 13] = b; q[o + 14] = share; q[o + 15] = who

func flush() -> void:
	for k in _mm.size(): _send(_mm[k], _buf[k], _n[k]); _n[k] = 0
	if _umb: _send(_umb, _umb_buf, _umb_n)
	_umb_n = 0; count = 0

func _send(mm: MultiMesh, q: PackedFloat32Array, n: int) -> void:
	var node: MultiMeshInstance3D = mm.get_meta("node"); node.visible = n > 0
	if n == 0: return
	if mm.instance_count * STRIDE != q.size(): mm.instance_count = q.size() / STRIDE
	mm.buffer = q; mm.visible_instance_count = n
