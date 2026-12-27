extends SceneTree
## Fourteen seeded Miami laps, plus the weather chain and the sky, with no road graph and no city.
## godot --headless --path Runtime/app --script Runtime/director/tests/miami_show.gd

const Miami = preload("res://cast/miami.gd")
var bad: Array = []

func _init() -> void:
	var Events = load("res://director/world_events.gd")
	var Weather = load("res://director/weather.gd")
	var Clock = load("res://director/sky_clock.gd")
	_life()
	_open_gates(Events, Clock)
	var counts := _laps(Events, Clock)
	_rocket(Events)
	var june := _soak(Weather, "2026-06-02T12:00:00", "june")
	var jan := _soak(Weather, "2026-01-12T12:00:00", "january")
	_weather_shape(june, jan)
	_smooth(Weather)
	_sky(Clock)
	print("MIAMI counts")
	var names: Array = counts.keys()
	names.sort()
	for id in names:
		print("  ", id, " ", counts[id])
	if not bad.is_empty():
		for b in bad:
			print("FAIL ", b)
		quit(1)
		return
	print("MIAMI show ok")
	quit(0)

func fail(m: String) -> void:
	bad.append(m)

func _named(rows: Array, prefix: String) -> int:
	var n := 0
	for r in rows:
		if String(r.id).begins_with(prefix):
			n += 1
	return n

