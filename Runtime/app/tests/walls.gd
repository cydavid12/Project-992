extends SceneTree
## Who stands where: drives the app (main.tscn, no picture) and writes down everybody who is drawn, for tests/walls.py, which looks whether they stand in a wall. Started by it, not by hand.
##   ... -s tests/walls.gd -- --record=<file> --quarter=0..3 --time=2026-06-20T12:30 --step=0.2 --world=miami --preset=high
## Rows of 10 floats: time, kind, number, x, y, z, yaw, length, width, 1 when drawn for real (0: the hidden body of the next level).
enum {WALK, JOG, DOG, STAND, SIT, SHOW, CROSS, ACTOR, CAR = 20, PORSCHE, CAMERA, PARKED}
var A := {}; var main: Node3D; var out: FileAccess; var row := PackedFloat32Array(); var _last := -1.0; var _goal := 0.0; var _km := 0.0; var _was := Vector2.INF; var _n := 0; var _cpu := 0; var _over := false; var _every := 0.55; var _next := 0.0
class Awake extends Node:
	var app: Node
	func _process(_d: float) -> void:
		if Time.get_ticks_msec() - int(app._mono) > 10000: app._mono = Time.get_ticks_msec() - 1000; app._wall = Time.get_unix_time_from_system() - 1.0

func _initialize() -> void:
	for a in OS.get_cmdline_user_args(): var kv := a.trim_prefix("--").split("=", true, 1); A[kv[0]] = kv[1] if kv.size() > 1 else "1"
	out = FileAccess.open(A.record, FileAccess.WRITE); Engine.max_fps = 0; main = (load("res://main.tscn") as PackedScene).instantiate(); root.add_child(main)

func _process(_d: float) -> bool:
	if _over or main == null or not main.is_node_ready(): return false
	if main.refused != "": print("walls: the app refuses: ", main.refused); quit(2); _over = true; return false
	var core: Object = main.director.core; var way := SetPath.of(core)
	if _goal == 0.0:
		for n: Node in main.get_children(): if n.get("_mono") != null: var a := Awake.new(); a.app = n; main.add_child(a); main.move_child(a, n.get_index())
		var from := int(A.get("quarter", "0")) * way.length / 4.0; _goal = way.length / 4.0 + 200.0
		if from > 0.0: main._start_on(way.at_km(from / 1000.0)); main._rebase(main.director.ego(), true); main.cam.cut(); main.rig.cut(); main._frame(0.0, true)
		_last = main.elapsed; return false
	if main.elapsed == _last: return false
	_last = main.elapsed; var o: PackedFloat64Array = main.origin; var e: Dictionary = main.director.ego(); var here := Vector2(e.x, e.z)
	if _was != Vector2.INF: _km += minf(here.distance_to(_was), 60.0)
	_was = here
	if main.elapsed >= _next: _next = main.elapsed + _every; _look(o, e)
	if _km > _goal or Time.get_ticks_msec() > int(float(A.get("wall", "1500")) * 1000.0): print("walls: quarter %s, %.1f km, %d looks, %.0f s of drive" % [A.get("quarter", "0"), _km / 1000.0, _n, main.elapsed]); out.store_buffer(row.to_byte_array()); out.close(); _over = true; quit(0)
	return false

func _put(kind: int, id: float, p: Vector3, yaw := 0.0, l := 0.0, w := 0.0, real := 1.0) -> void: row.append_array([main.elapsed, kind, id, p.x, p.y, p.z, yaw, l, w, real])

func _look(o: PackedFloat64Array, e: Dictionary) -> void:
	_n += 1; var cast: Node = main.get_node("Cast"); var off := Vector3(o[0], o[1], o[2]); var P: Node = cast.people; var c: Node = P.crowd; var who := {}; var eye: Vector3 = main.cam.global_position; var fwd: Vector3 = -main.cam.global_basis.z
	_put(PORSCHE, e.speed, Vector3(e.x, e.y, e.z), e.yaw, 4.57, 1.9); _put(CAMERA, 0, eye + off, atan2(-fwd.x, -fwd.z))
	for w: Dictionary in P.walkers: if w.has("id"): who[int(w.id)] = JOG if w.has("home") else WALK
	for s: Dictionary in P.still: if s.has("id"): who[int(s.id)] = SIT if s.sit else STAND
	var van := {}                                               # cooks in a food truck stand on its floor
	for s: Dictionary in cast.street.live: for i in s.men.size() + 1:
		who[0x40000000 + (int(s.seed) & 0xfffff) * 64 + i] = SIT if i > 0 and String(s.men[i - 1].clip).begins_with("sit") else SHOW; van[0x40000000 + (int(s.seed) & 0xfffff) * 64 + i] = i > 0 and s.id == "food_truck" and s.men[i - 1].at.y > 0.6
	for crowd: Node in [c, cast.events._crowd]:
		if crowd == null: continue
		for l in crowd.lists:
			if l.thing or l == crowd._feet or not l.node.visible: continue
			for k: int in l.slots:
				var q: int = l.slots[k] * 16; var b: PackedFloat32Array = l.buf
				if l.seen[l.slots[k]] != l.now - 1: continue
				var p := Vector3(b[q + 3], b[q + 7], b[q + 11])
				if p.distance_to(eye) > 125.0: continue
				_put(ACTOR if crowd != c else who.get(k, DOG if k < 0 else CROSS), float(k % 1000003), p + off, atan2(b[q + 2], b[q]), 0, 0, 1.0 if fposmod(b[q + 15], 1.0) < 0.25 and not van.get(k, false) else 0.0)
	for id: Variant in main._traffic: var n: Node3D = main._traffic[id]; if n.position.length() < 400.0 and n.position.distance_to(main.car.position) < 125.0: var k: Array = main.director.core.sim.KINDS.get(n.get_meta("kind"), [4.8, 1.9]); _put(CAR, float(hash(id) % 1000003), n.position + off, n.basis.get_euler().y, k[0], k[1])
	for i: int in cast.parked._on: var n: Node3D = cast.parked._on[i]; if n.position.distance_to(main.car.position) < 125.0: var k: Array = main.director.core.sim.KINDS.get(n.get_meta("kind", "sedan"), [4.6, 1.85]); _put(PARKED, i, n.position + off, n.rotation.y, k[0], k[1])
	if _n % 200 == 3: print(Time.get_ticks_msec() / 1000, " s, drive ", int(main.elapsed), " s, km ", snappedf(_km / 1000.0, 0.01)); print("walls: ", cast.stats(), " season ", P.season)
