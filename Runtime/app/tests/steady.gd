extends SceneTree
## Steady pictures: the governor on a scripted lap, slow slides, even steps, tiles that enter in parts. godot --headless --path . -s tests/steady.gd   (about 15 seconds)
var bad := 0; var n := 0
func ok(c: bool, what: String) -> void:
	n += 1
	if not c: bad += 1; print("FAIL ", what)

func _init() -> void:
	_ladder(); _lap(); _hitches(); _heat(); _even(); _memory(); _slides(); _settle(); _apart(); _steps(); _entering(); _feet(); _end.call_deferred()

## What needs a running tree comes last.
func _end() -> void:
	await process_frame; await _grows()
	print("P992 steady: %d checks, %d failed" % [n, bad]); quit(1 if bad else 0)

func _ladder() -> void:
	var top := Presets.rung_of(3); ok(Presets.values(Presets.LOWEST).bare == 1.0 and Presets.tier_of(Presets.LOWEST) == 0 and absf(Presets.least(2940.0) * 2940.0 - 1700.0) < 1.0 and Presets.least(1500.0) == 1.0 and Presets.least(9000.0) == 0.5, "the last rung, and never fewer than 1700 pixels across")
	for r in range(Presets.LOWEST + 1, top + 1):
		var a := Presets.values(r); var b := Presets.values(r - 1); var moved := a.keys().filter(func(k: String) -> bool: return a[k] != b[k])
		ok(moved.size() <= 1, "one setting a rung %d %s" % [r, moved])
	for t in 4:
		var v := Presets.values(Presets.rung_of(t)); ok(Presets.tier_of(Presets.rung_of(t)) == t and v.keys().all(func(k: String) -> bool: return v[k] == Presets.TABLE[Presets.ORDER[t]][k]), "a preset stands on its own rung")
	for t in 3:
		var low := Presets.values(Presets.rung_of(t)); var last := Presets.values(Presets.rung_of(t) + 1); ok(low == last, "when the preset changes all slides have already arrived"); ok(Presets.tier_of(Presets.rung_of(t) + 1) == t + 1, "and that rung is still the richer preset")

## A scripted machine: `base(t)` ms at balanced and 0.67, each rung between two presets worth 4 percent, the switched settings 12, a chip that wavers by 4 percent. `hi`: 0.67 as long as no hidden moment allows a new size.
func _drive(base: Callable, seconds: float, start := 1, hitch_every := 0.0, heat := 0, ceiling := 2, extra := 0.0, hi := 0.67, hz := 60.0) -> Dictionary:
	var g := Governor.new(); g.extra_ms = 0.0; g.refresh_hz = hz; g.ceiling = ceiling; g.tier = start; g.heat = heat; var scale := 0.67; var t := 0.0; var late := 0.0; var worst := 0.0; var run := 0.0; var rng := RandomNumberGenerator.new(); rng.seed = 7; var low := 1.0; var next_hitch := hitch_every
	var ups := 0; var last := g.rung; var paces := []; var most := g.rung; var quick := 1e9; var changed := 0.0
	# As in the app a rung is not there at once: the slides take about 20 s, 7 when pictures come late, 4 when far too late; all rungs asked for slide together.
	var there := float(g.rung); var gap := 1.0
	while t < seconds:
		var share := pow(1.04, there - Presets.rung_of(1)) * pow(1.12, Presets.tier_of(ceili(there - 0.001)) - 1)
		var gpu: float = base.call(t) * share * pow(scale / 0.67, 1.6) * rng.randf_range(0.96, 1.04); var whole := gpu + extra
		var dt := maxf(whole, g.pace()) / 1000.0
		if hitch_every > 0.0 and t > next_hitch: next_hitch += hitch_every; dt = 0.12; gpu = 90.0
		t += dt; if t > 60.0 and whole > g.pace() * 1.02: late += dt; run += dt; worst = maxf(worst, run)
		else: run = 0.0
		there = move_toward(there, g.rung, dt * gap / (4.0 if g.pressed and g.far_over else 7.0 if g.pressed else 20.0)); g.arriving = g.pressed and there != g.rung
		var r := g.observe(g.cost(gpu, 6.0, dt * 1000.0), dt, scale, Presets.FLOOR, hi)
		if r.has("scale"): scale = r.scale; low = minf(low, scale)
		if r.has("pace"): paces.append(snappedf(r.pace, 0.1))
		if g.rung > last: ups += 1
		if g.rung != last: quick = minf(quick, t - changed); changed = t; gap = maxf(1.0, absf(there - g.rung))
		last = g.rung; most = maxi(most, last)
	return {"rung": g.rung, "tier": g.tier, "scale": scale, "low": low, "late": snappedf(late / maxf(seconds - 60.0, 1.0), 0.001), "worst_s": snappedf(worst, 0.1), "changes": g.changes, "ups": ups, "paces": paces, "extra": snappedf(g.extra_ms, 0.1), "most": most, "quick": quick}

