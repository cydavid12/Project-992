extends SceneTree
## No program of the graphics chip that a picture must wait for may be made after the start (core/warm.gd, core/programs.gd). The REAL app with the real renderer on the processor, small, through all districts:
##   Tools/draw --limit=3000 --path Runtime/app --resolution 320x208 -s tests/freeze.gd -- --world=miami --step=0.0333 --no-label --preset=balanced [--stops=20] [--radius=130]
## Stops of the set drive one after the other, each at another hour and weather; then every rung of the quality ladder, every switch of core/speed_plan.gd. Counted by the engine itself: MESH + SURFACE + DRAW + CANVAS.
## --small: only streamer, warm.gd, sun, probe, effects and every kind of car, no rig, plants, people or sea: 2 to 3 GB instead of 9 on a machine without a graphics chip.
## SPECIALIZATION is told but no fault: those are built beside the drive while the general program (Godot's ubershader) draws. Exit 1 when anything was made late.
const KINDS := {"mesh": RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_MESH, "surface": RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_SURFACE, "draw": RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_DRAW, "canvas": RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_CANVAS, "special": RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_SPECIALIZATION}
const HOURS := [["2026-06-20T12:30", "clear"], ["2026-12-23T17:20", "clear"], ["2026-12-31T23:00", "clear"], ["2026-09-16T15:00", "storm"], ["2026-10-30T21:00", "rain"]]
var main: Node; var was := {}; var bad := 0; var special := 0; var looks := 0; var radius := 130.0
## Only the nearest tiles: the whole view would need 10 GB here.
class Small extends Streamer:
	var most := 130.0; var skip := Callable()
	func _enter_step() -> void:      # --small: plants and lamps in the tiles belong to parts that are left out
		if skip.is_valid() and _entry.stage == 0: for g: Node in _entry.node.find_children("*", "GeometryInstance3D", true, false): if skip.call(g): g.free()
		super._enter_step()
	func _need(x: float, z: float, _ahead: PackedFloat64Array) -> Dictionary:
		radius = minf(radius, most); return super._need(x, z, PackedFloat64Array())
class Speed:
	const FIRST := 12
	var thin_sun := true
	var _n := 99
## --which: one real thing after the other, to name what still asks for programs.
func which(m: Stage, other: Callable) -> void:
	var P: Object = m.warm.programs; var src: WorldSource = m.tiles.source; var all := {}
	for s: float in [300.0]:
		var at: Array = m.line[int(s / 5.0)]
		for t: Vector2i in src.wanted(at[0], at[2], radius): for l in src.lods(t).size(): var n: Node = (load(src._path(t, l)) as PackedScene).instantiate(); P.of_tree(n, all); n.free()
	for lib: Dictionary in TrafficCar._lib.values(): for q: Variant in (lib.mesh as Dictionary).values() + [lib.shade]: if q is Mesh: var g := MeshInstance3D.new(); g.mesh = q; P.of(g, all); g.free()
	was = made()
	for k: String in all:
		if not other.call(all[k][0][0]): continue
		var g := MeshInstance3D.new(); g.mesh = all[k][1]; g.material_override = all[k][2]; m.add_child(g); await frames(2); look(k.left(100)); g.queue_free()
class Stage extends Node3D:
	var slug := "miami"; var tiles: Streamer; var preset := {"shadow": 1024}; var speed := Speed.new(); var warm: Node; var line: Array
	func _ready() -> void:
		var e := Environment.new(); e.ssao_enabled = true; e.ssr_enabled = true; e.background_mode = Environment.BG_COLOR; var w := WorldEnvironment.new(); w.environment = e; add_child(w); var c := Camera3D.new(); c.name = "Eye"; add_child(c); c.current = true; c.far = 400.0; c.cull_mask = 0      # nothing is painted (memory): the engine asks for the programs of a thing when it enters the scene, seen or not
		for sun: Light3D in [DirectionalLight3D.new(), SpotLight3D.new()]: sun.shadow_enabled = true; sun.rotation.x = -0.9; sun.position.y = 12.0; add_child(sun); if sun is SpotLight3D: sun.spot_range = 60.0
		var p := ReflectionProbe.new(); p.name = "Probe"; p.size = Vector3.ONE * 80.0; add_child(p); add_child(tiles)
		line = JSON.parse_string(FileAccess.get_file_as_string("res://director/paths/miami.json")).line; go(300.0); tiles.start(WorldSource.find(slug)); warm = load("res://core/warm.gd").new(); warm.main = self; warm.name = "Warm"; add_child(warm)
	func go(m: float) -> void:
		var i := int(m / 5.0); var a := Vector3(line[i][0], line[i][1], line[i][2]); var b := Vector3(line[i + 4][0], line[i + 4][1], line[i + 4][2]); tiles.origin = PackedFloat64Array([a.x, 0.0, a.z]); tiles.rebase(tiles.origin)
		var o := Vector3(a.x, 0, a.z); $Eye.look_at_from_position(a - o + Vector3.UP * 3.0, b - o + Vector3.UP * 2.0); $Probe.position = a - o + Vector3.UP * 5.0; if tiles.source: tiles.update(a.x, a.z, PackedFloat64Array(), true)
