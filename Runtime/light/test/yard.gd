extends SceneTree
## Reference street: the streets track's Miami junction (Alton Road at 12th Street) with plain buildings of this track, under this light.
## args: key=value  out= hour= weather= date= place= wet=0..1 puddles= size=WxH q=test|low|high cam=x,y,z,yaw,pitch,fov (north = -z) frames= lamps=0/1 dump=file(linear)
## Flicker: grab=60 writes out_000.png ... after `frames` settling frames, with the picture settings of the app: up=fsr2|taa scale=0.67. step=0.0005 seconds of
## simulated time a frame, grain=0/1, off=ssr,halfssr,ssil,ssao,fog,probes,shadow,lampshadow,far,near,clouds,specks,glow,lens,contact,moon (one cause at a time). ssr_steps= ssr_tol= try other reflections. refresh=5: the probes are drawn anew from that picture on (use step=0.0333). Then flicker.py.
var a := {"hour": "13", "weather": "clear", "date": "2026-12-25", "place": "miami", "wet": "0", "puddles": "0", "size": "960x540", "q": "low", "cam": "4.9,1.55,62,0,1.5,46", "frames": "6", "lamps": "1", "grab": "0", "step": "0.0005", "up": "", "scale": "0.67", "grain": "0", "off": "", "refresh": "-1"}
func _init():
	for s in OS.get_cmdline_user_args(): var k := s.split("=", true, 1); a[k[0]] = k[1]
	var sz: PackedStringArray = a.size.split("x")
	var rig := P992Light.new(); rig.quality = a.q
	rig.set_place(a.place); rig.set_weather(a.weather, 0.0)
	var d: PackedStringArray = a.date.split("-"); rig.set_time({"year": int(d[0]), "month": int(d[1]), "day": int(d[2])}, float(a.hour))
	var cam := Camera3D.new(); var c: PackedStringArray = a.cam.split(",")
	cam.position = Vector3(float(c[0]), float(c[1]), float(c[2])); cam.rotation_degrees = Vector3(float(c[4]), -float(c[3]), 0); cam.fov = float(c[5]); cam.near = 0.1; cam.far = 30000
	root.add_child(cam); cam.make_current()
	var kit = load("res://streets/street_kit.gd").new("miami")
	kit.weather("wetness", float(a.wet)); kit.weather("puddles", float(a.puddles))
	root.add_child(kit.load_glb("res://miami.glb")); root.add_child(kit.furnish("res://miami_place.json"))
	_buildings(rig)
	await process_frame
	root.size = Vector2i(160, 90)   # tiny while the probes are drawn
	root.msaa_3d = Viewport.MSAA_4X
	root.add_child(rig)
	RenderingServer.directional_shadow_atlas_set_size(4096, true)
	RenderingServer.directional_soft_shadow_filter_set_quality(RenderingServer.SHADOW_QUALITY_SOFT_HIGH)
	RenderingServer.environment_set_ssr_half_size(false)
	rig.env.ssr_enabled = float(a.wet) > 0.0; rig.env.ssr_max_steps = 96
	var probes := P992StreetProbes.new(); probes.ahead = 2; probes.behind = 1; root.add_child(probes)
	var lamps := P992StreetLamps.new(); lamps.real_lights = 18; lamps.shadowed = 2; root.add_child(lamps)
	var at: Array[Transform3D] = []
	for i in 9:
		for sd in [-1, 1]: at.append(Transform3D(Basis.looking_at(Vector3(sd, 0, 0)), Vector3(sd * 9.6, 9.5, 75 - 34 * i - (17 if sd > 0 else 0))))
	if a.lamps == "1": lamps.add_group("yard", at, "led_warm")
	await process_frame; await process_frame
	kit.set_night(rig.lamp_level)
	for m in _glass: m.set_shader_parameter("level", rig.lamp_level)
	for m in _signs: m.set_shader_parameter("level", rig.lamp_level)
	if a.get("test", "") == "rough": for m in _glass: m.set_shader_parameter("glass_rough", 0.5)
	if a.get("test", "") == "noprobe": probes.visible = false
	var way := PackedVector3Array()
	for i in 40: way.append(cam.position + Vector3(0, -1.5, -8.0 * i))
	var n := 0
	while not probes.settled() and n < 60:
		probes.update(cam.position + Vector3.DOWN * 1.5, way, 0.12); lamps.update(cam, rig.lamp_level, rig)
		await process_frame; n += 1
		if OS.has_environment("TIMES"): print("frame ", n, " ", Time.get_ticks_msec(), " ms")
	root.size = Vector2i(int(sz[0]), int(sz[1]))
	if a.grab != "0": await _grab(rig, probes, lamps, cam, way); quit(); return
	for i in int(a.frames): lamps.update(cam, rig.lamp_level, rig); await process_frame
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(a.out)
	print("%s EV %.2f lamps %.2f, %d frames, %d ms" % [a.out.get_file(), rig.ev, rig.lamp_level, n, Time.get_ticks_msec()])
	quit()
