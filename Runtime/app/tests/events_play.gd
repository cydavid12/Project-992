extends SceneTree
## Plays every special moment of Miami by hand, one after the other, on the real road graph with real traffic, the real cast and the chase camera, without drawing.
##   godot --headless --path Runtime/app -s tests/events_play.gd -- [--part=1/4] [--only=id,id] [--trace] [--scan=<file>] [--ears]
##   --ears: what venue/sound.gd hears of it: loudest moment (dB against its loop), nearest siren, highest and lowest pitch of the Doppler
##   --scan writes cast/spots/miami.json anew: metres of the drive where each kind of scene has room. Needed after every new drive or city (10 s). --scan-if-stale=<file>: only when the file belongs to another drive.
## Needs director/graphs/miami.p9g (or cache/director), cast/assets, vehicle/assets/traffic; with cache/worlds/miami/cast.p9ca also roofs, water and pavements of the real city.
## For each: did it begin, how far off, how long and how big was it in the picture (2940 x 1912, houses in the way counted by their roof edges), did it end by itself, is everything taken away,
## how near did any part of it come to the Porsche, and did the Porsche have to stand behind it.
const STEP := 1.0 / 30.0
const READABLE := 40.0      # pixels of 2940: about what a coin is at arm's length on the desktop
const WIDE := 2940.0; const HIGH := 1912.0
const NIGHT := ["neon_wave", "heat_lightning", "meteor", "meteor_shower", "new_year_fireworks", "halloween_lights", "holiday_lights", "headlamp_flash", "helicopter_light", "fireworks_bay", "drone_show_bay", "birthday_drones", "searchlights", "car_meet", "underglow_pass"]
const DATES := {"heat_lightning": "2026-07-10", "new_year_fireworks": "2026-01-01", "halloween_lights": "2026-10-30", "holiday_lights": "2026-12-18", "meteor_shower": "2026-08-12", "waterspout": "2026-07-10"}
const HOURS := {"new_year_fireworks": 0.05, "partial_rainbow": 18.3, "rocket_launch": 19.0, "fishing_boat_home": 7.5, "cyclists_pack": 8.0}
const BRIEF := {"meteor": 0.7, "meteor_shower": 1.5, "police_crosses": 1.5, "dolphins": 1.2}      # seconds that are enough; else 2.5
class Rig:
	var sun_dir := Vector3.UP
	var night := 0.0
class Tiles:
	var source: Object
class Opt:
	func num(_k: String, d := 0.0) -> float: return d
	func has(_k: String) -> bool: return false
	func text(_k: String, d := "") -> String: return d
## What cast.gd reads of main.gd, and nothing else.
class Stage extends Node3D:
	var director: Node; var slug := "miami"; var elapsed := 0.0; var opt := Opt.new(); var weather_fixed := {}; var origin := PackedFloat64Array([0.0, 0.0, 0.0]); var cam := ChaseCamera.new(); var rig := Rig.new(); var place := {"sea_level": 0.0}; var preset_name := "high"; var tiles := Tiles.new(); var _traffic := {}; var civil := 0.0; var car := Node3D.new()
	func _clock() -> Dictionary: return {"civil_unix": civil, "second_of_day": fposmod(civil, 86400.0), "night": rig.night}
var hours := -1.0                        # another hour than the list says (tests that build on this one)
var ears: Node; var heard := {}
var bad := 0; var m: Stage; var cast: Cast; var trace := false; var worst := 0.0

func _init() -> void: run.call_deferred()

