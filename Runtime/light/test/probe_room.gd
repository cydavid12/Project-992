extends SceneTree
## Does the chain of street probes fit the engine's atlas, and is every wanted station lit?  godot --headless --path Runtime/app -s ../light/test/probe_room.gd
func _initialize() -> void:
	var room: int = ProjectSettings.get_setting("rendering/reflections/reflection_atlas/reflection_count"); var bad := 0
	for v: float in [0.0, 8.0, 14.0, 31.0]:
		var p: Node3D = load("res://light/street_probes.gd").new(); p.mirror = false; root.add_child(p); var at := 0.0; var late := 0; var most := 0
		for i in 30 * 90:
			at += v / 30.0; var way := PackedVector3Array(); for k in 27: way.append(Vector3(0, 0, -at - k * 10.0))
			p.update(Vector3(0, 0, -at), way, 1.0 / 30.0); most = maxi(most, p._live.size() + p._old.size() + int(not p._cook.is_empty()))
			if i > 150: for s in range(int(at / p.spacing), int(at / p.spacing) + 4): late += int(not p._live.has(s))
		print("%4.0f m/s: %d probes made, %d at once, room for %d; stations of the next 90 m missing in %d frames" % [v, p._made, most, room, late]); bad += int(p._made + 1 > room) + late; p.free()
	quit(int(bad > 0))