## An hour's lap: cheap causeways, dear Brickell and Ocean Drive, a night that costs a fifth more in the second half.
static func lap_cost(t: float, base: float) -> float:
	var km := fposmod(t / 3600.0 * 29.8, 29.8); var dear := 1.0 if km < 3.0 or km > 26.0 else 0.72 if km < 8.0 or (km > 18.0 and km < 22.0) else 1.08 if km < 13.0 else 0.9
	return base * dear * (1.0 + 0.2 * smoothstep(1500.0, 2100.0, t))
func _lap() -> void:
	for base: float in [20.0, 26.0, 30.0]:
		var r := _drive(lap_cost.bind(base), 3600.0); print("lap, balanced costs %s ms: %s" % [base, r])
		ok(r.late < 0.03 and r.worst_s < 40.0, "a lap in time, balanced costs %s ms %s" % [base, r]); ok(r.low >= Presets.FLOOR and r.changes < 60 and r.quick > 2.5, "calm, never under the floor %s" % r)
	var o := _drive(lap_cost.bind(24.0), 3600.0, 1, 0.0, 0, 2, 5.0); print("with 5 ms outside the main picture: %s" % o); ok(o.late < 0.04, "work the engine does not time is learned from late pictures %s" % o)

func _hitches() -> void:
	var r := _drive(func(_t: float) -> float: return 26.0, 1200.0, 1, 4.0); ok(r.changes == 0, "a long frame every four seconds moves nothing %s" % r)
	r = _drive(func(_t: float) -> float: return 12.0, 3600.0, 1, 0.0, 0, 2, 0.0, 1.0); print("room to spare: %s" % r); ok(r.rung >= Presets.rung_of(1) and r.scale > 0.8 and r.late < 0.02, "room is used %s" % r)
	# A rung that does not hold is tried again after ever longer waits.
	r = _drive(func(t: float) -> float: return 16.0 if fposmod(t, 240.0) < 120.0 else 30.0, 7200.0); print("room that comes and goes: %s" % r); ok(r.ups < 60 and r.late < 0.05, "no pumping %s" % r)

func _heat() -> void:
	ok(_drive(func(_t: float) -> float: return 10.0, 1200.0, 1, 0.0, 1).ups == 0, "a warm Mac: nothing gets richer")
	var r := _drive(func(_t: float) -> float: return 10.0, 600.0, 2, 0.0, 0, 0); ok(r.rung == 0 and r.changes < 12 and r.most == Presets.rung_of(2), "heat or battery: down to the ceiling and staying there %s" % r)

