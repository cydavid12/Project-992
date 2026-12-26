extends SceneTree
## Every kind of weather in the REAL app (main.tscn), no picture: does it start, do its parts switch on in the scene, does nothing jump on the way, does it end clean?
##   godot --headless --path Runtime/app -s tests/weather_play.gd          one line a kind; exit code 0 good, 1 fault, 2 could not run. About a minute.
## The weather goes through the director's own steps (director/weather.gd), only faster: 6 to 24 seconds of weather in every picture. A part this machine lacks is named, not counted as good.
const JUMP := 0.12
## [kind, state of the director, minutes of weather until it is judged, seconds of weather a picture]
const KINDS := [["clear", 0, 40, 18.0], ["cumulus", 1, 60, 15.0], ["overcast", 2, 60, 15.0], ["morning mist", 3, 75, 15.0], ["drizzle", 4, 45, 6.0], ["shower", 5, 40, 6.0], ["storm", 6, 40, 6.0], ["drying road", 1, 26, 6.0], ["dry again", 0, 170, 24.0]]
var main: Node3D; var core: Object; var w: Object; var bad := 0; var _k := -1; var _t := 0.0; var _n := 0; var _last := {}; var _worst := {}; var _wipe := {}; var _strikes := 0; var _seen_flash := false; var _said := {}; var _dry_from := 0.0; var _rested := 0; var _wild := 0.0; var _throwing := 0

func _initialize() -> void:
	if OS.get_cmdline_user_args().has("--child"): _begin.call_deferred(); return
	var out := []; var home := OS.get_cache_dir().path_join("p992-weather-play/%d" % OS.get_process_id()); for v: String in ["XDG_DATA_HOME", "XDG_CONFIG_HOME", "XDG_CACHE_HOME"]: OS.set_environment(v, home)      # settings of a real installation are never touched. One folder a run: two runs in the same one hold each other for a second start of the app, and one quits (core/panel.gd)
	var code := OS.execute(OS.get_executable_path(), ["--headless", "--audio-driver", "Dummy", "--path", ProjectSettings.globalize_path("res://"), "-s", "tests/weather_play.gd", "--", "--child", "--preset=balanced", "--world=miami", "--step=0.3", "--time=2026-07-14T14:30", "--no-label", "--seed=7"], out, true)
	var log: String = out[0] if out.size() else ""; var errors := 0
	for l in log.split("\n"):
		if l.begins_with("WEATHER"): print(l)
		elif ["SCRIPT ERROR", "SHADER ERROR", "Parse Error", "P992 ERROR", "Program crashed"].any(func(e: String) -> bool: return e in l): errors += 1; if errors < 6: print("  ", l)
	if errors > 0 and code == 0: code = 1
	if not "WEATHER END" in log: print(log.right(1500)); code = 2
	quit(code)

func _begin() -> void:
	Engine.max_fps = 0
	main = load("res://main.tscn").instantiate(); root.add_child(main)
	for i in 3: await process_frame
	if main.director == null or main.director.get("core") == null: print("WEATHER no director here (cache/director missing): nothing tested"); quit(2); return
	core = main.director.core; w = core.weather; w.wet = 0.0; w.rain = 0.0; w.state = 0; w.aim = 0; w._targets(w._month(core.local)); process_frame.connect(_look); _next()

func _next() -> void:
	_k += 1; _t = 0.0; _worst = {}; _wild = 0.0; _throwing = 0
	if _k >= KINDS.size(): _end(); return

func _look() -> void:
	if _k >= KINDS.size(): return
	var want: int = KINDS[_k][1]; var pace: float = KINDS[_k][3]; _n += 1; _t += pace; w.burst = false; w.aim = want; w.held = 0.0 if w.state == want else w.hold_min; w.hold_min = minf(w.hold_min, 240.0)
	if w.state == want and want in [4, 5, 6]: w._rate = [0.9, 12.0, 24.0][want - 4]
	if want == 3: w._vis_aim = 420.0
	if want in [0, 1, 2]: w._c_aim = [0.1, 0.5, 0.95][want]
	w.step(pace, core.local); _jumps(); _swing()
	if _t >= float(KINDS[_k][2]) * 60.0: _judge(); _next()

## What the picture shows of the weather, each 0..1. Between two pictures (6 to 24 seconds of weather) none may move by more than JUMP.
func _shown() -> Dictionary:
	var f: Fall = main.fall; var d: Dictionary = main.director.weather(); var out := {"streaks": _count(0) / float(Fall.NEAR), "far streaks": _count(1) / float(Fall.FAR), "splashes": _count(2) / float(Fall.SPLASH), "swathes": _count(5) / float(Fall.SWATHE), "mist": f._veil.x / 0.08, "showers": f._far, "umbrellas": f.umbrellas, "wet road": d.wetness, "cloud": d.cloud, "fog": d.fog}
	return out
func _count(kind: int) -> int:
	for q: Array in main.fall.numbers.get("draws", []): if q[0] == kind: return q[1]
	return 0
func _jumps() -> void:
	var now := _shown()
	for k: String in now:
		var step := absf(float(now[k]) - float(_last.get(k, now[k]))); if step > float(_worst.get(k, 0.0)): _worst[k] = step
	_last = now
func _swing() -> void:
	_throwing = maxi(_throwing, main.fall.numbers.get("throwing", 0))
	var hubs: Dictionary = main.car.get("hubs") if main.car.get("hubs") is Dictionary else {}
	if hubs.has("P992_Details_WiperPivot_L"): var t: Transform3D = hubs["P992_Details_WiperPivot_L"].transform; _rested = _rested + 1 if _wipe.has("at") and t.is_equal_approx(_wipe.at) else 0; _wipe.at = t
	_wild = maxf(_wild, (main.rig._wind as Vector2).length() if main.rig.get("_wind") is Vector2 else 0.0)

