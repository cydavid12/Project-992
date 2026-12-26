extends SceneTree
## Puddles under passing tyres, without scans or city: godot --path Runtime/streets/godot -s puddle_shot.gd -- /abs/out   writes out_moving.png, out_after.png, out_off.png
const CODE := "shader_type spatial; #include \"streets/surface.gdshaderinc\"
void fragment() { vec2 p = (INV_VIEW_MATRIX * vec4(VERTEX, 1.0)).xz + p992_origin.xz; float g = vnoise(p * 90.) * .6 + vnoise(p * 40.) * .4; vec3 alb = vec3(.05 + .035 * g); float rough = .82, spec = .5, ao = 1.; vec2 n = vec2(vnoise(p * 80.) - .5, vnoise(p * 80. + 9.) - .5) * .5;
	weather(alb, rough, spec, n, ao, g, smoothstep(.42, .62, vnoise(p * .45 + 3.) * .7 + vnoise(p * 1.3) * .3), 1., p, p992_time, 0.); ALBEDO = alb; ROUGHNESS = rough; SPECULAR = spec; AO = ao; NORMAL = normalize((VIEW_MATRIX * vec4(normalize(vec3(-n.x, 1., -n.y)), 0.)).xyz); }"
func _initialize() -> void:
	var out := OS.get_cmdline_user_args()[0]; var sh := Shader.new(); sh.code = CODE; var road := MeshInstance3D.new(); var pl := PlaneMesh.new(); pl.size = Vector2(60, 90); road.mesh = pl; var m := ShaderMaterial.new(); m.shader = sh; road.material_override = m; root.add_child(road)
	var rs := RenderingServer; rs.global_shader_parameter_set("p992_wetness", .95); rs.global_shader_parameter_set("p992_rain", .25)
	var env := Environment.new(); env.background_mode = Environment.BG_COLOR; env.background_color = Color(.10, .12, .17); env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; env.ambient_light_color = Color(.3, .34, .45); env.ambient_light_energy = .7; env.reflected_light_source = Environment.REFLECTION_SOURCE_BG
	env.ssr_enabled = true; env.ssr_max_steps = 128; env.tonemap_mode = Environment.TONE_MAPPER_AGX; var we := WorldEnvironment.new(); we.environment = env; root.add_child(we); var r := RandomNumberGenerator.new(); r.seed = 3
	for i in 22:
		var b := MeshInstance3D.new(); var bm := BoxMesh.new(); bm.size = Vector3(2.2, r.randf_range(1.2, 5), .4); b.mesh = bm; b.position = Vector3(-24 + i * 2.6, 2.4, -17); var mt := StandardMaterial3D.new(); mt.albedo_color = Color(.1, .1, .1); mt.emission_enabled = r.randf() > .3; mt.emission = Color.from_hsv(r.randf(), .55, 1); mt.emission_energy_multiplier = 1.6; b.material_override = mt; root.add_child(b)
	var car := MeshInstance3D.new(); var cb := BoxMesh.new(); cb.size = Vector3(1.8, .7, 4.4); cb.surface_get_material(0); car.mesh = cb; var cars: Array = [car]; root.add_child(car); var hull := StandardMaterial3D.new(); hull.albedo_color = Color(.5, .02, .02); hull.roughness = .3; car.material_override = hull
	var cam := Camera3D.new(); root.add_child(cam); cam.look_at_from_position(Vector3(2.2, 1.9, 5.5), Vector3(0, 0, -3)); cam.fov = 58; var rip: Node = load("res://streets/ripple.gd").new(); root.add_child(rip); await process_frame
	for i in 75:
		car.position = Vector3(-.6, .75, 12.0 - i * .3); rs.global_shader_parameter_set("p992_time", i / 30.0); rip.step(1.0 / 30.0, .95, Vector3.ZERO, cars); await RenderingServer.frame_post_draw
		if i == 52: root.get_texture().get_image().save_png(out + "_moving.png")
		if i == 74: root.get_texture().get_image().save_png(out + "_after.png"); print("RIPPLE steps ", rip.steps, " tyres ", rip.stamps.size() / 8)
	rip.on = false; rip.left = 0.0; rip.step(1.0 / 30.0, .95, Vector3.ZERO, cars); await process_frame; await RenderingServer.frame_post_draw; root.get_texture().get_image().save_png(out + "_off.png"); quit()
