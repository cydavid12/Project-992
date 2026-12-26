extends SceneTree
## What the cuts of core/speed_plan.gd that came from reading the engine take from the picture: one small made-up street under the app's own light, once with each cut.
##   Tools/draw --path Runtime/app --resolution 960x540 -s tests/cuts.gd -- <folder> [hour]
## base, one_split, thin_sun, plain_sun, no_prepass (.png). Times of the software renderer prove nothing.
func _init() -> void: _go.call_deferred()
func _box(at: Vector3, size: Vector3, c: Color, r := .8) -> void:
	var m := MeshInstance3D.new(); var b := BoxMesh.new(); b.size = size; m.mesh = b; m.position = at; var mt := StandardMaterial3D.new(); mt.albedo_color = c; mt.roughness = r; m.material_override = mt; root.add_child(m)
func _go() -> void:
	var a := OS.get_cmdline_user_args(); var hour := float(a[1]) if a.size() > 1 else 10.0; var rig: Node3D = SkyRig.new(); root.add_child(rig); var cam := Camera3D.new(); root.add_child(cam); cam.current = true; cam.fov = 42.0; cam.far = 30000.0
	cam.look_at_from_position(Vector3(1.6, 1.8, 6), Vector3(-1, 1.6, -30)); var rng := RandomNumberGenerator.new(); rng.seed = 3
	_box(Vector3(0, -.5, -100), Vector3(400, 1, 500), Color(.17, .17, .175), .9); _box(Vector3(-9, .08, -100), Vector3(5, .16, 500), Color(.5, .49, .46)); _box(Vector3(10, .08, -100), Vector3(5, .16, 500), Color(.5, .49, .46))
	for i in 12:
		for s: float in [-1, 1]:
			var h := rng.randf_range(9, 34); var x := s * 17.0; var z := -8.0 - i * 21.0; _box(Vector3(x, h * .5, z), Vector3(11, h, 17), Color.from_hsv(rng.randf_range(.02, .14), .2, .78))
			for k in int(h / 3.2): _box(Vector3(x - s * 5.9, 3.2 * k + 3, z), Vector3(1.1, .18, 14), Color(.8, .79, .76))
			_box(Vector3(s * 7.6, 3, -3 - i * 14.0), Vector3(.14, 6, .14), Color(.3, .3, .3)); _box(Vector3(s * 7.6 - s * .6, 5.9, -3 - i * 14.0), Vector3(1.3, .1, .3), Color(.3, .3, .3))
	_box(Vector3(-1.4, .72, -6), Vector3(1.85, 1.0, 4.4), Color(.5, .03, .02), .3); _box(Vector3(-1.4, .2, -6), Vector3(1.6, .3, 4.0), Color(.02, .02, .02))
	if FileAccess.file_exists("res://nature_assets/species.json"):
		Nature.globals(); var f := NatureField.new(); root.add_child(f); var P := {"palm_coconut|0": [], "liveoak|1": [], "hedge|0": []}
		for i in 9: P["palm_coconut|0"].append_array([-8.6, .1, -10.0 - i * 17.0, i * .7, 1.0, .4, 0.0]); P["liveoak|1"].append_array([9.6, .1, -14.0 - i * 24.0, i * 1.7, .8, .4, 0.0]); P["hedge|0"].append_array([-10.9, .1, -4.0 - i * 3.0, 0.0, 1.0, .4, 0.0])
		f.add_tile("a", [0., 0., 0.], P); f.set_lod(1.0); f.follow(cam, Vector3.ZERO, true)
	var vp := root; vp.scaling_3d_mode = Viewport.SCALING_3D_MODE_FSR2; vp.scaling_3d_scale = .67; rig.apply_quality("medium"); rig.shadow_distance(220.0)
	var rs := RenderingServer; rs.directional_soft_shadow_filter_set_quality(2); rs.directional_shadow_atlas_set_size(4096, false); rig.sun.shadow_contact_shadows_allow = false; ProjectSettings.set_setting("rendering/lights_and_shadows/contact_shadow/enabled", false)
	var utc := Time.get_unix_time_from_datetime_string("2026-12-18T00:00:00") + (hour + 5.0) * 3600.0; var w := {"cloud": .35, "wind_x": 3.0, "wind_z": 1.0}
	for i in 14: rig.update(utc, 25.77, -80.13, w, .033 if i else 0.0); await RenderingServer.frame_post_draw
	for c: String in ["base", "one_split", "thin_sun", "plain_sun", "no_prepass"]:
		rig.shadow_distance(220.0); rig.sun.directional_shadow_blend_splits = c != "one_split"; rs.directional_shadow_atlas_set_size(4096, c == "thin_sun"); rig.sun.light_angular_distance = 0.0 if c == "plain_sun" else .53
		rig.env.ssao_enabled = c != "no_prepass"; rig.env.ssr_enabled = c != "no_prepass"; rig.air.bare = c == "no_prepass"; rig.air.needs_normal_roughness = c != "no_prepass"
		for i in 9: rig.update(utc, 25.77, -80.13, w, .001); rig.env.ssao_enabled = c != "no_prepass"; await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png(a[0].path_join("%s_%d.png" % [c, int(hour)])); print("P992 cuts ", c, " ", Time.get_ticks_msec() / 1000, " s")
	quit()
