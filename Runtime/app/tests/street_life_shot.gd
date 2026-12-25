extends SceneTree
## Stand-in Ocean Drive, because the city and the vehicle meshes are not installed.
## Before: one moving car, three parked, two people. After: the tested kerb row, pavement and clutter.
## Same meshes both times, so the draw count does not grow. Far from the camera the row is the same mesh.
const Busy := preload("res://director/busy.gd")

var world: Node3D
var cars: MultiMeshInstance3D
var people: MultiMeshInstance3D
var clutter: MultiMeshInstance3D
var tables: MultiMeshInstance3D
var car_mesh: ArrayMesh
var person_mesh: ArrayMesh
var box_mesh: ArrayMesh
var _w := 1280
var _h := 720
var _out := "/tmp/street_life"
var logical := {}

func _init() -> void:
	ProjectSettings.set_setting("rendering/lights_and_shadows/directional_shadow/size", 1024)
	ProjectSettings.set_setting("rendering/lights_and_shadows/directional_shadow/soft_shadow_filter_quality", 1)
	call_deferred("_run")

func _arg(k: String, d: String) -> String:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--" + k):
			return a.get_slice("=", 1) if "=" in a else "1"
	return d

func _run() -> void:
	_w = int(_arg("w", "1280"))
	_h = int(_arg("h", "720"))
	_out = _arg("out", "/tmp/street_life")
	DirAccess.make_dir_recursive_absolute(_out)
	root.size = Vector2i(_w, _h)
	_build()
	for _i in 5:
		await process_frame
	var gpu_b := _gpu()
	var tri_b := _tris()
	var drw_b := _draws()
	_save("life_before.jpg")
	_apply(true)
	for _i in 4:
		await process_frame
	var gpu_a := _gpu()
	var tri_a := _tris()
	var drw_a := _draws()
	_save("life_after.jpg")
	print("STREET_LIFE logical before tris ", tri_b, " draws ", drw_b, " after tris ", tri_a, " draws ", drw_a, " ratio ", float(tri_a) / maxf(float(tri_b), 1.0))
	print("STREET_LIFE gpu before draws ", gpu_b.d, " prims ", gpu_b.p, " after draws ", gpu_a.d, " prims ", gpu_a.p)
	print("STREET_LIFE detail ", logical)
	quit(0)