func _life() -> void:
	var worst := 0
	for km in [200.0, 1200.0, 5000.0, 10000.0, 16000.0, 22000.0, 27000.0]:
		for hour in [3.0, 8.0, 12.0, 17.0, 22.0]:
			for state in ["clear", "storm", "rain", "heavy-rain", "mist"]:
				for t in [0.05, 15.0, 50.0, 90.0]:
					var rain := 0.7 if state == "storm" or state == "heavy-rain" else 0.5 if state == "rain" else 0.0
					var rows: Array = Miami.plan(km, hour, rain, state, t, 3, 1.0)
					worst = maxi(worst, Miami.cost(rows))
					for r in rows:
						if Miami.blocks(r.side, r.ahead, r.y):
							fail("blocks %s" % r.id)
						var y := float(r.top if r.sea else r.y)
						if not Miami.in_view(r.ahead, r.side, y):
							fail("out of view %s" % r.id)
						if r.sea and not Miami.clears(r.side, r.top):
							fail("behind the wall %s" % r.id)
	if worst > 500:
		fail("life triangles %d" % worst)
	print("MIAMI life triangles ", worst)
	for km in [4000.0, 5200.0, 9000.0, 14000.0, 21000.0, 24000.0]:
		for t in [0.05, 4.0, 11.0]:
			var rows: Array = Miami.plan(km, 15.0, 0.0, "clear", t, 3, 1.0)
			if _named(rows, "gull") < 1 or _named(rows, "speedboat") < 1 or _named(rows, "pelican") < 1:
				fail("sea day missing life at %s" % km)
			if _named(rows, "bolt") > 0:
				fail("bolt on a clear day")
	var leaps := 0
	for i in 40:
		if _named(Miami.plan(5200.0, 15.0, 0.0, "clear", float(i) * 0.5, 3, 1.0), "dolphin") > 0:
			leaps += 1
	print("MIAMI dolphin samples ", leaps, "/40")
	if leaps < 8:
		fail("dolphins rarely clear the wall")
	var night: Array = Miami.plan(400.0, 22.0, 0.0, "clear", 10.0, 3, 1.0)
	for p in ["gull", "shade", "dolphin", "flamingo", "jog", "pelican", "speedboat"]:
		if _named(night, p) > 0:
			fail("night beach still has %s" % p)
	if _named(Miami.plan(1200.0, 12.0, 0.0, "clear", 15.0, 3, 1.0), "police") != 1:
		fail("police stop missing")
	if _named(Miami.plan(1200.0, 12.0, 0.0, "clear", 50.0, 3, 1.0), "police") != 0:
		fail("police stop did not end")
	if _named(Miami.plan(5200.0, 17.0, 0.7, "storm", 0.05, 3, 1.0), "bolt") != 1:
		fail("storm bolt missing")
	if _named(Miami.plan(5200.0, 17.0, 0.7, "storm", 1.0, 3, 1.0), "bolt") != 0:
		fail("storm bolt stayed on")
	if _named(Miami.plan(5200.0, 17.0, 0.0, "clear", 0.05, 3, 1.0), "bolt") != 0:
		fail("clear sky has lightning")
	if _named(Miami.plan(5200.0, 17.0, 0.8, "heavy-rain", 0.05, 3, 1.0), "bolt") != 1:
		fail("heavy rain has no far bolt")
	if _named(Miami.plan(8000.0, 12.0, 0.0, "clear", 50.0, 3, 1.0), "plane") != 1:
		fail("no plane on approach")
	if _named(Miami.plan(8000.0, 12.0, 0.0, "clear", 10.0, 3, 1.0), "plane") != 0:
		fail("plane did not leave")
	if _named(Miami.plan(1000.0, 8.0, 0.0, "clear", 10.0, 3, 1.0), "jog") < 1:
		fail("no morning joggers")
	if _named(Miami.plan(1000.0, 14.0, 0.0, "clear", 10.0, 3, 1.0), "jog") != 0:
		fail("joggers at midday")
	if _named(Miami.plan(1000.0, 17.0, 0.0, "clear", 10.0, 3, 1.0), "jog") < 1:
		fail("no evening joggers")
	if _named(Miami.plan(1000.0, 12.0, 0.0, "clear", 10.0, 3, 1.0), "scooter") != 1:
		fail("no scooter")
	if _named(Miami.plan(1000.0, 12.0, 0.8, "rain", 10.0, 3, 1.0), "scooter") != 0:
		fail("scooter in the rain")
	if _named(Miami.plan(400.0, 20.0, 0.0, "clear", 10.0, 3, 1.0), "show") != 1:
		fail("no street performer")
	if _named(Miami.plan(400.0, 8.0, 0.0, "clear", 10.0, 3, 1.0), "show") != 0:
		fail("performer in the morning")
	if _named(Miami.plan(400.0, 12.0, 0.0, "clear", 10.0, 3, 1.0), "shade") < 1:
		fail("no beach shade")
	if _named(Miami.plan(400.0, 12.0, 0.4, "rain", 10.0, 3, 1.0), "shade") != 0:
		fail("umbrellas in the rain")
	if _named(Miami.plan(400.0, 12.0, 0.0, "clear", 10.0, 3, 1.0), "flamingo") < 1:
		fail("no flamingos")
	if _named(Miami.plan(5200.0, 12.0, 0.0, "clear", 10.0, 3, 1.0), "flamingo") != 0:
		fail("flamingos on the causeway")
	var thin: Array = Miami.plan(5200.0, 15.0, 0.0, "clear", 1.0, 3, 0.3)
	if _named(thin, "gull") != 2 or _named(thin, "speedboat") != 1:
		fail("low amount did not thin the life")
	var node = Miami.new() ## off the tree: SceneTree._init runs before root exists
	var probe = Probe.new()
	probe.at_m = 1200.0
	node.step(15.0, {"hour": 12.0, "rain": 0.0, "state": "clear", "fwd": Vector2(0, -1), "seed": 3}, probe, 1.0)
	if node.get_node_or_null("police") == null:
		fail("police node was not built")
	node.step(35.0, {"hour": 12.0, "rain": 0.0, "state": "clear", "fwd": Vector2(0, -1), "seed": 3}, probe, 1.0)
	if node.get_node_or_null("police") != null:
		fail("police node stayed")
	node.free()

func _by_id(ev) -> Dictionary:
	var o := {}
	for e in ev.all:
		o[e.id] = e
	return o

func _arm(ev, now: float) -> void:
	ev.arrive(now)
	ev.visit.start = now - 400.0