func run() -> void:
	var a := {}; for q in OS.get_cmdline_user_args(): a[q.trim_prefix("--").get_slice("=", 0)] = q.get_slice("=", 1)
	trace = a.has("trace"); var list: Array = JSON.parse_string(FileAccess.get_file_as_string("res://director/events.json")).events.filter(func(e: Dictionary) -> bool: return e.place in ["*", "miami"]).map(func(e: Dictionary) -> String: return e.id)
	if a.has("only"): list = Array(String(a.only).split(","))
	elif a.has("part"): var i := int(a.part.get_slice("/", 0)) - 1; var n := int(a.part.get_slice("/", 1)); list = range(list.size()).filter(func(k: int) -> bool: return k % n == i).map(func(k: int) -> String: return list[k])
	for f in ResourceLoader.list_directory("res://vehicle/assets/traffic"): if f.ends_with(".glb"): TrafficCar.prepare(f.get_basename())      # as main.gd does
	var warm := TrafficCar.new(); root.add_child(warm); warm.queue_free()                       # and its first ordinary car
	CastFx.Points.watch = true; m = Stage.new(); root.add_child(m); m.add_child(m.cam); m.add_child(m.car); m.cam.current = true
	var world := ProjectSettings.globalize_path("res://").path_join("../../cache/worlds/miami"); var src := WorldSource.new(); src.dir = world; m.tiles.source = src
	print("events_play: ", list.size(), " events, roofs and water ", "of the real city" if FileAccess.file_exists(world.path_join("cast.p9ca")) else "MISSING")
	if a.has("ears"): ears = load("res://venue/sound.gd").new(); ears.main = m; m.add_child(ears)
	cast = Cast.new(); cast.main = m; cast.quiet = true; m.add_child(cast); cast.set_process(false)
	start("x", 4.0); for i in 30: frame()
	if a.has("scan-if-stale"):                          # tools/plug_in.sh: a new drive needs its places anew
		var now := str(hash(cast.events._line)); var is_: Variant = JSON.parse_string(FileAccess.get_file_as_string(a["scan-if-stale"])) if FileAccess.file_exists(a["scan-if-stale"]) else null
		if is_ is Dictionary and is_.get("line", "") == now: print("places of the events: belong to this drive"); quit(); return
		a.scan = a["scan-if-stale"]; print("places of the events: made anew for this drive")
	if a.has("scan"): var f := FileAccess.open(a.scan, FileAccess.WRITE); f.store_string(JSON.stringify(cast.events.scan("miami"))); f.close(); quit(); return
	for id: String in list: await one(id)
	print("events_play: ", list.size(), " played, ", "all passed" if bad == 0 else "%d FAILED" % bad); m.free(); await process_frame; quit(1 if bad else 0)

func start(id: String, km: float) -> void:
	if m.director: m.director.free()
	var day: String = DATES.get(id, "2026-06-12"); var hour: float = hours if hours >= 0.0 else HOURS.get(id, 22.0 if id in NIGHT else 14.0); m.civil = Time.get_unix_time_from_datetime_string(day + "T00:00:00") + hour * 3600.0
	m.director = load("res://director/director.gd").new(); m.add_child(m.director)
	if not m.director.setup({"slug": "miami", "world_dir": "", "seed": 11, "civil_unix": m.civil}): print("FAIL no drive: ", m.director.failed); quit(1); return
	if not "--no-solids" in OS.get_cmdline_user_args(): m.director.core.solid_tiles.open(ProjectSettings.globalize_path("res://").path_join("../../cache/worlds/miami/solids.p9s"))      # trunks, posts, walls and houses of the real city, when it is built here
	var core: Object = m.director.core; core.events.next_t = 1e18; var way := SetPath.of(core); var at := way.at_km(km); var st: Dictionary = m.director.save_state(); st.edge = at.edge; st.s = at.s; st.path_i = at.i; m.director.load_state(st); core = m.director.core; core.events.next_t = 1e18; core.events.active.clear()
	m.weather_fixed = {"cloud": 0.3, "rain": 0.0, "wetness": 0.3 if id == "partial_rainbow" else 0.0, "state": "clear", "wind_x": 4.0, "wind_z": 1.0, "temperature": 27.0}
	var e: Dictionary = m.director.ego(); m.origin = PackedFloat64Array([snappedf(e.x, 256.0), 0.0, snappedf(e.z, 256.0)]); m.cam.cut(); cast._world = "?"

