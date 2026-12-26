class_name Governor extends RefCounted
## Automatic quality: which rung of the ladder (core/presets.gd) the picture stands on, so that every frame is there in time. Four presets with small steps between
## them; core/quality.gd walks from rung to rung so slowly that nobody sees it. Render size goes last, never below the floor. If even that is not enough the pace drops
## to an even one: 20 steady pictures look calmer than a mix of 30 and 20. Slow on purpose: a hitch moves nothing, and a rung that failed is not tried again soon.
const WINDOW := 45                   # frames between two looks at the clock
const LATE := 0.98                   # above this share of the target the frame does not fit
const ROOM := 0.62                   # below this share there is room for a small step, below ROOM_BIG for the next preset
const ROOM_BIG := 0.55
const UNEVEN := 1.25                 # so far over the target, with nothing left to give, the pace goes down
const SURVIVED_S := 180.0            # a step up that held so long was right
var target_ms := 33.3
var tier := 1:                       # the preset of the present rung; writing it puts the governor on that preset's own rung
	set(v): tier = v; if Presets.tier_of(rung) != v: rung = Presets.rung_of(v)
var rung := Presets.rung_of(1)
var ceiling := 3
var changes := 0
var heat := 0                        # the Mac's own word: from 1 on nothing gets richer
var waiting := false                 # a switch or a new size has been decided but waits for a hidden moment
var arriving := false                # the last cut is still sliding in: its saving is not in the clock yet
var pressed := false                 # the last look found the frame too long
var pace_ms := 0.0                   # 0: the target; else the longer, even time per picture
var refresh_hz := 60.0
var extra_ms := 0.0                  # work of the graphics chip outside the main picture (sky, sea, probes), seen only while frames are late
var _work := PackedFloat64Array(); var _gpu := PackedFloat64Array(); var _between := PackedFloat64Array(); var _late := 0
var _hold := 0.0; var _good := 0.0; var _since_up := 1e9; var _wait := 60.0; var _no_climb := 0.0; var _stuck := 0; var _calm := 0.0

## What one frame costs. The engine times only the main picture, so while the chip is the bottleneck the rest is learned from the time between two pictures:
## the mean of a window without its three longest, for a display shows 35 ms as a mix of 33 and 50. While frames are in time the interval says nothing: it is the pace itself.
func cost(gpu_ms: float, cpu_ms: float, interval_ms: float) -> float:
	if gpu_ms <= 0.0: return maxf(cpu_ms, interval_ms * (0.8 if interval_ms < target_ms * 1.1 else 1.0))
	_gpu.append(gpu_ms); _between.append(interval_ms)
	if _gpu.size() >= WINDOW:
		_gpu.sort(); _between.sort(); var mean := 0.0; var gpu := _gpu[WINDOW / 2]
		for i in WINDOW - 3: mean += _between[i] / (WINDOW - 3)
		if mean > pace() * 1.02 and gpu > pace() * 0.6 and gpu > cpu_ms: extra_ms = lerpf(extra_ms, clampf(mean - gpu, 0.0, 8.0), 0.5)
		else: extra_ms *= 0.995
		_gpu.clear(); _between.clear()
	return maxf(gpu_ms + extra_ms, cpu_ms)

func pace() -> float: return pace_ms if pace_ms > 0.0 else target_ms

## `work_ms`: what the frame costs (cost()); delta: its real length. Returns {}, {scale}, {rung, tier} or {pace}.
func observe(work_ms: float, delta: float, scale: float, lo: float, hi: float) -> Dictionary:
	_hold -= delta; _no_climb -= delta; _since_up += delta
	if tier > ceiling: rung = Presets.rung_of(ceiling); return _changed({"rung": rung, "tier": _tier()}, 6.0)
	_work.append(work_ms); _late += int(delta * 1000.0 > pace() * 1.25)
	if _work.size() < WINDOW: return {}
	_work.sort(); var mid := _work[WINDOW / 2]; var load_ := mid / target_ms; var missed := float(_late) / WINDOW; _work.clear(); _late = 0
	if pace_ms > 0.0: return _paced(mid, scale, lo)
	_good = _good + WINDOW * target_ms / 1000.0 if load_ < ROOM and missed < 0.05 and heat < 1 else 0.0
	if _hold > 0.0: return {}
	# The median, so one long frame (a tile, another app) changes nothing. Late frames count only when our own work could be the reason.
	pressed = load_ > LATE or missed > 0.08 and load_ > 0.85
	if pressed: return {} if arriving and (load_ < 1.2 or rung == 0) else _less(load_, mid, scale, lo)      # a little late: first see what the last cut brings
	_stuck = 0
	if _good > 12.0 and _no_climb <= 0.0:
		_good = 0.0; var next := rung + 1; var slide := Presets.tier_of(next) == tier
		# First back up the slides nobody sees, then size, then the next preset.
		if waiting and not slide: return {}
		if not slide and scale < hi - 0.005: _since_up = 0.0; return _changed({"scale": minf(hi, scale * clampf(sqrt(0.72 / load_), 1.06, 1.2))}, 8.0)
		if next <= Presets.rung_of(ceiling) and (slide or load_ < ROOM_BIG): rung = next; _since_up = 0.0; return _changed({"rung": rung, "tier": _tier()}, 8.0)
	return {}

