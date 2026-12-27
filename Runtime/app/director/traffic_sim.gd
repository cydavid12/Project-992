extends RefCounted
## All road vehicles of one place at 10 Hz. Slot 0 is the Porsche; the others are independent drivers with their own destination.
## Nobody enters a junction without holding a reservation for the turn: free of crossing vehicles, right of way respected, and room to leave.
const Graph := preload("road_graph.gd")
const Seeds := preload("seeds.gd")
const Rare := preload("rare.gd")
const DT := 0.1
const CAP := 128
const GUESTS := 16                       # places for vehicles and obstacles that others draw (slots CAP and up)
const KINDS := {   # length, width, acceleration
	"compact": [4.0, 1.75, 1.5], "hatch": [4.3, 1.8, 1.5], "sedan": [4.8, 1.85, 1.5], "estate": [4.8, 1.85, 1.4], "suv": [4.7, 1.9, 1.4], "suv_large": [5.1, 2.0, 1.4], "kei": [3.4, 1.48, 1.3], "kei_van": [3.4, 1.48, 1.2],
	"taxi_yellow": [4.9, 1.85, 1.6], "taxi_suv": [4.8, 1.9, 1.6], "taxi_black": [4.5, 1.8, 1.4], "taxi_cream": [4.8, 1.85, 1.5], "van": [5.3, 2.0, 1.2], "delivery_van": [6.6, 2.2, 1.1], "box_truck": [8.0, 2.4, 0.9],
	"city_bus": [12.0, 2.55, 0.9], "coach": [12.0, 2.55, 0.8], "scooter": [1.9, 0.75, 1.8], "motorcycle": [2.2, 0.8, 2.2], "exotic_mid": [4.6, 2.0, 2.5], "exotic_gt": [4.8, 2.0, 2.5],
	"exotic_open": [5.45, 2.0, 1.8], "classic": [5.65, 2.0, 1.2], "offroad": [5.4, 2.15, 1.3], "limo": [8.0, 1.95, 1.0]}      # the rare six: numbers of rare.gd
const REGION := {
	"miami": {"sedan": 20, "suv": 26, "suv_large": 14, "compact": 7, "hatch": 5, "van": 6, "delivery_van": 5, "box_truck": 3, "city_bus": 3, "motorcycle": 3, "scooter": 3, "exotic_mid": 0.72, "exotic_gt": 0.72, "exotic_open": 0.66, "classic": 0.46, "offroad": 0.52, "limo": 0.2},      # rare ones together 1 in 30, see rare.gd
	"new-york": {"taxi_yellow": 14, "taxi_suv": 12, "sedan": 18, "suv": 22, "suv_large": 9, "compact": 3, "van": 6, "delivery_van": 7, "box_truck": 5, "city_bus": 4, "motorcycle": 1, "scooter": 2, "exotic_mid": 0.5},
	"tokyo": {"kei": 18, "kei_van": 12, "taxi_black": 16, "compact": 16, "sedan": 10, "van": 9, "delivery_van": 7, "box_truck": 5, "city_bus": 3, "scooter": 5, "motorcycle": 2, "exotic_mid": 0.5},
	"dubai": {"suv_large": 26, "suv": 20, "sedan": 24, "taxi_cream": 10, "van": 5, "delivery_van": 4, "box_truck": 3, "city_bus": 3, "exotic_mid": 3, "exotic_gt": 3},
	"amalfi": {"compact": 34, "hatch": 22, "scooter": 22, "motorcycle": 6, "van": 6, "suv": 6, "coach": 3, "exotic_gt": 1},
	"norway": {"estate": 26, "suv": 28, "hatch": 16, "van": 10, "sedan": 10, "box_truck": 5, "coach": 4, "exotic_mid": 1, "exotic_gt": 1}, "iceland": {"suv_large": 32, "suv": 28, "hatch": 14, "van": 12, "coach": 6, "box_truck": 6, "exotic_mid": 1, "exotic_gt": 1},
	"swiss-alps": {"estate": 24, "suv": 22, "hatch": 22, "sedan": 12, "coach": 7, "van": 7, "motorcycle": 4, "exotic_mid": 2, "exotic_gt": 2}}
const EGO_LEN := 4.57
const PULL := 9.0               # metres driven while moving to or from the kerb
const KERB := 1.12              # a parked car's middle is half a lane width and this from the middle of the outer lane (rt/streets bays)
const VIEW := 4.2               # metres more that whoever follows the Porsche leaves: there the camera stands (chase_camera.gd: 7.2 m behind its middle)
const EYE := 5.8                # and nearer than this to its tail nobody moves up

var g: Graph
var rng: RandomNumberGenerator
var rng_ped: RandomNumberGenerator
var now := 0.0
var tick := 0
# state per slot
var on := PackedByteArray()
var kind: Array = []
var ln := PackedFloat32Array()
var wd := PackedFloat32Array()
var amax := PackedFloat32Array()
var fast := PackedFloat32Array()         # share of the limit this driver likes
var odo := PackedFloat64Array()
var odo0 := PackedFloat64Array()         # one tick earlier, for interpolation
var v := PackedFloat32Array()
var v0 := PackedFloat32Array()
var a := PackedFloat32Array()
var a0 := PackedFloat32Array()
var path: Array = []                     # lanes and turns, in order
var start: Array = []                    # odometer at the start of each
var pi := PackedInt32Array()             # element the nose is on
var lat0 := PackedFloat32Array()         # sideways offset at the start of a lane change, + right
var latq0 := PackedFloat32Array()
var drawn_at := -1.0                     # while a picture is drawn: how far between two ticks. Without it every lane change went sideways in ten steps a second of up to 13 cm
var nose_at := -1.0                      # the odometer of the nose it is drawn with; below zero: where it is
const SLOW := 4.0                        # below this speed a lane change takes its metres, not its seconds
const SLOW_EGO := 6.5
var latq := PackedFloat32Array()         # its progress 0..1
var latT := PackedFloat32Array()
var latv := PackedFloat32Array()         # the speed its way across is drawn for; it follows slowly, or a car stopped dead would be shifted 0.3 m
var lc_from := PackedFloat64Array()      # odometer where the lane it moves on to begins: what lies behind belongs to the old way. A change that lasted into the next turn hopped sideways there
var lc_old := PackedInt32Array()         # lane being left
var lc_dir := PackedInt32Array()         # wanted direction (+1 towards the middle), for the indicator
var lc_wait := PackedFloat32Array()
var held: Array = []                     # turns reserved
var wait := PackedFloat32Array()
var still := PackedFloat32Array()
var goal := PackedInt32Array()           # row in the travel time table
var seed_of := PackedInt32Array()
var born := PackedFloat64Array()
var park := PackedFloat32Array()         # > 0: pulls in at the kerb with its nose here
var leave := PackedFloat32Array()        # > 0: pulls out from the kerb, nose started here
var beside := PackedFloat32Array()       # how far from its lane that space is
var bays := {}                           # road -> [metres along, metres beside, ..]: the painted bays of a built city; empty = the rule in spaces()
var parked_at := PackedInt32Array()      # the parking space concerned (edge * 256 + number)
var kerb := {}                           # spaces that differ from their usual state: key -> [taken, kind, seed, time]
var hour := 12.0
var lead0 := Vector2.ZERO                # gap and speed of what it follows
var wall0 := 1e9                         # line the Porsche is braking for
var fill := 0.7                          # share of kerb spaces taken
var far := PackedByteArray()             # decides only every third tick

var occ := {}
var near_turn := {}
var resv := {}
var claims := {}                         # turn -> [vehicle, time]: has waited so long that the others let it in
var ped := {}                            # crossing key -> {t0, t1, ...}
var legs := {}
var xwait := {}
# what the Porsche follows
var route := PackedInt32Array()
var ridx := 0
var needs_route := false
var plan := {}
var strict := false                      # the Porsche keeps to its route: it waits for a gap rather than take another turn
var jumped := false
var mu := 1.0
var pace := 1.0
var target := 40
var visible_range := 700.0
var ped_rate := 1.0
var bascule = null                       # bascule.gd: bridges that open, or null
var rail = null                          # rail.gd: level crossings, or null
var hidden_fill := false                 # inside the dark part of a tunnel everything outside may be set up
var _near := PackedInt32Array()
var _near_w := PackedFloat32Array()
var _near_at := Vector2(1e9, 1e9)
var perf := PackedInt64Array([0, 0, 0, 0, 0])   # microseconds: tables, people, drive, move, populate
var seen_as := []                        # gap, speed ahead, line, wanted speed, for the tests
var red_log := []                        # those seen on red, for the tests
var why := []                            # last reason a turn was refused, for the tests
var stat := {"spawn": 0, "despawn": 0, "red_npc": 0, "red_ego": 0, "hard_ego": 0, "hard_npc": 0, "towed": 0, "missed": 0, "lane_changes": 0, "parked": 0, "left_parking": 0, "ped_groups": 0, "ped_hit": 0, "ego_stuck": 0, "overlap": 0, "ego_wait_max": 0.0, "goals": 0, "gave_way": 0, "held_at_line_ego": 0, "held_at_line_npc": 0}


func _init(graph: Graph, r: RandomNumberGenerator, rp: RandomNumberGenerator) -> void:
	g = graph
	rng = r
	rng_ped = rp
	for x in [on, ln, wd, amax, fast, odo, odo0, v, v0, a, a0, pi, lat0, latq, latq0, latT, latv, lc_from, lc_old, lc_dir, lc_wait, wait, still, goal, seed_of, born, park, leave, beside, parked_at, far]:
		x.resize(CAP + GUESTS)
	for i in CAP:
		kind.append("")
		path.append(PackedInt32Array())
		start.append(PackedFloat64Array())
		held.append([])
		why.append("")
		seen_as.append(Vector4())


func place(i: int, k: String, lane: int, s: float, speed: float) -> void:
	on[i] = 1
	kind[i] = k
	if i == 0:
		ln[0] = EGO_LEN
		wd[0] = 1.90
		amax[0] = 2.2
		fast[0] = 1.0
	else:
		ln[i] = KINDS[k][0]
		wd[i] = KINDS[k][1]
		amax[i] = KINDS[k][2]
		fast[i] = clampf(rng.randfn(1.0, 0.1), 0.78, 1.25)
	odo[i] = s
	odo0[i] = s
	v[i] = speed
	v0[i] = speed
	a[i] = 0.0
	a0[i] = 0.0
	path[i] = PackedInt32Array([lane])
	start[i] = PackedFloat64Array([0.0])
	pi[i] = 0
	lat0[i] = 0.0
	latq[i] = 1.0
	latq0[i] = 1.0
	latT[i] = 4.0
	latv[i] = maxf(speed, 6.5)
	lc_old[i] = -1
	lc_dir[i] = 0
	lc_wait[i] = 0.0
	held[i] = []
	wait[i] = 0.0
	still[i] = 0.0
	goal[i] = rng.randi() % g.flow_goal.size() if i > 0 else 0
	seed_of[i] = rng.randi() & 0x7fffffff if i > 0 else 992
	born[i] = now
	far[i] = 0
	park[i] = -1.0
	leave[i] = -1.0


func remove(i: int) -> void:
	_drop_all(i)
	over.erase(i)
	pause.erase(i)
	on[i] = 0
	path[i] = PackedInt32Array()
	stat.despawn += 1


func lane_of(i: int) -> int:
	return path[i][pi[i]]


func s_of(i: int) -> float:
	return odo[i] - start[i][pi[i]]


# ------------------------------------------------------------------ choosing the way
func _next_edge(i: int, e: int) -> int:
	if i == 0:
		for k in range(ridx, mini(route.size() - 1, ridx + 60)):
			if route[k] == e:
				return route[k + 1]
		return -1
	var row := goal[i] * g.ne
	var b := -1
	var bt := 1e18
	for k in range(g.eadj0[e], g.eadj0[e + 1]):
		var q := g.flow_time[row + g.eadj[k]] + g.edge_len[g.eadj[k]] / g.edge_speed[g.eadj[k]] + (120.0 if ln[i] > 6.0 and g.edge_len[e] > 45.0 and g.eadj_turn[k] in [1, 2] else 0.0)   # long vehicles keep straight on
		if q < bt:
			bt = q
			b = g.eadj[k]
	return b


## Lanes to cross (signed, + towards the middle) before a legal turn from edge e to n is possible; 99 = no such lane.
func _shift(lane: int, n: int) -> int:
	var e := g.lane_edge[lane]
	var l0 := g.edge_lane0[e]
	var best := 99
	for l in range(l0, l0 + g.edge_lanes[e]):
		for c in range(g.lane_conn0[l], g.lane_conn0[l + 1]):
			if g.lane_edge[g.conn_to[c]] == n and absi(l - lane) < absi(best):
				best = l - lane
	return best


## How badly the way goes on from this lane: turns that will be missed within the next few roads.
func _outlook(i: int, lane: int, depth: int) -> float:
	var e := g.lane_edge[lane]
	var n := _next_edge(i, e)
	if n < 0:
		return 0.0
	var best := 9.0
	for c in range(g.lane_conn0[lane], g.lane_conn0[lane + 1]):
		var to := g.conn_to[c]
		if g.lane_edge[to] == n:
			best = minf(best, 0.0 if depth == 0 or g.edge_len[n] > 160.0 else _outlook(i, to, depth - 1))
			if best == 0.0:
				return 0.0
	if best < 9.0:
		return best
	var sh := absi(_shift(lane, n))
	return clampf((14.0 + sh * 34.0) / maxf(g.lane_len[lane], 1.0), 0.1, 1.0)


