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
const Stock := preload("stock.gd")
const Solids := preload("solids.gd")
const SolidTiles := preload("solid_tiles.gd")
const Rail := preload("rail.gd")
const Bascule := preload("bascule.gd")
const DENSITY := {"miami": 92, "new-york": 78, "tokyo": 74, "dubai": 70, "amalfi": 24, "norway": 12, "iceland": 9, "swiss-alps": 14, "nocturne": 46, "elysium": 8}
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
var _clock := 0.0                # what the Mac's clock said last
var _behind := 0.0               # how far `local` is behind it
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
const PACE := {"cruise": 0.92, "city": 1.08, "flow": 1.36, "pull": 1.4}      # share of the usual speed of the road
const TOP := {"cruise": 13.5, "city": 21.0, "flow": 34.0, "pull": 50.0}      # m/s, the most a burst may reach there
var _stretch := PackedStringArray()   # road -> how it is driven
var sim_show := PackedFloat32Array()
var sim_top := PackedFloat32Array()
var sim_room := {}
var sim_brisk := {}
var _act := "ease"                   # what the Porsche is doing on an open stretch, and until when
var _act_t := 0.0
var speed_choice := 1.0         # 0.6 calm .. 1.0 as made .. 1.2 lively
var refused := ""                # why the files on disk do not belong together; nothing drives then
var _last := {}
var worlds := {}                 # place -> folder of the built world that is shown (world.json); empty: none is shown, nothing to compare
var branches: Array = []        # {name, leaves, joins (places in path), edges}: other short ways, chosen anew every lap
var lap := 0
var story: LapPlan               # what is different about this lap
var story_on := true             # false: every lap is driven the same way, with the same number of cars for the hour
var _stretch_no := PackedInt32Array()
var _lane_t := 30.0              # until the lane this lap likes is looked for again
var lap_set: Array = []         # those of this lap
var lap_past: Array = []
var _detour := PackedInt32Array()   # what is left of the branch being fed to the car
var _saved_at := 0.0
var _slow := 1.0                 # real travel time over free travel time, learned per place
var _leg := []                   # [start time, free time] of the current stretch
var report := {"places": 0, "handover": [], "routes": 0, "km": 0.0, "stuck": 0, "max_wait": 0.0, "loops": 0}
var solid_world := true          # trunks, posts, rails, walls, parked cars. Slot 0 is never handed over; the Porsche brakes or steers.
var solids: Solids
var solid_tiles := SolidTiles.new()      # what the built city puts into it, a little per picture
const SOLID_US := 200
var rail := Rail.new()           # trains on the level crossings of the drive
var opening_bridges := true      # bascule bridges open now and then; false: they stay down
var bascule: Bascule


## data_dir holds <place>.p9g and <place>.ambient.json; state is a JSON file that is made when missing. local: Unix time + zone offset (0 = ask the Mac).
func begin(data_dir: String, state := "user://director.json", local_time := 0.0, seed_value := 0) -> bool:
	data = data_dir
	state_path = state
	if solid_world and solids == null:
		solids = Solids.new()
	Solids.world = solids if solid_world else null       # the cast puts its parked cars in there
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


func _left() -> float: return Clock.seconds_left(local) if host.is_empty() else float(host.left)