## Down: one rung, more when far over; then render size to the floor; then an even pace.
func _less(load_: float, mid: float, scale: float, lo: float) -> Dictionary:
	if _since_up < SURVIVED_S: _wait = minf(_wait * 2.0, 1800.0); _since_up = SURVIVED_S      # the last step up was the mistake: leave it for longer each time
	elif _since_up > SURVIVED_S * 5.0: _wait = 60.0
	_no_climb = _wait; _good = 0.0
	if rung > 0:
		rung = maxi(0, rung - (Presets.STEPS.size() + 1 if load_ > 1.5 else 3 if load_ > 1.2 else 1)); return _changed({"rung": rung, "tier": _tier()}, 3.0 if load_ > 1.2 else 6.0)
	if scale > lo + 0.005: return _changed({"scale": maxf(lo, scale * minf(sqrt(0.85 / load_), 0.95))}, 4.0)      # all of it at once: each new size shows
	# Slower and even also when it costs little: a 120 Hz display has 24 steady pictures between 30 and 20.
	_stuck = _stuck + 1 if load_ > UNEVEN or load_ > 1.06 and even(mid, refresh_hz, target_ms) < mid * 1.2 else 0
	if _stuck >= 4: _stuck = 0; pace_ms = even(mid, refresh_hz, target_ms); return _changed({"pace": pace_ms}, 10.0) if pace_ms > target_ms * 1.1 else _changed({}, 10.0)
	return {}

## On the slower pace: quicker again after 10 s in which the work would fit a shorter time (the full pace when it fits that, else the even one in between: a stretch
## that needs 45 ms after one that needed 95 must not stay at 10 pictures a second); slower still when it does not fit this one.
func _paced(mid: float, _scale: float, _lo: float) -> Dictionary:
	var fit := 0.0 if mid < target_ms * 0.93 else even(mid * 1.05, refresh_hz, target_ms)
	_calm = _calm + WINDOW * pace_ms / 1000.0 if fit < pace_ms - 1.0 else 0.0; _fit = maxf(_fit, fit) if _calm > 0.0 else 0.0
	if _hold > 0.0: return {}
	if _calm > 10.0:
		_calm = 0.0; pace_ms = _fit if _fit > target_ms * 1.1 else 0.0; _fit = 0.0; return _changed({"pace": pace()}, 10.0)
	if mid > pace_ms * 1.1 and pace_ms < 99.0: pace_ms = even(mid, refresh_hz, target_ms); return _changed({"pace": pace_ms}, 10.0)
	return {}
var _fit := 0.0                      # the slowest time those seconds asked for

## The shortest time per picture that the work fits in, the display can show evenly (whole refreshes) and is no shorter than the target. Never under 10 pictures a second.
static func even(work_ms: float, hz: float, least_ms: float) -> float:
	var one := 1000.0 / (hz if hz > 20.0 else 60.0); return minf(ceilf(maxf(work_ms * 1.03, least_ms) / one - 0.02) * one, 100.0)

## What the last run ended with, so that a start does not begin with a minute of late pictures. A bad or old file is no file.
func recall(path: String) -> void:
	var c := ConfigFile.new(); rung = Presets.rung_of(mini(1, ceiling)); _tier()
	if path == "" or c.load(path) != OK: return
	var r: Variant = c.get_value("governor", "rung", rung)
	if r is int and Time.get_unix_time_from_system() - float(c.get_value("governor", "at", 0.0)) < 7.0 * 86400.0: rung = clampi(r, 0, rung); _tier()      # never richer than balanced: that is earned anew
func remember(path: String) -> void:
	if rung == _kept or ceiling < 2: return      # held down by heat or battery: says nothing about the next start
	var c := ConfigFile.new(); c.set_value("governor", "rung", rung); c.set_value("governor", "at", Time.get_unix_time_from_system()); if c.save(path) == OK: _kept = rung
var _kept := -1

func _tier() -> int: tier = Presets.tier_of(rung); return tier
func _changed(d: Dictionary, hold: float) -> Dictionary: _hold = hold; changes += 1; return d