## Consecutive pictures with the camera at rest.
func _grab(rig, probes, lamps, cam, way) -> void:
	var dt := float(a.step); var off: PackedStringArray = a.off.split(",", false)
	rig.manual = true
	if a.up != "":   # as Runtime/app/core/presets.gd sets it
		root.msaa_3d = Viewport.MSAA_DISABLED
		root.scaling_3d_mode = Viewport.SCALING_3D_MODE_FSR2 if a.up == "fsr2" else Viewport.SCALING_3D_MODE_BILINEAR
		root.scaling_3d_scale = float(a.scale); root.use_taa = a.up == "taa"
		RenderingServer.environment_set_ssr_half_size(a.q != "photo"); RenderingServer.environment_set_ssao_quality(RenderingServer.ENV_SSAO_QUALITY_LOW if a.q != "high" else RenderingServer.ENV_SSAO_QUALITY_MEDIUM, a.q != "photo", 0.5, 2, 50.0, 300.0)
		RenderingServer.directional_soft_shadow_filter_set_quality(2 if a.q != "high" else 3); RenderingServer.positional_soft_shadow_filter_set_quality(2 if a.q != "high" else 3)
		rig.env.ssr_max_steps = maxi(P992Presets.TABLE[a.q].ssr, 8); rig.env.ssr_enabled = P992Presets.TABLE[a.q].ssr > 0
	var murk: float = 3.912 / rig.vis   # app_rig.gd: fog in the volume in thick air
	rig.env.volumetric_fog_enabled = murk > 0.0008; rig.env.volumetric_fog_density = murk * 0.3; rig.env.volumetric_fog_sky_affect = 0.0
	if a.has("ssr_steps"): rig.env.ssr_max_steps = int(a.ssr_steps)
	if a.has("ssr_tol"): rig.env.ssr_depth_tolerance = float(a.ssr_tol)
	if "ssr" in off: rig.env.ssr_enabled = false
	if "halfssr" in off: RenderingServer.environment_set_ssr_half_size(false)
	if "ssil" in off: rig.env.ssil_enabled = false
	if "ssao" in off: rig.env.ssao_enabled = false
	if "glow" in off: rig.env.glow_enabled = false
	if "fog" in off: rig.env.volumetric_fog_enabled = false
	if "shadow" in off: rig.sun.shadow_enabled = false; rig.moon.shadow_enabled = false
	if "moon" in off: rig.moon.light_energy = 0.0; rig.moon.light_color = Color.BLACK
	if "contact" in off: rig.sun.shadow_contact_shadows_allow = false; rig.moon.shadow_contact_shadows_allow = false
	if "lampshadow" in off: for l in lamps._pool: l.shadow_enabled = false
	if "near" in off: for l in lamps._pool: l.light_color = Color.BLACK; l.light_cull_mask = 0
	if "far" in off: for id in lamps._groups: for n in lamps._groups[id].node.get_children(): n.layers = 0
	if "clouds" in off: rig.weather.cover = 0.0; rig.weather.ci_cover = 0.0; rig._to = rig.weather.duplicate(); rig._from = rig._to.duplicate()
	if "lens" in off: rig.lens.enabled = false
	if "probes" in off: probes.visible = false
	if "specks" in off:
		var sh := Shader.new(); sh.code = rig.finish.shader.code.replace("vec3 c = no_specks(SCREEN_UV, SCREEN_PIXEL_SIZE);", "vec3 c = textureLod(screen, SCREEN_UV, 0.0).rgb;"); rig.finish.shader = sh
	var t0 := Time.get_ticks_msec()
	for i in int(a.frames) + int(a.grab):
		rig.step(dt)
		if i - int(a.frames) == int(a.refresh): for st in probes._live: probes._live[st].age = 1e6
		if a.grain == "0": rig.finish.set_shader_parameter("grain", 0.0)
		probes.update(cam.position + Vector3.DOWN * 1.5, way, dt); lamps.update(cam, rig.lamp_level, rig)
		await RenderingServer.frame_post_draw
		if i >= int(a.frames): root.get_texture().get_image().save_png("%s_%03d.png" % [a.out.get_basename(), i - int(a.frames)])
	print("%s: %d settling + %d frames, EV %.3f, lamps %.2f, ssr %s ssil %s fog %s, %.1f s a frame here" % [a.out.get_file(), int(a.frames), int(a.grab), rig.ev, rig.lamp_level, rig.env.ssr_enabled, rig.env.ssil_enabled, rig.env.volumetric_fog_enabled, (Time.get_ticks_msec() - t0) / 1000.0 / (int(a.frames) + int(a.grab))])
