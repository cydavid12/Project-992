extends SceneTree
## Every show of the sky (Runtime/cast/godot/heavens.gd, sky_plan.gd, skyshow.gd) played at 30 pictures a second without a picture: it starts, stands where it should, ends, leaves nothing behind. One line each, with its cost.
##   godot --headless --path Runtime/app -s tests/sky_play.gd      (needs the parts light and cast; about 20 seconds)
## In the running app itself, on the real drive (needs the road graph and the parts vehicle, cast, light), any day and weather:
##   godot --headless --path Runtime/app -s tests/sky_play.gd -- --endurance --world=miami --step=0.0333 --time=2027-07-04T21:02 --weather=clear      (or --weather=storm)
const DT := 1.0 / 30.0
class Seen extends CastFx.Points:              # remembers where points were put: without a picture the MultiMesh does not
	var at := PackedVector3Array()
	func put(i: int, p: Vector3, _size: float, _c: Color) -> void: at[i] = p
class Fake extends Node3D:                      # what the sky needs of the app
	var rig: Node3D; var ocean: Node3D; var slug := "miami"
var bad := 0; var n := 0; var m: Fake; var sky: Node3D; var P: GDScript; var why := ""
var at := Vector3(1150.0, 4.0, 640.0); var fwd := Vector2(-0.97, -0.24).normalized()      # on the causeway, looking at downtown
var peak := [0, 0]                              # most draw calls and triangles while a show ran

func ok(c: bool, what: String) -> void: if not c: why += ("; " if why != "" else "") + what
func line(name: String, text: String) -> void:
	n += 1; if why != "": bad += 1
	print("%-4s %-18s %s%s" % ["ok" if why == "" else "FAIL", name, text, "" if why == "" else "   NOT: " + why]); why = ""; peak = [0, 0]

## What is drawn now: [draw calls, triangles].
func drawn() -> Array:
	var a := [0, 0]
	for g: Node in sky.find_children("*", "GeometryInstance3D", true, false):
		if not (g as Node3D).is_visible_in_tree(): continue
		if g is MultiMeshInstance3D:
			var k: int = g.multimesh.visible_instance_count; k = g.multimesh.instance_count if k < 0 else k
			if k > 0: a[0] += 1; a[1] += k * _tris(g.multimesh.mesh)
		elif g is MeshInstance3D and g.mesh: a[0] += 1; a[1] += _tris(g.mesh)
	return a
var _known := {}
func _tris(q: Mesh) -> int:
	if not _known.has(q): _known[q] = _count(q)
	return _known[q]
func _count(q: Mesh) -> int:
	var t := 0
	for i in q.get_surface_count(): var x: Array = q.surface_get_arrays(i); t += (x[Mesh.ARRAY_INDEX].size() if x[Mesh.ARRAY_INDEX] != null else x[Mesh.ARRAY_VERTEX].size()) / 3
	return t

const SKY := {"clear": [0.10, 0.0, 30000.0], "broken-cloud": [0.45, 0.0, 28000.0], "storm": [1.0, 0.7, 6000.0]}
static func when(d: String) -> float: return Time.get_unix_time_from_datetime_string(d)
func ctx(now: float, state: String) -> Dictionary:
	var w: Array = SKY[state]; var zone := 4.0 if P992Almanac.dst_hours("US", int(Time.get_date_string_from_unix_time(int(now)).left(4)), floorf(now / 86400.0)) else 5.0
	m.rig.update(now + zone * 3600.0, 25.78, -80.15, {"cloud": w[0], "rain": w[1], "visibility_m": w[2], "humidity": 0.7, "wind_x": -3.5, "wind_z": 0.6, "wetness": 0.0}, DT if _warm else 0.0); _warm = true
	return {"slug": "miami", "x": at.x, "y": at.y, "z": at.z, "fwd": fwd, "look": fwd, "origin": PackedFloat64Array([0.0, 0.0, 0.0]), "eye": at + Vector3(0, 1.6, 0), "rain": w[1], "state": state, "now": now, "wind": Vector2(-3.5, 0.6), "sea": 0.0, "sun": m.rig.sun_dir, "night": m.rig.night}