func _choose_turn(i: int, lane: int, n: int) -> int:
	if i == 0 and strict:
		var t: int = plan.get(Vector2i(g.lane_edge[lane], n), -1)
		if t >= 0 and g.conn_from[t] == lane:
			return t
	var b := -1
	var bs := 1e9
	if i == 0 and strict:                                    # overtaking: the lane that can be kept longest
		for c in range(g.lane_conn0[lane], g.lane_conn0[lane + 1]):
			if g.lane_edge[g.conn_to[c]] == n and -room.get(g.conn_to[c], 0.0) < bs:
				bs = -room.get(g.conn_to[c], 0.0)
				b = c
		return b
	for c in range(g.lane_conn0[lane], g.lane_conn0[lane + 1]):
		var to := g.conn_to[c]
		if g.lane_edge[to] != n:
			continue
		var q := _outlook(i, to, 4)
		if q < bs:
			bs = q
			b = c
	return b


## Lanes to cross for the best way on, looking a few roads ahead.
func _wish(i: int, lane: int, n: int) -> int:
	var e := g.lane_edge[lane]
	var l0 := g.edge_lane0[e]
	if i == 0 and strict:
		var t: int = plan.get(Vector2i(e, n), -1)
		if t >= 0:
			return g.conn_from[t] - lane
	var best := 99
	var bs := 1e9
	for l in range(l0, l0 + g.edge_lanes[e]):
		var ok := false
		for c in range(g.lane_conn0[l], g.lane_conn0[l + 1]):
			if g.lane_edge[g.conn_to[c]] == n:
				ok = true
				break
		if ok:
			var q := _outlook(i, l, 4) * 3.0 + absi(l - lane) * 0.3
			if q < bs - 0.01:
				bs = q
				best = l - lane
	return best


func _extend(i: int, horizon: float) -> void:
	for guard in 14:
		var p: PackedInt32Array = path[i]
		var m := p.size() - 1
		var l := p[m]
		var stt: PackedFloat64Array = start[i]
		var end := stt[m] + g.lane_len[l]
		if end - odo[i] > horizon:
			return
		if l >= g.nl:
			p.append(g.conn_to[l - g.nl])
			stt.append(end)
			path[i] = p
			start[i] = stt
			continue
		var e := g.lane_edge[l]
		var n := _next_edge(i, e)
		var c := -1
		if i == 0 and strict and n >= 0:                      # first onto the planned lane, then on
			var t: int = plan.get(Vector2i(e, n), -1)
			if t >= 0 and g.conn_from[t] != l and not free_lane(l, s_of(0) if m == pi[0] else 0.0) and ((m == pi[0] and still[0] < 230.0) or (m != pi[0] and g.lane_len[l] > 34.0)):
				return
		if n >= 0:
			c = _choose_turn(i, l, n)
			if c < 0:
				if m != pi[i] and g.lane_len[l] > 30.0 and _shift(l, n) != 99:
					return                                   # change lane once on that road
				var room := end - odo[i]
				if i == 0 and strict and (m == pi[i] or g.lane_len[l] > 30.0) and _shift(l, n) != 99 and still[0] < 230.0:      # it waits for its lane 24 m before the line: nearly four minutes, then it goes on from the lane it is in
					return
				if m == pi[i] and room > 16.0 + v[i] * 3.4 + v[i] * v[i] * 0.1 and lc_wait[i] < 25.0 and _shift(l, n) != 99:
					return
		elif i == 0:
			needs_route = true
			if end - odo[0] > 30.0 + v[0] * 3.0:
				return
		if c < 0:                                            # too late for the right lane: take a legal turn from this one
			var o := g.lane_conn0[l + 1] - g.lane_conn0[l]
			if o == 0:
				return
			var bt := 1e18
			for k in range(g.lane_conn0[l], g.lane_conn0[l + 1]):
				var q := g.flow_time[goal[i] * g.ne + g.lane_edge[g.conn_to[k]]] if i > 0 else absf(float(g.conn_dir[k]))
				if q < bt:
					bt = q
					c = k
			if i == 0:
				route = PackedInt32Array([e, g.lane_edge[g.conn_to[c]]])
				ridx = 0
				needs_route = true
			stat.missed += 1
		p.append(g.nl + c)
		stt.append(end)
		path[i] = p
		start[i] = stt


# ------------------------------------------------------------------ junction reservations
func _drop(i: int, c: int) -> void:
	held[i].erase(c)
	if resv.has(c):
		resv[c].erase(i)
		if resv[c].is_empty():
			resv.erase(c)


func _drop_all(i: int) -> void:
	for c in held[i].duplicate():
		_drop(i, c)


func _elem(i: int, lane: int) -> int:
	return path[i].rfind(lane)


func _grant(i: int, k: int, got: Array, depth: int) -> bool:
	var L: int = path[i][k]
	var c := L - g.nl
	var d: float = maxf(start[i][k] - odo[i], 0.0)
	var vi := maxf(v[i], 2.5)
	if g.conn_tls[c] >= 0:
		var s := g.signal_of(c, now)
		if s == Graph.RED:
			if wait[i] < 10.0: why[i] = "red" + str([c, depth])
			return false
		var left_t := g.until_red(c, now)
		var eta := d / vi if v[i] > 3.0 else sqrt(2.0 * d / (amax[i] * 0.8)) + 0.6
		if left_t < eta + (1.7 if d > v[i] * v[i] / (4.4 * mu) + 1.0 else 0.4) + depth * 1.5:
			if wait[i] < 10.0: why[i] = "ends" + str([c, depth])
			return false
		if s == Graph.YELLOW and d > v[i] * v[i] / (6.0 * mu):
			if wait[i] < 10.0: why[i] = "yellow" + str([c, depth])
			return false
	if not guests.is_empty() and far[i] == 0 and slow_grant(i) and _guest_comes(i, L, d):
		why[i] = "guest" + str([c, depth])
		return false
	var slow_wait := maxf(wait[i], still[i])
	for q in range(g.conn_foe0[c], g.conn_foe0[c + 1]):
		var f := g.foe[q]
		var cl = claims.get(f - g.nl)
		if cl != null and cl[0] != i and now - cl[1] < 0.6 and on[cl[0]] == 1 and maxf(wait[i], still[i]) < maxf(wait[cl[0]], still[cl[0]]) and (g.lane_len[path[i][k - 1]] > 3.0 or start[i][k - 1] > odo[i]) and d > v[i] * v[i] / (5.0 * mu):
			why[i] = "lets in" + str([cl[0], f])
			return false
		var h = resv.get(f - g.nl)
		if h != null:
			for j in h.duplicate():
				if j == i:
					continue
				if i == 0 and still[0] > 20.0 and v[j] < 0.6 and still[j] > 8.0 and _passes(0, k, j) and _gives_up(j, f):      # they all stand and there is room: the Porsche goes and the other loses its turn, or two would start together at a green light
					continue
				if j == 0 and i == blocker and still[0] > 6.0 and _passes(i, k, 0):       # it stands in the Porsche's way: goes first, as far as it does not touch
					continue
				var m := _elem(j, f)
				if m < 0:
					why[i] = "elem" + str([c, depth])
					return false
				var rear: float = odo[j] - ln[j] - start[j][m]
				var mine: int = path[i].find(f)                    # it stands right behind this one on the turn both came by: it cannot move before this one does
				if mine >= 0 and mine < k and still[j] > 3.0 and still[i] > 3.0 and odo[j] - start[j][m] < odo[i] - start[i][mine] and _passes(i, k, j):
					continue
				var clear := 1e9
				for w in range(g.conn_foe0[f - g.nl], g.conn_foe0[f - g.nl + 1]):
					if g.foe[w] == L:
						clear = g.foe_b[w]
						break
				if rear < clear + 0.6 and wait[i] > 6.0 and still[j] > 4.0 and odo[j] < start[j][m] and pi[j] < m:
					_release_from(j, m)                           # it is not using its turn
					stat.gave_way += 1
					continue
				if rear < clear + (0.6 if j > 0 else EYE):            # behind the Porsche the camera needs its room also where two turns meet
					why[i] = "held" + str([j, f])
					return false
		if g.foe_yield[q] == 1:
			var ap = near_turn.get(f - g.nl)
			if ap != null:
				var fs := g.signal_of(f - g.nl, now)
				if fs == Graph.RED:
					continue
				for w in range(0, ap.size(), 2):
					var j: int = ap[w]
					if j == i or on[j] == 0:
						continue
					var dj: float = ap[w + 1]
					if claims.has(c) and claims[c][0] == i and dj > v[j] * v[j] / (5.0 * mu) + 2.0:
						continue
					if v[j] < 0.5:
						if slow_wait > 3.0 + (i % 5) * 0.4 or dj > 12.0:
							continue
						why[i] = "queue" + str([j, f])
						return false
					if slow_wait > 25.0 and v[j] < 4.0:
						continue
					var need := (d + g.lane_len[L] * 0.6 + ln[i]) / clampf(v[i], 4.0, 12.0) + lerpf(1.6, 0.6, clampf((slow_wait - 10.0) / 20.0, 0.0, 1.0))      # who has waited long takes a smaller gap
					if dj / v[j] < need:
						why[i] = "yield" + str([j, f])
						return false
	if not g.wide0.is_empty():                                # a bus or lorry needs the width of two turns
		for q in range(g.wide0[c], g.wide0[c + 1]):
			var claim = claims.get(g.wide[q] - g.nl)
			if claim != null and claim[0] != i and now - claim[1] < 0.6 and on[claim[0]] == 1 and maxf(wait[i], still[i]) < maxf(wait[claim[0]], still[claim[0]]) and maxf(ln[i], ln[claim[0]]) >= 7.5 and d > v[i] * v[i] / (5.0 * mu):
				why[i] = "lets in" + str([claim[0], g.wide[q]])
				return false
			var h = resv.get(g.wide[q] - g.nl)
			if h == null or g.lane_edge[g.conn_from[g.wide[q] - g.nl]] == g.lane_edge[g.conn_from[c]]:      # side by side from one road: they keep apart by themselves
				continue
			for j in h.duplicate():
				if j == i or maxf(ln[i], ln[j]) < 7.5:
					continue
				if i == 0 and still[0] > 20.0 and v[j] < 0.6 and still[j] > 8.0 and _passes(0, k, j) and _gives_up(j, g.wide[q]):
					continue
				var m := _elem(j, g.wide[q])
				if m < 0 or odo[j] - ln[j] - start[j][m] > g.wide_b[q] + 0.6:
					continue
				if wait[i] > 6.0 and still[j] > 4.0 and odo[j] < start[j][m] and pi[j] < m:
					_release_from(j, m)
					stat.gave_way += 1
					continue
				why[i] = "wide" + str([j, g.wide[q]])
				return false
	var y := g.lane_edge[g.conn_to[c]]                       # people on the crossing it turns into
	var pg = ped.get(y * 2)
	if pg != null and pg.t1 - now > (d + g.lane_len[L]) / maxf(vi, 4.0) - 1.0:
		why[i] = "people" + str([c, depth])
		return false
	got.append(c)
	var mine := got.size()                                   # standing on a stub it blocks the way anyway: after a while it moves up as far as it can
	var stuck := depth == 0 and wait[i] > 8.0 and k > 1 and g.lane_len[path[i][k - 1]] < ln[i] and g.conn_foe0[c + 1] - g.conn_foe0[c] < 3      # only round a ring: in an open junction it would shut everybody else in
	var need_len := ln[i] + 2.0
	var acc := 0.0
	var p: PackedInt32Array = path[i]
	var m := k + 1
	while m < p.size() and acc < need_len:
		var l := p[m]
		if l >= g.nl:
			var c2 := l - g.nl
			if (g.conn_foe0[c2 + 1] > g.conn_foe0[c2] or g.conn_tls[c2] >= 0) and not held[i].has(c2):
				if depth > 3 or not _grant(i, m, got, depth + 1):
					if stuck:
						got.resize(mine)
						return true
					why[i] = "chain" + str([c, depth])
					return false
				return true
			acc += g.lane_len[l]
		else:
			var r := g.lane_len[l]
			var o = occ.get(l)
			if o != null:
				for w in range(0, o.size(), 3):
					var j: int = o[w]
					if j != i:
						r = minf(r, o[w + 2] + (v[j] * 1.8 if v[j] > 1.5 else 9.0 if j > 0 and a[j] > 0.2 and seen_as[j].x > 14.0 and seen_as[j].z > 30.0 else 0.0) - (VIEW if j == 0 else 0.0))
			for w in range(g.lane_len[l] < 60.0 and 1 or 0):
				for j in range(CAP):                             # room promised to others who are still turning
					if j != i and on[j] == 1 and not held[j].is_empty() and v[j] < 4.0:
						for hc in held[j]:
							if g.conn_to[hc] == l and hc != c and s_of(j) < g.lane_len[lane_of(j)] and lane_of(j) != l:
								r -= ln[j] + 2.0
			acc += maxf(r, 0.0)
			if r < g.lane_len[l] - 0.01:
				if acc < need_len:
					why[i] = "room" + str([l, acc])
				return stuck or acc >= need_len
		m += 1
	return true


