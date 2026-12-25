extends SceneTree
## One moving plate and a striped road, camera locked to the car. Prints where the velocity lives, then quits.
## xvfb, 1280x720. Args: speed=30 shutter=0.5 frames=12 fsr=0 bump=0 show=0
func _init() -> void:
	var a := {"speed": "30", "shutter": "0.5", "frames": "12", "fsr": "0", "bump": "0", "show": "0", "out": "/tmp/sharp_probe.png"}
	for s in OS.get_cmdline_user_args():
		var k := s.split("=", true, 1)
		if k.size() == 2: a[k[0]] = k[1]
	root.size = Vector2i(1280, 720)
	if a.fsr == "1":
		root.scaling_3d_mode = Viewport.SCALING_3D_MODE_FSR2
		root.scaling_3d_scale = 0.67
	var env := Environment.new(); env.background_mode = Environment.BG_COLOR; env.background_color = Color(0.55, 0.62, 0.7); env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; env.ambient_light_color = Color(1, 1, 1); env.ambient_light_energy = 1.0; env.tonemap_mode = Environment.TONE_MAPPER_LINEAR
	var we := WorldEnvironment.new(); we.environment = env; root.add_child(we)
	var lens := P992LensEffect.new(); lens.shutter = float(a.shutter); lens.film = 0.0; lens.colour = 1.0; lens.show_velocity = a.show == "1"
	we.compositor = Compositor.new(); we.compositor.compositor_effects = [lens]
	var cam := Camera3D.new(); cam.fov = 54.0; cam.near = 0.15; cam.far = 400.0; root.add_child(cam); cam.make_current()
	var sun := DirectionalLight3D.new(); sun.rotation_degrees = Vector3(-50, 30, 0); root.add_child(sun)
	var road := _stripes(); road.position = Vector3(0, 0, 0); root.add_child(road)
	var car := Node3D.new(); root.add_child(car)
	var body := MeshInstance3D.new(); var box := BoxMesh.new(); box.size = Vector3(1.9, 1.1, 4.4); body.mesh = box; body.position = Vector3(0, 0.7, -1.2); car.add_child(body)
	var plate := _plate(); plate.position = Vector3(0, 0.55, 1.02); body.add_child(plate)
	var wheel := MeshInstance3D.new(); var cyl := CylinderMesh.new(); cyl.top_radius = 0.34; cyl.bottom_radius = 0.34; cyl.height = 0.22; wheel.mesh = cyl; wheel.rotation_degrees = Vector3(0, 0, 90); wheel.position = Vector3(0.8, 0.34, 1.2); car.add_child(wheel)
	var post := MeshInstance3D.new(); var pb := BoxMesh.new(); pb.size = Vector3(0.15, 1.2, 0.15); post.mesh = pb; post.position = Vector3(3.2, 0.6, 0); root.add_child(post)
	var speed := float(a.speed); var dt := 1.0 / 30.0; var z := 0.0; var spin := 0.0
	for i in int(a.frames):
		z -= speed * dt; spin += speed * dt / 0.34
		car.position = Vector3(0, 0, z)
		body.position.y = 0.7 + (0.03 * sin(z * 1.7) if a.bump == "1" else 0.0)
		wheel.rotation.x = -spin
		cam.position = Vector3(0, 1.75, z + 6.6)
		cam.look_at(Vector3(0, 0.95, z - 3.0))
		await process_frame
	await RenderingServer.frame_post_draw
	var img := root.get_texture().get_image()
	img.save_png(a.out)
	print("PROBE ", a.out, " ", img.get_size(), " speed ", speed, " shutter ", a.shutter, " fsr ", a.fsr, " bump ", a.bump, " show ", a.show)
	quit()

func _mat(c: Color) -> StandardMaterial3D:
	var s := StandardMaterial3D.new(); s.albedo_color = c; s.roughness = 0.8; s.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED; return s

func _stripes() -> MeshInstance3D:
	var im := Image.create(4, 256, false, Image.FORMAT_RGB8)
	for y in 256:
		var k := 1.0 if (y / 8) % 2 == 0 else 0.15
		for x in 4: im.set_pixel(x, y, Color(k, k, k))
	var t := ImageTexture.create_from_image(im)
	var m := _mat(Color.WHITE); m.albedo_texture = t; m.uv1_scale = Vector3(1, 40, 1)
	var p := PlaneMesh.new(); p.size = Vector2(24, 200)
	var n := MeshInstance3D.new(); n.mesh = p; n.material_override = m; return n

func _plate() -> MeshInstance3D:
	var im := Image.create(128, 32, false, Image.FORMAT_RGB8)
	im.fill(Color(0.05, 0.05, 0.05))
	for x in range(8, 120):
		if (x / 4) % 2 == 0:
			for y in range(6, 26): im.set_pixel(x, y, Color(0.95, 0.95, 0.95))
	var q := QuadMesh.new(); q.size = Vector2(0.52, 0.13)
	var n := MeshInstance3D.new(); n.mesh = q; var m := _mat(Color.WHITE); m.albedo_texture = ImageTexture.create_from_image(im); n.material_override = m; return n
