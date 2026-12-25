extends RefCounted
## Traffic density multiplier for row TRA07: weekday/season/holiday shape, clamped to [0.4, 1.35]
## and slew-limited to 2 percent per simulated minute (also across midnight). Called once per
## simulated second from world_director._conditions.
const MIN := 0.4
const MAX := 1.35
const SLEW := 0.02            # max absolute change per simulated minute

var _last := 1.0              # last emitted factor
var _last_local := 0.0        # local time it was emitted at

## Circular distance in hours between two clock hours, in [0, 12].
static func _cdist(a: float, b: float) -> float:
	return absf(fposmod(a - b + 12.0, 24.0) - 12.0)

## Raised-cosine bump: 1 at center, 0 at width hours away, smooth in between.
static func _bump(h: float, center: float, width: float) -> float:
	var x := _cdist(h, center) / width
	if x >= 1.0:
		return 0.0
	return 0.5 * (1.0 + cos(PI * x))

static func _weekday(local: float) -> int:
	return Time.get_date_dict_from_unix_time(int(local)).weekday   # 0=Sun .. 6=Sat

static func _month(local: float) -> int:
	return Time.get_date_dict_from_unix_time(int(local)).month

static func _hour(local: float) -> float:
	return fposmod(local, 86400.0) / 3600.0

static func _is_holiday(local: float) -> bool:
	var d := Time.get_date_dict_from_unix_time(int(local))
	return (d.month == 1 and d.day == 1) or (d.month == 12 and d.day == 25)

## Raw (unsmoothed) density shape for this place and clock time.
static func _raw(place: String, local: float) -> float:
	var h := _hour(local)
	var wd := _weekday(local)
	var mo := _month(local)
	var weekend := wd == 0 or wd == 6
	var miami := place == "miami"
	var f := 1.0

	if wd >= 1 and wd <= 5:                       # working days: morning and evening peaks
		f += 0.25 * _bump(h, 8.0, 2.0)
		f += 0.20 * _bump(h, 18.0, 2.0)
	elif wd == 6:                                 # Saturday: late shopping peak and busy nights
		f += 0.30 * _bump(h, 16.0, 3.0)
		f += 0.20 * _bump(h, 22.0, 3.0)
	else:                                         # Sunday: calm mornings
		f -= 0.35 * _bump(h, 8.0, 4.0)

	if miami:                                     # Miami beach streets
		if weekend:
			f += 0.20 * _bump(h, 15.0, 5.0)     # weekend afternoons
			f += 0.15 * _bump(h, 22.0, 4.0)     # weekend nights
		if mo == 12 or mo == 1 or mo == 2 or mo == 3 or mo == 4:   # December to April
			f += 0.15

	if _is_holiday(local):                        # holidays: calm mornings
		f -= 0.30 * _bump(h, 8.0, 4.0)

	return clampf(f, 0.0, 2.0)

## Density factor for `place` at simulated unix time `local`; always in [MIN, MAX] and moving
## by at most SLEW per simulated minute.
func factor(place: String, local: float) -> float:
	var target := clampf(_raw(place, local), MIN, MAX)
	var dt := local - _last_local
	if dt < 0.0:
		dt = 0.0
	var max_delta := SLEW * dt / 60.0
	var lo := _last - max_delta
	var hi := _last + max_delta
	target = clampf(target, lo, hi)
	_last = target
	_last_local = local
	return clampf(target, MIN, MAX)