## Does something the cast drives come across this turn while this vehicle would be on it? The reservations know only the traffic's own cars.
func slow_grant(i: int) -> bool: return still[i] < 25.0

func _guest_comes(i: int, turn: int, d: float) -> bool:
	for k in mini(guests.size(), GUESTS):
		var q: Dictionary = guests[k]
		var at := Vector2(q.x, q.z)
		var gv: float = v[CAP + k]
		if q.get("hazard", false) or at.distance_squared_to(Vector2(g.pos(turn, 0.0).x, g.pos(turn, 0.0).z)) > pow(gv * 7.0 + 45.0, 2.0):
			continue
		var h := Vector2(-sin(q.yaw), -cos(q.yaw))
		for n in 6:
			var s := g.lane_len[turn] * n / 5.0
			var p := g.pos(turn, s)
			if absf(p.y - float(q.get("y", p.y))) > 3.0:
				continue
			var to := Vector2(p.x, p.z) - at
			var along := to.dot(h)
			if along > -4.0 and along < gv * (1.5 + (d + s) / clampf(v[i], 4.0, 12.0)) + 4.0 and absf(to.cross(h)) < 1.4 + wd[i] * 0.5:
				return true
	return false


# ------------------------------------------------------------------ one tick
func step() -> void:
	now += DT
	tick += 1
	jumped = false
	var pt := Time.get_ticks_usec()
	occ.clear()
	near_turn.clear()
	var nlv := g.nl
	for i in CAP:
		if on[i] == 0:
			continue
		if far[i] == 0 or (tick + i) % 3 == 0:
			_extend(i, 40.0 + v[i] * v[i] * 0.3 + v[i] * 2.0)
		var p: PackedInt32Array = path[i]
		var st: PackedFloat64Array = start[i]
		var k := pi[i]
		var f := odo[i]
		var r: float = f - ln[i]
		if park[i] > 0.0 and f - st[k] > park[i] - 1.0:
			continue
		while k >= 0:
			var l := p[k]
			if not occ.has(l):
				occ[l] = []
			occ[l].append_array([i, f - st[k], r - st[k]])
			if r >= st[k]:
				break
			k -= 1
		if lc_old[i] >= 0:
			var l := lc_old[i]
			if not occ.has(l):
				occ[l] = []
			var sf: float = f - st[pi[i]]
			if p[pi[i]] < nlv:
				sf = g.beside(p[pi[i]], sf, l)
				if sf < 0.0:
					sf = g.lane_len[l]
			occ[l].append_array([i, sf, sf - ln[i]])
		var seen := 0
		for m in range(pi[i] + 1, p.size()):
			if p[m] >= nlv:
				var c := p[m] - nlv
				var dist: float = st[m] - f
				if dist > 140.0:
					break
				if not near_turn.has(c):
					near_turn[c] = []
				near_turn[c].append_array([i, dist])
				seen += 1
				if seen == 3 or g.signal_of(c, now) == Graph.RED:
					break
	pt = _lap(0, pt)
	_seat_guests()
	if tick % 5 == 0:
		if tick % 100 == 0:
			for c in claims.keys():
				if now - claims[c][1] > 1.0:
					claims.erase(c)
		_people()
		pt = _lap(1, pt)
	if still[0] > 30.0 and tick % 10 == 0:                    # nobody watches a wallpaper that stands: those ahead of it in its queue ask as if they had waited as long and a minute more, and are let in
		for m in range(pi[0], path[0].size()):
			if start[0][m] - odo[0] > 70.0:
				break
			var o = occ.get(path[0][m])
			for w in range(0, o.size() if o != null else 0, 3):
				if o[w] > 0 and o[w] < CAP and v[o[w]] < 1.0:
					wait[o[w]] = maxf(wait[o[w]], still[0] + 60.0)
	_guard = [tick, null, null, _box(0, odo[0])]
	for i in CAP:
		if on[i] == 1 and (far[i] == 0 or (tick + i) % 3 == 0):
			_drive(i, 0.3 if far[i] == 1 else 0.1)
	pt = _lap(2, pt)
	for i in CAP:
		if on[i] == 1:
			latq0[i] = latq[i]
			_advance(i)
	if blocker > 0 and still[0] > 25.0 and v[blocker] < 0.4:
		_back_off(blocker, 0)
	if not jumped:
		_never_touch()
		_long_ones()
	pt = _lap(3, pt)
	if tick % 5 == 0:
		if g.urban and tick % 20 == 0 and rng.randf() < 0.35:
			_think_leave()
		_populate()
		pt = _lap(4, pt)


func _lap(k: int, t: int) -> int:
	var n := Time.get_ticks_usec()
	perf[k] += n - t
	return n


func _wall(d: float, vi: float, am: float) -> float:
	var g0 := maxf(d, 0.05)
	var ss := 0.9 + vi * 0.9 + vi * vi / (2.0 * sqrt(am * 2.0))
	if d <= 0.0:
		return -9.0
	return maxf(am * (1.0 - (ss / (g0 + 0.9)) * (ss / (g0 + 0.9))), -0.25 - 1.22 * vi * vi / (2.0 * maxf(d - 0.3, 0.1)))


func _drive(i: int, dt: float) -> void:
	var p: PackedInt32Array = path[i]
	var st: PackedFloat64Array = start[i]
	var k := pi[i]
	var f := odo[i]
	var vi := v[i]
	var l := p[k]
	var s: float = f - st[k]
	var ego := i == 0
	var am := amax[i] * (0.55 + 0.45 * mu)
	var am2 := minf(lerpf(am, 8.8 * mu, push), maxf(205.0 / maxf(vi, 1.0) - 0.0004 * vi * vi, am)) if ego else am        # pulling away hard: what the tyres hold, then what 386 kW give 1.55 t
	var firm := lerpf(am, 8.0 * mu, verve) if ego else am        # what it counts on when it brakes (_wall: about the root of twice this)
	var grip := sqrt(mu) * (lerpf(1.06, 1.34, verve) if ego else minf(fast[i], 1.08))
	var own_e := g.lane_edge[l] if l < g.nl else g.lane_edge[g.conn_to[l - g.nl]]
	var limit := minf(g.lane_speed[l] * fast[i] * others * brisk.get(own_e, 1.0) * pace, 36.0) if not ego else minf(own_speed(own_e, g.lane_speed[l]) * pace, 50.0)
	var vt := minf(limit, g.comfort(l, s + vi * 0.7) * grip)
	if ego and strict and must_change and lc_dir[0] != 0 and l < g.nl and g.lane_len[l] - s < 90.0:      # short block, lane still to change: gently
		vt = minf(vt, 6.5)
	if not _hazard.is_empty() and l < g.nl:                   # past it at town speed
		for t in range(g.edge_lane0[g.lane_edge[l]], g.edge_lane0[g.lane_edge[l]] + g.edge_lanes[g.lane_edge[l]]):
			var b := _blocked(t, g.beside(l, s, t) if t != l else s)
			if b < 200.0:
				vt = minf(vt, sqrt(56.0 + 3.0 * maxf(b - 12.0, 0.0)))
	if ego and sight < 1e8:                                  # an accident, on whatever side: brakes early and passes it slowly
		vt = minf(vt, sqrt(64.0 + 1.7 * maxf(sight - 12.0, 0.0)))
	var look := vi * vi / 2.6 + vi * 3.0 + 20.0
	var acc := 9.0
	var gap := 1e9
	var gv := 0.0
	var foe_gap := 1e9
	var behind_ego := false
	# --- the vehicle ahead, on this lane and further along the way
	var m := k
	while m < p.size():
		var off: float = st[m] - f
		if off > look:
			break
		var o = occ.get(p[m]) if foe_gap > 1e8 else null
		if o != null:
			for w in range(0, o.size(), 3):
				var j: int = o[w]
				if j == i:
					continue
				if m == k and (o[w + 1] < s or (o[w + 1] == s and j > i)):
					continue
				var d: float = off + o[w + 2] - (9.0 if j >= CAP and v[j] < 0.1 and _hazard.has(p[m]) else 0.0)      # room to steer round
				if d < foe_gap:
					foe_gap = d
					gv = v[j]
					behind_ego = j == 0
		if p[m] >= g.nl and off < foe_gap:      # others leaving the same lane by another turn, still side by side
			var c := p[m] - g.nl
			for x in range(g.sib0[c], g.sib0[c + 1]):
				o = occ.get(g.sib[x] + g.nl)
				if o != null:
					for w in range(0, o.size(), 3):
						var j: int = o[w]
						if j != i and o[w + 2] < g.sib_d[x] + (EYE if j == 0 else 0.0) and (m > k or o[w + 2] > s - 0.5 or (o[w + 1] > s and s < g.sib_d[x] and v[j] >= vi)):
							var d: float = maxf(off + o[w + 2], 0.4 if v[j] >= vi else -9.0)
							if d < foe_gap:
								foe_gap = d
								gv = v[j]
								behind_ego = j == 0                # its camera hangs over the other way as well (km 1.41)
		if m > k and off > 0.0:
			var en := g.lane_edge[p[m]] if p[m] < g.nl else g.lane_edge[g.conn_to[p[m] - g.nl]]
			var vn := minf((g.lane_speed[p[m]] * fast[i] * others * brisk.get(en, 1.0) if not ego else own_speed(en, g.lane_speed[p[m]])) * pace, g.comfort(p[m], 0.0) * grip)
			vt = minf(vt, sqrt(vn * vn + 2.0 * (lerpf(1.3, 3.2, verve) if ego else 1.2) * mu * off))
		m += 1
	if not ego and lc_dir[0] != 0 and lc_wait[0] > 1.4 and path[0][pi[0]] < g.nl:      # lets the Porsche in, also from the block before
		var want: int = path[0][pi[0]] + lc_dir[0]
		for m2 in range(k, mini(p.size(), k + 5)):
			if p[m2] == want:
				var b: float = st[m2] - f + g.beside(path[0][pi[0]], s_of(0), want) - ln[0]
				if b > 3.0 + vi * 0.5 and b < 45.0 + vi * vi / 5.0 and b < foe_gap:
					foe_gap = b
					gv = maxf(v[0], 1.0)
				break
	if lc_old[i] >= 0 and l < g.nl:      # still partly on the lane it is leaving; more than half over it goes on past what stands there, or it stood beside a wreck for good and the street with it
		var so := g.beside(l, s, lc_old[i])
		var o = occ.get(lc_old[i])
		if o != null:
			for w in range(0, o.size(), 3):
				if o[w] >= CAP and v[o[w]] < 0.1 and latq[i] > 0.5:
					continue
				if o[w] != i and o[w + 1] > so and o[w + 2] - so < foe_gap and (o[w] >= CAP or lane_of(o[w]) == lc_old[i]):
					foe_gap = o[w + 2] - so
					gv = v[o[w]]
					behind_ego = o[w] == 0
	if foe_gap < 1e8:
		gap = foe_gap
		var T := (lerpf(1.7, 1.2, verve) if ego else 1.25) / (0.4 + 0.6 * mu)
		var ss := (2.6 if ego else 2.0 + (VIEW if behind_ego else 0.0)) + (3.0 if vt < 4.2 else 0.0) + maxf(0.0, vi * T + vi * (vi - gv) / (2.0 * sqrt(firm * 1.8 * mu)))
		var q := ss / maxf(gap, 0.3)
		acc = am2 * (1.0 - q * q) if gap > 25.0 else am * (1.0 - q * q)
		if gap > 2.0:                                         # no harder than closing speed and gap call for: a car that cuts in is let go
			var close := maxf(vi - gv, 0.0)
			acc = maxf(acc, -1.6 - 1.5 * close * close / (2.0 * maxf(gap - 2.0, 0.5)))
		if behind_ego:                                        # the camera stands there: a line, not only a wish (a lorry had crept up to 4.8 m, with the eye in its cab)
			var eye := gap - EYE
			acc = minf(acc, _wall(eye, vi, am) if eye > vi * vi / 5.0 else -1.4 if vi > 0.05 else 0.0)
	if ego and sight < 1e8 and vi > 10.0:                     # it happened late or the Porsche is fast: as hard as it takes to be slow there, never an emergency stop
		acc = minf(acc, -minf((vi * vi - 64.0) / (2.0 * maxf(sight - 12.0, 5.0)), 3.8 * mu) if vi > vt + 1.5 else acc)
	# --- lines it may not cross yet
	var wall := 1e9
	var decide := vi * vi / (3.6 * mu) + vi * 1.2 + 7.0
	m = k + 1
	while m < p.size():
		var off: float = st[m] - f
		if off > look or (off > foe_gap + 6.0 and vi < 5.0):
			break
		var x := p[m]
		if x >= g.nl:
			var c := x - g.nl
			var lamp := g.conn_tls[c] >= 0
			var has: bool = held[i].has(c)
			if has and lamp and off > 0.0:
				var ur := g.until_red(c, now)
				var vl := minf(vi, minf(g.lane_speed[x], g.comfort(x, 0.0) * grip))      # it may be slower by the time it gets there: for the bend, or because it is braking already
				vl = minf(vl, sqrt(maxf(vi * vi + 2.0 * minf(a[i], 0.0) * off, vi * vi * 0.16)))
				var eta := 2.0 * off / maxf(vi + vl, 1.0)
				if ego:
					eta += 0.3
				if (ur < eta + 0.1 and off > vi * vi / (6.4 * mu) + 0.4) or (ur < eta + 1.5 and off > vi * vi / (4.4 * mu) + 1.0):
					var q := m                                     # never stop on a stub between two halves of a junction
					while q - 2 > k and g.lane_len[p[q - 1]] < ln[i] + 2.0:
						q -= 2
					if g.lane_len[p[q - 1]] < ln[i] + 2.0 and (q - 2 == k or (q - 1 == k and s < ln[i] and k > 0)):
						q = 0
					if q > 0:
						_release_from(i, q)
						if q < m:
							wall = st[q] - f
							break
						has = false
			if has and lamp and off > 0.0:                         # too late to stop: then it does not slow down of its own accord either before it is over the line
				var left := g.until_red(c, now) - 0.6
				if left < 12.0:
					vt = maxf(vt, minf(vi, off / maxf(left, 0.1)))
			var stub: bool = m + 2 < p.size() and g.lane_len[p[m + 1]] < ln[i] + 2.0 and (g.conn_foe0[p[m + 2] - g.nl + 1] > g.conn_foe0[p[m + 2] - g.nl] or g.conn_tls[p[m + 2] - g.nl] >= 0)      # nowhere to wait behind this turn
			if not has and (lamp or stub or g.conn_foe0[c + 1] > g.conn_foe0[c]):
				if lamp and g.signal_of(c, now) == Graph.RED:
					if g.until_green(c, now) > off / maxf(vi, 1.0) - 1.5 or off < decide:
						wall = off
						break
				elif lamp and g.until_red(c, now) < off / maxf(vi, 3.0) and off > vi * vi / (5.0 * mu):
					wall = off
					break
				if off < decide:
					var got := []
					if _grant(i, m, got, 0):
						for c3 in got:
							if not held[i].has(c3):
								held[i].append(c3)
								if not resv.has(c3):
									resv[c3] = []
								resv[c3].append(i)
						wait[i] = 0.0
					else:
						wall = off
						var long := maxf(wait[i], still[i])
						if long > (25.0 if lamp else 15.0) and off < 4.0 and (fmod(long, 30.0) > 18.0 or lamp or ego and long > 60.0) and (why[i].begins_with("held") or why[i].begins_with("yield") or why[i].begins_with("wide") or why[i].begins_with("queue") or why[i].begins_with("lets")):   # 12 s in 30, only when it helps
							for m2 in range(m, mini(m + 6, p.size())):
								if p[m2] >= g.nl:
									claims[p[m2] - g.nl] = [i, now]
						break
			var y := g.lane_edge[g.conn_to[c]]
			if ped.has(y * 2) and m > k:
				var stop: float = off + _before_people(x, ped[y * 2])
				if stop > 0.0:
					wall = minf(wall, stop)
					break
		if g.lane_xing.has(x):
			var z := _xing_wall(x, off, maxf(s, 0.0) if m == k else 0.0, vi)
			if z < wall:
				wall = z
				break
		m += 1
	if l >= g.nl:
		var y := g.lane_edge[g.conn_to[l - g.nl]]
		if ped.has(y * 2):
			var stop: float = _before_people(l, ped[y * 2]) - s
			if stop > -0.3:
				wall = minf(wall, stop)
	elif g.lane_xing.has(l):
		wall = minf(wall, _xing_wall(l, -s, s, vi))
	if pause.has(i):
		if pause[i] < now or on[0] == 0:
			pause.erase(i)
		else:
			wall = 0.0
	if bascule != null:
		wall = minf(wall, bascule.wall(p, st, k, f, vi, mu))
	if rail != null:
		wall = minf(wall, rail.wall(p, st, k, f, vi, mu))
	if ego:
		wall0 = wall
		lead0 = Vector2(foe_gap, gv)
	var free := 1e9
	if _guard[0] == tick:
		free = _sweeps(i, vi)
		if free < 1e8:
			wall = minf(wall, maxf(free, 0.0))
			if free < 0.6 and vi < 0.05:                      # stands until there is really room
				wall = 0.0
	seen_as[i] = Vector4(foe_gap, gv, wall, vt)
	var last := p.size() - 1
	var end: float = st[last] + g.lane_len[p[last]] - f
	if end < maxf(look, 32.0 + 16.0 * (lanes_off - 1) if ego else 0.0):                # waits for its lane 24 m before the line: seen in good time, also from standing
		wall = minf(wall, end - 0.5 if not (ego and strict and l < g.nl and k == last) else (minf(maxf(maxf(end - minf(24.0 + 16.0 * (lanes_off - 1), maxf(g.lane_len[l] - 10.0, 24.0)), vi * vi / 5.2 + 0.35 * vi), 0.03), end - 13.0) if end > 13.0 + vi * vi / 12.0 and (latq[0] >= 1.0 or lanes_off > 1) else end - 0.5))
	if park[i] > 0.0:
		wall = minf(wall, maxf(park[i] - s + 0.9, 0.02))
		vt = minf(vt, sqrt(9.0 + 2.4 * maxf(park[i] - PULL - s, 0.0)))
	elif leave[i] > 0.0:
		vt = minf(vt, 3.5)
	if wall < 1e8:
		acc = minf(acc, _wall(wall, vi, firm))
		if vi < 0.6:
			wait[i] += dt
	else:
		wait[i] = maxf(0.0, wait[i] - dt * 0.5)
	# --- free road
	acc = minf(acc, clampf((vt - vi) * (0.9 if not ego else lerpf(0.9, 1.8, verve)), -(1.8 if not ego else lerpf(1.8, 4.2, verve)) * mu, am2 * (1.0 - pow(minf(vi / maxf(vt, 0.5), 1.0), 4.0)) + 0.02))
	# --- smooth pedal, unless safety asks for more
	var a1 := a[i]
	var jd := lerpf(1.4, 14.0, push) if ego else 2.0
	var jb := lerpf(1.9, 6.0, verve) if ego else 2.6
	if acc < -2.6:
		jb = lerpf(jb, 14.0, clampf((-acc - 2.6) / 2.0, 0.0, 1.0))
	var na := clampf(acc, a1 - jb * dt, a1 + jd * dt)
	if a1 < 0.0 and acc > a1 and vi < 1.5:
		na = minf(acc, a1 + 4.0 * dt)
	na = clampf(na, -8.5 * mu, am2)
	var bm := 6.0 * mu
	var sg := minf(gap - 0.5 if gap < 1e8 else 1e9, 1e9)
	var vs := 1e9
	if sg < 1e8:
		vs = -bm * (0.15 + dt) + sqrt(bm * bm * (0.15 + dt) * (0.15 + dt) + gv * gv + 2.0 * bm * maxf(sg, 0.0))
	if wall < 1e8:
		vs = minf(vs, -bm * (0.15 + dt) + sqrt(bm * bm * (0.15 + dt) * (0.15 + dt) + 2.0 * bm * maxf(wall - 0.05, 0.0)))
	if wall < 0.12 and vi < 0.05:
		na = minf(na, 0.0)
	if vi + na * dt > vs and vi < 0.5 and wall > 0.0:         # the last centimetres: no jolt
		vs = maxf(vs, vi - 1.5 * dt)
	if vi + na * dt > vs:
		na = maxf((vs - vi) / dt, -9.5 * mu)
		if ego and free < 1e8 and wall0 > wall and gap > 2.0:       # the guard keeps 0.4 m in hand: rather use some of that than jolt
			na = maxf(na, -vi * vi / (2.0 * maxf(free + 0.25, 0.04)) - 0.6)
		if na < -4.5:
			stat["hard_ego" if ego else "hard_npc"] += 1
	if vi + na * dt < 0.0:
		na = -vi / dt
	a0[i] = a1
	a[i] = na


