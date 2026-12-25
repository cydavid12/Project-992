extends RefCounted
## Weather of one place at a time. Hourly states and their odds come from real records (climate.json); between states everything moves gradually.
const STATES := ["clear", "broken-cloud", "overcast", "mist", "rain", "heavy-rain", "storm", "snow", "dust"]
## Which state may follow which without a stage in between.
const NEXT := {0: [1, 3, 8], 1: [0, 2, 3, 4, 8, 7], 2: [1, 3, 4, 5, 7], 3: [0, 1, 2], 4: [1, 2, 5, 6, 7], 5: [2, 4, 6], 6: [4, 5], 7: [2, 1, 4], 8: [0, 1]}
const CLOUD := [0.08, 0.5, 0.95, 0.55, 0.92, 0.98, 1.0, 0.95, 0.3]
const SPREAD := [0.07, 0.18, 0.05, 0.3, 0.07, 0.02, 0.0, 0.05, 0.15]
const SUMMER := [0.1, 0.1, 0.1, 0.25, 0.65, 1.0, 1.0, 1.0, 0.9, 0.6, 0.2, 0.1]      # how much of Miami's rain comes from the heat of the day
const AWAY := 3.0 * 86400.0    # after that nothing of the old weather is left
const KEEP := ["held", "hold_min", "fresh", "cloud", "rain", "snowfall", "visibility", "wind", "gust", "wind_from", "temp", "anomaly", "wet", "snow_road", "snow_land", "lightning_in"]
const FOG_VIS := [40000.0, 35000.0, 22000.0, 900.0, 9000.0, 3500.0, 2500.0, 1800.0, 2200.0]

var climate := {}
var rng: RandomNumberGenerator
var slug := ""
var state := 0
var aim := 0                 # state the hourly odds asked for; reached by allowed steps
var held := 0.0              # seconds in this state
var hold_min := 600.0
# continuous values
var cloud := 0.3
var rain := 0.0              # mm per hour
var snowfall := 0.0          # mm water per hour
var visibility := 30000.0    # m
var wind := 3.0              # m/s
var gust := 5.0
var wind_from := 90.0        # degrees
var temp := 15.0
var anomaly := 0.0
var wet := 0.0               # 0 dry .. 1 film of water, puddles
var snow_road := 0.0         # 0 bare .. 1 covered
var snow_land := 0.0
var fresh := 1800.0           # until amount of cloud, wind and rain inside this state are drawn anew
var _turn := 0.0             # wind away from the month's usual direction, degrees
var _day := {}               # month -> [per state [factor per hour]]
var _rate := 0.0
var _w_aim := 3.0
var _c_aim := 0.3
var _vis_aim := 30000.0
var lightning_in := 60.0
var strikes := 0
var log_steps := []          # [state, state] pairs, for the tests (last 4000)
var bad_steps := 0


func _init(r: RandomNumberGenerator, path := "") -> void:
	rng = r
	var f := FileAccess.open(path if path != "" else get_script().resource_path.get_base_dir() + "/climate.json", FileAccess.READ)
	climate = JSON.parse_string(f.get_as_text()).places


func _month(local: float) -> Dictionary:
	return climate[slug].months[Time.get_date_dict_from_unix_time(int(local)).month - 1]


func arrive(place: String, local: float, saved = null) -> void:
	slug = place
	var m := _month(local)
	_day = {}
	if saved != null and saved.has("vis_aim") and absf(local - float(saved.t)) < AWAY:
		for k in KEEP:
			set(k, saved[k])
		state = int(saved.state)
		aim = int(saved.aim)
		strikes = int(saved.strikes)
		_rate = saved.rate
		_w_aim = saved.w_aim
		_c_aim = saved.c_aim
		_vis_aim = saved.vis_aim
		_turn = saved.turn
		away(float(saved.t), local)
		return
	state = _pick(PackedFloat32Array(m.share))
	wet = 1.0 if state in [4, 5, 6] else 0.0
	snow_road = 0.0
	snow_land = 1.0 if state == 7 else 0.0
	aim = state
	_turn = rng.randfn(0.0, 32.0)
	wind_from = fposmod(float(m.wind_from) + _turn, 360.0)
	held = rng.randf() * 1200.0
	hold_min = 600.0
	temp = _temp(m, local)
	_targets(m)
	cloud = _c_aim
	wind = _w_aim
	visibility = _vis_aim
	rain = _rate if state in [4, 5, 6] else 0.0
	snowfall = _rate if state == 7 else 0.0


## The sky moved on while nobody was looking: the same rules in steps of a minute, so it comes back as if one had watched (5 microseconds a step).
## A clock set back (another zone, end of summer time) changes nothing.
func away(from: float, local: float) -> void:
	var t := from
	while local - t >= 60.0:
		t += 60.0
		step(60.0, t)
	if local > t:
		step(local - t, local)