func _open_gates(Events, Clock) -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = 7
	var ev = Events.new(rng)
	var cat := _by_id(ev)
	var now := 1.8e9
	_arm(ev, now)
	var sea := {"place": "miami", "now": now, "hour": 15.0, "month": 6, "date": "06-15", "weather": "clear", "wind": 4.0, "wet": 0.0, "rain": 0.0, "cloud": 0.2, "sun": 50.0, "lanes": 3, "road": ["waterfront"], "urban": false, "tunnel": false, "left": 5000.0, "km": 5000.0}
	if not ev._open(cat.dolphins, sea):
		fail("dolphins not eligible on the causeway")
	var night := sea.duplicate()
	night.hour = 22.0
	night.km = 500.0
	if ev._open(cat.neon_wave, sea):
		fail("neon by day")
	if not ev._open(cat.neon_wave, night):
		fail("neon not eligible on the beach at night")
	if not ev._open(cat.heat_lightning, night):
		fail("heat lightning not eligible in June at night")
	var dec := night.duplicate()
	dec.month = 12
	if ev._open(cat.heat_lightning, dec):
		fail("heat lightning in December")
	var storm := sea.duplicate()
	storm.weather = "storm"
	if not ev._open(cat.waterspout, storm):
		fail("waterspout not eligible in a June storm")
	if ev._open(cat.waterspout, sea):
		fail("waterspout in clear weather")
	var bow := sea.duplicate()
	bow.hour = 10.0
	bow.wet = 0.3
	bow.rain = 0.1
	bow.cloud = 0.4
	bow.sun = 20.0
	if not ev._open(cat.partial_rainbow, bow):
		fail("rainbow not eligible after rain")
	bow.sun = 50.0
	if ev._open(cat.partial_rainbow, bow):
		fail("rainbow under a high sun")
	if ev._open(cat.black_car_again, sea):
		fail("black car without the nocturne unlock")
	if not ev._open(cat.boat_aground, sea):
		fail("boat aground not eligible")
	var town := sea.duplicate()
	town.road = ["downtown"]
	town.urban = true
	town.km = 1000.0
	town.lanes = 2
	if not ev._open(cat.junction_bump, town):
		fail("junction bump not eligible in town")
	var far := sea.duplicate()
	far.km = 100.0
	if ev._open(cat.dolphins, far):
		fail("dolphins off the water")
	if not ev._open(cat.rocket_launch, sea):
		fail("rocket not eligible on a clear visit")
	print("MIAMI gates ok")

func _laps(Events, Clock) -> Dictionary:
	var hours := [3.0, 7.0, 9.0, 12.0, 15.0, 17.5, 19.0, 21.0, 23.0, 6.0, 8.0, 14.0, 18.0, 22.0]
	var weathers := ["clear", "broken-cloud", "rain", "storm", "mist", "overcast", "heavy-rain", "clear", "broken-cloud", "rain", "clear", "storm", "mist", "broken-cloud"]
	var wet := {"clear": 0.0, "broken-cloud": 0.0, "rain": 0.8, "storm": 1.0, "mist": 0.2, "overcast": 0.1, "heavy-rain": 1.0}
	var mm := {"clear": 0.0, "broken-cloud": 0.0, "rain": 4.0, "storm": 12.0, "mist": 0.0, "overcast": 0.0, "heavy-rain": 20.0}
	var cloud := {"clear": 0.1, "broken-cloud": 0.5, "rain": 0.92, "storm": 1.0, "mist": 0.55, "overcast": 0.95, "heavy-rain": 0.98}
	var base := float(Time.get_unix_time_from_datetime_string("2026-01-01T00:00:00"))
	var total := {}
	var crashes := 0
	for i in 14:
		var rng := RandomNumberGenerator.new()
		rng.seed = 1000 + i * 17
		var ev = Events.new(rng)
		var cat := _by_id(ev)
		var t0: float = base + float(i * 26) * 86400.0 + float(hours[i]) * 3600.0
		ev.arrive(t0)
		var elapsed := 0.0
		var km := 0.0
		var boats := 0
		var lap_crash := 0
		var w: String = weathers[i]
		var last := {}
		while km < Miami.loop:
			var now: float = t0 + elapsed
			var hour := fposmod(now, 86400.0) / 3600.0
			var date := Time.get_date_dict_from_unix_time(int(now))
			var road := []
			if Miami.band(km, Miami.SEA):
				road.append("waterfront")
			if Miami.band(km, Miami.TOWN):
				road.append("downtown")
			var c := {"place": "miami", "now": now, "hour": hour, "month": date.month, "date": "%02d-%02d" % [date.month, date.day], "weather": w, "wind": 4.0, "wet": wet[w], "rain": mm[w], "cloud": cloud[w], "sun": rad_to_deg(Clock.sun("miami", now).elevation), "lanes": 3 if Miami.band(km, Miami.SEA) else 2, "road": road, "urban": Miami.band(km, Miami.TOWN), "tunnel": false, "left": 8640.0 - elapsed, "km": km, "loop": Miami.loop}
			var x = ev.step(c)
			var bigs := 0
			for a in ev.active:
				if a.get("big", false):
					bigs += 1
			if bigs > 1:
				fail("two big events on lap %d" % i)
			if x != null:
				if float(x.t1) <= float(x.t0):
					fail("bad span %s" % x.id)
				if absf(float(x.bearing)) > 0.40:
					fail("bearing %s" % x.id)
				if cat[x.id].has("metres"):
					var fit := false
					for window in cat[x.id].metres:
						if km >= float(window[0]) + (Miami.loop if window[0] < 0 else 0.0) - 400.0 and km <= float(window[1]) + (Miami.loop if window[0] < 0 else 0.0):
							fit = true
					if not fit:
						fail("%s at %s m" % [x.id, km])
				total[x.id] = int(total.get(x.id, 0)) + 1
				if x.id == "speedboat":
					boats += 1
				if "crash" in x.tags:
					crashes += 1
					lap_crash += 1
			if Miami.band(km, Miami.SEA) and hour >= 7.0 and hour < 19.0 and int(km) % 640 < 32:
				var rows: Array = Miami.plan(km, hour, 0.7 if w == "storm" else 0.0, w, elapsed, 3, 1.0)
				if _named(rows, "gull") < 1 or _named(rows, "speedboat") < 1:
					fail("lap %d sea without life" % i)
				for r in rows:
					if Miami.blocks(r.side, r.ahead, r.y):
						fail("lap life in the lane")
			last = c
			elapsed += 2.0
			km += 32.0
		var end_at := float(last.now)
		for a in ev.active:
			end_at = maxf(end_at, float(a.t1))
		last.now = end_at + 1.0
		ev.next_t = float(last.now) + 1.0e9
		ev.step(last)
		if not ev.active.is_empty():
			fail("lap %d left %d events running" % [i, ev.active.size()])
		if boats > 3:
			fail("speedboat %d times on lap %d" % [boats, i])
		if lap_crash > 1:
			fail("two crashes on lap %d" % i)
		print("MIAMI lap ", i, " hour ", hours[i], " ", w, " boats ", boats, " crash ", lap_crash)
	print("MIAMI crashes ", crashes)
	if crashes < 1 or crashes > 8:
		fail("crashes in 14 laps: %d" % crashes)
	return total

