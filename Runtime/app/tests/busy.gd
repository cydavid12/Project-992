extends SceneTree
## Tests for row TRA07 traffic density by weekday/season/holiday. Loads busy.gd directly; never relies on class_name.
## Each shape test uses a fresh Busy instance per call so the slew state never leaks between calls.
const Busy := preload("res://director/busy.gd")

var bad := 0; var n := 0
func ok(c: bool, what: String) -> void:
	n += 1
	if not c: bad += 1; print("FAIL ", what)

func _f(place: String, local: float) -> float:
	var b := Busy.new()
	return b.factor(place, local)

func _init() -> void:
	_year_range()
	_weekday_shapes()
	_saturday()
	_sunday()
	_miami()
	_holidays()
	_slew()
	_bounds()
	print("busy tests: %d checks, %d failed" % [n, bad]); quit(1 if bad else 0)

# one whole simulated year, stepping a minute at a time; factor stays in range and respects the slew.
func _year_range() -> void:
	var b := Busy.new()
	var local := 1735689600.0   # 2025-01-01 00:00 UTC
	var prev: float = b.factor("miami", local)
	var steps := 0
	while steps < 525600:       # minutes in a year
		var f: float = b.factor("miami", local)
		ok(f >= 0.4 - 1e-6 and f <= 1.35 + 1e-6, "factor in range at minute %d" % steps)
		if steps > 0:
			var max_delta := 0.02     # SLEW * 60s / 60s
			ok(absf(f - prev) <= max_delta + 1e-6, "slew per minute at minute %d" % steps)
		prev = f
		local += 60.0
		steps += 1

func _weekday_shapes() -> void:
	# Tuesday 2025-01-07: morning and evening peaks, midday lower.
	var tues := 1736208000.0   # 2025-01-07 00:00 (Tuesday)
	var f8: float = _f("new-york", tues + 8.0 * 3600.0)
	var f12: float = _f("new-york", tues + 12.0 * 3600.0)
	var f18: float = _f("new-york", tues + 18.0 * 3600.0)
	var f2: float = _f("new-york", tues + 2.0 * 3600.0)
	ok(f8 > f12, "tuesday morning peak busier than midday")
	ok(f18 > f12, "tuesday evening peak busier than midday")
	ok(f2 < f8, "tuesday early morning calmer than morning peak")
	# Friday 2025-01-03 similar.
	var fri := 1735862400.0   # 2025-01-03 00:00 (Friday)
	var f8f: float = _f("new-york", fri + 8.0 * 3600.0)
	var f12f: float = _f("new-york", fri + 12.0 * 3600.0)
	ok(f8f > f12f, "friday morning peak busier than midday")

func _saturday() -> void:
	var sat := 1735948800.0   # 2025-01-04 00:00 (Saturday)
	var f16: float = _f("new-york", sat + 16.0 * 3600.0)
	var f12: float = _f("new-york", sat + 12.0 * 3600.0)
	var f22: float = _f("new-york", sat + 22.0 * 3600.0)
	var f8: float = _f("new-york", sat + 8.0 * 3600.0)
	ok(f16 > f12, "saturday late shopping peak busier than midday")
	ok(f22 > f12, "saturday night busier than midday")
	ok(f8 < f16, "saturday morning calmer than late peak")

func _sunday() -> void:
	var sun := 1736035200.0   # 2025-01-05 00:00 (Sunday)
	var f8: float = _f("new-york", sun + 8.0 * 3600.0)
	var f12: float = _f("new-york", sun + 12.0 * 3600.0)
	var f20: float = _f("new-york", sun + 20.0 * 3600.0)
	ok(f8 < f12, "sunday calm morning")
	ok(f20 >= f8, "sunday evening not calmer than morning")

func _miami() -> void:
	# Weekend afternoons and nights busier; Dec-Apr season boost.
	var sat_dec := 1764979200.0   # 2025-12-06 00:00 (Saturday, December)
	var sat_jul := 1751673600.0   # 2025-07-05 00:00 (Saturday, July)
	var f13_dec: float = _f("miami", sat_dec + 13.0 * 3600.0)
	var f13_jul: float = _f("miami", sat_jul + 13.0 * 3600.0)
	ok(f13_dec > f13_jul, "miami december weekend afternoon busier than july")
	var f22_dec: float = _f("miami", sat_dec + 22.0 * 3600.0)
	var f10_dec: float = _f("miami", sat_dec + 10.0 * 3600.0)
	ok(f22_dec > f10_dec, "miami weekend night busier than morning")
	# weekday in season still gets season boost over out-of-season.
	var tue_dec := 1735862400.0   # 2025-01-03 (Friday, in season)
	var tue_jul := 1751443200.0   # 2025-07-03 (Thursday, out of season)
	var f15w_dec: float = _f("miami", tue_dec + 15.0 * 3600.0)
	var f15w_jul: float = _f("miami", tue_jul + 15.0 * 3600.0)
	ok(f15w_dec > f15w_jul, "miami season boost applies on weekdays too")

func _holidays() -> void:
	# 1 January and 25 December: calm mornings.
	var ny := 1735689600.0   # 2025-01-01 00:00 (Wednesday, but holiday overrides)
	var xmas := 1735104000.0 # 2024-12-25 00:00
	var f8_ny: float = _f("new-york", ny + 8.0 * 3600.0)
	var f12_ny: float = _f("new-york", ny + 12.0 * 3600.0)
	var f8_x: float = _f("new-york", xmas + 8.0 * 3600.0)
	var f12_x: float = _f("new-york", xmas + 12.0 * 3600.0)
	ok(f8_ny < f12_ny, "new year calm morning")
	ok(f8_x < f12_x, "christmas calm morning")
	# A normal weekday morning in January is NOT calm.
	var jan2 := 1735776000.0   # 2025-01-02 Thursday
	var f8_normal: float = _f("new-york", jan2 + 8.0 * 3600.0)
	var f12_normal: float = _f("new-york", jan2 + 12.0 * 3600.0)
	ok(f8_normal >= f12_normal, "normal january weekday morning not calm")

func _slew() -> void:
	var b := Busy.new()
	# Across midnight and a sharp change: factor moves at most 2% per minute.
	var local := 1735689600.0   # 2025-01-01 00:00
	var prev: float = b.factor("miami", local)
	var worst: float = 0.0
	for i in 1440:
		local += 60.0
		var f: float = b.factor("miami", local)
		worst = maxf(worst, absf(f - prev))
		prev = f
	ok(worst <= 0.02 + 1e-6, "one-minute change never exceeds 2%% (worst %.4f)" % worst)

func _bounds() -> void:
	# Every place, every hour of a week stays within [0.4, 1.35].
	var places := ["miami", "new-york", "tokyo", "dubai", "amalfi", "norway", "iceland", "swiss-alps", "nocturne", "elysium"]
	var local := 1735689600.0   # 2025-01-01 Wednesday
	for p in places:
		for d in 7:
			for h in 24:
				var f: float = _f(p, local + d * 86400.0 + h * 3600.0)
				ok(f >= 0.4 - 1e-6 and f <= 1.35 + 1e-6, "bounds %s day%d hour%d" % [p, d, h])
