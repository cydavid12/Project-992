extends SceneTree
## The people of a street, without a picture: godot --headless --path Runtime/app -s tests/crowd.gd   (needs the baked people: Runtime/cast/install.sh)
var bad := 0; var n := 0
func ok(c: bool, what: String) -> void:
	n += 1
	if not c: bad += 1; print("FAIL ", what)
class Rig extends Node3D:
	var lamp_level := 1.0; var sun := DirectionalLight3D.new(); var moon := DirectionalLight3D.new()
class Main extends Node3D:
	var rig := Rig.new(); var cam := Camera3D.new(); var car := Node3D.new(); var origin := [0.0, 0.0, 0.0]
class Holder extends Node3D:
	var people: Node3D

## core/shadow_plan.gd reads the crowd's rows: everybody's shadow in one draw call, for the sun and for the lamps.
func _shadow(p: Node3D) -> void:
	if not ResourceLoader.exists("res://light/contact.gd"): print("P992 crowd: the light is not plugged in, shadows NOT tested"); return
	var m := Main.new(); root.add_child(m); for q: Node in [m.rig, m.cam, m.car]: m.add_child(q)
	m.rig.add_child(m.rig.sun); m.rig.add_child(m.rig.moon); m.rig.sun.shadow_enabled = true; m.rig.sun.rotation.x = -0.9; root.remove_child(p); var h := Holder.new(); h.name = "Cast"; h.people = p; h.add_child(p); m.add_child(h)
	var S: GDScript = load("res://cast/street_sample.gd"); m.cam.position = Vector3(0, 1.9, 5.0); m.cam.current = true; p.step(0.033, S.ctx(0.0, m.cam.position, 16.0, true)); p.step(0.033, S.ctx(0.0, m.cam.position, 16.0))
	var s: Node = load("res://core/shadow_plan.gd").new(); s.set_process(false); s.main = m; s._people(s.TABLE.high); var sun: MultiMeshInstance3D = s._sun_mm[0]; var lamp: MultiMeshInstance3D = s._lamp_mm[0]
	ok(s._sun_mm.size() == 1 and sun.multimesh.visible_instance_count > 5 and lamp.multimesh.visible_instance_count > 1, "one shadow mesh each for sun (%d people) and lamps (%d)" % [sun.multimesh.visible_instance_count, lamp.multimesh.visible_instance_count]); s.free(); m.queue_free()

func _init() -> void: _run.call_deferred()