func _due(t := 0.0) -> String:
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
	if graph != null and not how in ["resume", "wake"]:        # what was saved is not written over by the fresh start before it: so the app never remembered its weather
		_remember()
	if graph == null or graph.slug != p:
		if solid_world and solids != null:
			solids.clear()                              # the new place's tiles fill the hash again
			solid_tiles.open(worlds.get(p, "").path_join("solids.p9s"))
		graph = Graph.new()
		_at_lamp = {}
		_waved = {}
		_noticed = {}
		var file: String = files.get(p, data.path_join(p + ".p9g"))
		refused = "" if graph.load_file(file) else "director: %s is not a road graph; run Runtime/director/build_all.sh %s" % [file, p]
		if refused == "":
			ambient.load_file(file.get_basename() + ".ambient.json", p)
			refused = _other_world(p, file)
	place = p
	path = PackedInt32Array()
	_from_m = PackedFloat64Array()
	if refused == "":
		path = _load_path(p)
	if refused != "":                                          # better no drive than one through the air
		push_error(refused)
		return
	_detour = PackedInt32Array()
	story = LapPlan.new(seeds.of("lap"))
	if places.has(p) and places[p].get("story") is Dictionary:
		story.restore(places[p].story)
	if story.plan.is_empty():
		story.next()
	lap = int(places[p].get("lap", 0)) if places.has(p) else 0
	lap_past = places[p].get("laps", []).map(func(x): return (x as Array).map(func(y): return int(y))) if places.has(p) else []
	lap_set = []
	if not lap_past.is_empty() and int(places[p].edges) == graph.ne:
		lap_set = lap_past[lap_past.size() - 1].filter(func(b): return b < branches.size())
	elif not branches.is_empty():
		_new_lap()
	planner = Planner.new(graph, seeds.of("route"))
	sim = (load("res://director/traffic_sim_next.gd") if next_traffic else Sim).new(graph, seeds.of("traffic"), seeds.of("people"))
	sim.now = local
	sim.strict = not path.is_empty()
	sim.plan = plan
	sim.bays = ambient.bays
	sim.show = sim_show
	sim.dash_top = sim_top
	sim.room = sim_room
	sim.brisk = sim_brisk
	sim.rail = rail if rail.load_place(p, graph, sim) else null
	bascule = Bascule.new(graph, seeds.of("bascule"), p) if opening_bridges else null
	if bascule != null and bascule.list.is_empty():
		bascule = null
	sim.bascule = bascule
	var m = places.get(p)
	if m != null and int(m.edges) == graph.ne:
		planner.restore(m.planner)
	weather.arrive(p, local, m.weather if m != null else null)
	if m != null:
		_same_sky(m.weather)
	_slow = m.slow if m != null else 2.0
	leaving = false
	_conditions()
	var e := -1
	var s := 9.0
	if how == "tunnel" and not graph.portals_in.is_empty():
		e = graph.portals_in[seeds.of("route").randi() % graph.portals_in.size()]
	elif how == "resume" and d != null and d.place == p and int(d.edges) == graph.ne and local - float(d.local) < 14400.0 and local >= float(d.local) - 2.0:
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
	if not path.is_empty() and not by_tunnel:                  # in the lane its next turn leaves from: put down on a road of 14 m in another it stood for four minutes and then left the drive (km 14.91)
		var turn: int = plan.get(Vector2i(e, _detour[0] if not _detour.is_empty() else path[(path_i + 1) % path.size()]), -1)
		if turn >= 0:
			l = graph.conn_from[turn]
	sim.place(0, "porsche", l, s, minf(graph.lane_speed[l], graph.comfort(l, s)) * 0.6)
	sim.route = PackedInt32Array([e])
	sim.ridx = 0
	_edge = -1
	sim.clear_others()
	_causeways(true)
	car = Porsche.new(sim)
	_load_lie(p)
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
	sim.fill = Busy.sim_fill(Busy.park_fill(place, h)) if Busy.life and place == "miami" else Busy.old_fill(h)
	var i := int(h)
	var x := lerpf(HOURS[i], HOURS[(i + 1) % 24], h - i)
	_share = density_scale * busy.factor(place, local) * _own("traffic") * (0.8 if weather.snow_road > 0.4 else 1.0)
	_town = clampi(roundi(DENSITY[place] * x * _share), 2, 118)
	sim.visible_range = minf(700.0 if graph.urban else 900.0, maxf(weather.visibility * 1.3, 150.0))
	sim.ped_rate = (1.0 if graph.urban else 0.25) * clampf(x * 1.1 - 0.15, 0.05, 1.0) * _own("people") * (0.45 if weather.rain > 1.0 or weather.snowfall > 0.5 else 1.0)
	_causeways()


## Miami's causeways carry their own number of cars (stock.gd). They are kept as far as they can be seen.
var _share := 1.0
var _town := 40
var _stock := Stock.new()


func _causeways(first := false) -> void:
	sim.target = _town
	if place != "miami" or not Busy.life or sim.on[0] == 0 or _stock.near(graph, sim.ego_xy()) <= 0.0:
		return
	sim.visible_range = clampf(weather.visibility * 1.3, 150.0, Stock.FAR - 150.0)
	sim.target = clampi(maxi(_stock.fill(sim, _share, sim.visible_range, first), _town if not _on_causeway() else 0), 2, 118)


func _on_causeway() -> bool:
	return _stock._is[graph.edge_of(sim.lane_of(0))] == 1


