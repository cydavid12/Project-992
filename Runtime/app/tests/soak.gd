extends SceneTree
## A night of driving in a few minutes: the whole app without a picture, its clock running with the frames. It looks for everything that grows.
##   godot --headless --path Runtime/app -s tests/soak.gd -- --world=nocturne [--soak=10 hours] [--time=2026-10-31T20:00:00] [--limit=540 real seconds]
## Every hour of the drive something disturbs it, in turn: sleep of 40 minutes, a moved origin, pause and go on, another quality, summer time ends, a slow stretch.
## Counted twice an hour: nodes, orphans, objects, memory, and the size of every array and dictionary that any script in the tree can reach.
const STEP := 0.3      # the most the director does in one frame
var main: Node3D; var bad := 0; var n := 0; var rows: Array = []; var sizes: Array = []; var errors := 0
func ok(c: bool, what: String) -> void:
	n += 1
	if not c: bad += 1; print("FAIL ", what)

func _init() -> void: _run.call_deferred()

func _run() -> void:
	main = (load("res://main.tscn") as PackedScene).instantiate(); root.add_child(main); main.set_process(false)
	var hours: float = main.opt.num("soak", 10.0); var limit: float = main.opt.num("limit", 540.0); var began := Time.get_ticks_msec(); var real := main.director.get("core") != null
	main.elapsed = 0.0; main.clock_frozen = main.civil_unix()
	var start: float = main.clock_frozen; var t := 0.0; var next_count := 1800.0; var next_shock := 3600.0; var shock := 0; var frame := 0; var last := Vector3.ZERO; var had := false; var jumps := 0; var wild := 0; var worst := 0.0; var dates := {}
	while t < hours * 3600.0 and Time.get_ticks_msec() - began < limit * 1000.0:
		var a := Time.get_ticks_usec(); main._frame(STEP, false); worst = maxf(worst, (Time.get_ticks_usec() - a) / 1000.0); t += STEP; frame += 1
		var e: Dictionary = main.director.ego(); var p := Vector3(e.x, e.y, e.z)
		if not (p.is_finite() and is_finite(float(e.speed)) and is_finite(float(e.yaw))): wild += 1; break
		if had and p.distance_to(last) > 4.0 + 1.5 * STEP * float(e.speed) + 6.0 * STEP: jumps += 1; print("jump %.1f m at %.0f s" % [p.distance_to(last), t])
		last = p; had = true; dates[Time.get_date_string_from_unix_time(int(main.civil_unix()))] = true
		if frame % 4 == 0: await process_frame
		if t >= next_shock:
			next_shock += 3600.0; had = false
			match shock % 6:
				0: main.clock_frozen += 2400.0; main.resume_after_gap()
				1: main._rebase(e, true)
				2: main.set_running(false); main.set_process(false); await process_frame; main.set_running(true); main.set_process(false)
				3: main.set_quality("high" if main.preset_name != "high" else "balanced")
				4: main.clock_frozen -= 3600.0; main.resume_after_gap()
				5: for i in 600: main._frame(0.0 if i % 2 else 0.1, false); main.clock_frozen += 0.05
			shock += 1
		if t >= next_count: next_count += 1800.0; await process_frame; await process_frame; _count(t)
	var real_s := (Time.get_ticks_msec() - began) / 1000.0
	print("P992 soak: %s, %s director, %.2f h driven in %.0f s (%d frames, worst %.0f ms), %d disturbances, dates %s" % [main.slug, "real" if real else "STAND-IN", t / 3600.0, real_s, frame, worst, shock, ", ".join(dates.keys())])
	print("  traffic now %d, spare %d, resumes %d" % [main._traffic.size(), main._spare.values().reduce(func(s: int, q: Array) -> int: return s + q.size(), 0), main.resumes])
	ok(t >= hours * 3600.0 - 1.0, "the whole %.1f h were driven (%.2f h in the time allowed)" % [hours, t / 3600.0])
	ok(wild == 0, "the car's place and speed are numbers all night"); ok(jumps == 0, "the car never jumps between two frames (%d)" % jumps)
	_judge(); print("P992 soak: %d checks, %d failed" % [n, bad]); main.free(); quit(1 if bad else 0)

