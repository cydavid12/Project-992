class_name Fall extends MultiMeshInstance3D
## Rain and snow round the camera. `quality` 0..1 scales the number of drops.
var quality := 1.0
var _m := ShaderMaterial.new()
var _drift := Vector3.ZERO
func _init() -> void:
	_m.shader = load("res://shaders/fall.gdshader"); var q := QuadMesh.new(); q.material = _m
	multimesh = MultiMesh.new(); multimesh.transform_format = MultiMesh.TRANSFORM_3D; multimesh.mesh = q; multimesh.instance_count = 9000
	for i in 9000: multimesh.set_instance_transform(i, Transform3D.IDENTITY)
	custom_aabb = AABB(Vector3.ONE * -1e5, Vector3.ONE * 2e5); cast_shadow = SHADOW_CASTING_SETTING_OFF; gi_mode = GI_MODE_DISABLED; layers = 2; visible = false
func follow(cam: Camera3D, cam_world: Vector3, cam_velocity: Vector3, w: Dictionary, light: Color, delta: float) -> void:
	var rain: float = w.get("rain", 0.0); var snow: float = w.get("snowfall", 0.0); var amount := maxf(rain, snow); visible = amount > 0.02
	if not visible: return
	var v := Vector3(w.get("wind_x", 0.0), -1.4 if snow > rain else -8.5, w.get("wind_z", 0.0)); _drift += v * delta
	_drift = Vector3(fposmod(_drift.x, 24.0), fposmod(_drift.y, 12.0), fposmod(_drift.z, 24.0))
	multimesh.visible_instance_count = int(9000 * clampf(amount, 0.0, 1.0) * quality)
	for kv: Array in [["snow", 1.0 if snow > rain else 0.0], ["eye", Vector3(fposmod(cam_world.x, 24.0), fposmod(cam_world.y, 12.0), fposmod(cam_world.z, 24.0))], ["drift", _drift], ["speed", v - cam_velocity], ["light", Vector3(light.r, light.g, light.b)]]: _m.set_shader_parameter(kv[0], kv[1])
