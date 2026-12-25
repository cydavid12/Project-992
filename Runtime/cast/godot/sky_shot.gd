extends SceneTree
## Pictures of the sky's life without the built city: the light rig, the sea, the far skyline and a plain road, seen by the chase camera at a real place of the route.
##   Tools/draw --path Runtime/app --rendering-driver vulkan -s res://cast/sky_shot.gd --resolution 1280x832 -- --out=/abs/name --shots="label,lat,lon,heading,2027-07-04T21:10:00,weather,t1/t2/..[,option=value ..]" ...
## t: seconds after the start; weather: clear broken overcast rain storm shower. Options: flash=ground:3.0:0.1 (kind, km, turn), event=drones, wind=x:z, height=m, pitch=degrees, off (the sky's life hidden), high (quality)
class Fake extends Node3D:
	var rig: SkyRig; var cam: ChaseCamera; var ocean: Node3D; var opt: Node; var slug := "miami"; var origin := PackedFloat64Array([0.0, 0.0, 0.0]); var world_dir := ""; var director: Node; var tiles: Node; var car: Node3D
	func _init() -> void: pass
const SKY := {"clear": [0.12, 0.0, 30000.0], "broken": [0.45, 0.0, 28000.0], "overcast": [0.95, 0.0, 22000.0], "rain": [0.92, 0.35, 9000.0], "storm": [1.0, 0.7, 6000.0], "shower": [0.42, 0.02, 26000.0]}