func _even() -> void:
	ok(is_equal_approx(Governor.even(30.0, 60.0, 33.333), 33.333) or absf(Governor.even(30.0, 60.0, 33.333) - 33.333) < 0.01, "fits: the target"); ok(absf(Governor.even(41.0, 60.0, 33.333) - 50.0) < 0.01 and absf(Governor.even(41.0, 120.0, 33.333) - 50.0) < 0.01 and absf(Governor.even(39.0, 120.0, 33.333) - 41.667) < 0.01, "too slow: whole refreshes")
	ok(Pace.limit(33.333) == 31 and Pace.limit(50.0) == 21, "the engine's timer stays ahead of the display")
	for hz: float in [60.0, 120.0]: for k in range(roundi(hz / 30.0), roundi(hz / 11.0) + 1):
		var one := 1000.0 / hz; var ms := one * k; var shown := ceilf(1000.0 / Pace.limit(ms) / one - 1e-6) * one; ok(absf(shown - ms) < 0.01, "shown for exactly %s ms at %s Hz (%s)" % [ms, hz, shown])
	var r := _drive(func(_t: float) -> float: return 80.0, 600.0); ok(r.rung == Presets.LOWEST and is_equal_approx(r.scale, Presets.FLOOR) and r.paces.size() >= 1 and r.late < 0.1, "far too slow: everything given, then an even slower pace, never fewer pixels %s" % r)
	r = _drive(func(t: float) -> float: return 80.0 if t < 300.0 else 20.0, 900.0); ok(absf(r.paces[-1] - 33.3) < 0.1 and r.late < 0.1, "and back to 30 when it fits again %s" % r)
	r = _drive(func(t: float) -> float: return 190.0 if t < 300.0 else 80.0, 900.0); ok(r.paces.max() > 80.0 and r.paces[-1] > 40.0 and r.paces[-1] < 70.0, "a lighter stretch that still misses 30 gets the even pace in between %s" % r)
	ok(r.paces.size() <= 5, "and does not swing between two paces %s" % r)
	r = _drive(func(t: float) -> float: return 80.0 + 3.0 * sin(t * 0.7), 900.0); ok(r.paces.size() <= 2, "a load that wavers a little keeps its pace %s" % r)
	r = _drive(func(_t: float) -> float: return 58.0, 600.0); ok(r.paces.is_empty(), "slightly too slow: no lower pace %s" % r)
	r = _drive(func(_t: float) -> float: return 70.0, 600.0, 1, 0.0, 0, 2, 0.0, 0.67, 120.0); ok(r.paces.size() == 1 and absf(r.paces[0] - 41.7) < 0.1, "at 120 Hz there is an even 24 in between %s" % r)

func _memory() -> void:
	var file := OS.get_cache_dir().path_join("p992-governor.cfg"); DirAccess.remove_absolute(file); var g := Governor.new(); g.recall(file); ok(g.rung == Presets.rung_of(1), "no file: balanced")
	g.rung = 3; g._tier(); g.ceiling = 2; g.remember(file); var h := Governor.new(); h.recall(file); ok(h.rung == 3 and h.tier == 1, "a start goes on where the last run ended")
	g.rung = Presets.rung_of(2); g._tier(); g.remember(file); h = Governor.new(); h.recall(file); ok(h.rung == Presets.rung_of(1), "richer than balanced is earned anew")
	g.rung = 0; g._tier(); g.ceiling = 0; g.remember(file); h = Governor.new(); h.recall(file); ok(h.rung == Presets.rung_of(1), "what heat or battery forced is not remembered")
	var f := FileAccess.open(file, FileAccess.WRITE); f.store_string("[governor]\nrung=\"x\"\nat=1.0"); f.close(); h = Governor.new(); h.recall(file); ok(h.rung == Presets.rung_of(1), "a damaged file is no file"); DirAccess.remove_absolute(file)

class FakeSpeed extends Node:
	var thin_sun := false; var bare := 0.0
	var _for := "balanced"
class FakeCore extends RefCounted:
	var density_scale := 1.0
class FakeDirector extends Node:
	var core := FakeCore.new()
class FakeRig extends Node3D:
	var far := 0.0; var env := Environment.new(); var q := ""; var writes := 0
	func shadow_distance(m: float) -> void: far = m; writes += 1
	func apply_quality(name: String) -> void: q = name; far = P992Presets.TABLE[name].shadow_far
class FakeMain extends Node3D:
	var rig := FakeRig.new(); var tiles := Streamer.new(); var director := FakeDirector.new(); var speed := FakeSpeed.new(); var fall := {"quality": 1.0}; var nature: Node3D; var preset_name := "balanced"; var plants := 0
	func _street_plants() -> void: plants += 1