var _warm := false
## Plays from `start`, `seconds` long; each(t, c) after every step; keeps the peak of the cost.
func play(start: float, seconds: float, state: String, each := Callable(), dt := DT) -> void:
	_warm = false; sky._last = -1.0; var t := 0.0; var k := 0
	while t < seconds:
		var c := ctx(start + t, state); sky.step(dt, c)
		if each.is_valid(): each.call(t, c)
		if k % 5 == 0: var d := drawn(); peak = [maxi(peak[0], d[0]), maxi(peak[1], d[1])]
		t += dt; k += 1
func quiet() -> bool: return drawn()[0] - int(sky.trails.visible) == (1 if sky.planes.lamps.multimesh.visible_instance_count > 0 else 0) + (1 if sky.planes.bodies.multimesh.visible_instance_count > 0 else 0) and not sky.flash.visible and (m.rig.sky_mat.get_shader_parameter("flash") == null or (m.rig.sky_mat.get_shader_parameter("flash") as Vector3).length() < 1e-9)
static func bearing(v: Vector3) -> float: return fposmod(rad_to_deg(atan2(v.x, -v.z)), 360.0)
func cost() -> String: return "at most %d draw calls, %d triangles" % peak

func _initialize() -> void:
	await process_frame
	if OS.get_cmdline_user_args().has("--world=miami"): await _app(); return
	P = load("res://cast/sky_plan.gd"); m = Fake.new(); m.rig = SkyRig.new(); root.add_child(m); m.add_child(m.rig); sky = load("res://cast/heavens.gd").new(); sky.main = m; m.add_child(sky); await process_frame
	for f: String in ["bolt", "contrail", "far_storm", "fans", "rainbow", "points"]: ok((load("res://cast/shaders/%s.gdshader" % f) as Shader).get_shader_uniform_list().size() > 0, f + " compiles")
	line("shaders", "all six with parameters compile"); _idle(); _storm(); _heat(); _public("07-04"); _public("01-01"); _town(); _private(); _bow(); _moon(); _planets(); _planes(); _drones(); _fans(); _trails()
	print("P992 sky: %d shows, %d failed" % [n, bad]); m.queue_free(); await process_frame; quit(1 if bad else 0)

func _app() -> void:
	var app: Node = (load("res://main.tscn") as PackedScene).instantiate(); root.add_child(app); var most := {"shells": 0, "aircraft": 0, "lux": 0.0}
	for i in 1200:
		await process_frame; if sky == null: sky = get_first_node_in_group("heavens"); if sky == null: continue
		most.shells = maxi(most.shells, sky.works.live.size()); most.aircraft = maxi(most.aircraft, sky.planes.bodies.multimesh.visible_instance_count); most.lux = maxf(most.lux, sky._lux.length())
	ok(sky != null and sky.is_visible_in_tree() and sky._t > 30.0, "the sky is part of the app and its time runs"); line("in the app", "%.0f s of driving: %d lightning flashes, up to %d fireworks, %d aircraft, %.1f lux on the street, far storm %s, rainbow %.2f" % [sky._t if sky else 0.0, sky.storm.flashes if sky else 0, most.shells, most.aircraft, most.lux, sky.far.on if sky else false, sky.bow.power if sky else 0.0]); quit(1 if bad else 0)

func _idle() -> void:
	var t0 := 0; var k := 0
	play(when("2027-03-09T03:20:00"), 20.0, "clear"); ok(quiet() and peak[0] <= 2, "a quiet night draws nothing but aircraft (%s)" % cost())
	var c := ctx(when("2027-03-09T03:20:20"), "clear"); t0 = Time.get_ticks_usec(); for i in 300: sky.step(0.0, c); k += 1
	line("quiet night", "%s; %.0f microseconds a picture on one core" % [cost(), float(Time.get_ticks_usec() - t0) / k])

