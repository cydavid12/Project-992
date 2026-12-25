extends Node3D
## STAND-IN for Runtime/vehicle: plain boxes at the size of a 992 GT3 RS. Not finished content. Origin on the ground between the axles, front = -Z.
var paint := Color(0.42, 0.43, 0.44)
var _wheels: Array[Node3D] = []
var _tail := StandardMaterial3D.new()

func _box(size: Vector3, at: Vector3, mat: Material) -> void:
	var b := BoxMesh.new(); b.size = size; b.material = mat; var m := MeshInstance3D.new(); m.mesh = b; m.position = at; m.gi_mode = GeometryInstance3D.GI_MODE_DYNAMIC; add_child(m)
func _ready() -> void:
	var p := StandardMaterial3D.new(); p.albedo_color = paint; p.metallic = 0.55; p.roughness = 0.35; p.clearcoat_enabled = true; p.clearcoat_roughness = 0.03
	var g := StandardMaterial3D.new(); g.albedo_color = Color(0.03, 0.035, 0.04); g.roughness = 0.05
	var r := StandardMaterial3D.new(); r.albedo_color = Color(0.05, 0.05, 0.05); r.roughness = 0.9
	_tail.albedo_color = Color(0.3, 0.01, 0.01); _tail.emission_enabled = true; _tail.emission = Color(1.0, 0.03, 0.02)
	_box(Vector3(1.88, 0.55, 4.5), Vector3(0, 0.45, 0), p); _box(Vector3(1.45, 0.5, 2.1), Vector3(0, 0.95, 0.1), g)
	_box(Vector3(1.75, 0.04, 0.35), Vector3(0, 1.3, 2.1), r); _box(Vector3(1.7, 0.05, 0.03), Vector3(0, 0.66, 2.26), _tail)
	for w: Vector3 in [Vector3(-0.82, 0.35, -1.23), Vector3(0.82, 0.35, -1.23), Vector3(-0.8, 0.36, 1.23), Vector3(0.8, 0.36, 1.23)]:
		var c := CylinderMesh.new(); c.top_radius = w.y; c.bottom_radius = w.y; c.height = 0.3; c.material = r
		var h := Node3D.new(); h.position = w; var m := MeshInstance3D.new(); m.mesh = c; m.rotation.z = PI / 2; h.add_child(m); add_child(h); _wheels.append(h)
func drive(s: Dictionary, delta: float) -> void:
	for i in 4:
		if i < 2: _wheels[i].rotation.y = float(s.get("steer", 0.0))
		(_wheels[i].get_child(0) as Node3D).rotate_object_local(Vector3.UP, float(s.get("speed", 0.0)) * delta / 0.35)
	_tail.emission_energy_multiplier = 6.0 if float(s.get("brake", 0.0)) > 0.05 else (1.2 if float(s.get("night", 0.0)) > 0.3 else 0.0)
