extends SceneTree
## One whole lap of the set drive with the REAL app (main.tscn, all parts that are plugged in), no picture: four quarters side by side, each at its own hour and weather:
##   godot --headless --path Runtime/app -s tests/lap.gd                 after every merge; exit code 0 good, 1 fault found, 2 could not run
##   ... -- turn=1|2|3       the same with the hours moved on by one, two, three quarters: after turn 0 to 3 every quarter was driven at every hour
##   ... -- full=1           before a release: the whole lap at each of the four hours (about four times as long)
##   ... -- [only=day,rain] [jobs=4] [limit=170] [wall=900] [world=miami] [world-root=<dir>] [worlds=<repo>/cache/worlds: through the built city itself, about 1 GB more for each drive: jobs=1] [out=<dir>] [step=0.2] [seed=1]
##   ... -- prove=1          does the test notice? One short drive per fault (contact, person, hole, jump, stop, error) that must each come out as a fault.
## Every drive is a process of its own (a crash is a result too), with an own user folder: settings and state of a real installation are never touched.
## What is checked, from what the app DRAWS and not from the counters of the simulation:
##   log        no error line of script, shader or engine, also not at quitting
##   contact    the Porsche's box meets no car, parked car, wreck, guest or person; cars near it do not pass through each other
##   hole       a tile lies under the car and on its next 60 m, the road is drawn within 0.5 m of the wheels, the way ahead never ends or breaks
##   position   no jump, sideways slip, step in height or snap round of the Porsche; no other car near it jumps; the camera stays behind it
##   camera     its eye is in no vehicle and in none's way, nothing taller than the view stands between it and the Porsche, it does not jump, shake or swing.
##              Walls, parapets, houses and crowns of the built city: Runtime/worldgen/wg_camera.py, started here as a fifth part when cache/worldgen has the city
##   lap        every road of the drive in its order, over the seam into the next lap, no red light, no stand of five minutes
## `limit` counts processor seconds of a drive, so a busy machine changes nothing; `wall` is the clock on the wall after which a drive hangs.
##   drawn      no two cars that are SHOWN stand in each other by more than 0.2 m, whoever draws them: traffic, parked cars, visitors, scenes (drawn=only: this check and nothing else, for step=0.033 and 0.09)
## A part that is not on this machine is named under NOT CHECKED, never counted as good.

## Times are Miami's; a year's end, a storm that comes and goes, the evening rush and a clear summer noon. `sky`: from this share of the drive on -> state of director/weather.gd
const DRIVES := {
	"day": {"time": "2026-06-20T12:30", "sky": {0.0: 0, 0.5: 1}},
	"dusk": {"time": "2026-12-23T17:05", "sky": {0.0: 1, 0.6: 2}},
	"night": {"time": "2026-12-31T23:35", "sky": {0.0: 0, 0.6: 3}},
	"rain": {"time": "2026-09-16T15:00", "sky": {0.0: 2, 0.12: 5, 0.4: 6, 0.75: 1}}}
const FAULTS := ["contact", "person", "hole", "jump", "stop", "error", "camera"]
const BAD := "SCRIPT ERROR|SHADER ERROR|USER ERROR|USER SCRIPT ERROR|Parse Error|^\\s*ERROR:|P992 ERROR|handle_crash|Program crashed|Segmentation|leaked at exit|still in use at exit"
const PERSON := 0.25            # m, half a body
const LONG := 4.57
const WIDE := 1.90

var A := {}
var main: Node3D
var core: Object
var _app: Node
## Comes right before the wallpaper's own step. A machine so busy that a picture takes 20 s has not slept; the app would cut to the present (its own test: run.gd).
class Awake extends Node:
	var app: Node
	func _process(_d: float) -> void:
		if Time.get_ticks_msec() - int(app._mono) > 10000: app._mono = Time.get_ticks_msec() - 1000; app._wall = Time.get_unix_time_from_system() - 1.0
var R := {}
var _km_len := 0.0


func _initialize() -> void:
	for a in OS.get_cmdline_user_args():
		var kv := a.trim_prefix("--").split("=", true, 1); A[kv[0]] = kv[1] if kv.size() > 1 else "1"
	if A.has("drive"): _begin()
	else: _launch()


# ---- the parent: starts the drives, reads their logs, gives one verdict --------------------------------------------------------
var _todo: Array = []; var _running := {}; var _done := {}; var _dir := ""; var _began := 0

func _launch() -> void:
	if OS.get_name() == "macOS": print("lap: runs on Linux only (on a Mac the drives would use the installed app's own user folder)"); quit(2); return
	_began = Time.get_ticks_msec()
	_dir = A.get("out", ProjectSettings.globalize_path("res://").path_join("../../cache/lap").simplify_path())
	DirAccess.make_dir_recursive_absolute(_dir)
	if A.has("prove"): _todo = FAULTS.duplicate()
	else: _todo = Array(String(A.only).split(",")) if A.has("only") else DRIVES.keys()
	for n: String in _todo:
		if not A.has("prove") and not DRIVES.has(n): print("lap: no drive named ", n); quit(2); return

	if A.has("prove") or A.has("only"): return
	var repo := ProjectSettings.globalize_path("res://").path_join("../..").simplify_path(); var built := OS.get_environment("P992_WORLDGEN") if OS.has_environment("P992_WORLDGEN") else repo.path_join("cache/worldgen")
	DirAccess.remove_absolute(_dir.path_join("city.json"))
	if DirAccess.dir_exists_absolute(built.path_join(A.get("world", "miami")).path_join("tiles")):
		_city = OS.create_process("/bin/bash", ["-c", "exec python3 \"$1\" \"$2\" \"--json=$3\" > \"$4\" 2>&1", "city", repo.path_join("Runtime/worldgen/wg_camera.py"), A.get("world", "miami"), _dir.path_join("city.json"), _dir.path_join("city.log")])

