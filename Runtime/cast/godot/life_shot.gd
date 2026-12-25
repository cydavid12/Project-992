extends SceneTree
## Still of the life meshes. No city: a deck, a rail or a beach, the chase camera.
## godot --headless --path Runtime/app --script res://cast/life_shot.gd -- --count=1
## xvfb-run -a -s "-screen 0 1920x1080x24" godot --path Runtime/app --audio-driver Dummy --rendering-driver vulkan --resolution 1280x720 res://cast/life_shot.gd -- --out=/tmp/life_try --w=1280 --h=720

const Miami = preload("res://cast/miami.gd")
const MeshLib = preload("res://cast/life_mesh.gd")

func arg(k: String, d := "") -> String:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--" + k):
			return a.get_slice("=", 1) if "=" in a else "1"
	return d

func _init() -> void:
	if arg("count", "") == "1":
		quit(_report())
		return
	call_deferred("_go")

func _report() -> int:
	Miami.counts()
	var bad := 0
	var lib: Dictionary = Miami.counts()
	var names: Array = lib.keys()
	names.sort()
	var sum := 0
	for k in names:
		print("LIFE tris ", k, " ", lib[k])
		sum += int(lib[k])
		if (k == "gull" or k == "pelican") and (int(lib[k]) < 60 or int(lib[k]) > 150):
			print("LIFE range ", k)
			bad = 1
	print("LIFE tris sum ", sum)
	var gull := MeshLib.make_mesh(Miami.proto("gull"), false)
	var wake := MeshLib.make_mesh(Miami.proto("speedboat"), true)
	print("LIFE mesh gull ", gull.surface_get_array_index_len(0) / 3 if gull else -1, " wake ", wake.surface_get_array_index_len(0) / 3 if wake else -1)
	var worst := 0
	var where := ""
	var worst_rows: Array = []
	for km in [200.0, 1200.0, 5000.0, 10000.0, 16000.0, 22000.0, 27000.0]:
		for hour in [3.0, 8.0, 12.0, 17.0, 22.0]:
			for state in ["clear", "storm", "rain", "heavy-rain", "mist"]:
				for t in [0.05, 15.0, 50.0, 90.0]:
					var rain := 0.7 if state == "storm" or state == "heavy-rain" else 0.5 if state == "rain" else 0.0
					var rows: Array = Miami.plan(km, hour, rain, state, t, 3, 1.0)
					var c := Miami.cost(rows)
					if c > worst:
						worst = c
						where = "%s h%s %s t%s" % [km, hour, state, t]
						worst_rows = rows
					for r in rows:
						if Miami.blocks(r.side, r.ahead, r.y) or not Miami.in_view(r.ahead, r.side, r.top if r.sea else r.y) or (r.sea and not Miami.clears(r.side, r.top)):
							print("LIFE reject ", r.id)
							bad = 1
	print("LIFE grid ", worst, " ", where)
	for km in [400.0, 1200.0, 5200.0, 9000.0]:
		for hour in [8.0, 12.0, 15.0, 17.0, 22.0]:
			for state in ["clear", "storm", "heavy-rain"]:
				for i in 80:
					var t := float(i) * 2.5
					var rain := 0.7 if state != "clear" else 0.0
					var rows: Array = Miami.plan(km, hour, rain, state, t, 3, 1.0)
					var c := Miami.cost(rows)
					if c > worst:
						worst = c
						where = "dense %s h%s %s t%s" % [km, hour, state, t]
						worst_rows = rows
	print("LIFE worst ", worst, " ", where)
	for r in worst_rows:
		print("  ", r.id, " ", r.tris, " opt" if r.opt else "")
	if worst > 500:
		bad = 1
	var leaps := 0
	for i in 40:
		if _named(Miami.plan(5200.0, 15.0, 0.0, "clear", float(i) * 0.5, 3, 1.0), "dolphin") > 0:
			leaps += 1
	print("LIFE dolphin ", leaps, "/40")
	if leaps < 8:
		bad = 1
	var thin: Array = Miami.plan(5200.0, 15.0, 0.0, "clear", 1.0, 3, 0.3)
	print("LIFE thin gull ", _named(thin, "gull"), " boat ", _named(thin, "speedboat"))
	if _named(thin, "gull") != 2 or _named(thin, "speedboat") != 1:
		bad = 1
	return bad

