extends SceneTree
## StreetThin on known shapes: godot --headless --path Runtime/streets/godot -s test_thin.gd [-- folder with furniture .glb]
var bad := 0
func ok(what: String, yes: bool) -> void:
	if not yes: bad += 1
	print("ok   " if yes else "FAIL ", what)
func _w(m: Mesh) -> Array:      # per vertex: [direction, half]
	var a := m.surface_get_arrays(0); if StreetThinRef.fit(a) == 0: return []
	var b: PackedByteArray = a[Mesh.ARRAY_CUSTOM0]; var o := []; for i in b.size() / 8: o.append([Vector3(b.decode_half(i * 8), b.decode_half(i * 8 + 2), b.decode_half(i * 8 + 4)), b.decode_half(i * 8 + 6)])
	return o
const StreetThinRef := preload("res://streets/thin.gd")
func _init() -> void:
	var c := CylinderMesh.new(); c.top_radius = .05; c.bottom_radius = .05; c.height = 8.; c.radial_segments = 12
	var o := _w(c); ok("post: every vertex on the side knows a half width of 5 cm", o.size() > 0 and o.any(func(q: Array) -> bool: return q[1] > .04) and o.all(func(q: Array) -> bool: return q[1] == 0. or absf(q[1] - .05) < .004))
	ok("post: moves sideways, never along its axis", o.all(func(q: Array) -> bool: return absf(q[0].y) < .02))
	var x := BoxMesh.new(); x.size = Vector3(.04, 3., .04); o = _w(x); ok("square bar: corners move along the diagonal, so no gap opens between two sides", o.all(func(q: Array) -> bool: return absf(absf(q[0].x) - 1.) < .02 and absf(absf(q[0].z) - 1.) < .02 and absf(q[1] - .02) < .002))
	x.size = Vector3(1., 1., 1.); ok("a box of one metre is not thin", _w(x).is_empty())
	var p := PlaneMesh.new(); ok("a sheet without a back never moves", _w(p).is_empty())
	x.size = Vector3(.01, 1., 1.); o = _w(x); ok("a plate grows only in thickness", o.all(func(q: Array) -> bool: return absf(q[0].y) < .02 and absf(q[0].z) < .02))
	var dir: String = OS.get_cmdline_user_args()[0] if OS.get_cmdline_user_args().size() else ""; var n := 0; var thin := 0; var t0 := Time.get_ticks_msec(); var wild := 0
	for f in DirAccess.get_files_at(dir) if dir else PackedStringArray():
		var d := GLTFDocument.new(); var st := GLTFState.new(); if not f.ends_with(".glb") or d.append_from_file(dir.path_join(f), st) != OK: continue
		var r := d.generate_scene(st); for k in r.get_children(): var w := _w(k.mesh); n += k.mesh.surface_get_array_len(0); thin += w.filter(func(q: Array) -> bool: return q[1] > 0.).size(); wild += w.filter(func(q: Array) -> bool: return not q[0].is_finite() or q[0].length() > 3. or q[1] > .131).size()
		r.free()
	if n: print("%d vertices of furniture, %d of them thin, %d ms" % [n, thin, Time.get_ticks_msec() - t0]); ok("furniture: no wild value", wild == 0)
	print("failed: ", bad); quit(bad)