var _city := -1
## What the camera meets in the built city: true when good.
func _city_verdict(missing: Dictionary) -> bool:
	if _city < 0: missing["camera against walls, houses, posts and crowns (no cache/worldgen with tiles)"] = true; return true
	var j: Variant = JSON.parse_string(FileAccess.get_file_as_string(_dir.path_join("city.json"))) if FileAccess.file_exists(_dir.path_join("city.json")) else null
	if not j is Dictionary: print("city   FAULT  wg_camera.py gave no result: ", FileAccess.get_file_as_string(_dir.path_join("city.log")).right(300)); return false
	for m: String in j.not_checked: missing["camera against " + m] = true
	print("city   %s  the camera against walls, houses, posts and crowns of the built city" % ("good " if j.places.is_empty() else "FAULT"))
	for q: Dictionary in j.places.slice(0, 25): print("        camera: km %.2f to %.2f, %s %s" % [q.km, q.to, "in or touching" if q.where == "in" else "behind", q.what])
	if j.places.size() > 25: print("        and %d more, see %s" % [j.places.size() - 25, _dir.path_join("city.log")])
	return j.places.is_empty()

func _launching() -> void:
	var wall := float(A.get("wall", "900"))
	while not _todo.is_empty() and _running.size() < int(A.get("jobs", str(clampi(OS.get_processor_count(), 1, 4)))):
		var n: String = _todo.pop_front(); var d: Dictionary = DRIVES.day if A.has("prove") else DRIVES[n]; var home := _dir.path_join("home_" + n)
		_wipe(home); DirAccess.make_dir_recursive_absolute(home); DirAccess.remove_absolute(_dir.path_join(n + ".json"))
		var args := ["--headless", "--path", ProjectSettings.globalize_path("res://"), "--audio-driver", "Dummy", "-s", "tests/lap.gd", "--", "--drive=" + n, "--out=" + _dir, "--time=" + String(d.time),
			"--step=" + A.get("step", "0.2"), "--seed=" + A.get("seed", str(41 + DRIVES.keys().find(n))), "--preset=balanced", "--world=" + A.get("world", "miami"), "--limit=" + A.get("limit", "170"), "--wall=" + str(maxf(wall - 15.0, 10.0))]
		if A.has("world-root"): args.append("--world-root=" + A["world-root"])
		if A.has("worlds"): args.append("--worlds=" + A.worlds)
		if A.has("prove"): args.append("--fault=" + n)
		elif not A.has("full"): args.append("--part=%d" % posmod(DRIVES.keys().find(n) - int(A.get("turn", "0")), 4))
		if not FileAccess.file_exists("res://vehicle/assets/traffic/traffic.json"): args.append("--no-cast")      # its visiting cars need the car models: every one would be an error line
		OS.set_environment("XDG_DATA_HOME", home); OS.set_environment("XDG_CONFIG_HOME", home); OS.set_environment("XDG_CACHE_HOME", home)
		var log := _dir.path_join(n + ".log")
		var pid := OS.create_process("/bin/bash", ["-c", "l=$1; shift; exec \"$@\" > \"$l\" 2>&1", "lap", log, OS.get_executable_path()] + args)
		if pid <= 0: print("lap: cannot start ", n); _over = true; quit(2); return
		_running[n] = {"pid": pid, "log": log, "t": Time.get_ticks_msec()}
	for n: String in _running.keys():
		var r: Dictionary = _running[n]
		if OS.is_process_running(r.pid):
			var big := FileAccess.open(r.log, FileAccess.READ)
			if (Time.get_ticks_msec() - r.t) / 1000.0 > wall: OS.kill(r.pid); r.killed = "stopped by the parent after %d s: hangs, or this machine is far too busy" % int(wall)
			elif big and big.get_length() > 30000000: OS.kill(r.pid); r.killed = "stopped: 30 MB of log"
			else: continue
		else: r.code = OS.get_process_exit_code(r.pid)
		_running.erase(n); r.s = (Time.get_ticks_msec() - r.t) / 1000.0; _done[n] = r
	if _city > 0 and OS.is_process_running(_city):
		if (Time.get_ticks_msec() - _began) / 1000.0 > wall: OS.kill(_city)
	elif _running.is_empty() and _todo.is_empty(): _over = true; _verdict(); return
	OS.delay_msec(50)

func _wipe(d: String) -> void:
	if not DirAccess.dir_exists_absolute(d) or not d.get_file().begins_with("home_"): return
	var x := DirAccess.open(d); x.include_hidden = true
	for f in x.get_files(): x.remove(f)
	for s in x.get_directories():
		if x.is_link(s): x.remove(s)
		else: _wipe_in(d.path_join(s))
func _wipe_in(d: String) -> void:
	var x := DirAccess.open(d); x.include_hidden = true
	for f in x.get_files(): x.remove(f)
	for s in x.get_directories():
		if x.is_link(s): x.remove(s)
		else: _wipe_in(d.path_join(s))
	DirAccess.remove_absolute(d)

## Error lines of a log, the same line only once with its number.
static func faults_in(log: String) -> Dictionary:
	var re := RegEx.create_from_string(BAD); var out := {}
	for l in log.split("\n"):
		if re.search(l) == null: continue
		out[l.strip_edges().left(220)] = int(out.get(l.strip_edges().left(220), 0)) + 1
	return out