var lc_why := 0                          # which check held up its last lane change, for the tests
var show := PackedFloat32Array()        # road -> share of its usual speed at which the Porsche drives it (its pace on that stretch); empty: 1
var pause := {}                          # vehicle -> until when it stays where it rolled back to
var over := {}                           # vehicle that means to overtake -> [side, seconds left, from which lane]
var brisk := {}                          # open roads where everybody drives faster than the usual figure: road -> factor
var swing := 1.0                         # the same, for the moment
var dash := 0.0                          # m/s it wants right now although the road is usually driven slower (0: nothing special)
var dash_top := PackedFloat32Array()     # road -> the most of it that road allows, m/s
var others := 1.0                        # what everybody else drives by the hour, share of their usual speed
var verve := 0.0                         # 0 a calm driver .. 1 late and firm on the brakes, quick through bends
var thin := 0.0                          # share of the cars that would be set down ahead on its own side and are left out, so that it has room to run
var push := 0.0                          # 0 gentle .. 1 pulls away with all it has
var room := {}                           # lane of the set drive -> metres it can stay in it
var must_change := false


func show_speed(e: int) -> float:
	return (show[e] if not show.is_empty() else 1.0) * swing


## The speed the Porsche means to drive on this road now, m/s.
func own_speed(e: int, usual: float) -> float:
	var x := usual * show_speed(e)
	return x if dash <= 0.0 or dash_top.is_empty() or swing < 0.3 else maxf(x, minf(dash, dash_top[e]))


## Can the Porsche stay in this lane for a good while yet?
func free_lane(l: int, s: float) -> bool:
	return room.get(l, 0.0) - s > maxf(500.0, v[0] * 24.0)      # at 130 km/h it looks for its lane 870 m before


var lanes_off := 1                       # how many lanes the Porsche still has to move over on this block


## The Porsche is never touched. How far may this vehicle go before it would sweep into it (or the Porsche into a vehicle beside its way)?
var _guard := [0, Vector2.ZERO, Vector2.ZERO, []]


func _box(i: int, o: float) -> Array:
	var f := _at(i, o - ln[i] * 0.2)
	var r := _at(i, o - ln[i] * 0.78)
	var h := Vector2(f.x - r.x, f.z - r.z).normalized()
	return [Vector2(r.x, r.z) + h * ln[i] * 0.28, h, f.y, storey(lane_of(i))]


## 1 on a bridge, 2 in a tunnel, 0 on the ground. A turn counts as a bridge only when it leads from bridge to bridge.
func storey(l: int) -> int:
	if l < g.nl:
		return g.edge_flags[g.lane_edge[l]] & 3
	return g.edge_flags[g.lane_edge[g.conn_from[l - g.nl]]] & g.edge_flags[g.lane_edge[g.conn_to[l - g.nl]]] & 3


static func _meet(a: Array, la: float, wa: float, b: Array, lb: float, wb: float) -> bool:
	if absf(a[2] - b[2]) > (2.2 if a.size() < 4 or b.size() < 4 or a[3] == b[3] else 1.0):                               # one drives over the other (the Porsche is 1.3 m high)
		return false
	var d: Vector2 = b[0] - a[0]
	for u in [a[1], Vector2(-a[1].y, a[1].x), b[1], Vector2(-b[1].y, b[1].x)]:
		var c: Vector2 = Vector2(-a[1].y, a[1].x)
		var e: Vector2 = Vector2(-b[1].y, b[1].x)
		if absf(d.dot(u)) > (absf(a[1].dot(u)) * la + absf(c.dot(u)) * wa + absf(b[1].dot(u)) * lb + absf(e.dot(u)) * wb) * 0.5:
			return false
	return true


## Two cars face each other in a crossing and neither gets past: the other driver rolls back a little, and whoever stands behind makes room.
func _back_off(j: int, depth: int) -> bool:
	if on[j] == 0 or v[j] > 0.4 or odo[j] - ln[j] - 0.6 < start[j][0] or latq[j] < 1.0:
		return false
	var b := _box(j, odo[j] - 0.5)
	for k in CAP:
		if on[k] == 0 or k == j or k > 0 and _meet(_box(j, odo[j]), ln[j], wd[j] + 0.1, _box(k, odo[k]), ln[k], wd[k] + 0.1):
			continue
		if _meet(b, ln[j], wd[j] + 0.1, _box(k, odo[k]), ln[k], wd[k] + 0.1):
			if k == 0 or depth > 4 or not _back_off(k, depth + 1):
				return false
	odo[j] -= 0.07
	pause[j] = now + 15.0                                     # and stays back until the other is through
	while pi[j] > 0 and odo[j] < start[j][pi[j]]:
		pi[j] -= 1
	stat["backed_m"] = stat.get("backed_m", 0.0) + 0.07
	return true


## The last word on every tick: a step that would bring anything against the Porsche is taken back, first the other's, then the Porsche's own.
func _never_touch() -> void:
	var me := _box(0, odo[0])
	for j in range(1, CAP):
		if on[j] == 0:
			continue
		var b := _box(j, odo[j])
		if (b[0] - me[0]).length_squared() > 400.0 or not _meet(me, ln[0] + 0.04, wd[0] + 0.04, b, ln[j] + 0.04, wd[j] + 0.04):
			continue
		var fast_ := maxf(v[0], v[j])
		_undo(j)
		if _meet(me, ln[0] + 0.02, wd[0] + 0.02, _box(j, odo[j]), ln[j] + 0.02, wd[j] + 0.02):
			_undo(0)
			me = _box(0, odo[0])
		stat["held_off"] = stat.get("held_off", 0) + 1
		stat["held_off_fastest"] = maxf(stat.get("held_off_fastest", 0.0), fast_)


