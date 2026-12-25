class_name CarProbe extends Node3D
## Reflections of the street in the car. Two probes take turns: one is redrawn a little ahead of the car while the other is shown, then
## they cross-fade, so the reflection never pops and only one probe is drawn at a time. Things on layer 2 (the car) are left out.
var active := true
var _p: Array[ReflectionProbe] = []
var _now := 0
var _fade := 1.0
var _wait := 0
var _at := Vector3(1e9, 0, 0)
func _init() -> void:
	for i in 2:
		var r := ReflectionProbe.new(); r.size = Vector3(26, 16, 26); r.update_mode = ReflectionProbe.UPDATE_ONCE; r.cull_mask = (0xFFFFF & ~2) & ~P992Light.LAYER_EYE
		r.reflection_mask = 2; r.ambient_mode = ReflectionProbe.AMBIENT_DISABLED     # only the car: a lit box would show on the road
		r.max_distance = 160.0; r.mesh_lod_threshold = 6.0; r.enable_shadows = false; r.blend_distance = 4.0; r.intensity = 0.0; add_child(r); _p.append(r)
func cut() -> void: _at = Vector3(1e9, 0, 0)
func shift(d: Vector3) -> void:
	_at += d
	for r in _p: r.position += d
func follow(car: Transform3D, speed: float, delta: float) -> void:
	visible = active
	if not active: return
	var step_m := clampf(speed * 0.8, 6.0, 26.0); var ahead := car.origin - car.basis.z * step_m * 0.6 + Vector3.UP * 1.4
	if _fade >= 1.0 and _at.distance_to(ahead) > step_m:
		_now = 1 - _now; _p[_now].position = ahead; _at = ahead; _fade = 0.0; _wait = 8     # one face a frame, then its blurred copies
	if _wait > 0: _wait -= 1; return
	_fade = minf(1.0, _fade + delta / 0.45)
	_p[_now].intensity = maxf(_fade, 0.001); _p[1 - _now].intensity = 1.0 - _fade
