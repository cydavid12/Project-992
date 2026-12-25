extends RefCounted
## The Infinite World Director. Make one, call `begin`, then `frame(delta)` for every picture. Usage: Runtime/director/API.md.
const Graph := preload("road_graph.gd")
const Seeds := preload("seeds.gd")
const Planner := preload("route_planner.gd")
const Sim := preload("traffic_sim.gd")                  # the version that passed its four 7-day runs
const Weather := preload("weather.gd")
const Events := preload("world_events.gd")
const Clock := preload("sky_clock.gd")
const Ambient := preload("ambient.gd")
const Porsche := preload("porsche.gd")
const Busy := preload("busy.gd")
const LapPlan := preload("lap_plan.gd")
const Solids := preload("solids.gd")
const DENSITY := {"miami": 62, "new-york": 78, "tokyo": 74, "dubai": 70, "amalfi": 24, "norway": 12, "iceland": 9, "swiss-alps": 14, "nocturne": 46, "elysium": 8}
const HOURS := [0.42, 0.34, 0.3, 0.28, 0.32, 0.45, 0.68, 0.95, 1.0, 0.92, 0.88, 0.9, 0.95, 0.94, 0.94, 0.97, 1.0, 1.0, 0.97, 0.9, 0.82, 0.74, 0.64, 0.52]
const EARLY := 200.0             # a tunnel reached this much before the hour already leads on

var data := ""
var state_path := ""
var seeds: Seeds
var graph: Graph
var planner: Planner
var sim                          # Sim, or traffic_sim_next.gd: the version being worked on, loaded only when asked for
var next_traffic := false        # the only switch between the two; set before begin(). Tests: traffic=next
var weather: Weather
var events: Events
var ambient := Ambient.new()
var busy := Busy.new()
var car: Porsche
var place := ""
var local := 0.0                 # Unix time plus zone offset
var bias := 0.0
var places := {}                 # what is remembered of each place
var leaving := false
var sky := {}
var density_scale := 1.0         # set by the performance preset, 0.3 to 1.5
var path := PackedInt32Array()   # the set drive of this place, a closed ring of roads; empty: free choice
var path_i := 0                  # place in the ring of the last road handed to the car
var path_dir := ""               # where <place>.json of the set drives lies; "-" switches them off
var off_path := 0
var plan := {}                   # (road, next road) -> turn to take
var _back := -1
var fixed_place := ""            # not empty: stay here
var available: Array = []
var travel := true                # false: the host changes the place; `wants` then names the next one from inside the tunnel
var wants := ""
var host := {}                     # Runtime/venue decides instead of the clock: {place: now, next, left: seconds until next}
var opened := ""                  # what the clock named when a host without travel opened this place
var files := {}                  # place -> graph file, when it is not data/<place>.p9g
var fade := false                # true for one frame after a cut that was not hidden by a tunnel
var news: Array = []             # what happened since the last frame: events, new place, new destination
var _acc := 0.0
var _edge := -1
const PACE := {"cruise": 0.72, "city": 0.95, "flow": 1.08, "pull": 1.28}      # share of the usual speed of the road
var _stretch := PackedStringArray()   # road -> how it is driven
var sim_show := PackedFloat32Array()
var sim_room := {}
var sim_brisk := {}
var _act := "ease"              # what the Porsche is doing on an open stretch, and until when
var _act_t := 0.0
var speed_choice := 1.0         # 0.6 calm .. 1.0 as made .. 1.2 lively
var refused := ""                # why the files on disk do not belong together; nothing drives then
var _last := {}
var worlds := {}                 # place -> folder of the built world that is shown (world.json); empty: none is shown, nothing to compare
var branches: Array = []        # {name, leaves, joins (places in path), edges}: other short ways, chosen anew every lap
var lap := 0
var story: LapPlan               # what is different about this lap
var alone := false               # this place is the only one there is: nothing to leave for, so nothing is held back before the hour
var _stretch_no := PackedInt32Array()
var _lane_t := 30.0             # until the lane this lap likes is looked for again
var _clock := 0.0               # what the Mac's clock said last
var _behind := 0.0              # how far our own time is behind it
var lap_set: Array = []         # those of this lap
var lap_past: Array = []
var _detour := PackedInt32Array()   # what is left of the branch being fed to the car
var _saved_at := 0.0
var _slow := 1.0                 # real travel time over free travel time, learned per place
var _leg := []                   # [start time, free time] of the current stretch
var report := {"places": 0, "handover": [], "routes": 0, "km": 0.0, "stuck": 0, "max_wait": 0.0, "loops": 0}
var solid_world := true          # trunks, posts, rails, walls, parked cars. Slot 0 is never handed over; the Porsche brakes or steers.
var solids: Solids


## data_dir holds <place>.p9g and <place>.ambient.json; state is a JSON file that is made when missing. local: Unix time + zone offset (0 = ask the Mac).
func begin(data_dir: String, state := "user://director.json", local_time := 0.0, seed_value := 0) -> bool:
	data = data_dir
	state_path = state
	if solid_world and solids == null:
		solids = Solids.new()
	bias = Time.get_time_zone_from_system().bias * 60.0
	local = local_time if local_time > 0.0 else Time.get_unix_time_from_system() + bias
	available = Clock.ORDER.filter(func(p): return files.has(p) or FileAccess.file_exists(data.path_join(p + ".p9g")))
	if available.is_empty():
		return false
	seeds = Seeds.new(seed_value if seed_value != 0 else int(Time.get_unix_time_from_system() * 1000.0) ^ OS.get_process_id())
	weather = Weather.new(seeds.of("weather"))
	events = Events.new(seeds.of("events"))
	resume(_load_state())
	return refused == ""


