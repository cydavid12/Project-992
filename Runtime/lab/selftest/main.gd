extends Node3D
## Lab self-test street: a clean version and a version with planted faults (condition "faults"). Not project art.
var faults := false
var agents: Array = []
var blinker: MeshInstance3D
var t := 0.0

func noise_tex(a: Color, b: Color, seed_: int, size := 512, freq := 0.02) -> ImageTexture:
	var n := FastNoiseLite.new(); n.seed = seed_; n.frequency = freq; n.fractal_octaves = 6
	var src := n.get_seamless_image(size, size); var im := Image.create(size, size, false, Image.FORMAT_RGB8)
	var g := RandomNumberGenerator.new(); g.seed = seed_
	for y in size: for x in size: im.set_pixel(x, y, a.lerp(b, clampf(src.get_pixel(x, y).r + g.randf_range(-.12, .12), 0, 1)))
	im.generate_mipmaps(); return ImageTexture.create_from_image(im)

func mat(tex: Texture2D, rough := .85) -> StandardMaterial3D:
	var m := StandardMaterial3D.new(); m.albedo_texture = tex; m.roughness = rough; m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC; return m

## Box with UVs in metres (uv = metres / tile)
func box(nm: String, size: Vector3, pos: Vector3, m: Material, tile := 3.0, stretch := Vector2.ONE) -> MeshInstance3D:
	var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for ax in 3: for sgn in [-1, 1]:
		var n := Vector3.ZERO; n[ax] = sgn
		var u := Vector3.ZERO; var v := Vector3.ZERO
		if ax == 1: u = Vector3(1, 0, 0); v = Vector3(0, 0, 1)
		elif ax == 0: u = Vector3(0, 0, 1); v = Vector3(0, 1, 0)
		else: u = Vector3(1, 0, 0); v = Vector3(0, 1, 0)
		var q := []
		for c in [Vector2(-1, -1), Vector2(1, -1), Vector2(1, 1), Vector2(-1, 1)]: q.append((n + u * c.x + v * c.y) * size / 2)
		var order := [0, 1, 2, 0, 2, 3]
		if (q[1] - q[0]).cross(q[2] - q[0]).dot(n) > 0: order = [0, 2, 1, 0, 3, 2]
		for i in order:
			st.set_normal(n); st.set_uv(Vector2(q[i].dot(u), q[i].dot(v)) / tile * stretch); st.add_vertex(q[i])
	st.generate_tangents(); var mi := MeshInstance3D.new(); mi.mesh = st.commit(); mi.name = nm; mi.position = pos; mi.material_override = m; add_child(mi); return mi