func frame(dt := STEP) -> void:
	plans(); m.elapsed += dt; m.civil += dt; m.director.step(dt, m._clock()); var e: Dictionary = m.director.ego(); var s: Dictionary = m.director.core.sky.sun
	m.rig.sun_dir = s.dir; m.rig.night = smoothstep(0.05, -0.12, s.dir.y); m.car.transform = Transform3D(Basis.from_euler(Vector3(e.pitch, e.yaw, e.roll)), Vector3(e.x - m.origin[0], e.y - m.origin[1], e.z - m.origin[2])); m.cam.follow(m.car.transform, e.speed, e.accel, dt); var t := Time.get_ticks_usec(); cast._process(dt); worst = maxf(worst, (Time.get_ticks_usec() - t) / 1000.0)
	if ears: listen()

## An accident is worked out on a worker thread while everybody drives on for 0.8 s. Here time does not run by the clock, and this machine is shared: the picture waits for the thread. How long it took: `thought`.
var thought := PackedInt32Array()
func plans() -> void:
	for s: Dictionary in cast.events._on.values():
		if s.do != "wreck" or not is_instance_valid(s.scene) or s.scene.state != "plan" or s.scene._job < 0: continue
		var t := Time.get_ticks_msec(); while not WorkerThreadPool.is_task_completed(s.scene._job): OS.delay_msec(1)
		thought.append(Time.get_ticks_msec() - t)

## Kilometres where this kind of scene has its place, spread over the drive.
func spots(id: String) -> Array:
	var ev: CastEvents = cast.events; var out := []; var f := "res://cast/spots/miami.json"; var found: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(f)).stretches if FileAccess.file_exists(f) else {}; var gates: Array = []
	for e: Dictionary in m.director.core.events.all: if e.id == id: gates = e.get("metres", [])
	var long := int(SetPath.of(m.director.core).length); var within := func(x: int, q: Array) -> bool: var o := long if q[0] < 0 else 0; return x >= q[0] + o and x <= q[1] + o      # below zero: before the end of the drive
	for x in range(300, long - 40, 100):
		var good: bool = gates.is_empty() or gates.any(func(q: Array) -> bool: return within.call(x, q))
		if good: good = CastEvents.fits(id, found, x + 160.0)
		if good: var l: Array = CastEvents.SPOTS.miami.get(id, []); good = l.is_empty() or l.any(func(q: Array) -> bool: return within.call(x, q))
		if good: out.append(x / 1000.0)
	if id in ["holiday_lights", "halloween_lights"]: return [10.9, (long - 2440) / 1000.0, 13.5]
	if out.is_empty(): return [4.2]
	return [0.15, 0.5, 0.8, 0.35].map(func(u: float) -> float: return out[int(u * (out.size() - 1))])