func resume(d) -> void:
	if d != null:
		seeds.restore(d.seeds)
		weather.rng = seeds.of("weather")
		events.rng = seeds.of("events")
		events.restore(d.events)
		places = d.places
		_enter(_first(), "resume", d)
	else:
		_enter(_first(), "start")


func _left() -> float: return 1e9 if alone else Clock.seconds_left(local) if host.is_empty() else float(host.left)


func _due(t := 0.0) -> String:
	if alone and place != "":
		return place
	if not host.is_empty():
		return host.next if t > 0.0 and t >= float(host.left) else host.place
	if not travel:
		var c: String = Clock.ORDER[Clock.slot(local + t)]
		return place if c == opened or place == "" else c
	if fixed_place != "":
		return fixed_place
	var i := Clock.slot(local + t)
	for k in 10:
		if Clock.ORDER[(i + k) % 10] in available:
			return Clock.ORDER[(i + k) % 10]
	return available[0]


func _first() -> String:
	return fixed_place if fixed_place != "" else _due()


func _enter(p: String, how: String, d = null) -> void:
	if graph != null and not how in ["resume", "wake"]:        # what was saved must not be written over: by a fresh start, or with the time after the sleep
		_remember()
	if graph == null or graph.slug != p:
		if solid_world and solids != null:
			solids.clear()                              # the new place's tiles fill the hash again
		graph = Graph.new()
		var file: String = files.get(p, data.path_join(p + ".p9g"))
		refused = "" if graph.load_file(file) else "director: %s is not a road graph; run Runtime/director/build_all.sh %s" % [file, p]
		if refused == "":
			ambient.load_file(file.get_basename() + ".ambient.json", p)
			refused = _other_world(p, file)
	place = p
	path = PackedInt32Array()
	if refused == "":
		path = _load_path(p)
	if refused != "":                                          # better no drive than one through the air
		push_error(refused)
		return
	_detour = PackedInt32Array()
	lap = int(places[p].get("lap", 0)) if places.has(p) else 0
	lap_past = places[p].get("laps", []).map(func(x): return (x as Array).map(func(y): return int(y))) if places.has(p) else []
	lap_set = []
	if not lap_past.is_empty() and int(places[p].edges) == graph.ne:
		lap_set = lap_past[lap_past.size() - 1].filter(func(b): return b < branches.size())
	elif not branches.is_empty():
		_new_lap()
	story = LapPlan.new(seeds.of("lap"))
	if places.has(p) and places[p].get("story") is Dictionary:
		story.restore(places[p].story)
	if story.plan.is_empty() or how == "wake":                 # after sleep the drive looks new anyway
		story.next()
		story.settle()
	planner = Planner.new(graph, seeds.of("route"))
	sim = (load("res://director/traffic_sim_next.gd") if next_traffic else Sim).new(graph, seeds.of("traffic"), seeds.of("people"))
	sim.now = local
	sim.strict = not path.is_empty()
	sim.plan = plan
	sim.bays = ambient.bays
	sim.show = sim_show
	sim.room = sim_room
	sim.brisk = sim_brisk
	var m = places.get(p)
	if m != null and int(m.edges) == graph.ne:
		planner.restore(m.planner)
	weather.arrive(p, local, m.weather if m != null else null)
	_slow = m.slow if m != null else 2.0
	leaving = false
	_conditions()
	var e := -1
	var s := 9.0
	if how == "tunnel" and not graph.portals_in.is_empty():
		e = graph.portals_in[seeds.of("route").randi() % graph.portals_in.size()]
	elif how in ["resume", "wake"] and d != null and d.place == p and int(d.edges) == graph.ne:      # goes on where it was, however long ago
		e = int(d.edge)
		s = clampf(d.s, 6.0, maxf(graph.edge_len[e] - 6.0, 6.0))
	var by_tunnel := e >= 0 and graph.edge_flags[e] & Graph.PORTAL_IN > 0
	if not path.is_empty() and by_tunnel:                      # out of a tunnel: from here to the set drive, where it was left or where it passes nearest
		path_i = int(m.path_i) if m != null and m.has("path_i") and int(m.edges) == graph.ne else _ring_near(e)
	elif not path.is_empty():
		var i := 0
		if e >= 0 and path.has(e):
			i = path.find(e, int(d.get("path_i", 0))) if path.find(e, int(d.get("path_i", 0))) >= 0 else path.find(e)
		elif e >= 0 and on_drive(e):                             # on a branch when the app was closed: goes on there
			for b in branches:
				if b.edges.has(e):
					_detour = b.edges.slice(b.edges.find(e) + 1)
					i = b.joins - 1
		else:
			s = 9.0
			i = int(m.path_i) if m != null and m.has("path_i") and int(m.edges) == graph.ne else 0
			while graph.edge_len[path[i % path.size()]] < 40.0:
				i += 1
		path_i = i % path.size()
		if _detour.is_empty() and not (e >= 0 and on_drive(e) and not path.has(e)):
			e = path[path_i]
	elif e < 0 or graph.edge_len[e] < 13.0:
		var r := seeds.of("route")
		for k in 200:
			e = r.randi() % graph.ne
			if graph.edge_len[e] > 120.0 and graph.edge_class[e] < 10 and not graph.edge_flags[e] & (Graph.TUNNEL | Graph.PORTAL_IN | Graph.PORTAL_OUT):
				break
		s = 9.0
	var l := graph.edge_lane0[e] + graph.edge_lanes[e] / 2
	sim.place(0, "porsche", l, s, minf(graph.lane_speed[l], graph.comfort(l, s)) * 0.6)
	sim.route = PackedInt32Array([e])
	sim.ridx = 0
	_edge = -1
	sim.clear_others()
	car = Porsche.new(sim)
	opened = Clock.place_at(local)
	events.arrive(local)
	if path.is_empty():
		planner.choose(e, local)
	elif by_tunnel:
		sim.needs_route = true
	else:
		_feed()
	report.places += 1
	fade = how != "tunnel"
	news.append({"what": "place", "place": p, "how": how})


