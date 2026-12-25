class_name BannerPlane extends Node3D
## A small high-wing plane that pulls cloth letters across the bay, as they do off Miami Beach every dry day. Built from code: about 1,500
## triangles for the plane, 100 a letter; five draw calls while it is there, none otherwise. It throws no shadow: it flies far out over the water.
const SPEED := 23.0           # m/s over the ground, about 45 knots: what banner pilots fly
const LETTER := 2.13          # seven-foot letters
const ROPE := 34.0
const AWAY := 950.0
const HIGH := 92.0
var at := PackedFloat64Array([0.0, 0.0, 0.0])
var way := Vector3.FORWARD
var t := 0.0
var length := 0.0
var _cloth := ShaderMaterial.new()
var _prop: MeshInstance3D

static func _paint(c: Color, rough := 0.35, metal := 0.0) -> StandardMaterial3D:
	var m := StandardMaterial3D.new(); m.albedo_color = c; m.roughness = rough; m.metallic = metal; m.cull_mode = BaseMaterial3D.CULL_DISABLED; return m

## Smooth skin over rings of points; every ring has the same number.
static func _skin(rings: Array) -> ArrayMesh:
	var s := SurfaceTool.new(); s.begin(Mesh.PRIMITIVE_TRIANGLES); s.set_smooth_group(0); var n: int = rings[0].size()
	for r: PackedVector3Array in rings: for p in r: s.add_vertex(p)
	for i in rings.size() - 1: for k in n: var a := i * n + k; var b := i * n + (k + 1) % n; for q: int in [a, b, a + n, b, b + n, a + n]: s.add_index(q)
	s.generate_normals(); return s.commit()

static func _oval(z: float, y: float, rx: float, ry: float, n := 14) -> PackedVector3Array:
	var o := PackedVector3Array(); for k in n: var a := TAU * k / n; var c := cos(a); var s := sin(a); o.append(Vector3(rx * signf(c) * pow(absf(c), 0.8), y + ry * signf(s) * pow(absf(s), 0.8), z))
	return o

## A wing section at `p`: chord `c` along z, thickness `h`; `up` is the direction of its thickness.
static func _foil(p: Vector3, c: float, h: float, up: Vector3) -> PackedVector3Array:
	var o := PackedVector3Array(); for q: Array in [[0.0, 0.0], [0.05, 0.55], [0.3, 1.0], [0.65, 0.62], [1.0, 0.04], [0.65, -0.15], [0.3, -0.25], [0.05, -0.25]]: o.append(p + Vector3(0, 0, q[0] * c) + up * q[1] * h)
	return o

func _add(m: Mesh, mat: Material, p := Vector3.ZERO) -> MeshInstance3D:
	var i := MeshInstance3D.new(); i.mesh = m; i.material_override = mat; i.position = p; i.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; i.gi_mode = GeometryInstance3D.GI_MODE_DISABLED; add_child(i); return i

