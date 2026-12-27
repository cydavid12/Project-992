extends Node
## Makes every program of the graphics chip that the drive can need ready BEHIND the first picture. A thing whose programs are not there yet stops the picture until they are built, on Metal up to 10 s.
## The list of what is needed is core/programs.json (pairs of shader and vertex layout, core/programs.gd). At the start each pair gets an unseen stand-in; the engine then builds in its own threads while
## the still picture stands before everything. `done` comes when the threads have really finished, and core/wallpaper.gd opens the picture only then. The first start after an installation takes minutes;
## later ones are short, because macOS keeps what it has compiled (Runtime/teamb/freeze.md).
## While driving: a tile that brings a pair nobody listed waits unseen until its programs are built, one pair at a time. What was missing is written to user://programs.json and is part of the next start.
## Off: P992_NO_WARM=1.
const DIRS := ["res://shaders", "res://cast/shaders", "res://venue/shaders", "res://vehicle/shaders", "res://nature/shaders", "res://streets", "res://light", "res://skyline"]
const LEARNED := "user://programs.json"
const A_FRAME := 6               # stand-ins a frame at the start
const ALONE_S := 2.0             # while driving: seconds between two pairs, so that the engine's threads stay free
const GRACE_S := 10.0            # and as long as a tile stays unseen after its last new pair
const NEAR := 200.0              # but never one the car can reach
const LONGEST_S := 600.0         # the threads get so long at the start, whatever happens
const TOLD := 40
var main: Node3D
var done := false
var kept: Array[Shader] = []     # for good: a shader nobody holds is forgotten with its programs
var programs := Programs.new()
var late := 0                    # pairs that came unlisted since the start
var seconds := 0.0               # how long the start took
var _files: Array[String] = []; var _asked: Array[String] = []; var _todo: Array = []; var _known := {}; var _learned := {}; var _stand: Array = []
var _place := ""; var _began := 0; var _next := 0; var _phase := 0; var _drawn := -1; var _n := 0; var _total := 0; var _off := false; var _save := 0
var _came: Array = []; var _hold := {}
var _probe: ReflectionProbe; var _omni: OmniLight3D; var _group := -1; var _in := 0; var _first_in := 0; var _want := 0; var _lock := Mutex.new(); var _end := 0

func _init() -> void: name = "Warm"; process_priority = 90
func _ready() -> void:
	_off = OS.has_environment("P992_NO_WARM") or DisplayServer.get_name() == "headless"
	if _off: done = true; set_process(false); return
	get_tree().node_added.connect(_added); main.tiles.gate = wait_for

static func shaders(world: String) -> Array[String]:
	var out: Array[String] = []
	for d: String in DIRS + ([world.path_join("shared"), world.path_join("facades")] if world != "" else []):
		if not DirAccess.dir_exists_absolute(d) and not d.begins_with("res://"): continue
		for f in ResourceLoader.list_directory(d): if f.ends_with(".gdshader") or f.ends_with("_shader.res") or d.ends_with("facades") and f.begins_with("s_") and f.ends_with(".res"): out.append(d.path_join(f))
	return out

func _open_place() -> void:
	_place = main.slug; _began = Time.get_ticks_msec(); var src: Object = main.tiles.source; programs.world = src.dir if src is WorldSource else ""; var need := {}; _todo.clear(); _known.clear()
	for q: Array in programs.open() + programs.open(LEARNED):
		var k := Programs.key(q); if _known.has(k) or str(q[0]).begins_with("$W") and programs.world == "": continue
		for c: Array in Programs.covers(q): _known[Programs.key(c)] = true
		_todo.append(q); if str(q[0]).begins_with("res://") or str(q[0]).begins_with("$W"): need[programs.path_of(q[0])] = true
	for f in shaders(programs.world): need[f] = true      # also those no mesh of the list wears: their own work is done then
	_total = _todo.size(); _files.assign(need.keys())

func _process(_d: float) -> void:
	if main.slug != _place: _open_place()
	var now := Time.get_ticks_msec(); _look()
	while not _files.is_empty() and _asked.size() < 6:
		var f: String = _files.pop_back()
		if ResourceLoader.has_cached(f): var s := load(f) as Shader; if s: kept.append(s)      # in memory already; asking a thread for it would also leave the engine's ticket behind
		elif ResourceLoader.exists(f) and ResourceLoader.load_threaded_request(f) == OK: _asked.append(f)
	for f: String in _asked.duplicate():
		if ResourceLoader.load_threaded_get_status(f) == ResourceLoader.THREAD_LOAD_IN_PROGRESS: continue
		_asked.erase(f); var s := ResourceLoader.load_threaded_get(f) as Shader; if s: kept.append(s)
	if not done: _start(now); return
	if not _todo.is_empty() and now >= _next: _next = now + int(ALONE_S * 1000.0); _build(_todo.pop_front())
	while not _stand.is_empty() and now - int(_stand[0][0]) > 60000: _drop(_stand.pop_front()[1])
	if _save > 0 and now > _save: _save = 0; Programs.save(_learned, LEARNED)