func _slides() -> void:
	var m := FakeMain.new(); root.add_child(m); for c: Node in [m.rig, m.tiles, m.director, m.speed]: m.add_child(c)
	var q := Quality.new(); q.main = m; q.view = SubViewport.new(); q.jump("balanced"); ok(q.settled() and m.rig.far == 220.0 and m.tiles.radius == 1400.0 and m.rig.q == "medium" and is_equal_approx(q.view.scaling_3d_scale, Presets.TABLE.balanced.scale), "a jump is there at once")
	var g := Presets.rung_of(1); var worst := {}; var switches := []; var t := 0.0
	var walk := func(seconds: float) -> void:
		var end: float = t + seconds
		while t < end:
			var was: Dictionary = q.now.duplicate(); var left: int = q._queue.size(); q.step(1.0 / 30.0); t += 1.0 / 30.0
			for k: String in was: worst[k] = maxf(worst.get(k, 0.0), absf(q.now[k] - was[k]))
			if q._queue.size() < left: switches.append([t, left - q._queue.size()])
	for r in range(g - 1, 0, -1): q.glide(r); walk.call(8.0)
	ok(switches.is_empty(), "between two presets nothing is switched, only slid"); walk.call(30.0); ok(q.settled() and m.rig.far == 120.0 and is_equal_approx(m.director.core.density_scale, 0.75) and m.rig.env.ssr_max_steps == 16, "the slides arrive (%s, %s)" % [m.rig.far, q.now])
	ok(worst.sun <= 0.27 and worst.lod <= 0.0034 and worst.leaves <= 0.00051 and worst.crowd < 0.001, "no slide jumps %s" % worst); ok(m.rig.writes < 60, "and none is written every frame (%d)" % m.rig.writes)
	m.preset_name = "battery"; q.glide(0); switches.clear(); walk.call(30.0)
	ok(switches.size() >= 5 and switches.all(func(s: Array) -> bool: return s[1] == 1) and switches[1][0] - switches[0][0] >= 1.9 and q.settled() and m.rig.q == "low" and m.rig.far == 120.0, "a preset: one switch at a time, two seconds apart %s" % [switches])
	m.preset_name = "balanced"; q.glide(g); switches.clear(); walk.call(20.0); ok(switches.is_empty() and q.waiting(), "richer: waits for a hidden moment"); q.hidden = true; walk.call(0.05); ok(q.settled() and m.rig.q == "medium" and m.rig.far == 220.0, "and then does all at once")
	q.resize(0.8, false); walk.call(40.0); ok(q.waiting(), "a richer render size does not come at once while the picture is seen"); walk.call(10.0); ok(not q.waiting() and is_equal_approx(q.view.scaling_3d_scale, 0.8), "but it comes after 45 s, not never"); q.resize(0.7, true); q.hidden = true; q.step(0.0); q.resize(0.8, false)
	q.hidden = true; q.step(0.0); ok(is_equal_approx(q.view.scaling_3d_scale, 0.8), "but in a hidden moment"); q.resize(0.7, true); walk.call(3.7); ok(is_equal_approx(q.view.scaling_3d_scale, 0.8), "a smaller one waits some seconds for such a moment"); walk.call(0.5); ok(is_equal_approx(q.view.scaling_3d_scale, 0.7), "and then comes anyway")
	q.resize(0.8, false); q.hidden = true; q.step(0.0); for i in 5: q.resize(0.7, true); walk.call(1.0)
	ok(is_equal_approx(q.view.scaling_3d_scale, 0.7), "asked for again and again a smaller size still comes")
	q.resize(0.8, false); q.late = true; q.glide(g - 6); var took := 0.0; while q.sliding() and took < 60.0: took += 1.0 / 30.0; q.step(1.0 / 30.0)
	ok(q.size_goal == 0.0 and took < 13.0 and took > 5.0, "pictures late: a larger size is off, all slides are there in %.1f s" % (took))
	q.view.free(); m.free()

