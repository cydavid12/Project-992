extends SceneTree
## What goes on beside the street (Runtime/cast/godot/street.gd), without drawing: fourteen laps of the real Miami path with places set along it by rule (the real ones need the built city).
## godot --headless --path Runtime/app -s <repo>/Runtime/director/tests/street_shows.gd [-- --real --laps=14]     --real: cache/worlds/miami/cast.p9ca instead of the drawn places
var bad := 0
func ok(what: String, yes: bool, more := "") -> void:
	if not yes: bad += 1
	print(("PASS " if yes else "FAIL ") + what + ("  " + more if more != "" else ""))

func _init() -> void: run.call_deferred()      # in the tree: the cars are made in _ready
func run() -> void:
	var line := PackedVector3Array(); for q: Array in JSON.parse_string(FileAccess.get_file_as_string("res://director/paths/miami.json")).line: line.append(Vector3(q[0], q[1], q[2]))
	var people := CastPeople.new(); var parked := CastParked.new(); var st := CastStreet.new(); for n: Node in [people, parked, st]: root.add_child(n)
	st.people = people; st.parked = parked; var pack := {}
	if "--real" in OS.get_cmdline_user_args(): pack = CastStore.read(ProjectSettings.globalize_path("res://").path_join("../../cache/worlds/miami/cast.p9ca"))
	else: pack = drawn(line)
	st._r.seed = 992; people.dress(25.0); st.take(pack); print("places ", st._place.size(), "  crowd ", "ready" if not people.crowd.info.is_empty() else "MISSING")
	CastStreet._build_all(); var early := 0; var gate := 0; var close := 0; var lane := 0; var most := 0; var where := []; var ends := 0; var heads := 0; var hours := {}
	var laps := 14; for q in OS.get_cmdline_user_args(): if q.begins_with("--laps="): laps = int(q.get_slice("=", 1))      # more laps for what comes on few days and hours (weddings)
	for lap in laps:
		var hour := fposmod(8.0 + lap * 1.7, 24.0); var day := lap % 7; var rain := 0.5 if lap in [5, 11] else 0.0; var wind := Vector2(12.0, 0.0) if lap == 8 else Vector2(3.0, 1.0); var before := {}; var n := line.size(); var seen := {}
		for k in range(0, n * 2):
			var i := k / 2; var a := line[i]; var b := line[(i + 1) % n]; var p := a.lerp(b, 0.5 * (k % 2)); if a.distance_to(b) > 30.0: continue
			var h := fposmod(hour + k * 2.5 / 14.0 / 3600.0, 24.0); var night := smoothstep(18.3, 20.2, h) if h > 12.0 else 1.0 - smoothstep(5.5, 7.0, h); var f := Vector2(b.x - a.x, b.z - a.z).normalized()
			var ahead := PackedVector3Array([p]); for j in 85: var u := i + j * 0.8; ahead.append(line[int(u) % n].lerp(line[(int(u) + 1) % n], fposmod(u, 1.0)))
			var c := {"x": p.x, "y": p.y, "z": p.z, "fwd": f, "origin": [p.x, p.y, p.z], "eye": Vector3(0, 2, 0), "hour": h, "rain": rain, "state": "rain" if rain > 0.0 else "clear", "wetness": rain, "night": night, "temperature": 26.0, "cut": k == 0, "now": (day + 3) * 86400.0 + h * 3600.0, "wind": wind, "slug": "miami"}
			st.step(2.5 / 14.0, c, ahead); most = maxi(most, st.live.size())
			for s: Dictionary in st.live:
				if s.has("seen"): continue
				s.seen = true; seen[s.id] = int(seen.get(s.id, 0)) + 1; if CastStreet.weight(s.id, c) <= 0.0: gate += 1; print("  gate ", s.id, " ", h)
				if k > 40 and st.far(s.p) < 108.0: early += 1; print("  near ", s.id, " ", st.far(s.p))
				for q: Dictionary in st.live: if q != s and Vector2(q.p.x - s.p.x, q.p.z - s.p.z).length() < CastStreet.APART * 0.7: close += 1
				heads = maxi(heads, s.men.size()); st.add_people(people.crowd); people.crowd.flush()
				for m: Dictionary in s.men + s.cars.map(func(x: Array) -> Dictionary: return {"at": x[1], "car": true}):
					var w: Vector3 = (s.b as Basis) * (m.at as Vector3) + s.p; var d := 1e9; for j in range(i, i + 60): d = minf(d, Geometry2D.get_closest_point_to_segment(Vector2(w.x, w.z), Vector2(line[j % n].x, line[j % n].z), Vector2(line[(j + 1) % n].x, line[(j + 1) % n].z)).distance_to(Vector2(w.x, w.z)))
					if d < 2.7: lane += 1; print("  lane ", s.id, " ", snappedf(d, 0.01), " kind ", s.kind)
		print("lap %2d  %05.2f h  day %d%s%s  " % [lap + 1, hour, day, "  rain" if rain > 0.0 else "", "  wind" if wind.x > 9.0 else ""], seen)
		for id: String in seen: hours[id] = int(hours.get(id, 0)) + seen[id]
	st.clear(); ends = parked.held.size() + people.shut.size()
	print("in all ", hours); var asleep: Array = CastStreet.SHOWS.keys().filter(func(x: String) -> bool: return not st.able(x)); print("asleep, the cast has not learnt their motions: ", asleep); ok("every show the cast can play ran", CastStreet.SHOWS.keys().all(func(x: String) -> bool: return hours.has(x) != (x in asleep)), str(CastStreet.SHOWS.keys().filter(func(x: String) -> bool: return not hours.has(x))))
	ok("nothing set up in view", early == 0); ok("hour, day, weather kept", gate == 0); ok("never two on one spot", close == 0); ok("at most %d at once" % CastStreet.LIVE, most <= CastStreet.LIVE, str(most)); ok("nobody and nothing in our lane", lane == 0); ok("everything is taken away again", ends == 0); print("most people at one show ", heads)
	rally(); print("street_shows.gd: ", "all passed" if bad == 0 else "%d FAILED" % bad); quit(1 if bad else 0)