func _named(rows: Array, prefix: String) -> int:
	var n := 0
	for r in rows:
		if String(r.id).begins_with(prefix):
			n += 1
	return n

func _go() -> void:
	var w := int(arg("w", "1280"))
	var h := int(arg("h", "720"))
	var out := arg("out", "/tmp/life_try")
	DirAccess.make_dir_recursive_absolute(out)
	var root := get_root()
	root.size = Vector2i(w, h)
	root.msaa_3d = Viewport.MSAA_8X if w >= 1600 else Viewport.MSAA_4X
	var world := Node3D.new()
	root.add_child(world)
	var env := _env(world)
	var sun := _sun(world)
	var cam := Camera3D.new()
	cam.current = true
	cam.far = 8000.0
	world.add_child(cam)
	_chase(cam)
	var road := _road(world, "causeway")
	_look(env, sun, "storm")
	var boxes := _before(world)
	await _snap(out + "/life_before_chase.jpg", 10)
	boxes.free()
	var life := _life(world, 0.05, {"hour": 17.0, "rain": 0.7, "state": "storm", "km": 5200.0, "fwd": Vector2(0, -1), "seed": 7})
	await _snap(out + "/life_after_chase.jpg", 8)
	_look(env, sun, "day")
	var sail_km := _find("sail", 15.0, "clear", 11.0)
	if sail_km < 0.0:
		sail_km = _find("yacht", 15.0, "clear", 11.0)
	if sail_km < 0.0:
		sail_km = 9000.0
	life = _life(world, 11.0, {"hour": 15.0, "rain": 0.0, "state": "clear", "km": sail_km, "fwd": Vector2(0, -1), "seed": 3}, life)
	print("LIFE bay km ", sail_km)
	await _snap(out + "/life_after_bay.jpg", 6)
	life = _life(world, 10.0, {"hour": 15.0, "rain": 0.0, "state": "clear", "km": 5200.0, "fwd": Vector2(0, -1), "seed": 3}, life)
	await _snap(out + "/life_after_port.jpg", 6)
	road.free()
	road = _road(world, "beach")
	life = _life(world, 15.0, {"hour": 17.0, "rain": 0.0, "state": "clear", "km": 400.0, "fwd": Vector2(0, -1), "seed": 3}, life)
	await _snap(out + "/life_after_beach.jpg", 6)
	_look(env, sun, "night")
	var lamp := OmniLight3D.new()
	lamp.position = Vector3(-6.1, 5.5, -33.0)
	lamp.light_color = Color(1.0, 0.75, 0.48)
	lamp.omni_range = 22.0
	lamp.shadow_enabled = false
	if ProjectSettings.get_setting("rendering/lights_and_shadows/use_physical_light_units"):
		lamp.light_intensity_lumens = 2400.0
	else:
		lamp.light_energy = 1.4
	world.add_child(lamp)
	life = _life(world, 15.0, {"hour": 22.0, "rain": 0.0, "state": "clear", "km": 400.0, "fwd": Vector2(0, -1), "seed": 3}, life)
	await _snap(out + "/life_after_night.jpg", 6)
	life.visible = false
	road.visible = false
	lamp.visible = false
	_look(env, sun, "day")
	var holder := Node3D.new()
	world.add_child(holder)
	await _sheet(cam, holder, _close_list(), 4, out + "/life_close_birds.jpg", "birds")
	await _sheet(cam, holder, _boat_list(), 4, out + "/life_close_boats.jpg", "close")
	await _sheet(cam, holder, _air_list(), 3, out + "/life_close_air.jpg", "close")
	await _sheet(cam, holder, _street_list(), 4, out + "/life_close_street.jpg", "close")
	road.visible = true
	_chase(cam)
	await _sheet(cam, holder, _dist("air"), 3, out + "/life_distance_air.jpg", "dist")
	await _sheet(cam, holder, _dist("water"), 4, out + "/life_distance_water.jpg", "dist")
	await _sheet(cam, holder, _dist("street"), 4, out + "/life_distance_street.jpg", "dist")
	print("LIFE shot done ", out)
	quit(0)