## The start window is 1280 wide and grows to the whole screen: 67 percent of the screen has to come out, not the 100 percent that are right for the small window.
func _grows() -> void:
	var m := FakeMain.new(); root.add_child(m); for c: Node in [m.rig, m.tiles, m.director, m.speed]: m.add_child(c)
	var q := Quality.new(); q.main = m; var v := SubViewport.new(); v.size = Vector2i(1280, 832); root.add_child(v); await process_frame; q.view = v; q.jump("balanced")
	ok(is_equal_approx(v.scaling_3d_scale, 1.0), "a small window is drawn at full size (%.2f)" % v.scaling_3d_scale)
	v.size = Vector2i(2940, 1912); q.step(0.03); ok(is_equal_approx(v.scaling_3d_scale, Presets.TABLE.balanced.scale), "the window grows to 2940: the preset's share counts (%.2f)" % v.scaling_3d_scale)
	q.resize(0.6, true); q.hidden = true; q.step(0.03); q.step(0.03); ok(is_equal_approx(v.scaling_3d_scale, 0.6), "the governor's smaller size stays (%.2f)" % v.scaling_3d_scale)
	v.scaling_3d_scale = 0.9; q.keep(); v.size = Vector2i(2560, 1440); q.step(0.03); ok(is_equal_approx(v.scaling_3d_scale, 0.9), "a size set by hand stays")
	v.free(); m.free()

## The real governor and the real ladder on a street whose cost comes from round 3 on the Mac (Handoff/renders/mac/profile_3) and from what each step saves there. MEASURED on the Mac: `ms`, and in
## `before` and `leaves` the parts named so in Runtime/teamb/speed2.md; everything else is an ESTIMATE from the pass times of profile 1, scaled to round 3. before: what this version saves before the
## governor does anything. `out`: work outside the main picture, which the engine's clock does not see.
const SPOTS := {
	"ocean-day": {"ms": 35.8, "out": 2.6, "before": 1.5, "lod": 0.5, "sun": 0.4, "radius": 0.2, "ssr": 0.0, "leaves": 1.7, "crowd": 0.2, "switched": 2.0, "bare": 5.8},
	"ocean-dusk": {"ms": 45.0, "out": 4.1, "before": 1.3, "lod": 0.45, "sun": 0.0, "radius": 0.2, "ssr": 0.0, "leaves": 1.8, "crowd": 0.2, "switched": 0.6, "bare": 4.9},
	"ocean-night": {"ms": 45.2, "out": 3.9, "before": 8.4, "lod": 0.45, "sun": 0.0, "radius": 0.2, "ssr": 0.0, "leaves": 0.7, "crowd": 0.2, "switched": 0.5, "bare": 0.5},
	"ocean-rain": {"ms": 48.9, "out": 8.5, "before": 1.6, "lod": 0.5, "sun": 0.0, "radius": 0.2, "ssr": 0.8, "leaves": 0.7, "crowd": 0.2, "switched": 2.0, "bare": 6.4},
	"brickell": {"ms": 44.0, "out": 2.5, "before": 2.6, "lod": 0.6, "sun": 0.5, "radius": 0.3, "ssr": 0.0, "leaves": 2.5, "crowd": 0.1, "switched": 2.0, "bare": 8.6}}
static func price(s: Dictionary, more: float, m: Node3D, q: Quality) -> float:
	var ms: float = s.ms - s.before; var B: Dictionary = Presets.TABLE.battery; var A: Dictionary = Presets.TABLE.balanced
	for k: Array in [["lod", q.view.mesh_lod_threshold], ["sun", m.rig.far], ["radius", m.tiles.radius], ["ssr", float(m.rig.env.ssr_max_steps)], ["leaves", q.now.leaves], ["crowd", m.director.core.density_scale]]: ms -= s[k[0]] * clampf((A[k[0]] - k[1]) / (A[k[0]] - B[k[0]]), 0.0, 1.0)
	ms -= s.switched * Quality.SWITCHED.filter(func(k: String) -> bool: return q._is.get(k) == "battery").size() / Quality.SWITCHED.size() + (s.bare if m.speed.bare >= 1.0 else 0.0)
	return ms * more * (0.45 + 0.55 * pow(q.view.scaling_3d_scale / 0.67, 2.0))