func _verdict() -> void:
	var bad := 0; var missing := {}; var could := true
	for n: String in _done:
		var r: Dictionary = _done[n]; var j: Variant = JSON.parse_string(FileAccess.get_file_as_string(_dir.path_join(n + ".json"))) if FileAccess.file_exists(_dir.path_join(n + ".json")) else null
		var why: Array = []; var lines := faults_in(FileAccess.get_file_as_string(r.log))
		if r.has("killed"): why.append(r.killed)
		elif int(r.code) != 0 and int(r.code) != 1: why.append("ended with code %d: crash" % int(r.code) if int(r.code) != 2 else "could not start")
		if j is Dictionary:
			for f: Dictionary in j.faults: why.append("%s: %s" % [f.kind, f.what])
			for m: String in j.not_checked: missing[m] = true
		else: why.append("no result written"); could = could and int(r.get("code", 1)) != 2
		for l: String in lines: why.append("log (%d times): %s" % [lines[l], l])
		if A.has("prove"):
			var seen := j is Dictionary and (j.faults as Array).any(func(f: Dictionary) -> bool: return f.kind == {"stop": "lap", "person": "contact", "jump": "position"}.get(n, n)) or n == "error" and not lines.is_empty()
			print("%-8s %s   %s" % [n, "noticed" if seen else "NOT NOTICED", "" if why.is_empty() else String(why[0]).left(160)]); bad += 0 if seen else 1; continue
		if j is Dictionary: print("%-6s %s  %s, %.1f km in %d min, top %d km/h, longest stand %d s (%s), %d cars met, weather %s; %d stops at red, lamps passed %s, camera hidden %.1f s, swings up to %d degrees/s, %d frames, %.0f s of processor (%.0f to start), %.0f s" % [n, "good " if why.is_empty() else "FAULT", String(j.time), j.km, j.minutes, j.top_kmh, j.longest_stand_s, j.get("longest_at", ""), j.cars, ", ".join(j.weathers), j.red_stops, "%d green %d yellow %d red" % ["3", "1", "0"].map(func(q: String) -> int: return int(j.get("lamps", {}).get(q, 0))), j.get("camera_hidden_s", 0.0), j.get("camera_fastest_swing", 0.0), j.frames, j.cpu_s, j.start_s, r.s])
		else: print("%-6s FAULT  %.0f s" % [n, r.s])
		for w: String in why.slice(0, 25): print("       ", w)
		if why.size() > 25: print("        and %d more, see %s" % [why.size() - 25, r.log])
		bad += 0 if why.is_empty() else 1
	if not A.has("prove") and not A.has("only") and not _city_verdict(missing): bad += 1
	if not missing.is_empty(): print("NOT CHECKED here: ", "; ".join(missing.keys()))
	print("P992 lap test: %d of %d %s, %.0f s" % [_done.size() + int(_city > 0) - bad, _done.size() + int(_city > 0), "faults noticed" if A.has("prove") else "parts good", (Time.get_ticks_msec() - _began) / 1000.0])
	quit(2 if not could else 1 if bad else 0)


# ---- one drive -----------------------------------------------------------------------------------------------------------------
var _t0 := 0; var _n := 0; var _step := 0.1; var _drawn := -1.0; var _me := {}; var _was := {}; var _near := {}; var _hit := {}; var _resumes := 0; var _ring := -1; var _seen := {}; var _laps := 0
var _since_check := 1e9; var _asked := 0; var _off := 0.0; var _still := 0.0; var _red := 0; var _tail := 0.0; var _over := false; var _ids := {}; var _way: SetPath; var _broke := false; var _broke_at := 0; var _roads := {}
var _goal := 0.0; var _track := PackedFloat64Array(); var _eye := {}; var _spots := {}; var _stands := 0; var _at_red := false

## A quarter of the lap: starts at its first kilometre, ends 300 m inside the next quarter.
func _set_out() -> void:
	if not A.has("part"): return
	_goal = _km_len / 4.0 + 0.3; var there := _way.at_km(int(A.part) * _km_len / 4.0)
	if int(A.part) > 0: main._start_on(there); main._rebase(main.director.ego(), true); main.cam.cut(); main.rig.cut(); main._frame(0.0, true)

## Kilometre of the set drive, not of this quarter.
func _place_km() -> float:
	if _way == null or _ring < 0: return R.km
	return (_way.from[_ring] + clampf(core.sim.s_of(0), 0.0, core.graph.edge_len[core.path[_ring]])) / 1000.0

func _fault(kind: String, what: String) -> void:
	var c: int = int(R.count.get(kind, 0)) + 1; R.count[kind] = c
	if c <= 6: R.faults.append({"kind": kind, "what": "km %.2f, %s: %s" % [_place_km(), Time.get_time_string_from_unix_time(int(main.civil_unix())) if main else "", what]})

func _begin() -> void:
	_t0 = Time.get_ticks_msec(); _step = float(A.step)
	if A.has("worlds"): DirAccess.open("user://").create_link(A.worlds, "worlds")      # its files name each other as user://worlds/...; only read
	R = {"faults": [], "count": {}, "not_checked": [], "km": 0.0, "minutes": 0.0, "top_kmh": 0.0, "longest_stand_s": 0.0, "cars": 0, "weathers": [], "lamps": {}, "frames": 0, "time": A.time}
	Engine.max_fps = 0
	var s: PackedScene = load("res://main.tscn")
	if s == null: quit(2); return
	main = s.instantiate(); root.add_child(main)      # its _ready runs with the first frame

func _process(_delta: float) -> bool:
	if not A.has("drive"):
		if _dir != "" and not _over: _launching()
		return false
	if main == null: return false
	if not _over: _watch()
	return false

## Called before the nodes of a frame move: looks at what the last frame left on the stage.
func _watch() -> void:
	if not main.is_node_ready(): return
	if main.refused != "": _fault("lap", "the app refuses to drive: " + main.refused); _finish(); return
	if core == null:
		core = main.director.get("core")
		if core == null or core.path.is_empty(): print("lap: no road graph with a set drive for %s here; run Runtime/director/build_all.sh %s" % [main.slug, main.slug]); _over = true; quit(2); return
		_way = SetPath.of(core); _km_len = _way.length / 1000.0; _goal = _km_len; _what_is_missing(); _set_out(); _resumes = main.resumes; _drawn = main.elapsed; R.start_s = snappedf(_cpu(), 0.1); return
	if main.elapsed == _drawn: return                  # nothing new was drawn
	if _app == null: for n: Node in main.get_children(): if n.get("_mono") != null: _app = n; var a := Awake.new(); a.app = n; main.add_child(a); main.move_child(a, n.get_index())
	var dt: float = main.elapsed - _drawn; _drawn = main.elapsed; _n += 1
	_sky()
	if A.has("fault") and R.km > 0.4 and not _broke: _break()
	var o: PackedFloat64Array = main.origin; var c: Vector3 = main.car.position; var now: Dictionary = main.director.ego()
	_me = {"x": c.x + o[0], "y": c.y + o[1], "z": c.z + o[2], "yaw": main.car.basis.get_euler().y, "v": float(now.speed)}
	_drawn_cars()
	_position(dt); _contacts(dt); _camera(dt); _ground(); _progress(dt)
	_was = _me
	if _broke and A.fault == "stop":
		core.sim.v[0] = 0.0; if _still > 0.0 and _still < 299.0: _still = 299.9
	if _broke and _n > _broke_at + 60: _finish()             # twelve seconds are enough to notice
	if not _over and _n % 50 == 0 and (_cpu() > float(A.limit) or (Time.get_ticks_msec() - _t0) / 1000.0 > float(A.wall)): _fault("lap", "time is up after %d processor seconds (%d on the wall), only %.1f of %.1f km driven" % [int(_cpu()), (Time.get_ticks_msec() - _t0) / 1000, R.km, _km_len]); _finish()

