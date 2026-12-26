extends SceneTree
## Two parts: a dressed city tile entering (what each of its steps costs, and the shades under street objects a frame), then the plain drive:
## Where main-thread time goes while streaming: worst and mean milliseconds of each streamer step over 6000 frames. Run it alone.
func _init() -> void:
	await process_frame      # before this nothing is in the tree
	_city_tile(); _drive()
class NoLamps extends Node:
	var caster_mask := 0; var _pool := []
class StubRig extends Node3D:
	var lamps := NoLamps.new()

class StubMain extends Node3D:
	var tiles := Streamer.new(); var origin := PackedFloat64Array([0.0, 0.0, 0.0]); var cam := Camera3D.new(); var rig: Node3D; var resumes := 0
## As worldgen packs one: 24 single meshes, 50 kinds of facade parts, 60 kinds of street furniture, 24 of each.
static func dressed() -> Node3D:
	var root := Node3D.new(); var fx := Node3D.new(); fx.name = "fx_1"; root.add_child(fx); var box := BoxMesh.new(); box.size = Vector3(0.5, 1.0, 0.5); var a := box.get_mesh_arrays(); var rng := RandomNumberGenerator.new(); rng.seed = 1
	for i in 134:
		var mesh := ArrayMesh.new(); mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a); mesh.surface_set_material(0, ShaderMaterial.new())
		if i < 24: var m := MeshInstance3D.new(); m.name = "part_%d" % i; m.mesh = mesh; root.add_child(m); continue
		var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.mesh = mesh; mm.instance_count = 24
		var rows := PackedFloat32Array(); for k in 24: rows.append_array([1, 0, 0, rng.randf() * 256.0, 0, 1, 0, 0.0, 0, 0, 1, rng.randf() * 256.0])      # as from a file; without a graphics chip single transforms are not kept
		mm.buffer = rows
		var n := MultiMeshInstance3D.new(); n.multimesh = mm; n.name = ("f_%d" if i < 74 else "st_lamp_cobra_%d" if i < 80 else "st_signal_%d" if i < 84 else "st_bench_%d") % i; (fx if i < 74 else root).add_child(n)
	return root
func _city_tile() -> void:
	var made := dressed(); for c in made.find_children("*", "", true, false): c.owner = made
	var pack := PackedScene.new(); pack.pack(made); made.free(); var S: GDScript = load("res://core/shadow_plan.gd"); var worst := {}
	var note := func(k: String, a: int) -> void: worst.get_or_add(k, []).append((Time.get_ticks_usec() - a) / 1000.0)
	var plan: Node = S.new(); var m := StubMain.new(); plan.main = m; m.rig = StubRig.new()
	for round_ in 16:
		var a := Time.get_ticks_usec(); var n: Node3D = pack.instantiate(); note.call("0 build the nodes", a)
		a = Time.get_ticks_usec(); StreetLights.announce(n); StreetSignals.announce(n); m.tiles._keep_shaders(n); note.call("1 lamps, signals, shaders", a)
		n.position = Vector3((round_ % 4 - 2) * 256.0, 0.0, (round_ / 4 - 2) * 256.0); a = Time.get_ticks_usec(); root.add_child(n); note.call("2 into the scene", a)
		a = Time.get_ticks_usec(); plan._tile(n); note.call("3 shadow plan", a)
	root.add_child(m.cam); m.cam.position = Vector3(10.0, 2.0, 10.0)
	while not (plan._soon().is_empty() and plan._read.is_empty()): var a := Time.get_ticks_usec(); plan._read_feet(plan.FEET_A_FRAME); note.call("shades, reading new tiles", a)
	plan._pad = load("res://light/contact.gd").new()
	for i in 50: plan._pad.open(); var a := Time.get_ticks_usec(); plan._feet_now(); note.call("shades, every fourth frame", a)
	var now: int = plan._pad.count()
	for i in 10:      # as it was until 25 December, every frame: every instance of every tile asked how far it is
		plan._pad.open(); var a := Time.get_ticks_usec()
		for f: Dictionary in plan._feet: for n: Node in f.root.find_children("*", "MultiMeshInstance3D", true, false):
			for k in n.multimesh.instance_count: plan._put_foot(n.global_transform * Rows.at(n.multimesh.buffer, k * 12), n.multimesh.mesh.get_aabb(), m.cam.global_position, m.rig.lamps, n)
		note.call("(all instances, as before)", a)
	print("%d tiles, %d shades near the camera, %d when every instance is asked" % [plan._feet.size(), now, plan._pad.count()])
	var must := 0
	for f: Dictionary in plan._feet: for n: Node in f.root.find_children("*", "GeometryInstance3D", true, false):
		var mm: MultiMesh = n.multimesh if n is MultiMeshInstance3D else null; var mesh: Mesh = mm.mesh if mm else n.mesh; if not plan._foot_ok(n, mesh): continue
		for k in mm.instance_count if mm else 1: var q: Vector3 = (n.global_transform * Rows.at(mm.buffer, k * 12) if mm else n.global_transform) * mesh.get_aabb().get_center() - m.cam.global_position; must += int(Vector2(q.x, q.z).length() <= plan.REACH)
	print("found %d of the %d that belong there" % [now, must])
	for k: String in worst: var v: Array = worst[k]; v.sort(); print("%-28s median %.2f ms  worst %.2f ms" % [k, v[v.size() / 2], v[-1]])
	for f: Dictionary in plan._feet: f.root.free()
	plan._pad.free(); plan.free(); m.rig.lamps.free(); m.rig.free(); m.tiles.free(); m.cam.free(); m.free()
func _drive() -> void:
	var t := Streamer.new(); root.add_child(t); t.radius = 1900.0; t.start(StandinWorld.new()); var d: Node = load("res://standin/director.gd").new(); d.setup({"seed": 0})
	var s := {"director": [0.0, 0.0], "route": [0.0, 0.0], "plan": [0.0, 0.0], "collect": [0.0, 0.0], "rebase": [0.0, 0.0]}
	var clock := func(k: String, f: Callable) -> void:
		var a := Time.get_ticks_usec(); f.call(); var ms := (Time.get_ticks_usec() - a) / 1000.0; s[k][0] = maxf(s[k][0], ms); s[k][1] += ms / 6000.0
	t.update(d.ego().x, 0.0, d.route_ahead(1200.0, 96.0), true)
	for i in 6000:
		clock.call("director", func() -> void: d.step(1.0 / 30.0, {}))
		var e: Dictionary = d.ego(); var r := [null]
		clock.call("route", func() -> void: r[0] = d.route_ahead(1200.0, 96.0))
		if i % 6 == 0: clock.call("plan", func() -> void: t._plan(e.x, e.z, r[0]))
		clock.call("collect", func() -> void: t._collect(1))
		if i % 2000 == 1999: clock.call("rebase", func() -> void: t.rebase(PackedFloat64Array([0.0, 0.0, snappedf(e.z, 256.0)])))
		OS.delay_usec(200)
	for k: String in s: print("%-9s worst %.2f ms  mean %.3f ms" % [k, s[k][0], s[k][1]])
	while not t.jobs.is_empty(): t._collect(8); OS.delay_msec(1)
	d.free(); t.free(); quit()