## A start in that street: `seconds` of it, the first `cover` s under the black of the start show. more: dearer by this factor. from: t -> another factor, for streets that change.
func _drive_real(s: Dictionary, more: float, seconds: float, cover := 0.0, from := Callable()) -> Dictionary:
	var m := FakeMain.new(); root.add_child(m); for c: Node in [m.rig, m.tiles, m.director, m.speed]: m.add_child(c)
	var g := Governor.new(); g.ceiling = 2; var q := Quality.new(); q.main = m; q.view = SubViewport.new(); q.jump("balanced"); var rng := RandomNumberGenerator.new(); rng.seed = 11
	var t := 0.0; var done := 0.0; var shown := 0.0; var clock: Array[float] = [0.0, 0.0, 0.0]; var out := {"start": snappedf(price(s, more, m, q), 0.1), "settled_s": 0.0, "sizes": 0, "turns": 0, "jump": 0.0, "at_once": 0}; var way := 0; var last_late := 0.0; var recent: Array[float] = []
	while t < seconds:
		var ms := price(s, more * (from.call(t) if from.is_valid() else 1.0), m, q) * rng.randf_range(0.96, 1.04)
		done = maxf(done, shown - 16.667) + ms; var next := maxf(ceilf(done / 16.667 - 0.02) * 16.667, shown + g.pace()); var span := next - shown; shown = next      # a picture waits for the display's next refresh; the chip works on meanwhile, so 40 ms show as 33 and 50 by turns
		t += span / 1000.0; clock.append(maxf(ms - s.out * more, 1.0)); var gpu: float = clock.pop_front(); recent.append(ms); if recent.size() > 30: recent.pop_front()
		if recent.reduce(func(a: float, b: float) -> float: return a + b) / recent.size() > 34.0: last_late = t      # the mean of thirty wavers by half a millisecond
		g.covered = t < cover; q.covered = g.covered; g.waiting = q.waiting(); g.arriving = q.late and not q.settled(); var was := g.rung; var scale := q.view.scaling_3d_scale
		var r := g.observe(g.cost(gpu, 6.0, span), span / 1000.0, scale, 0.5782, 1.0); q.late = g.pressed; q.rush = g.pressed and g.far_over
		if OS.has_environment("P992_SAY") and not r.is_empty(): print("      %.1f s: %s, frame %.1f ms, extra %.1f" % [t, r, ms, g.extra_ms])
		if r.has("scale"): q.resize(r.scale, r.scale < scale)
		if r.has("rung"): m.preset_name = Presets.ORDER[g.tier]; q.glide(g.rung); var d := signi(g.rung - was); out.turns += int(way != 0 and d != way); way = d
		if r.has("pace"): out.pace = r.pace
		var far: float = q.now.sun; var left := q._queue.size(); q.step(g.pace() / 1000.0 if ms <= g.pace() else span / 1000.0)
		if not g.covered: out.jump = maxf(out.jump, absf(far - q.now.sun)); out.at_once = maxi(out.at_once, left - q._queue.size())
		out.sizes += int(q.view.scaling_3d_scale != scale and not g.covered)
	out.settled_s = snappedf(last_late, 0.1); out.rung = g.rung; out.scale = snappedf(q.view.scaling_3d_scale, 0.001); out.end = snappedf(price(s, more * (from.call(t) if from.is_valid() else 1.0), m, q), 0.1); q.view.free(); m.free(); return out