func _rocket(Events) -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = 99
	var ev = Events.new(rng)
	var now := 1.9e9
	_arm(ev, now)
	var got := false
	for i in 4000:
		var c := {"place": "miami", "now": now + float(i) * 90.0, "hour": 15.0, "month": 6, "date": "06-15", "weather": "clear", "wind": 3.0, "wet": 0.0, "rain": 0.0, "cloud": 0.2, "sun": 40.0, "lanes": 3, "road": ["waterfront"], "urban": false, "tunnel": false, "left": 6000.0, "km": 5000.0}
		ev.next_t = c.now
		var x = ev.step(c)
		if x != null and x.id == "rocket_launch":
			if float(x.t1) <= float(x.t0):
				fail("rocket span")
			c.now = float(x.t1) + 1.0
			ev.next_t = float(c.now) + 1.0e9
			ev.step(c)
			for a in ev.active:
				if a.id == "rocket_launch":
					fail("rocket did not end")
			got = true
			break
	if not got:
		fail("rocket never became eligible to start")
	else:
		print("MIAMI rocket started and ended")

func _soak(Weather, stamp: String, label: String) -> Dictionary:
	var rng := RandomNumberGenerator.new()
	rng.seed = 4242
	var w = Weather.new(rng)
	var origin := float(Time.get_unix_time_from_datetime_string(stamp))
	w.arrive("miami", origin)
	var counts := {}
	for s in 9:
		counts[s] = 0
	var local := origin
	var steps := int(240.0 * 86400.0 / 600.0)
	for i in steps:
		var before: int = w.state
		w.step(600.0, local)
		if before == 6 and w.state == 0:
			fail(label + " storm jumped to clear")
		if w.state == 7 or w.state == 8:
			fail(label + " has snow or dust")
		counts[w.state] = int(counts[w.state]) + 1
		local += 600.0
		if local > origin + 27.0 * 86400.0:
			local = origin + fposmod(local - origin, 27.0 * 86400.0)
	if w.bad_steps != 0:
		fail(label + " bad weather steps")
	var n := float(steps)
	print("MIAMI ", label, " clear ", snappedf(counts[0] / n, 0.001), " broken ", snappedf(counts[1] / n, 0.001), " over ", snappedf(counts[2] / n, 0.001), " mist ", snappedf(counts[3] / n, 0.001), " rain ", snappedf(counts[4] / n, 0.001), " heavy ", snappedf(counts[5] / n, 0.001), " storm ", snappedf(counts[6] / n, 0.001))
	return counts

