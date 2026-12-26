class_name P992Contact
extends MultiMeshInstance3D
## One quad on the ground under a car or a street object. Two triangles, no texture: the shader draws the shape.
## Off: the shadow plan's `contact` flag hides this node. The wide shade is also gated per object so it does not stack on a real shadow.

var _rows := PackedFloat32Array()

func _ready() -> void:
	cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	gi_mode = GeometryInstance3D.GI_MODE_DISABLED
	layers = P992Light.LAYER_EYE
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_custom_data = true
	var q := QuadMesh.new()
	q.orientation = PlaneMesh.FACE_Y
	q.size = Vector2.ONE
	mm.mesh = q
	multimesh = mm
	var m := ShaderMaterial.new()
	m.shader = preload("contact.gdshader")
	material_override = m

func open() -> void:
	_rows = PackedFloat32Array()

func count() -> int:
	return _rows.size() / 16

## quad: metres, yaw: radians around Y (same sign as Node3D), wide: 0..1, kind: 0 blob / 1 car, frac: body width and length over the quad.
func put(at: Vector3, quad: Vector2, yaw: float, wide: float, kind: float, frac: Vector2) -> void:
	var b := Basis(Vector3.UP, yaw); var x := b.x * quad.x; var y := b.y; var z := b.z * quad.y
	_rows.append_array([x.x, y.x, z.x, at.x, x.y, y.y, z.y, at.y, x.z, y.z, z.z, at.z,      # row by row, as a MultiMesh wants it
		 clampf(wide, 0.0, 1.0), kind, frac.x, frac.y])

func close() -> void:
	var mm := multimesh
	var n := count()
	visible = n > 0
	if n == 0: return
	if mm.instance_count < n or mm.instance_count > n * 3 + 64: mm.instance_count = n + n / 4 + 16   # with room: every new count is a new buffer on the graphics chip
	var q := _rows.duplicate()
	q.resize(mm.instance_count * 16)
	mm.buffer = q
	mm.visible_instance_count = n

## 0..1: how much a real sun or moon shadow already darkens the ground. Closed cloud and night fall through, even if the shadow map is still on.
func sun_cover_of(rig) -> float:
	var direct := 0.0
	if rig.sun.visible and rig.sun.shadow_enabled: direct = maxf(direct, rig.sun_klux.dot(P992Light.LUMA))
	if rig.moon.visible and rig.moon.shadow_enabled: direct = maxf(direct, rig.moon.light_intensity_lux / 1000.0)
	var sky: float = rig.sky_klux.dot(P992Light.LUMA)
	return clampf(direct / (direct + sky * 1.35 + 1e-5), 0.0, 1.0)

## 1 when this point is inside a lamp that is actually casting a shadow. `casts` is false for the small parts the lamp atlas skips.
func lamp_on(at: Vector3, lamps: Node, casts: bool) -> float:
	if not casts or lamps == null: return 0.0
	for l in lamps.get("_pool"):
		if not (l is SpotLight3D): continue
		var s: SpotLight3D = l
		if not s.visible or not s.shadow_enabled or s.shadow_opacity < 0.2: continue
		var to := at - s.global_position
		var d := to.length()
		if d > s.spot_range or d < 0.05: continue
		if (-s.global_basis.z).dot(to / d) >= cos(deg_to_rad(s.spot_angle * 0.96)): return 1.0
	return 0.0
