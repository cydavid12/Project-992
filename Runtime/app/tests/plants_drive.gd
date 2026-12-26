extends SceneTree
## What the plants of the built city cost the main thread while the set drive passes, frame by frame, without a picture:
##   godot --headless --path Runtime/app -s tests/plants_drive.gd -- <world folder> [from km] [to km] [m/s]
## Processor time of the main thread on Linux (a busy machine changes little), else the clock's. Times are this machine's; what counts is the longest frame beside the usual one, and which work it held.
func _init() -> void:
	var a := OS.get_cmdline_user_args(); await process_frame
	var line: Array = JSON.parse_string(FileAccess.get_file_as_string("res://director/paths/miami.json")).line; var n: Node3D = load("res://nature/nature_world.gd").new(); root.add_child(n)
	if not n.setup(a[0].path_join("nature")): print("no plants in ", a[0]); quit(2); return
	var cam := Camera3D.new(); root.add_child(cam); cam.current = true; cam.fov = 40.0; var s := (float(a[1]) if a.size() > 1 else 0.2) * 1000.0; var to := (float(a[2]) if a.size() > 2 else 2.0) * 1000.0; var v := float(a[3]) if a.size() > 3 else 15.0
	n.set_quality(1.0); var o := Vector3(snappedf(line[0][0], 256.0), 0, snappedf(line[0][2], 256.0)); var all := PackedFloat64Array(); var worst := []; var first := true
	while s < to:
		var i := int(s / 5.0); var p := Vector3(line[i][0], line[i][1], line[i][2]).lerp(Vector3(line[i + 1][0], line[i + 1][1], line[i + 1][2]), fmod(s, 5.0) / 5.0); var q := Vector3(line[i + 3][0], line[i + 3][1], line[i + 3][2])
		cam.look_at_from_position(p - o + Vector3.UP * 1.5, q - o + Vector3.UP * 1.3); var t := _cpu(); var tiles: int = n.field.tiles.size(); var sets: int = n.field.sets.size(); var up: int = n.field.uploads; var cells: int = n.cover.get_child_count()
		n.follow(cam, o, first); var ms := (_cpu() - t) / 1000.0
		if first: print("start %.0f ms, %d tiles, %d sets" % [ms, n.on.size(), n.field.sets.size()]); first = false
		else: all.append(ms); worst.append([ms, "km %.3f tiles %+d sets %+d uploads %d grass cells %+d" % [s / 1000.0, n.field.tiles.size() - tiles, n.field.sets.size() - sets, n.field.uploads - up, n.cover.get_child_count() - cells]])
		s += v / 30.0; await process_frame; OS.delay_usec(4000)
	all.sort(); worst.sort_custom(func(x: Array, y: Array) -> bool: return x[0] > y[0])
	print("plants, %d frames: median %.2f ms, 95 %% %.2f, 99 %% %.2f, longest %.2f" % [all.size(), all[all.size() / 2], all[all.size() * 95 / 100], all[all.size() * 99 / 100], all[-1]])
	for w: Array in worst.slice(0, 12): print("  %.1f ms  %s" % w)
	var f: Object = n.field; var wrong := 0; var kinds := 0      # the far pictures are put together from parts: every plant of every tile once, no other
	f.follow(cam, o, true)
	for k: String in f.sets:
		if not k.ends_with("|card") or not f.sets[k].visible: continue
		var want := {}; var got := {}; var b: PackedFloat32Array = f.sets[k].multimesh.buffer; kinds += 1
		for t: Dictionary in f.tiles.values(): for r: Vector2i in t.cards.get(k.trim_suffix("|card"), []): for i in range(r.x * 16, r.y * 16, 16): want[Vector3(t.rows[i + 3], t.rows[i + 7], t.rows[i + 11])] = t.t
		for i in range(0, b.size(), 16): got[Vector3(b[i + 3], b[i + 7], b[i + 11])] = b[i + 14]; if not f.sets[k].custom_aabb.has_point(Vector3(b[i + 3], b[i + 7], b[i + 11])): wrong += 1
		if got.size() != want.size() or not want.keys().all(func(q: Vector3) -> bool: return got.has(q) and absf(got[q] - want[q]) < .01): wrong += 1
	print("far pictures of %d kinds: %d wrong" % [kinds, wrong])
	n.free(); quit(1 if wrong else 0)

func _cpu() -> int:
	var f := FileAccess.open("/proc/self/schedstat", FileAccess.READ); return int(f.get_line().get_slice(" ", 0)) / 1000 if f else Time.get_ticks_usec()
