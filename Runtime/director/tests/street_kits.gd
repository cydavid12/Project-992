extends SceneTree
## Every thing of props.gd: builds, faces outward, triangle count; with --dump=<dir> writes the raw arrays for a look without a renderer.
## godot --headless --path Runtime/app -s <repo>/Runtime/director/tests/street_kits.gd
func _init() -> void:
	var bad := 0; var all := 0; var dump := ""
	for a in OS.get_cmdline_user_args(): if a.begins_with("--dump="): dump = a.get_slice("=", 1)
	for n: String in CastProps.ALL:
		var t0 := Time.get_ticks_usec(); var k := CastProps.build(n); var ms := (Time.get_ticks_usec() - t0) / 1000.0; var tris := k.triangles(); all += tris; var wrong := 0
		for i in range(0, k._i.size(), 3):                              # the face turned as its points say
			var a := k._p[k._i[i]]; var b := k._p[k._i[i + 1]]; var c := k._p[k._i[i + 2]]; var g := (c - a).cross(b - a)
			if g.length() > 1e-10 and g.normalized().dot((k._n[k._i[i]] + k._n[k._i[i + 1]] + k._n[k._i[i + 2]]).normalized()) < -0.05: wrong += 1
		var ok := tris > 0 and tris < 26000 and wrong < tris * 0.01
		if not ok: bad += 1
		print("KIT %-10s %6d triangles %5.1f ms  wrong %d%s" % [n, tris, ms, wrong, "" if ok else "  FAIL"])
		if dump != "":
			var f := FileAccess.open(dump.path_join(n + ".bin"), FileAccess.WRITE); f.store_32(k._p.size()); f.store_32(k._i.size()); f.store_buffer(k._p.to_byte_array()); f.store_buffer(k._n.to_byte_array()); f.store_buffer(k._c.to_byte_array()); f.store_buffer(k._w.to_byte_array()); f.store_buffer(k._i.to_byte_array())
	print("street_kits.gd: %d things, %d triangles, %d failed" % [CastProps.ALL.size(), all, bad]); quit(1 if bad else 0)
