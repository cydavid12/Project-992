extends Node3D
## One tunnel half (mouth, own bore, half that leads to the join) from Runtime/venue/tunnels.py, shaped to the road it stands on.
## Local frame: road surface in the mouth plane at the origin, tunnel towards -Z, open cut towards +Z.
const DIR := "res://venue/assets/tunnels/"
const BORE := 140.0
const OPEN := 40.0
const FULL := BORE + OPEN            # = PORTAL_LEN of Runtime/director/build_graph.py
var place := ""
var ahead := ""                      # whose lining leads to the join
var half_width := 6.0
var join_width := 6.0
var slope := 0.0
var lamps := []                      # [Vector3, Color, watts] of the outer and near piece
var _parts := {}
static var _mesh := {}
static var _info := {}

static func have(p: String) -> bool: return ResourceLoader.exists(DIR + p + "_mouth.res")
static func mesh(n: String) -> Mesh:
	if not _mesh.has(n): _mesh[n] = Loads.take(DIR + n + ".res") if ResourceLoader.exists(DIR + n + ".res") else null
	return _mesh[n]
static func info(p: String) -> Dictionary:
	if not _info.has(p): _info[p] = JSON.parse_string(FileAccess.get_file_as_string(DIR + p + ".json"))
	return _info[p]
static func files(p: String) -> PackedStringArray:
	return PackedStringArray([DIR + p + "_mouth.res", DIR + p + "_outer.res", DIR + p + "_near.res"])

func _part(slot: String, n: String) -> void:
	var m := mesh(n) if n != "" else null; var i: MeshInstance3D = _parts.get(slot)
	if i == null:
		i = MeshInstance3D.new(); i.extra_cull_margin = 14.0; i.gi_mode = GeometryInstance3D.GI_MODE_DISABLED; add_child(i); _parts[slot] = i
	if i.mesh != m: i.mesh = m

## lanes: right of the divider, left of it, width; yellow: colour of the divider
func setup(p: String, half: float, rise: float, lanes: Vector3, yellow: bool) -> void:
	place = p; half_width = half; join_width = half; slope = rise
	_part("mouth", p + "_mouth"); _part("outer", p + "_outer"); toward(p, "")
	for i: MeshInstance3D in _parts.values(): i.set_instance_shader_parameter("lanes", Vector4(lanes.x, lanes.y, lanes.z, 1.0 if yellow else 0.0))
	reshape(half)

func toward(near: String, sign_for := "") -> void:
	ahead = near; _part("near", near + "_near"); _part("sign", "sign_%s_%s" % [place, sign_for] if sign_for != "" and sign_for != place else "")
	lamps = []
	for q: Array in [[place, -50.0, 1.0], [near, -200.0, -50.0]]:
		for l: Dictionary in info(q[0]).lamps:
			if l.at[2] > q[1] and l.at[2] <= q[2]: lamps.append([Vector3(l.at[0], l.at[1], l.at[2]), Color(l.rgb[0], l.rgb[1], l.rgb[2]), float(l.watts)])
	reshape(join_width)

func reshape(join: float, on := 1.0) -> void:
	join_width = join
	for i: MeshInstance3D in _parts.values(): i.set_instance_shader_parameter("shape", Vector4(half_width, join, slope, on))
func clip(lo: float, hi: float) -> void:
	for k: String in ["mouth", "outer"]: _parts[k].set_instance_shader_parameter("clip", Vector2(lo, hi))
func daylight(nits: Vector3) -> void:
	for i: MeshInstance3D in _parts.values(): i.set_instance_shader_parameter("outside", nits)

## The same shape as shaders/warp.gdshaderinc. x: metres inside the mouth (negative in the open cut).
func width_at(x: float) -> float: return lerpf(join_width, half_width, smoothstep(20.0, 110.0, BORE - x))
static func rise(s: float, x: float) -> float:
	var t := clampf((x - 30.0) / 80.0, 0.0, 1.0)
	return s * (x if x < 30.0 else 30.0 + 80.0 * (t - t * t * t + 0.5 * t * t * t * t))
static func grade(s: float, x: float) -> float: return s * (1.0 - smoothstep(30.0, 110.0, x))
