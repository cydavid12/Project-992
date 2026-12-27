extends SceneTree
## No plant may be without a whole model for one picture: every kind of Miami, every detail factor of the presets with and without the leaf cut, driven past at 12 to 50 m/s with 18 pictures a second, also while the factor slides.
## godot --headless --path Runtime/nature/test --script res://nature/tools/no_gap.gd        What a set draws is worked out with the shader's own rule (n_fade) from the values the set really has.
const KINDS := ["liveoak", "seagrape", "bougainvillea", "maquis", "hedge", "palm_coconut", "palm_royal", "palm_sabal"]
func _init() -> void: _run.call_deferred()
func _run() -> void:
	Nature.globals(); var cam := Camera3D.new(); root.add_child(cam); cam.fov = 40.; cam.current = true; var n := 0; var bad := 0
	for sp: String in KINDS:
		for speed in [12., 28., 50.]:
			for qs in [[.6, .6], [.45, .45], [1., 1.], [1.8, 1.8], [1.3, .45], [.45, 1.]]:
				var f := NatureField.new(); f.clock = 100.; root.add_child(f); f.add_tile("t", [0., 0., 0.], {sp + "|0": [128., 0., 128., 0., 1., .5, 0.]}); f.set_lod(qs[0]); var z := 380.; var has_card: bool = Nature.info()[sp].has("imp"); var last: float = Nature.ranges(sp)[2]
				cam.global_position = Vector3(133., 1.9, 128. + z); f.follow(cam, Vector3.ZERO, true); f.set_lod(qs[1])
				while z > 9.:
					z -= speed / 18.; f.clock += 1. / 18.; cam.global_position = Vector3(133., 1.9, 128. + z); f.follow(cam); var root_at := Vector3(128., 0., 128.); var best := 0.; var on := []
					for k: String in f.sets:
						var g: MultiMeshInstance3D = f.sets[k]; if not g.visible or k.begins_with("under"): continue
						var part := k.get_slice("|", 2); if part in ["n", "a", "b", "c"]: continue
						var v := 1.
						if part == "card" or part.ends_with("f"): v = fade(g, root_at.distance_to(cam.global_position), g.get_instance_shader_parameter("field_q"))
						best = maxf(best, absf(v)); on.append("%s %.2f" % [part, v])
					if not has_card and root_at.distance_to(cam.global_position) > last * f._q * .79: continue          # sinks into the ground, meant
					n += 1
					if best < .999: bad += 1; if bad < 12: print("GAP %s factor %.2f at %.1f m, %.0f m/s: %s" % [sp, f._q, root_at.distance_to(cam.global_position), speed, on])
				f.free()
	print("no gap: %d looks, %d without a whole model" % [n, bad]); quit(1 if bad else 0)
func fade(g: MultiMeshInstance3D, d: float, q: float) -> float:
	var m: ShaderMaterial = g.multimesh.mesh.surface_get_material(0); var r: Vector2 = m.get_shader_parameter("lod_range"); var l = m.get_shader_parameter("lod_least"); var least: Vector2 = l if l is Vector2 else Vector2.ZERO; var a := maxf(r.x * q, least.x); var b := maxf(r.y * q, least.y)
	var come := 1. if r.x <= 0. else smoothstep(a * .90, a * .95, d); var go := 1. if r.y <= 0. else 1. - smoothstep(b * .95, b, d); return -go if go < 1. else come