func _build() -> void:
	world = Node3D.new()
	root.add_child(world)
	var env := Environment.new()
	var sky := Sky.new()
	var sm := ProceduralSkyMaterial.new()
	sm.sky_top_color = Color(0.45, 0.62, 0.82)
	sm.sky_horizon_color = Color(0.96, 0.72, 0.48)
	sm.ground_horizon_color = Color(0.55, 0.42, 0.32)
	sm.ground_bottom_color = Color(0.18, 0.14, 0.10)
	sm.sun_angle_max = 22.0
	sky.sky_material = sm
	env.background_mode = Environment.BG_SKY
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.fog_enabled = true
	env.fog_light_color = Color(0.86, 0.78, 0.66)
	env.fog_density = 0.008
	env.fog_aerial_perspective = 0.4
	var we := WorldEnvironment.new()
	we.environment = env
	if ProjectSettings.get_setting("rendering/lights_and_shadows/use_physical_light_units"):
		var ca := CameraAttributesPhysical.new()
		ca.exposure_aperture = 5.6
		ca.exposure_shutter_speed = 80.0
		ca.exposure_sensitivity = 40.0
		we.camera_attributes = ca
		env.background_energy_multiplier = 1.0
	world.add_child(we)
	var sun := DirectionalLight3D.new()
	sun.light_color = Color(1.0, 0.78, 0.55)
	sun.light_energy = 1.15
	sun.light_intensity_lux = 14000.0
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 80.0
	sun.shadow_bias = 0.05
	sun.light_angular_distance = 0.6
	var el := deg_to_rad(24.0)
	var az := deg_to_rad(-55.0)
	sun.look_at_from_position(Vector3.ZERO, -Vector3(sin(az) * cos(el), sin(el), -cos(az) * cos(el)))
	world.add_child(sun)
	var road := PlaneMesh.new()
	road.size = Vector2(16.0, 150.0)
	road.subdivide_width = 129
	road.subdivide_depth = 99
	_solid(road, Vector3(-1.6, 0.0, -60.0), Color(0.22, 0.22, 0.23), 0.92)
	var walk := PlaneMesh.new()
	walk.size = Vector2(6.5, 140.0)
	walk.subdivide_width = 24
	walk.subdivide_depth = 70
	_solid(walk, Vector3(6.4, 0.02, -55.0), Color(0.62, 0.58, 0.52), 0.86)
	_solid(walk, Vector3(-7.6, 0.02, -55.0), Color(0.55, 0.58, 0.48), 0.9)
	_slab(Vector3(2.15, 0.08, -55.0), Vector3(0.18, 0.16, 140.0), Color(0.72, 0.70, 0.66), 0.7)
	box_mesh = _unit_box()
	_facades()
	_palms()
	_dashes()
	car_mesh = _car()
	person_mesh = _person()
	cars = _mm(car_mesh, 40, false)          # no shadow pass: the extra cars would be drawn again in every cascade
	people = _mm(person_mesh, 28, false)
	clutter = _mm(box_mesh, 36, false)
	tables = _mm(box_mesh, 4, false)
	world.add_child(cars)
	world.add_child(people)
	world.add_child(clutter)
	world.add_child(tables)
	_slab(Vector3(-0.15, 0.72, 3.4), Vector3(1.85, 0.42, 2.4), Color(0.05, 0.05, 0.06), 0.35) ## the Porsche's hood, same in both frames, in its own lane
	var cam := Camera3D.new()
	cam.fov = 52.0
	cam.far = 400.0
	cam.current = true
	world.add_child(cam)
	cam.look_at_from_position(Vector3(-0.45, 1.55, 5.6), Vector3(0.35, 1.05, -24.0))
	get_root().get_viewport().msaa_3d = Viewport.MSAA_2X if _w >= 1600 else Viewport.MSAA_DISABLED
	_apply(false)

var _facade: MultiMeshInstance3D
func _facades() -> void:
	_facade = _mm(box_mesh, 9, true)
	world.add_child(_facade)
	var cols := [Color(0.86, 0.72, 0.62), Color(0.93, 0.86, 0.74), Color(0.74, 0.80, 0.72), Color(0.82, 0.64, 0.58), Color(0.90, 0.88, 0.80)]
	for i in 9:
		var h := 10.0 + float((i * 3) % 5) * 3.2
		var xf := Transform3D(Basis.from_scale(Vector3(4.8, h, 11.0)), Vector3(11.4, 0.0, -6.0 - float(i) * 14.5))
		_facade.multimesh.set_instance_transform(i, xf)
		_facade.multimesh.set_instance_color(i, cols[i % cols.size()])
	_facade.multimesh.visible_instance_count = 9

func _palms() -> void:
	var trunks := _mm(box_mesh, 7, true)
	var crowns := _mm(box_mesh, 7, true)
	world.add_child(trunks)
	world.add_child(crowns)
	for i in 7:
		trunks.multimesh.set_instance_transform(i, Transform3D(Basis.from_scale(Vector3(0.28, 6.5, 0.28)), Vector3(-6.2, 0.0, -4.0 - float(i) * 16.0)))
		trunks.multimesh.set_instance_color(i, Color(0.32, 0.24, 0.14))
		crowns.multimesh.set_instance_transform(i, Transform3D(Basis.from_scale(Vector3(3.2, 1.4, 3.2)), Vector3(-6.2, 5.5, -4.0 - float(i) * 16.0)))
		crowns.multimesh.set_instance_color(i, Color(0.10, 0.28, 0.12))
	trunks.multimesh.visible_instance_count = 7
	crowns.multimesh.visible_instance_count = 7

func _dashes() -> void:
	var d := _mm(box_mesh, 14, false)
	world.add_child(d)
	for i in 14:
		d.multimesh.set_instance_transform(i, Transform3D(Basis.from_scale(Vector3(0.12, 0.02, 2.4)), Vector3(-1.65, 0.03, -6.0 - float(i) * 8.0)))
		d.multimesh.set_instance_color(i, Color(0.78, 0.74, 0.62))
	d.multimesh.visible_instance_count = 14