func _weather_shape(june: Dictionary, jan: Dictionary) -> void:
	var jn := 0.0
	var an := 0.0
	for s in 9:
		jn += float(june[s])
		an += float(jan[s])
	if float(june[0]) < float(june[1]) or float(jan[0]) < float(jan[1]):
		fail("clear is not the most common cloud")
	if (float(june[0]) + float(june[1])) / jn < 0.65:
		fail("June is not mostly clear or broken")
	if float(june[4]) < float(june[6]) * 3.0:
		fail("June rain is not several times the storms")
	if float(june[6]) / jn > 0.04 or float(jan[6]) / an > 0.02:
		fail("storms are common")
	if float(june[3]) / jn > 0.06:
		fail("June fog is common")
	if float(june[6]) <= float(jan[6]):
		fail("summer storms are not ahead of winter")
	if float(june[4]) + float(june[5]) <= float(jan[4]) + float(jan[5]):
		fail("summer rain is not ahead of winter")

func _smooth(Weather) -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = 5
	var w = Weather.new(rng)
	var local := float(Time.get_unix_time_from_datetime_string("2026-06-15T15:00:00"))
	w.arrive("miami", local)
	w.state = 6
	w.aim = 0
	w.held = w.hold_min
	w.step(60.0, local)
	if w.state != 4 and w.state != 5:
		fail("storm did not step through rain")
	w.state = 4
	w.aim = 4
	w.held = 0.0
	w.hold_min = 1.0e9
	w._rate = 45.0
	w.rain = 0.0
	w.cloud = 1.0
	w.step(60.0, local)
	if w.rain > 16.0:
		fail("rain jumped %s mm/h in a minute" % snappedf(w.rain, 0.1))
	w.visibility = 40000.0
	w._vis_aim = 180.0
	w.step(60.0, local)
	var ratio: float = float(w.visibility) / 40000.0
	if ratio < 0.55 or ratio > 0.95:
		fail("fog closed too fast %s" % snappedf(ratio, 0.01))
	w.cloud = 0.0
	w._c_aim = 1.0
	w.step(60.0, local)
	if w.cloud > 0.2:
		fail("cloud jumped")
	w.state = 0
	w.aim = 0
	w.rain = 0.0
	w._rate = 0.0
	w.wet = 0.8
	w.temp = 28.0
	w.wind = 4.0
	w.step(180.0, local)
	if w.wet < 0.15:
		fail("the road dried in one step")
	print("MIAMI weather moves slowly")

func _sky(Clock) -> void:
	if _el(Clock, "2026-12-21", 3.0) > -0.05 or _el(Clock, "2026-06-21", 3.0) > -0.05:
		fail("hour 3 is not night")
	if _el(Clock, "2026-12-21", 13.0) < 0.6 or _el(Clock, "2026-06-21", 13.0) < 0.6:
		fail("hour 13 is not day")
	var dec := _dusk(Clock, "2026-12-21")
	var jun := _dusk(Clock, "2026-06-21")
	print("MIAMI dusk December ", snappedf(dec, 0.01), " June ", snappedf(jun, 0.01))
	if jun <= dec:
		fail("June dusk is not later than December")
	var prev := _el(Clock, "2026-06-21", 0.0)
	for i in 96:
		var e := _el(Clock, "2026-06-21", float(i) * 0.25)
		if absf(e - prev) > 0.15:
			fail("sun jumped")
			break
		prev = e

func _el(Clock, day: String, hour: float) -> float:
	var local := float(Time.get_unix_time_from_datetime_string(day + "T00:00:00")) + hour * 3600.0
	return Clock.sun("miami", local).elevation

func _dusk(Clock, day: String) -> float:
	var prev := _el(Clock, day, 15.0)
	for i in 140:
		var h := 15.0 + float(i) * 0.05
		var e := _el(Clock, day, h)
		if prev > 0.0 and e <= 0.0:
			return h
		prev = e
	return -1.0

class Probe:
	extends RefCounted
	var at_m := -1.0
