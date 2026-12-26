extends "res://tests/events_play.gd"
## The solid world on the roads of the real city, with its traffic and parked cars, without drawing. Needs what events_play.gd needs, and cache/worlds/miami/solids.p9s (Runtime/worldgen/wg_solids.py miami).
##   godot --headless --path Runtime/app -s tests/solid_city.gd -- [--km=2,9.4,..] [--s=40] [--trace]
## What it asks: does the Porsche ever touch a solid; does any car in sight stand in one; which cars were stopped by one; what it costs a picture.
const Lap := preload("res://tests/lap.gd")
var us: Array = []; var tick_us: Array = []; var stopped := {}; var stands_in := {}; var touched := {}; var most := 0; var fewest := 1 << 30; var seen := 0; var drove := {}

func run() -> void:
	var a := {}; for q in OS.get_cmdline_user_args(): a[q.trim_prefix("--").get_slice("=", 0)] = q.get_slice("=", 1)
	trace = a.has("trace"); var kms: Array = Array(String(a.get("km", "0.4,1.8,3.0,5.8,9.4,10.9,12.6,16.0,19.9,22.0,25.0,28.0")).split(","))
	for f in ResourceLoader.list_directory("res://vehicle/assets/traffic"): if f.ends_with(".glb"): TrafficCar.prepare(f.get_basename())
	m = Stage.new(); root.add_child(m); m.add_child(m.cam); m.add_child(m.car); m.cam.current = true
	var src := WorldSource.new(); src.dir = ProjectSettings.globalize_path("res://").path_join("../../cache/worlds/miami"); m.tiles.source = src
	cast = Cast.new(); cast.main = m; cast.quiet = true; m.add_child(cast); cast.set_process(false)
	for k: String in kms: await stretch(float(k), float(a.get("s", "40")))
	print("solid_city: %d stretches, %d looks at a car, solids round the Porsche %d to %d" % [kms.size(), seen, fewest, most])
	ok(touched.is_empty(), "the Porsche touches nothing solid %s" % [touched.values()])
	ok(stands_in.size() * 200 <= seen, "cars in sight that stand in something solid: %d" % stands_in.size()); for k: Variant in stands_in: print("    ", stands_in[k])
	for k: String in drove: ok(drove[k][0] == drove[k][1], "driven at 15 m/s against %d of the city's own %ss: %d stopped or turned aside" % [drove[k][1], k, drove[k][0]])
	print("cars stopped by something solid: %d" % stopped.size()); for k: Variant in stopped: print("    ", stopped[k])
	us.sort(); print("a picture's share for putting solids in and out: middle %.3f ms, 99 of 100 under %.3f, worst %.3f" % [us[us.size() / 2] / 1000.0, us[int(us.size() * 0.99)] / 1000.0, us[-1] / 1000.0])
	ok(us[int(us.size() * 0.95)] < 300, "95 of 100 pictures under 0.3 ms")
	ok(fewest > 50, "never without solids")
	print("solid_city: ", "all passed" if bad == 0 else "%d FAILED" % bad); m.free(); await process_frame; quit(1 if bad else 0)

func ok(c: bool, what: String) -> void: print("PASS " if c else "FAIL ", what); bad += int(not c)

func stretch(km: float, secs: float) -> void:
	start("x", km); var core: Object = m.director.core; var s: Object = core.solids
	if core.solid_tiles.rows.is_empty(): print("FAIL no cache/worlds/miami/solids.p9s"); quit(1); return
	var n := 0; while core.solid_tiles.waiting() > 0 or n < 20: frame(); n += 1
	for id in range(0, s._ax.size(), 97):                       # a saloon that has lost its road, against every 97th thing that stands here
		if s._on[id] == 0: continue
		var x: float = (s._ax[id] + s._bx[id]) * 0.5 if s._sh[id] == 1 else s._ax[id]; var z: float = (s._az[id] + s._bz[id]) * 0.5 if s._sh[id] == 1 else s._az[id]
		var from := Vector2(s._az[id] - s._bz[id], s._bx[id] - s._ax[id]).normalized() if s._sh[id] == 1 and s._ax[id] != s._bx[id] else Vector2(1, 0)
		var b := {"x": x - from.x * 6.0, "z": z - from.y * 6.0, "y": s._y[id], "yaw": atan2(-from.x, -from.y), "vx": from.x * 15.0, "vz": from.y * 15.0, "w": 0.0, "length": 4.6, "width": 1.85, "mass": 1550.0, "crumple": 0.0}
		if not s.apart(b): continue                                  # no room to start from here
		for u in 30: s.sweep(b, STEP)
		var g: Array = drove.get_or_add(s._kind[id], [0, 0]); g[1] += 1; var good: bool = b.crumple > 0.0 and (s.apart(b) or Vector2(b.vx, b.vz).length() < 0.5 and (b.x - x) * from.x + (b.z - z) * from.y < -1.0);      # aside, or wedged in a corner in front of it g[0] += int(good)
		if not good: print("  not stopped: ", s._kind[id], " r ", s._r[id], " height ", s._top[id] - s._y[id], " crumple ", b.crumple, " apart ", s.apart(b), " end ", [snappedf(b.x - x, 0.01), snappedf(b.z - z, 0.01), snappedf(b.vx, 0.1), snappedf(b.vz, 0.1)])
	for i in int(secs / STEP):
		if i % 30 == 0: await process_frame
		frame(); us.append(core.solid_tiles.last_us); most = maxi(most, s.count()); fewest = mini(fewest, s.count())
		if i % 5: continue
		var e: Dictionary = m.director.ego(); var here := Vector2(e.x, e.z)
		var d: Dictionary = s.nearest_ahead(here, Vector2(-sin(e.yaw), -cos(e.yaw)), 2.3, 0.95, e.y)
		if not d.is_empty(): touched["%s %.0f %.0f" % [d.kind, d.x, d.z]] = "km %.2f %s at %.1f %.1f" % [km, d.kind, d.x, d.z]
		for t: Dictionary in m.director.now.traffic:
			var f: Vector3 = -t.pose.basis.z; var at: Vector3 = t.pose.origin + f * core.sim.ln[t.id] * 0.28
			if Vector2(at.x, at.z).distance_to(here) > 160.0: continue
			seen += 1
			var box := {"x": at.x, "z": at.z, "y": at.y, "yaw": atan2(-f.x, -f.z), "length": core.sim.ln[t.id], "width": core.sim.wd[t.id]}
			s._cy = at.y; s._gather(at.x - 8.0, at.z - 8.0, at.x + 8.0, at.z + 8.0)
			for q in s._cn:
				var deep: float = s._pen_vec(box, s._cand[q]).z; var id: int = s._cand[q]
				if deep > 0.05: var k := "%d.%d %s" % [t.id, t.born, s._kind[id]]; if not stands_in.has(k) or stands_in[k][1] < deep: stands_in[k] = ["km %.1f %s in %s" % [km, t.kind, s._kind[id]], snappedf(deep, 0.01), "park %.1f leave %.1f latq %.2f" % [core.sim.park[t.id], core.sim.leave[t.id], core.sim.latq[t.id]], snappedf(at.x, 0.1), snappedf(at.z, 0.1), snappedf(at.y, 0.1)]
			if s.holding(t.id): var k2 := "%d.%d" % [t.id, t.born]; if not stopped.has(k2): stopped[k2] = "km %.1f %s, park %.1f leave %.1f latq %.2f, %.0f m away" % [km, t.kind, core.sim.park[t.id], core.sim.leave[t.id], core.sim.latq[t.id], Vector2(at.x, at.z).distance_to(here)]