func _conditions() -> void:
	var h := fposmod(local, 86400.0) / 3600.0
	sky = {"sun": Clock.sun(place, local), "moon": Clock.moon(place, local), "hour": h}
	sim.mu = weather.grip()
	sim.pace = weather.pace()
	sim.hour = h
	sim.fill = lerpf(0.86, 0.68, clampf((h - 7.0) / 3.0, 0.0, 1.0)) if h < 17.0 else lerpf(0.68, 0.86, clampf((h - 17.0) / 4.0, 0.0, 1.0))
	var i := int(h)
	var x := lerpf(HOURS[i], HOURS[(i + 1) % 24], h - i)
	sim.target = clampi(roundi(DENSITY[place] * x * density_scale * busy.factor(place, local) * story.now("traffic") * (0.8 if weather.snow_road > 0.4 else 1.0)), 2, 118)
	sim.visible_range = minf(700.0 if graph.urban else 900.0, maxf(weather.visibility * 1.3, 150.0))
	sim.ped_rate = (1.0 if graph.urban else 0.25) * clampf(x * 1.1 - 0.15, 0.05, 1.0) * story.now("people") * (0.45 if weather.rain > 1.0 or weather.snowfall > 0.5 else 1.0)


## One tenth of a second of world time.
func tick() -> void:
	if refused != "":
		return
	var extra := Sim.DT * clampf(_behind * 0.01, -0.05, 0.25)      # time lost in slow pictures comes back unseen: sky and weather run a little faster, the cars do not
	_behind -= extra
	local += Sim.DT + extra
	_pace(Sim.DT)
	sim.step()
	if sim.jumped:
		_tunnel()
	var e := graph.edge_of(sim.lane_of(0))
	if e != _edge:
		if _edge >= 0:
			planner.drove(_edge, local)
			report.km += graph.edge_len[_edge] / 1000.0
			_leg.append([local, graph.edge_len[_edge] / graph.edge_speed[_edge]])
			if _leg.size() > 120:
				_leg.pop_front()
				var free := 0.0
				for q in _leg:
					free += q[1]
				_slow = lerpf(_slow, clampf((local - _leg[0][0]) / maxf(free, 1.0), 1.0, 6.0), 0.02)
		_edge = e
	if planner.busy:
		var r := planner.work(220)
		if not r.is_empty():
			_join(r)
	elif sim.tick % 10 == 3:
		_guide()
	if sim.tick % 10 == 0:
		weather.step(1.0, local)
		story.step(1.0)
		_lane_habit(1.0)
		_conditions()
		_events()
		if sim.still[0] > report.max_wait:
			report.max_wait = sim.still[0]
		if absf(sim.still[0] - 240.0) < 0.55:
			report.stuck += 1
			sim.needs_route = path.is_empty()                  # on a set drive it waits: there is no other way
	if local - _saved_at > 60.0:
		_saved_at = local
		save()


func _ahead_m() -> float:
	var x = -sim.s_of(0)
	for i in range(sim.ridx, sim.route.size()):
		x += graph.edge_len[sim.route[i]]
	return x


func _guide() -> void:
	var left := _left()
	var by_tunnel := not host.is_empty() and not graph.portals_out.is_empty()      # Runtime/venue only names another place when a tunnel can bring it
	if not path.is_empty() and not by_tunnel:
		if _due() != place:
			if travel and fixed_place == "":
				_enter(_due(), "fade")
				return
			if not travel and wants == "":
				wants = _due()
				opened = wants
		_follow()
		return
	if travel and fixed_place == "" and graph.portals_out.is_empty() and _due() != place:
		_enter(_due(), "fade")                             # a place without a tunnel out: change with a fade
		return
	if (not travel or fixed_place == "" and available.size() > 1) and not leaving and not graph.portals_out.is_empty() and (left < 3000.0 or _due() != place):
		var best := -1
		var bt := 1e18
		var e = sim.route[mini(sim.ridx + 2, sim.route.size() - 1)]
		for k in graph.flow_goal.size():
			if graph.edge_flags[graph.flow_goal[k]] & Graph.PORTAL_OUT and (not host.has("portals") or graph.flow_goal[k] in host.portals) and graph.flow_time[k * graph.ne + e] < bt:
				bt = graph.flow_time[k * graph.ne + e]
				best = graph.flow_goal[k]
		if (left < bt * _slow * 1.1 + 45.0 and _due(left + 1.0) != place) or _due() != place:
			leaving = true
			path = PackedInt32Array()                          # the set drive ends here; the next place has its own
			_cut()
			planner.goal_name = "tunnel"
			planner.start(sim.route[sim.route.size() - 1], best, local)
			news.append({"what": "leaving", "to": _due(left + 1.0) if _due() == place else _due()})
			return
	if not path.is_empty():
		_follow()
		return
	if sim.needs_route or _ahead_m() < (1100.0 if graph.urban else 2500.0) and not (leaving and graph.edge_flags[sim.route[sim.route.size() - 1]] & Graph.PORTAL_OUT):
		sim.needs_route = false
		if leaving:
			leaving = false
			return
		planner.choose(sim.route[sim.route.size() - 1], local)


