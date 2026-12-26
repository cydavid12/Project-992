extends SceneTree
## How often the special moments come over many Miami laps: the scheduler alone (world_events.gd) with the real clock, the real weather chain and the stretches of the real drive.
##   godot --headless --path Runtime/app -s <repo>/Runtime/director/tests/events_rate.gd [-- --laps=100]
## Rules: one every one to three minutes, no id twice within an hour, big ones about one a lap, never two big ones at once, each at its hour, weather and place, never more than two wrecks in an hour.
const LAP := 1850.0          # seconds, as the long runs measured it
var bad := 0
func ok(yes: bool, what: String) -> void:
	if not yes: bad += 1
	print(("PASS " if yes else "FAIL ") + what)

func _init() -> void:
	var laps := 100; for q in OS.get_cmdline_user_args(): if q.begins_with("--laps="): laps = int(q.get_slice("=", 1))
	var Events: GDScript = load("res://director/world_events.gd"); var Weather: GDScript = load("res://director/weather.gd"); var Clock: GDScript = load("res://director/sky_clock.gd"); var Player: GDScript = load("res://cast/events.gd")
	var needs: Dictionary = Player.get_script_constant_map().NEEDS; var spots: Dictionary = Player.get_script_constant_map().SPOTS.miami; var scenes: Dictionary = Player.get_script_constant_map().SCENES
	var found: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://cast/spots/miami.json")); var road: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://director/paths/miami.json")); var length := float(road.length_m)
	var gaps := PackedFloat32Array(); var count := {}; var rare := {}; var close := 0; var two := 0; var hours := {}; var wrecks := []; var wrong := []; var by_hour := PackedInt32Array(); by_hour.resize(24); var at_hour := PackedFloat32Array(); at_hour.resize(24); var last := {}; var total := 0; var in_state := {}; var got := {}; var wet := [0.0, 0.0]; var road_h := [0.0, 0.0]; var longest := [0.0, 0.0, ""]
	# blocks of five laps, each beginning on another date and hour, the state kept in between as the app keeps it
	var blocks := maxi(laps / 5, 1); var all: Array = []
	for b in blocks:
		var r := RandomNumberGenerator.new(); r.seed = 77 + b; var ev: RefCounted = Events.new(r); var wr := RandomNumberGenerator.new(); wr.seed = 5 + b; var w: RefCounted = Weather.new(wr)
		var now := float(Time.get_unix_time_from_datetime_string("2026-01-06T00:00:00")) + b * 18.0 * 86400.0 + fposmod(b * 7.3, 24.0) * 3600.0; if b == blocks - 1: now = Time.get_unix_time_from_datetime_string("2026-12-31T22:30:00")
		w.arrive("miami", now); ev.arrive(now); var t := 0.0; var before := now; last = {}; all = ev.all
		while t < LAP * 5.0:
			t += 1.0; now += 1.0; w.step(1.0, now); var m := fposmod(t / LAP * length, length); var sun: Dictionary = Clock.sun("miami", now); var night := smoothstep(0.05, -0.12, (sun.dir as Vector3).y); var h := fposmod(now, 86400.0) / 3600.0; at_hour[int(h)] += 1.0; road_h[int(w.wet > 0.4)] += 1.0 / 3600.0; in_state[Weather.STATES[w.state]] = float(in_state.get(Weather.STATES[w.state], 0.0)) + 1.0
			ev.can = func(id: String) -> bool:
				var s: Dictionary = scenes.get(id, {"do": "none"})
				if s.do in ["none", "mover"] or s.has("f") and s.f != "rocket" and not s.get("day", false) and night < 0.3 or s.do == "neon" and night < 0.45: return false
				var l: Array = spots.get(id, []); if not l.is_empty() and not l.any(func(q: Array) -> bool: return m + 100.0 >= q[0] and m <= q[1]): return false
				return not needs.has(id) or Array(String(needs[id]).split("|")).any(func(k: String) -> bool: return found.stretches.get(k, []).any(func(q: Array) -> bool: return m + 200.0 >= q[0] and m <= q[1]))
			var d := Time.get_date_dict_from_unix_time(int(now)); var water: bool = m > 3508.0 and m < 8796.0 or m > 20810.0 and m < 25437.0; var state: String = Weather.STATES[w.state]
			var x: Variant = ev.step({"place": "miami", "now": now, "hour": h, "month": d.month, "date": "%02d-%02d" % [d.month, d.day], "weather": state, "wind": w.wind, "wet": w.wet, "rain": w.rain, "cloud": w.cloud, "sun": rad_to_deg(sun.elevation), "lanes": 3 if water else 2, "road": ["waterfront"] if water else ["downtown"], "urban": true, "tunnel": false, "left": INF, "km": m})
			two = maxi(two, ev.active.filter(func(a: Dictionary) -> bool: return a.big).size())
			if x == null: continue
			total += 1; got[state] = int(got.get(state, 0)) + 1; by_hour[int(h)] += 1; gaps.append(now - before); if now - before > longest[0]: longest = [now - before, h, state]
			before = now; count[x.id] = int(count.get(x.id, 0)) + 1; if last.has(x.id) and now - last[x.id] < 3600.0: close += 1
			last[x.id] = now; if x.big: rare[x.id] = int(rare.get(x.id, 0)) + 1
			if "crash" in x.tags: wrecks.append(now); wet[int(w.wet > 0.4)] += 1.0
			var e: Dictionary = all.filter(func(q: Dictionary) -> bool: return q.id == x.id)[0]
			if e.has("weather") and not state in e.weather or e.has("hours") and not (h >= e.hours[0] and h < e.hours[1] if e.hours[0] < e.hours[1] else h >= e.hours[0] or h < e.hours[1]): wrong.append(x.id)
	gaps.sort(); var n := gaps.size(); var mean := 0.0; for g in gaps: mean += g
	mean /= maxf(n, 1); var in3 := 0; for g in gaps: in3 += int(g <= 180.0)
	var names := count.keys(); names.sort_custom(func(a: String, b: String) -> bool: return count[a] > count[b])
	print("%d laps, %d moments, %d different: %.1f a lap; between two of them %.0f s on average, half under %.0f s, 9 of 10 under %.0f s, longest %.0f s (at %.0f h, %s)" % [blocks * 5, total, count.size(), total / float(blocks * 5), mean, gaps[n / 2], gaps[int(n * 0.9)], longest[0], longest[1], longest[2]])
	for id: String in names: print("  %-24s %4d  one in %5.1f laps" % [id, count[id], blocks * 5.0 / count[id]])
	print("by hour, per hour of driving: ", range(24).map(func(i: int) -> String: return "%d:%.0f" % [i, by_hour[i] / maxf(at_hour[i] / 3600.0, 0.01)] if at_hour[i] > 0.0 else "%d:-" % i))
	print("by weather, per hour: ", in_state.keys().map(func(k: String) -> String: return "%s %.0f (%.1f h)" % [k, got.get(k, 0) / (in_state[k] / 3600.0), in_state[k] / 3600.0]))
	print("accidents offered: on dry roads one in %.1f h, on wet ones one in %.1f h (%.0f h dry, %.0f h wet)" % [road_h[0] / maxf(wet[0], 0.5), road_h[1] / maxf(wet[1], 0.5), road_h[0], road_h[1]])
	var never := all.filter(func(e: Dictionary) -> bool: return e.place in ["*", "miami"] and not count.has(e.id)).map(func(e: Dictionary) -> String: return e.id); print("never: ", never)
	var crowd := 0; for i in wrecks.size(): var k := 0; for j in wrecks.size(): k += int(wrecks[j] >= wrecks[i] and wrecks[j] < wrecks[i] + 3600.0); crowd = maxi(crowd, k)
	ok(mean > 80.0 and mean < 180.0, "one every one to three minutes on average (%.0f s)" % mean); ok(in3 > n * 0.85, "%d %% come within three minutes of the one before" % (100 * in3 / n)); var long := Array(gaps).filter(func(g: float) -> bool: return g > 600.0).size(); ok(long <= maxi(n / 200, 1), "ten minutes without: %d of %d times (rain on the one-lane streets; the street shows go on there)" % [long, n])
	ok(close == 0, "nothing twice within an hour (%d)" % close); ok(two <= 1, "one big moment at a time"); ok(wrong.is_empty(), "hour and weather kept %s" % [wrong]); ok(crowd <= 2, "at most %d wrecks in an hour, %d in all" % [crowd, wrecks.size()])
	var big := 0; for id: String in rare: big += rare[id]
	ok(big < total * 0.10 and big > blocks, "big ones are rare: %d of %d, %.1f a lap" % [big, total, big / float(blocks * 5)]); ok(rare.values().max() <= blocks * 2, "no big one more often than every second or third lap")
	print("events_rate.gd: ", "all passed" if bad == 0 else "%d FAILED" % bad); quit(1 if bad else 0)