func _pick(w: PackedFloat32Array) -> int:
	var t := 0.0
	for x in w:
		t += x
	var u := rng.randf() * t
	for i in w.size():
		u -= w[i]
		if u <= 0.0 and w[i] > 0.0:
			return i
	return 0


## Miami's day: from June to September showers and above all thunderstorms belong to the afternoon, mist belongs to the hours before sunrise.
## The records here give only whole months; the shape of the day is general knowledge, not measured. The square averages to 1, so each month keeps its shares.
func _by_hour(s: int, local: float) -> float:
	if slug != "miami":
		return 1.0
	var month: int = Time.get_date_dict_from_unix_time(int(local)).month - 1
	if not _day.has(month):
		var a: float = SUMMER[month]
		var all := []
		for q in 9:
			var peak := 5.0 if q == 3 else 16.0
			var k: float = 1.1 if q == 3 else 0.42 * a if q in [4, 5] else 0.8 * a if q == 6 else 0.0
			var row := PackedFloat32Array()
			var sum := 0.0
			for h in 24:
				row.append(exp(k * cos((h - peak) / 24.0 * TAU)))
				sum += row[h] * row[h] / 24.0
			for h in 24:
				row[h] /= sqrt(sum)
			all.append(row)
		_day[month] = all
	var x := fposmod(local, 86400.0) / 3600.0
	var r: PackedFloat32Array = _day[month][s]
	return lerpf(r[int(x)], r[(int(x) + 1) % 24], x - int(x))


func _temp(m: Dictionary, local: float) -> float:
	var h := fposmod(local, 86400.0) / 3600.0
	var i := int(h)
	return lerpf(m.temp[i], m.temp[(i + 1) % 24], h - i) + anomaly * float(m.temp_sd) * 0.6


func _targets(m: Dictionary) -> void:
	_c_aim = clampf(rng.randfn(CLOUD[state], SPREAD[state]), 0.0, 1.0)
	var q = m.wind[state]
	_w_aim = maxf(0.3, rng.randfn(4.0, 2.0) if q == null else rng.randfn(q[0], float(q[1]) * 0.7))
	gust = _w_aim * 1.4 if q == null else _w_aim * clampf(float(q[2]) / maxf(q[0], 0.5), 1.15, 2.2)
	_vis_aim = FOG_VIS[state] * rng.randf_range(0.7, 1.4) if state != 3 else exp(rng.randf_range(log(180.0), log(3500.0)))
	var mean: float = m.rain[state] if m.rain[state] > 0.0 else [0.0, 0.0, 0.0, 0.0, 0.8, 5.0, 7.0, 0.8, 0.0][state]
	_rate = 0.0 if not state in [4, 5, 6, 7] else clampf(mean * exp(rng.randfn(0.0, 0.45)), 0.2, 45.0)


## Shortest chain of allowed steps from a to b.
static func toward(a: int, b: int) -> int:
	if a == b or b in NEXT[a]:
		return b
	var seen := {a: -1}
	var q := [a]
	while not q.is_empty():
		var x: int = q.pop_front()
		for y in NEXT[x]:
			if not seen.has(y):
				seen[y] = x
				if y == b:
					while seen[y] != a:
						y = seen[y]
					return y
				q.append(y)
	return b