func one(id: String) -> void:
	if id in ["fireworks_bay", "new_year_fireworks", "heat_lightning", "partial_rainbow"]: print("---- %-24s drawn by cast/heavens.gd, which needs the real light: tests/sky_play.gd" % id); return
	var clock := Time.get_ticks_msec()
	start(id, 0.5); var places := spots(id); var tries := 0; var say := ""
	for km: float in places:
		tries += 1; start(id, km); for i in 240: frame()
		var core: Object = m.director.core; var ev: CastEvents = cast.events; ev.missed.clear(); worst = 0.0; var before := count(); var objects := Performance.get_monitor(Performance.OBJECT_NODE_COUNT); var x: Dictionary = core.events.play(id, core.local)
		if x.is_empty(): say = "no such event"; break
		heard = {}
		x.t1 = minf(x.t1, x.t0 + 150.0)                    # the lights of the feast days last ten minutes and more: here two and a half
		var can := ev.can(id); var began := -1.0; var s := {}; var seen := 0.0; var big := 0.0; var near := 1e9; var first := -1.0; var gap := 1e9; var stood := 0.0; var t := 0.0; var over := false; var v0: float = m.director.ego().speed
		var hit := 0.0; var strike := -1.0; var n := 0           # a wreck: seconds the bodies that strike are readable within 0.5 s before and 2 s after the first blow
		while t < (began + 420.0 if began >= 0.0 else 960.0):
			n += 1; if n % 30 == 0: await process_frame         # loading threads and freed nodes
			var dt := STEP; for k: String in ev._on: if ev._on[k].id == id and ev._on[k].get("wait", false) and ev._on[k].scene.state == "look": dt = 0.1      # quicker while an accident only looks for its place
			frame(dt); t += dt
			if began < 0.0:
				for k: String in ev._on: if ev._on[k].id == id and not ev._on[k].get("wait", false): began = t; s = ev._on[k]
				if began < 0.0:
					if ev.missed.has(id) and not ev._on.values().any(func(q: Dictionary) -> bool: return q.id == id) and not ev._pending.keys().any(func(k: String) -> bool: return k.begins_with(id + "@")): break
					continue
			var on := false; for k: String in ev._on: on = on or ev._on[k].id == id
			if not on: over = true; break
			var l := look(s); if first < 0.0 and l[1] < 1e8: first = l[1]
			if l[0] >= READABLE: seen += STEP; big = maxf(big, l[0])
			if s.do == "wreck" and not s.scene.after: strike = s.scene.plan.first; hit += STEP if l[0] >= READABLE and absf(s.scene.t - strike - 0.75) < 1.25 else 0.0
			near = minf(near, l[1]); gap = minf(gap, gap_to(ev.guests)); if m.director.ego().speed < 0.3 and ev.guests.any(func(g: Dictionary) -> bool: return g.hazard and g.ahead_m > 0.0 and g.ahead_m < 25.0): stood += STEP
			if trace and int(t / STEP) % 30 == 0: print("   %5.1f s  %6.0f px  %6.0f m  v %.1f  gap %.1f  at %d" % [t - began, l[0], l[1], m.director.ego().speed, gap, ev.at_m])
		if began < 0.0: say = "%s (can: %s)" % [ev.missed.get(id, "never began"), can]; continue
		if ev.missed.has(id) and tries < places.size(): say = ev.missed[id]; continue      # it says so itself, and the director hears it: next place
		for i in 45: frame(); if i % 10 == 0: await process_frame
		var left := count() - before; var clean: bool = left <= 0 and ev.guests.filter(func(g: Dictionary) -> bool: return g.id != "bike").is_empty() and ev._pending.is_empty()
		var faults := PackedStringArray()
		if not over: faults.append("never ended")
		if not clean: faults.append("%d nodes left" % left)
		if gap < 0.35: faults.append("TOUCHED %.2f m" % gap)
		if strike >= 0.0 and hit < 1.5: faults.append("the blow itself in the picture for %.1f of 2.5 s" % hit)
		if stood > 61.0: faults.append("stood %.0f s" % stood)
		if seen < BRIEF.get(id, 2.5): faults.append("seen only %.1f s" % seen)
		if not faults.is_empty(): bad += 1
		print("%s %-24s km %5.2f, after %4.1f s, from %6.0f m, in the picture %5.1f of %5.1f s, up to %4.0f px, gap %s, stood %2.0f s, script %4.1f ms at worst%s%s" % ["FAIL" if not faults.is_empty() else "PASS", id, km, began, first, seen, t - began, big, "%.1f m" % gap if gap < 1e8 else "-", stood, worst, ", the blow %.1f of 2.5 s" % hit if strike >= 0.0 else "", "  <- " + ", ".join(faults) if not faults.is_empty() else ""])
		for h: String in heard: print("       heard %-16s loudest %5.1f dB, nearest %4.0f m, pitch %.3f to %.3f" % [h, linear_to_db(maxf(heard[h][0], 1e-5)), heard[h][1], heard[h][3], heard[h][2]])
		return
	bad += 1; print("FAIL %-24s did not begin at %s: %s" % [id, places, say])