## Every pair of vehicles near the Porsche, whatever lanes they are in: where two lanes lie closer than a car is wide, merge without a rule or cross, they count as one.
## (The owner, 27 December: "cars go inside of each other on one street".)
## Buses and lorries near the Porsche swing wide in a turn, and two lanes that turn side by side run together there: a van stood 0.2 m inside a bus. The step that would bring
## them together is taken back, that of the one further behind, until the other has gone by; after ten seconds it goes on all the same when that one waits for it in turn.
var _off_eye := PackedFloat32Array()      # metres from the Porsche, a few times a second
func _long_ones() -> void:
	if _off_eye.size() < CAP:
		_off_eye.resize(CAP)
	var at := {}                                              # their boxes
	var cells := {}                                           # who is in which 14 m square: only neighbours are compared
	for i in range(1, CAP):
		if on[i] == 0 or _off_eye[i] > 330.0:
			continue
		var b := _box(i, odo[i])
		at[i] = b
		cells.get_or_add(Vector2i(floori(b[0].x / 14.0), floori(b[0].y / 14.0)), []).append(i)
	for i: int in at:
		var c := Vector2i(floori(at[i][0].x / 14.0), floori(at[i][0].y / 14.0))
		for n in 9:
			for j: int in cells.get(c + Vector2i(n % 3 - 1, n / 3 - 1), []):
				if j > i and on[i] == 1 and on[j] == 1 and at[i][0].distance_squared_to(at[j][0]) < pow((ln[i] + ln[j]) * 0.5 + 2.0, 2.0) and _meet(at[i], ln[i], wd[i], at[j], ln[j], wd[j]):
					_part(i, j, at)
	for k in mini(guests.size(), GUESTS):                     # and nobody drives into what the cast has standing or driving there
		var q: Dictionary = guests[k]
		var c := Vector2i(floori(q.x / 14.0), floori(q.z / 14.0))
		var b := [Vector2(q.x, q.z), Vector2(-sin(q.yaw), -cos(q.yaw)), float(q.get("y", 1e9))]
		for n in 9:
			for j: int in cells.get(c + Vector2i(n % 3 - 1, n / 3 - 1), []):
				if on[j] == 1 and b[2] < 1e8 and _meet(at[j], ln[j], wd[j], b, float(q.get("length", 4.6)), float(q.get("width", 1.9))):
					if _meet(_stood(j), ln[j], wd[j], b, float(q.get("length", 4.6)), float(q.get("width", 1.9))):      # it was there first: a scene far ahead was set up over it
						if _off_eye[j] > 250.0 or _off_eye[j] > 60.0 and not visible_from(at[j][0], ego_xy(), g.dir(lane_of(0), s_of(0)), false):
							remove(j)
							stat["taken_off"] = stat.get("taken_off", 0) + 1
						continue
					_undo(j)
					at[j] = _box(j, odo[j])


func _part(i: int, j: int, at: Dictionary) -> void:
	var a: Array = at[i]
	var b: Array = at[j]
	var before := _meet(_stood(i), ln[i], wd[i], _stood(j), ln[j], wd[j])      # they were together before: only moving on takes them apart
	var k := i if (b[0] - a[0]).dot(a[1]) > (a[0] - b[0]).dot(b[1]) else j           # the other one lies further ahead of it
	if v[k] < 0.01 and v0[k] < 0.01:                          # it stands: then it is the other one that drives into it
		k = i + j - k
	if before or still[k] > (10.0 if why[i + j - k].contains("[%d," % k) else 90.0):      # the other one waits for this one: they would stand there for good
		var h: Vector2 = g.dir(lane_of(0), s_of(0))
		var out := i if _off_eye[i] > _off_eye[j] else j      # nobody sees it: the one further off is taken away
		if _off_eye[out] > 60.0 and not visible_from(at[out][0], ego_xy(), h, false):
			remove(out)
			stat["taken_off"] = stat.get("taken_off", 0) + 1
		return
	_undo(k)
	at[k] = _box(k, odo[k])
	stat["kept_apart"] = stat.get("kept_apart", 0) + 1


## Its box one tick ago, also sideways.
func _stood(i: int) -> Array:
	var q := latq[i]
	latq[i] = latq0[i]
	nose_at = odo0[i]
	var b := _box(i, odo0[i])
	nose_at = -1.0
	latq[i] = q
	return b


func _undo(i: int) -> void:
	if odo0[i] > odo[i] + 0.2 or odo[i] - odo0[i] > 6.0:       # not a plain step: a tunnel, or it has only just appeared
		return
	odo[i] = odo0[i]
	latq[i] = latq0[i]
	v[i] = 0.0
	a[i] = 0.0
	while pi[i] > 0 and odo[i] < start[i][pi[i]]:
		pi[i] -= 1


## A standing driver hands its turn over: before the line it has to ask again, inside the crossing it stays put for a while.
func _gives_up(j: int, turn: int) -> bool:
	var m := _elem(j, turn)
	if m > pi[j]:
		_release_from(j, m)
	else:
		pause[j] = now + 10.0
	stat.gave_way += 1
	return true


## Can vehicle i drive all of its k-th piece and clear it without touching vehicle j where that one stands?
func _passes(i: int, k: int, j: int) -> bool:
	var other := _box(j, odo[j])
	var to: float = start[i][k] - odo[i] + g.lane_len[path[i][k]] + ln[i]
	var spare := 0.2 if still[j] < 30.0 else 0.03
	var x := 0.5
	while x < to:
		if _meet(_box(i, odo[i] + x), ln[i], wd[i] + spare, other, ln[j], wd[j] + spare):
			return false
		x += 0.8
	return true


var blocker := -1                        # who the Porsche is standing in front of


func _sweeps(i: int, vi: float) -> float:
	var me: Array = _guard[3]
	var reach := 2.4 + vi * 0.9 + vi * vi / (3.6 * mu)          # room to stop gently, and a little more
	if i > 0:
		var q := _at(i, odo[i])
		if Vector2(q.x, q.z).distance_squared_to(me[0]) > pow(reach + 14.0, 2.0):
			return 1e9
		var now_b := _box(i, odo[i])
		if (me[0] - now_b[0]).dot(now_b[1]) < 0.0 and ln[i] < 6.0:     # the Porsche is behind it
			return 1e9
		var both := still[i] >= 4.0 and still[0] >= 4.0
		var spare := 0.15 if both and (i != blocker or still[0] < 20.0) else 1.0                   # both standing: squeeze past slowly rather than wait for each other for ever
		if _meet(now_b, ln[i], wd[i], me, ln[0], wd[0]):
			return 1e9
		var ways := [me]
		if v[0] > 0.5:                                       # and where the Porsche will be
			for t in [0.7, 1.4]:
				ways.append(_box(0, odo[0] + minf(v[0] * t, maxf(seen_as[0].z, 0.0))))
		var touch := (ln[i] + wd[i] + ln[0] + wd[0]) * 0.5 + 1.0
		var skip := -1.0                                     # up to here it cannot get there, however the road runs: nothing to work out
		for w in ways:
			var d: float = (w[0].distance_to(now_b[0]) - touch) / 1.25 - 0.5
			skip = d if skip < 0.0 else minf(skip, d)
		var x := 0.35
		while x < reach:
			if x < skip:
				x += 0.6 if x < 4.0 else 1.2
				continue
			var b := _box(i, odo[i] + x)
			var clear := 1e9
			for w in ways:
				clear = minf(clear, w[0].distance_to(b[0]))
			skip = x + (clear - touch) / 1.25 - 0.5
			for w in ways if clear < touch else []:
				if _meet(b, ln[i], wd[i] + 0.3 * spare, w, ln[0] + 0.5 * spare, wd[0] + 0.3 * spare):
					return x - 0.35 - 0.4 * spare
			x += 0.6 if x < 4.0 else 1.2
		return 1e9
	var best := 1e9
	var ahead := {}                                             # its own boxes further on, the same for every other vehicle
	blocker = -1
	for j in range(1, CAP):
		if on[j] == 0:
			continue
		var b := _box(j, odo[j])
		if (b[0] - me[0]).length_squared() > pow(reach + 14.0, 2.0) or (b[0] - me[0]).dot(me[1]) < -ln[j] * 0.5:
			continue
		if _meet(me, ln[0], wd[0], b, ln[j], wd[j]):
			continue
		var m := 0.0 if (still[0] > 4.0 and v[j] < 0.1) or _meet(me, ln[0], wd[0] + 0.15, b, ln[j], wd[j] + 0.15) else 0.15
		var in_front: bool = (b[0] - me[0]).dot(me[1]) > (ln[0] + ln[j]) * 0.48
		var same: bool = v[j] > 1.0 and b[1].dot(me[1]) > 0.7
		if same and in_front and v[j] > vi - 0.5:                  # ordinary following distance: nothing below would count
			continue
		var touch := (ln[0] + wd[0] + ln[j] + wd[j]) * 0.5 + 1.0
		var near_by := 1.25 * (1.0 + maxf(v[j], -3.0 * a[j]) / maxf(vi, 1.0))      # metres by which the two can come nearer for each metre of its own
		var skip := 0.0                                      # up to here they cannot meet
		var x := 0.35
		while x < minf(reach, best + 0.7):
			if x < skip:
				x += 0.6 if x < 4.0 else 1.2
				continue
			var t := minf(x / maxf(vi, 1.0), 3.0)             # it moves too, but not past the line it is stopping at
			var go := clampf(v[j] * t + 0.5 * minf(a[j], 0.0) * t * t, 0.0, maxf(seen_as[j].z, 0.0)) if v[j] > 0.5 else 0.0
			var mine = ahead.get(x)
			if mine == null:
				mine = _box(0, odo[0] + x)
				ahead[x] = mine
			var there := _box(j, odo[j] + go) if go > 0.3 else b
			var clear: float = mine[0].distance_to(there[0]) if same else minf(mine[0].distance_to(there[0]), mine[0].distance_to(b[0]))
			if clear > touch + 1.0:
				skip = x + (clear - touch - 0.5) / near_by
				x += 0.6 if x < 4.0 else 1.2
				continue
			var here := not same and _meet(mine, ln[0], wd[0] + m, b, ln[j], wd[j] + m)
			if here or (go > 0.3 and _meet(mine, ln[0], wd[0] + m, there, ln[j], wd[j] + m)):
				if here or not (same and v[j] > vi - 0.5 and in_front):         # going the same way ahead of it: ordinary following distance; beside it: two lines that run together
					var free := x - 0.75
					if not here and x > vi * 0.5:                  # both still moving: brake firmly, not in panic
						free = maxf(free, vi * vi / 6.4 + 0.1)
					if free < best:
						best = free
						blocker = j
					break
			x += 0.6 if x < 4.0 else 1.2
	for k in mini(guests.size(), GUESTS):                     # what the cast drives or has standing about: on a lane it is followed like a car, in a junction only this sees it
		var q: Dictionary = guests[k]
		var h := Vector2(-sin(q.yaw), -cos(q.yaw))
		var at := Vector2(q.x, q.z)
		var gv := v[CAP + k]
		var wide := wd[CAP + k] + 0.3
		var d: Vector2 = at - me[0]
		if d.length_squared() > pow(reach + 14.0, 2.0) or d.dot(me[1]) < 0.0 or absf(float(q.get("y", me[2])) - me[2]) > 2.0 or h.dot(me[1]) > 0.9 and gv > vi - 0.5:
			continue
		if _meet(me, ln[0], wd[0], [at, h, me[2]], ln[CAP + k], wd[CAP + k]):
			continue
		var x := 0.35
		while x < minf(minf(reach, 60.0), best + 0.7):
			var mine = ahead.get(x)
			if mine == null:
				mine = _box(0, odo[0] + x)
				ahead[x] = mine
			var then_ := at + h * gv * minf(x / maxf(vi, 1.0), 3.0)
			if _meet(mine, ln[0], wd[0] + 0.15, [then_, h, mine[2]], ln[CAP + k], wide):
				best = maxf(x - 0.75, vi * vi / 14.0 if gv > 0.5 else 0.0)
				break
			x += 0.6 if x < 4.0 else 1.2
	return best


func _release_from(i: int, m: int) -> void:
	for q in range(m, path[i].size()):
		if path[i][q] >= g.nl:
			_drop(i, path[i][q] - g.nl)