## Processor seconds of this process, all threads.
func _cpu() -> float:
	var f := FileAccess.open("/proc/self/stat", FileAccess.READ); if f == null: return (Time.get_ticks_msec() - _t0) / 1000.0
	var q := f.get_line().get_slice(") ", 1).split(" "); return (float(q[11]) + float(q[12])) / 100.0      # a file without a length: only by line

func _what_is_missing() -> void:
	var m: Array = R.not_checked
	if not main.tiles.source is WorldSource: m.append("the built city (tiles, holes, height over the drawn road)")
	for s: String in main.standins: if s != "world": m.append(s + " (stand-in)")
	if main.nature == null: m.append("plants")
	if main.venue == null: m.append("venue (sound, shops)")
	if main.skyline == null and main.slug == "miami": m.append("skyline")
	var k: Node = main.get_node_or_null("Cast")
	if k == null: m.append("cast (people, parked cars, events; needs the built car models)")
	elif k.people._p.is_empty(): m.append("people on the pavements (no walk lines or bodies here)")
	m.append("picture, graphics chip, speed (no renderer in this test)")

## The weather goes through the director's own steps, so grip, pace, people and light all follow. Never a jump: values glide as in the app.
func _sky() -> void:
	var want := 0; var w: Object = core.weather
	if A.has("fault"): return
	for q: float in DRIVES[A.drive].sky: if R.km >= q * _goal: want = DRIVES[A.drive].sky[q]
	if _n == 1: w.state = want; w.aim = want; w._targets(w._month(core.local)); w.cloud = w._c_aim; w.visibility = w._vis_aim; w.rain = 0.0; w.wet = 0.0
	w.aim = want; w.held = 0.0 if w.state == want else w.hold_min
	var s: String = w.STATES[w.state]
	if not s in R.weathers: R.weathers.append(s)

func _position(dt: float) -> void:
	if not is_finite(_me.x + _me.y + _me.z + _me.yaw): _fault("position", "the car's place is not a number"); _finish(); return
	if main.resumes != _resumes: _fault("position", "the app cut to another place (left the built area %d times)" % main.off_map); _resumes = main.resumes
	var eye: Vector3 = main.cam.global_position - main.car.position; var r := Vector2(eye.x, eye.z).length()
	if _n > 5 and not (r > 2.0 and r < 16.0 and eye.y > 0.2 and eye.y < 8.0): _fault("position", "the camera is %.1f m away and %.1f m above the car" % [r, eye.y])
	if _was.is_empty(): return
	var d := Vector2(_me.x - _was.x, _me.z - _was.z); var fwd := Vector2(-sin(_me.yaw), -cos(_me.yaw)); var go := d.length(); var top := maxf(_me.v, _was.v); var low := minf(_me.v, _was.v)
	if go > top * dt * 1.1 + 0.12 or go < low * dt * 0.8 - 0.12: _fault("position", "moved %.2f m in %.2f s at %.1f m/s" % [go, dt, _me.v])
	if go > 0.3 and absf(d.normalized().dot(Vector2(-fwd.y, fwd.x))) > 0.35 and go * absf(d.normalized().dot(Vector2(-fwd.y, fwd.x))) > 0.25: _fault("position", "slips %.2f m sideways" % (go * absf(d.normalized().dot(Vector2(-fwd.y, fwd.x)))))
	if absf(_me.y - _was.y) > go * 0.14 + 0.03: _fault("position", "steps %.2f m in height over %.2f m" % [_me.y - _was.y, go])
	if absf(angle_difference(_me.yaw, _was.yaw)) > go / 3.2 + 0.02: _fault("position", "turns %.0f degrees over %.2f m" % [rad_to_deg(angle_difference(_me.yaw, _was.yaw)), go])

## Two boxes on the road, seen from above. Each: [x, z, yaw, length, width]. How deep they stand in each other, 0 when apart.
static func depth(a: Array, b: Array) -> float:
	var d := Vector2(b[0] - a[0], b[1] - a[1]); var least := INF
	var af := Vector2(-sin(a[2]), -cos(a[2])); var bf := Vector2(-sin(b[2]), -cos(b[2])); var ar := Vector2(-af.y, af.x); var br := Vector2(-bf.y, bf.x)
	for u: Vector2 in [af, ar, bf, br]:
		var gap: float = (absf(af.dot(u)) * a[3] + absf(ar.dot(u)) * a[4] + absf(bf.dot(u)) * b[3] + absf(br.dot(u)) * b[4]) * 0.5 - absf(d.dot(u))
		if gap <= 0.0: return 0.0
		least = minf(least, gap)
	return least

func _touch(key: String, what: String, on: bool, kind := "contact") -> void:
	if on and not _hit.has(key): _fault(kind, what)
	if on: _hit[key] = _n
	elif _hit.has(key) and _n - int(_hit[key]) > 20: _hit.erase(key)