## The set drive of a place, when there is one and it was made for exactly this road graph.
## The road graph lies on the roads of one build of the world. Another build has other heights and lanes: cars would float or sink.
func _other_world(p: String, file: String) -> String:
	var dir: String = worlds.get(p, "")
	if dir == "" or not FileAccess.file_exists(dir.path_join("world.json")):
		return ""
	var w = JSON.parse_string(FileAccess.get_file_as_string(dir.path_join("world.json")))
	var there := String(w.get("network_md5", "")) if w is Dictionary else ""
	var here := String(graph.meta.get("network", {}).get("md5", ""))
	if there == "":
		push_warning("director: the world in %s does not say which roads it was built from; whether %s fits cannot be checked" % [dir, file])
		return ""
	if there == here:
		return ""
	return "director: %s was built %s, the world in %s from roads %s; run Runtime/director/build_all.sh %s and Runtime/app/tools/plug_in.sh" % [file, "without the city's roads" if here == "" else "on roads " + here.left(8), dir, there.left(8), p]


func _load_path(p: String) -> PackedInt32Array:
	if path_dir == "-":
		return PackedInt32Array()
	var month: int = Time.get_datetime_dict_from_unix_time(int(local)).month
	var j := {}
	if path_dir == "" and not ambient.drives.is_empty():       # it travels with the graph
		j = ambient.drives.get("", {})
		var w = ambient.drives.get("winter")                   # a drive for the months when the summer road is shut
		if w != null and (w.months as Array).any(func(m): return int(m) == month):
			j = w
	else:
		var dir: String = path_dir if path_dir != "" else get_script().resource_path.get_base_dir() + "/paths"
		var named := dir.path_join(p + ".json")
		if FileAccess.file_exists(dir.path_join(p + ".winter.json")):
			var w: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(dir.path_join(p + ".winter.json")))
			if (w.months as Array).any(func(m): return int(m) == month):
				j = w
		if j.is_empty() and FileAccess.file_exists(named):
			j = JSON.parse_string(FileAccess.get_file_as_string(named))
	if j.is_empty():
		return PackedInt32Array()                               # a place without a set drive
	var file: String = files.get(p, data.path_join(p + ".p9g"))      # road numbers mean nothing in another graph: the very same file, or no set drive at all
	if int(j.graph.edges) != graph.ne or int(j.graph.lanes) != graph.nl or String(j.graph.get("md5", "")) != FileAccess.get_md5(file):
		refused = "director: the drive for %s belongs to another road graph than %s; run Runtime/director/build_all.sh %s" % [p, file, p]
		return PackedInt32Array()
	if String(j.graph.get("network_md5", "")) != String(graph.meta.get("network", {}).get("md5", "")):
		refused = "director: the drive for %s was made on other built roads than its road graph; run Runtime/director/build_all.sh %s" % [p, p]
		return PackedInt32Array()
	for k in j.get("signal_offsets", {}):
		graph.tls_offset[int(k)] = float(j.signal_offsets[k])
	plan = {}
	for i in j.edges.size():
		plan[Vector2i(int(j.edges[i]), int(j.edges[(i + 1) % j.edges.size()]))] = int(j.turns[i])
	_stretch = PackedStringArray()
	_stretch_no = PackedInt32Array()
	sim_show = PackedFloat32Array()
	sim_room = {}
	sim_brisk = {}
	if j.has("stretches"):
		_stretch.resize(graph.ne)
		_stretch_no.resize(graph.ne)
		sim_show.resize(graph.ne)
		sim_show.fill(1.0)
		var S: Array = j.stretches
		for k in S.size():
			for i in range(int(S[k].first), int(S[k + 1].first) if k + 1 < S.size() else j.edges.size()):
				_stretch[int(j.edges[i])] = S[k].style
				_stretch_no[int(j.edges[i])] = k
				var usual: float = graph.edge_speed[int(j.edges[i])]
				sim_show[int(j.edges[i])] = PACE.get(S[k].style, 1.0) if S[k].style != "pull" else clampf(30.5 / usual, 1.0, 1.75)
				if S[k].style == "pull" and usual < 21.0:
					sim_brisk[int(j.edges[i])] = clampf(21.0 / usual, 1.0, 1.35)
		for i in j.edges.size():
			for q in j.lane_room[i].size():
				sim_room[graph.edge_lane0[int(j.edges[i])] + q] = float(j.lane_room[i][q])
	branches = []
	for b in j.get("branches", []):
		var way := PackedInt32Array([int(j.edges[int(b.leaves)])])
		way.append_array(PackedInt32Array(b.edges))
		way.append(int(j.edges[int(b.joins)]))
		for i in b.turns.size():
			plan[Vector2i(way[i], way[i + 1])] = int(b.turns[i])
		branches.append({"name": b.name, "leaves": int(b.leaves), "joins": int(b.joins), "edges": PackedInt32Array(b.edges)})
	return PackedInt32Array(j.edges)