func _advance(i: int) -> void:
	v0[i] = v[i]
	odo0[i] = odo[i]
	var nv := maxf(v[i] + a[i] * DT, 0.0)
	if nv < 0.02 and a[i] <= 0.0:
		nv = 0.0
	odo[i] += (v[i] + nv) * 0.5 * DT
	v[i] = nv
	still[i] = still[i] + DT if nv < 0.1 else 0.0
	if still[i] > 8.0 and (tick + i) % 20 == 0 and not held[i].is_empty():
		for c in held[i].duplicate():
			var m: int = path[i].find(c + g.nl)
			if m > pi[i] and (path[i][pi[i]] < g.nl or pi[i] == 0) and s_of(i) > ln[i]:
				_drop(i, c)
				stat.gave_way += 1
	var p: PackedInt32Array = path[i]
	var st: PackedFloat64Array = start[i]
	while pi[i] < p.size() - 1 and odo[i] >= st[pi[i] + 1]:
		var x := p[pi[i] + 1] - g.nl
		if x >= 0 and g.conn_jump[x] == 0 and (g.conn_tls[x] >= 0 or g.conn_foe0[x + 1] > g.conn_foe0[x]) and not held[i].has(x):
			odo[i] = st[pi[i] + 1] - 0.02                  # nobody crosses a line without having the turn
			if v[i] > 1.5:
				stat["held_at_line_ego" if i == 0 else "held_at_line_npc"] += 1
			v[i] = 0.0
			a[i] = 0.0
			break
		pi[i] += 1
		var l := p[pi[i]]
		if l >= g.nl:
			var c := l - g.nl
			if g.conn_jump[c] == 1:
				_through_tunnel(i, c)
				return
			if g.signal_of(c, now) == Graph.RED:
				stat["red_ego" if i == 0 else "red_npc"] += 1
				if i > 0:                                          # and could it be seen? (speed.gd)
					var there := g.pos(l, 0.0)
					if visible_from(Vector2(there.x, there.z), ego_xy(), g.dir(lane_of(0), s_of(0)), false) and Vector2(there.x, there.z).distance_to(ego_xy()) < 260.0:
						stat["red_seen"] = stat.get("red_seen", 0) + 1
						red_log.append([snappedf(now, 0.1), l, i, snappedf(v[i], 0.1), snappedf(ln[i], 0.1)])
		else:
			lc_wait[i] = 0.0
			if i == 0:
				for q in range(ridx, mini(route.size(), ridx + 8)):
					if route[q] == g.lane_edge[l]:
						ridx = q
						break
			elif now - born[i] > 900.0 and rng.randf() < 0.02:
				goal[i] = rng.randi() % g.flow_goal.size()
			elif g.lane_edge[l] == g.flow_goal[goal[i]]:
				stat.goals += 1
				goal[i] = rng.randi() % g.flow_goal.size()
	if park[i] > 0.0 and nv < 0.1 and s_of(i) > park[i] - 1.2:
		kerb[parked_at[i]] = [true, kind[i], seed_of[i], now, i]
		stat.parked += 1
		park[i] = -1.0
		remove(i)
		stat.despawn -= 1
		return
	if leave[i] > 0.0 and s_of(i) > leave[i] + PULL:
		leave[i] = -1.0
	if odo[i] > st[pi[i]] + g.lane_len[p[pi[i]]] + 0.01:
		odo[i] = st[pi[i]] + g.lane_len[p[pi[i]]]
		v[i] = 0.0
	var rear: float = odo[i] - ln[i] - (30.0 if i == 0 else 8.0)
	while pi[i] > 0 and st[1] < rear:
		if p[0] >= g.nl:
			_drop(i, p[0] - g.nl)
		p.remove_at(0)
		st.remove_at(0)
		pi[i] -= 1
	path[i] = p
	start[i] = st
	if not held[i].is_empty():
		for c in held[i].duplicate():
			var m: int = p.find(c + g.nl)
			if m >= 0 and m < pi[i] and odo[i] - ln[i] - (0.5 if i > 0 else EYE) > st[m] + g.lane_len[c + g.nl]:
				_drop(i, c)
	if latq[i] < 1.0:
		if still[i] > 5.0 and latq[i] <= (0.5 if i > 0 else 1.0):                 # stands half way with something in front: it squeezes over
			latq[i] += 0.05 * DT
		latv[i] = move_toward(latv[i], maxf(v[i], SLOW_EGO if i == 0 else SLOW), 2.0 * DT)
		latq[i] = minf(1.0, latq[i] + DT / latT[i] * minf(1.0, v[i] / (SLOW_EGO if i == 0 else SLOW)))      # the Porsche needs its 30 m also when it is slow: at 3 m/s it had moved over at 25 degrees
		if latq[i] > 0.88:
			lc_old[i] = -1
	elif (tick + i) % 5 == 0 and p[pi[i]] < g.nl:
		if i > 0 and park[i] < 0.0 and leave[i] < 0.0 and rng.randf() < 0.012:
			_think_park(i)
		if leave[i] < 0.0:
			_think_lane(i)


func _through_tunnel(i: int, c: int) -> void:
	if i > 0:
		remove(i)
		return
	_drop_all(0)
	var l := g.conn_to[c]
	path[0] = PackedInt32Array([l])
	start[0] = PackedFloat64Array([odo[0] - EGO_LEN - 1.0])
	pi[0] = 0
	latq[0] = 1.0
	latq0[0] = 1.0
	lc_old[0] = -1
	odo0[0] = odo[0]
	for q in range(ridx, mini(route.size(), ridx + 8)):
		if route[q] == g.lane_edge[l]:
			ridx = q
			break
	jumped = true
	clear_others()


func clear_others() -> void:
	for i in range(1, CAP):
		if on[i] == 1:
			remove(i)
	ped.clear()
	xwait.clear()
	_near_at = Vector2(1e9, 1e9)
	hidden_fill = true
	for n in 60:
		_populate()
	hidden_fill = false


# ------------------------------------------------------------------ lane changes
func _think_lane(i: int) -> void:
	var l := lane_of(i)
	var e := g.lane_edge[l]
	if g.edge_lanes[e] < 2 or park[i] > 0.0:
		lc_dir[i] = 0
		return
	var s := s_of(i)
	var rem := g.lane_len[l] - s
	var n := _next_edge(i, e)
	var sh := (_wish(i, l, n) if rem < 320.0 or i == 0 else _shift(l, n)) if n >= 0 else 0
	var must := sh != 0 and sh != 99
	if i == 0:
		if must and strict and free_lane(l, s + 260.0 * (absi(sh) - 1)):      # two lanes to cross want twice the way: it stood at the line half way between them (km 7.78)
			must = false
			sh = 0
		must_change = must
		lanes_off = clampi(absi(sh), 1, 4) if must else 1
	if n >= 0 and sh == 99:
		must = false
	if g.lane_conn0[l] == g.lane_conn0[l + 1] and not must:  # this lane ends
		must = true
		sh = 1 if l == g.edge_lane0[e] else -1
	var dirn := signi(sh) if must else 0
	if not must and over.has(i):                               # keeps its mind for some seconds: indicator, then a gap
		over[i][1] -= 0.5
		var ahead := _ahead(l, s, i)
		if over[i][1] > 0.0 and l == over[i][2] and rem > 30.0 + v[i] * 2.0 and (over[i].size() > 3 or ahead.x < 90.0 and ahead.y < v[i] + 3.0):      # a fourth entry: this lap simply prefers that lane (_lane_habit in world_director.gd)
			dirn = over[i][0]
		else:
			over.erase(i)
	elif not must:
		lc_wait[i] = 0.0
		if v[i] > 4.0 and rem > 60.0 + v[i] * (4.0 if i > 0 else 3.0) and (tick / 5 + i) % (6 if i > 0 or dash <= 0.0 else 2) == 0:
			var here := _ahead(l, s, i)
			if here.x < (45.0 if i > 0 else 30.0 + v[0] * 2.0) and here.y < minf((g.lane_speed[l] * fast[i] if i > 0 else own_speed(e, g.lane_speed[l])) * pace, g.comfort(l, s)) - 2.0:
				for q in ([1, -1] if rem > 320.0 or n < 0 or i == 0 else []):
					var t: int = l + q
					if t < g.edge_lane0[e] or t >= g.edge_lane0[e] + g.edge_lanes[e] or (n >= 0 and absi(_shift(t, n)) != 0) or (i == 0 and strict and room.get(t, 0.0) - s < (maxf(520.0, v[0] * 24.5) if dash > 0.0 else maxf(640.0, v[0] * 28.0))):
						continue
					var there := _ahead(t, maxf(g.beside(l, s, t), 0.0), i)
					if there.x > here.x + 18.0 or (there.x > here.x and there.y > here.y + 3.0):
						dirn = q
						over[i] = [q, 7.0, l]
						break
	if not _hazard.is_empty():                                # round a standing obstacle, whatever the plan says
		var b := _blocked(l, s)
		if b < 130.0:
			dirn = 0
			for q in [1, -1]:
				var t: int = l + q
				if t >= g.edge_lane0[e] and t < g.edge_lane0[e] + g.edge_lanes[e] and _blocked(t, maxf(g.beside(l, s, t), 0.0)) > 1e8:
					dirn = q
		elif dirn != 0 and l + dirn >= g.edge_lane0[e] and l + dirn < g.edge_lane0[e] + g.edge_lanes[e] and _blocked(l + dirn, maxf(g.beside(l, s, l + dirn) - 8.0, 0.0)) < 140.0:
			dirn = 0                                           # not back in front of it
	if dirn == 0:
		lc_dir[i] = 0
		return
	if lc_dir[i] != dirn:
		lc_dir[i] = dirn
		lc_wait[i] = 0.0
		born[i] = born[i]
	lc_wait[i] += 0.5
	if lc_wait[i] < (1.0 if i == 0 and (rem < 90.0 or dash > 0.0) else 2.0 if i == 0 else 1.0) and rem > 40.0:
		return                                                # indicator first
	if s < maxf(6.0, ln[i] + 1.0) or rem < (12.0 + v[i] * 2.4 if i == 0 and strict else 14.0 + v[i] * 3.2 + v[i] * v[i] * 0.09) or not held[i].is_empty():
		if i == 0: lc_why = 1
		return
	var fore := _ahead(l, s, i)
	if fore.x < 5.0 + v[i] * 0.5 + maxf(0.0, v[i] - fore.y) * 3.0:
		if i == 0: lc_why = 2
		return
	var t := l + dirn
	if t < g.edge_lane0[e] or t >= g.edge_lane0[e] + g.edge_lanes[e]:
		if i == 0: lc_why = 3
		return
	var s2 := g.beside(l, s, t)
	if s2 < 6.0 or g.lane_len[t] - s2 < 9.0 + v[i] * 1.5:
		if i == 0: lc_why = 4
		return
	var o = occ.get(t)
	var push := clampf(lc_wait[i] / 12.0, 0.0, 1.0)
	if o != null:
		for w in range(0, o.size(), 3):
			var j: int = o[w]
			if j == i:
				continue
			if o[w + 2] > s2:
				if o[w + 2] - s2 < 2.0 + v[i] * 0.45 + maxf(0.0, v[i] - v[j]) * 2.0:
					if i == 0: lc_why = 5
					return
			elif o[w + 1] < s2 - ln[i]:
				if s2 - ln[i] - o[w + 1] < 1.6 + v[j] * (1.2 if j == 0 else lerpf(0.9, 0.35, push)) + maxf(0.0, v[j] - v[i]) * 2.4:
					if i == 0: lc_why = 6
					return
			else:
				if i == 0: lc_why = 7
				return
	for j in CAP:                                             # where everybody is right now, also those just turning in
		if on[j] == 1 and j != i:
			var m: int = path[j].find(t)
			if m >= pi[j]:
				var d: float = start[j][m] + s2 - ln[i] - odo[j]
				if d > -ln[i] - ln[j] and d < 1.6 + v[j] * 0.8 + maxf(0.0, v[j] - v[i]) * 2.4:
					if odo[j] - start[j][m] < s2 + ln[j] + 2.0:
						if i == 0: lc_why = 8
						return
	if not occ.has(t):
		occ[t] = []
	occ[t].append_array([i, s2, s2 - ln[i]])
	var p: PackedInt32Array = path[i].slice(0, pi[i] + 1)
	var st: PackedFloat64Array = start[i].slice(0, pi[i] + 1)
	p[pi[i]] = t
	st[pi[i]] = odo[i] - s2
	path[i] = p
	start[i] = st
	lc_old[i] = l
	lc_from[i] = st[pi[i]]
	var here := g.pos(l, s)                                    # as far as the two lanes really lie apart: with the width of the lanes it hopped up to 0.3 m sideways as it began
	var there_ := g.pos(t, s2)
	var way := g.dir(t, s2)
	lat0[i] = Vector2(here.x - there_.x, here.z - there_.z).dot(Vector2(-way.y, way.x))
	latq[i] = 0.0
	latq0[i] = 0.0
	latv[i] = maxf(v[i], SLOW_EGO if i == 0 else SLOW)
	latT[i] = rng.randf_range(3.4, 4.6) if i > 0 else clampf((rem - 8.0) / maxf(v[0], SLOW_EGO), 4.9, 6.8 - 1.2 * verve)      # with room ahead the Porsche takes the six seconds a calm driver takes
	stat.lane_changes += 1
	over.erase(i)


func _ahead(l: int, s: float, i: int) -> Vector2:
	var r := Vector2(1e9, 99.0)
	var o = occ.get(l)
	if o != null:
		for w in range(0, o.size(), 3):
			if o[w] != i and o[w + 1] > s and o[w + 2] - s < r.x:
				r = Vector2(o[w + 2] - s, v[o[w]])
	return r


# ------------------------------------------------------------------ guests: things on the road that the cast draws
var guests: Array = []                   # {x, z, yaw, speed, length, width, hazard}, set from outside
var _hazard := {}                        # lane -> [[from, to], ..]
var sight := 1e9                         # metres to a wreck somebody would look at


