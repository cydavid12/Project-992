extends SceneTree
## Rare cars that stand at the kerb of the real road graph, by kind of street, all hours of a day: how many, and never a row of them.
##   godot --headless --path Runtime/app -s <repo>/Runtime/director/tests/rare_bays.gd      Needs director/graphs/miami.p9g.
func _init() -> void:
	var d: Node = load("res://director/director.gd").new(); root.add_child(d); var Rare: GDScript = load("res://director/rare.gd"); var bad := 0
	if not d.setup({"slug": "miami", "world_dir": "", "seed": 11, "civil_unix": 1781272800.0}): print("no graph: ", d.failed); quit(1); return
	for title: String in ["traffic_sim", "driven roads"]:
		var sim: Object = d.core.sim; var all := {}; var way := {}; for q: Variant in d.core.set_path if title == "driven roads" and "set_path" in d.core else []: way[q] = true
		if title == "driven roads" and way.is_empty(): continue
		var worst := {}
		for h in [1.5, 4.5, 7.5, 10.5, 13.5, 16.5, 19.5, 22.5]:
			sim.hour = h; var now := {}
			for e: int in sim.bays:
				if not way.is_empty() and not way.has(e): continue
				var k: String = sim._klass(e); var row := 0
				for n: int in sim.spaces(e):
					if not sim.taken(e, n): continue
					var c: Array = all.get_or_add(k, [0, 0, 0]); var o: Array = now.get_or_add(k, [0, 0]); c[0] += 1; o[0] += 1
					if Rare.KINDS.has(sim.parked_look(e, n)[0]): c[1] += 1; o[1] += 1; row += 1; c[2] = maxi(c[2], row)
					else: row = 0
			for k: String in now: if now[k][0] >= 40: worst[k] = maxf(worst.get(k, 0.0), float(now[k][1]) / now[k][0])
		for k: String in all:
			var share := float(all[k][1]) / maxf(all[k][0], 1); var want := 25.0 if k == "ocean" else 100.0; var good: bool = share < 1.35 / want and (share > 0.65 / want or k == "wynwood" or all[k][0] < 1500); bad += int(not good or all[k][2] > 1)
			print("%s %-14s %6d cars, one in %.0f is rare, at the worst hour one in %.0f, side by side at most %d" % ["PASS" if good and all[k][2] < 2 else "FAIL", k, all[k][0], 1.0 / maxf(share, 1e-6), 1.0 / maxf(worst.get(k, 0.0), 1e-6), all[k][2]])
	print("rare_bays.gd: ", "all passed" if bad == 0 else "%d FAILED" % bad); quit(1 if bad else 0)
