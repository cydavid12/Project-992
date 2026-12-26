extends SceneTree
## The people of a street, without a picture: godot --headless --path Runtime/app -s tests/crowd.gd   (needs the baked people: Runtime/cast/install.sh)
var bad := 0; var n := 0
func ok(c: bool, what: String) -> void:
	n += 1
	if not c: bad += 1; print("FAIL ", what)
func _init() -> void: _run.call_deferred()

func _run() -> void:
	if not ResourceLoader.exists("res://cast/assets/people_folk.res"): print("P992 crowd: the people are not baked, NOT tested"); quit(2); return
	var S: GDScript = load("res://cast/street_sample.gd"); var dir := OS.get_cache_dir().path_join("p992-crowd"); S.write(dir); var p: Node3D = load("res://cast/people.gd").new(); root.add_child(p); p.open(dir, 5); p.dress(28.0); p.density = 1.0; var c: Node3D = p.crowd
	var z := 60.0; var jumps := 0; var moved := 0; var clash := 0; var primed := 0; var old := {}; var slide := 0.0; var walk := 0.0; var dogs := 0; var kids := 0; var bags := 0; var most := 0; var spent := 0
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
			elif (a[1] as Vector3).distance_to(b[1]) > 0.35: moved += 1
		old = now
	ok(jumps == 0, "nobody before us within 100 m is drawn from a row that was somebody else's a frame before (%d)" % jumps); ok(moved == 0, "nobody jumps (%d)" % moved); ok(primed > 20, "a change of level fills the new row first (%d)" % primed)
	for w: Dictionary in p.walkers: dogs += int(w.has("dog")); bags += int(w.bag > 0); kids += int(c.bodies[w.body].kind == "child")
	for i in 400:                                                       # rules of the groups
		p.walkers = []; p._dogs = 0.1; p._spawn(0, 100.0)
		if p.walkers.size() == 1 and c.bodies[p.walkers[0].body].kind == "child": clash += 1
	ok(clash == 0, "no child walks alone"); ok(most > 60, "a busy street has people (%d)" % most)
	var looks := {}; for i in 400: var b: Vector2i = p._body(); looks[b] = 1
	ok(looks.size() > 170, "of 400 people more than 170 look different (%d)" % looks.size())
	for i in c.bodies.size():                                          # the step fits the way: a paw or sole on the ground moves back as fast as the person moves on
		var b: Dictionary = c.bodies[i]; var k: Dictionary = b.clips.walk_walk; walk = maxf(walk, float(k.stride) / float(b.height)); slide = maxf(slide, 1.0 / maxf(float(k.stride), 0.01))
	ok(walk < 2.0 and slide < 2.0, "strides are believable (%.2f of the height at most)" % walk)
	print("P992 crowd: %d checks, %d failed; at most %d people, now %d walkers (%d with a dog, %d with a bag, %d children) and %d standing or sitting; %.2f ms a frame headless" % [n, bad, most, p.walkers.size(), dogs, bags, kids, p.still.size(), spent / 900000.0]); quit(1 if bad else 0)