## One tenth of a second of world time.
func tick() -> void:
	if refused != "":
		return
	var more := Sim.DT * clampf(_behind * 0.01, -0.05, 0.25)       # time lost in slow pictures comes back unseen: sky and weather run a little faster, the cars do not
	_behind -= more
	local += Sim.DT + more
	_pace(Sim.DT)
	if bascule != null:
		bascule.step(Sim.DT, sim)
	rail.step(Sim.DT, local, lap, float(sky.get("hour", 12.0)))
	sim.step()
	if sim.jumped:
		_tunnel()
	var e := graph.edge_of(sim.lane_of(0))
	if e != _edge:
		var c: int = plan.get(Vector2i(_edge, e), -1)
		_new_road = true
		if path.has(e):
			_seen_i = path.find(e)
		_turned = c >= 0 and graph.conn_dir[c] in [1, 2]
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
		_wave()
		_sensor()
		sim.others = mood[1]
		_events()
		if sim.still[0] > report.max_wait:
			report.max_wait = sim.still[0]
		if absf(sim.still[0] - 240.0) < 0.55:
			report.stuck += 1
			sim.needs_route = path.is_empty()                  # on a set drive it waits: there is no other way
	elif sim.tick % 10 == 7:                                   # away from the steps that bring weather, events and new cars
		_conditions()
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
	_path_md5 = String(j.graph.get("md5", ""))
	for k in j.get("signal_offsets", {}):
		graph.tls_offset[int(k)] = float(j.signal_offsets[k])
	plan = {}
	for i in j.edges.size():
		plan[Vector2i(int(j.edges[i]), int(j.edges[(i + 1) % j.edges.size()]))] = int(j.turns[i])
	_stretch = PackedStringArray()
	_stretch_no = PackedInt32Array()
	sim_show = PackedFloat32Array()
	sim_top = PackedFloat32Array()
	sim_room = {}
	sim_brisk = {}
	if j.has("stretches"):
		_stretch.resize(graph.ne)
		_stretch_no.resize(graph.ne)
		sim_show.resize(graph.ne)
		sim_show.fill(1.0)
		sim_top.resize(graph.ne)
		sim_top.fill(15.0)
		var S: Array = j.stretches
		for k in S.size():
			for i in range(int(S[k].first), int(S[k + 1].first) if k + 1 < S.size() else j.edges.size()):
				_stretch[int(j.edges[i])] = S[k].style
				if S[k].style == "city" and graph.names[graph.edge_name[int(j.edges[i])]] == "Pine Tree Drive":      # three lanes between lawns: an avenue
					_stretch[int(j.edges[i])] = "flow"
				_stretch_no[int(j.edges[i])] = k
				var usual: float = graph.edge_speed[int(j.edges[i])]
				sim_show[int(j.edges[i])] = clampf(27.0 / usual, 1.0, 1.5) if S[k].style == "pull" else clampf(19.8 / usual, 1.2, 1.5) if _stretch[int(j.edges[i])] == "flow" else PACE.get(S[k].style, 1.0)      # avenues: 71 km/h, whatever their figure is
				sim_top[int(j.edges[i])] = TOP.get(_stretch[int(j.edges[i])], 0.0)
				if S[k].style == "pull" and usual < 21.0:
					sim_brisk[int(j.edges[i])] = clampf(21.0 / usual, 1.0, 1.35)
				elif _stretch[int(j.edges[i])] == "flow":                         # the avenues move along: nobody crawls ahead of the Porsche at 40 there
					sim_brisk[int(j.edges[i])] = clampf(19.5 / usual, 1.0, 1.46)
		for i in j.edges.size():
			for q in j.lane_room[i].size():
				var k: int = graph.edge_lane0[int(j.edges[i])] + q      # a road the drive takes twice: the shorter of the two, or the lane that is right the second time holds it at the lights for ever the first time (nocturne, lane 1284)
				sim_room[k] = minf(sim_room.get(k, 1e9), float(j.lane_room[i][q]))
	branches = []
	for b in j.get("branches", []):
		var way := PackedInt32Array([int(j.edges[int(b.leaves)])])
		way.append_array(PackedInt32Array(b.edges))
		way.append(int(j.edges[int(b.joins)]))
		for i in b.turns.size():
			plan[Vector2i(way[i], way[i + 1])] = int(b.turns[i])
		branches.append({"name": b.name, "leaves": int(b.leaves), "joins": int(b.joins), "edges": PackedInt32Array(b.edges)})
	_measure(PackedInt32Array(j.edges), j)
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


## Speed as part of the show. Four tempers, by street, hour, traffic, weather and chance, another mix on every lap:
##   gaze  slower than the street allows, looking at the hotels        ease  with the street's own speed (PACE), swelling a little
##   go    out of a green light or a corner, as hard as this lap likes  dash  a burst to 110 .. 150 km/h on the causeways, up to 180 at night, 90 to 115 on the avenues, a little more there when the night is empty
## Everything stays under traffic_sim.gd: whoever drives ahead, lamps, bends and grip are its business; a burst only says what the Porsche would like.
## The hour is felt in the speed. [from, to, tempo 0..1, what the others drive (share of their usual speed), share of the lamps ahead that turn out green]; the first line that fits counts.
## Weekdays 7:30 to 9:30 and 16:30 to 19:00 are the rush: slow, only short sprints. Sunday morning rolls. From half past nine at night the avenues belong to the Porsche.
const TEMPO := {
	"rush": [0.35, 0.85, 0.66], "sunday": [0.45, 0.95, 0.88], "day": [0.85, 1.0, 0.92], "evening": [0.92, 1.05, 0.93], "early": [0.96, 1.12, 0.95], "night": [1.0, 1.18, 0.98]}

static func hour_mood(h: float, weekday: int) -> String:             # weekday 0 = Sunday
	if h >= 21.5 or h < 5.0: return "night"
	if weekday in [1, 2, 3, 4, 5] and (h >= 7.5 and h < 9.5 or h >= 16.5 and h < 19.0): return "rush"
	if weekday == 0 and h < 11.0: return "sunday"
	if h < 7.5: return "early"
	return "evening" if h >= 19.0 else "day"


## The lamps the Porsche comes to next, 280 to 460 m ahead where nobody sees them change: most are set so that it arrives with their green, as on a street with a green wave made for the speed it drives.
## The rest stay as they are, and whoever drives near one is never surprised: then it is left alone. Off: `wave_on`.
var wave_on := true
var _waved := {}                       # lamp -> when it was looked at
const ETA := {"cruise": 10.0, "city": 11.5, "flow": 17.0, "pull": 25.0}      # m/s it covers there, getting away included