func _contacts(dt: float) -> void:
	var me := [_me.x, _me.z, _me.yaw, LONG, WIDE]; var o: PackedFloat64Array = main.origin; var close := {}; var K: Dictionary = core.sim.KINDS; var fresh: bool = main.resumes != _resumes
	for id: Variant in main._traffic:
		var n: Node3D = main._traffic[id]; var x := n.position.x + o[0]; var z := n.position.z + o[2]
		if absf(x - _me.x) > 130.0 or absf(z - _me.z) > 130.0: continue
		var kind: String = n.get_meta("kind"); var k: Array = K.get(kind, [4.8, 1.9]); var y := n.position.y + o[1]; var b := [x, z, n.basis.get_euler().y, k[0], k[1], y, kind]; close[id] = b
		if not is_finite(x + y + z): _fault("position", "a %s stands nowhere" % kind); continue
		if absf(y - _me.y) < 1.9 and absf(x - _me.x) < 10.0 and absf(z - _me.z) < 10.0:
			var deep := depth(me, b); _touch("t%s" % id, "%s, %.2f m deep, Porsche at %.1f m/s" % [kind, deep, _me.v], deep > 0.0)
		# No car within sight jumps: as far as 45 m/s and a lane's sway allow.
		if _near.has(id) and not fresh and Vector2(x - _me.x, z - _me.z).length() < 110.0:
			var w: Array = _near[id]; var far := Vector2(x - w[0], z - w[1]).length()
			if far > 45.0 * dt + 0.5: _fault("position", "a %s jumps %.1f m, %.0f m from the Porsche" % [kind, far, Vector2(x - _me.x, z - _me.z).length()])
		if not _ids.has(id): _ids[id] = true
	_near = close
	for q: Dictionary in core.sim.guests:                       # what the cast draws and the traffic knows: wrecks, police, tow trucks
		if absf(float(q.get("y", _me.y)) - _me.y) < 1.9: _touch("g%s" % q.get("id", q.x), "a guest of the cast, %s" % q.get("id", ""), depth(me, [q.x, q.z, q.yaw, q.length, q.width]) > 0.0)
	for p: Dictionary in core._last.get("people", []):
		var at: Vector3 = p.at
		if absf(at.y - _me.y) < 1.9 and absf(at.x - _me.x) < 8.0 and absf(at.z - _me.z) < 8.0: _touch("p%s" % p.id, "a person on a crossing, Porsche at %.1f m/s" % _me.v, depth(me, [at.x, at.z, 0.0, PERSON * 2.0, PERSON * 2.0]) > 0.0)
	var solids: Object = core.solids
	if solids and solids.live(): _solid(solids)
	if _n % 5 == 0: _others(close); _kerb(me, o)

## The camera among everything that moves or is parked.
func _camera(dt: float) -> void:
	var o: PackedFloat64Array = main.origin; var c: Vector3 = main.cam.global_position; var e := Vector3(c.x + o[0], c.y + o[1], c.z + o[2]); var car := Vector3(_me.x, _me.y, _me.z)
	if _n % 5 == 0 or _track.is_empty(): _track.append_array([_place_km(), snappedf(e.x, 0.01), snappedf(e.y, 0.01), snappedf(e.z, 0.01), snappedf(_me.x, 0.01), snappedf(_me.y, 0.01), snappedf(_me.z, 0.01)])
	var away := e - car; var turn := atan2(away.x, away.z)
	if not _eye.is_empty() and dt > 0.0 and _me.v < 45.0:
		var w := angle_difference(_eye.turn, turn) / dt; var up: float = (away.y - _eye.y) / dt; var r: float = (Vector2(away.x, away.z).length() - _eye.r) / dt
		R.camera_fastest_swing = maxf(R.get("camera_fastest_swing", 0.0), absf(rad_to_deg(w)))
		if absf(up) > 2.0 or absf(r) > 4.0 or absf(w) > 1.6: _touch("jerk", "jumps against the car: %.1f m/s up, %.1f m/s away, %.0f degrees/s round" % [up, r, rad_to_deg(w)], true, "camera")
	_eye = {"turn": turn, "y": away.y, "r": Vector2(away.x, away.z).length()}
	var to := car + Vector3.UP * 0.9; var all: Array = []
	for id: Variant in _near: var b: Array = _near[id]; all.append([b[0], b[1], b[2], b[3], b[4], b[5], ChaseCamera.TALL.get(b[6], 1.5), id, b[6]])
	for q: Dictionary in main.director.parked(14.0): var k: Array = core.sim.KINDS.get(q.kind, [4.6, 1.85]); all.append([q.x, q.z, q.yaw, k[0], k[1], q.y, ChaseCamera.TALL.get(q.kind, 1.5), q.id, "parked " + String(q.kind)])
	var cast: Node = main.get_node_or_null("Cast")
	if cast: for n: Node3D in cast.parked._on.values(): var kn: String = n.get_meta("kind", "sedan"); var k: Array = core.sim.KINDS.get(kn, [4.6, 1.85]); all.append([n.position.x + o[0], n.position.z + o[2], n.rotation.y, k[0], k[1], n.position.y + o[1], ChaseCamera.TALL.get(kn, 1.5), "c%d" % n.get_instance_id(), "parked " + kn])
	for q: Dictionary in core.sim.guests: all.append([q.x, q.z, q.yaw, q.length, q.width, q.get("y", _me.y), 1.5, "g%s" % q.get("id", q.x), "guest of the cast"])
	for b: Array in all:
		if absf(b[0] - e.x) > 14.0 or absf(b[1] - e.z) > 14.0 or absf(b[5] - _me.y) > 3.0: continue
		var gap := outside(b, e); var over: float = e.y - b[5] - b[6]
		_place("the camera is inside", b[7], b[8], gap, gap < 0.0 and over < 0.0)
		_place("nearer to the camera than the lens can draw", b[7], b[8], gap, gap >= 0.0 and gap < 0.2 and over < 0.1)
		var hid := false
		for i in range(1, 12): var p := e.lerp(to, i / 14.0); hid = hid or outside(b, p) < 0.0 and p.y - b[5] < b[6]
		if hid and gap >= 0.0: R.camera_hidden_s = R.get("camera_hidden_s", 0.0) + dt
		_place("between the camera and the Porsche", b[7], b[8], gap, hid and gap >= 0.0)

## One line per place: the same trouble within 60 m belongs together.
func _place(sort: String, who: Variant, kind: String, gap: float, on: bool) -> void:
	if not on: return
	var km := _place_km(); var l: Array = _spots.get_or_add(sort, [])
	if l.is_empty() or absf(km - l[-1].to) > 0.06: l.append({"km": km, "to": km, "who": {}, "gap": gap, "kinds": {}, "kmh": _me.v * 3.6})
	var q: Dictionary = l[-1]; q.to = km; q.who[who] = true; q.gap = minf(q.gap, gap); q.kinds[kind] = true; q.kmh = maxf(q.kmh, _me.v * 3.6)