func _run() -> void:
	if not ResourceLoader.exists("res://cast/assets/people_folk.res"): print("P992 crowd: the people are not baked, NOT tested"); quit(2); return
	var S: GDScript = load("res://cast/street_sample.gd"); var dir := OS.get_cache_dir().path_join("p992-crowd"); S.write(dir); var p: Node3D = load("res://cast/people.gd").new(); root.add_child(p); p.open(dir, 5); p.dress(28.0); p.density = 1.0; var c: Node3D = p.crowd
	var z := 60.0; var jumps := 0; var moved := 0; var clash := 0; var primed := 0; var old := {}; var slide := 0.0; var walk := 0.0; var dogs := 0; var kids := 0; var bags := 0; var most := 0; var spent := 0
	var inside := 0; var folk := 0
	for f in 900:                                                       # 30 seconds at 6 m/s
		z -= 6.0 / 30.0; var t := Time.get_ticks_usec(); p.step(1.0 / 30.0, S.ctx(z, Vector3(0, 1.9, z + 5.0), 16.0, f == 0)); spent += Time.get_ticks_usec() - t; var now := {}; most = maxi(most, p.walkers.size() + p.still.size())
		for l in c.lists.size():
			var d: Object = c.lists[l]
			if d.thing or d == c._feet: continue
			for k: int in d.slots:
				var o: int = d.slots[k] * 16; var q: PackedFloat32Array = d.buf; var at := Vector3(q[o + 3], q[o + 7], q[o + 11]); var hidden := fposmod(q[o + 15], 1.0) > 0.25; now[Vector2i(l, d.slots[k])] = [k, at, hidden, int(q[o + 15])]
		for r: Vector2i in now:                                         # what the engine compares: the same row, one frame before
			var a: Array = now[r]; var b: Array = old.get(r, []); primed += int(a[2])
			if a[2] or f == 0: continue
			var seen: bool = (a[1] as Vector3).distance_to(Vector3(0, 1.9, z + 5.0)) < 100.0 and a[1].z < z + 6.0
			if b.is_empty() or b[0] != a[0]:
				jumps += int(seen)
				if seen and OS.has_environment("WHO"): print(f, " ", a, " ", b, " list ", r, " level ", c.lists[r.x].level)
			elif (a[1] as Vector3).distance_to(b[1]) > 0.35: moved += 1; if OS.has_environment("WHO"): print("moved ", f, " ", a, " ", b, " ", p.walkers.filter(func(w: Dictionary) -> bool: return w.get("id", 0) == a[0]).map(func(w: Dictionary) -> Array: return [w.clip, w.v, w.side, w.s, w.walk]))
		old = now
		if f % 15 == 0:                                                 # who stands in whom: middles less than 0.36 m apart (the whole city: tests/pairs.gd)
			var who: Array = (p.walkers + p.still).map(func(q: Dictionary) -> Vector2: return Vector2(q.p.x, q.p.z)); folk += who.size()
			for i in who.size(): for j in range(i + 1, who.size()): inside += int((who[i] as Vector2).distance_to(who[j]) < 0.36)
	ok(inside * 100 < folk, "people walk past each other, not through (%.1f pairs in a thousand)" % (1000.0 * inside / maxf(folk, 1)))
	ok(jumps == 0, "nobody before us within 100 m is drawn from a row that was somebody else's a frame before (%d)" % jumps); ok(moved == 0, "nobody jumps (%d)" % moved); ok(primed > 20, "a change of level fills the new row first (%d)" % primed)
	for w: Dictionary in p.walkers: dogs += int(w.has("dog")); bags += int(w.bag > 0); kids += int(c.bodies[w.body].kind == "child")
	# the free strip of export/ways.py: narrow on line 0 to 0.2 m, closed to one side; nobody leaves it, whoever walks abreast falls behind; at the end one steps straight to line 1
	var keep_w: PackedByteArray = p._w.duplicate(); var keep_l: PackedInt32Array = p._link.duplicate(); var out := 0; var hops := 0; var bent := 0; var jump := 0; p.walkers = []
	for i in p._len[0]: p._w[i * 2] = 0; p._w[i * 2 + 1] = 20
	for i in p._len[1]: p._w[(p._from[1] + i) * 2] = 30; p._w[(p._from[1] + i) * 2 + 1] = 30
	p._link[3] = 1; p._link[4] = p._len[1] - 1; p._link[5] = -1
	for i in 40: p._spawn(0, 306.0 + i * 0.3)
	for f in 600:
		for w: Dictionary in p.walkers:
			var b: Vector3 = w.p; p._walk(w, 1.0 / 30.0, Vector3.ZERO, Vector3(0, 1.9, 0), false); var q: Vector3 = w.p; var mid: float = p._p[p._from[w.walk]].x; jump += int(q.distance_to(b) > 0.16)
			if w.hop > 0.0: hops += 1; bent += int(absf((w.to - w.off).cross(q - w.off).length() / maxf(w.long, 0.01)) > 0.01)
			else: out += int(absf(q.x - mid) > (0.21 if w.walk == 0 else 0.31))
	c.flush(); ok(out == 0 and jump == 0 and hops > 50 and bent == 0, "people keep to the free strip and step straight from line to line (%d outside, %d jumps, %d steps, %d of them bent)" % [out, jump, hops, bent]); p._w = keep_w; p._link = keep_l
	for i in 400:                                                       # rules of the groups
		p.walkers = []; p._dogs = 0.1; p._spawn(0, 100.0)
		if p.walkers.size() == 1 and c.bodies[p.walkers[0].body].kind == "child": clash += 1
	ok(clash == 0, "no child walks alone"); ok(most > 60, "a busy street has people (%d)" % most)
	var little := 0; var all := 0; var lone := 0; var ran := 0; var pace := [99.0, 0.0]; var beat := [999.0, 0.0]; p._out = []
	for day in 2:                                                        # 1600 parties by day on Ocean Drive, 400 in the early morning
		p.walkers = []; p._ways("ocean", 13.0 if day == 0 else 7.5, false)
		for i in (400 if day else 1600):
			p.walkers = []; p._spawn(0, 100.0); var grown: Array = p.walkers.filter(func(w: Dictionary) -> bool: return c.bodies[w.body].kind == "adult"); if day == 0: all += p.walkers.size(); little += p.walkers.size() - grown.size()
			for w: Dictionary in p.walkers:
				if c.bodies[w.body].kind == "child" and grown.all(func(q: Dictionary) -> bool: return (q.p as Vector3).distance_to(w.p) > 1.5 or q.dir != w.dir or q.v != w.v): lone += 1
				if w.clip == "jog": ran += day; pace = [minf(pace[0], w.v), maxf(pace[1], w.v)]; var f: float = w.v * c.track(w.body, "jog", w.col).z * 120.0; beat = [minf(beat[0], f), maxf(beat[1], f)]; if f < 140.0 and OS.has_environment("WHO"): print("beat ", f, " ", c.bodies[w.body].name, " ", w.v, " ", c.track(w.body, "jog", w.col))
	ok(little > all * 0.05 and little < all * 0.08 and lone == 0, "children on Ocean Drive by day: %.1f %% of %d, %d without a grown-up" % [100.0 * little / all, all, lone])
	ok(ran > 20 and ran < 90 and pace[0] >= 2.69 and pace[1] <= 3.31 and beat[0] > 145.0 and beat[1] < 186.0, "joggers of 400 parties in the morning: %d, %.1f to %.1f m/s, %.0f to %.0f steps a minute" % [ran, pace[0], pace[1], beat[0], beat[1]])
	print("children %.1f %%, joggers %d of 400 at %.2f to %.2f m/s, %.0f to %.0f steps a minute" % [100.0 * little / all, ran, pace[0], pace[1], beat[0], beat[1]])
	var looks := {}; for i in 400: var b: Vector2i = p._body(); looks[b] = 1
	ok(looks.size() > 170, "of 400 people more than 170 look different (%d)" % looks.size())
	for i in c.bodies.size():                                          # the step fits the way: a paw or sole on the ground moves back as fast as the person moves on
		var b: Dictionary = c.bodies[i]; var k: Dictionary = b.clips.walk_walk; walk = maxf(walk, float(k.stride) / float(b.height)); slide = maxf(slide, 1.0 / maxf(float(k.stride), 0.01))
	ok(walk < 2.0 and slide < 2.0, "strides are believable (%.2f of the height at most)" % walk)
	_shadow(p)
	print("P992 crowd: %d checks, %d failed; at most %d people, now %d walkers (%d with a dog, %d with a bag, %d children) and %d standing or sitting; %.2f ms a frame headless" % [n, bad, most, p.walkers.size(), dogs, bags, kids, p.still.size(), spent / 900000.0]); quit(1 if bad else 0)