func _wave() -> void:
	if not wave_on or path.is_empty() or not _detour.is_empty():
		return
	var d: float = -sim.s_of(0)
	var t := 0.0
	var quick := lerpf(0.88, 1.1, mood[0]) * float(sim.pace)
	for i in range(sim.ridx, sim.route.size() - 1):
		var e: int = sim.route[i]
		var c: int = plan.get(Vector2i(e, sim.route[i + 1]), -1)
		var long: float = graph.edge_len[e]
		if i == sim.ridx:
			long = maxf(long + d, 0.0)
			d = 0.0
		d += long
		t += long / (float(ETA.get(_stretch[e] if e < _stretch.size() else "city", 11.5)) * quick)
		if d > 460.0 or c < 0:
			return
		var k: int = graph.conn_tls[c]
		if k >= 0 and d > 280.0 and sim.now - float(_waved.get(k, -1e18)) > 240.0:
			if not _nobody_at(k) or _on_foot(k):
				continue
			_waved[k] = sim.now
			if seeds.of("wave").randf() > mood[2]:
				continue
			var p0: int = graph.tls_phase0[k]
			var x := 0.0
			for q in graph.tls_phases[k]:
				var long_q: float = graph.phase_dur[p0 + q]
				if graph.tls_states[graph.tls_state0[k] + q * graph.tls_links[k] + graph.conn_link[c]] >= Graph.PERMISSIVE:
					graph.tls_offset[k] = fposmod(x + long_q * 0.35 - sim.now - t, graph.cycle)
					break
				x += long_q
		var tl: float = graph.lane_len[graph.nl + c]
		d += tl
		t += tl / 9.0


## The next lamp notices the Porsche, as lamps with loops in the road do: the cross street gets its yellow a little early, then red, then the Porsche its green. Every colour still comes in its order.
## By night nearly always, in the rush seldom; a cross street keeps at least five seconds.
var _noticed := {}
func _sensor() -> void:
	if not wave_on or path.is_empty():
		return
	var d: float = -maxf(sim.s_of(0), 0.0) if sim.lane_of(0) < graph.nl else graph.lane_len[sim.lane_of(0)] - sim.s_of(0)
	var from := -1.0
	var late := 0.0
	var asked := {}
	for m in range(sim.ridx, sim.route.size() - 1):          # along its whole way, not only the piece it has already chosen: a queue at the lamp after the next one holds it as well
		var c: int = plan.get(Vector2i(sim.route[m], sim.route[m + 1]), -1)
		if c < 0:
			return
		d += graph.edge_len[sim.route[m]] + (graph.lane_len[graph.nl + int(plan.get(Vector2i(sim.route[m - 1], sim.route[m]), 0))] if m > sim.ridx else 0.0)
		if d > 260.0:
			return
		if graph.conn_tls[c] < 0 or asked.has(graph.conn_tls[c]):      # one lamp twice on its way: the nearer turn counts, or the two would pull it both ways
			continue
		asked[graph.conn_tls[c]] = true
		if from < 0.0:
			from = d
			_ask(c, d, d / maxf(sim.v[0], 7.0), sim.v[0] > 2.0)
			late = graph.until_green(c, sim.now) if graph.signal_of(c, sim.now) == Graph.RED else 0.0
			late = maxf(late, d / maxf(sim.v[0], 9.0))
		else:                                                  # the lamps behind the next one reckon with the time it stands there: so a whole street opens before it
			_ask(c, d, late + 1.5 + (d - from) / 11.0, true)


var _held := {}                        # lamp -> [when its green was last made longer, by how much]

## One lamp, `d` metres ahead, for turn c.
func _ask(c: int, d: float, eta: float, comes: bool) -> void:
	var k: int = graph.conn_tls[c]
	if d < 0.0:
		return
	if graph.signal_of(c, sim.now) != Graph.RED:              # green, but not for long enough: it stays green until the Porsche is through, 30 s at the most
		var left := graph.until_red(c, sim.now)
		if left > 5.0 and left < eta + 6.0 and eta < 26.0 and comes and graph.signal_of(c, sim.now - 2.0) >= Graph.PERMISSIVE:      # not in its first two seconds: a second back it would have been red again, and cars were seen on red
			if sim.now - float(_noticed.get(k, [-1e18])[0]) > 100.0:
				_noticed[k] = [sim.now, seeds.of("wave").randf() < mood[2]]
			if _noticed[k][1] and float(_held.get(k, [0.0, 0.0])[1]) < 30.0 or sim.now - float(_held.get(k, [-1e18, 0.0])[0]) > 100.0 and _noticed[k][1]:
				var was: Array = _held.get(k, [-1e18, 0.0])
				_held[k] = [sim.now, 1.0 + (float(was[1]) if sim.now - float(was[0]) < 100.0 else 0.0)]
				graph.tls_offset[k] = fposmod(graph.tls_offset[k] - 1.0, graph.cycle)
		return
	if eta > 16.0:
		return
	if sim.now - float(_noticed.get(k, [-1e18])[0]) > 100.0:
		_noticed[k] = [sim.now, seeds.of("wave").randf() < mood[2]]
	if not _noticed[k][1] and sim.still[0] < 30.0:            # not at once; when it has stood there for half a minute after all
		return
	var p0: int = graph.tls_phase0[k]
	var n: int = graph.tls_phases[k]
	var w: int = graph.tls_links[k]
	var x := fposmod(sim.now + graph.tls_offset[k], graph.cycle)
	var i := 0
	while i < n - 1 and x >= graph.phase_dur[p0 + i]:
		x -= graph.phase_dur[p0 + i]
		i += 1
	var green := func(q: int, link: int) -> bool: return graph.tls_states[graph.tls_state0[k] + q % n * w + link] >= Graph.PERMISSIVE
	var rest: float = graph.phase_dur[p0 + i] - x
	var on := range(w).any(func(u: int) -> bool: return green.call(i, u))
	if on and x < 5.0:
		return
	var skip := 0.0
	var others_first := false                              # somebody stands at a street that comes first: its turn is not taken away, only kept short
	var q := i + 1
	while q < i + n and not green.call(q, graph.conn_link[c]):
		for u in w:
			others_first = others_first or green.call(q, u) and _waits_at(k, u)
		skip += graph.phase_dur[p0 + q % n]
		q += 1
	if on and (not others_first or x >= 7.0) and not _on_foot(k, rest):      # people crossing count on the red they were given
		graph.tls_offset[k] = fposmod(graph.tls_offset[k] + maxf(rest - 0.05, 0.0), graph.cycle)
	elif not on and not others_first and not range(w).any(func(u: int) -> bool: return graph.tls_states[graph.tls_state0[k] + i * w + u] == Graph.YELLOW) and rest < 1.2 and skip > 0.0 and not _on_foot(k, rest + skip):
		graph.tls_offset[k] = fposmod(graph.tls_offset[k] + rest + skip, graph.cycle)      # all red: over the turns of the streets where nobody is
	return