func _storm() -> void:
	sky.clear(); sky.storm._r.seed = 11; var seen := []; var heard := []; var s := {"n": 0, "lit": 0.0, "wrong": 0, "sky": 0.0, "dark": true}
	play(when("2026-08-14T16:10:00"), 240.0, "storm", func(t: float, c: Dictionary) -> void:
		for q: Array in sky.due(): heard.append([t, q[0]])
		if sky.storm.flashes != s.n and not sky.storm.on.is_empty():
			s.n = sky.storm.flashes; var on: Dictionary = sky.storm.on; seen.append([t, float(on.km), on.kind]); var foot: Vector3 = sky.storm.shape.position; var gap := Vector2(foot.x - at.x, foot.z - at.z).length() / 1000.0
			if on.mesh and (absf(gap - on.km) > 0.01 or absf(foot.y) > 0.01 or not sky.storm.shape.visible): s.wrong += 1
			if absf(Vector2(sky.storm.to.x, sky.storm.to.z).normalized().angle_to(Vector2(on.at.x - at.x, on.at.z - at.z))) > 0.01: s.wrong += 1
		if not sky.storm.on.is_empty(): s.lit = maxf(s.lit, sky._lux.length()); s.sky = maxf(s.sky, (m.rig.sky_mat.get_shader_parameter("flash") as Vector3).y)
		elif sky.flash.visible: s.dark = false)
	var late := 0; for q: Array in seen: if q[0] + q[1] / 0.343 < 238.0 and not heard.any(func(h: Array) -> bool: return absf(h[0] - q[0] - q[1] / 0.343) < 0.05): late += 1
	ok(seen.size() >= 12 and seen.size() <= 50, "12 to 50 flashes in four minutes (%d)" % seen.size()); ok(seen.any(func(q: Array) -> bool: return q[2] == "ground"), "strokes to the ground"); ok(s.wrong == 0, "channel and lit cloud stand in one direction, the foot on the sea"); ok(late == 0, "thunder %d times not at its moment" % late); ok(s.lit > 1.0 and s.sky > 0.0 and s.dark, "street and cloud lit, dark between")
	var what := cost(); play(when("2026-08-14T16:15:00"), 5.0, "broken-cloud"); sky._rained = 1e9; sky.bow.power = 0.0; play(when("2026-08-14T16:15:05"), 1.0, "broken-cloud"); ok(quiet() and sky.storm.on.is_empty(), "nothing left when the storm is over")
	line("thunderstorm", "%d flashes in 240 s, %d to the ground, nearest %.1f km, %d thunders on time; %s" % [seen.size(), seen.filter(func(q: Array) -> bool: return q[2] == "ground").size(), seen.map(func(q: Array) -> float: return q[1]).min(), heard.size(), what])

func _heat() -> void:
	sky.clear(); var nights := 0; var winter := 0; var first := -1.0; var to := Vector3.ZERO; var east := 0
	for d in 365:
		var any := false
		for h in range(18, 30): var q: Dictionary = P.heat(when("2027-01-01T00:00:00") + d * 86400.0 + h * 3600.0 + 1800.0); if not q.is_empty(): any = true; if q.to.x > 0.0 and h == 22: east += 1; if first < 0.0 and h == 22: first = when("2027-01-01T00:00:00") + d * 86400.0 + h * 3600.0 + 1800.0; to = q.to
		if any: nights += 1; if d < 120 or d > 303: winter += 1
	ok(nights > 60 and nights < 130 and winter == 0, "summer evenings only (%d, %d in winter)" % [nights, winter])
	var s := {"on": 0, "dir": 0.0, "k": 0}; play(first, 90.0, "clear", func(_t: float, c: Dictionary) -> void: s.k += 1; if sky.far.visible: s.on += 1; s.dir = maxf(s.dir, absf(angle_difference(deg_to_rad(bearing(sky.far.position - c.eye)), deg_to_rad(bearing(to))))))
	ok(s.on > 60 and s.on < s.k / 2, "flashes, dark most of the time (%d of %d pictures)" % [s.on, s.k]); ok(s.dir < 0.02, "stands at its bearing"); ok(sky._heard.is_empty(), "no sound"); var what := cost()
	play(first + 9.0 * 3600.0, 3.0, "clear"); ok(quiet() and not sky.far.on, "gone in the morning"); line("heat lightning", "%d evenings a year (%d over the sea at half past ten), first %s at %.0f degrees; %s" % [nights, east, Time.get_date_string_from_unix_time(int(first)), bearing(to), what])