## The start: stand-ins for all, some pictures with everything switched on that changes which programs a thing needs, then wait for the threads.
func _start(now: int) -> void:
	if _phase < 2 and Engine.get_frames_drawn() == _drawn: return      # a covered window draws nothing, and then the engine asks for no program
	_drawn = Engine.get_frames_drawn(); _n += 1
	match _phase:
		0:
			if not _files.is_empty() or not _asked.is_empty(): return      # all shaders first: they are translated by several threads while they load
			for i in A_FRAME: if not _todo.is_empty(): _build(_todo.pop_front())
			if _todo.is_empty(): _phase = 1; _n = 0
		1:      # the sun's map in 32 bits as well as in 16: presets differ, and the first change would build the shadow programs of everything at once
			if _n == 1:      # and a probe that sees nothing: the first real one would ask for one more program of every thing there is
				_probe = ReflectionProbe.new(); _probe.size = Vector3.ONE * 4.0; _probe.max_distance = 1.0; _probe.cull_mask = 0; _probe.intensity = 0.0; _probe.enable_shadows = false; _probe.update_mode = ReflectionProbe.UPDATE_ALWAYS; add_child(_probe); _omni = OmniLight3D.new(); _omni.light_energy = 0.0; _omni.visible = false; add_child(_omni)      # the first round lamp anywhere asks the same: LightStorage::light_omni_set_shadow_mode
				var eye := get_viewport().get_camera_3d(); if eye: _probe.global_position = eye.global_position - eye.global_basis.z * 3.0
			if _n == 1: RenderingServer.directional_shadow_atlas_set_size(main.preset.shadow, not main.speed.thin_sun)
			if _n == 4: RenderingServer.directional_shadow_atlas_set_size(main.preset.shadow, main.speed.thin_sun)
			if _n >= 16 and main.speed._n > main.speed.FIRST: _phase = 2; _probe.queue_free(); _omni.queue_free(); _probe = null; _ask_threads()
		2:
			if not WorkerThreadPool.is_group_task_completed(_group): return
			WorkerThreadPool.wait_for_group_task_completion(_group); _group = -1; done = true; seconds = (now - _began) / 1000.0
			for s: Array in _stand: _drop(s[1])
			_stand.clear(); print("P992 programs: %d pairs of shader and mesh ready after %.0f s%s" % [_total, seconds, "" if _in >= _want else " (some threads still busy)"])

## The engine does not say when a program is finished. But its threads take work in order: when as many of ours as there are threads run at the same time, all that was asked before is done.
func _ask_threads() -> void:
	_want = OS.get_processor_count(); _in = 0; _end = Time.get_ticks_msec() + int(LONGEST_S * 1000.0)
	_group = WorkerThreadPool.add_group_task(_arrive, _want, _want, true, "P992 programs finished")
func _arrive(_i: int) -> void:
	_lock.lock(); _in += 1; if _first_in == 0: _first_in = Time.get_ticks_msec()
	_lock.unlock()
	while _in < _want and Time.get_ticks_msec() < _end and Time.get_ticks_msec() - _first_in < 60000: OS.delay_msec(4)

func _build(q: Array) -> void:
	var r := programs.stand_in(q, main.get_world_3d().scenario)
	if not r.is_empty(): _stand.append([Time.get_ticks_msec(), r])
func _drop(r: Array) -> void:
	for x: RID in r: RenderingServer.free_rid(x)

## What enters the scene is looked at some at a time: an unlisted pair is told, kept for the next start, and counted.
func _added(n: Node) -> void: if n is GeometryInstance3D: _came.append(n.get_instance_id())
func _look() -> void:
	for i in mini(8, _came.size()):
		var g := instance_from_id(_came.pop_front()) as GeometryInstance3D
		if g and g.is_inside_tree(): _learn(programs.of(g), g.name)
	if programs._mats.size() > 20000: programs._mats.clear()
func _learn(found: Dictionary, who: String) -> Array:
	var out := []
	for k: String in found:
		if _known.has(k): continue
		var q: Array = found[k][0]; for c: Array in Programs.covers(q): _known[Programs.key(c)] = true
		out.append(q); _learned[k] = q; _save = Time.get_ticks_msec() + 20000
		if done: late += 1; if late <= TOLD: print("P992 program not in the list: %s of %s" % [k.left(120), who])
	return out

## The streamer asks before a tile enters: true while it must wait. Never before `done` (the still picture stands there) and never for a tile the car can reach.
func wait_for(tile: Node3D, distance: float) -> bool:
	if not done or distance < NEAR: _hold.clear(); return false
	if _hold.get("tile") != tile: _hold = {"tile": tile, "list": tile.find_children("*", "GeometryInstance3D", true, false), "at": 0, "until": 0}
	var now := Time.get_ticks_msec()
	for i in 100:
		if _hold.at >= _hold.list.size(): break
		var fresh := _learn(programs.of(_hold.list[_hold.at]), _hold.list[_hold.at].name); _hold.at += 1
		if not fresh.is_empty(): _todo.append_array(fresh)
	if _hold.at < _hold.list.size(): return true
	if not _todo.is_empty(): _hold.until = now + int(GRACE_S * 1000.0)
	if now < _hold.until: return true
	_hold.clear(); return false

## The engine keeps what was asked for until somebody takes it, also at the very end.
func _exit_tree() -> void:
	_end = 0
	if _group >= 0: WorkerThreadPool.wait_for_group_task_completion(_group); _group = -1
	for f in _asked: ResourceLoader.load_threaded_get(f)
	for s: Array in _stand: _drop(s[1])
	if _save > 0: Programs.save(_learned, LEARNED)
	_stand.clear(); _asked.clear(); kept.clear()