## The loudest voice of each kind right now, as Godot will play it (its own distance law), and the shift of the pitch.
func listen() -> void:
	for b: Array in cast.events.bangs: var far: float = (b[2] as Vector3).distance_to(m.cam.global_position + Vector3(m.origin[0], m.origin[1], m.origin[2])); var h: Array = heard.get_or_add(b[0], [0.0, 9e9, 1.0, 1.0]); heard[b[0]] = [maxf(h[0], b[1] * clampf(45.0 / maxf(far, 1.0), 0.15, 1.2)), minf(h[1], far), 1.0, 1.0]
	ears._move(STEP); var here: Vector3 = m.cam.global_position
	for key: Variant in ears._movers:
		var q: Object = ears._movers[key]
		for x: Array in q.parts: var p: AudioStreamPlayer3D = x[0]; var d := p.global_position.distance_to(here); var g := p.volume_linear * minf(1.0, p.unit_size / maxf(d, 0.1)) * maxf(0.0, 1.0 - d / p.max_distance); var h: Array = heard.get_or_add(p.get_meta("id"), [0.0, 9e9, 0.0, 9.0]); heard[p.get_meta("id")] = [maxf(h[0], g), minf(h[1], d), maxf(h[2], q.shift), minf(h[3], q.shift)]

func count() -> int: return cast.events.find_children("*", "", true, false).size()

## [how wide or high the thing is in the picture, pixels (the biggest single one; for lights the whole figure), distance of the nearest part]. Outside the picture and behind houses counts nothing.
func look(s: Dictionary) -> Array:
	var best := 0.0; var near := 1e9; var k := WIDE * 0.5 / tan(deg_to_rad(m.cam.fov) * 0.5)
	for n: Variant in s.nodes:
		if not is_instance_valid(n) or not n is Node3D or not (n as Node3D).visible: continue
		var pts: Array = []; var size := 2.0; var node := n as Node3D; var figure := false
		if node is CastFx.Points: pts = lights(node); figure = true
		elif node is CastActor: pts = parts(node, s); figure = "flock" in String((node as CastActor).info.name) or "bats" in String((node as CastActor).info.name); var b: Array = (node as CastActor).info.box; size = maxf(maxf(float(b[1][0]) - float(b[0][0]), float(b[1][1]) - float(b[0][1])), float(b[1][2]) - float(b[0][2])) * node.scale.x if not s.do in ["pass", "sea", "crash", "cross"] else {"sea": 2.4, "pass": 1.2}.get(s.do, 4.5)
		elif node is CastCrash: size = 1.9; pts = strikers(node)
		elif node is TrafficCar: pts = [node.global_position + Vector3(0, 0.7, 0)]; size = 1.9
		elif node is GPUParticles3D: pts = [node.global_position + Vector3(0, 1, 0)]; var q: Vector2 = ((node as GPUParticles3D).draw_pass_1 as QuadMesh).size; size = maxf(q.x, 1.0) if s.do != "bank" else 260.0
		elif node is CastSkyShow:
			figure = true
			for c: Node in node.get_children():
				if c is CastFx.Points: pts.append_array(lights(c))
				elif c is Node3D and not c is DirectionalLight3D: pts.append(m.cam.global_position - Vector3(m.car.basis.z.x, -0.1, m.car.basis.z.z) * 900.0); size = 60.0; figure = false
		elif node is MeshInstance3D: pts = [node.global_position]
		var inv := m.cam.global_transform.affine_inverse(); var lo := Vector2.INF; var hi := -Vector2.INF
		for p: Vector3 in pts:
			var d := p.distance_to(m.cam.global_position); near = minf(near, d)
			if not inside(p) or behind(p, d): continue
			if figure: var q := inv * p; var v := Vector2(q.x, q.y) / -q.z * k; lo = lo.min(v); hi = hi.max(v)
			else: best = maxf(best, size / d * k)
		if figure and hi.x > lo.x: best = maxf(best, maxf(maxf(hi.x - lo.x, hi.y - lo.y), 8.0))
	return [best, near]