func _apply(full: bool) -> void:
	var paints := {"white": Color(0.88, 0.88, 0.86), "pearl": Color(0.92, 0.90, 0.84), "silver": Color(0.70, 0.72, 0.74), "grey": Color(0.45, 0.46, 0.48), "graphite": Color(0.24, 0.25, 0.27), "black": Color(0.07, 0.07, 0.08), "navy": Color(0.10, 0.14, 0.24), "blue": Color(0.14, 0.26, 0.46), "red": Color(0.48, 0.09, 0.09), "green": Color(0.12, 0.26, 0.16), "sand": Color(0.64, 0.55, 0.40), "maroon": Color(0.34, 0.09, 0.11)}
	var placed := []
	if full:
		for r in Busy.kerb_row(16, 15.0, 2.3):
			var kind := String(r.kind)
			var sc := Vector3(float(r.half) / 0.9, 1.15 if kind == "delivery_van" else 0.62 if kind == "scooter" or kind == "motorcycle" else 0.92, 1.22 if kind == "delivery_van" else 0.38 if kind == "scooter" or kind == "motorcycle" else 1.0)
			placed.append({"p": Vector3(2.35 + float(r.offset), 0.0, -4.0 - float(r.s)), "yaw": -float(r.tilt), "sc": sc, "paint": paints.get(r.paint, paints.white).lerp(Color(0.28, 0.22, 0.16), float(r.dirt)), "kind": kind})
		var spots := [[0.0, -18.0], [-3.3, -27.0], [0.0, -41.0], [0.0, -48.5], [0.0, -56.0], [-3.3, -62.0], [-3.3, -84.0]]
		var kinds := ["sedan", "suv", "van", "sedan", "suv_large", "suv", "sedan"]
		for i in spots.size():
			var u := Busy.pick_paint((float(i) + 0.5) / 12.0)
			var sc := Vector3(1.05, 1.05, 1.15) if kinds[i] == "van" or kinds[i] == "suv_large" else Vector3(0.96, 0.9, 1.0)
			placed.append({"p": Vector3(spots[i][0], 0.0, spots[i][1]), "yaw": 0.0 if spots[i][0] > -1.0 else PI, "sc": sc, "paint": paints.get(u, paints.grey), "kind": kinds[i]})
	else:
		placed.append({"p": Vector3(-3.3, 0.0, -26.0), "yaw": PI, "sc": Vector3(0.96, 0.9, 1.0), "paint": paints.red, "kind": "sedan"})
		for z in [-8.0, -36.0, -78.0]:
			placed.append({"p": Vector3(3.7, 0.0, z), "yaw": -0.02, "sc": Vector3(0.96, 0.9, 1.0), "paint": paints.white if z > -20.0 else paints.black if z > -50.0 else paints.silver, "kind": "sedan"})
	var cm: MultiMesh = cars.multimesh
	for i in placed.size():
		var it: Dictionary = placed[i]
		var b := Basis.from_scale(it.sc).rotated(Vector3.UP, it.yaw)
		cm.set_instance_transform(i, Transform3D(b, it.p))
		cm.set_instance_color(i, it.paint)
	cm.visible_instance_count = placed.size()
	var folks := []
	if full:
		folks = [
			[6.3, -9.0, 0.9], [6.7, -9.4, 2.2], [6.1, -10.1, 4.0],
			[6.5, -20.0, 0.2], [7.0, -20.6, 3.1],
			[7.4, -15.2, 1.4], [7.6, -15.6, 1.6],
			[8.2, -15.0, 0.4],
			[6.0, -28.0, 1.0],
			[5.6, -6.5, 0.6],
			[-0.4, -34.0, 1.2], [0.6, -34.4, 1.3],
		]
	else:
		folks = [[6.4, -14.0, 0.4], [6.8, -22.0, 1.8]]
	var pm: MultiMesh = people.multimesh
	var skin := [Color(0.55, 0.38, 0.28), Color(0.72, 0.56, 0.42), Color(0.36, 0.24, 0.18), Color(0.62, 0.44, 0.34)]
	for i in folks.size():
		var f: Array = folks[i]
		var tall := 0.62 if i == 5 or i == 6 else 1.0
		pm.set_instance_transform(i, Transform3D(Basis.from_scale(Vector3(1.0, tall, 1.0)), Vector3(f[0], 0.0, f[1])))
		pm.set_instance_color(i, skin[i % skin.size()])
	pm.visible_instance_count = folks.size()
	var bits := []
	if full:
		for it in Busy.clutter_at("ocean", 78.0):
			if bits.size() >= 28:
				break
			var x := lerpf(5.15, 8.6, clampf((float(it.x) - 0.12) / 3.0, 0.0, 1.0))
			bits.append({"p": Vector3(x, 0.0, -3.0 - float(it.s)), "kind": String(it.kind)})
		bits.append({"p": Vector3(5.55, 0.0, -28.35), "kind": "dog"})
	else:
		bits.append({"p": Vector3(5.3, 0.0, -12.0), "kind": "leaf"})
	var km: MultiMesh = clutter.multimesh
	for i in bits.size():
		var kind := String(bits[i].kind)
		var look := {
			"menu": [Vector3(0.55, 0.9, 0.08), Color(0.84, 0.78, 0.64)],
			"bike": [Vector3(1.5, 0.7, 0.45), Color(0.12, 0.22, 0.36)],
			"bin": [Vector3(0.5, 0.95, 0.45), Color(0.20, 0.26, 0.22)],
			"news": [Vector3(0.6, 1.1, 0.4), Color(0.16, 0.30, 0.46)],
			"plant": [Vector3(0.5, 0.75, 0.5), Color(0.14, 0.36, 0.16)],
			"crate": [Vector3(0.55, 0.4, 0.42), Color(0.46, 0.32, 0.16)],
			"poster": [Vector3(0.08, 1.1, 0.7), Color(0.55, 0.16, 0.22)],
			"leaf": [Vector3(0.35, 0.03, 0.22), Color(0.34, 0.40, 0.16)],
			"dog": [Vector3(0.48, 0.32, 0.22), Color(0.36, 0.24, 0.14)],
		}.get(kind, [Vector3(0.4, 0.7, 0.35), Color(0.4, 0.4, 0.38)])
		var sc: Vector3 = look[0]
		var col: Color = look[1]
		var p: Vector3 = bits[i].p
		p.y = 0.0
		km.set_instance_transform(i, Transform3D(Basis.from_scale(sc), p))
		km.set_instance_color(i, col)
	km.visible_instance_count = bits.size()
	var tm: MultiMesh = tables.multimesh
	if full:
		tm.set_instance_transform(0, Transform3D(Basis.from_scale(Vector3(0.7, 0.08, 0.7)), Vector3(7.5, 0.72, -15.4)))
		tm.set_instance_color(0, Color(0.45, 0.32, 0.18))
		tm.set_instance_transform(1, Transform3D(Basis.from_scale(Vector3(0.7, 0.08, 0.7)), Vector3(7.6, 0.72, -30.0)))
		tm.set_instance_color(1, Color(0.42, 0.30, 0.16))
		tm.visible_instance_count = 2
	else:
		tm.set_instance_transform(0, Transform3D(Basis.from_scale(Vector3(0.7, 0.08, 0.7)), Vector3(8.8, 0.72, -48.0)))
		tm.set_instance_color(0, Color(0.40, 0.28, 0.16))
		tm.visible_instance_count = 1
	logical = {"cars": placed.size(), "people": folks.size(), "clutter": bits.size(), "full": full}