## The road of the set drive that starts nearest to the open end of a portal.
func _ring_near(e: int) -> int:
	var l := graph.edge_lane0[e]
	var a := graph.pos(l, graph.lane_len[l])
	var best := 0
	for i in path.size():
		if graph.pos(graph.edge_lane0[path[i]], 0.0).distance_squared_to(a) < graph.pos(graph.edge_lane0[path[best]], 0.0).distance_squared_to(a):
			best = i
	return best


func _feed() -> void:
	while _ahead_m() < 3000.0:
		if not _detour.is_empty():
			sim.route.append(_detour[0])
			_detour.remove_at(0)
			continue
		if sim.route[sim.route.size() - 1] == path[path_i]:
			var b := _branch_at(path_i)
			if b >= 0:
				_detour = branches[b].edges.duplicate()
				path_i = branches[b].joins - 1
				news.append({"what": "branch", "name": branches[b].name})
				continue
		path_i = (path_i + 1) % path.size()
		if path_i == 0:
			_new_lap()
		sim.route.append(path[path_i])


## The branch taken from here on this lap, or -1.
func _branch_at(i: int) -> int:
	for b in branches.size():
		if branches[b].leaves == i and lap_set.has(b):
			return b
	return -1


## How this stretch is driven: cruise, city, flow, pull.
func stretch_style() -> String:
	return _stretch[_edge] if _edge >= 0 and _edge < _stretch.size() and _stretch[_edge] != "" else "city"


## Speed as part of the show: easy going, then a pull through the gears; from a green light on the wide streets with some spirit; Ocean Drive slowly.
func _pace(dt: float) -> void:
	if _stretch.is_empty():
		return
	var style: String = _stretch[_edge] if _edge >= 0 and _edge < _stretch.size() else "city"
	var v: float = sim.v[0]
	var gap: float = sim.lead0.x
	var dry: bool = weather.wet < 0.25 and weather.snow_road < 0.05 and weather.visibility > 800.0
	var r := seeds.of("route")
	_act_t -= dt
	if style in ["pull", "flow"] and v < 1.0:                  # the next green light
		_act = "pull"
		_act_t = 9.0 if style == "flow" else 25.0
	elif _act_t <= 0.0 or (_act == "pull" and style not in ["pull", "flow"]):
		if style == "pull" and _act != "pull" and gap > 60.0 and dry and r.randf() < 0.55 + 0.4 * story.now("pulls"):
			_act = "pull"
			_act_t = r.randf_range(16.0, 38.0) * story.now("pulls")
		else:
			_act = "ease"
			_act_t = r.randf_range(9.0, 24.0)
	var aim := 1.0
	var hard := 0.0
	if _act == "pull" and style in ["pull", "flow"]:
		hard = (1.0 if style == "pull" else 0.5) * (1.0 if dry else 0.25) * speed_choice
	elif style == "pull":
		aim = 0.74
	elif style == "cruise":
		aim = 0.92 + 0.16 * sin(local * 0.021) * sin(local * 0.0083)
	var own := story.stretch(_stretch_no[_edge]) if _edge >= 0 else 1.0
	aim *= lerpf(1.0, speed_choice, 0.5) * (minf(own, 1.02) if _act == "pull" else own)      # the pulls end at the same top speed
	sim.swing = lerpf(sim.swing, aim, 1.0 - exp(-dt / (0.8 if _act == "pull" else 4.0)))
	sim.push = move_toward(sim.push, clampf(hard, 0.0, 1.0), dt * 2.0)


## A lap has a side of the road it likes. The wish is handed to the simulation as one of its own lane changes, with every check it makes for those.
func _lane_habit(dt: float) -> void:
	_lane_t -= dt
	var want := int(story.plan.get("lane", 0))
	if _lane_t > 0.0 or want == 0 or path.is_empty():
		return
	var l: int = sim.lane_of(0)
	if l >= graph.nl or sim.v[0] < 7.0 or sim.latq[0] < 1.0 or sim.lc_dir[0] != 0 or sim.must_change or sim.over.has(0) or not sim._hazard.is_empty():
		return
	var e := graph.lane_edge[l]
	var t := l + want
	var s: float = sim.s_of(0)
	if t < graph.edge_lane0[e] or t >= graph.edge_lane0[e] + graph.edge_lanes[e] or graph.lane_len[l] - s < 60.0 + sim.v[0] * 4.0 or sim.room.get(t, 0.0) - s < 800.0:
		return
	var n: int = sim._next_edge(0, e)
	if n >= 0 and sim._shift(t, n) != 0:
		return
	sim.over[0] = [want, 9.0, l, true]
	_lane_t = seeds.of("lap").randf_range(45.0, 150.0)