func _count(t: float) -> void:
	var r := {"h": t / 3600.0, "nodes": Performance.get_monitor(Performance.OBJECT_NODE_COUNT), "orphans": Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT), "objects": Performance.get_monitor(Performance.OBJECT_COUNT),
		"resources": Performance.get_monitor(Performance.OBJECT_RESOURCE_COUNT), "mb": Performance.get_monitor(Performance.MEMORY_STATIC) / 1048576.0}
	var s := {}; var met := {}; _walk(root, "", s, met, 0); r.held = 0
	for k: String in s: r.held += s[k]
	rows.append(r); sizes.append(s); print("  %5.1f h  nodes %d  orphans %d  objects %d  resources %d  %.1f MB  entries held %d" % [r.h, r.nodes, r.orphans, r.objects, r.resources, r.mb, r.held])

## Every script variable below a node, and in the plain objects they hold: how many entries under which name.
func _walk(o: Object, at: String, s: Dictionary, met: Dictionary, deep: int) -> void:
	if o == null or o == self or met.has(o.get_instance_id()) or deep > 40: return
	met[o.get_instance_id()] = true; var code := o.get_script() as Script
	if code:
		var name := code.resource_path.get_file(); if name == "": name = at
		for q: Dictionary in o.get_property_list():
			if q.usage & PROPERTY_USAGE_SCRIPT_VARIABLE: _look(o.get(q.name), name + ":" + str(q.name), s, met, deep + 1)
	if o is Node: for c: Node in o.get_children(true): _walk(c, at, s, met, deep + 1)

func _look(v: Variant, at: String, s: Dictionary, met: Dictionary, deep: int) -> void:
	if deep > 40: return
	if v is Object:
		if is_instance_valid(v) and (v as Object).get_script(): _walk(v, at, s, met, deep)
	elif v is Dictionary:
		s[at] = int(s.get(at, 0)) + v.size()
		if v.size() < 5000: for q: Variant in v.values(): if q is Object or q is Array or q is Dictionary: _look(q, at + "[]", s, met, deep + 1)
	elif v is Array:
		s[at] = int(s.get(at, 0)) + v.size()
		if v.size() < 5000: for q: Variant in v: if q is Object or q is Array or q is Dictionary: _look(q, at + "[]", s, met, deep + 1)
	elif typeof(v) >= TYPE_PACKED_BYTE_ARRAY: s[at] = int(s.get(at, 0)) + v.size()

## Growing = the last third holds clearly more than the first third did after its first hour, and still more than the middle.
static func grows(a: Array, share: float, least: float) -> bool:
	if a.size() < 6: return false
	var m := a.size() / 3; var x := a.slice(0, m); var y := a.slice(m, a.size() - m); var z := a.slice(a.size() - m)
	return z.max() > x.max() + maxf(x.max() * share, least) and z.max() > y.max() and z.min() > x.min()

func _judge() -> void:
	ok(rows.size() >= 6, "at least six counts (%d)" % rows.size())
	var late := rows.slice(1)
	for k: Array in [["nodes", 0.05, 40.0], ["orphans", 0.0, 4.0], ["objects", 0.05, 200.0], ["resources", 0.05, 60.0], ["mb", 0.05, 6.0], ["held", 0.05, 500.0]]:
		var a := late.map(func(r: Dictionary) -> float: return float(r[k[0]])); ok(not grows(a, k[1], k[2]), "%s grow over the night: %s" % [k[0], a])
	var names := {}
	for s: Dictionary in sizes: names.merge(s)
	for k: String in names:
		var a := sizes.slice(1).map(func(s: Dictionary) -> float: return float(s.get(k, 0)))
		if grows(a, 0.25, 24.0): print("  larger at the end: %s %s" % [k, a.map(func(x: float) -> int: return int(x))])
		if grows(a, 1.0, 300.0): ok(false, "%s grows: %s" % [k, a])