func _seat_guests() -> void:
	_hazard.clear()
	sight = 1e9
	for k in mini(guests.size(), GUESTS):
		var q: Dictionary = guests[k]
		if q.get("look", false) and q.ahead_m > -6.0:
			sight = minf(sight, maxf(q.ahead_m, 0.0))
		var i := CAP + k
		v[i] = 0.0 if q.get("hazard", false) else float(q.get("speed", 0.0))
		ln[i] = float(q.get("length", 4.6))
		wd[i] = float(q.get("width", 1.9))
		var at := Vector2(q.x, q.z)
		var h := Vector2(-sin(q.yaw), -cos(q.yaw))
		for e in g.edges_near(at.x, at.y, 14.0):
			for l in range(g.edge_lane0[e], g.edge_lane0[e] + g.edge_lanes[e]):
				var s := clampf(g.lane_len[l] * 0.5, 0.0, g.lane_len[l])
				for n in 12:                                      # walk to the nearest place on the lane
					var p := g.pos(l, s)
					var d := (at - Vector2(p.x, p.z)).dot(g.dir(l, s))
					if absf(d) < 0.3:
						break
					s = clampf(s + d, 0.0, g.lane_len[l])
				var p := g.pos(l, s)
				var t := g.dir(l, s)
				var r := at - Vector2(p.x, p.z)
				if absf(r.dot(t)) > ln[i] * 0.5 + 1.0 or (q.has("y") and absf(p.y - float(q.y)) > 3.0):
					continue
				var c := absf(h.dot(t))
				var half := (ln[i] * sqrt(maxf(1.0 - c * c, 0.0)) + wd[i] * c) * 0.5
				var along := (ln[i] * c + wd[i] * sqrt(maxf(1.0 - c * c, 0.0))) * 0.5
				var hz: bool = q.get("hazard", false)
				if absf(r.cross(t)) > half + (1.15 if hz else 0.95) or (not hz and h.dot(t) < 0.5):
					continue
				if not occ.has(l):
					occ[l] = []
				occ[l].append_array([i, s + along, s - along])
				if hz:
					if not _hazard.has(l):
						_hazard[l] = []
					_hazard[l].append([s - along, s + along])


## Metres to a standing obstacle on this lane, 1e9 when there is none ahead.
func _blocked(l: int, s: float) -> float:
	var d := 1e9
	for h in _hazard.get(l, []):
		if h[1] > s - 6.0:
			d = minf(d, maxf(h[0] - s, 0.0))
	return d


# ------------------------------------------------------------------ the kerb
## Spaces along a road where cars may stand: number of them (first one starts 14 m from the corner, 6.6 m each).
func spaces(e: int) -> int:
	if not bays.is_empty():
		return bays[e].size() / 2 if bays.has(e) else 0
	if not g.urban or g.edge_class[e] < 6 or g.edge_flags[e] & (Graph.HIGHWAY | Graph.TUNNEL | Graph.BRIDGE | Graph.PORTAL_IN | Graph.PORTAL_OUT) or g.edge_speed[e] > 15.0:
		return 0
	return clampi(int((g.edge_len[e] - 30.0) / 6.6), 0, 250)


## A space is taken or free by a rule fixed to the spot and the hour, unless a driver has changed it since.
func taken(e: int, n: int) -> bool:
	var k = kerb.get(e * 256 + n)
	if k != null and now - k[3] < 7200.0:
		return k[0]
	return Seeds.at(e, n, 31) < 0.93 and Seeds.at(e, n, 32 + int(hour / 3.0)) < fill


## Metres from the middle of the kerb lane to the middle of the space (negative: on the other side of a one-way street).
func kerb_off(e: int, n: int) -> float:
	return bays[e][n * 2 + 1] if bays.has(e) else g.lane_width[g.edge_lane0[e]] * 0.5 + KERB


func space_s(e: int, n: int) -> float:
	if bays.has(e):
		return bays[e][n * 2] + 2.4
	return 14.0 + 6.6 * n + 5.4


func _think_park(i: int) -> void:
	var l := lane_of(i)
	var e := g.lane_edge[l]
	if l != g.edge_lane0[e] or ln[i] > 5.6 or ln[i] < 3.0 or lc_dir[i] != 0 or not held[i].is_empty():
		return
	var s := s_of(i)
	for n in range(1, spaces(e)):
		var at := space_s(e, n)
		if at > s + 70.0 or at > g.lane_len[l] - 3.0:
			break
		if at < s + v[i] * v[i] / 2.4 + PULL + 2.0 or taken(e, n) or (taken(e, n - 1) and at - space_s(e, n - 1) < 9.0) or kerb_off(e, n) < 0.0 or kerb_off(e, n) > 4.0:
			continue
		for j in CAP:                                         # somebody else is already heading for it
			if on[j] == 1 and park[j] > 0.0 and absi(parked_at[j] - (e * 256 + n)) < 2:
				return
		park[i] = space_s(e, n)
		beside[i] = kerb_off(e, n)
		parked_at[i] = e * 256 + n
		var p: PackedInt32Array = path[i].slice(0, pi[i] + 1)
		path[i] = p
		start[i] = start[i].slice(0, pi[i] + 1)
		return


## One parked car near the Porsche drives off when the lane is clear.
func _think_leave() -> void:
	if _near.is_empty():
		return
	var e := _near[rng.randi() % _near.size()]
	var c := spaces(e)
	if c < 2:
		return
	var n := rng.randi() % c
	if not taken(e, n) or n < c - 1 and taken(e, n + 1) and space_s(e, n + 1) - space_s(e, n) < 9.0:
		return
	var l := g.edge_lane0[e]
	var s := space_s(e, n)
	if kerb_off(e, n) < 0.0 or kerb_off(e, n) > 4.0:
		return
	if s + PULL + 12.0 > g.lane_len[l]:
		return
	var o = occ.get(l)
	if o != null:
		for w in range(0, o.size(), 3):
			if o[w + 1] > s - 12.0 - v[o[w]] * 5.0 and o[w + 2] < s + 14.0:
				return
	for j in CAP:
		if on[j] == 0:
			continue
		if parked_at[j] / 256 == e and park[j] > 0.0:
			return
		var m: int = path[j].find(l)
		if m >= pi[j]:
			var d: float = start[j][m] + s - odo[j]
			if d > -14.0 and d < 14.0 + v[j] * (8.0 if j == 0 else 6.0):
				return
	var i := 1
	while i < CAP and on[i] == 1:
		i += 1
	if i == CAP:
		return
	var q := parked_look(e, n)
	place(i, q[0], l, s, 0.0)
	seed_of[i] = q[1]
	leave[i] = s
	beside[i] = kerb_off(e, n)
	kerb[e * 256 + n] = [false, "", 0, now, -1]
	stat.left_parking += 1
	if kerb.size() > 1500:
		for k in kerb.keys():
			if now - kerb[k][3] > 7200.0:
				kerb.erase(k)


func parked_look(e: int, n: int) -> Array:
	var k = kerb.get(e * 256 + n)
	if k != null and k[0] and now - k[3] < 7200.0:
		return [k[1], k[2]]
	var t: Dictionary = REGION.get(g.slug, REGION["miami"])
	if g.slug == "miami":                                     # rare ones by the street, everyday ones by the table
		var slot := int(hour / 3.0); var odd := Rare.parked(_klass(e), slot * 3.0 + 1.5, Seeds.at(e, n, 101 + slot), Seeds.at(e, n, 121 + slot))
		if odd != "": return [odd, int(Seeds.at(e, n, 60 + slot) * 2147483000.0)]
	var small := ["compact", "hatch", "sedan", "estate", "suv", "suv_large", "kei", "kei_van", "van", "exotic_gt"]
	var x := 0.0
	if g.slug == "miami": small.erase("exotic_gt")
	for q in small:
		x += t.get(q, 0.0)
	var u := Seeds.at(e, n, 33 + int(hour / 3.0)) * x
	for q in small:
		u -= t.get(q, 0.0)
		if u <= 0.0 and t.has(q):
			return [q, int(Seeds.at(e, n, 60 + int(hour / 3.0)) * 2147483000.0)]
	return ["sedan", 1]


## Parked cars within r metres: [stable id, kind, seed, Transform3D]. Ask about once a second.
func parked_near(at: Vector2, r: float) -> Array:
	var out := []
	for e in g.edges_near(at.x, at.y, r):
		for n in spaces(e):
			if not taken(e, n):
				continue
			var l := g.edge_lane0[e]
			var k := parked_look(e, n)
			var len_: float = KINDS[k[0]][0]
			var s := clampf(space_s(e, n) - len_ * 0.78, 0.0, g.lane_len[l])
			var q := g.pos(l, s)
			if Vector2(q.x, q.z).distance_to(at) > r:
				continue
			var t := g.dir(l, s)
			q += Vector3(-t.y, 0.0, t.x) * kerb_off(e, n) * (-1.0 if g.left else 1.0)
			out.append([e * 256 + n, k[0], k[1], Transform3D(Basis.looking_at(Vector3(t.x, 0, t.y), Vector3.UP), q)])
	return out


# ------------------------------------------------------------------ people on foot
func _leg(e: int) -> Dictionary:
	## The crossing at the end of approach e: its own lanes and, on a two-way road, those that leave beside it.
	if legs.has(e):
		return legs[e]
	var l := g.edge_lane0[e]
	var q := g.pos(l, g.lane_len[l])
	var h := g.dir(l, g.lane_len[l])
	var right := Vector2(-h.y, h.x) * (-1.0 if g.left else 1.0)
	var out := -1
	for x in g.edges_near(q.x, q.z, 25.0):
		var l2 := g.edge_lane0[x]
		var q2 := g.pos(l2, 0.0)
		var h2 := g.dir(l2, 0.0)
		var side := Vector2(q2.x - q.x, q2.z - q.z)
		if h2.dot(h) < -0.9 and absf(side.dot(h)) < 9.0 and side.dot(right) < -2.0 and side.dot(right) > -24.0 and absf(q2.y - q.y) < 2.0:
			out = x
	var from := Vector2(q.x, q.z) + h * 2.2 + right * 2.2
	var width := g.edge_lanes[e] * 3.3 + 1.0
	if out >= 0:
		var q3 := g.pos(g.edge_lane0[out], 0.0)
		width = absf(Vector2(q3.x - q.x, q3.z - q.z).dot(right)) + 4.4
	var into := PackedInt32Array()
	if out >= 0:
		for c in g.conn_to.size():
			if g.lane_edge[g.conn_to[c]] == out and g.conn_dir[c] == 0 and g.conn_tls[c] >= 0:
				into.append(c)
	legs[e] = {"out": out, "from": from, "to": from - right * width, "y": q.y, "width": width, "into": into}
	if legs.size() > 400:
		legs.erase(legs.keys()[0])
	return legs[e]


func _people() -> void:
	for k in ped.keys():
		if ped[k].t1 < now:
			ped.erase(k)
	if ped_rate <= 0.0:
		return
	var w := lane_of(0)
	if tick % 10 == 0:
		var seen := {}
		for m in range(pi[0], path[0].size()):               # junctions the Porsche is coming to: all their approaches
			var l: int = path[0][m]
			if l < g.nl and g.edge_flags[g.lane_edge[l]] & Graph.SIGNAL_END and start[0][m] - odo[0] < 120.0:
				seen[g.edge_j[g.lane_edge[l]]] = g.pos(l, g.lane_len[l])
		for j in seen:
			for e in g.edges_near(seen[j].x, seen[j].z, 40.0):
				if g.edge_j[e] != j or ped.has(e * 2 + 1) or not g.edge_flags[e] & Graph.SIGNAL_END or g.edge_flags[e] & (Graph.HIGHWAY | Graph.TUNNEL):
					continue
				if rng_ped.randf() > 0.10 * ped_rate:
					continue
				var leg := _leg(e)
				var dur: float = leg.width / 1.3 + 1.5
				var ok := true
				for l in range(g.edge_lane0[e], g.edge_lane0[e] + g.edge_lanes[e]):
					for c in range(g.lane_conn0[l], g.lane_conn0[l + 1]):
						if g.until_green(c, now) < dur + 0.5:
							ok = false
				for c in leg.into:
					if g.until_green(c, now) < dur + 0.5:
						ok = false
				if not ok or _on_crossing(e, leg.out):
					continue
				var grp := {"t0": now, "t1": now + dur, "from": leg.from, "to": leg.to, "y": leg.y, "n": 1 + int(rng_ped.randf() * 5.0 * ped_rate), "seed": rng_ped.randi(), "back": rng_ped.randf() < 0.5}
				ped[e * 2 + 1] = grp
				if leg.out >= 0:
					ped[int(leg.out) * 2] = grp
				stat.ped_groups += 1
	# crossings without lamps
	if w < g.nl or true:
		for m in range(pi[0], path[0].size()):
			var z = g.lane_xing.get(path[0][m])
			if z == null or start[0][m] - odo[0] > 150.0:
				continue
			for q in z:
				var x: int = q[1]
				var d: float = start[0][m] + q[0] - odo[0]
				if d < 25.0 or xwait.has(x):
					continue
				xwait[x] = {"t0": now + rng_ped.randf() * 6.0, "go": -1.0, "skip": rng_ped.randf() > 0.35 * ped_rate, "until": now + 120.0}
	for x in xwait.keys():
		var h: Dictionary = xwait[x]
		if h.until < now and h.go < 0.0 or (h.go > 0.0 and h.go + h.dur < now):
			if h.until < now:
				xwait.erase(x)
			continue
		if h.skip or h.go > 0.0 or now < h.t0:
			continue
		var n := g.xing0[x + 1] - g.xing0[x]
		var dur := n * 3.3 / 1.3 + 2.5
		var ok := true
		for q in range(g.xing0[x], g.xing0[x + 1]):
			for i in CAP:
				if on[i] == 0:
					continue
				var m: int = path[i].find(g.xing_lane[q])
				if m < 0:
					continue
				var d: float = start[i][m] + g.xing_s[q] - odo[i]
				if d < -ln[i] - 1.0 or d > 160.0:
					continue
				if d < 0.8 or (v[i] > 0.4 and d / v[i] < dur + 3.0):
					ok = false
		if ok:
			h.go = now
			h.dur = dur
			h["n"] = 1 + rng_ped.randi() % 3
			h["seed"] = rng_ped.randi()
			stat.ped_groups += 1