func _save(name: String) -> void:
	var img := root.get_texture().get_image()
	var path := _out.path_join(name)
	img.save_jpg(path, 0.84)
	var sz := FileAccess.get_file_as_bytes(path).size()
	if sz > 1500000:
		img.save_jpg(path, 0.62)
		sz = FileAccess.get_file_as_bytes(path).size()
	print("STREET_LIFE shot ", path, " ", img.get_width(), "x", img.get_height(), " bytes ", sz)

func _gpu() -> Dictionary:
	return {
		"d": RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME),
		"p": RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME),
	}

func _tris() -> int:
	var t := 0
	for c in world.find_children("*", "MeshInstance3D", true, false):
		if c.mesh != null:
			t += c.mesh.get_faces().size() / 3
	for c in world.find_children("*", "MultiMeshInstance3D", true, false):
		var mm: MultiMesh = c.multimesh
		if mm != null and mm.mesh != null:
			t += mm.mesh.get_faces().size() / 3 * mm.visible_instance_count
	return t

func _draws() -> int:
	var n := 0
	for c in world.find_children("*", "GeometryInstance3D", true, false):
		if c.visible:
			n += 1
	return n

func _solid(mesh: Mesh, at: Vector3, col: Color, rough: float) -> void:
	var m := MeshInstance3D.new()
	m.mesh = mesh
	var mat := StandardMaterial3D.new()
	mat.albedo_color = col
	mat.roughness = rough
	m.material_override = mat
	m.position = at
	m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	world.add_child(m)