## Two minutes of volleyball at 60 a second.
func rally() -> void:
	var net := 9.0; var low := 9.0; var out := 0; var jump := 0.0; var fast := 0.0; var reach := 0.0; var old := {}; var last := Vector3.ZERO; var step := 0.0; var part := 0.0
	for sd in 4:
		old = {}
		for k in 7200:
			var t := 600.0 + k / 60.0; var b := CastStreet.ball_at(sd, t); low = minf(low, b.y)
			if k > 0: step = maxf(step, b.distance_to(last)); 
			if k > 0 and signf(b.x) != signf(last.x): net = minf(net, minf(b.y, last.y)); out += int(absf(b.z) > 4.0)
			last = b; var at := []
			for n in 4:
				var q := CastStreet.player_at(sd, n, t); at.append(q[0]); if old.has(n): jump = maxf(jump, (q[0] as Vector3).distance_to(old[n]))
				old[n] = q[0]
			part = maxf(part, 1.0 - minf(at[0].distance_to(at[1]), at[2].distance_to(at[3])))
		for i in range(600, 660):
			var t := CastStreet.touch_time(i); var q := CastStreet.player_at(sd, CastStreet.player_of(sd, i), t); var p := CastStreet.touch(sd, i); reach = maxf(reach, Vector2(p.x - q[0].x, p.z - q[0].z).length()); if not String(q[2]) in CastStreet.KINDS: reach = 99.0
	fast = jump * 60.0; ok("ball clears the net (2.43 m)", net > 2.45, "lowest crossing %.2f m" % net); ok("ball never below 0.7 m", low > 0.7, "%.2f" % low); ok("the net is crossed inside the posts", out == 0)
	ok("players run, never jump", fast < 7.5, "fastest %.1f m/s" % fast); ok("whoever plays the ball stands at it", reach < 0.6, "%.2f m" % reach); ok("team mates never inside each other", part < 0.75, "nearest %.2f m" % (1.0 - part))

func drawn(line: PackedVector3Array) -> Dictionary:
	var n := line.size(); var bay := PackedVector3Array(); var yaw := PackedFloat32Array(); var walk := PackedVector3Array(); var spot := PackedVector3Array(); var sa := PackedFloat32Array(); var st := PackedVector3Array(); var a := PackedFloat32Array(); var r := RandomNumberGenerator.new(); r.seed = 5
	for i in range(0, n - 12, 1):
		var m := i * 5; var d := (line[i + 1] - line[i]); d.y = 0; d = d.normalized(); var right := Vector3(-d.z, 0, d.x); var town := m < 1400 or m > 26500 or m > 8900 and m < 13000; var y := atan2(-d.x, -d.z)
		if town:
			walk.append(line[i] + right * 9.0); walk.append(line[i] + d * 2.5 + right * 9.0)
			if i % 20 < 4: bay.append(line[i] + right * 5.4 + d * float(i % 20) * 1.1); yaw.append(y)
			if i % 3 == 0: spot.append(line[i] + right * 12.0); sa.append_array([atan2(right.x, right.z), 1.0, r.randf()])
			if i % 9 == 0: st.append(line[i] + right * 26.0); a.append_array([float((i / 9) % 3), 6.0 + r.randf() * 4.5, atan2(right.x, right.z), float(m)])
		elif i % 19 == 0: st.append(line[i] + right * 5.0); a.append_array([3.0, 1.4, y, float(m)])
	return {"bay_p": flat(bay), "bay_yaw": yaw, "walk_p": flat(walk), "spot_p": flat(spot), "spot_a": sa, "stage_p": flat(st), "stage_a": a}
func flat(p: PackedVector3Array) -> PackedFloat32Array:
	var o := PackedFloat32Array(); for q in p: o.append_array([q.x, q.y, q.z])
	return o