## Which branches the next lap takes: two or more, never the same choice as in the last laps.
func _new_lap() -> void:
	lap += 1
	story.next()
	events.lap()
	news.append({"what": "lap", "lap": lap})
	if branches.is_empty():
		return
	var r := seeds.of("route")
	var pick := []
	for tries in 40:
		pick = []
		for b in branches.size():
			if r.randf() < 0.45:
				pick.append(b)
		if pick.size() >= mini(2, branches.size()) and pick.size() < maxi(branches.size() - 1, 2) and not lap_past.has(pick):
			break
	lap_set = pick
	lap_past.append(pick)
	if lap_past.size() > 12:
		lap_past.pop_front()


## Is this road part of the set drive or of one of its branches?
func on_drive(e: int) -> bool:
	return path.has(e) or branches.any(func(b): return b.edges.has(e))


## Keeps the car on the set drive. Only when a turn was missed is a way back looked for: to the ring a little further on.
func _follow() -> void:
	if sim.needs_route:
		sim.needs_route = false
		off_path += 1
		var from = sim.route[sim.route.size() - 1]
		var near := maxi(path.find(_edge), 0)
		_back = (near + 4) % path.size()
		if _edge >= 0 and not path.has(_edge):                   # also from a branch: to where it joins the drive
			_back = (path_i + 1) % path.size()
		_detour = PackedInt32Array()
		planner.start(from, path[_back], local)
	elif not planner.busy:
		_feed()
	if sim.ridx > 40:
		sim.route = sim.route.slice(sim.ridx - 2)
		sim.ridx = 2


## Forget the route beyond what the car is already committed to.
func _cut() -> void:
	var last := graph.edge_of(sim.path[0][sim.path[0].size() - 1])
	for i in range(sim.ridx, sim.route.size()):
		if sim.route[i] == last:
			sim.route = sim.route.slice(0, mini(i + 2, sim.route.size()))
			return


func _join(r: PackedInt32Array) -> void:
	if r[0] != sim.route[sim.route.size() - 1]:
		sim.needs_route = true
		return
	sim.route = sim.route.slice(maxi(sim.ridx - 1, 0))
	sim.ridx = mini(sim.ridx, 1)
	sim.route.append_array(r.slice(1))
	report.routes += 1
	if not path.is_empty():
		path_i = _back
		_feed()
	elif not leaving:
		news.append({"what": "destination", "name": planner.goal_name, "kind": graph.meta.categories[planner.goal_cat]})


func _tunnel() -> void:
	var left := _left()
	var to := _due()
	if to == place and left < EARLY:
		to = _due(left + 1.0)
	leaving = false
	if to != place and not travel:
		wants = to
		to = place
	if to != place:
		var x := left if left < Clock.SLOT * 0.5 else left - Clock.SLOT
		report.handover.append(snappedf(-x, 0.1))
		_enter(to, "tunnel")
	elif not path.is_empty():
		report.loops += 1                                    # the two ends of the drive join in the dark
		car.ready = false
		_edge = -1
	else:
		report.loops += 1
		path = _load_path(place)
		sim.needs_route = true
		sim.route = PackedInt32Array([graph.edge_of(sim.lane_of(0))])
		sim.ridx = 0
		car.ready = false


func _km() -> float:
	if path.is_empty(): ## the fed path runs up to 3 km ahead of the car; measure the car's own edge
		return -1.0
	var e := graph.edge_of(sim.lane_of(0))
	var i := path.find(e)
	if i < 0:
		return -1.0
	var m := 0.0
	for k in i:
		m += float(graph.edge_len[path[k]])
	if sim.has_method("s_of"):
		m += clampf(float(sim.s_of(0)), 0.0, float(graph.edge_len[e]))
	return m


func _events() -> void:
	var e := graph.edge_of(sim.lane_of(0))
	var f := graph.edge_flags[e]
	var d := Time.get_date_dict_from_unix_time(int(local))
	var road := []
	for k in graph.meta.flags:
		if f & int(graph.meta.flags[k]):
			road.append(k)
	var x = events.step({"place": place, "now": local, "hour": sky.hour, "month": d.month, "date": "%02d-%02d" % [d.month, d.day], "weather": Weather.STATES[weather.state], "wind": weather.wind, "wet": weather.wet, "rain": weather.rain, "cloud": weather.cloud,
		"sun": rad_to_deg(sky.sun.elevation), "lanes": graph.edge_lanes[e], "road": road, "urban": graph.urban, "tunnel": f & Graph.TUNNEL > 0, "left": 1e9 if alone else Clock.seconds_left(local), "km": _km(), "spacing": story.now("spacing"), "likes": story.likes})
	if x != null:
		news.append({"what": "event", "event": x})


## The Mac slept, or its clock was changed.
func resync(local_time: float) -> void:
	var gap := local_time - local
	if refused != "":
		return
	_behind = 0.0
	var d := state()                                           # before the clock moves: where the car is and what the sky was doing
	local = local_time
	if _first() != place or gap < -5.0 or gap > 1800.0:
		_enter(_first(), "wake", d)
	else:
		weather.away(local - gap, local)
		events.next_t = maxf(events.next_t, local + 20.0)      # nothing is made up for that fell into the sleep
		_conditions()
		sim.now = local
		sim._drop_all(0)
		sim.clear_others()
		fade = gap > 120.0
	news.append({"what": "wake", "gap": gap})