func _public(day: String) -> void:
	sky.clear(); var from: float = when("2027-%s" % day) + P.STARTS[day]; var length: float = P.LENGTH[day]; var s := {"most": 0, "wrong": 0, "puffs": 0, "early": 0, "lux": 0.0}; var bay: Vector2 = P.world(P.SHOWS[0].at[0], P.SHOWS[0].at[1])
	var big := func() -> Array: return sky.works.live.filter(func(q: Dictionary) -> bool: return q.big)
	play(from - 4.0, 4.0, "clear", func(_t: float, _c: Dictionary) -> void: s.early += big.call().filter(func(q: Dictionary) -> bool: return q.open).size())
	var look := func(_t: float, _c: Dictionary) -> void:
		var l: Array = big.call(); s.most = maxi(s.most, sky.works.shells.multimesh.visible_instance_count); s.puffs = maxi(s.puffs, sky.works.puffs.size()); s.lux = maxf(s.lux, sky._lux.length())
		for q: Dictionary in l: var near: bool = P.SHOWS.any(func(w: Dictionary) -> bool: return day in w.days and P.world(w.at[0], w.at[1]).distance_to(Vector2(q.p.x, q.p.z)) < w.r * 2.3); if not near or q.p.y < q.r or q.p.y > 420.0: s.wrong += 1
	play(from, 25.0, "clear", look); var opened: bool = big.call().size() > 0; play(from + length - 30.0, 30.0, "clear", look); var what := cost()
	ok(opened and s.early == 0, "begins on the second, not before (%d)" % s.early); ok(s.wrong == 0, "%d shells away from their barge or height" % s.wrong); ok(s.most <= 26 and s.puffs > 3 and s.lux > 0.2, "at most 26 shells, smoke, light on the street (%d, %d, %.1f lux)" % [s.most, s.puffs, s.lux])
	play(from + length, 40.0, "clear"); ok(big.call().is_empty() and sky.works.puffs.is_empty(), "public display over, smoke gone")
	play(from + 8.0 * 3600.0, 8.0, "clear"); ok(quiet() and sky.works.live.is_empty(), "nothing left in the morning")
	line("fireworks " + day, "%s for %d minutes, bay display %.1f km off at %.0f degrees, up to %d shells, %.1f lux on the street; %s" % [Time.get_time_string_from_unix_time(int(from)).left(5), int(length / 60.0), bay.distance_to(Vector2(at.x, at.z)) / 1000.0, bearing(Vector3(bay.x - at.x, 0, bay.y - at.z)), s.most, s.lux, what])

func _town() -> void:
	sky.clear(); var s := {"n": 0, "high": 0.0, "last": -1.0}
	play(when("2027-12-31T23:50:00"), 60.0, "clear", func(_t: float, _c: Dictionary) -> void:
		for q: Dictionary in sky.works.live: if not q.big and q.born > s.last: s.last = q.born; s.n += 1; s.high = maxf(s.high, q.p.y))
	ok(s.n > 10 and s.high < 140.0, "small rockets low over the roofs (%d, %.0f m)" % [s.n, s.high]); var what := cost(); play(when("2028-01-01T04:00:00"), 6.0, "clear"); ok(quiet(), "nothing left at four"); line("town's own rockets", "%d in the minute before ten to twelve on New Year's Eve; %s" % [s.n, what])

func _show(id: String, start: float, state: String, seconds: float, each := Callable()) -> Dictionary:
	sky.clear(); var before := sky.get_child_count(); var show: Node3D = load("res://cast/skyshow.gd").new(); sky.add_child(show); var c := ctx(start, state); show.start({"f": id, "e": {"seed": 5, "distance": 1000.0, "bearing": 0.0}}, Vector3(fwd.x, 0, fwd.y), c); var s := {"end": -1.0}
	if show.pts: var e := Seen.new(show.pts.multimesh.instance_count); e.at.resize(e.multimesh.instance_count); show.pts.free(); show.pts = e; show.add_child(e)
	play(start, seconds, state, func(t: float, c2: Dictionary) -> void:
		if s.end < 0.0 and not show.run(t, DT, c2, null): s.end = t
		if each.is_valid(): each.call(t, show))
	s.cost = cost(); show.free(); play(start + seconds, 34.0, state); s.clean = sky.get_child_count() == before; return s