## Would somebody who is crossing on the red he was given meet a green if this lamp went on by `skip` seconds? (skip below zero: is there anybody at all)
func _on_foot(k: int, skip := -1.0) -> bool:
	_nobody_at(k)
	var j := {}
	for l in _at_lamp[k]:
		j[graph.edge_j[graph.lane_edge[l]]] = true
	for q: int in sim.ped:
		var e := q / 2
		if not j.has(graph.edge_j[e]):
			continue
		if skip < 0.0:
			return true
		var rest: float = sim.ped[q].t1 - sim.now
		for l in range(graph.edge_lane0[e], graph.edge_lane0[e] + graph.edge_lanes[e]):
			for c in range(graph.lane_conn0[l], graph.lane_conn0[l + 1]):
				if graph.conn_tls[c] == k and graph.until_green(c, sim.now + skip) < rest and graph.until_green(c, sim.now) > 0.0:
					return true
	return false


func _waits_at(k: int, link: int) -> bool:
	_nobody_at(k)
	for i in range(1, Sim.CAP):
		if sim.on[i] == 1:
			var l: int = sim.lane_of(i)
			if _at_lamp[k].has(l) and graph.lane_len[l] - sim.s_of(i) < 60.0:
				for c in range(graph.lane_conn0[l], graph.lane_conn0[l + 1]):
					if graph.conn_tls[c] == k and graph.conn_link[c] == link: return true
	return false


func _nobody_at(k: int) -> bool:
	if _at_lamp.is_empty():
		for c in graph.conn_tls.size():
			if graph.conn_tls[c] >= 0:
				_at_lamp.get_or_add(graph.conn_tls[c], {})[graph.conn_from[c]] = true
	for i in range(1, Sim.CAP):
		if sim.on[i] == 1 and sim.v[i] > 1.0:
			var l: int = sim.lane_of(i)
			if l >= graph.nl and graph.conn_tls[l - graph.nl] == k or _at_lamp[k].has(l) and graph.lane_len[l] - sim.s_of(i) < 80.0:
				return false
	return true
var _at_lamp := {}
var mood: Array = TEMPO.day


const LAUNCH := {"pull": 1.0, "flow": 0.95, "city": 0.5, "cruise": 0.12}      # how often a green light or a corner is left with spirit
var _was_red := false

