extends SceneTree
## Stills of the Miami landmarks without the city: a road along the set drive, bare ground, the real light rig. Needs Runtime/app/tools/plug_in.sh and the packed landmarks.
##   Tools/draw --path Runtime/app -s <abs>/Runtime/venue/tests/landmark_shot.gd -- <out folder> <width> <height> <shot,shot,...|all> [hour,hour,...] [weather]
## A shot: name = metre on the drive (chase camera), or eye and target by hand (metres of the place).
const SHOTS := {"km8800": [8800.0, 25.0, 8.0], "km8640": [8640.0, 4.0, 5.0], "km8900": [8895.0, 0.0, 8.0], "km9040": [9040.0, 14.0, 22.0], "km9100": [9100.0, 24.0, 22.0], "km9200": [9200.0, -38.0, 5.0], "km9330": [9330.0, -42.0, 4.0], "km9560": [9560.0, 12.0, 10.0], "km9600": [9600.0, 38.0, 14.0],
	"exo": [Vector3(-2700, 1.8, -770), Vector3(-2831, 92, -830), 82.0], "exo_mid": [Vector3(-2760, 60, -800), Vector3(-2831, 66, -830), 50.0], "exo_top": [Vector3(-2700, 180, -740), Vector3(-2831, 190, -830), 30.0], "tower": [Vector3(-2722, 2.2, -372), Vector3(-2790, 33, -399), 72.0], "tower_front": [Vector3(-2738, 2.0, -404), Vector3(-2774, 9, -400), 62.0], "tower_top": [Vector3(-2740, 40, -370), Vector3(-2796, 62, -400), 36.0],
	"arena": [Vector3(-2779, 2.4, -545), Vector3(-2620, 22, -516), 60.0], "arena_near": [Vector3(-2730, 2.4, -480), Vector3(-2620, 18, -516), 66.0], "deco": [Vector3(-2741, 2.4, -1150), Vector3(-2713, 15, -1178), 68.0], "hall": [Vector3(-2748, 2.4, -1165), Vector3(-2690, 13, -1212), 74.0], "opera": [Vector3(-2744, 2.4, -1165), Vector3(-2810, 15, -1210), 74.0], "above": [Vector3(-2560, 120, -1010), Vector3(-2760, 10, -1190), 50.0]}
var rig: P992Light
func _init() -> void: _run.call_deferred()
func _run() -> void:
	var a := OS.get_cmdline_user_args(); var out := a[0]; root.size = Vector2i(int(a[1]), int(a[2])); root.msaa_3d = Viewport.MSAA_2X; DirAccess.make_dir_recursive_absolute(out); var res := ProjectSettings.globalize_path("res://")
	var line: Array = JSON.parse_string(FileAccess.get_file_as_string(res.path_join("../director/paths/miami.json"))).line; var place: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(res.path_join("../venue/miami/place.json")))
	rig = P992Light.new(); rig.quality = "test"; root.add_child(rig); rig.env.ssr_enabled = false; rig.env.ssil_enabled = false
	_box(Vector3(-2760, 0.6, -700), Vector3(6000, 0.4, 6000), Color(0.20, 0.19, 0.175), 0.9)
	for i in range(1690, 2010):                                    # carriageway and pavements along the drive
		var p := Vector3(line[i][0], line[i][1], line[i][2]); var q := Vector3(line[i + 1][0], line[i + 1][1], line[i + 1][2]); if p.distance_to(q) < 0.5: continue
		var t := Transform3D(Basis.looking_at(q - p, Vector3.UP), (p + q) * 0.5); _box(t.origin + Vector3(0, -0.14, 0), Vector3(15, 0.24, 6.0), Color(0.085, 0.085, 0.086), 0.85, t.basis); _box(t.origin + Vector3(0, -0.12, 0), Vector3(25, 0.16, 5.6), Color(0.30, 0.27, 0.24), 0.9, t.basis)
	for l: Dictionary in place.landmarks:
		var f := "res://venue/assets/landmarks/%s.scn" % l.kind; if not ResourceLoader.exists(f): print("not packed: ", l.kind); continue
		var n: Node3D = (load(f) as PackedScene).instantiate(); n.transform = Transform3D(Basis(Vector3.UP, l.yaw), Vector3(l.at[0], l.y, l.at[1])); root.add_child(n); for i: MeshInstance3D in n.get_children(): i.set_instance_shader_parameter("house", fposmod(l.at[0] * 0.013, 5.0))
	var cam := Camera3D.new(); cam.near = 0.2; cam.far = 9000.0; root.add_child(cam); cam.make_current(); await process_frame
	for h: String in (a[4] if a.size() > 4 else "14").split(","):
		rig.set_place("miami"); rig.set_time({"year": 2026, "month": 12, "day": 25}, float(h)); rig.utc = -1.0; rig.set_weather(a[5] if a.size() > 5 else "clear", 0.0); rig.snap()
		for s: String in (SHOTS.keys() if a.size() < 4 or a[3] == "all" else Array(a[3].split(","))):
			var d: Array = SHOTS[s]
			if d[0] is Vector3: cam.fov = d[2]; cam.look_at_from_position(d[0], d[1], Vector3.UP)
			else:
				var i := int(d[0] / 5.0); var p := Vector3(line[i][0], line[i][1], line[i][2]); var b := Vector3(line[i - 3][0], line[i - 3][1], line[i - 3][2]); var f := (p - b).normalized(); cam.fov = 60.0; cam.look_at_from_position(p + Vector3(0, 2.1, 0), p + Vector3(0, 2.1, 0) + (f.rotated(Vector3.UP, deg_to_rad(-d[1])) + Vector3(0, tan(deg_to_rad(d[2])), 0)), Vector3.UP)
			for i in 8:
				for k: Array in [["p992_night", rig.lamp_level], ["p992_time", 40.0 + i * 0.03], ["p992_lit_home", 0.4 if float(h) > 17.0 else 0.05], ["p992_lit_office", 0.32 if float(h) > 17.0 else 0.1], ["p992_lit_shop", 0.8]]: RenderingServer.global_shader_parameter_set(k[0], k[1])
				await process_frame
			await RenderingServer.frame_post_draw; root.get_texture().get_image().save_jpg(out.path_join("%s_%s.jpg" % [s, h.replace(".", "")]), 0.88); print("picture ", s, " ", h, " ev ", snappedf(rig.ev, 0.1))
	quit()
func _box(at: Vector3, size: Vector3, col: Color, rough: float, b := Basis.IDENTITY) -> void:
	var m := BoxMesh.new(); m.size = size; var s := StandardMaterial3D.new(); s.albedo_color = col.linear_to_srgb(); s.roughness = rough; var n := MeshInstance3D.new(); n.mesh = m; n.material_override = s; n.transform = Transform3D(b, at); root.add_child(n)