## The Mac's clock, once per picture, with the time that picture took. Only a real jump (sleep, clock set) cuts to the present: that clears the road.
## A slow Mac loses a little every picture; that is caught up without anybody seeing it.
func follow(t: float, delta: float) -> void:
	var jump := t - _clock - delta if _clock > 0.0 else t - local
	_clock = t
	if absf(jump) > 5.0:
		resync(t)
	elif absf(t - local) > 180.0:                               # far too slow for that: only sky and weather hop, the cars stay
		if t > local:
			weather.away(local, t)
		local = t
		_behind = 0.0
	else:
		_behind = t - local


## Everything one picture needs. Never does more than 0.3 s of world time, whatever delta says.
func frame(delta: float, live := true) -> Dictionary:
	if live:
		follow(Time.get_unix_time_from_system() + bias, delta)
	_acc = minf(_acc + delta, 0.3)
	while _acc >= Sim.DT:
		_acc -= Sim.DT
		tick()
	if refused != "" and not _last.is_empty():
		return _last
	var u := _acc / Sim.DT
	var me := car.frame(u, delta)
	var out := []
	var night: bool = sky.sun.elevation < 0.02 or weather.rain > 0.3 or weather.visibility < 2000.0 or weather.snowfall > 0.1
	var solids_on := solid_world and solids != null and solids.live()
	for i in range(1, Sim.CAP):
		if sim.on[i] != 1:
			continue
		var pose: Transform3D = sim.pose(i, u)
		var spd: float = sim.v[i]
		var dent := 0.0
		if solids_on and (sim.latq[i] < 1.0 or sim.park[i] > 0.0 or sim.leave[i] > 0.0 or solids.holding(i)):
			var fix: Dictionary = solids.present(i, pose, spd, sim.ln[i], sim.wd[i], sim.kind[i], delta, sim.born[i], sim.ln[i] * 0.28)   # 0.28: pose() is the rear axle, the box centre is ahead of it
			pose = fix.pose
			spd = fix.speed
			dent = fix.crumple
		out.append({"id": i, "born": sim.born[i], "kind": sim.kind[i], "seed": sim.seed_of[i], "pose": pose, "speed": spd, "crumple": dent, "brake": sim.a[i] < -0.5 or spd < 0.05, "indicator": _npc_blink(i), "lights": night})
	if solids_on:
		var crash := false
		for e in events.active:
			if "crash" in e.tags:
				crash = true
				break
		if crash:
			for q in sim.guests:
				solids.present_guest(q, delta)          # stored for cast; the clip still plays, and sim.guests is left as the cast wrote it
	me["lights"] = night
	me["wipers"] = clampf(weather.rain / 8.0, 0.25, 1.0) if weather.rain > 0.15 or weather.snowfall > 0.2 else 0.0
	var f := graph.edge_flags[graph.edge_of(sim.lane_of(0))]
	var r := {"time": local, "place": place, "car": me, "traffic": out, "people": _people_now(), "weather": weather.out(), "sky": sky, "events": events.active, "news": news, "fade": fade,
		"tunnel": f & Graph.TUNNEL > 0, "portal": f & (Graph.PORTAL_IN | Graph.PORTAL_OUT) > 0, "ambient": ambient.at_time(local, Vector2(me.pose.origin.x, me.pose.origin.z), 6000.0, sky.hour, weather.wind, weather.visibility)}
	news = []
	fade = false
	_last = r
	return r


func _npc_blink(i: int) -> int:
	var side := -1 if graph.left else 1
	if sim.park[i] > 0.0:
		return side
	if sim.leave[i] > 0.0:
		return -side
	if sim.lc_dir[i] != 0:
		return -side * sim.lc_dir[i]
	for m in range(sim.pi[i], mini(sim.path[i].size(), sim.pi[i] + 2)):
		var l: int = sim.path[i][m]
		if l >= graph.nl and sim.start[i][m] - sim.odo[i] < 40.0:
			var k := graph.conn_dir[l - graph.nl]
			return 0 if k == 0 or k == 5 else -1 if k == 1 or k == 3 else 1
	return 0


func _people_now() -> Array:
	var out := []
	for k in sim.ped:
		if k % 2 == 1:
			var q: Dictionary = sim.ped[k]
			var u := clampf((sim.now - q.t0) / (q.t1 - q.t0 - 1.0), 0.0, 1.0)
			var a: Vector2 = q.to if q.back else q.from
			var b: Vector2 = q.from if q.back else q.to
			var p := a.lerp(b, u)
			out.append({"id": q.seed, "at": Vector3(p.x, q.y, p.y), "dir": (b - a).normalized(), "count": q.n, "seed": q.seed, "walking": true})
	for x in sim.xwait:
		var h: Dictionary = sim.xwait[x]
		if h.skip or sim.now < h.t0:
			continue
		var l := graph.xing_lane[graph.xing0[x]]
		var t := graph.dir(l, graph.xing_s[graph.xing0[x]])
		var n := graph.xing0[x + 1] - graph.xing0[x]
		var u := clampf((sim.now - h.go) / (h.dur - 1.0), 0.0, 1.0) if h.go > 0.0 else 0.0
		var c := Vector2(graph.xing_x[x], graph.xing_z[x]) + Vector2(-t.y, t.x) * (n * 1.65 + 1.6) * (1.0 - 2.0 * u)
		out.append({"id": h.get("seed", x), "at": Vector3(c.x, graph.xing_y[x], c.y), "dir": Vector2(t.y, -t.x), "count": h.get("n", 1), "seed": h.get("seed", x), "walking": h.go > 0.0 and u < 1.0})
	return out