## Metres from a point to a box seen from above, negative inside.
static func outside(b: Array, p: Vector3) -> float:
	var d := Vector2(p.x - b[0], p.z - b[1]); var f := Vector2(-sin(b[2]), -cos(b[2])); var u: float = absf(d.dot(f)) - b[3] * 0.5; var v: float = absf(d.dot(Vector2(-f.y, f.x))) - b[4] * 0.5
	return Vector2(maxf(u, 0.0), maxf(v, 0.0)).length() if u > 0.0 or v > 0.0 else maxf(u, v)

## Trunks, posts, rails, walls and parked cars that the city gave to director/solids.gd.
func _solid(s: Object) -> void:
	var near: Dictionary = s.nearest_ahead(Vector2(_me.x, _me.z), Vector2(-sin(_me.yaw), -cos(_me.yaw)), LONG * 0.5, WIDE * 0.5 - 0.05, _me.y)
	_touch("solid", "a solid thing of the city: %s" % str(near).left(120), not near.is_empty() and float(near.d) < LONG * 0.5 - 0.05)

## Cars that stand at the kerb: those the cast draws, else those the traffic counts with.
func _kerb(me: Array, o: PackedFloat64Array) -> void:
	var k: Node = main.get_node_or_null("Cast")
	if k:
		for i: Variant in k.parked._on:
			var n: Node3D = k.parked._on[i]; var x := n.position.x + o[0]; var z := n.position.z + o[2]
			if absf(x - _me.x) < 9.0 and absf(z - _me.z) < 9.0 and absf(n.position.y + o[1] - _me.y) < 1.9: _touch("k%s" % i, "a parked %s" % n.get_meta("kind"), depth(me, [x, z, n.basis.get_euler().y, float(n._now.info.L), 0.7 if n._now.group == "bike" else float(n._now.info.W)]) > 0.0)
	for q: Dictionary in main.director.parked(32.0):          # asked wide: the radius counts from the lane it belongs to, not from the car
		if absf(q.y - _me.y) < 1.9: var s: Array = core.sim.KINDS.get(q.kind, [4.6, 1.85]); _touch(String(q.id), "a parked %s of the director" % q.kind, depth(me, [q.x, q.z, q.yaw, s[0], s[1]]) > 0.0)

## Every car that is on the stage at this moment, whichever part drew it, against every other. The owner saw one car twice in the same place (27 December).
var _pairs := {}
func _all_cars(n: Node, out: Array, deep := 0) -> void:
	for c: Node in n.get_children():
		if not c is Node3D or not (c as Node3D).visible: continue
		if c is TrafficCar:
			if not (c as TrafficCar)._now.is_empty(): out.append([c, n.name if n != main else "traffic"])
		elif deep < 3: _all_cars(c, out, deep + 1)
func _guest_at(a: Array, o: PackedFloat64Array) -> String:
	for q: Dictionary in core.sim.guests: if absf(q.x - a[0] - o[0]) < 1.5 and absf(q.z - a[1] - o[2]) < 1.5: return " (guest %s, %s, %.1f m/s)" % [q.get("id", ""), "stands in the way" if q.get("hazard", false) else "drives", float(q.get("speed", 0.0))]
	return ""
func _street_at(x: float, y: float, z: float) -> String:
	var g: Object = core.graph; var best := 1e9; var out := ""
	for e: int in g.edges_near(x, z, 30.0):
		for l in range(g.edge_lane0[e], g.edge_lane0[e] + g.edge_lanes[e]):
			for u in 9:
				var q: Vector3 = g.pos(l, g.lane_len[l] * u / 8.0); var d := Vector2(q.x - x, q.z - z).length() + 3.0 * absf(q.y - y)
				if d < best: best = d; out = "%s (road %d)" % [String(g.names[g.edge_name[e]]) if g.edge_name[e] >= 0 else "no name", e]
	return out
func _drawn_cars() -> void:
	var all: Array = []; _all_cars(main, all); var o: PackedFloat64Array = main.origin; var cells := {}; var B: Array = []; R.drawn_most = maxi(int(R.get("drawn_most", 0)), all.size())
	for q: Array in all:
		var c: Node3D = q[0]; var i: Dictionary = c._now.info; var p := c.global_position; var bike: bool = c._now.group == "bike"
		B.append([p.x, p.z, c.global_basis.get_euler().y, float(i.L), 0.7 if bike else float(i.W), p.y, String((c._now.root as Node).name), int(c._who), q[1], bike])
	for i in B.size(): cells.get_or_add(Vector2i(floori(B[i][0] / 12.0), floori(B[i][1] / 12.0)), []).append(i)
	for i in B.size():
		var a: Array = B[i]; var c := Vector2i(floori(a[0] / 12.0), floori(a[1] / 12.0))
		for x in [-1, 0, 1]:
			for y in [-1, 0, 1]:
				for j: int in cells.get(c + Vector2i(x, y), []):
					if j <= i: continue
					var b: Array = B[j]
					if absf(a[5] - b[5]) > 1.6 or a[9] and b[9]: continue        # hired scooters stand wheel to wheel
					var deep := depth(a, b)
					if deep <= 0.2: continue
					var k := "%s|%s|%s|%s" % [a[8], a[7], b[8], b[7]]
					if not _pairs.has(k): _pairs[k] = {"n": 0, "deep": 0.0, "t": main.elapsed, "km": _place_km(), "a": "%s of %s" % [a[6], a[8]] + _guest_at(a, o), "b": "%s of %s" % [b[6], b[8]] + _guest_at(b, o), "same": a[6] == b[6] and a[7] == b[7], "far": Vector2(a[0] + o[0] - _me.x, a[1] + o[2] - _me.z).length(), "born": _n, "x": a[0] + o[0], "z": a[1] + o[2], "street": _street_at(a[0] + o[0], a[5] + o[1], a[1] + o[2])}
					_pairs[k].n += 1; _pairs[k].deep = maxf(_pairs[k].deep, deep); _pairs[k].last = main.elapsed