func _find(prefix: String, hour: float, state: String, t: float) -> float:
	for i in range(8000, 17000, 50):
		var rows: Array = Miami.plan(float(i), hour, 0.0, state, t, 3, 1.0)
		if _named(rows, prefix) > 0:
			return float(i)
	return -1.0

func _life(world: Node3D, t: float, c: Dictionary, prev: Node = null) -> Node3D:
	if prev != null:
		prev.free()
	var n = Miami.new()
	world.add_child(n)
	n.step(t, c, null, 1.0)
	var rows: Array = Miami.plan(float(c.km), float(c.hour), float(c.rain), String(c.state), t, int(c.seed), 1.0)
	print("LIFE scene km ", c.km, " h ", c.hour, " ", c.state, " tris ", Miami.cost(rows))
	for r in rows:
		print("  ", r.id, " ", r.kind, " ", r.tris)
	return n

func _env(parent: Node) -> Environment:
	var env := Environment.new()
	var sky := Sky.new()
	var sm := ProceduralSkyMaterial.new()
	sm.sun_angle_max = 18.0
	sky.sky_material = sm
	env.background_mode = Environment.BG_SKY
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.tonemap_mode = Environment.TONE_MAPPER_AGX
	env.ssao_enabled = true
	env.ssao_radius = 0.5
	env.ssao_intensity = 0.35
	var world := WorldEnvironment.new()
	world.environment = env
	if ProjectSettings.get_setting("rendering/lights_and_shadows/use_physical_light_units"):
		var ca := CameraAttributesPhysical.new()
		ca.exposure_aperture = 4.0
		ca.exposure_shutter_speed = 60.0
		ca.exposure_sensitivity = 28.8
		ca.frustum_far = 8000.0
		world.camera_attributes = ca
		env.background_intensity = 2800.0
	world.name = "sky"
	parent.add_child(world)
	return env

func _sun(parent: Node) -> DirectionalLight3D:
	var sun := DirectionalLight3D.new()
	sun.light_energy = 1.0
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 4000.0
	sun.directional_shadow_blend_splits = true
	sun.shadow_bias = 0.03
	sun.light_angular_distance = 0.5
	sun.name = "sun"
	parent.add_child(sun)
	return sun

func _look(env: Environment, sun: DirectionalLight3D, mode: String) -> void:
	var sm: ProceduralSkyMaterial = env.sky.sky_material
	var host := sun.get_parent().get_node("sky") as WorldEnvironment
	var phys: CameraAttributesPhysical = host.camera_attributes as CameraAttributesPhysical
	if mode == "night":
		sm.sky_top_color = Color(0.015, 0.02, 0.045)
		sm.sky_horizon_color = Color(0.08, 0.07, 0.09)
		sm.ground_horizon_color = Color(0.04, 0.04, 0.045)
		sm.ground_bottom_color = Color(0.01, 0.01, 0.012)
		sun.light_color = Color(0.62, 0.7, 0.9)
		sun.light_intensity_lux = 2.0
		env.background_intensity = 40.0
		if phys:
			phys.exposure_aperture = 1.8
			phys.exposure_shutter_speed = 15.0
			phys.exposure_sensitivity = 1600.0
	elif mode == "storm":
		sm.sky_top_color = Color(0.18, 0.2, 0.24)
		sm.sky_horizon_color = Color(0.45, 0.4, 0.36)
		sm.ground_horizon_color = Color(0.22, 0.18, 0.15)
		sm.ground_bottom_color = Color(0.06, 0.05, 0.05)
		sun.light_color = Color(0.78, 0.74, 0.68)
		sun.light_intensity_lux = 3200.0
		env.background_intensity = 900.0
		if phys:
			phys.exposure_aperture = 4.0
			phys.exposure_shutter_speed = 60.0
			phys.exposure_sensitivity = 28.8
	else:
		sm.sky_top_color = Color(0.28, 0.42, 0.62)
		sm.sky_horizon_color = Color(0.93, 0.58, 0.34)
		sm.ground_horizon_color = Color(0.4, 0.28, 0.2)
		sm.ground_bottom_color = Color(0.07, 0.06, 0.05)
		sun.light_color = Color(1.0, 0.78, 0.52)
		sun.light_intensity_lux = 9000.0
		env.background_intensity = 2800.0
		if phys:
			phys.exposure_aperture = 4.0
			phys.exposure_shutter_speed = 60.0
			phys.exposure_sensitivity = 28.8
	var el := deg_to_rad(18.0 if mode == "day" else 12.0)
	var az := deg_to_rad(-48.0)
	sun.look_at_from_position(Vector3.ZERO, -Vector3(sin(az) * cos(el), sin(el), -cos(az) * cos(el)))

