extends SceneTree
## Pictures of the packed world near one front, with the app's sky, light and exposure (settled, so night is exposed as night).
##   xvfb-run godot --path Runtime/app --script <abs>/shot.gd -- <world dir> <out prefix> <shots.json>     (shots as for worldgen's view.gd; "reach": metres of tiles to load)
func _init() -> void: _run.call_deferred()
func _run() -> void:
	var a := OS.get_cmdline_user_args(); var dir := a[0]
	var info: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(dir.path_join("world.json")))
	var shots: Array = JSON.parse_string(FileAccess.get_file_as_string(a[2]))
	var world := Node3D.new(); root.add_child(world); var tiles := {}
	var rig := SkyRig.new(); root.add_child(rig); var cam := Camera3D.new(); root.add_child(cam); cam.current = true; cam.near = 0.15; cam.far = 14000.0; cam.keep_aspect = Camera3D.KEEP_WIDTH
	var review: bool = shots[0].get("frames", 4) >= 48      # review picture: preset ultra, scale 1, temporal history (contract: "No pixels, ever")
	Presets.apply("ultra" if review else "high", root, rig, Streamer.new(), "taa")
	root.scaling_3d_mode = Viewport.SCALING_3D_MODE_BILINEAR; root.scaling_3d_scale = 1.0; root.use_taa = review; root.msaa_3d = Viewport.MSAA_4X if review else Viewport.MSAA_2X
	var signs: Node = load("res://neon/neon_city.gd").new() if ResourceLoader.exists("res://neon/neon_city.gd") else null      # light of the signs on road, pavement and cars
	if signs:
		root.add_child(signs)
		if signs.open(dir) == 0: signs.queue_free(); signs = null
	rig.env.sdfgi_enabled = false; rig.env.volumetric_fog_enabled = false; Engine.max_fps = 0
	for s: Dictionary in shots:
		var e: Array = s.eye; var eye := Vector3(e[0], e[2], -e[1]); var t: Array = s.at; var ts := float(info.tile_size)
		for k: Dictionary in info.tiles:
			var c := Vector2i(int(k.x), int(k.y)); var x := c.x * ts; var z := c.y * ts
			var d := Vector2(maxf(maxf(x - eye.x, eye.x - x - ts), 0.0), maxf(maxf(z - eye.z, eye.z - z - ts), 0.0)).length(); var f := ""
			for l: Dictionary in k.lods:
				if d <= float(l.max_distance) and d <= float(s.get("reach", 700.0)): f = l.file; break
			if tiles.has(c) and tiles[c][0] != f: tiles[c][1].queue_free(); tiles.erase(c)
			if f != "" and not tiles.has(c):
				var n: Node3D = (ResourceLoader.load(dir.path_join(f), "", ResourceLoader.CACHE_MODE_REUSE) as PackedScene).instantiate(); n.position = Vector3(x, 0, z); world.add_child(n); tiles[c] = [f, n]
		cam.fov = s.get("fov", 54.0); cam.look_at_from_position(eye, Vector3(t[0], t[2], -t[1]))
		if s.has("trains") or s.has("arm"): _trains(s, world, eye, rig, Vector3(t[0], t[2], -t[1]))
		var utc := Time.get_unix_time_from_datetime_string(s.get("time", "2026-06-21T18:00") + ":00") - float(info.utc_offset_hours) * 3600.0
		var w: Dictionary = s.get("weather", {"cloud": 0.3})
		for i in 10: rig.update(utc, info.lat, info.lon, w, 6.0)      # let the exposure settle without drawing
		for i in int(s.get("frames", 4)):
			rig.update(utc, info.lat, info.lon, w, 0.03)
			if signs: signs.follow(eye, -cam.global_basis.z, PackedFloat64Array([0.0, 0.0, 0.0]), rig.night, 0.03)
			await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png(a[1] + s.name + ".png")
		print(s.name, " tiles ", tiles.size(), " triangles ", RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME), " ev ", snappedf(rig.ev, 0.1))
	quit()

## Trains and level crossings for a picture. "trains": [[built line, metre], ..] or [["coast", track, metre], ..]; "arm": 0 to 1, lamps blink.
class Core: var rail: RefCounted
var _cast: Node3D
func _trains(s: Dictionary, world: Node3D, eye: Vector3, rig: SkyRig, to: Vector3) -> void:
	var A: RefCounted = load("res://director/ambient.gd").new(); A.rails = A._built("miami"); var R: RefCounted = load("res://director/rail.gd").new(); var list := []; var core := Core.new(); core.rail = R
	if not _cast: _cast = load("res://cast/trains.gd").new(); world.add_child(_cast)
	var d: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://director/paths/miami.rails.json"))
	for r: Dictionary in d.tracks:
		if r.usage != "main": continue
		var p := PackedVector2Array(); var q := PackedFloat32Array(); var x := 0.0
		for v: Array in r.xz: x += 0.0 if p.is_empty() else p[-1].distance_to(Vector2(v[0], v[1])); p.append(Vector2(v[0], v[1])); q.append(x)
		R.tracks.append({"p": p, "s": q, "y": PackedFloat32Array(r.y), "len": x})
	R.masts = d.masts; for i in 6: R.gates.append({"arm": float(s.get("arm", 0.0)), "lit": s.has("arm")})
	for q: Array in s.get("trains", []):
		if q[0] is String: R.train = {"k": int(q[1]), "s": float(q[2]), "dir": 1, "v": 0.0, "kind": "coaches", "cars": 4, "seed": 1, "id": 600001, "length": 140.0}; list.append_array(R.shown_train(1.0)); continue
		var l: Dictionary = A.rails[int(q[0])]; var c: Array = A.CAR[l.kind]; var cars := []
		for i: int in c[2]: var m: float = q[1] - i * c[0]; var a: Vector3 = A.rail_at(l, m + c[1] * 0.5); var b: Vector3 = A.rail_at(l, m - c[1] * 0.5); cars.append([(a + b) * 0.5, (a - b).normalized()])
		list.append({"what": "train", "kind": l.kind, "id": 4, "cars": cars})
	var f := (to - eye).normalized(); _cast.step(0.1, {"x": eye.x, "z": eye.z, "fwd": Vector2(f.x, f.z), "origin": Vector3.ZERO, "night": 1.0 if int(String(s.get("time", "T12")).get_slice("T", 1)) in [19, 20, 21, 22, 23, 0, 1, 2, 3, 4, 5] else 0.0, "core": core}, list)