## Cars through cars, within sight. Two wrecks of a crash are meant to touch: they are guests and not in this list.
func _others(close: Dictionary) -> void:
	var l: Array = close.values(); var ids: Array = close.keys()
	for i in l.size():
		var a: Array = l[i]
		if absf(a[0] - _me.x) > 90.0 or absf(a[1] - _me.z) > 90.0: continue
		for j in range(i + 1, l.size()):
			var b: Array = l[j]
			if absf(a[0] - b[0]) > 12.0 or absf(a[1] - b[1]) > 12.0 or absf(a[5] - b[5]) > 1.9: continue
			var deep := depth(a, b); _touch("%s-%s" % [ids[i], ids[j]], "a %s stands %.2f m inside a %s, %.0f m from the Porsche" % [a[6], deep, b[6], Vector2(a[0] - _me.x, a[1] - _me.z).length()], deep > 0.05, "contact between others")

## Every 12 m driven: is there ground, and is the way ahead whole?
func _ground() -> void:
	_since_check += _me.v * _step
	if _since_check < 12.0: return
	_since_check = 0.0; _asked += 1
	var ahead: PackedFloat64Array = main.director.route_ahead(260.0, 10.0); var n := ahead.size() / 3
	if n < 26: _fault("hole", "the way ahead ends after %d m" % (n * 10))
	var p := Vector3(_me.x, _me.y, _me.z)
	for i in n:
		var q := Vector3(ahead[i * 3], ahead[i * 3 + 1], ahead[i * 3 + 2]); var far := Vector2(q.x - p.x, q.z - p.z).length()
		if far > 60.0 or absf(q.y - p.y) > far * 0.14 + 0.2: _fault("hole", "the way ahead breaks: %.1f m apart and %.1f m in height, %d m ahead" % [far, q.y - p.y, i * 10]); break
		p = q
	if not main.tiles.source is WorldSource: return
	# The drive runs many times faster than the world can be read from disk: wait here for what belongs near, as the app does at a start.
	if _tile(_me.x, _me.z) == null or _tile(ahead[15], ahead[17]) == null: main.tiles.update(_me.x, _me.z, main.director.route_ahead(300.0, 32.0), true)
	for k in [0, 3, 5]:
		var x: float = _me.x if k == 0 else ahead[k * 3]; var z: float = _me.z if k == 0 else ahead[k * 3 + 2]
		if main.tiles.source.depth(x, z) == 0 or _tile(x, z) == null: _fault("hole", "no tile %d m ahead at x %.0f z %.0f" % [k * 10, x, z]); return
	var t := _tile(_me.x, _me.z); var over := SetPath.gap(t, main.car.position)
	if is_nan(over) or absf(over) > 0.5:                     # a piece of a bridge belongs to one tile and may reach into the next
		for q: Vector2 in [Vector2(-20, 0), Vector2(20, 0), Vector2(0, -20), Vector2(0, 20)]:
			var b := _tile(_me.x + q.x, _me.z + q.y); if b == null or b == t: continue
			var g := SetPath.gap(b, main.car.position); if not is_nan(g) and (is_nan(over) or absf(g) < absf(over)): over = g
	if is_nan(over): _fault("hole", "no road is drawn under the car, x %.1f z %.1f %s" % [_me.x, _me.z, _way.street(R.km)])
	elif absf(over) > 0.5: _fault("hole", "the car is %.2f m %s the road, x %.1f z %.1f" % [absf(over), "above" if over > 0.0 else "below", _me.x, _me.z])
	else: _off = maxf(_off, absf(over))

func _tile(x: float, z: float) -> Node3D:
	var t := Vector2i(floori(x / main.tiles.tile_size), floori(z / main.tiles.tile_size)); return main.tiles.loaded[t].node if main.tiles.loaded.has(t) else null

func _progress(dt: float) -> void:
	R.km += _me.v * dt / 1000.0; R.minutes += dt / 60.0; R.top_kmh = maxf(R.top_kmh, _me.v * 3.6)
	var was_still := _still; _still = _still + dt if _me.v < 0.3 else 0.0; if _still > R.longest_stand_s: R.longest_stand_s = _still; R.longest_at = "km %.2f" % _place_km() + ("" if core.sim.why[0] == "" else ", " + core.sim.why[0]) + (", behind another" if core.sim.lead0.x < 12.0 else "")
	var red: bool = _me.v < 0.3 and _lamp_red()
	if _me.v < 0.3 and red: _at_red = true
	elif _me.v > 3.0 and _at_red: _at_red = false; _stands += 1          # stood at red and drove on
	if _still > 300.0 and was_still <= 300.0: _fault("lap", "stands for five minutes: %s, lead %s, blocker %s" % [core.sim.why[0], core.sim.lead0, core.sim.blocker]); _finish(); return
	_lamps()
	if int(core.sim.stat.red_ego) > _red: _red = core.sim.stat.red_ego; _fault("lap", "ran a red light")
	if core.off_path > 0 and not _hit.has("off"): _hit["off"] = 1 << 40; _fault("lap", "missed a turn and left the set drive")
	var e: int = core._edge; var N: int = core.path.size(); if e < 0: return
	_roads[e] = true; var i: int = core.path.find(e, maxi(_ring, 0)); if i < 0: i = core.path.find(e)
	if i >= 0 and i != _ring:
		if _ring >= 0:
			var skip := posmod(i - _ring, N)
			if skip > N / 2: _fault("lap", "goes back from road %d to %d of the drive" % [_ring, i])
			elif skip > 1 and not core.branches.any(func(b: Dictionary) -> bool: return posmod(int(b.joins) - _ring, N) <= skip and posmod(int(b.leaves) - _ring, N) <= skip) and not _short(_ring, i): _fault("lap", "roads %d to %d of the drive are left out" % [_ring + 1, i - 1])
			if i < _ring: _laps += 1; _tail = R.km
		_ring = i
	if A.has("part") and R.km >= _goal: _finish()
	elif _laps > 0 and R.km > _tail + 0.3: _finish()                # over the seam and on
	elif R.km > _km_len * 1.4 + 2.0: _fault("lap", "%.1f km driven and still no lap" % R.km); _finish()