func _private() -> void:
	var s := {"most": 0, "off": 0.0, "k": 0}
	for round_ in 2:                               # twice: the second display must start too
		s.k = 0; var q := _show("fireworks", when("2027-03-13T21:40:00") + round_ * 600.0, "clear", 66.0, func(_t: float, _o: Node3D) -> void:
			s.most = maxi(s.most, sky.works.live.size()); if not sky.works.live.is_empty(): s.k += 1
			for l: Dictionary in sky.works.live: s.off = maxf(s.off, absf(Vector2(l.p.x - at.x, l.p.z - at.z).angle_to(fwd))))
		ok(s.k > 1200 and s.most < 40, "plays (%d pictures, %d shells)" % [s.k, s.most]); ok(s.off < 0.25, "over the end of the street"); ok(q.end > 58.0 and q.clean and quiet() and sky.works.own.is_empty(), "ends after a minute, nothing left"); s.cost = q.cost
	line("wedding, game", "one minute, 1 km ahead, up to %d shells at once, twice in a row; %s" % [s.most, s.cost])

func _bow() -> void:
	sky.clear(); var start := when("2026-08-14T18:30:00"); while P.dice(int(start / 3600.0) % 1000003, 31) >= 0.6 or P.dice(int((start + 800.0) / 3600.0) % 1000003, 31) >= 0.6: start += 86400.0
	var s := {"angle": 0.0, "top": 0.0}; play(start - 5.0, 4.0, "storm"); play(start, 60.0, "broken-cloud", func(_t: float, c: Dictionary) -> void:
		if sky.bow.visible: s.angle = rad_to_deg((-sky.bow.global_basis.z).angle_to(-m.rig.sun_dir)); s.top = 42.0 - rad_to_deg(asin(m.rig.sun_dir.y)))
	ok(sky.bow.power > 0.9 and s.angle < 0.1 and s.top > 5.0, "stands opposite the sun after the shower (power %.2f, %.2f degrees off, sun %s klux)" % [sky.bow.power, s.angle, m.rig.sun_klux]); var what := cost()
	sky.storm.clear(); play(start + 60.0, 720.0, "broken-cloud", Callable(), 0.2); ok(not sky.bow.visible and quiet(), "gone a quarter of an hour later"); var noon: float = floorf(start / 86400.0) * 86400.0 + 46800.0; sky._rained = 1.0; play(noon, 10.0, "broken-cloud", func(_t: float, _c: Dictionary) -> void: if sky.bow.visible: s.angle = 99.0)
	ok(s.angle < 1.0, "none under a high sun"); line("double rainbow", "red at 42.3 degrees from the point opposite the sun, its top %.0f degrees high at half past six; %s" % [s.top, what])

func _moon() -> void:
	var out := []; for q: Array in [["2026-08-28T00:13:00", 180.0], ["2026-08-12T13:46:00", 0.0], ["2027-08-02T06:07:00", 0.0], ["2028-01-12T00:13:00", 180.0]]:      # two solar eclipses, a lunar eclipse, a full moon
		_warm = false; ctx(when(q[0]), "clear"); var a := rad_to_deg(m.rig.moon_dir.angle_to(m.rig.sun_dir)); out.append("%.1f" % a); ok(absf(a - q[1]) < 5.0, "%s: %.1f degrees from the sun, wanted about %.0f" % [q[0], a, q[1]])
	line("moon", "its true place and phase at two eclipses of the sun and two full moons: %s degrees from the sun; drawn by the sky, no pass of its own" % ", ".join(out))

func _planets() -> void:
	sky.clear(); play(when("2027-02-10T21:00:00"), 0.1, "clear"); var t: Texture2D = m.rig.sky_mat.get_shader_parameter("star_grid"); var all: Dictionary = P.planets(m.rig.utc / 86400.0 - 10957.5); ok(t != null and t.get_width() == 128 and all.jupiter.mag < -2.0 and sky._planet_day >= 0, "Jupiter near its brightest in the table of stars")
	line("stars, planets", "Venus %.1f, Jupiter %.1f mag on 10 February 2027; one table a day, no cost a picture" % [all.venus.mag, all.jupiter.mag])

