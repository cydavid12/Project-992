extends Node3D
## Impostor atlases: res://bake.tscn -- species[,species] ; writes cache/nature/imp/<sp>_<v>_{a,n,o,s,w}.png and imp.json. 32 or 64 copies of the plant, one per view (species.py VIEW), in one orthographic picture.
func _ready():
	Nature.globals(); RenderingServer.global_shader_parameter_set("p992_wind", Vector2.ZERO); var out := ProjectSettings.globalize_path("res://").path_join("../../../cache/nature/imp").simplify_path(); DirAccess.make_dir_recursive_absolute(out); var jp := out + "/imp.json"; var J = JSON.parse_string(FileAccess.get_file_as_string(jp)) if FileAccess.file_exists(jp) else {}
	var vp := SubViewport.new(); vp.transparent_bg = true; vp.own_world_3d = true; vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS; add_child(vp); var cam := Camera3D.new(); vp.add_child(cam); cam.projection = Camera3D.PROJECTION_ORTHOGONAL; cam.keep_aspect = Camera3D.KEEP_HEIGHT; cam.near = .1; cam.far = 400.; cam.position.z = 200.
	var env := Environment.new(); env.background_mode = Environment.BG_COLOR; env.background_color = Color(0, 0, 0, 0); env.tonemap_mode = Environment.TONE_MAPPER_LINEAR; cam.environment = env
	for sp in OS.get_cmdline_user_args()[0].split(","):
		J[sp] = []; var PX := int(Nature.info()["_views"][sp][0]); var ROWS := int(Nature.info()["_views"][sp][1]); vp.size = Vector2i(16 * PX, ROWS * PX) * 2          # twice the size: textures.py halves it
		for v in 4:
			var box := Nature.mesh(sp, v, 0).get_aabb(); var R := maxf(maxf(-box.position.x, box.end.x), maxf(-box.position.z, box.end.z)); var top := box.end.y; var S := maxf(2. * R, top) * 1.04; S = sqrt(4. * R * R + top * top) * .98 if top > 0. else S; var y := top * .5; var nodes := []
			for e in ROWS: for a in 16:
				var g := MeshInstance3D.new(); var az := a / 16. * TAU; var el := e / 3. * 1.2217; var b := Basis(Vector3.RIGHT, el) * Basis(Vector3.UP, -az); g.transform = Transform3D(b, Vector3((a - 7.5) * S, ((ROWS - 1) * .5 - e) * S, 0.) - b * Vector3(0, y, 0)); vp.add_child(g); nodes.append(g)
			cam.size = ROWS * S; var only := OS.get_environment("NATURE_VARIANTS")          # NATURE_VARIANTS=23: draw only these again (a stopped bake), the sizes are written for all
			for pass_ in ([1, 2, 3, 4, 5] if only == "" or str(v) in only else []):
				for g in nodes: g.mesh = Nature.mesh(sp, v, 0, pass_)
				for i in 3: await RenderingServer.frame_post_draw
				var im := vp.get_texture().get_image(); im.save_png(out + "/%s_%d_%s.png" % [sp, v, ["a", "n", "o", "s", "w"][pass_ - 1]])
			for g in nodes: g.queue_free()
			J[sp].append({w = S, h = S, y = y, rows = ROWS}); print(sp, " ", v)
	var f := FileAccess.open(jp, FileAccess.WRITE); f.store_string(JSON.stringify(J)); f.close(); get_tree().quit()