func _road(parent: Node, kind: String) -> Node3D:
	var n := Node3D.new()
	n.name = "road"
	parent.add_child(n)
	# Deck stops at the rail. A hull past x = 5.2 has to sit in the water, not on concrete.
	_slab(n, Vector3(0, 0.02, -90), Vector3(10.0, 0.1, 260), Color(0.18, 0.18, 0.19), 0.9)
	if kind == "causeway":
		_slab(n, Vector3(5.2, 1.3, -100), Vector3(0.42, 2.6, 280), Color(0.55, 0.52, 0.48), 0.78)
		_slab(n, Vector3(110, -0.18, -200), Vector3(320, 0.16, 900), Color(0.06, 0.16, 0.24), 0.14)
	else:
		_slab(n, Vector3(16, 0.05, -80), Vector3(24, 0.08, 240), Color(0.74, 0.67, 0.48), 0.94)
		_slab(n, Vector3(-6.4, 0.07, -80), Vector3(3.4, 0.06, 240), Color(0.42, 0.41, 0.39), 0.86)
		_slab(n, Vector3(40, -0.16, -100), Vector3(36, 0.12, 320), Color(0.05, 0.18, 0.26), 0.12)
	return n

func _slab(parent: Node, at: Vector3, size: Vector3, color: Color, rough: float) -> void:
	var m := MeshInstance3D.new()
	var b := BoxMesh.new()
	b.size = size
	m.mesh = b
	var mat := StandardMaterial3D.new()
	mat.albedo_color = color
	mat.roughness = rough
	m.material_override = mat
	m.position = at
	m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(m)

func _chase(cam: Camera3D) -> void:
	cam.fov = 54.0
	cam.near = 0.2
	cam.look_at_from_position(Vector3(0, 1.5, 6), Vector3(0, 1.35, -36))

func _before(parent: Node) -> Node3D:
	var n := Node3D.new()
	parent.add_child(n)
	var t := 0.05
	var g := [[36.0, 6.2, 7.4], [58.0, 14.0, 9.2], [80.0, -11.0, 8.4], [104.0, 18.0, 8.0]]
	for i in 4:
		_old(n, "gull", g[i][0], g[i][1], g[i][2] + sin(t * 5.0 + float(i)) * 0.25, sin(t * 6.0 + float(i)) * 0.45, 0.0)
	_old(n, "pelican", 40.0, 8.2, 6.2, 0.08, -0.2)
	_old(n, "pelican", 62.0, 11.5, 7.0, -0.04, 0.15)
	_old(n, "speedboat", 50.0, 7.4, 0.0, 0.0, 0.15)
	_old(n, "speedboat", 82.0, 8.8, 0.0, 0.0, -0.1)
	_old(n, "skiff", 112.0, 8.2, 0.0, 0.0, 0.05)
	var leap := [1.5008, 3.6508, 5.8008]
	var up := 0
	for i in leap.size():
		var s := sin(t * 1.4 + float(leap[i]))
		var y := 0.7 + s * s * 5.3
		_old(n, "dolphin", 34.0 + float(i) * 14.0, 10.4, y, cos(t * 1.4 + float(leap[i])) * 0.65, 0.2)
		up += 1
		if up == 2:
			break
	_old(n, "bolt", 1600.0, 340.0, 170.0, 0.0, 0.0)
	return n

