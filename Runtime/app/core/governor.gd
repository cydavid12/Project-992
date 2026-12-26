class_name Governor extends RefCounted
## Automatic quality: which rung of the ladder (core/presets.gd) the picture stands on, so that every frame is there in time. Four presets with small steps between
## them; core/quality.gd walks from rung to rung so slowly that nobody sees it. How many rungs at once: as many as Presets.saves() says the time needs, so that a street that costs
## 50 ms is not left in small steps over a minute. While something covers the picture (the black of the start show) it looks quicker and everything holds at once.
## Render size goes last, never below the floor. If even that is not enough the pace drops
## to an even one: 20 steady pictures look calmer than a mix of 30 and 20. Slow on purpose: a hitch moves nothing, and a rung that failed is not tried again soon.
const WINDOW := 45                   # frames between two looks at the clock
const QUICK := 20                    # while frames are far too long, and
const COVERED := 10                  # while nobody sees the picture
const SETTLE := 5                    # frames left out after a change made behind the cover: the chip's clock answers some frames late
const FAR_OVER := 1.06               # above this share of the target every quick way is taken
const LATE := 0.965                  # above this share of the target the frame does not fit
const ROOM := 0.62                   # below this share there is room for a small step, below ROOM_BIG for the next preset
const ROOM_BIG := 0.55
const CLIMB := 0.88                  # the frame must still cost less than this share after a step up
const UNEVEN := 1.25                 # so far over the target, with nothing left to give, the pace goes down
const AIM := 0.93                    # share of the target the frame shall cost after a cut
const AIM_NEAR := 0.95              # the same when it was only a little too dear
const BY_SIZE := 0.55                # share of the frame that grows with the number of its pixels (estimate, Runtime/teamb/speed2.md)
const SURVIVED_S := 180.0            # a step up that held so long was right
var target_ms := 33.3
var tier := 1:                       # the preset of the present rung; writing it puts the governor on that preset's own rung
	set(v): tier = v; if Presets.tier_of(rung) != v: rung = Presets.rung_of(v)
var rung := Presets.rung_of(1)
var ceiling := 3
var changes := 0
var heat := 0                        # the Mac's own word: from 1 on nothing gets richer
var waiting := false                 # a switch or a new size has been decided but waits for a hidden moment
var covered := false                 # nobody sees the picture now: changes hold at once
var arriving := false                # the last cut is still sliding in: its saving is not in the clock yet
var pressed := false                 # the last look found the frame too long
var far_over := false                # and by how much: more than FAR_OVER
var pace_ms := 0.0                   # 0: the target; else the longer, even time per picture
var refresh_hz := 60.0
const EXTRA := 3.0
var extra_ms := EXTRA                  # work of the graphics chip outside the main picture (sky, sea, probes), seen only while frames are late. Before it is known: what round 3 saw on the Mac by day and at night (2.5 to 4)
var _work := PackedFloat64Array(); var _gpu := PackedFloat64Array(); var _between := PackedFloat64Array(); var _late := 0
var _skip := 0; var _hold := 0.0; var _good := 0.0; var _since_up := 1e9; var _wait := 60.0; var _no_climb := 0.0; var _stuck := 0; var _calm := 0.0

## What one frame costs. The engine times only the main picture, so while the chip is the bottleneck the rest is learned from the time between two pictures:
## the mean of a window without its three longest, for a display shows 35 ms as a mix of 33 and 50. While frames are in time the interval says nothing: it is the pace itself.
func cost(gpu_ms: float, cpu_ms: float, interval_ms: float) -> float:
	if gpu_ms <= 0.0: return maxf(cpu_ms, interval_ms * (0.8 if interval_ms < target_ms * 1.1 else 1.0))
	if covered:      # ten frames; a very long one counts as one and a half: programs for the chip are still being built
		if _skip <= 0: _gpu.append(gpu_ms); _between.append(interval_ms)
		if _gpu.size() >= COVERED:
			_gpu.sort(); var sum := 0.0
			for b in _between: sum += minf(b, pace() * 1.6) / COVERED
			if sum > pace() * 1.03: extra_ms = clampf(sum - _gpu[COVERED / 2], 0.0, 12.0)
			_gpu.clear(); _between.clear()
		return maxf(gpu_ms + extra_ms, cpu_ms)
	_gpu.append(gpu_ms); _between.append(interval_ms)
	var n := _gpu.size()
	if n >= (QUICK if far_over else WINDOW):
		_gpu.sort(); _between.sort(); var mean := 0.0; var gpu := _gpu[n / 2]; var most := n - n / 15
		for i in most: mean += _between[i] / most
		if mean > pace() * 1.02 and gpu > pace() * 0.6 and gpu > cpu_ms: extra_ms = lerpf(extra_ms, clampf(mean - gpu, 0.0, 12.0), 0.7 if far_over else 0.5)
		else: extra_ms = lerpf(extra_ms, minf(extra_ms, EXTRA), 0.001)      # half of what was learned beyond the usual is forgotten in a quarter of an hour. Forgotten faster, the rain let the ladder climb and fall every five minutes
		_gpu.clear(); _between.clear()
	return maxf(gpu_ms + extra_ms, cpu_ms)

## Is there room for the next step up? Below "balanced" each step's price is known roughly (Presets.saves): it is taken when the frame would still fit with half as much again.
## With one limit for all, a night in the rain left the picture at its poorest for the whole dry day after it.
func room(load_: float) -> bool: return load_ < ROOM or rung < Presets.rung_of(1) and load_ * (1.0 + 1.5 * Presets.saves(rung + 1)) < CLIMB

