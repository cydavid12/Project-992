extends "res://tests/events_play.gd"
## People who stand in each other: the drive of the real city with its real people, without drawing. Counted as tests/walls.py counts it: pairs of drawn people less than 0.36 m apart,
## within 120 m of the Porsche, twice a second, for each thousand people. Also who is in whom, and what the people cost the processor.
##   godot --headless --path Runtime/app -s tests/pairs.gd -- [--stops=8] [--seconds=60] [--part=1/2] [--dt=0.0333] [--where]      Needs what events_play.gd needs. Fails above 10 in a thousand.
const TOO_NEAR := 0.36; const TIMES := [12.5, 17.67, 8.17, 21.5]
var pairs := {}; var many := 0; var looks := 0; var frames := 0; var where := {}; var hour_ := 12.0

func run() -> void:
	var a := {}; for q in OS.get_cmdline_user_args(): a[q.trim_prefix("--").get_slice("=", 0)] = q.get_slice("=", 1)
	var stops := int(a.get("stops", "8")); var secs := float(a.get("seconds", "60")); var list := range(stops)
	if a.has("part"): var i := int(a.part.get_slice("/", 0)) - 1; var of := int(a.part.get_slice("/", 1)); list = list.filter(func(k: int) -> bool: return k % of == i)
	m = Stage.new(); root.add_child(m); m.add_child(m.cam); m.add_child(m.car); m.cam.current = true
	var src := WorldSource.new(); src.dir = ProjectSettings.globalize_path("res://").path_join("../../cache/worlds/miami"); m.tiles.source = src
	cast = Cast.new(); cast.main = m; cast.quiet = true; m.add_child(cast); cast.set_process(false)
	for k: int in list:
		hour_ = TIMES[(k * 5 + k / 4) % 4]; start("pairs", (k + 0.35) * 29.9 / stops); var was := [total(), many]
		var dt := float(a.get("dt", "0.1"))
		for f in int(secs / dt):
			roll(dt); frames += 1
			if f % 30 == 0: await process_frame
			if f % maxi(int(0.5 / dt + 0.01), 1) == 0 and f * dt > 2.0: count_()
		print("km %5.2f at %5.2f h: %4.1f in a thousand, %3.0f people" % [(k + 0.35) * 29.9 / stops, hour_, 1000.0 * (total() - was[0]) / maxf(many - was[1], 1), (many - was[1]) / (secs * 2.0 - 4.0)])
	var keys := pairs.keys(); keys.sort_custom(func(x: String, y: String) -> bool: return pairs[x] > pairs[y]); var rate := 1000.0 * total() / maxf(many, 1)
	for k: String in keys: print("  %-22s %5d   %.1f in a thousand" % [k, pairs[k], 1000.0 * pairs[k] / maxf(many, 1)])
	if a.has("where"): var w := where.keys(); w.sort_custom(func(x: Variant, y: Variant) -> bool: return where[x] > where[y]); for x: Variant in w.slice(0, 12): print("  ", x, " ", where[x])
	print("pairs: %s %.1f in a thousand (%d people in %d looks), people %.3f ms a picture in the middle of %d, a tenth under %.3f (less disturbed by other work on the machine)" % ["PASS" if rate < 10.0 else "FAIL", rate, many, looks, cost(), frames, each[each.size() / 10] / 1000.0]); m.free(); await process_frame; quit(0 if rate < 10.0 else 1)

func start(id: String, km: float) -> void: hours = hour_; super(id, km)
func total() -> int: return pairs.values().reduce(func(x: int, y: int) -> int: return x + y, 0)
var each := PackedInt32Array()
func cost() -> float: each.sort(); return each[each.size() / 2] / 1000.0 if each.size() else 0.0
func roll(dt: float) -> void:
	m.elapsed += dt; m.civil += dt; m.director.step(dt, m._clock()); var e: Dictionary = m.director.ego(); m.rig.sun_dir = m.director.core.sky.sun.dir
	m.car.transform = Transform3D(Basis.from_euler(Vector3(e.pitch, e.yaw, e.roll)), Vector3(e.x - m.origin[0], e.y - m.origin[1], e.z - m.origin[2])); m.cam.follow(m.car.transform, e.speed, e.accel, dt); cast._process(dt)
	var t := Time.get_ticks_usec(); cast.people.step(dt, cast.ctx); each.append(Time.get_ticks_usec() - t)

func count_() -> void:
	looks += 1; var P: CastPeople = cast.people; var c: Node = P.crowd; var who := {}; var on := []; var eye: Vector3 = m.cam.global_position; var cell := {}
	for w: Dictionary in P.walkers: if w.has("id"): who[int(w.id)] = ["jogger" if w.has("home") else "walker", w]
	for s: Dictionary in P.still: if s.has("id"): who[int(s.id)] = ["sits" if s.sit else "stands", s]
	for l in c.lists:
		if l.thing or l == c._feet or not l.node.visible: continue
		for k: int in l.slots:
			var q: int = l.slots[k] * 16; var b: PackedFloat32Array = l.buf
			if k < 0 or l.seen[l.slots[k]] != l.now - 1 or fposmod(b[q + 15], 1.0) > 0.25: continue
			var p := Vector2(b[q + 3], b[q + 11])
			if p.distance_to(Vector2(m.car.position.x, m.car.position.z)) < 120.0: on.append([p, who.get(k, ["show" if k >= 0x40000000 and k < 0x44000000 else "crossing", {}])]); cell.get_or_add(Vector2i((p / 2.0).floor()), []).append(on.size() - 1)
	many += on.size()
	for i in on.size():
		var z := Vector2i((on[i][0] / 2.0).floor())
		for x in range(-1, 2): for y in range(-1, 2): for j: int in cell.get(z + Vector2i(x, y), []):
			if j > i and on[i][0].distance_to(on[j][0]) < TOO_NEAR:
				var n: Array = [on[i][1][0], on[j][1][0]]; n.sort(); var s: String = "%s in %s" % n
				if s == "walker in walker": var u: Dictionary = on[i][1][1]; var v: Dictionary = on[j][1][1]; s += ", own party" if u.get("party", u.v) == v.get("party", v.v) else ", steps" if u.hop > 0.0 or v.hop > 0.0 else ", other line" if u.walk != v.walk else ", meeting" if u.dir != v.dir  else ", overtaking"
				pairs[s] = int(pairs.get(s, 0)) + 1
				var at := Vector2i(((on[i][0] + Vector2(m.origin[0], m.origin[2])) / 8.0).floor()) * 8; where[[s, at]] = int(where.get([s, at], 0)) + 1
