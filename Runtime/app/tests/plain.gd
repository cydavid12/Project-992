extends SceneTree
## What the picture does without after dark, in rain, beside water and on the governor's last rung (core/speed_plan.gd), asked of the running app with stand-ins, no picture:
##   godot --headless --path Runtime/app -s tests/plain.gd -- --standins --preset=balanced --time=2026-12-18T21:00 --weather=clear --step=0.0333 --no-label --no-cast --no-venue
var bad := 0; var n := 0
func ok(c: bool, what: String) -> void:
	n += 1; if not c: bad += 1; print("FAIL ", what)
func _init() -> void: _go.call_deferred()
func _go() -> void:
	var main: Node = (load("res://main.tscn") as PackedScene).instantiate(); root.add_child(main); var lab: GDScript = load("res://core/lab.gd")
	var look := func() -> Dictionary: var e: Environment = main.rig.env; return {"ssao": e.ssao_enabled, "ssr": e.ssr_enabled, "normals": main.rig.air.needs_normal_roughness, "bare": main.rig.air.bare, "leaves": snappedf(main.quality.leaves(), 0.01), "steps": e.ssr_max_steps, "strength": snappedf(main.speed.occlusion, 0.01), "overlay": main.rig.overlay.visible}
	var walk := func(s: float) -> void: for i in int(s * 30.0): await process_frame
	await walk.call(1.0); main.ocean.queue_free(); var sea := FakeSea.new(); main.ocean = sea; main.add_child(sea); await walk.call(4.0)
	var q: Dictionary = look.call(); print("night, dry: ", q); ok(not q.ssao and not q.ssr and not q.normals and q.bare and is_equal_approx(q.leaves, 0.75), "a dry night needs no normals: no depth pre-pass on Apple's chips %s" % q)
	sea.near_wet = 40.0; await walk.call(1.0); q = look.call(); ok(q.ssr and q.steps < 40, "beside water the reflections draw out slowly %s" % q); await walk.call(3.0); q = look.call(); print("night, beside water: ", q); ok(q.ssr and q.steps == 48 and q.normals and not q.ssao, "and are there in full %s" % q)
	sea.near_wet = 90.0; await walk.call(4.0); q = look.call(); ok(q.ssr, "they stay until the water is 110 m away %s" % q); sea.near_wet = INF; await walk.call(4.0); q = look.call(); ok(not q.ssr and not q.normals, "and go again %s" % q)
	main.weather_fixed = lab.sky_for("rain"); await walk.call(4.0); q = look.call(); print("night, rain: ", q); ok(q.ssr and q.steps == 48 and q.normals and not q.ssao, "a wet street keeps its reflections %s" % q)
	main._climb(Presets.LOWEST); main.quality.covered = true; await walk.call(0.3); main.quality.covered = false; await walk.call(0.3); q = look.call(); print("night, rain, last rung: ", q); ok(not q.ssr and not q.ssao and not q.normals and not q.overlay, "the last rung takes them %s" % q)
	main._climb(Presets.rung_of(1)); main.quality.covered = true; await walk.call(0.3); main.quality.covered = false; await walk.call(3.5); q = look.call(); ok(q.ssr and q.normals and q.overlay, "and back %s" % q)
	main.weather_fixed = lab.sky_for("clear"); main._set_clock("2026-12-18T10:00"); main.resume_after_gap(); await walk.call(5.0); q = look.call(); print("day, dry: ", q); ok(q.ssao and q.normals and not q.ssr and not q.bare and is_equal_approx(q.leaves, 1.0) and not q.overlay, "by day the ambient occlusion is there %s" % q)
	main.speed.set("no_prepass", true); await walk.call(0.3); q = look.call(); ok(not q.ssao and not q.normals, "the cut by itself still works %s" % q)
	print("P992 plain: %d checks, %d failed" % [n, bad]); quit(1 if bad else 0)
class FakeSea extends Node3D:
	var near_wet := INF; var mat := ShaderMaterial.new()
