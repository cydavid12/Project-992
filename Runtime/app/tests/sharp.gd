extends SceneTree
## The Porsche stays sharp, the world blurs. Needs the real renderer: Tools/draw --path Runtime/app -s tests/sharp.gd -- [out=<folder>] [size=960x540] [up=fsr2|taa] [only=30,30_freed]
## The car (the real one when it is plugged in) drives with the app's camera and the app's lens at 0, 20 and 30 m/s, steady, over bumps, and while other nodes are
## freed in every frame as in the streamed city (core/steady_motion.gd mends that;
## "30_unmended" shows the fault and must stay smeared, or the mending is no longer needed). All runs end at the same metre. The plate's edges must keep 95 % of their strength at standstill; the road's cross
## lines must be as long as the shutter says.
const DT := 1.0 / 30.0; const N := 14; const LINE := 0.10; const GAP := 4.0
var a := {"out": "", "size": "960x540", "up": "", "only": "", "shutter": "0.5"}
var cam := ChaseCamera.new(); var lens := P992LensEffect.new(); var car: Node3D; var plate: MeshInstance3D; var litter: Node3D; var bad := 0
class Main extends Node3D:
	var car: Node3D
	var _traffic := {}
var main := Main.new(); var steady: Node = preload("res://core/steady_motion.gd").new()

func _init() -> void:
	for s in OS.get_cmdline_user_args():
		var k := s.split("=", true, 1)
		if k.size() == 2: a[k[0]] = k[1]
	_go()

func _go() -> void:
	await process_frame
	var z := String(a.size).split("x"); root.size = Vector2i(int(z[0]), int(z[1])); root.msaa_3d = Viewport.MSAA_DISABLED
	if a.up == "fsr2": root.scaling_3d_mode = Viewport.SCALING_3D_MODE_FSR2; root.scaling_3d_scale = 0.67
	elif a.up == "taa": root.use_taa = true
	var env := Environment.new(); env.background_mode = Environment.BG_COLOR; env.background_color = Color(0.5, 0.6, 0.7); env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; env.ambient_light_color = Color.WHITE
	env.background_intensity = 1.0; env.tonemap_mode = Environment.TONE_MAPPER_LINEAR
	lens.shutter = float(a.shutter); lens.film = 0.0; lens.colour = 1.0
	var we := WorldEnvironment.new(); we.environment = env; we.compositor = Compositor.new(); we.compositor.compositor_effects = [lens]; root.add_child(we)
	root.add_child(cam); cam.make_current(); root.add_child(_road())
	car = (load("res://vehicle/car.tscn") as PackedScene).instantiate() if ResourceLoader.exists("res://vehicle/car.tscn") else (load("res://standin/car.gd") as GDScript).new()
	root.add_child(main); main.car = car; steady.main = main; main.add_child(car); plate = _plate(); plate.position = Vector3(0, 0.60, 2.31); car.add_child(plate); main.add_child(steady); steady.set_process(false)
	litter = Node3D.new(); root.add_child(litter)
	var still := await _drive("still", 0.0, false, false)
	for c: Array in [["30", 30.0, false, false], ["30_freed", 30.0, false, true], ["30_unmended", 30.0, false, true], ["20", 20.0, false, false], ["30_bumps", 30.0, true, false]]:
		if a.only != "" and not c[0] in String(a.only).split(","): continue
		steady.on = c[0] != "30_unmended"
		var m := await _drive(c[0], c[1], c[2], c[3]); var keep: float = m.edge / still.edge
		var want := maxf(float(a.shutter) * float(c[1]) * DT, LINE); var good: bool = keep > 0.95 and absf(m.line - want) < 0.25 * want
		if not steady.on: good = keep < 0.8
		if not good: bad += 1
		print("SHARP %-9s plate %.1f %% of standstill, road line %.2f m long (shutter says %.2f)  %s" % [c[0], keep * 100.0, m.line, want, "ok" if good else "FAIL"])
	if a.out != "" and a.only == "": cam.distance = 6.6; cam.height = 1.75; cam.side = 0.0; await _drive("still_old_camera", 0.0, false, false)
	print("P992 sharp: ", bad, " failed"); quit(1 if bad else 0)