## Lamps within r metres: per approach road, what each movement shows. The world draws exactly these.
func signals_near(at: Vector2, r: float) -> Array:
	var out := []
	for e in graph.edges_near(at.x, at.y, r):
		if not graph.edge_flags[e] & Graph.SIGNAL_END:
			continue
		var l0 := graph.edge_lane0[e]
		var q := graph.pos(l0, graph.lane_len[l0])
		if Vector2(q.x, q.z).distance_to(at) > r:
			continue
		var m := {}
		for l in range(l0, l0 + graph.edge_lanes[e]):
			for c in range(graph.lane_conn0[l], graph.lane_conn0[l + 1]):
				if graph.conn_tls[c] >= 0:
					var k: int = [0, 1, 2, 1, 2, 0][graph.conn_dir[c]]
					m[k] = maxi(m.get(k, 0), graph.signal_of(c, sim.now))
		out.append({"edge": e, "at": q, "dir": graph.dir(l0, graph.lane_len[l0]), "lanes": graph.edge_lanes[e], "through": m.get(0, -1), "left": m.get(1, -1), "right": m.get(2, -1)})
	return out


## The next real turn on the way (joining and leaving slip roads count, bends do not).
func guidance() -> Dictionary:
	var d = -sim.s_of(0)
	for i in range(sim.ridx, sim.route.size() - 1):
		var e = sim.route[i]
		d += graph.edge_len[e]
		for k in range(graph.eadj0[e], graph.eadj0[e + 1]):
			if graph.eadj[k] == sim.route[i + 1] and graph.eadj_turn[k] in [1, 2]:
				var a := graph.dir(graph.edge_lane0[e], graph.edge_len[e])
				var b := graph.dir(graph.edge_lane0[sim.route[i + 1]], 0.0)
				var x := a.cross(b)
				return {"to": planner.goal_name, "turn": "right" if x > 0.0 else "left", "in": maxf(d, 0.0), "onto": graph.names[graph.edge_name[sim.route[i + 1]]], "ahead": _ahead_m()}
	return {"to": planner.goal_name, "turn": "straight", "in": _ahead_m(), "onto": "", "ahead": _ahead_m()}


## Points every `step` metres along the way ahead, nearest first, one step ahead of the car: x, y, z triplets.
func way_ahead(metres: float, step: float) -> PackedFloat64Array:
	var out := PackedFloat64Array()
	var d := step
	var p: PackedInt32Array = sim.path[0]
	var o: float = sim.odo[0]
	var last := -1
	for m in range(sim.pi[0], p.size()):
		var a: float = sim.start[0][m] - o
		while d <= metres and d < a + graph.lane_len[p[m]]:
			var q := graph.pos(p[m], d - a)
			out.append_array([q.x, q.y, q.z])
			d += step
		last = m
	var end: float = sim.start[0][last] - o + graph.lane_len[p[last]]
	var e := graph.edge_of(p[last])
	var on_route := false
	for i in range(sim.ridx, sim.route.size()):
		if on_route:
			var l := graph.edge_lane0[sim.route[i]] + graph.edge_lanes[sim.route[i]] / 2
			while d <= metres and d < end + graph.lane_len[l]:
				var q := graph.pos(l, maxf(d - end, 0.0))
				out.append_array([q.x, q.y, q.z])
				d += step
			end += graph.lane_len[l]
		elif sim.route[i] == e:
			on_route = true
	return out


# ------------------------------------------------------------------ memory
func _remember() -> void:
	places[place] = {"edges": graph.ne, "planner": planner.save(), "weather": weather.save(local), "slow": _slow, "lap": lap, "laps": lap_past, "story": story.save(), "path_i": path.find(_edge) if path.has(_edge) else path_i}


func state() -> Dictionary:
	_remember()
	var at := graph.edge_of(sim.lane_of(0))              # a piece of road long enough to start on again
	var s = sim.s_of(0) if sim.lane_of(0) < graph.nl else 6.0
	for i in range(sim.ridx, sim.route.size()):
		if graph.edge_len[at] >= 14.0:
			break
		at = sim.route[i]
		s = 6.0
	return {"schema": "p992.director-state/1", "local": local, "place": place, "edges": graph.ne, "edge": at, "s": s, "path_i": maxi(path.find(_edge), 0), "seeds": seeds.save(), "places": places, "events": events.save()}


func save() -> void:
	if state_path == "":
		return
	var f := FileAccess.open(state_path + ".new", FileAccess.WRITE)
	if f == null:
		return
	f.store_string(JSON.stringify(state(), "", true, true))
	f.close()
	DirAccess.rename_absolute(ProjectSettings.globalize_path(state_path + ".new"), ProjectSettings.globalize_path(state_path))


func _load_state():
	if state_path == "" or not FileAccess.file_exists(state_path):
		return null
	var d = JSON.parse_string(FileAccess.get_file_as_string(state_path))
	return d if d is Dictionary and d.get("schema") == "p992.director-state/1" else null