func _planes() -> void:
	sky.clear(); var s := {"most": 0, "k": 0, "jump": 0.0, "low": 1e9, "last": {}}
	play(when("2027-03-09T19:40:00"), 180.0, "clear", func(_t: float, c: Dictionary) -> void:
		var k: int = sky.planes.bodies.multimesh.visible_instance_count; s.most = maxi(s.most, k); if k > 0: s.k += 1
		var now := {}; for q: Dictionary in P.aircraft(c.now, true): now[q.id] = q.p; s.low = minf(s.low, Vector3(q.p - at).length() if q.p.y > 1.0 else 1e9); if s.last.has(q.id): s.jump = maxf(s.jump, (q.p as Vector3).distance_to(s.last[q.id]))
		s.last = now)
	ok(s.k > 1500 and s.most <= 14, "aircraft over the city most of the time (%d of 5400 pictures, %d at once)" % [s.k, s.most]); ok(s.jump < 6.5, "steady flight (%.1f m a picture)" % s.jump); ok(s.low > 400.0, "never lower than the real ones (%.0f m away)" % s.low); line("aircraft", "up to %d in view, in view %d%% of the time, nearest %.0f m; %s" % [s.most, int(s.k * 100.0 / 5400.0), s.low, cost()])

func _drones() -> void:
	var s := {"n": 0, "low": 1e9, "high": 0.0, "off": 0.0}
	var q := _show("drones", when("2027-03-13T21:10:00"), "clear", 60.0, func(t: float, o: Node3D) -> void:
		if t > 14.0 and int(t * 30.0) % 15 == 0: for p: Vector3 in o.pts.at: s.n = o.pts.at.size(); s.low = minf(s.low, p.y); s.high = maxf(s.high, p.y); s.off = maxf(s.off, absf(Vector2(p.x - at.x, p.z - at.z).angle_to(fwd))))
	ok(s.n == 300 and s.low > 40.0 and s.high < 260.0 and s.off < 0.12, "300 drones between 40 and 260 m over the end of the street (%.0f to %.0f m, %.2f)" % [s.low, s.high, s.off]); ok(q.clean and quiet(), "nothing left"); line("drone show", "%d drones, %.0f to %.0f m high; %s" % [s.n, s.low, s.high, q.cost])

func _fans() -> void:
	sky.clear(); var day := when("2027-01-05T00:00:00"); while P.fan_day(day + 64000.0) < 0.9: day += 86400.0
	var s := {"k": 0, "off": 0.0}; play(day + 17.3 * 3600.0, 5400.0, "broken-cloud", func(_t: float, c: Dictionary) -> void: if sky.fans.visible: s.k += 1; s.off = maxf(s.off, (sky.fans.cards[0].position - c.eye).normalized().angle_to(m.rig.sun_dir)), 5.0)
	ok(s.k > 60 and s.off < 0.02, "round the setting sun (%d pictures, %.3f)" % [s.k, s.off]); ok(quiet(), "gone at night"); line("fans at dusk", "on %s for %d minutes round the sun and opposite it; %s" % [Time.get_date_string_from_unix_time(int(day)), s.k * 5 / 60, cost()])

func _trails() -> void:
	sky.clear(); var day := when("2027-01-10T00:00:00"); while P.dice(int(floorf(day / 86400.0)) % 1000003, 88) < 0.85: day += 86400.0
	var keep := fwd; fwd = Vector2(0.95, -0.3).normalized(); var s := {"k": 0, "low": 90.0, "high": 0.0, "jump": 0.0, "last": {}}
	play(day + 17.0 * 3600.0, 2400.0, "clear", func(_t: float, c: Dictionary) -> void:
		if sky.trails.visible: s.k += 1
		for q: Dictionary in P.trails(c.now): if s.last.has(q.id): s.jump = maxf(s.jump, absf((q.head as Vector3).distance_to(s.last[q.id]) - 480.0))
		for q: Dictionary in P.trails(c.now): s.last[q.id] = q.head; if absf(q.head.z) < 20000.0: var e := rad_to_deg(asin((q.head - c.eye).normalized().y)); s.low = minf(s.low, e); s.high = maxf(s.high, e), 2.0)
	ok(s.k > 100 and s.k < 1200, "seen over the sea before and after sunset (%d of 1200 pictures)" % s.k); ok(s.low > 5.0 and s.high < 25.0 and s.jump < 1.0, "10 km up, steady (%.0f to %.0f degrees, %.2f m)" % [s.low, s.high, s.jump]); var what := cost()
	play(day + 21.0 * 3600.0, 3.0, "clear"); ok(quiet() and not sky.trails.visible, "gone in the dark"); fwd = keep; line("high trails", "looking over the sea %d%% of the time from 17:00 to 17:40, %.0f to %.0f degrees high; %s" % [s.k / 12, s.low, s.high, what])