func _drive(name: String, v: float, bumps: bool, freed: bool) -> Dictionary:
	cam.cut(); lens._n = 0; lens._has_last = false;
	for i in N:
		var z := -40.0 + v * DT * (N - 1 - i)
		car.transform = Transform3D(Basis(Vector3.RIGHT, 0.002 * sin(z * 1.3) if bumps else 0.0), Vector3(0, 0.004 * sin(z * 0.9) if bumps else 0.0, z))
		if car.has_method("drive"): car.drive({"speed": v, "steer": 0.0}, DT)
		cam.follow(car.transform, v, 0.0, DT)
		if freed:
			var m := MeshInstance3D.new(); m.mesh = BoxMesh.new(); m.position = Vector3(30, 1, z); litter.add_child(m)
			if litter.get_child_count() > 2: litter.get_child(0).queue_free()
		steady._process(DT)          # this script moves things before the nodes' own _process; here the order of the app
		await RenderingServer.frame_post_draw
	var im := root.get_texture().get_image()
	if a.out != "": im.save_png(String(a.out).path_join("sharp_%s.png" % name))
	return {"edge": _edge(im), "line": _line(im) if cam.side != 0.0 else 0.0}

## Mean step between neighbouring pixels on the plate.
func _edge(im: Image) -> float:
	var h := Vector3(0.26, 0.065, 0.0); var p := cam.unproject_position(plate.global_transform * Vector3(-h.x, h.y, 0)); var q := cam.unproject_position(plate.global_transform * Vector3(h.x, -h.y, 0)); var k := Vector2(im.get_size()) / root.get_visible_rect().size
	var r := Rect2i(Vector2i(p * k), Vector2i((q - p) * k)); var s := 0.0; var n := 0
	for y in range(r.position.y, r.end.y): for x in range(r.position.x, r.end.x):
		var l := im.get_pixel(x, y).get_luminance(); s += absf(l - im.get_pixel(x + 1, y).get_luminance()) + absf(l - im.get_pixel(x, y + 1).get_luminance()); n += 1
	return s / maxi(n, 1)

## Length on the road (metres) of the cross line beside the car, about 7 m from the camera, where a pixel covers 3 cm: brightness summed along the road over its peak.
## A line of width LINE smeared over a longer way s gives s. Averaged across the line, because the blur is dithered from pixel to pixel.
func _line(im: Image) -> float:
	var k := Vector2(im.get_size()) / root.get_visible_rect().size; var v := PackedFloat32Array(); var step := 0.02
	for i in 100:
		var sum := 0.0
		for j in 50: sum += im.get_pixelv(Vector2i(cam.unproject_position(Vector3(2.0 + j * 0.026, 0.0, -41.0 + i * step)) * k)).srgb_to_linear().r
		v.append(sum / 50.0)
	var s := v.duplicate(); s.sort(); var low := s[12]; var top := 0.0; var all := 0.0
	for x in v: top = maxf(top, x - low); all += maxf(x - low, 0.0)
	return all * step / maxf(top, 0.001)

func _flat(c: Color) -> StandardMaterial3D:
	var s := StandardMaterial3D.new(); s.albedo_color = c; s.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED; s.disable_receive_shadows = true; return s

func _road() -> Node3D:
	var n := Node3D.new(); var m := MeshInstance3D.new(); var p := PlaneMesh.new(); p.size = Vector2(24, 400); m.mesh = p; m.material_override = _flat(Color(0.08, 0.08, 0.08)); m.position.y = -0.01; n.add_child(m)
	var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; var q := PlaneMesh.new(); q.size = Vector2(6, LINE); q.material = _flat(Color(0.8, 0.8, 0.8)); mm.mesh = q; mm.instance_count = 80
	for i in 80: mm.set_instance_transform(i, Transform3D(Basis(), Vector3(4.6, 0.0, 100.0 - i * GAP)))
	var w := MultiMeshInstance3D.new(); w.multimesh = mm; n.add_child(w); return n

func _plate() -> MeshInstance3D:
	var im := Image.create(104, 26, false, Image.FORMAT_RGB8); im.fill(Color(0.02, 0.02, 0.02))
	for x in range(6, 98): for y in range(4, 22):
		if (x / 5) % 2 == 0 and (y / 4) % 3 != 2: im.set_pixel(x, y, Color(0.8, 0.8, 0.8))
	im.generate_mipmaps(); var q := QuadMesh.new(); q.size = Vector2(0.52, 0.13); var m := _flat(Color.WHITE); m.albedo_texture = ImageTexture.create_from_image(im); m.cull_mode = BaseMaterial3D.CULL_DISABLED
	var n := MeshInstance3D.new(); n.mesh = q; n.material_override = m; return n