## The cars that strike each other (not those that only drive by), and what stands there long after.
func strikers(c: CastCrash) -> Array:
	var out := []
	if c.plan == null or c.state != "play": return out
	for i in c.cars.size(): if c.cars[i].visible and (c.plan.cars[i].role != "by" or c.plan.cars[i].hit_t >= 0.0): out.append(c.cars[i].global_position + Vector3(0, 0.7, 0))
	return out
func lights(q: CastFx.Points) -> Array: return q.kept.values().filter(func(x: Array) -> bool: return x[1] > 0.01 and (x[2] as Color).get_luminance() > 0.01 and x[0].y > -500.0).map(func(x: Array) -> Vector3: return q.global_transform * (x[0] as Vector3))
func parts(a: CastActor, s: Dictionary) -> Array:
	if s.do != "pass" and s.do != "crash" and s.do != "cross": return [a.global_position + Vector3(0, 0.6, 0)]
	var out := []; var t := minf(float(s.t), a.seconds - 0.1); for i in mini((a.info.parts as Array).size(), 40): if a.shows(i, t): out.append(a.global_transform * a.where(i, t))
	if out.is_empty(): out.append(a.global_position)
	return out
func inside(p: Vector3) -> bool:
	var q := m.cam.global_transform.affine_inverse() * p; if q.z > -1.0: return false
	var k := tan(deg_to_rad(m.cam.fov) * 0.5); return absf(q.x / -q.z) < k and absf(q.y / -q.z) < k * HIGH / WIDE
func behind(p: Vector3, d: float) -> bool:           # a roof edge near the line of sight that stands higher than the line
	if d < 25.0: return false
	var eye := m.cam.global_position + Vector3(m.origin[0], m.origin[1], m.origin[2]); var w := p + Vector3(m.origin[0], m.origin[1], m.origin[2]); var f := Vector2(w.x - eye.x, w.z - eye.z); var l := f.length(); f /= l
	for q: Vector3 in near_roofs(eye):
		var v := Vector2(q.x - eye.x, q.z - eye.z); var u := v.dot(f)
		if u > 12.0 and u < l and absf(v.cross(f)) < 9.0 and q.y > lerpf(eye.y, w.y, u / l): return true
	return false
func near_roofs(eye: Vector3) -> Array: return Array(cast.events.roofs(eye.x, eye.z, 420.0)).map(func(i: int) -> Vector3: return cast.events._ledges[i])
## Air between the Porsche (4.6 x 1.95 m) and the nearest of the event's own things on the road, metres; negative: inside.
func gap_to(l: Array) -> float:
	var out := 1e9; var e: Dictionary = m.director.ego()
	for g: Dictionary in l:
		if g.id == "bike" or g.has("y") and absf(g.y - e.y) > 3.0: continue
		var a := box(e.x, e.z, e.yaw, 4.6, 1.95); var b := box(g.x, g.z, g.yaw, g.length, g.width); var d := 1e9
		if not Geometry2D.intersect_polygons(a, b).is_empty(): return -1.0
		for i in 4:
			for j in 4: d = minf(d, minf(a[i].distance_to(Geometry2D.get_closest_point_to_segment(a[i], b[j], b[(j + 1) % 4])), b[i].distance_to(Geometry2D.get_closest_point_to_segment(b[i], a[j], a[(j + 1) % 4]))))
		out = minf(out, d)
	return out
func box(x: float, z: float, yaw: float, l: float, w: float) -> PackedVector2Array:
	var f := Vector2(-sin(yaw), -cos(yaw)) * l * 0.5; var r := Vector2(-f.y, f.x).normalized() * w * 0.5; var c := Vector2(x, z); return PackedVector2Array([c + f + r, c + f - r, c - f - r, c - f + r])
