extends SceneTree
## Pictures of the terraces with the app's own light, on a plain street with a few real fronts (built by Runtime/facades/build.py from a stand-in map). Not the city.
##   Tools/draw --path Runtime/app --resolution 1280x720 -s <abs>/shot.gd -- <cache dir> <out prefix> <shots.json>
## shots: [{name, eye: [x,y,z], at: [x,y,z], time: "2026-03-21T11:00", fov, state (0 open, 1 half, 2 shut; absent = by the hour), weather: {}}]
func _init() -> void: _go.call_deferred()
func _go() -> void:
	var a := OS.get_cmdline_user_args(); var cache := a[0]; var shots: Array = JSON.parse_string(FileAccess.get_file_as_string(a[2])); var world := Node3D.new(); root.add_child(world)
	var rig := SkyRig.new(); root.add_child(rig); var cam := Camera3D.new(); root.add_child(cam); cam.current = true; cam.near = 0.1; cam.far = 9000.0; cam.keep_aspect = Camera3D.KEEP_WIDTH
	root.msaa_3d = Viewport.MSAA_4X; rig.env.sdfgi_enabled = false; rig.env.volumetric_fog_enabled = false; Engine.max_fps = 0
	_street(world); _fronts(world, cache)
	var T: Node3D = load("res://cafes/terraces.gd").new(); root.add_child(T); T.detail = 1.6; print("terraces ", T.setup(cache.path_join("worlds/miami")))
	for s: Dictionary in shots:
		var eye := _v(s.eye); cam.fov = s.get("fov", 60.0); cam.look_at_from_position(eye, _v(s.at)); var local := Time.get_unix_time_from_datetime_string(s.time + ":00"); var w: Dictionary = {"cloud": 0.25, "wind_x": 2.5, "wind_z": 1.0, "temperature": 24.0}; w.merge(s.get("weather", {}), true)
		for i in 10: rig.update(local + 18000.0, 25.78, -80.13, w, 6.0)
		var hour := fposmod(local, 86400.0) / 3600.0
		if s.has("state"): hour = [13.0, 6.95, 4.0][int(s.state)]
		T.follow(eye, -cam.global_basis.z, Vector3.ZERO, hour, 3, w, 0.1, true)
		for i in int(s.get("frames", 3)): rig.update(local + 18000.0, 25.78, -80.13, w, 0.03); await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png(a[1] + s.name + ".png"); print(s.name, " ", T.stats)
	quit()
func _v(e: Array) -> Vector3: return Vector3(e[0], e[1], e[2])

func _plain(col: String, rough: float, scale: float) -> StandardMaterial3D:
	var m := StandardMaterial3D.new(); var n := NoiseTexture2D.new(); n.seamless = true; n.noise = FastNoiseLite.new(); n.noise.frequency = 0.03; n.noise.fractal_octaves = 5; var g := Gradient.new(); g.colors = [Color(0.7, 0.7, 0.7), Color(1, 1, 1)]; n.color_ramp = g; n.generate_mipmaps = true
	m.albedo_color = Color(col); m.roughness = rough; m.albedo_texture = n; m.uv1_triplanar = true; m.uv1_world_triplanar = true; m.uv1_scale = Vector3.ONE * scale; return m
func _slab(w: Node3D, c: Vector3, s: Vector3, m: Material) -> void: var n := MeshInstance3D.new(); var b := BoxMesh.new(); b.size = s; n.mesh = b; n.material_override = m; n.position = c; w.add_child(n)
func _street(w: Node3D) -> void:
	_slab(w, Vector3(0, 0.35, -250), Vector3(11.3, 1, 600), _plain("#5d5c5a", 0.9, 0.4)); _slab(w, Vector3(-15.65, 0.5, -250), Vector3(20, 1, 600), _plain("#b98a78", 0.85, 0.35)); _slab(w, Vector3(45.65, 0.5, -250), Vector3(80, 1, 600), _plain("#6b7a45", 0.95, 0.2))
	_slab(w, Vector3(-5.72, 0.5, -250), Vector3(0.18, 1.01, 600), _plain("#b8b2a6", 0.9, 0.5))

func _fronts(w: Node3D, cache: String) -> void:
	var here := (get_script() as Script).resource_path.get_base_dir().path_join("../../facades/godot/shaders").simplify_path(); var mats := {}; var noise := NoiseTexture2D.new(); noise.seamless = true; noise.noise = FastNoiseLite.new(); noise.generate_mipmaps = true
	var file := {"metal": "solid", "chrome": "solid", "solid_matt": "solid", "roofing": "solid"}; var im := Image.load_from_file(cache.path_join("facades/miami/signs.png")); var signs := ImageTexture.create_from_image(im); var flat := Image.create(4, 4, false, Image.FORMAT_RGB8); flat.fill(Color(0.5, 0.5, 1)); var pale := Image.create(4, 4, false, Image.FORMAT_RGB8); pale.fill(Color(0.8, 0.8, 0.8))
	for n: String in ["stucco", "window", "metal", "chrome", "solid_matt", "roofing", "terrazzo", "cloth", "leaf", "neon", "glow", "lamp", "shade", "bulb"]:
		var s := Shader.new(); s.code = FileAccess.get_file_as_string(here.path_join(file.get(n, n) + ".gdshader")); var m := ShaderMaterial.new(); m.shader = s; mats[n] = m; m.set_shader_parameter("noise_t", noise)
		m.set_shader_parameter("a_t", ImageTexture.create_from_image(pale)); m.set_shader_parameter("n_t", ImageTexture.create_from_image(flat)); m.set_shader_parameter("g_t", noise); m.set_shader_parameter("sign_t", signs); m.set_shader_parameter("v_scale", 8192.0 / im.get_height())
	for f in DirAccess.get_files_at(cache.path_join("facades/miami")):
		if not f.ends_with(".json"): continue
		var info: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(cache.path_join("facades/miami").path_join(f)))
		for part: String in ["_lod0.glb", "_near.glb"]:
			var d := GLTFDocument.new(); var st := GLTFState.new(); if d.append_from_file(cache.path_join("facades/miami").path_join(f.get_basename() + part), st) != OK: continue
			var top := d.generate_scene(st); top.position = Vector3(info.origin[0], info.origin[1], info.origin[2]); top.rotation.y = info.yaw; w.add_child(top)
			for n: MeshInstance3D in top.find_children("*", "MeshInstance3D", true, false):
				for i in n.mesh.get_surface_count(): n.set_surface_override_material(i, mats[n.mesh.surface_get_material(i).resource_name])
				var q: Array = info.flood; var g: Array = info.flood_geo; var c: Array = info.cover
				n.set_instance_shader_parameter("flood", Vector4(q[0], q[1], q[2], q[3])); n.set_instance_shader_parameter("flood_geo", Vector4(g[0], g[1], g[2], g[3])); n.set_instance_shader_parameter("cover", Vector4(c[0], c[1], c[2], c[3]))