func small() -> void:
	RenderingServer.directional_shadow_atlas_set_size(1024, true); root.scaling_3d_mode = Viewport.SCALING_3D_MODE_FSR2; root.scaling_3d_scale = 0.67; var t := Time.get_ticks_msec(); var m := Stage.new(); main = m; m.tiles = Small.new(); m.tiles.most = radius; root.add_child(m); var warm := m.warm
	for f in ResourceLoader.list_directory("res://vehicle/assets/traffic"): if f.ends_with(".glb"): TrafficCar.prepare(f.get_basename())      # as main.gd does
	while warm._place == "": await process_frame
	var other := func(p: String) -> bool: return ["/cast/", "/nature/", "/venue/", "/light/", "/skyline/", "/ocean/", "res://shaders/"].all(func(d: String) -> bool: return not d in p)      # memory: only what this stage shows
	m.tiles.skip = func(g: Node) -> bool:
		if g is MeshInstance3D and g.mesh == null: return false
		var mesh: Mesh = g.mesh if g is MeshInstance3D else g.multimesh.mesh if g is MultiMeshInstance3D and g.multimesh else null
		if mesh == null: return false
		for i in mesh.get_surface_count(): var a: Material = g.material_override if g.material_override else mesh.surface_get_material(i); if a is ShaderMaterial and a.shader and not other.call(a.shader.resource_path): return true
		return false
	warm._files.assign(warm._files.filter(other)); if warm.get("_todo") != null: warm._todo.assign(warm._todo.filter(func(q: Array) -> bool: return other.call(q[0])))
	if warm.get("done") == null: while Time.get_ticks_msec() - t < 20000 or not warm._files.is_empty() or not warm._asked.is_empty(): await frames(1)
	else: while not warm.done: await frames(1)
	await frames(5); was = made(); print("start: %d s, %s" % [(Time.get_ticks_msec() - t) / 1000, was]); var stops := int(Options.new().num("stops", 20)); var way := m.line.size() * 5.0 - 100.0
	if Options.new().has("which"): await which(m, other)
	for i in stops: m.go(300.0 + (way - 300.0) * i / stops); await frames(3); look("km %.1f" % ((300.0 + (way - 300.0) * i / stops) / 1000.0))
	var k := 0
	for f in ResourceLoader.list_directory("res://vehicle/assets/traffic"):
		if not f.ends_with(".glb"): continue
		TrafficCar.prepare(f.get_basename()); var lib: Dictionary = TrafficCar._lib[f.get_basename()]; k += 1
		for q: Mesh in (lib.mesh as Dictionary).values() + [lib.shade]: var n := MeshInstance3D.new(); n.mesh = q; m.add_child(n); n.position = Vector3(0, 0, -5); await frames(1); n.queue_free()
		if k % 8 == 0: look("%d kinds of cars" % k)
	look("cars, all")
func _init() -> void: _go.call_deferred()
func made() -> Dictionary:
	var o := {}
	for k: String in KINDS: o[k] = RenderingServer.get_rendering_info(KINDS[k])
	return o
func look(where: String) -> void:
	var now := made(); var d := {}; for k: String in KINDS: if now[k] != was[k]: d[k] = now[k] - was[k]
	looks += 1; was = now; special += int(d.get("special", 0)); d.erase("special"); var n := 0; for k: String in d: n += d[k]
	bad += n; print("%s %-40s %s" % ["ok   " if n == 0 else "LATE ", where, d if n else ""])
	if n and main.get("warm") and main.warm.get("programs"): for k: String in main.warm.programs.of_tree(main): if not main.warm._known.has(k): print("      not in the list: ", k.left(140))
func frames(n: int) -> void:
	for i in n: await RenderingServer.frame_post_draw; await process_frame
func _go() -> void:
	var o := Options.new(); radius = o.num("radius", 130.0)
	if o.has("small"): await small(); print("P992 freeze: %d programs made late, %d special ones beside the drive" % [bad, special]); quit(2 if looks < 6 else 1 if bad else 0); return
	main = (load("res://main.tscn") as PackedScene).instantiate(); main.tiles.free(); main.tiles = Small.new(); main.tiles.most = radius; root.add_child(main); main.hitches.set_process(false); var t := Time.get_ticks_msec()
	var warm: Node = main.find_child("Warm", false, false)
	if warm == null: warm = load("res://core/warm.gd").new(); warm.main = main; main.add_child(warm)
	if warm.get("done") == null: while Time.get_ticks_msec() - t < 20000 or not warm._files.is_empty() or not warm._asked.is_empty(): await frames(1)
	else: while not warm.done: await frames(1)
	await frames(5); was = made(); print("start: %d s, %s" % [(Time.get_ticks_msec() - t) / 1000, was]); var way := SetPath.of(main.director.core); var stops := int(o.num("stops", 20)); var lab: GDScript = load("res://core/lab.gd")
	for i in stops:
		var h: Array = HOURS[i % HOURS.size()]; var km: float = (0.3 + i * way.length / 1000.0 / stops); main._set_clock(h[0]); main.weather_fixed = lab.sky_for(h[1]); main._start_on(way.at_km(km)); main.resume_after_gap()
		await frames(int(o.num("frames", 20))); look("km %.1f %s, %s %s" % [km, way.street(km), h[0].substr(11), h[1]])
	for r in range(Presets.rung_of(3), Presets.LOWEST - 1, -1): main._climb(r); main.quality.covered = true; await frames(1); main.quality.covered = false; await frames(2); if r % 7 == 0 or r < 0: look("rung %d" % r)
	for s: String in main.speed.CUTS: main.speed.set(s, not main.speed.get(s)); await frames(3); main.speed.set(s, not main.speed.get(s)); await frames(2); look("switch " + s)
	print("P992 freeze: %d programs made late, %d special ones beside the drive" % [bad, special]); main.queue_free(); await process_frame; await process_frame; quit(2 if looks < 6 else 1 if bad else 0)