func _pace(dt: float) -> void:
	if _stretch.is_empty():
		return
	var style := stretch_style()
	var v: float = sim.v[0]
	var gap: float = sim.lead0.x
	var dry: bool = weather.wet < 0.25 and weather.snow_road < 0.05 and weather.visibility > 800.0
	var r := seeds.of("route")
	var pulls := _own("pulls") * clampf(speed_choice, 0.4, 1.25)
	mood = TEMPO[hour_mood(sky.hour, posmod(floori(local / 86400.0) + 4, 7))] if place == "miami" else TEMPO.day
	var fast: float = mood[0]
	var night: bool = fast >= 1.0
	pulls *= lerpf(0.55, 1.35, fast)
	var usual: float = graph.edge_speed[maxi(_edge, 0)]
	_act_t -= dt
	if v < 0.5:
		_was_red = true
	var corner: bool = _new_road and _turned
	_new_road = false
	if (_was_red and v > 0.5 or corner and v < 12.0) and _act != "dash":        # green, or the wheel straightens
		_was_red = false
		if gap > 14.0 and r.randf() < LAUNCH.get(style, 0.4) * lerpf(0.6, 1.2, clampf(pulls, 0.0, 1.0)):
			_act = "go"
			_act_t = r.randf_range(4.0, 7.5)
			_hard = clampf(r.randf_range(0.45, 1.1) * lerpf(0.7, 1.1, clampf(pulls, 0.0, 1.0)), 0.3, 1.0) * (1.0 if dry else 0.35)
			_dash = usual * PACE.get(style, 1.0) * r.randf_range(1.08, 1.3)
	elif _act_t <= 0.0:
		var clear := gap > (30.0 if fast > 0.6 else 45.0) and dry
		var x := r.randf()
		if style == "pull" and _act != "dash" and clear and x < (1.0 if fast > 0.6 else 0.6 + 0.4 * pulls):
			_act = "dash"
			_act_t = r.randf_range(16.0, 36.0) * lerpf(0.45, 1.25, fast)
			_hard = r.randf_range(0.7, 1.0)
			_dash = (r.randf_range(37.0, 50.0) if night else lerpf(31.0, 41.7, pow(r.randf(), 0.7)) * lerpf(0.80, 1.0, minf(fast / 0.85, 1.0)))
		elif style == "flow" and _act != "dash" and clear and x < (1.0 if night else 0.75 * pulls + 0.15 if fast > 0.6 else 0.45 * pulls + 0.15):
			_act = "dash"
			_act_t = r.randf_range(10.0, 20.0) * lerpf(0.5, 1.3, fast)
			_hard = r.randf_range(0.5, 1.0)
			_dash = r.randf_range(29.5, 34.0) if night else r.randf_range(25.5, 32.0) if fast > 0.6 else r.randf_range(20.0, 25.0)
		elif style == "city" and _act != "dash" and clear and x < 0.3 * pulls:
			_act = "dash"
			_act_t = r.randf_range(5.0, 9.0)
			_hard = r.randf_range(0.4, 0.8)
			_dash = r.randf_range(17.5, 21.0)
		elif style == "cruise" and _act != "gaze" and x < 0.45:
			_act = "gaze"
			_act_t = r.randf_range(8.0, 20.0)
		else:
			_act = "ease"
			_act_t = r.randf_range(1.5, 3.5) if style in ["pull", "flow"] and night and dry else r.randf_range(2.5, 6.0) if style in ["pull", "flow"] and fast > 0.6 and dry else r.randf_range(4.0, 10.0) if style in ["pull", "flow"] else r.randf_range(6.0, 15.0)
	elif _act in ["dash", "go"] and style == "cruise" and v > usual * 1.15:
		_act = "ease"
	var on: bool = _act in ["dash", "go"]
	var aim := 1.0
	if _act == "gaze":
		aim = 0.72
	elif not on:
		aim = 1.0 + 0.13 * sin(local * 0.071) * sin(local * 0.0213 + 1.0) + (lerpf(-0.10, 0.18, fast) if style in ["pull", "flow"] else lerpf(-0.06, 0.08, fast) if style == "city" else 0.0)
	aim *= lerpf(1.0, speed_choice, 0.5) * (story.stretch(_stretch_no[_edge]) if story_on and _edge >= 0 else 1.0)
	sim.swing = lerpf(sim.swing, aim, 1.0 - exp(-dt / 3.0))
	sim.dash = _dash * lerpf(1.0, minf(speed_choice, 1.0), 0.6) if on else 0.0
	sim.thin = 0.75 if dry and fast > 0.6 and style in ["pull", "flow"] else 0.0
	sim.push = move_toward(sim.push, _hard * clampf(speed_choice, 0.0, 1.0) if on else 0.0, dt * (4.0 if on else 1.2))
	sim.verve = move_toward(sim.verve, clampf((0.85 if on else {"pull": 0.45, "flow": 0.5, "city": 0.4}.get(style, 0.05)) * speed_choice, 0.0, 1.0) * (1.0 if dry else 0.4), dt * 0.5)
var _hard := 0.0
var _dash := 0.0
var _new_road := false
var _turned := false


func _own(k: String) -> float: return story.now(k) if story_on else 1.0


## A lap has a side of the road it likes. The wish is handed to the simulation as one of its own lane changes, with every check it makes for those.
func _lane_habit(dt: float) -> void:
	_lane_t -= dt
	var want := int(story.plan.get("lane", 0)) if story_on else 0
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


## The app was closed for a moment: the same sky, not another one of the same name. weather.gd keeps its state, the wet road and the month's mood; this is the rest.
const SKY := ["held", "hold_min", "burst", "cloud", "rain", "snowfall", "visibility", "wind", "gust", "temp", "lightning_in", "strikes", "_rate", "_w_aim", "_c_aim", "_vis_aim"]
const SKY_KEEPS := 1800.0        # seconds; after that the sky may look different when it comes back

func _same_sky(was: Dictionary) -> void:
	var gone: float = local - float(was.get("t", 0.0))
	if not was.has("sky") or gone < -2.0 or gone > SKY_KEEPS:
		return
	for k in SKY:
		if was.sky.has(k):
			weather.set(k, bool(was.sky[k]) if k == "burst" else int(was.sky[k]) if k == "strikes" else float(was.sky[k]))
	weather.aim = int(was.sky.get("aim", weather.state))
	while gone >= 5.0:                                         # and it went on meanwhile
		weather.step(5.0, local - gone)
		gone -= 5.0


func _weather_now() -> Dictionary:
	var d := weather.save(local)
	d["sky"] = {"aim": weather.aim}
	for k in SKY:
		d.sky[k] = weather.get(k)
	return d


## Which branches the next lap takes: two or more, never the same choice as in the last laps.
func _new_lap() -> void:
	lap += 1
	story.next()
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


## Off the set drive, on a road that the city was not finished for? Or stuck for good.
func astray() -> bool:
	if path.is_empty() or leaving or _edge < 0:
		return false
	return not on_drive(_edge) or sim.must_change and sim.still[0] > 50.0 and graph.lane_len[sim.lane_of(0)] - sim.s_of(0) < 13.0 or sim.still[0] > 150.0      # or at a line in a lane its way does not leave from, and no room left to change