func _old(parent: Node, kind: String, ahead: float, side: float, y: float, pitch: float, yaw: float) -> void:
	var n := Node3D.new()
	parent.add_child(n)
	n.position = Vector3(side, y, -ahead)
	n.rotation = Vector3(pitch, yaw, 0)
	match kind:
		"gull":
			_box(n, Vector3(2.4, 0.08, 0.55), Vector3.ZERO, Color(0.93, 0.92, 0.88), false)
		"pelican":
			_box(n, Vector3(0.7, 0.32, 1.3), Vector3(0, 0.15, 0), Color(0.55, 0.53, 0.48), false)
			_box(n, Vector3(2.6, 0.08, 0.55), Vector3(0, 0.28, 0.05), Color(0.62, 0.6, 0.55), false)
			_box(n, Vector3(0.14, 0.1, 0.7), Vector3(0, 0.12, -0.85), Color(0.78, 0.58, 0.32), false)
		"dolphin":
			_box(n, Vector3(0.62, 0.48, 2.6), Vector3.ZERO, Color(0.78, 0.84, 0.88), false)
		"speedboat":
			_box(n, Vector3(1.8, 0.5, 6.8), Vector3(0, 0.5, 0), Color(0.84, 0.82, 0.76), false)
			_box(n, Vector3(2.2, 0.9, 5.2), Vector3(0.1, 3.85, -1.6), Color(0.95, 0.96, 0.97), false)
		"skiff":
			_box(n, Vector3(1.5, 0.45, 4.4), Vector3(0, 0.5, 0), Color(0.42, 0.36, 0.28), false)
			_box(n, Vector3(0.9, 2.8, 1.1), Vector3(0, 3.2, 0.1), Color(0.22, 0.24, 0.26), false)
		"bolt":
			_box(n, Vector3(16, 120, 10), Vector3.ZERO, Color(0.92, 0.95, 1.0), true)

func _box(n: Node3D, size: Vector3, at: Vector3, color: Color, unshaded: bool) -> void:
	var m := MeshInstance3D.new()
	var b := BoxMesh.new()
	b.size = size
	m.mesh = b
	var mat := StandardMaterial3D.new()
	if unshaded:
		mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.albedo_color = color
	m.material_override = mat
	m.position = at
	m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	n.add_child(m)

func _prop(parent: Node, kind: String, pose: float, night: float) -> Node3D:
	var n := Node3D.new()
	parent.add_child(n)
	var d: Dictionary = Miami.proto(kind)
	for soft in [false, true]:
		var mesh := MeshLib.make_mesh(d, soft)
		if mesh == null:
			continue
		var mi := MeshInstance3D.new()
		mi.mesh = mesh
		var mat := ShaderMaterial.new()
		mat.shader = load("res://cast/life_soft.gdshader" if soft else "res://cast/life_body.gdshader")
		mat.set_shader_parameter("pose", pose)
		mat.set_shader_parameter("night", night)
		mi.material_override = mat
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF if soft else GeometryInstance3D.SHADOW_CASTING_SETTING_ON
		n.add_child(mi)
	return n

func _bounds(n: Node3D) -> AABB:
	# custom_aabb is grown for wing motion. Framing that box makes a gull a speck.
	var box := AABB()
	var any := false
	for c in n.get_children():
		if not (c is MeshInstance3D) or c.mesh == null:
			continue
		var arr: Array = (c.mesh as Mesh).surface_get_arrays(0)
		var pts: PackedVector3Array = arr[Mesh.ARRAY_VERTEX]
		for i in pts.size():
			if not any:
				box = AABB(pts[i], Vector3.ZERO)
				any = true
			else:
				box = box.expand(pts[i])
	return box

func _card(parent: Node, prop: Node3D) -> void:
	var box := _bounds(prop)
	var reach := maxf(box.size.length(), 0.4)
	var m := MeshInstance3D.new()
	var p := PlaneMesh.new()
	p.size = Vector2(reach * 5.0, reach * 5.0)
	m.mesh = p
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(0.12, 0.15, 0.17)
	mat.roughness = 0.92
	m.material_override = mat
	var c := box.get_center()
	m.position = Vector3(c.x, box.position.y - reach * 0.015, c.z)
	m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(m)

func _frame(cam: Camera3D, n: Node3D) -> void:
	var box := _bounds(n)
	var center := box.get_center()
	var s := box.size
	var reach := maxf(s.length(), 0.35)
	var eye := center + Vector3(s.x * 0.55 + reach * 0.22, s.y * 0.28 + reach * 0.28, s.z * 0.72 + reach * 0.38)
	cam.fov = 32.0
	cam.near = clampf(reach * 0.012, 0.02, 1.2)
	cam.look_at_from_position(eye, center)