func _slab(at: Vector3, size: Vector3, col: Color, rough: float) -> void:
	var m := MeshInstance3D.new()
	var b := BoxMesh.new()
	b.size = size
	m.mesh = b
	var mat := StandardMaterial3D.new()
	mat.albedo_color = col
	mat.roughness = rough
	m.material_override = mat
	m.position = at
	world.add_child(m)

func _mm(mesh: Mesh, n: int, shadow := true) -> MultiMeshInstance3D:
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_colors = true
	mm.mesh = mesh
	mm.instance_count = n
	mm.visible_instance_count = 0
	var node := MultiMeshInstance3D.new()
	node.multimesh = mm
	if not shadow:
		node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var mat := StandardMaterial3D.new()
	mat.vertex_color_use_as_albedo = true
	mat.roughness = 0.55
	mat.metallic = 0.08
	node.material_override = mat
	return node

func _unit_box() -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	_add_box(st, Vector3(0, 0.5, 0), Vector3(1, 1, 1), Color.WHITE)
	st.generate_normals()
	return st.commit()

func _car() -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	_add_box(st, Vector3(0, 0.48, 0.15), Vector3(1.8, 0.62, 4.3), Color.WHITE)
	_add_box(st, Vector3(0, 1.05, -0.25), Vector3(1.6, 0.52, 2.1), Color(0.08, 0.10, 0.12))
	_add_box(st, Vector3(0, 0.03, 0.1), Vector3(1.5, 0.04, 3.4), Color(0.02, 0.02, 0.02))   # contact, so the car meets the ground without a shadow cascade
	for x in [-0.78, 0.78]:
		for z in [-1.35, 1.35]:
			_add_box(st, Vector3(x, 0.28, z), Vector3(0.22, 0.42, 0.42), Color(0.05, 0.05, 0.05))
	st.generate_normals()
	return st.commit()

func _person() -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	_add_box(st, Vector3(0, 0.62, 0), Vector3(0.38, 1.15, 0.22), Color(0.25, 0.32, 0.48))
	_add_box(st, Vector3(0, 1.32, 0), Vector3(0.22, 0.24, 0.2), Color(1.15, 0.86, 0.7))
	st.generate_normals()
	return st.commit()

func _add_box(st: SurfaceTool, c: Vector3, s: Vector3, col: Color) -> void:
	var hx := s.x * 0.5
	var hy := s.y * 0.5
	var hz := s.z * 0.5
	var p := PackedVector3Array([
		c + Vector3(-hx, -hy, -hz), c + Vector3(hx, -hy, -hz), c + Vector3(hx, -hy, hz), c + Vector3(-hx, -hy, hz),
		c + Vector3(-hx, hy, -hz), c + Vector3(hx, hy, -hz), c + Vector3(hx, hy, hz), c + Vector3(-hx, hy, hz),
	])
	var faces := [[0, 1, 2, 3], [4, 7, 6, 5], [0, 4, 5, 1], [1, 5, 6, 2], [2, 6, 7, 3], [3, 7, 4, 0]]
	for f in faces:
		var a: Vector3 = p[f[0]]
		var b: Vector3 = p[f[1]]
		var c3: Vector3 = p[f[2]]
		var d: Vector3 = p[f[3]]
		st.set_color(col); st.add_vertex(a); st.set_color(col); st.add_vertex(b); st.set_color(col); st.add_vertex(c3)
		st.set_color(col); st.add_vertex(a); st.set_color(col); st.add_vertex(c3); st.set_color(col); st.add_vertex(d)