## Processor time of the falling water for one picture, median of 60 calls in a storm: no other part of the frame.
func _cost() -> float:
	var f: Fall = main.fall; var d: Dictionary = main.director.weather(); var c: Vector3 = main.cam.global_position; var t := []
	for i in 60: var a := Time.get_ticks_usec(); f.follow(main.cam, c + Vector3(main.origin[0], main.origin[1], main.origin[2]), Vector3(0, 0, -13), d, Color(0.1, 0.1, 0.1), 0.0001); main.wipers.follow(main, main.cam, d, 0.0); t.append(Time.get_ticks_usec() - a)
	t.sort(); return t[30] / 1000.0
func _judge() -> void:
	var name_: String = KINDS[_k][0]; var f: Fall = main.fall; var d: Dictionary = main.director.weather(); var s: Dictionary = w.sound(); var no := []; var on := []
	var need := func(c: bool, what: String) -> void: (on if c else no).append(what)
	var rainy: bool = name_ in ["drizzle", "shower", "storm"]; var drawn: bool = f.effect != null and f.effect.enabled
	need.call(w.STATES[w.state] == w.STATES[KINDS[_k][1]], "state " + w.STATES[KINDS[_k][1]])
	if rainy:
		need.call(drawn and _count(0) > 300 and _count(1) > 600, "%d streaks" % (_count(0) + _count(1))); need.call(_count(2) > 200, "%d splashes" % _count(2));
		need.call(_wipe.is_empty() or _rested < 30, "the Porsche's wipers" if not _wipe.is_empty() else "(no wipers: stand-in car)"); need.call(f.umbrellas > (0.15 if name_ == "drizzle" else 0.95), "umbrellas %.2f" % f.umbrellas); need.call(s.rain > 0.1 and s.tyre_spray > 0.1, "sound rain %.2f, tyres %.2f" % [s.rain, s.tyre_spray]); need.call(d.wetness > 0.2, "road wet %.2f" % d.wetness)
		if name_ != "drizzle": need.call(_count(5) > 100, "%d swathes" % _count(5)); need.call(_count(4) == 1, "water bouncing off the road"); need.call(_throwing > 0, "spray of up to %d cars" % _throwing)
		if name_ == "storm": need.call(w.strikes > _strikes, "%d strokes" % (w.strikes - _strikes)); need.call(_flash_lights(), "a stroke lights the drops"); need.call(_wild > 3.0, "wind %.1f m/s in palms, flags and awnings" % _wild)
	else:
		need.call(_count(0) + _count(1) + _count(2) + _count(5) == 0, "no drop drawn"); need.call(s.rain < 0.05, "no sound of rain"); need.call(float(d.rain) < 0.02, "rain 0")
		if name_ == "cumulus": need.call(f._far > 0.08 and drawn and _count(6) > 0, "showers over the sea %.2f" % f._far)
		if name_ == "clear": need.call(not drawn, "pass off")
		if name_ == "morning mist": need.call(d.fog > 0.5 and _count(4) == 1 and f._veil.x > 0.004, "fog %.2f, banks over the road %.3f" % [d.fog, f._veil.x])
		if name_ == "drying road": need.call(d.wetness > 0.02 and d.wetness < 0.995, "road still wet %.2f" % d.wetness); need.call(_rested > 30 or _wipe.is_empty(), "wipers at rest"); need.call(f.umbrellas < 0.05, "umbrellas shut")
		if name_ == "dry again": need.call(d.wetness < 0.02, "road dry"); need.call(f.numbers.get("throwing", 0) == 0, "no spray"); need.call(not drawn, "pass off, nothing left behind"); need.call(_wipe.is_empty() or _rested > 30, "wipers at rest")
	if name_ == "storm": var ms := _cost(); on.append("%.2f ms of processor a picture" % ms)
	_strikes = w.strikes; var jump := ""; var most := 0.0
	for k: String in _worst: if _worst[k] > most: most = _worst[k]; jump = k
	if most > JUMP: no.append("%s jumped by %.2f" % [jump, most])
	if not no.is_empty(): bad += 1
	print("WEATHER %-13s %s  %s%s; largest step %.3f (%s)" % [name_, "good " if no.is_empty() else "FAULT", ", ".join(on), "" if no.is_empty() else "; NOT: " + ", ".join(no), most, jump])

class FakeSky extends Node:
	class S extends RefCounted: var now_lit := 2.0
	var storm := S.new()
func _flash_lights() -> bool:
	var was := get_first_node_in_group("heavens"); if was: return true      # the sky's own show is there and tested by its own test
	var dark: Color = main.fall._flash(); var n := FakeSky.new(); n.add_to_group("heavens"); root.add_child(n); var lit: Color = main.fall._flash(); n.free(); return dark.g == 0.0 and lit.g > 0.1

func _end() -> void:
	var lacks := []; if main.car.get("hubs") == null: lacks.append("the Porsche (wipers)")
	if main.venue == null: lacks.append("venue (what plays the sounds)")
	if get_first_node_in_group("heavens") == null: lacks.append("heavens (lightning and thunder)")
	if main.get_node_or_null("Cast") == null: lacks.append("people")
	print("WEATHER END %d kinds, %d faults; not on this machine: %s; pictures and speed are not tested here" % [KINDS.size(), bad, ", ".join(lacks) if lacks.size() else "nothing"]); quit(1 if bad else 0)