func step(dt: float, local: float) -> void:
	var m := _month(local)
	held += dt
	if held >= hold_min:
		if aim == state:
			var row = m.next[state]
			var stay: float = 0.5 if row == null else clampf(row[state], 0.02, 0.995)
			var w := PackedFloat32Array(m.share if row == null else row)
			w[state] = 0.0
			var plain := 0.0
			var by_hour := 0.0
			for i in w.size():
				if w[i] > 0.0:
					plain += w[i]
					w[i] *= _by_hour(i, local)
					by_hour += w[i]
			if rng.randf() < 1.0 - pow(stay, dt / 3600.0 * by_hour / maxf(plain, 1e-6) / _by_hour(state, local)):
				aim = _pick(w)
				if aim == 7 and temp > 2.5:
					aim = 4
		if aim != state:
			var n := toward(state, aim)
			if n == 7 and temp > 2.5:
				n = 4 if 4 in NEXT[state] else state
				aim = n
			if not (n in NEXT[state]) and n != state:
				bad_steps += 1
			if n != state:
				log_steps.append(state * 10 + n)
				if log_steps.size() > 4000:
					log_steps.pop_front()
				state = n
				held = 0.0
				hold_min = rng.randf_range(420.0, 1080.0) if n != aim else rng.randf_range(600.0, 1500.0)
				_targets(m)
	elif state == 7 and temp > 3.2:
		aim = 4
		held = hold_min
	fresh -= dt
	if fresh <= 0.0:                                           # the same weather, never the same hour of it
		fresh = rng.randf_range(1200.0, 3600.0)
		_targets(m)
	anomaly = clampf(anomaly * exp(-dt / 172800.0) + rng.randfn(0.0, sqrt(2.0 * dt / 172800.0)), -2.5, 2.5)
	temp += (_temp(m, local) - (2.0 if state in [4, 5, 6] else 0.0) - temp) * (1.0 - exp(-dt / 900.0))
	cloud += (_c_aim - cloud) * (1.0 - exp(-dt / 480.0))
	wind += (_w_aim - wind) * (1.0 - exp(-dt / 300.0))
	_turn = clampf(_turn * exp(-dt / 28800.0) + rng.randfn(0.0, 32.0 * sqrt(2.0 * dt / 28800.0)), -80.0, 80.0)      # about 32 degrees either side, over hours
	wind_from = fposmod(wind_from + wrapf(float(m.wind_from) + _turn - wind_from, -180.0, 180.0) * (1.0 - exp(-dt / 1800.0)), 360.0)
	var fall := _rate * smoothstep(0.62, 0.9, cloud)         # nothing falls before the cloud is there
	var k := 1.0 - exp(-dt / 170.0)
	rain += ((fall if state in [4, 5, 6] else 0.0) - rain) * k
	snowfall += ((fall if state == 7 else 0.0) - snowfall) * k
	if rain < 0.02 and not state in [4, 5, 6]:
		rain = 0.0
	if snowfall < 0.02 and state != 7:
		snowfall = 0.0
	visibility = exp(lerpf(log(visibility), log(_vis_aim), 1.0 - exp(-dt / 700.0)))
	_road(dt, local)
	if state == 6 and rain > 1.0:
		lightning_in -= dt
		if lightning_in <= 0.0:
			lightning_in = 8.0 - log(maxf(rng.randf(), 1e-6)) * 45.0
			strikes += 1


func _road(dt: float, local: float) -> void:
	var r := rain
	var s := snowfall
	var h := fposmod(local, 86400.0) / 3600.0
	var day := clampf(sin((h - 6.0) / 12.0 * PI), 0.0, 1.0) * (1.0 - cloud * 0.75)
	var dry := (0.25 + maxf(temp, 0.0) * 0.045 + wind * 0.09 + day * 2.2) / 3600.0      # film per second: about 20 min in hot sun, 2 h on a cool night
	var melt := maxf(temp - 0.5, 0.0) * 0.35 / 3600.0 + 0.25 / 3600.0                   # traffic and salt as well as warmth
	wet = clampf(wet + dt * (minf(r, 12.0) * 0.0009 - (dry if r < 0.1 else 0.0) + (melt * 0.8 if snow_road > 0.02 else 0.0)), 0.0, 1.0)
	snow_road = clampf(snow_road + dt * (s * 0.00032 - melt), 0.0, 1.0)
	snow_land = clampf(snow_land + dt * (s * 0.00022 - maxf(temp, 0.0) * 0.012 / 3600.0), 0.0, 1.0)


func grip() -> float:
	return lerpf(lerpf(1.0, 0.72, smoothstep(0.02, 0.35, wet)), 0.38, smoothstep(0.1, 0.6, snow_road))


## Share of the usual speed a careful driver keeps.
func pace() -> float:
	var p := 1.0 - 0.10 * smoothstep(0.1, 0.5, wet) - 0.16 * smoothstep(2.0, 12.0, rain) - 0.30 * smoothstep(0.1, 0.6, snow_road)
	return maxf(minf(p, 0.42 + visibility / 900.0), 0.4)


func sound() -> Dictionary:
	return {"rain": clampf(sqrt(rain / 14.0), 0.0, 1.0), "tyre_spray": clampf(wet, 0.0, 1.0), "wind": clampf(wind / 18.0, 0.0, 1.0), "gust": gust, "snow_hush": snow_land}


func out() -> Dictionary:
	return {"state": STATES[state], "coming": STATES[aim], "cloud": cloud, "rain": rain, "snowfall": snowfall, "visibility": visibility, "wind": wind, "gust": gust, "wind_from": wind_from, "temperature": temp, "wet": wet, "snow_road": snow_road, "snow_land": snow_land, "lightning": strikes, "sound": sound()}


func save(local: float) -> Dictionary:
	var d := {"t": local, "state": state, "aim": aim, "strikes": strikes, "rate": _rate, "w_aim": _w_aim, "c_aim": _c_aim, "vis_aim": _vis_aim, "turn": _turn}
	for k in KEEP:
		d[k] = get(k)
	return d