func _sheet(cam: Camera3D, holder: Node3D, items: Array, cols: int, path: String, mode: String) -> void:
	var rows := int(ceil(float(items.size()) / float(cols)))
	var vp := get_root().size
	var cw := int(vp.x / cols)
	var ch := int(vp.y / rows)
	var sheet := Image.create(cw * cols, ch * rows, false, Image.FORMAT_RGBA8)
	sheet.fill(Color(0.07, 0.08, 0.09))
	for i in items.size():
		for c in holder.get_children():
			c.free()
		var spec: Dictionary = items[i]
		var night := 1.0 if spec.kind == "bolt" or spec.kind == "moth" or spec.kind == "steam" else 0.0
		var n := _prop(holder, spec.kind, float(spec.pose), night)
		if mode == "dist":
			n.position = Vector3(float(spec.side), float(spec.y), -float(spec.ahead))
			n.rotation = Vector3(float(spec.pitch), float(spec.yaw), 0.0)
			_chase(cam)
		else:
			_card(holder, n)
			_frame(cam, n)
		var frames := 5 if i == 0 else 3
		for _f in frames:
			await RenderingServer.frame_post_draw
		var img := get_root().get_texture().get_image()
		img.convert(Image.FORMAT_RGBA8)
		img.resize(cw, ch, Image.INTERPOLATE_LANCZOS)
		sheet.blit_rect(img, Rect2i(0, 0, cw, ch), Vector2i((i % cols) * cw, int(i / cols) * ch))
	_save(sheet, path)

func _save(img: Image, path: String) -> void:
	var q := 0.74
	img.save_jpg(path, q)
	var sz := FileAccess.open(path, FileAccess.READ).get_length()
	while sz > 1500000 and q > 0.42:
		q -= 0.08
		img.save_jpg(path, q)
		sz = FileAccess.open(path, FileAccess.READ).get_length()
	print("LIFE jpg ", path, " ", sz)

func _close_list() -> Array:
	return [
		{"kind": "gull", "pose": 0.0}, {"kind": "gull", "pose": 1.0}, {"kind": "gull", "pose": 2.0}, {"kind": "pelican", "pose": 0.0},
		{"kind": "pelican", "pose": 1.0}, {"kind": "pelican", "pose": 2.0}, {"kind": "frigate", "pose": 0.0}, {"kind": "pigeon", "pose": 1.0}]

func _boat_list() -> Array:
	return [
		{"kind": "speedboat", "pose": -1.0}, {"kind": "dolphin", "pose": -1.0}, {"kind": "sail", "pose": -1.0}, {"kind": "yacht", "pose": -1.0},
		{"kind": "taxi", "pose": -1.0}, {"kind": "ski", "pose": -1.0}, {"kind": "cruise", "pose": -1.0}]

func _air_list() -> Array:
	return [
		{"kind": "plane", "pose": -1.0}, {"kind": "banner", "pose": -1.0}, {"kind": "heli", "pose": -1.0},
		{"kind": "kite", "pose": -1.0}, {"kind": "bolt", "pose": -1.0}]

func _street_list() -> Array:
	return [
		{"kind": "scooter", "pose": -1.0}, {"kind": "bike", "pose": -1.0}, {"kind": "jogger", "pose": -1.0}, {"kind": "police", "pose": -1.0},
		{"kind": "performer", "pose": -1.0}, {"kind": "flamingo", "pose": -1.0}, {"kind": "umbrella", "pose": -1.0}, {"kind": "leaf", "pose": -1.0},
		{"kind": "paper", "pose": -1.0}, {"kind": "steam", "pose": -1.0}, {"kind": "moth", "pose": -1.0}]

