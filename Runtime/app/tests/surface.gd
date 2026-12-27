extends SceneTree
## Glass, glare and lit air (Runtime/teamb/surface.md), without a picture:  godot --headless --path Runtime/app -s tests/surface.gd
var n := 0; var bad := 0
func ok(what: String, good: bool, more := "") -> void:
	n += 1; if not good: bad += 1
	print("ok   " if good else "FAIL ", what, "  ", more)
func _init() -> void: _go.call_deferred()
func _text(p: String) -> String: return FileAccess.get_file_as_string(ProjectSettings.globalize_path("res://").path_join("..").simplify_path().path_join(p))
func _go() -> void:
	# every pane of a house keeps its reflection after dark and at eye level
	for f in ["worldgen/godot/shaders/pane", "worldgen/godot/shaders/facade", "places/miami/shaders/shopglass", "places/miami/shaders/wyn_glass", "facades/godot/shaders/window", "facades/godot/shaders/tower_face", "facades/godot/shaders/vitrine"]:
		ok(f.get_file() + ": the engine does not dim its reflection by ambient light", "specular_occlusion_disabled" in _text(f + ".gdshader"))
	for f in ["worldgen/godot/shaders/pane", "worldgen/godot/shaders/facade", "places/miami/shaders/shopglass", "places/miami/shaders/wyn_glass"]:
		ok(f.get_file() + ": near panes are not cut for low rays", not RegEx.create_from_string("[^_\\w]mirror\\(").search(_text(f + ".gdshader")))
	var g := RegEx.create_from_string("GLASS = ([0-9.]+)").search(_text("worldgen/godot/shaders/roomfn.inc")); var f0 := 0.16 * pow(float(g.get_string(1)), 2.0) if g else 0.0
	ok("a pane mirrors 8 to 13 % head on", f0 >= 0.08 and f0 <= 0.13, str(f0))
	# lit air: the shader's closed form against a sum over 4000 steps
	var worst := 0.0; var rn := RandomNumberGenerator.new(); rn.seed = 5
	for i in 40:
		var P := Vector3(rn.randf_range(-20, 20), rn.randf_range(1, 9), rn.randf_range(-60, -4)); var V := (P * Vector3(1, rn.randf_range(-0.3, 0.9), 1) + Vector3(rn.randf_range(-3, 3), 0, 0)).normalized(); var d := rn.randf_range(20.0, 120.0)
		var t0 := P.dot(V); var h2 := maxf(P.length_squared() - t0 * t0, 0.02); var a := 0.0; var b := d; var s := P.y / (V.y if absf(V.y) > 1e-4 else 1e-4)
		if V.y > 0.0: b = minf(b, s)
		else: a = maxf(a, s)
		if b <= a: continue
		var ih := 1.0 / sqrt(h2); var got := (atan((b - t0) * ih) - atan((a - t0) * ih)) * ih; var sum := 0.0
		for k in 4000: var t := a + (b - a) * (k + 0.5) / 4000.0; if V.y * t <= P.y + 1e-3: sum += (b - a) / 4000.0 / maxf(h2 + (t - t0) * (t - t0), 0.02)
		worst = maxf(worst, absf(got / sum - 1.0))
	ok("lit air: closed form = marched light under the head", worst < 0.02, str(snappedf(worst, 0.0001)))
	var glsl := FileAccess.get_file_as_string("res://light/shaders/aerial.glsl")
	ok("shader and script hold the same number of lamps", "const int LAMPS = %d;" % P992AirEffect.LAMPS in glsl)
	ok("the picture's mask stays", "imageLoad(img, px).a" in glsl)
	var rig: Node3D = SkyRig.new(); root.add_child(rig); rig.apply_quality("medium"); var w := {"cloud": 0.2, "rain": 0.0, "fog": 0.0, "humidity": 0.6, "wetness": 0.0}
	var route := PackedFloat64Array(); var at: Array[Transform3D] = []
	for i in 40: route.append_array([0.0, 0.0, -10.0 * i]); at.append(Transform3D(Basis(), Vector3(8 if i % 2 else -8, 9, -12.0 * i)))
	var cam := Camera3D.new(); root.add_child(cam); cam.position = Vector3(0, 2, 6); cam.current = true
	for t: Array in [["2026-03-21T16:00:00", false], ["2026-03-22T02:00:00", true]]:
		for i in 8: rig.update(Time.get_unix_time_from_datetime_string(t[0]), 25.77, -80.13, w, 5.0); rig.travel(Vector3.ZERO, route, PackedFloat64Array([0, 0, 0]), 0.03); if i == 0 and rig.lamps._groups.is_empty(): rig.lamps.add_group("x", at, "led")
		for i in 4: rig.travel(Vector3.ZERO, route, PackedFloat64Array([0, 0, 0]), 0.03); await process_frame
		var many: int = rig.air.lamps.size() / 8
		ok("night: lamps light the air" if t[1] else "day: no lamp in the air", (rig.air.damp > 0.0 and many > 4 and many <= P992AirEffect.LAMPS) if t[1] else (rig.air.damp == 0.0 and many == 0), "%d lamps, %.4f a metre" % [many, rig.air.damp])
	rig.lit_air = false; rig.travel(Vector3.ZERO, route, PackedFloat64Array([0, 0, 0]), 0.03); ok("switched off: nothing", rig.air.damp == 0.0 and rig.air.shafts == 0.0)
	ok("glare: ordinary light no more than before (5 % at night), a lamp at the lens's cut three times as much", rig.env.glow_intensity * P992Presets.BLOOM < 0.05 and rig.env.glow_intensity * 12.0 > 1.5, str(rig.env.glow_intensity))
	print("P992 surface: ", n, " checks, ", bad, " failed"); quit(1 if bad else 0)