func _initialize() -> void:
	await process_frame
	var arg := {}; for a in OS.get_cmdline_user_args(): arg[a.get_slice("=", 0).trim_prefix("--")] = a.substr(a.find("=") + 1)
	var plan := preload("res://cast/sky_plan.gd"); var m := Fake.new(); m.rig = SkyRig.new(); m.cam = ChaseCamera.new(); m.rig.quality = arg.get("quality", "low"); root.add_child(m); m.add_child(m.rig); m.add_child(m.cam); m.cam.current = true
	m.ocean = (load("res://ocean/ocean.tscn") as PackedScene).instantiate(); m.add_child(m.ocean)
	var code := GDScript.new(); code.source_code = FileAccess.get_file_as_string(ProjectSettings.globalize_path("res://").path_join("../skyline/skyline.gd")); code.reload(); var far: Node3D = code.new(); m.add_child(far); far.setup(m); far.follow(m.origin, {}, 1.0)
	var road := Node3D.new(); m.add_child(road); _road(road); var sky := CastHeavens.new(); sky.main = m; m.add_child(sky); var env: Environment = m.rig.env; env.tonemap_mode = Environment.TONE_MAPPER_AGX if arg.has("agx") else env.tonemap_mode; env.ssr_enabled = true
	for line in (FileAccess.get_file_as_string(arg.shots.substr(1)) if arg.shots.begins_with("@") else arg.shots).replace("\n", " ").split(" ", false):      # --shots=@file: one shot a line
		var q: PackedStringArray = line.split(","); var o := {}; for x in q.slice(7): o[x.get_slice("=", 0)] = x.get_slice("=", 1)
		var at := plan.world(float(q[1]), float(q[2])); var yaw := -deg_to_rad(float(q[3])); var start := Time.get_unix_time_from_datetime_string(q[4]); var w: Array = SKY[q[5]]; var h := float(o.get("height", "4.0"))
		road.transform = Transform3D(Basis(Vector3.UP, yaw), Vector3(at.x, h, at.y)); var car := road.transform; m.cam.cut(); var zone := 4.0 if P992Almanac.dst_hours("US", int(q[4].left(4)), floorf(start / 86400.0)) else 5.0
		var wind := Vector2(-3.5, 0.6); if o.has("wind"): wind = Vector2(float(o.wind.get_slice(":", 0)), float(o.wind.get_slice(":", 1)))
		var d := {"cloud": w[0], "rain": w[1], "visibility_m": w[2], "humidity": 0.7, "wind_x": wind.x, "wind_z": wind.y, "wetness": 1.0 if w[1] > 0.1 else 0.6 if q[5] == "shower" else 0.0}
		sky.clear(); sky._last = -1.0; sky.storm.force = {} if not o.has("flash") else {"kind": o.flash.get_slice(":", 0), "km": float(o.flash.get_slice(":", 1)), "turn": float(o.flash.get_slice(":", 2))}; sky.storm._wait = 0.0; sky.visible = not o.has("off"); if o.has("seed"): sky.storm._r.seed = int(o.seed)
		var show: Node3D = null; var t := 0.0; var end := 0.0; var marks := Array(q[6].split("/")).map(func(x: String) -> float: return float(x)); var first := true; var i := 0; var settle := int(arg.get("settle", "10"))
		while i < marks.size():
			# Between the wanted moments time runs without being drawn; the last eight pictures before each are drawn at 30 a second, as the temporal filter and the sea need.
			var drawing: bool = t >= float(marks[i]) - 8.0 / 30.0 or first; var dt := 1.0 / 30.0
			m.cam.follow(car, 0.0, 0.0, dt); if o.has("pitch"): m.cam.rotate_object_local(Vector3.RIGHT, deg_to_rad(float(o.pitch)))
			var c := {"slug": "miami", "x": at.x, "y": h, "z": at.y, "fwd": Vector2(-sin(yaw), -cos(yaw)), "origin": m.origin, "eye": m.cam.global_position, "rain": w[1], "state": "storm" if q[5] == "storm" else q[5], "now": start + t, "wind": wind, "sea": 0.0, "hour": fposmod(start, 86400.0) / 3600.0, "night": 0.0}
			m.rig.update(start + t + zone * 3600.0, 25.78, -80.15, d, dt if not first else 0.0); m.rig._origin = Vector3.ZERO; c.sun = m.rig.sun_dir; c.night = m.rig.night
			if o.get("shower", "") != "" or q[5] == "shower": sky._rained = 60.0; if first: sky.bow.power = 1.0
			if o.has("event"):
				if show == null: show = load("res://cast/skyshow.gd").new(); sky.add_child(show); show.start({"f": o.event, "e": {"seed": int(o.get("seed", "5")), "distance": 1000.0, "bearing": 0.0}, "many": o.has("many")}, Vector3(c.fwd.x, 0, c.fwd.y), c)
				if q[5] == "shower": sky.bow_for = 2.0
				show.run(t, dt, c, null)
			if sky.visible: sky.step(dt, c)
			m.ocean.set_state({"time": t, "camera": m.cam.global_position, "wind": wind, "slug": "miami"}) if drawing else null
			if first:
				for k in settle: m.ocean.set_state({"time": t, "camera": m.cam.global_position, "wind": wind, "slug": "miami"}); m.ocean._mwait = 0; await _drawn()
				first = false
			elif drawing: await _drawn()
			if t >= float(marks[i]):
				var f := "%s_%s_%s.png" % [arg.out, q[0], marks[i]]; i += 1; if DisplayServer.get_name() != "headless": root.get_texture().get_image().save_png(f)
				print("SKY ", f, " ev %.2f night %.2f sun %.1f moon %.1f shells %d planes %d flash %.2f lux %.2f bow %.2f" % [m.rig.ev, m.rig.night, rad_to_deg(asin(m.rig.sun_dir.y)), rad_to_deg(asin(m.rig.moon_dir.y)), sky.works.shells.multimesh.visible_instance_count, sky.planes.bodies.multimesh.visible_instance_count, sky.storm.now_lit, sky._lux.length(), sky.bow.power])
			t += dt
		if show: show.queue_free()
	quit()

func _road(n: Node3D) -> void:
	var add := func(mesh: Mesh, p: Vector3, col: Color, rough: float) -> void: var i := MeshInstance3D.new(); i.mesh = mesh; i.position = p; var s := StandardMaterial3D.new(); s.albedo_color = col.linear_to_srgb(); s.roughness = rough; i.material_override = s; n.add_child(i)
	var b := BoxMesh.new(); b.size = Vector3(14, 0.6, 900); add.call(b, Vector3(0, -0.3, -440), Color(0.09, 0.09, 0.09), 0.75); var w := BoxMesh.new(); w.size = Vector3(0.3, 0.8, 900)
	for x in [-7.0, 7.0]: add.call(w, Vector3(x, 0.4, -440), Color(0.38, 0.37, 0.35), 0.8)
	var l := BoxMesh.new(); l.size = Vector3(0.12, 0.02, 3.0)
	for k in 40: add.call(l, Vector3(-1.8, 0.0, -6.0 - k * 12.0), Color(0.7, 0.7, 0.68), 0.6); add.call(l, Vector3(1.8, 0.0, -6.0 - k * 12.0), Color(0.7, 0.7, 0.68), 0.6)

func _drawn() -> void:
	if DisplayServer.get_name() == "headless": await process_frame
	else: await RenderingServer.frame_post_draw