## Nose towards -Z. White with a red spine: nobody's livery.
func build(text: String) -> void:
	var white := _paint(Color(0.80, 0.80, 0.77)); var red := _paint(Color(0.42, 0.03, 0.03)); var dark := _paint(Color(0.02, 0.025, 0.03), 0.08); var grey := _paint(Color(0.12, 0.12, 0.12), 0.7)
	_add(_skin([_oval(-2.55, 0, 0.02, 0.02), _oval(-2.45, 0, 0.30, 0.30), _oval(-2.0, 0, 0.46, 0.44), _oval(-1.2, 0.04, 0.52, 0.52), _oval(-0.6, 0.16, 0.54, 0.66), _oval(0.6, 0.18, 0.52, 0.66), _oval(1.5, 0.10, 0.40, 0.46), _oval(3.0, 0.10, 0.22, 0.27), _oval(4.5, 0.16, 0.05, 0.16), _oval(4.6, 0.16, 0.01, 0.02)]), white)
	_add(_skin([_oval(-0.95, 0.42, 0.30, 0.10), _oval(-0.62, 0.52, 0.55, 0.24), _oval(0.75, 0.52, 0.535, 0.24), _oval(1.25, 0.40, 0.40, 0.10)]), dark)
	_add(_skin([_oval(-2.47, 0.20, 0.14, 0.12, 8), _oval(-1.0, 0.36, 0.24, 0.24, 8), _oval(1.2, 0.47, 0.26, 0.13, 8), _oval(4.45, 0.24, 0.03, 0.10, 8)]), red)
	var wing := []; for x: float in [-5.45, -5.35, -4.6, -1.0, 1.0, 4.6, 5.35, 5.45]: var a := absf(x); wing.append(_foil(Vector3(x, 0.86 + 0.02 * a, -0.62 + 0.03 * maxf(a - 2.4, 0.0)), 1.6 if a < 4.0 else 1.42 if a < 5.0 else 1.0 if a < 5.4 else 0.5, 0.19 if a < 4.0 else 0.15 if a < 5.0 else 0.07 if a < 5.4 else 0.01, Vector3.UP))
	_add(_skin(wing), white); var tail := []; for x: float in [-1.7, -1.55, 0.0, 1.55, 1.7]: var a := absf(x); tail.append(_foil(Vector3(x, 0.20, 3.75 + 0.16 * a), 0.95 - 0.22 * a, 0.07 if a < 1.6 else 0.01, Vector3.UP))
	_add(_skin(tail), red); _add(_skin([_foil(Vector3(0, 0.20, 3.35), 1.35, 0.05, Vector3.RIGHT), _foil(Vector3(0, 0.9, 3.85), 0.90, 0.05, Vector3.RIGHT), _foil(Vector3(0, 1.45, 4.15), 0.60, 0.04, Vector3.RIGHT), _foil(Vector3(0, 1.52, 4.30), 0.30, 0.01, Vector3.RIGHT)]), red)
	for side: float in [-1.0, 1.0]:
		var bar := CylinderMesh.new(); bar.top_radius = 0.035; bar.bottom_radius = 0.035; bar.height = 2.65; bar.radial_segments = 6; bar.rings = 1; _add(bar, white, Vector3(side * 1.55, 0.27, 0.0)).rotation.z = -side * 1.12
		var leg := CylinderMesh.new(); leg.top_radius = 0.03; leg.bottom_radius = 0.03; leg.height = 0.95; leg.radial_segments = 6; leg.rings = 1; _add(leg, white, Vector3(side * 0.75, -0.62, 0.1)).rotation.z = side * 0.75
		var tyre := CylinderMesh.new(); tyre.top_radius = 0.21; tyre.bottom_radius = 0.21; tyre.height = 0.16; tyre.radial_segments = 14; tyre.rings = 1; _add(tyre, grey, Vector3(side * 1.08, -0.95, 0.1)).rotation.z = PI / 2.0
	var blur := StandardMaterial3D.new(); blur.albedo_color = Color(0.25, 0.25, 0.25, 0.16); blur.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA; blur.cull_mode = BaseMaterial3D.CULL_DISABLED; blur.roughness = 0.6
	var disc := CylinderMesh.new(); disc.top_radius = 0.95; disc.bottom_radius = 0.95; disc.height = 0.01; disc.radial_segments = 28; disc.rings = 1; _prop = _add(disc, blur, Vector3(0, 0, -2.6)); _prop.rotation.x = PI / 2.0
	# Rope, pole, letters. The letters stand in the plane of the flight and read from the left side of the aircraft, nearest the plane first.
	var rope := CylinderMesh.new(); rope.top_radius = 0.02; rope.bottom_radius = 0.02; rope.height = ROPE; rope.radial_segments = 4; rope.rings = 1; var r := _add(rope, grey, Vector3(0, -1.3, 4.0 + ROPE * 0.5)); r.rotation.x = PI / 2.0 + 0.075
	var pole := CylinderMesh.new(); pole.top_radius = 0.03; pole.bottom_radius = 0.03; pole.height = LETTER * 1.25; pole.radial_segments = 6; pole.rings = 1; _add(pole, grey, Vector3(0, -2.6, 4.0 + ROPE))
	var words := TextMesh.new(); words.text = text; words.font_size = 64; words.depth = 0.0; words.curve_step = 1.0; var bold := FontVariation.new(); bold.base_font = ThemeDB.fallback_font; bold.spacing_glyph = 7; words.font = bold
	words.horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT; words.pixel_size = LETTER / 46.0; length = words.get_aabb().size.x
	_cloth.shader = load("res://shaders/banner.gdshader"); var cloth := _add(words, _cloth, Vector3(0, -2.6, 4.4 + ROPE)); cloth.rotation.y = -PI / 2.0; cloth.extra_cull_margin = 4.0
	_ribbon(cloth, grey)

## The two lines that hold the letters together, top and bottom.
func _ribbon(cloth: Node3D, _mat_: Material) -> void:
	var line := ShaderMaterial.new(); line.shader = _cloth.shader; line.set_shader_parameter("dye", Color(0.05, 0.05, 0.05)); _lines = line
	for y: float in [-LETTER * 0.62, 0.0, LETTER * 0.62]:
		var s := SurfaceTool.new(); s.begin(Mesh.PRIMITIVE_TRIANGLES); var n := int(length / 0.8) + 1
		for i in n + 1: for h: float in [-0.018, 0.018]: s.add_vertex(Vector3(length * i / n, y + h, 0.0))
		for i in n: for q: int in [0, 1, 2, 1, 3, 2]: s.add_index(i * 2 + q)
		var m := MeshInstance3D.new(); m.mesh = s.commit(); m.material_override = line; m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; m.extra_cull_margin = 4.0; cloth.add_child(m)
var _lines: ShaderMaterial

## It comes in from the right, crosses ahead towards the left and a little away: the letters read, and it is never over the car while they do.
func start(text: String, from: PackedFloat64Array, dir: Vector3) -> void:
	build(text); dir.y = 0.0; dir = dir.normalized(); var right := dir.cross(Vector3.UP); way = (dir * 0.45 - right).normalized()
	at = PackedFloat64Array([from[0] + dir.x * (AWAY - 130.0) + right.x * 480.0, from[1] + HIGH, from[2] + dir.z * (AWAY - 130.0) + right.z * 480.0]); basis = Basis.looking_at(way, Vector3.UP); t = 0.0

func fly(delta: float, origin: PackedFloat64Array, wind: float) -> bool:
	t += delta; for k in 3: at[k] += way[k] * SPEED * delta
	var rough := clampf(wind / 10.0, 0.15, 1.0); position = Vector3(at[0] - origin[0], at[1] - origin[1] + sin(t * 0.5) * 1.6 * rough, at[2] - origin[2])
	basis = Basis.looking_at(way, Vector3.UP) * Basis.from_euler(Vector3(0.035 + 0.012 * sin(t * 0.7), 0.0, 0.03 * rough * sin(t * 0.43)))
	for m: ShaderMaterial in [_cloth, _lines]: m.set_shader_parameter("clock", t)
	return t < 62.0
