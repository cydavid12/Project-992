extends RefCounted
## Weather of one place at a time. Hourly states and their odds come from real records (climate.json); between states everything moves gradually.
const STATES := ["clear", "broken-cloud", "overcast", "mist", "rain", "heavy-rain", "storm", "snow", "dust"]
## Which state may follow which without a stage in between.
const NEXT := {0: [1, 3, 8], 1: [0, 2, 3, 4, 8, 7], 2: [1, 3, 4, 5, 7], 3: [0, 1, 2], 4: [1, 2, 5, 6, 7], 5: [2, 4, 6], 6: [4, 5], 7: [2, 1, 4], 8: [0, 1]}
const CLOUD := [0.08, 0.5, 0.95, 0.55, 0.92, 0.98, 1.0, 0.95, 0.3]
const SPREAD := [0.07, 0.18, 0.05, 0.3, 0.07, 0.02, 0.0, 0.05, 0.15]
const FOG_VIS := [40000.0, 35000.0, 22000.0, 900.0, 9000.0, 3500.0, 2500.0, 1800.0, 2200.0]

## Warm months of a sea-breeze coast: rain gathers in the afternoon and comes as short heavy showers between long sunny hours. The hourly records are means over 25 km: they know how
## often it rains, but spread one cloudburst of twenty minutes over hours of drizzle. The hours follow the common pattern of South Florida; the mean of the table is 1.
const SHOWERS := {"miami": [5, 6, 7, 8, 9, 10]}
const RAIN_HOURS := [0.45, 0.45, 0.45, 0.45, 0.45, 0.45, 0.5, 0.5, 0.55, 0.65, 0.8, 1.1, 1.5, 1.95, 2.3, 2.4, 2.3, 1.9, 1.4, 1.0, 0.75, 0.6, 0.5, 0.45]
var burst := false           # the rain of now is such a shower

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
	if saved != null and local - float(saved.t) < 4.0 * 86400.0 and local >= float(saved.t):
		state = int(saved.state)
		wet = saved.wet
		snow_road = saved.snow_road
		snow_land = saved.snow_land
		anomaly = saved.anomaly
		for h in int((local - float(saved.t)) / 3600.0):     # what happened while nobody was looking
			state = _draw(m, state)
			_road(3600.0, m, local)
	else:
		var w := PackedFloat32Array(m.share)
		state = _pick(w)
		wet = 1.0 if state in [4, 5, 6] else 0.0
		snow_road = 0.0
		snow_land = 1.0 if state == 7 else 0.0
	aim = state
	held = rng.randf() * 1200.0
	hold_min = 600.0
	temp = _temp(m, local)
	_targets(m)
	cloud = _c_aim
	wind = _w_aim
	visibility = _vis_aim
	rain = _rate if state in [4, 5, 6] else 0.0
	snowfall = _rate if state == 7 else 0.0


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


func _draw(m: Dictionary, s: int) -> int:
	var row = m.next[s]
	return _pick(PackedFloat32Array(m.share if row == null else row))


func _showery(local: float) -> bool: return Time.get_date_dict_from_unix_time(int(local)).month in SHOWERS.get(slug, [])


func _temp(m: Dictionary, local: float) -> float:
	var h := fposmod(local, 86400.0) / 3600.0
	var i := int(h)
	return lerpf(m.temp[i], m.temp[(i + 1) % 24], h - i) + anomaly * float(m.temp_sd) * 0.6


func _targets(m: Dictionary) -> void:
	_c_aim = clampf(rng.randfn(CLOUD[state], SPREAD[state]), 0.0, 1.0)
	var q = m.wind[state]
	_w_aim = maxf(0.3, rng.randfn(4.0, 2.0) if q == null else rng.randfn(q[0], float(q[1]) * 0.7))
	gust = _w_aim * 1.4 if q == null else _w_aim * clampf(float(q[2]) / maxf(q[0], 0.5), 1.15, 2.2)
	if slug in SHOWERS and (state == 6 or burst and state == 5):      # the cold air that falls out of a thundercloud: the mean over 25 km hides it
		_w_aim = maxf(_w_aim, clampf(rng.randfn(8.0, 1.6), 5.0, 12.0)); gust = maxf(gust, _w_aim * 1.7)
	_vis_aim = FOG_VIS[state] * rng.randf_range(0.7, 1.4) if state != 3 else exp(rng.randf_range(log(180.0), log(3500.0)))
	var mean: float = m.rain[state] if m.rain[state] > 0.0 else [0.0, 0.0, 0.0, 0.0, 0.8, 5.0, 7.0, 0.8, 0.0][state]
	_rate = 0.0 if not state in [4, 5, 6, 7] else clampf((mean if not burst else 17.0 if state == 5 else 4.0) * exp(rng.randfn(0.0, 0.45)), 0.2, 45.0)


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
			if burst and state == 5: aim = 1
			elif rng.randf() < 1.0 - pow(stay, dt / 3600.0):
				var w := PackedFloat32Array(m.share if row == null else row)
				w[state] = 0.0
				var h := int(fposmod(local, 86400.0) / 3600.0); var showery := _showery(local)
				if showery:
					for wet_state in [4, 5, 6]: w[wet_state] *= RAIN_HOURS[h]
				aim = _pick(w)
				burst = showery and aim in [4, 5] and state < 4 and h > 10 and h < 21 and rng.randf() < 0.6
				if burst: aim = 5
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
				if burst: hold_min = rng.randf_range(120.0, 260.0) if n != aim else hold_min
				_targets(m)
				if n == 1: burst = false
	elif state == 7 and temp > 3.2:
		aim = 4
		held = hold_min
	anomaly = clampf(anomaly * exp(-dt / 172800.0) + rng.randfn(0.0, sqrt(2.0 * dt / 172800.0)), -2.5, 2.5)
	temp += (_temp(m, local) - (2.0 if state in [4, 5, 6] else 0.0) - temp) * (1.0 - exp(-dt / 900.0))
	cloud += (_c_aim - cloud) * (1.0 - exp(-dt / (210.0 if burst else 480.0)))
	wind += (_w_aim - wind) * (1.0 - exp(-dt / 300.0))
	wind_from = float(m.wind_from)
	var fall := _rate * smoothstep(0.62, 0.9, cloud)         # nothing falls before the cloud is there
	var k := 1.0 - exp(-dt / 170.0)
	rain += ((fall if state in [4, 5, 6] else 0.0) - rain) * k
	snowfall += ((fall if state == 7 else 0.0) - snowfall) * k
	if rain < 0.02 and not state in [4, 5, 6]:
		rain = 0.0
	if snowfall < 0.02 and state != 7:
		snowfall = 0.0
	visibility = exp(lerpf(log(visibility), log(_vis_aim), 1.0 - exp(-dt / 700.0)))
	_road(dt, m, local)
	if state == 6 and rain > 1.0:
		lightning_in -= dt
		if lightning_in <= 0.0:
			lightning_in = 8.0 - log(maxf(rng.randf(), 1e-6)) * 45.0
			strikes += 1


func _road(dt: float, m: Dictionary, local: float) -> void:
	var r := rain
	var s := snowfall
	if dt >= 3600.0:
		r = float(m.rain[state]) if state in [4, 5, 6] else 0.0
		s = float(m.rain[7]) if state == 7 else 0.0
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
	return {"t": local, "state": state, "wet": wet, "snow_road": snow_road, "snow_land": snow_land, "anomaly": anomaly}