func _dist(group: String) -> Array:
	var air := [
		{"kind": "gull", "pose": 0.0, "ahead": 46.0, "side": 6.2, "y": 7.4, "pitch": 0.05, "yaw": 0.4},
		{"kind": "pelican", "pose": 0.0, "ahead": 54.0, "side": 7.4, "y": 5.7, "pitch": 0.05, "yaw": 0.3},
		{"kind": "frigate", "pose": 0.0, "ahead": 210.0, "side": 6.0, "y": 30.0, "pitch": 0.0, "yaw": 0.2},
		{"kind": "pigeon", "pose": 1.0, "ahead": 32.0, "side": -5.4, "y": 3.2, "pitch": 0.1, "yaw": 0.3},
		{"kind": "plane", "pose": -1.0, "ahead": 900.0, "side": 40.0, "y": 88.0, "pitch": 0.08, "yaw": PI},
		{"kind": "banner", "pose": -1.0, "ahead": 220.0, "side": 16.0, "y": 32.0, "pitch": 0.04, "yaw": 0.9},
		{"kind": "heli", "pose": -1.0, "ahead": 170.0, "side": 12.0, "y": 26.0, "pitch": -0.05, "yaw": 0.7},
		{"kind": "kite", "pose": -1.0, "ahead": 42.0, "side": 7.5, "y": 7.0, "pitch": 0.0, "yaw": 0.2},
		{"kind": "bolt", "pose": -1.0, "ahead": 1600.0, "side": 340.0, "y": 170.0, "pitch": 0.0, "yaw": 0.0}]
	var water := [
		{"kind": "dolphin", "pose": -1.0, "ahead": 34.0, "side": 9.6, "y": 4.6, "pitch": 0.1, "yaw": 0.3},
		{"kind": "speedboat", "pose": -1.0, "ahead": 58.0, "side": 6.6, "y": 0.12, "pitch": 0.05, "yaw": 0.2},
		{"kind": "sail", "pose": -1.0, "ahead": 92.0, "side": 14.0, "y": 0.08, "pitch": 0.04, "yaw": 1.18},
		{"kind": "yacht", "pose": -1.0, "ahead": 110.0, "side": 11.4, "y": 0.08, "pitch": 0.04, "yaw": 0.55},
		{"kind": "taxi", "pose": -1.0, "ahead": 74.0, "side": 6.7, "y": 0.08, "pitch": 0.04, "yaw": 0.4},
		{"kind": "ski", "pose": -1.0, "ahead": 44.0, "side": 6.4, "y": 0.08, "pitch": 0.04, "yaw": 0.22},
		{"kind": "cruise", "pose": -1.0, "ahead": 560.0, "side": 164.0, "y": 0.08, "pitch": 0.0, "yaw": 1.28}]
	var street := [
		{"kind": "scooter", "pose": -1.0, "ahead": 40.0, "side": -5.8, "y": 0.0, "pitch": 0.0, "yaw": 0.04},
		{"kind": "bike", "pose": -1.0, "ahead": 48.0, "side": -5.5, "y": 0.0, "pitch": 0.0, "yaw": 0.05},
		{"kind": "jogger", "pose": -1.0, "ahead": 28.0, "side": -5.1, "y": 0.0, "pitch": 0.08, "yaw": 0.0},
		{"kind": "police", "pose": -1.0, "ahead": 36.0, "side": -6.4, "y": 0.0, "pitch": 0.0, "yaw": 0.02},
		{"kind": "performer", "pose": -1.0, "ahead": 34.0, "side": 7.6, "y": 0.0, "pitch": 0.0, "yaw": 0.6},
		{"kind": "flamingo", "pose": -1.0, "ahead": 54.0, "side": 8.6, "y": 0.0, "pitch": 0.0, "yaw": 0.4},
		{"kind": "umbrella", "pose": -1.0, "ahead": 46.0, "side": 9.2, "y": 0.0, "pitch": 0.0, "yaw": 0.2},
		{"kind": "leaf", "pose": -1.0, "ahead": 60.0, "side": 0.9, "y": 1.05, "pitch": 0.0, "yaw": 0.4},
		{"kind": "paper", "pose": -1.0, "ahead": 52.0, "side": -2.8, "y": 0.9, "pitch": 0.3, "yaw": 0.5},
		{"kind": "steam", "pose": -1.0, "ahead": 52.0, "side": -4.4, "y": 0.15, "pitch": 0.0, "yaw": 0.0},
		{"kind": "moth", "pose": -1.0, "ahead": 33.0, "side": -6.1, "y": 5.4, "pitch": 0.0, "yaw": 0.0}]
	if group == "air":
		return air
	if group == "water":
		return water
	return street

func _snap(path: String, frames: int) -> void:
	for _i in frames:
		await RenderingServer.frame_post_draw
	var img := get_root().get_texture().get_image()
	_save(img, path)