func pace() -> float: return pace_ms if pace_ms > 0.0 else target_ms

## `work_ms`: what the frame costs (cost()); delta: its real length. Returns {}, {scale}, {rung, tier} or {pace}.
func observe(work_ms: float, delta: float, scale: float, lo: float, hi: float) -> Dictionary:
	_hold -= delta; _no_climb -= delta; _since_up += delta
	if covered: _hold = 0.0
	if _skip > 0: _skip -= 1; return {}
	if tier > ceiling: rung = Presets.rung_of(ceiling); return _changed({"rung": rung, "tier": _tier()}, 6.0)
	_work.append(work_ms); _late += int(delta * 1000.0 > pace() * 1.25)
	var n := _work.size(); var need := COVERED if covered else QUICK if far_over and pace_ms <= 0.0 else WINDOW
	if n < need: return {}
	_work.sort(); var mid := _work[n / 2]; var load_ := mid / target_ms; var missed := float(_late) / n; _work.clear(); _late = 0; far_over = load_ > FAR_OVER
	if pace_ms > 0.0: return _paced(mid, scale, lo)
	_good = _good + n * target_ms / 1000.0 if room(load_) and missed < 0.05 and heat < 1 else 0.0
	if _hold > 0.0: return {}
	# The median, so one long frame (a tile, another app) changes nothing. Late frames count only when our own work could be the reason.
	pressed = load_ > (AIM_NEAR if covered else LATE) or missed > 0.08 and load_ > 0.85 and not covered
	if pressed: return {} if arriving and not covered else _less(load_, mid, scale, lo)      # first see what the last cut brings
	_stuck = 0
	if _good > 16.0 and _no_climb <= 0.0:
		_good = 0.0; var next := rung + 1; var slide := Presets.tier_of(next) == tier
		# What was given last comes back first: size up to the preset's own, then the rungs, then more size, then the next preset.
		var own := maxf(Presets.TABLE[Presets.ORDER[tier]].scale, lo)
		if scale < minf(own, hi) - 0.005 and not waiting and load_ * (1.0 + 1.2 * BY_SIZE * (pow(own / scale, 2.0) - 1.0)) < CLIMB: _since_up = 0.0; return _changed({"scale": minf(own, hi)}, 8.0)
		if waiting and not slide: return {}
		if not slide and rung >= Presets.rung_of(1) and scale < hi - 0.005: _since_up = 0.0; return _changed({"scale": minf(hi, scale * clampf(sqrt(0.72 / load_), 1.06, 1.2))}, 8.0)
		if next <= Presets.rung_of(ceiling) and (rung < Presets.rung_of(1) or slide or load_ < ROOM_BIG): rung = next; _since_up = 0.0; return _changed({"rung": rung, "tier": _tier()}, 8.0)
	return {}

## Down: one rung, more when far over; then render size to the floor; then an even pace.
func _less(load_: float, mid: float, scale: float, lo: float) -> Dictionary:
	if _since_up < SURVIVED_S: _wait = minf(_wait * 2.0, 1800.0); _since_up = SURVIVED_S      # the last step up was the mistake: leave it for longer each time
	elif _since_up > SURVIVED_S * 5.0: _wait = 60.0
	_no_climb = _wait; _good = 0.0
	if rung > Presets.LOWEST:
		var stop := Presets.rung_of(1) if rung > Presets.rung_of(1) else Presets.LOWEST      # from "high" first to "balanced": its cuts are worth 6 to 10 ms (measured), more than the figures here say
		var over := 1.0 - (AIM if load_ > FAR_OVER else AIM_NEAR) / load_; rung -= 1; over -= Presets.saves(rung + 1)
		while over > 0.0 and rung > stop: over -= Presets.saves(rung); rung -= 1
		return _changed({"rung": rung, "tier": _tier()}, 1.0 if load_ > FAR_OVER else 6.0)
	if scale > lo + 0.005: return _changed({"scale": maxf(lo, scale * minf(sqrt(maxf(1.0 - (1.0 - 0.9 / load_) / BY_SIZE, 0.1)), 0.95))}, 4.0)      # with something to spare: each new size shows, there shall not be two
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

## What the last run ended with (`when`: situation()), so that a start does not begin with late pictures. A bad or old file is no file.
func recall(path: String, when := "") -> void:
	var c := ConfigFile.new(); rung = Presets.rung_of(mini(1, ceiling)); _tier()
	if path == "" or c.load(path) != OK: return
	var r: Variant = c.get_value("governor", "rung" + when, rung)
	if r is int and Time.get_unix_time_from_system() - float(c.get_value("governor", "at" + when, 0.0)) < 7.0 * 86400.0: rung = clampi(r, Presets.LOWEST, rung); _tier()      # never richer than balanced: that is earned anew
func remember(path: String, when := "") -> void:
	if [rung, when] == _kept or ceiling < 2: return      # held down by heat or battery: says nothing about the next start
	var c := ConfigFile.new(); c.load(path); c.set_value("governor", "rung" + when, rung); c.set_value("governor", "at" + when, Time.get_unix_time_from_system()); if c.save(path) == OK: _kept = [rung, when]
var _kept := []
## Day, night and rain cost differently: each keeps a rung of its own.
static func situation(night: float, wetness: float) -> String: return "_wet" if wetness > 0.3 else "_night" if night > 0.5 else "_day"

func _tier() -> int: tier = Presets.tier_of(rung); return tier
func _changed(d: Dictionary, hold: float) -> Dictionary:
	_hold = hold; changes += 1; _skip = SETTLE if covered else 0
	if covered: _gpu.clear(); _between.clear()
	return d