func lab_setup(cfg: Dictionary) -> void:
	faults = cfg.get("condition", "") == "faults"; var night: bool = cfg.get("condition", "") == "night"
	seed(int(cfg.get("seed", 1)))
	var env := Environment.new(); env.background_mode = Environment.BG_SKY; var sky := Sky.new(); var sm := ProceduralSkyMaterial.new(); sky.sky_material = sm; env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY; env.tonemap_mode = Environment.TONE_MAPPER_AGX
	if night: sm.sky_top_color = Color(.001, .001, .003); sm.sky_horizon_color = Color(.002, .002, .004); sm.ground_horizon_color = sm.sky_horizon_color; sm.ground_bottom_color = Color.BLACK
	var we := WorldEnvironment.new(); we.environment = env; add_child(we)
	var sun := DirectionalLight3D.new(); sun.rotation_degrees = Vector3(-42, 35, 0); sun.light_energy = .02 if night else 1.3; sun.shadow_enabled = true; add_child(sun)
	var asphalt := mat(noise_tex(Color(.12, .12, .125), Color(.26, .25, .24), 1)); var stone := mat(noise_tex(Color(.42, .39, .35), Color(.7, .66, .6), 2)); var paving := mat(noise_tex(Color(.35, .34, .33), Color(.55, .53, .5), 3))
	for k in 36:                                                     # road tiles 20 m, 8 m wide
		if faults and k == 2: continue                               # HOLE in the road, z -50..-30... tile centre -40
		box("road_%d" % k, Vector3(8, .3, 20), Vector3(0, -.15 + (-.12 if faults and k == 1 else 0.0), 10 - k * 20 - 10), asphalt)
	box("ground_l", Vector3(200, .3, 1400), Vector3(-104, -.15, -600), paving); box("ground_r", Vector3(200, .3, 1400), Vector3(104, -.15, -600), paving)
	var g := RandomNumberGenerator.new(); g.seed = 7
	for k in 10: for s in [-1, 1]:
		var h := g.randf_range(9, 26); var w := g.randf_range(12, 17)
		box("house_%d_%d" % [k, s], Vector3(w, h, 16), Vector3(s * (8 + w / 2), h / 2, -k * 20 - 2), stone, 4.0, Vector2(.02, 1) if faults and k == 1 and s == 1 else Vector2.ONE)     # STRETCHED on house_1_1
	for k in 6: box("bench_%d" % k, Vector3(.6, .5, 2), Vector3(-6, .25, -8 - 16 * k), asphalt)
	for k in 3:
		var c := box("car_%d" % k, Vector3(1.8, 1.4, 4.4), Vector3(2, .7, -15 - k * 22), stone); agents.append({"id": k, "kind": "car", "node": c, "speed": 8.0, "half": Vector3(.9, .7, 2.2)}); c.add_to_group("agents")
	merged_house(Vector3(-24, 0, 4), stone)                              # behind the camera, 40 m long, with a pane set back 0.3 m: must stay silent
	if faults:
		box("no_material", Vector3(2, 2, 2), Vector3(-6.4, 1, -24.5), null)
		box("floating_crate", Vector3(1, 1, 1), Vector3(5, 2.2, -14), stone)
		box("poke_through", Vector3(3, 1, 1.2), Vector3(7.5, .5, -9), asphalt)          # INTERSECTS house_0_1
		box("zfight_panel", Vector3(3, 3, 4), Vector3(-8.0 - 1.5 + .0005, 2.0, -17), mat(noise_tex(Color(.5, .1, .1), Color(.7, .2, .2), 4)))   # COPLANAR with house_1_-1 front
		var lod := box("lod_popper", Vector3(3, 6, 3), Vector3(-4.6, 3, -40), stone); lod.visibility_range_end = 39.5
		blinker = box("blinker", Vector3(1.5, 1.5, .4), Vector3(5.4, 1.2, -20), paving); blinker.process_mode = Node.PROCESS_MODE_ALWAYS
		agents[1].speed = 0.0; agents[1]["wants"] = 8.0; agents[2]["node"].position = Vector3(2.4, .7, -40)          # car 2 drives into nothing; car 0 runs into stuck car 1
		agents[0].speed = 14.0

func merged_house(at: Vector3, m: Material) -> void:
	var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for b in [[Vector3(40, 8, 6), Vector3(20, 4, 0)], [Vector3(2, 2, .04), Vector3(20, 3, 3.35)], [Vector3(3, .3, 1), Vector3(30, 5, 3.2)]]:
		var x := BoxMesh.new(); x.size = b[0]; st.append_from(x, 0, Transform3D(Basis(), b[1]))
	var mi := MeshInstance3D.new(); mi.mesh = st.commit(); mi.name = "merged_house"; mi.position = at + Vector3(0, 0, 8); mi.material_override = m; add_child(mi)

func lab_ready() -> bool: return true
func _process(dt: float) -> void:
	t += dt
	for a in agents: a.node.position.z -= a.speed * dt
func _ready() -> void: get_tree().process_frame.connect(func(): if blinker: blinker.visible = Engine.get_process_frames() % 3 != 0)
func lab_state() -> Dictionary:
	var out := []
	for a in agents: out.append({"id": a.id, "kind": a.kind, "pos": [a.node.position.x, a.node.position.y, a.node.position.z], "yaw": 0.0, "speed": a.speed, "wants": a.get("wants", a.speed), "half": [a.half.x, a.half.y, a.half.z]})
	return {"time": t, "agents": out}