## How far along a turn a car may go before its nose, half its width to either side, is nearer than a metre to the line the people walk on. 4.6 m before the end is right only where they cross square: at an
## oblique crossing one walked through the corner of the Porsche (km 8.91).
var _halt := {}
func _before_people(turn: int, grp: Dictionary) -> float:
	if _halt.has(turn):
		return _halt[turn]
	var a: Vector2 = grp.from
	var b: Vector2 = grp.to
	var end := g.lane_len[turn]
	var s := 0.0
	while s < end - 4.6:
		var p := g.pos(turn, s)
		var h := g.dir(turn, s)
		var r := Vector2(-h.y, h.x)
		var near := 9.0
		for side: float in [-1.0, 0.0, 1.0]:
			var q := Vector2(p.x, p.z) + r * side
			near = minf(near, q.distance_to(Geometry2D.get_closest_point_to_segment(q, a, b)))
		if near < 1.3:
			break
		s += 0.4
	_halt[turn] = maxf(minf(s, end - 4.6), minf(1.0, end - 4.6))
	return _halt[turn]


func _on_crossing(e: int, out: int) -> bool:
	for l in range(g.edge_lane0[e], g.edge_lane0[e] + g.edge_lanes[e]):
		for c in range(g.lane_conn0[l], g.lane_conn0[l + 1]):
			if resv.has(c) or occ.has(c + g.nl):
				return true
	if out >= 0:
		for l in range(g.edge_lane0[out], g.edge_lane0[out] + g.edge_lanes[out]):
			var o = occ.get(l)
			if o != null:
				for w in range(0, o.size(), 3):
					if o[w + 2] < 1.0:
						return true
			for j in CAP:
				if on[j] == 1 and path[j][pi[j]] >= g.nl and g.conn_to[path[j][pi[j]] - g.nl] == l and s_of(j) > g.lane_len[path[j][pi[j]]] - 5.5 - v[j]:
					return true
	return false


func _xing_wall(l: int, off: float, s: float, vi: float) -> float:
	for q in g.lane_xing[l]:
		var h = xwait.get(q[1])
		if h == null or h.skip or now < h.t0 or q[0] < s:
			continue
		var d: float = off + q[0] - 3.2
		if h.go > 0.0:
			if now < h.go + h.dur and d > -1.5:
				return maxf(d, 0.05)
		elif d > vi * vi / (4.0 * mu) + 1.0:
			return d
	return 1e9


# ------------------------------------------------------------------ who is there
func ego_xy() -> Vector2:
	var q := g.pos(lane_of(0), s_of(0))
	return Vector2(q.x, q.z)


## Could the chase camera see a car here? Wide cone with margin, everything near the Porsche counts, side streets behind the
## street wall of a built-up downtown block do not.
func visible_from(q: Vector2, at: Vector2, h: Vector2, town: bool) -> bool:
	var d := q - at
	var r := d.length()
	if r < 55.0:
		return true
	var fwd := d.dot(h)
	if fwd < r * 0.80:                                       # outside +-37 degrees; the lens shows +-28
		return false
	if town and absf(d.cross(h)) > 48.0 and fwd > 50.0:
		return false
	return r < visible_range


func _populate() -> void:
	var at := ego_xy()
	var h := g.dir(lane_of(0), s_of(0))
	var town := g.urban and (g.edge_flags[g.edge_of(lane_of(0))] & Graph.DOWNTOWN) > 0
	var h2 := h                                               # where the camera will look in two seconds
	for m in range(pi[0], path[0].size()):
		var d: float = odo[0] + v[0] * 2.0 + 12.0 - start[0][m]
		if d >= 0.0 and d < g.lane_len[path[0][m]]:
			h2 = g.dir(path[0][m], d)
			town = town and (g.edge_flags[g.edge_of(path[0][m])] & Graph.DOWNTOWN) > 0
	town = town and h.dot(h2) > 0.985
	var count := 0
	var rim := visible_range + 150.0
	for i in range(1, CAP):
		if on[i] == 0:
			continue
		count += 1
		var q := g.pos(lane_of(i), s_of(i))
		var xy := Vector2(q.x, q.z)
		var r := xy.distance_to(at)
		far[i] = 1 if r > 140.0 else 0
		if i < _off_eye.size(): _off_eye[i] = r
		if still[0] > 180.0 and still[i] > 150.0 and lane_of(i) >= g.nl:      # last resort against a knot nobody gets out of: longer than any red light, and it stands in the junction. Better one car gone in sight than a street shut for good
			stat["cleared"] = stat.get("cleared", 0) + 1
			remove(i)
			count -= 1
			continue
		if r < 60.0:
			continue
		var seen := visible_from(xy, at, h, town) or visible_from(xy, at, h2, town)
		if not seen and (r > rim or (r > 260.0 and count > target) or still[i] > 150.0 or (r > 380.0 and (xy - at).dot(h) < 0.0)):
			if still[i] > 150.0:
				stat.towed += 1
			remove(i)
			count -= 1
	if count >= target:
		return
	if at.distance_to(_near_at) > 60.0:
		_near_at = at
		_near = g.edges_near(at.x, at.y, rim - 100.0)
		_near_w.resize(_near.size())
		var t := 0.0
		var mine := {}                                        # the streets the Porsche is on or comes to next: cars belong there first, both ways
		for m in range(ridx, mini(route.size(), ridx + 14)):
			mine[g.edge_name[route[m]]] = true
		for k in _near.size():
			var e := _near[k]
			var c := g.edge_class[e]
			t += 0.0 if g.edge_flags[e] & (Graph.PORTAL_IN | Graph.PORTAL_OUT) else g.edge_len[e] * g.edge_lanes[e] * (1.6 if c < 4 else 1.0 if c < 10 else 0.25) * (1.0 if not g.urban else (3.0 if g.edge_name[e] >= 0 and mine.has(g.edge_name[e]) else 1.0) * remap(clampf(_off(e, at), 150.0, 450.0), 150.0, 450.0, 4.0, 1.0))      # in town rather near than far: round the corner, not a kilometre away
			_near_w[k] = t
	if _near.is_empty() or _near_w[_near.size() - 1] <= 0.0:
		return
	for n in 4:
		var e := _near[mini(_near_w.bsearch(rng.randf() * _near_w[_near.size() - 1]), _near.size() - 1)]
		var l := g.edge_lane0[e] + rng.randi() % g.edge_lanes[e]
		if g.lane_len[l] < 12.0:
			continue
		if thin > 0.0 and route.find(e, ridx) >= 0 and rng.randf() < thin:
			continue
		var s := rng.randf_range(8.5, g.lane_len[l] - 2.0)
		var q := g.pos(l, s)
		var xy := Vector2(q.x, q.z)
		if xy.distance_to(at) > rim or ((visible_from(xy, at, h, town) or visible_from(xy, at, h2, town)) and not (hidden_fill and xy.distance_to(at) > 60.0)):
			continue
		var i := 1
		while i < CAP and on[i] == 1:
			i += 1
		if i == CAP:
			return
		var k: String = _draw_kind(e)
		var sp := minf(g.lane_speed[l], g.comfort(l, s)) * 0.7 * pace
		sp = minf(sp, sqrt(2.0 * 1.5 * mu * maxf(g.lane_len[l] - s - 2.0, 0.0)))
		if s < KINDS[k][0] + 0.5:
			continue
		var ok := true
		for x in range(0, CAP):                               # live positions, not the table of the last tick
			if on[x] == 1:
				var qx := g.pos(lane_of(x), s_of(x))
				var dd := Vector2(qx.x, qx.z).distance_to(xy)
				if dd < 16.0 + (sp + v[x]) * 1.6 and absf(qx.y - q.y) < 4.0:
					ok = false
					break
		if not ok:
			continue
		place(i, k, l, s, sp)
		stat.spawn += 1
		count += 1
		if count >= target:
			return


func _off(e: int, at: Vector2) -> float:
	var q := g.pos(g.edge_lane0[e], g.edge_len[e] * 0.5)
	return at.distance_to(Vector2(q.x, q.z))


func _draw_kind(e: int) -> String:
	var t: Dictionary = REGION.get(g.slug, REGION["miami"])
	var w := PackedFloat32Array()
	for k in t:
		var x: float = t[k]
		if (k == "city_bus" or k == "coach" or k == "box_truck" or k == "limo") and (g.edge_class[e] >= 10 or g.edge_speed[e] > 25.0):
			x *= 0.1
		if k == "scooter" and g.edge_speed[e] > 17.0:
			x = 0.0
		if g.slug == "miami" and Rare.KINDS.has(k):
			x *= Rare.times(_klass(e), hour)
		w.append(x)
	return t.keys()[Seeds.pick(rng, w)]


var _klass_of := {}
func _klass(e: int) -> String:                                # kind of street, looked up once per road name
	var n: int = g.edge_name[e]
	if not _klass_of.has(n):
		_klass_of[n] = Rare.Busy.street_class(g.names[n])
	return _klass_of[n]


## Pose for drawing at `u` (0..1) between the last two ticks: position of the middle of the rear axle on the road, and yaw (Godot, -Z forward).
## Where its nose is drawn between two ticks. It ends each tick exactly where the vehicle is: one that was held at a line or taken back from a touch
## (_undo) was drawn up to v / 20 metres past that place, into what it must not touch, and hopped back with the next tick.
func shown(i: int, u: float) -> float:
	var by := (v0[i] + v[i]) * 0.5 * DT
	var rest: float = odo[i] - odo0[i] - by
	return odo0[i] + (v0[i] * u + (v[i] - v0[i]) * u * u * 0.5) * DT + (rest * u if absf(rest) < 1.0 else 0.0)


func pose(i: int, u: float) -> Transform3D:
	drawn_at = u
	var o := shown(i, u)
	nose_at = o
	var wb := ln[i] * 0.58
	var f := _at(i, o - ln[i] * 0.2)
	var r := _at(i, o - ln[i] * 0.2 - wb)
	drawn_at = -1.0
	nose_at = -1.0
	var d := f - r
	if d.length() < 0.1:
		return Transform3D(Basis(), r)
	return Transform3D(Basis.looking_at(d.normalized(), Vector3.UP), r)


func _at(i: int, o: float) -> Vector3:
	var st: PackedFloat64Array = start[i]
	var k := st.size() - 1
	while k > 0 and st[k] > o:
		k -= 1
	var l: int = path[i][k]
	var s: float = o - st[k]
	var q := g.pos(l, s)
	var c := latq[i] if drawn_at < 0.0 else lerpf(latq0[i], latq[i], drawn_at)
	if c < 1.0:                                               # a way over the road, not a body pushed sideways: its nose is further along that way than its tail, so it points where it goes
		c = clampf(c + (o - (odo[i] if nose_at < 0.0 else nose_at) + ln[i] * 0.5) / (latT[i] * latv[i]) * minf(1.0, 4.0 * minf(c, 1.0 - c)), 0.0, 1.0)
		var y := lat0[i] * (1.0 - c * c * c * (10.0 - 15.0 * c + 6.0 * c * c))
		if st[k] + 0.01 >= lc_from[i]:
			var t := (g.dir(l, s - 2.0) + g.dir(l, s - 1.0) + g.dir(l, s) + g.dir(l, s + 1.0) + g.dir(l, s + 2.0)).normalized()      # smooth: at each corner of a bent lane it hopped 0.1 m
			q += Vector3(-t.y, 0.0, t.x) * y
	if park[i] > 0.0 or leave[i] > 0.0:
		if k == pi[i]:
			var x := clampf((s - park[i] + PULL + ln[i] * 0.2) / PULL, 0.0, 1.0) if park[i] > 0.0 else 1.0 - clampf((s - leave[i] + ln[i] * 0.2) / PULL, 0.0, 1.0)
			var t := g.dir(l, s)
			q += Vector3(-t.y, 0.0, t.x) * beside[i] * x * x * (3.0 - 2.0 * x) * (-1.0 if g.left else 1.0)
	return q


func lateral(i: int) -> float:
	var x := latq[i]
	return 0.0 if x >= 1.0 else lat0[i] * (1.0 - x * x * x * (10.0 - 15.0 * x + 6.0 * x * x))