func _settle() -> void:
	for id: String in SPOTS:
		var r := _drive_real(SPOTS[id], 1.0, 400.0); print("%s, round 3 %.1f ms: %s" % [id, SPOTS[id].ms, r]); ok(r.end <= 33.3 and r.settled_s < 20.0 and r.turns == 0 and r.sizes <= 2 and r.jump <= 2.5 and r.at_once <= 1 and not r.has("pace"), "%s settles at 30 pictures a second and stays %s" % [id, r])
		r = _drive_real(SPOTS[id], 1.0, 200.0, 2.6); print("    begun under the start show's black: %s" % r); ok(r.settled_s < 2.6 and r.sizes == 0 and r.turns == 0, "%s: everything has happened before the black opens %s" % [id, r])
	for ms: float in [45.0, 50.0, 55.0, 60.0]: print("ocean-rain, balanced costs %.0f ms: %s" % [ms, _drive_real(SPOTS["ocean-rain"], ms / 47.3, 300.0)])
	# Into a dear street, out of it and in again every two minutes; and a dry day after a night of rain.
	var swing := _drive_real(SPOTS["ocean-rain"], 1.0, 1800.0, 0.0, func(t: float) -> float: return 1.0 if fposmod(t, 240.0) < 120.0 else 0.62); print("dear and cheap streets by turns: %s" % swing); ok(swing.turns <= 14 and swing.sizes <= 14, "no pumping between streets %s" % swing)
	var day := _drive_real(SPOTS["ocean-day"], 1.0, 1500.0, 0.0, func(t: float) -> float: return 1.35 if t < 200.0 else 0.80); print("a dear hour, then a cheap one: %s" % day); ok(day.rung >= 0 and day.end < 33.0, "the last rung is not kept for ever %s" % day)

## A street probe (six pictures of the street in one frame) never starts in the frame of a tile that comes in or of the sea's mirror picture.
func _apart() -> void:
	var p := P992StreetProbes.new(); p.mirror = false; root.add_child(p); var way := PackedVector3Array(); for i in range(1, 27): way.append(Vector3(0, 0, -10.0 * i))
	for i in 12: p.later = true; p.update(Vector3.ZERO, way, 0.03); ok(not p.just and p._cook.is_empty() and p._job.is_empty(), "waits") if i == 11 else null
	p.later = false; p.update(Vector3.ZERO, way, 0.03); ok(p.just and not p._cook.is_empty(), "and starts in the next free frame"); p.update(Vector3.ZERO, way, 0.03); ok(not p.just, "says so for one frame only"); p.free()

func _steps() -> void:
	var rng := RandomNumberGenerator.new(); rng.seed = 3
	for hz: float in [60.0, 59.95, 120.0]:
		var p := Pace.new(); p.refresh = 1.0 / roundf(hz); var real := 0.0; var out := 0.0; var worst := 0.0; var jitter := 0.0; var before := 0.0
		for i in 18000:      # ten minutes, each time wavering by up to 5 ms round two (four) refreshes
			var now := rng.randf_range(-0.005, 0.005); var d := 1.0 / hz * roundf(hz / 30.0) + now - before; before = now; real += d; var s := p.step(d); out += s; if i > 5: worst = maxf(worst, absf(s - 1.0 / 30.0)); jitter = maxf(jitter, absf(d - 1.0 / 30.0))
		ok(worst < 0.0006 and jitter > 0.008, "even steps at %s Hz: %.2f ms instead of %.2f" % [hz, worst * 1000.0, jitter * 1000.0]); ok(absf(real - out) < 0.02, "no time lost in ten minutes (%.4f s)" % (real - out))
	var q := Pace.new(); for i in 10: q.step(1.0 / 30.0)
	ok(absf(q.step(0.0667) - 0.0667) < 0.001 and absf(q.step(1.0 / 30.0) - 1.0 / 30.0) < 0.001, "a picture that really stayed twice as long moves the car twice as far, once"); ok(q.step(3.0) == 0.1 and q.step(0.0) == 0.0, "a long gap is not driven after")

class Parts:      # tiles ready at once
	var tile_size := 256.0; var near := 9000.0
	func wanted(x: float, z: float, r: float) -> Array[Vector2i]:
		var out: Array[Vector2i] = []
		for j in range(floori((z - r) / 256.0), floori((z + r) / 256.0) + 1): for i in range(floori((x - r) / 256.0), floori((x + r) / 256.0) + 1): out.append(Vector2i(i, j))
		return out
	func lods(_t: Vector2i) -> Array: return [{"max_distance": near, "bytes": 1048576}, {"max_distance": 9000.0, "bytes": 1048576}]
	func begin(_t: Vector2i, _l: int) -> bool: return true
	func poll(_t: Vector2i, _l: int) -> int: return 1
	func take(_t: Vector2i, _l: int) -> Node3D: return Node3D.new()