## Every lamp the Porsche has passed since the last picture, by the lamp's own colour at that moment and not by the simulation's counter.
var _passed := -1.0; var _then := 0.0
func _lamps() -> void:
	var S: Object = core.sim; var o: float = S.odo[0]; var t: float = S.now; var by: Dictionary = R.lamps
	if _passed >= 0.0 and o > _passed and o - _passed < 20.0:
		for m in (S.path[0] as PackedInt32Array).size():
			var c: int = S.path[0][m] - core.graph.nl; var at: float = S.start[0][m]
			if c < 0 or at <= _passed or at > o or core.graph.conn_tls[c] < 0: continue
			var is_: int = core.graph.signal_of(c, _then + (t - _then) * (at - _passed) / (o - _passed)); var as_: int = core.graph.GREEN if is_ == core.graph.PERMISSIVE else is_; by[as_] = int(by.get(as_, 0)) + 1
			if is_ == core.graph.RED: _fault("lap", "passes a red lamp at %.1f m/s" % S.v[0])
	_passed = o; _then = t

## Is the next lamp of its way red, straight ahead or behind the queue it stands in?
func _lamp_red() -> bool:
	var p: PackedInt32Array = core.sim.path[0]
	for m in range(core.sim.pi[0], p.size()):
		if p[m] < core.graph.nl: continue
		var far: float = core.sim.start[0][m] - core.sim.odo[0]
		if far > 120.0: return false
		if far > -1.0 and core.graph.signal_of(p[m] - core.graph.nl, core.sim.now) == core.graph.RED: return true
	return false

## Roads so short that one step can pass over them.
func _short(a: int, b: int) -> bool:
	var m := 0.0
	for k in posmod(b - a, core.path.size()) - 1: m += core.graph.edge_len[core.path[(a + 1 + k) % core.path.size()]]
	return m < 45.0 * _step + 1.0

func _finish() -> void:
	if _over: return
	_over = true; R.cars = _ids.size(); R.frames = _n; R.km = snappedf(R.km, 0.01); R.ground_checks = _asked; R.most_off_road_m = _off; R.roads = _roads.size(); R.red_stops = _stands; R.cpu_s = snappedf(_cpu(), 0.1)
	for k: String in R.count: if int(R.count[k]) > 6: R.faults.append({"kind": k, "what": "%d times in all" % int(R.count[k])})
	for k: String in _pairs.keys(): if _pairs[k].far > 350.0 and not _pairs[k].same: R.drawn_far = int(R.get("drawn_far", 0)) + 1; _pairs.erase(k)      # farther than a car can be told from a car
	for k: String in _pairs.keys(): if " of Crash" in _pairs[k].a and " of Crash" in _pairs[k].b: _pairs.erase(k)      # wrecks are meant to
	var twice := _pairs.values().filter(func(q: Dictionary) -> bool: return q.same).size(); R.drawn_pairs = _pairs.size(); R.drawn_twice = twice
	var list := _pairs.values(); list.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return a.same and not b.same or a.same == b.same and a.deep > b.deep)
	var by := {}
	for q: Dictionary in list: by[q.street] = int(by.get(q.street, 0)) + 1
	R.drawn_streets = by
	for q: Dictionary in list.slice(0, 40): R.faults.append({"kind": "drawn", "what": "km %.2f, %s at %.0f %.0f, %.0f m away: %s%s and %s, %.2f m in each other, %d pictures, %.1f s" % [q.km, q.street, q.x, q.z, q.far, "THE SAME CAR TWICE, " if q.same else "", q.a, q.b, q.deep, q.n, q.last - q.t]})
	if list.size() > 40: R.faults.append({"kind": "drawn", "what": "%d pairs in all, %d the same car twice" % [list.size(), twice]})
	for sort: String in _spots:
		for q: Dictionary in _spots[sort]: R.faults.append({"kind": "camera", "what": "km %.2f to %.2f, %s: %d vehicles (%s), least gap %.2f m, up to %d km/h" % [q.km, q.to, sort, q.who.size(), ", ".join(q.kinds.keys()), q.gap, q.kmh]})
	var f := FileAccess.open(String(A.out).path_join(A.drive + ".json"), FileAccess.WRITE); f.store_string(JSON.stringify(R, "\t")); f.close()
	var tr := FileAccess.open(String(A.out).path_join(A.drive + ".track.json"), FileAccess.WRITE); tr.store_string(JSON.stringify(Array(_track))); tr.close()
	main.propagate_notification(Node.NOTIFICATION_WM_CLOSE_REQUEST)      # the app's own way out: saves, lets go, quits; errors at the end are in the log
	_leave.call_deferred()
func _leave() -> void:
	for k in 3: await process_frame
	quit(1 if not R.faults.is_empty() else 0)


# ---- faults made on purpose (prove=1) --------------------------------------------------------------------------------------------
func _break() -> void:
	_broke = true; _broke_at = _n
	match String(A.fault):
		"contact":      # a car stands across the lane where the Porsche is
			var n: Node3D = main._traffic_car("sedan", 7); n.position = main.car.position + main.car.basis.z * -1.5; main._traffic["planted"] = n
			main.director.now.traffic.append({"id": 0})
		"person": core._last.people.append({"id": 1, "at": Vector3(_was.x, _was.y, _was.z), "dir": Vector2.RIGHT, "count": 1, "seed": 1, "walking": false})
		"hole": var L: int = core.sim.path[0].size() - 1; core.sim.route = PackedInt32Array([core.sim.route[core.sim.ridx]]); core.sim.ridx = 0; core.path = PackedInt32Array(); core.sim.path[0].resize(mini(L + 1, core.sim.pi[0] + 1))
		"camera": main.cam.side = -3.0; main.cam.make_room = false; var v: Node3D = main._traffic_car("van", 7); v.transform = main.car.transform.translated_local(Vector3(-2.6, 0, 6)); main._traffic["planted"] = v
		"jump": core.sim.odo[0] += 6.0
		"stop": core.speed_choice = 0.0; core.sim.still[0] = 0.0; core.sim.v[0] = 0.0; _still = 299.0; _me = {}
		"error": printerr("P992 ERROR made on purpose by tests/lap.gd"); _finish()