var _glass: Array[ShaderMaterial] = []
var _signs: Array[ShaderMaterial] = []
func _wall(p: Vector3, u: Vector3, w: float, h: float, m: Material) -> void:   # quad with UV in metres; u = direction of the wall seen from the street, left to right
	var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var n := Vector3.UP.cross(u) * -1.0
	for q in [[0, 0], [0, 1], [1, 1], [0, 0], [1, 1], [1, 0]]:
		st.set_uv(Vector2(q[0] * w, q[1] * h)); st.set_normal(n); st.set_tangent(Plane(u, 1.0)); st.add_vertex(p + u * w * q[0] + Vector3.UP * h * q[1])
	var mi := MeshInstance3D.new(); mi.mesh = st.commit(); mi.material_override = m; root.add_child(mi)
func _buildings(rig) -> void:
	var r := RandomNumberGenerator.new(); r.seed = 12
	var glass: Shader = load("res://light/facade_glass.gdshader")
	var sign_code := "shader_type spatial; render_mode ambient_light_disabled, specular_disabled, cull_disabled; uniform vec3 color; uniform float nits = 450.0; uniform float level = 0.0; void fragment() { vec2 q = abs(UV * 2.0 - 1.0); float e = smoothstep(0.98, 0.9, max(q.x, q.y)); float bars = step(0.25, fract(UV.x * 7.0)) * step(0.3, UV.y) * step(UV.y, 0.72); ALBEDO = vec3(0.0); EMISSION = color * mix(0.25, 1.0, bars) * e * nits * level; }"
	var sh := Shader.new(); sh.code = sign_code
	var cols := [Color(0.93, 0.88, 0.76), Color(0.86, 0.9, 0.86), Color(0.95, 0.78, 0.68), Color(0.9, 0.9, 0.88), Color(0.78, 0.86, 0.9)]
	for side in [-1, 1]:
		for span in [[100.0, 22.0], [-20.0, -250.0]]:
			var z: float = span[0]
			while z > span[1] + 12.0:
				var w := minf(r.randf_range(14, 26), z - span[1]); var tower: bool = r.randf() < 0.22 and z < -60.0
				var h := r.randf_range(34, 62) if tower else 3.6 + 3.2 * r.randi_range(1, 4)
				var x: float = side * (r.randf_range(16.4, 17.4) + (6.0 if tower else 0.0)); var col: Color = cols[r.randi() % 5]
				var m := ShaderMaterial.new(); m.shader = glass; var sd := r.randf() * 90.0
				m.set_shader_parameter("seed", sd); m.set_shader_parameter("wall_color", col); m.set_shader_parameter("room", Vector3(3.5, 3.2, 5.0)); m.set_shader_parameter("lit_share", 0.42)
				m.set_shader_parameter("pane", Vector4(0.03, 0.12, 0.97, 0.94) if tower else Vector4(0.2, 0.28, 0.8, 0.82)); _glass.append(m)
				var s := ShaderMaterial.new(); s.shader = glass; s.set_shader_parameter("seed", sd + 5.0); s.set_shader_parameter("wall_color", col * 0.8); s.set_shader_parameter("room", Vector3(4.4, 3.6, 7.0)); s.set_shader_parameter("lit_share", 0.85)
				s.set_shader_parameter("pane", Vector4(0.05, 0.06, 0.95, 0.8)); _glass.append(s)
				var u := Vector3(0, 0, 1) if side > 0 else Vector3(0, 0, -1)   # left to right as seen from the street
				var p := Vector3(x, 0.15, z - w) if side > 0 else Vector3(x, 0.15, z)
				_wall(p, u, w - 0.3, 3.6, s); _wall(p + Vector3.UP * 3.6, u, w - 0.3, h - 3.6, m)
				var ex := (Vector3(x, 0.15, z) if side > 0 else Vector3(x - 18.0, 0.15, z)) + Vector3(0, 3.6, -0.13)
				_wall(ex, Vector3.RIGHT, 18.0, h - 3.6, m)   # south end
				var cm := StandardMaterial3D.new(); cm.albedo_color = col * 0.92; cm.roughness = 0.9
				var b := MeshInstance3D.new(); b.mesh = BoxMesh.new(); b.mesh.size = Vector3(17.9, h + 0.7, w - 0.32); b.position = Vector3(x + side * 9.0, (h + 0.7) / 2 + 0.15, z - w / 2); b.material_override = cm; root.add_child(b)
				var aw := MeshInstance3D.new(); aw.mesh = BoxMesh.new(); aw.mesh.size = Vector3(1.7, 0.16, w * 0.82); aw.position = Vector3(x - side * 0.85, 3.55, z - w / 2); aw.material_override = cm; root.add_child(aw)
				if not tower and r.randf() < 0.6:
					var g := MeshInstance3D.new(); g.mesh = QuadMesh.new(); g.mesh.size = Vector2(1.1, 4.2) if r.randf() < 0.5 else Vector2(3.6, 0.9); g.rotation_degrees.y = 0.0
					var gm := ShaderMaterial.new(); gm.shader = sh; var gc: Color = [Color(1, 0.12, 0.22), Color(0.1, 0.65, 1), Color(1, 0.35, 0.05), Color(0.2, 1, 0.55), Color(1, 0.2, 0.75)][r.randi() % 5]
					gm.set_shader_parameter("color", Vector3(gc.r, gc.g, gc.b)); _signs.append(gm); g.material_override = gm; g.position = Vector3(x - side * 0.9, 6.2, z - w * 0.5 + 0.0); root.add_child(g)
				z -= w
	var pl := MeshInstance3D.new(); pl.mesh = PlaneMesh.new(); pl.mesh.size = Vector2(9000, 9000); pl.position.y = -0.3; var pm := StandardMaterial3D.new(); pm.albedo_color = Color(0.45, 0.44, 0.38); pm.roughness = 1.0; pl.material_override = pm; root.add_child(pl)