## Puts the car on the drive again, on the next road long enough to begin on. Whoever calls this hides the picture meanwhile (core/back_on_way.gd).
func back_on_drive() -> void:
	var i := (_seen_i + 1) % path.size()
	while graph.edge_len[path[i]] < 40.0:
		i = (i + 1) % path.size()
	var st := state()
	st.edge = path[i]
	st.path_i = i
	st.s = 9.0
	resume(JSON.parse_string(JSON.stringify(st, "", true, true)))
var _seen_i := 0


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


## How the drawn road lies under the driven line (paths/<place>.tilt.json, made by Runtime/director/tests/wheels_on_road.py for exactly this drive): without it the Porsche stood level on a road that
## falls to the side, and one tyre was up to 14 cm in the asphalt.
var _lie := []

func _load_lie(p: String) -> void:
	_lie = []
	var f: String = get_script().resource_path.get_base_dir() + "/paths/" + p + ".tilt.json"
	if path.is_empty() or not FileAccess.file_exists(f):
		return
	var j = JSON.parse_string(FileAccess.get_file_as_string(f))
	if j is Dictionary and String(j.path_md5) == _path_md5:
		_lie = [float(j.step), PackedFloat32Array(j.up_mm), PackedFloat32Array(j.lean_mm_per_m)]
		car.lie = _lies


func _lies(o: float) -> Vector2:
	var m := along(o)
	if m < 0.0 or _lie.is_empty():
		return Vector2.ZERO
	var x: float = m / _lie[0]
	var n: int = _lie[1].size()
	var i := posmod(int(x), n)
	var k := (i + 1) % n
	var u := x - floorf(x)
	return Vector2(lerpf(_lie[1][i], _lie[1][k], u), lerpf(_lie[2][i], _lie[2][k], u)) * 0.001


## Metres along the drive of the place that the Porsche's odometer had at `o` (turns belong to the road they lead away from); -1 off the drive.
func along(o: float) -> float:
	var k: int = sim.start[0].size() - 1
	while k > 0 and sim.start[0][k] > o:
		k -= 1
	var l: int = sim.path[0][k]
	var i := path.find(graph.edge_of(l))
	if i < 0 or i >= _from_m.size():
		return -1.0
	var m: float = _from_m[i] + o - sim.start[0][k] - (graph.lane_len[l] if l >= graph.nl else 0.0)
	return m if m >= 0.0 else m + _from_m[_from_m.size() - 1]
var _path_md5 := ""


## Metres along the set drive, roads and turns, pulled to the figures of the drive's own street list (the same ruler as core/set_path.gd); -1 off it.
func _km() -> float:
	var i := path.find(graph.edge_of(sim.lane_of(0))) if not path.is_empty() else -1
	return float(_from_m[i]) + float(sim.s_of(0)) if i >= 0 and i < _from_m.size() else -1.0
var _from_m := PackedFloat64Array()


func _measure(ring: PackedInt32Array, j: Dictionary) -> void:
	var mine := PackedFloat64Array()
	var at := 0.0
	for i in ring.size():
		mine.append(at)
		var l: int = graph.edge_lane0[ring[i]] + graph.edge_lanes[ring[i]] / 2
		var t: int = plan.get(Vector2i(ring[i], ring[(i + 1) % ring.size()]), -1)
		at += graph.lane_len[l] + (graph.lane_len[graph.nl + t] if t >= 0 else 0.0)
	mine.append(at)
	_from_m = mine.duplicate()
	var list: Array = j.get("stretches", [])
	for k in list.size():
		var a := int(list[k].first)
		var b := int(list[k + 1].first) if k + 1 < list.size() else ring.size()
		for i in range(a, b):
			_from_m[i] = float(list[k].from_m) + (mine[i] - mine[a]) * (float(list[k].to_m) - float(list[k].from_m)) / maxf(mine[b] - mine[a], 1.0)


func _events() -> void:
	var e := graph.edge_of(sim.lane_of(0))
	var f := graph.edge_flags[e]
	var d := Time.get_date_dict_from_unix_time(int(local))
	var road := []
	for k in graph.meta.flags:
		if f & int(graph.meta.flags[k]):
			road.append(k)
	var x = events.step({"place": place, "now": local, "hour": sky.hour, "month": d.month, "date": "%02d-%02d" % [d.month, d.day], "weather": Weather.STATES[weather.state], "wind": weather.wind, "wet": weather.wet, "rain": weather.rain, "cloud": weather.cloud,
		"sun": rad_to_deg(sky.sun.elevation), "lanes": graph.edge_lanes[e], "road": road, "urban": graph.urban, "tunnel": f & Graph.TUNNEL > 0, "left": INF if fixed_place != "" and host.is_empty() else _left(), "km": _km(), "loop": _from_m[_from_m.size() - 1] if _from_m.size() > 1 else 0.0})
	if x != null:
		news.append({"what": "event", "event": x})