func _entering() -> void:
	var s := Streamer.new(); root.add_child(s); s.radius = 1000.0; var src := Parts.new(); s.start(src); var ahead := PackedFloat64Array([128.0, 0.0, 28.0]); s.update(128.0, 128.0, ahead, true); ok(s.loaded.size() == 81 and s.jobs.is_empty(), "loaded at once, no tile left half way (%d)" % s.loaded.size())
	src.near = 100.0; var gaps := 0; var most := 0; var hidden := 0; var frames := 0; var told := []; s.entered.connect(func(_n: Node3D, t: Vector2i, _l: int) -> void: told.append(t))
	while frames < 6000:
		frames += 1; var before := s.get_child_count(); var a := s.added; s.update(128.0, 128.0, ahead); most = maxi(most, maxi(s.added - a, before - s.get_child_count()))
		if s.loaded.size() != 81: gaps += 1
		hidden += int(s.loaded.values().any(func(v: Dictionary) -> bool: return not v.node.visible))
		if s.loaded.values().filter(func(v: Dictionary) -> bool: return v.lod == 1).size() >= 72 and s.jobs.is_empty() and s._gone.is_empty(): break
	ok(gaps == 0 and hidden == 0, "the old level of a tile stays until the new one is shown"); ok(most <= 1 and told.size() >= 72, "never more than one tile in or out a frame (%d, %d told, %d frames)" % [most, told.size(), frames]); ok(s.get_child_count() == 81, "nothing left behind")
	s.radius = 500.0; for i in 200: s.update(128.0, 128.0, ahead)
	var front: int = s.loaded.keys().filter(func(t: Vector2i) -> bool: return t.y == -3).size(); var due: int = range(-4, 5).filter(func(i: int) -> bool: return s._distance(Vector2i(i, -3), 128.0, 128.0) <= 1100.0).size(); var back: int = s.loaded.keys().filter(func(t: Vector2i) -> bool: return t.y == 4).size(); ok(front == due and due > 5 and back == 0, "a smaller radius: behind goes, in front stays until passed (%d, %d)" % [front, back])
	for i in 200: s.update(128.0, 1500.0, PackedFloat64Array([128.0, 0.0, 1400.0]))
	ok(s.loaded.keys().all(func(t: Vector2i) -> bool: return s._distance(t, 128.0, 1500.0) <= 1100.0), "but not for ever"); s.start(src); s.free()

class FakePad extends Node:
	var _rows := PackedFloat32Array(); var at: Array[Vector3] = []
	func count() -> int: return at.size()
	func lamp_on(_a: Vector3, _l: Node, _c: bool) -> float: return 0.0
	func put(a: Vector3, _q: Vector2, _y: float, _w: float, _k: float, _f: Vector2) -> void: at.append(a)
func _feet() -> void:
	var S: GDScript = load("res://core/shadow_plan.gd"); var rng := RandomNumberGenerator.new(); rng.seed = 5
	for i in 200:
		var p := Vector2(rng.randf_range(-3.0, 3.0), rng.randf_range(-3.0, 3.0)); var r: float = S.REACH / S.CELL_M; var c: Array = S.near_cells(p, r); var q := p + Vector2.from_angle(rng.randf() * TAU) * r * sqrt(rng.randf()) * 0.999
		if not c.has(Vector2i(q.floor())) or c.size() > 25 or c[0] != Vector2i(p.floor()): ok(false, "squares near the camera %s %s %s" % [p, q, c]); break
	ok(true, "every point within reach lies in a listed square")
	var pad: Object = load("res://light/contact.gd").new(); var want := Basis(Vector3.UP, 0.5).scaled_local(Vector3(3.0, 1.0, 6.0)); pad.open(); pad.put(Vector3(1, 2, 3), Vector2(3.0, 6.0), 0.5, 1.0, 1.0, Vector2(0.6, 0.8)); var b: PackedFloat32Array = pad._rows
	var got := Basis(Vector3(b[0], b[4], b[8]), Vector3(b[1], b[5], b[9]), Vector3(b[2], b[6], b[10])); ok(got.is_equal_approx(want) and Vector3(b[3], b[7], b[11]) == Vector3(1, 2, 3), "the shade under a turned car turns with it %s" % got); pad.free()