## The Mac slept, or its clock was changed.
func resync(local_time: float) -> void:
	var gap := local_time - local
	if refused == "":
		_remember()                                         # with the time of the falling asleep
	local = local_time
	_behind = 0.0
	if _first() != place or gap < -5.0 or gap > 1800.0:
		_enter(_first(), "wake")
	else:
		sim.now = local
		rail.rest()
		sim._drop_all(0)
		sim.clear_others()
		fade = gap > 120.0
	news.append({"what": "wake", "gap": gap})


## The Mac's clock, once per picture, with the time that picture took. Only a real jump (sleep, a clock that was set) cuts to the present, and that empties the road.
## A picture that takes longer than 0.1 s loses the rest (core/pace.gd): fifty of those, and all cars within sight were gone from one picture to the next. That is caught up now.
func follow(t: float, delta: float) -> void:
	var jump := t - _clock - delta if _clock > 0.0 else t - local
	_clock = t
	if absf(jump) > 5.0:
		resync(t)
	elif absf(t - local) > 180.0:                               # far too slow for that: sky and weather hop, the cars stay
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
	if solid_world and solids != null:
		solid_tiles.step(solids, Vector2(me.pose.origin.x, me.pose.origin.z), SOLID_US)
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
		elif solids_on:
			solids.leave(i)
		out.append({"id": i, "born": sim.born[i], "kind": sim.kind[i], "seed": sim.seed_of[i], "pose": pose, "speed": spd, "crumple": dent, "brake": sim.a[i] < -0.5 or spd < 0.05, "indicator": _npc_blink(i), "lights": night})
	if solids_on:
		var crash := false
		for e in events.active:
			if "crash" in e.tags:
				crash = true
				break
		if crash:
			if sim.guests.is_empty():
				solids.forget_guests()
			for q in sim.guests:
				solids.present_guest(q, delta)          # stored for cast; the clip still plays, and sim.guests is left as the cast wrote it
	me["lights"] = night
	me["wipers"] = clampf(weather.rain / 8.0, 0.25, 1.0) if weather.rain > 0.15 or weather.snowfall > 0.2 else 0.0
	var f := graph.edge_flags[graph.edge_of(sim.lane_of(0))]
	var r := {"time": local, "place": place, "car": me, "traffic": out, "people": _people_now(), "weather": weather.out(), "sky": sky, "events": events.active, "news": news, "fade": fade,
		"tunnel": f & Graph.TUNNEL > 0, "portal": f & (Graph.PORTAL_IN | Graph.PORTAL_OUT) > 0, "ambient": ambient.at_time(local, Vector2(me.pose.origin.x, me.pose.origin.z), 6000.0, sky.hour, weather.wind, weather.visibility)}
	if bascule != null:
		r.ambient.append_array(bascule.boats())
	r.ambient.append_array(rail.shown_train(u))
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
			out.append({"id": q.seed, "at": Vector3(p.x, q.y, p.y), "dir": (b - a).normalized(), "count": q.n, "seed": q.seed, "walking": true, "far": a.distance_to(b) * (1.0 - u)})
	for x in sim.xwait:
		var h: Dictionary = sim.xwait[x]
		if h.skip or sim.now < h.t0:
			continue
		var l := graph.xing_lane[graph.xing0[x]]
		var t := graph.dir(l, graph.xing_s[graph.xing0[x]])
		var n := graph.xing0[x + 1] - graph.xing0[x]
		var u := clampf((sim.now - h.go) / (h.dur - 1.0), 0.0, 1.0) if h.go > 0.0 else 0.0
		var c := Vector2(graph.xing_x[x], graph.xing_z[x]) + Vector2(-t.y, t.x) * (n * 1.65 + 1.6) * (1.0 - 2.0 * u)
		out.append({"id": h.get("seed", x), "at": Vector3(c.x, graph.xing_y[x], c.y), "dir": Vector2(t.y, -t.x), "count": h.get("n", 1), "seed": h.get("seed", x), "walking": h.go > 0.0 and u < 1.0, "far": (n * 3.3 + 3.2) * (1.0 - u)})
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
	# After the piece the car has already chosen: road and turn in alternation, none left out (a gap made lamps, sun shade and tiles look at the wrong place).
	var end: float = sim.start[0][last] - o + graph.lane_len[p[last]]
	var way := PackedInt32Array()
	if p[last] >= graph.nl: way.append(graph.conn_to[p[last] - graph.nl])
	var e := graph.edge_of(p[last])
	var on_route := false
	for i in range(sim.ridx, sim.route.size()):
		if on_route:
			var t: int = plan.get(Vector2i(e, sim.route[i]), -1)
			if t >= 0: way.append(graph.nl + t)
			e = sim.route[i]
			way.append(graph.conn_to[t] if t >= 0 else graph.edge_lane0[e] + graph.edge_lanes[e] / 2)
		elif sim.route[i] == e:
			on_route = true
	for l in way:
		if d > metres: break
		while d <= metres and d < end + graph.lane_len[l]:
			var q := graph.pos(l, maxf(d - end, 0.0))
			out.append_array([q.x, q.y, q.z])
			d += step
		end += graph.lane_len[l]
	return out


# ------------------------------------------------------------------ memory
func _remember() -> void:
	places[place] = {"edges": graph.ne, "planner": planner.save(), "weather": _weather_now(), "slow": _slow, "lap": lap, "laps": lap_past, "story": story.save(), "path_i": path.find(_edge) if path.has(_edge) else path_i}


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
