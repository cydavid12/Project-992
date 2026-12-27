class_name CastCrash extends Node3D
## An accident of other cars, live. It looks for real traffic in the right constellation, works the whole course out on a worker thread (crash_plan.gd), takes exactly those cars over
## where they are and plays it. Nothing appears in view; the Porsche's lane stays free by construction. Afterwards: crumbs, rubber, coolant, hazard lights, a queue, people beside their
## cars, and police with a recovery lorry in the scenes that begin with the aftermath. One scene at a time; used by events.gd ("do": "wreck").
signal struck(place: Vector3, change: float, kind: String)      ## for the sound: place relative to the drawing origin, change of speed in m/s, "car" or the solid thing's kind
const LEAD := 0.8                        # seconds between the look at the traffic and the start: time for the thread
const FAR := 640.0
const BRING := 315.0                     # own cars are set on the road at least so far away: 17 points wide, among others
const SEEN := 128.0                      # farther off a car is less than 40 of 2940 points wide: the blow has to come nearer than that, or as near as our speed allows
const NEEDS_LANES := {"rear": 1, "touch": 2, "spin": 1, "shed": 1}
const KINDS := {"compact": [4.08, 1.80], "hatch": [4.08, 1.82], "sedan": [4.72, 1.86], "sedan_old": [4.60, 1.76], "estate": [4.74, 1.86], "suv": [4.64, 1.91], "suv_large": [4.92, 1.97], "pickup": [5.50, 1.95], "van": [6.0, 2.06], "delivery_van": [6.0, 2.06], "box_truck": [7.52, 2.32], "city_bus": [12.0, 2.55], "coach": [12.0, 2.55], "taxi_yellow": [4.72, 1.86], "taxi_suv": [4.64, 1.91], "exotic_mid": [4.38, 2.12], "exotic_gt": [4.38, 2.12]}      # as the models are (vehicle/assets/traffic)
const ROAD := ["car", "crash", "folk", "ride", "cross", "meet"]      # moments that need the same street
var ev: CastEvents
var stories: Array = ["rear"]
var after := false                       # begins when it has long happened
var plan: CrashPlan
var line: CrashLine
var state := "look"
var why := ""
var clock := 0.0
var t := -1.0                            # seconds of the course
var seed_ := 1
var cars: Array[TrafficCar] = []
var _start := 0.0
var _ask := 0.0
var _job := -1
var _d := {}
var _off: Array = []                     # what the real car was away from the worked-out one when it was taken over: fades in 1.5 s
var _anchor := Vector3.ZERO
var _told := {}
var _bits: MultiMeshInstance3D; var _sparks: MultiMeshInstance3D; var _marks: MeshInstance3D; var _smoke: Array = []; var _steam: GPUParticles3D; var _bumper: MeshInstance3D; var _bump := {}; var _boxes: CrashParts.Boxes
var _cop: TrafficCar; var _cop_bar: MeshInstance3D; var _cop_at := Vector3.ZERO; var _lorry: TrafficCar; var _lorry_bar: MeshInstance3D; var _deck: Node3D; var _tow := {}; var _folk := false
var _zone := Vector2.ZERO                # metres ahead between which the lanes of the crash meet no junction
var _turn := 0                           # which place is asked next
var _until := PackedFloat32Array()       # for each car: when the traffic gets it back, INF for a wreck
var _gone := PackedByteArray()           # 1: given back, drawn once more; 2: not ours any more
var _rubber: Array = []                  # the mesh of the tyre marks, from the worker thread
var _todo: Array[Callable] = []          # what is still to be built, one a picture while everybody still drives
var _stuck := 0.0; var _off_we_go := 0.0; var _limp := 0.0; var _limp_v := 0.0
var _walk: Array = []                    # drivers on their way from the door to the kerb
var times := {"look": [], "ready": [], "begin": [], "play": []}      # milliseconds of each picture, for the tests

func setup(e: CastEvents, s: Dictionary) -> void: ev = e; stories = String(s.story).split("|"); after = s.get("after", false); seed_ = int(s.e.seed); visible = false; name = "Crash"

func _exit_tree() -> void:
	if _job >= 0: WorkerThreadPool.wait_for_task_completion(_job); _job = -1
	if ev and ev.people: ev.people.still = ev.people.still.filter(func(q: Dictionary) -> bool: return not String(q.key).begins_with("crash"))

## False when it is over or finds no place in five minutes: then the turn goes back and is offered again on the next stretch with room.
func run(delta: float, traffic: Array) -> bool:
	var was := state; var u := Time.get_ticks_usec(); var on := _run(delta, traffic); var ms := (Time.get_ticks_usec() - u) / 1000.0
	(times["begin" if was != state and state == "play" else "ready" if was == "plan" else was] as Array).append(ms); return on
func _run(delta: float, traffic: Array) -> bool:
	clock += delta
	match state:
		"look":
			if clock > 300.0: why = "no fitting traffic in 5 minutes"; return false
			_ask -= delta
			if _ask <= 0.0 or _step > 0:
				if _step == 0: _ask = 0.35
				why = _seek(traffic)
		"plan":
			_prepare()
			if WorkerThreadPool.is_task_completed(_job): WorkerThreadPool.wait_for_task_completion(_job); _job = -1; _judge()
		"ready":
			if cars.size() < _d.cars.size(): _prepare()
			elif not _todo.is_empty(): (_todo.pop_front() as Callable).call()
			if clock >= _start and (cars.size() == _d.cars.size() and _todo.is_empty() or clock > _start + 1.5): _begin(traffic)
		"play": return _play(delta)
	return true

# ---------------------------------------------------------------- the place and the cars
## Metres along lane l nearest to p, found by walking there from its middle as the traffic does it: a causeway has lanes of a kilometre.
static func _nearest(g: Object, l: int, p: Vector3) -> float:
	var s: float = g.lane_len[l] * 0.5
	for n in 12:
		var o: Vector3 = g.pos(l, s); var d := Vector2(p.x - o.x, p.z - o.z).dot(g.dir(l, s)); s = clampf(s + d, 0.0, g.lane_len[l])
		if absf(d) < 0.3: break
	return s

## Sideways places of the lanes in one direction s metres ahead: only those on one side of us, the nearest first. y: how much higher than our way.
func _lanes(s: float, sense: float) -> Array:
	var g: Object = ev.ctx.graph; var out := []
	if g == null: return out
	var q := line.along(s); var p: Vector3 = q[0]; var fwd := Vector2(-sin(q[1]), -cos(q[1])); var right := Vector2(-fwd.y, fwd.x)
	for e: int in g.edges_near(p.x, p.z, 26.0):
		var l0: int = g.edge_lane0[e]
		for l in range(l0, l0 + g.edge_lanes[e]):
			var u := _nearest(g, l, p); var x: Vector3 = g.pos(l, u); var v := Vector2(x.x - p.x, x.z - p.z); var side := v.dot(right); var hit := Vector2.ZERO
			if absf(v.dot(fwd)) < 1.5 and absf(x.y - p.y) < 2.0 and (g.dir(l, u) as Vector2).dot(fwd) * sense > 0.97 and absf(side) > 2.7 and absf(side) < 25.0: hit = Vector2(side, x.y - p.y)
			if hit != Vector2.ZERO and not out.any(func(o: Vector2) -> bool: return absf(o.x - hit.x) < 1.0): out.append(hit)
	out.sort_custom(func(a: Vector2, b: Vector2) -> bool: return absf(a.x) < absf(b.x)); return out

## The same lanes along a whole stretch, or nothing.
func _steady(a: float, b: float, sense: float) -> Array:
	var first := _lanes((a + b) * 0.5, sense)
	for s in [a, b]:
		var l := _lanes(s, sense); first = first.filter(func(q: Vector2) -> bool: return l.any(func(o: Vector2) -> bool: return absf(o.x - q.x) < 0.45))
	if first.is_empty(): return first
	var side := signf(first[0].x); return first.filter(func(q: Vector2) -> bool: return signf(q.x) == side)

## Metres ahead (from, to) without a junction or a crosswalk round the lane that lies `side` beside our way at s: along its road and over plain joints. Nobody who is taken over
## can run a red lamp or hit somebody who crosses.
func _between_junctions(s: float, side: float, sense: float) -> Vector2:
	var g: Object = ev.ctx.graph
	if not "conn_foe0" in g: return Vector2(0.0, FAR)                # test road
	var q := line.along(s); var p: Vector3 = (q[0] as Vector3) + Vector3(cos(q[1]), 0, -sin(q[1])) * side; var e := -1; var d := 1.6; var first := [0, 0.0]
	for x: int in g.edges_near(p.x, p.z, 12.0):
		for l in range(g.edge_lane0[x], g.edge_lane0[x] + g.edge_lanes[x]):
			var u := _nearest(g, l, p); var o: Vector3 = g.pos(l, u); var w := Vector2(o.x - p.x, o.z - p.z).length()
			if w < d and absf(o.y - p.y) < 2.5 and (g.dir(l, u) as Vector2).dot(Vector2(-sin(q[1]), -cos(q[1]))) * sense > 0.9: d = w; e = x; first = [l, u]
	if e < 0: return Vector2.ZERO
	var back := [e]; var on := [e]
	for k in 10:
		var n := _plain(g, on[-1])
		if n < 0 or n == e: break
		on.append(n)
	for k in 10:
		var o: Vector3 = g.pos(g.edge_lane0[back[-1]], 0.0); var from := -1
		for x: int in g.edges_near(o.x, o.z, 30.0): if x != back[-1] and _plain(g, x) == back[-1]: from = x; break
		if from < 0 or from == e: break
		back.append(from)
	var s0 := _follow(g, back, first, side, s, -1.0); var s1 := _follow(g, on, first, side, s, 1.0); return Vector2(minf(s0, s1) + 7.0, maxf(s0, s1) - 7.0)

## Metres along our way up to which these roads, one after the other, run beside it: to the last one's end or a crosswalk, or to where they turn away from us. to: 1 with the traffic, -1 against it.
## A causeway has lanes of kilometres: looking only at their far end, which lies round a bend, had closed half of it.
func _follow(g: Object, roads: Array, first: Array, side: float, s: float, to: float) -> float:
	var out := s
	for e: int in roads:
		var here_: bool = e == roads[0]; var l: int = first[0] if here_ else g.edge_lane0[e]; var long: float = g.lane_len[l]; var end := long if to > 0.0 else 0.0; var u: float = first[1] if here_ else long - end
		if to > 0.0: for k in range(g.edge_lane0[e], g.edge_lane0[e] + g.edge_lanes[e]): for q: Array in g.lane_xing.get(k, []): if float(q[0]) - 3.0 < end and (not here_ or float(q[0]) > u): end = float(q[0]) - 3.0      # a crosswalk
		while true:
			var o: Vector3 = g.pos(l, clampf(u, 0.0, long)); var at := line.local(o.x, o.z, Vector2(o.x - ev.ctx.x, o.z - ev.ctx.z).length()); var here: float = -at[1]
			if here < 1.0: return 0.0                                   # past us: what lies behind does not matter
			if absf(at[0] - side) > 9.0 or here > FAR - 8.0: return out
			out = here
			if u == end: break
			u = minf(u + 12.0, end) if to > 0.0 else maxf(u - 12.0, end)
		if to > 0.0 and end < long: return out
	return out

## The road that follows road e when nothing else meets, leaves or crosses there, or -1.
func _plain(g: Object, e: int) -> int:
	if g.edge_flags[e] & 2048: return -1                             # lamps
	var to := -1
	for l in range(g.edge_lane0[e], g.edge_lane0[e] + g.edge_lanes[e]):
		if g.lane_xing.has(l): return -1
		for c in range(g.lane_conn0[l], g.lane_conn0[l + 1]):
			var n: int = g.lane_edge[g.conn_to[c]]
			if to >= 0 and n != to or g.conn_foe0[c + 1] > g.conn_foe0[c] or absi(g.conn_dir[c]) > 0 and g.lane_len[g.nl + c] > 12.0: return -1
			to = n
	return to

## The look round for a place, in steps of one a picture so that none of them is felt: three times a second another place and direction ahead.
var _veer := 0.0; var _step := 0; var _reach := 0.0; var _ahead := 0.0; var _sense := 1.0; var _found: Array = []
func _seek(traffic: Array) -> String:
	var k := _step; _step = 0
	match k:
		0:
			for q: Dictionary in ev._on.values(): if q.do in ROAD: return "another moment is on the road"
			var c: Dictionary = ev.ctx; var dir: Object = c.get("director")
			if c.graph == null or dir == null: return "no road graph"
			var w: PackedFloat64Array = dir.route_ahead(FAR, 4.0); line = CrashLine.new(); line.p.append(Vector3(c.x, c.y, c.z))
			for i in w.size() / 3: line.p.append(Vector3(w[i * 3], w[i * 3 + 1], w[i * 3 + 2]))
			_reach = (line.p.size() - 1) * 4.0; _veer = 0.0
			for i in range(2, line.p.size() - 1):                                  # up to the first corner or change of lane
				var a := line.p[i] - line.p[i - 1]; var b := line.p[i + 1] - line.p[i]
				if absf(Vector2(a.x, a.z).angle_to(Vector2(b.x, b.z))) > 0.05:
					_reach = i * 4.0; var ahead := Vector2(a.x, a.z).normalized(); var aside := ahead.cross(Vector2(b.x, b.z)); _veer = signf(aside) if absf(aside) > 1.5 else 0.0; break      # we shall change lanes there, to that side
			_turn += 1; _ahead = [120.0, 190.0, 280.0, 380.0][_turn % 4]; _sense = 1.0 if (_turn / 4) % 2 == 0 else -1.0
			if after: _ahead = 390.0; _sense = 1.0 if _turn % 2 == 0 else -1.0
			if _ahead > _reach - (70.0 if after else 30.0): return "no straight road"
		1:
			_found = _lanes(_ahead, _sense)
			if _found.is_empty(): return "no lanes beside ours"
			_wide = _sense < 0.0 and absf(_found[0].x) > 9.0
			if clock < 150.0 and not after and _room() > SEEN - 8.0: return "we are too fast to see it from near"
			if _sense > 0.0 and _veer != 0.0 and signf(_found[0].x) == _veer: return "we need that lane ourselves"
		2:
			_zone = _between_junctions(_ahead, _found[0].x, _sense); _zone = Vector2(maxf(_zone.x, 30.0), minf(_zone.y, _reach))
			if _zone.y - _zone.x < 130.0 or after and (_zone.x > 352.0 or _zone.y < 448.0): return "junctions too near"
		3:
			if not after and (_turn / 8) % 3 > 0: _zone.y = minf(_zone.y, 370.0 if (_turn / 8) % 3 == 1 else 300.0); if _sense < 0.0: _zone.x = maxf(_zone.x, 60.0)      # lanes that run beside ours for a shorter piece will do as well
			var side := signf(_found[0].x); _found = _steady(340.0, 440.0, _sense) if after else _steady(_zone.x + 5.0, minf(_zone.y - 5.0, 460.0), _sense)
			if _found.is_empty() or signf(_found[0].x) != side: return "the lanes change"
		4:
			return _seek_after(traffic) if after else _choose(traffic)
	_step = k + 1; return why

func _choose(traffic: Array) -> String:
	var seen := _near(traffic); var no := "no cars in the right places"
	for story: String in stories:
		if _found.size() < NEEDS_LANES[story] or story == "shed" and absf(_found[0].x) < 3.0: continue
		var pick := _pick(story, seen, _found, _sense, _reach)
		if pick.is_empty() and clock > 6.0 and _sense < 0.0 and _zone.y > BRING + 35.0 and _zone.x < 140.0: pick = _bring(story, _found, seen)
		if pick.is_empty(): continue
		no = _order(story, pick, _found, _sense, seen, _reach)
		if no == "": return ""
	return no

## Cars of the director in front of us, as places on the way.
func _near(traffic: Array) -> Array:
	var c: Dictionary = ev.ctx; var out := []; line.mid = 0.0; line.dirn = 1.0
	for q: Dictionary in traffic:
		var v := Vector2(q.x - c.x, q.z - c.z)
		if v.dot(c.fwd) < 15.0 or v.length() > FAR: continue
		var l := line.local(q.x, q.z, v.length()); var s: float = -l[1]; var a := line.along(s)
		if absf((a[0] as Vector3).y - float(q.y)) > 3.0: continue
		var k := cos(float(q.yaw) - float(a[1])); out.append({"q": q, "s": s, "side": l[0], "sense": 1.0 if k > 0.0 else -1.0, "straight": absf(k) > 0.997, "v": float(q.speed)})
	return out

func _pick(story: String, seen: Array, lanes: Array, sense: float, reach: float) -> Array:
	var far := minf(reach - 60.0, 420.0 if sense < 0.0 else 250.0); var near := 45.0 if sense > 0.0 else 130.0; var by := []
	for l: Vector2 in lanes: var row := seen.filter(func(q: Dictionary) -> bool: return q.sense == sense and q.straight and absf(q.side - l.x) < 0.5 and q.s > maxf(near, _zone.x) and q.s < minf(far, _zone.y) and q.v > 7.0 and CrashPlan.MASS.has(q.q.kind)); row.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return a.s * sense > b.s * sense); by.append(row)      # the one in front first
	var small := func(q: Dictionary) -> bool: return CrashPlan.MASS[q.q.kind] < 4000.0
	match story:
		"rear":
			for row: Array in by:
				for i in row.size() - 1: var d := absf(row[i].s - row[i + 1].s); if d > 9.0 and d < 80.0 and small.call(row[i + 1]): return [row[i + 1], row[i]]
		"touch":
			for i in lanes.size() - 1:
				if absf(lanes[i].x - lanes[i + 1].x) > 4.4: continue
				for a: Dictionary in by[i]: for b: Dictionary in by[i + 1]: if small.call(a) and absf(a.s - b.s) < 24.0 and absf(a.v - b.v) < 6.0: return [a, b]
		"spin":
			for want: bool in [true, false]: for row: Array in by: for a: Dictionary in row: if small.call(a) and String(a.q.kind).begins_with("exotic") == want and a.v > 9.0 and a.v < 24.0 and (want or a.q.kind in ["sedan", "compact", "hatch"]): return [a]
		"shed":
			for row: Array in by: for a: Dictionary in row: if a.q.kind == "box_truck": return [a]
	return []

## Without fitting traffic: cars of our own, set on the road so far away that they are a few points in the picture.
func _bring(story: String, lanes: Array, seen: Array) -> Array:
	var l: Vector2 = lanes[0]; var r := RandomNumberGenerator.new(); r.seed = seed_; var at := clampf(_zone.y - 35.0, BRING, 430.0); var v := clampf(_limit(at, l.x) * 0.9, 9.0, 24.0)
	for q: Dictionary in seen: if q.sense < 0.0 and q.s > at - 32.0 and q.s < at + 57.0 and (absf(q.side - l.x) < 2.2 or story == "touch" and absf(q.side - (lanes[1] as Vector2).x) < 2.2): return []      # only their own lanes have to be free there
	var one := func(kind: String, s: float, lane: Vector2) -> Dictionary: var id := r.randi() & 0x7fffffff; return {"q": {"id": id, "seed": id, "kind": kind, "yaw": 0.0}, "s": s, "side": lane.x, "sense": -1.0, "straight": true, "v": v, "own": true}
	var usual := ["sedan", "suv", "suv", "suv_large", "hatch", "compact"]
	match story:
		"rear": return [one.call(usual[r.randi() % 6], at + 25.0, l), one.call(usual[r.randi() % 6], at, l)]
		"touch": return [one.call(usual[r.randi() % 6], at + 7.0, l), one.call(usual[r.randi() % 6], at, lanes[1])]
		"spin": return [one.call("exotic_mid" if r.randf() < 0.5 else "exotic_gt", at, l)]
	return [one.call("box_truck", at, l)]

func _limit(s: float, side: float) -> float:
	var g: Object = ev.ctx.graph; var a := line.along(s); var p: Vector3 = a[0]; var best := 14.0; var d := 6.0
	for e: int in g.edges_near(p.x, p.z, 20.0):
		for l in range(g.edge_lane0[e], g.edge_lane0[e] + g.edge_lanes[e]): var q: Vector3 = g.pos(l, g.lane_len[l] * 0.5); var u := absf(Vector2(q.x - p.x, q.z - p.z).length() - absf(side)); if u < d: d = u; best = g.lane_speed[l]
	return best

func _order(story: String, pick: Array, lanes: Array, sense: float, seen: Array, reach: float) -> String:
	var c: Dictionary = ev.ctx; var lead: Dictionary = pick[-1]; line.dirn = sense; line.mid = lead.s + sense * lead.v * LEAD; line.lift = PackedVector2Array(lanes.map(func(q: Vector2) -> Vector2: return Vector2(absf(q.x), q.y))); var list := []; _d = {"ids": [], "own": []}; var roles := ["a", "b"]; var last := 0.0
	for k in pick.size() + seen.size():
		var q: Dictionary = pick[k] if k < pick.size() else seen[k - pick.size()]; var role: String = roles[k] if k < pick.size() else "by"
		if role == "by" and pick.any(func(o: Dictionary) -> bool: return o.q.id == q.q.id): continue
		var z: float = (line.mid - (q.s + sense * q.v * LEAD)) * sense; var x: float = q.side * sense; last = maxf(last, z) if role != "by" else last
		if role == "by":
			if q.sense != sense or signf(q.side) != signf(lanes[0].x) or z > last + 80.0 or z < -26.0 or q.s < _zone.x or q.s > _zone.y: continue
			if not q.straight: return "somebody is changing lanes there"      # who drives straight on in another lane simply comes along in it
		if not KINDS.has(q.q.kind): return "a two-wheeler is too near"           # nobody gets hurt
		if list.size() >= CrashPlan.MOST: return "too many cars at once"
		list.append({"id": q.q.id, "seed": q.q.seed, "kind": q.q.kind, "role": role, "x": x, "z": z, "yaw": wrapf(float(q.q.yaw) - float(line.along(q.s)[1]) - (0.0 if sense > 0.0 else PI), -PI, PI) if not q.get("own", false) else 0.0, "speed": q.v, "length": KINDS[q.q.kind][0], "width": KINDS[q.q.kind][1], "lane": x}); _d.own.append(q.get("own", false))
	for q: Dictionary in list:                                                  # the road goes as far as the outermost lane somebody drives in
		var out := float(q.lane) * sense; if q.role == "by" and absf(out) > absf((lanes[-1] as Vector2).x) + 1.5: lanes = lanes + [Vector2(out, (lanes[-1] as Vector2).y)]
	var est: float = {"rear": 3.5, "touch": 3.5, "spin": 1.2, "shed": 1.0}[story]; var wait := 0.0
	if sense < 0.0: wait = maxf(0.0, (line.mid - maxf(maxf(98.0, c.speed * 4.4), _room() + 5.0)) / maxf(lead.v + c.speed, 1.0) - est)
	else:                                                                      # we come up to them first
		var goal := maxf(100.0, _room() + 15.0); var gains: float = c.speed - lead.v
		if lead.s > goal + 25.0: wait = (lead.s - goal) / maxf(gains, 0.01); if wait > 12.0: return "too far ahead and as fast as we are"
	if story == "rear": wait = maxf(wait, (absf(pick[0].s - lead.s) - 44.0) / 3.0)      # time to close up
	if sense > 0.0 and line.mid + lead.v * (est + wait + 3.0) + 40.0 > reach: return "the road bends too soon"
	return _send(story, list, lanes, wait)

func _send(story: String, list: Array, lanes: Array, wait: float) -> String:
	var c: Dictionary = ev.ctx; var kerb := _kerb(lanes)
	if kerb < 1.2: return "no room at the kerb"
	var solid: Object = _solids(lanes); var wet := clampf(float(c.wetness), 0.0, 1.0); var far := absf((lanes[-1] as Vector2).x)
	_d.merge({"story": story, "cars": list, "grip": lerpf(0.86, 0.58, wet) if story != "spin" else lerpf(0.78, 0.55, wet), "outer": far + kerb, "solids": solid, "line": line, "wait": wait}, true)
	plan = null; state = "plan"; _start = clock + LEAD; var d := _d; var sd := hash([seed_, int(clock * 10.0)]); _job = WorkerThreadPool.add_task(_think.bind(d, sd)); return ""

## On the worker thread: the course, and what its tyres leave on the road.
func _think(d: Dictionary, sd: int) -> void:
	var p := CrashPlan.make(d, sd)
	if p and p.refused == "": var last := p.at(0, p.seconds()); _anchor = line.world(last[0], last[1])[0]; _rubber = CrashParts.rubber(p, _here)
	plan = p

## From the middle of the outermost lane to where the kerb or a parked car begins.
func _kerb(lanes: Array) -> float:
	var g: Object = ev.ctx.graph; var q := line.along((_zone.x + minf(_zone.y, 460.0)) * 0.5); var side: float = (lanes[-1] as Vector2).x; var p: Vector3 = (q[0] as Vector3) + Vector3(cos(q[1]), 0, -sin(q[1])) * side; var best := 1.55; var d := 3.0
	if not "lane_width" in g: return 1.9
	var dir: Object = ev.ctx.director; var parks: bool = dir.get("core") != null and dir.core.get("sim") != null
	for e: int in g.edges_near(p.x, p.z, 12.0): for l in range(g.edge_lane0[e], g.edge_lane0[e] + g.edge_lanes[e]): var o: Vector3 = g.pos(l, clampf(g.lane_len[l] * 0.5, 0.0, g.lane_len[l])); var w := absf(line.local(o.x, o.z)[0] * line.dirn - side); if w < d: d = w; best = float(g.lane_width[l]) * 0.5 + (0.10 if parks and dir.core.sim.spaces(e) > 0 else 0.5)      # a corner may hang over the kerb, but not into a parked car
	return maxf(minf(best, _free_beside(absf(side)) - absf(side)), 0.0)

## Metres beside our way up to the first place where something stands or may stand while the wreck lies there: a painted bay, a parked car of the director, a show at the kerb or on the hard shoulder.
func _free_beside(side: float) -> float:
	var out := 1e9; var a: Vector3 = line.along(_zone.x)[0]; var b: Vector3 = line.along(minf(_zone.y, 460.0))[0]; var mid := (a + b) * 0.5; var r := Vector2(a.x - b.x, a.z - b.z).length() * 0.5 + 30.0; var all: Array = []; var c: Dictionary = ev.ctx
	if ev.parked:
		var P: CastParked = ev.parked; var n := ceili(r / 64.0); var m := Vector2i(floori(mid.x / 64.0), floori(mid.z / 64.0))
		for x in range(m.x - n, m.x + n + 1): for z in range(m.y - n, m.y + n + 1): for i: int in P._cells.get(Vector2i(x, z), []): all.append([P._p[i], P._yaw[i], 2.6, 1.05])
	var core: Object = c.director.get("core"); if core and core.get("sim") and core.sim.has_method("parked_near"): for q: Array in core.sim.parked_near(Vector2(mid.x, mid.z), r): var f: Transform3D = q[3]; all.append([f.origin - f.basis.z * 1.2, f.basis.get_euler().y, 2.6, 1.05])
	if ev.street: all.append_array(ev.street.stands())
	for q: Array in all:
		var p: Vector3 = q[0]
		if Vector2(p.x - mid.x, p.z - mid.z).length() > r + float(q[2]): continue
		var l := line.local(p.x, p.z); var s: float = line.mid - line.dirn * l[1]; var w := line.along(s)
		if absf((w[0] as Vector3).y - p.y) > 2.5 or signf(l[0]) != signf(line.dirn * signf(_found[0].x)): continue
		var turn := float(q[1]) - float(w[1]); var near: float = absf(l[0]) - absf(sin(turn)) * float(q[2]) - absf(cos(turn)) * float(q[3]) - 0.2
		if near < side - 1.0 and absf(l[0]) < side: continue                       # nearer to us than their lanes: on the other side of a median
		out = minf(out, near)
	return out

## A private copy of the solid things beside those lanes: the hash itself changes while tiles come and go.
func _solids(lanes: Array) -> Object:
	var dir: Object = ev.ctx.director; var core: Object = dir.get("core"); var s: Object = core.get("solids") if core else null
	if s == null or not s.has_method("_gather") or not s.has_method("_pen_vec") or not s.live(): return null
	var box := Rect2(); var n := 0
	for z in range(-140, 90, 10): var p: Vector3 = line.world((lanes[-1] as Vector2).x * line.dirn, z)[0]; box = Rect2(p.x, p.z, 0, 0) if n == 0 else box.expand(Vector2(p.x, p.z)); n += 1
	box = box.grow(9.0); s.set("_cy", line.world(0.0, 0.0)[0].y); s._gather(box.position.x, box.position.y, box.end.x, box.end.y); var o: Object = s.get_script().new()
	for k: int in s._cn:
		var id: int = s._cand[k]
		for f: String in ["_ax", "_az", "_bx", "_bz", "_r", "_xx", "_xz", "_zx", "_zz", "_y", "_sh", "_on", "_kind"]: o.get(f).append(s.get(f)[id])
	return o if o._ax.size() > 0 else null

## Metres the Porsche needs to become slow without a fright, at the speed it has now: 40 m at 50 km/h, 360 m at 150.
## On the far side of a median, more than nine metres beside us, firmer braking will do: 126 m at 110.
func _room() -> float:
	var v: float = ev.ctx.speed
	if _wide: return maxf(v * v - 100.0, 0.0) / 7.6 + v * 0.5
	return maxf(v * v - 100.0, 0.0) / 6.0 + v * 1.5 + 14.0
var _wide := false

func _judge() -> void:
	why = plan.refused if plan else "no plan"
	if why == "" and not after:
		var c: Dictionary = ev.ctx; var hit := plan.at(0, plan.first); var s := line.mid - line.dirn * hit[1]; var gap: float = s - c.speed * (plan.first + _start - clock)
		if gap < maxf(maxf(75.0, c.speed * 4.2) if line.dirn < 0.0 else 38.0, _room()) or gap > (SEEN if clock < 150.0 else maxf(SEEN, _room() + 40.0)): why = "would happen at the wrong distance"
		elif not _in_view(s, gap, hit): why = "nobody would see it happen"
		_plan_return()
	if why != "": state = "look"; _ask = 0.4; _drop_cars(); return
	state = "ready"; _todo = [_make_bits, _make_marks, _make_smoke] as Array[Callable]
	if after: _todo.append_array([_make_police, _make_lorry, _make_cones])

## The first blow, from where the lens will be by then: well inside the picture and no house before it. gap: metres ahead of us.
func _in_view(s: float, gap: float, hit: PackedFloat32Array) -> bool:
	var me := line.along(maxf(s - gap - 7.0, 0.0)); var at: Vector3 = line.world(hit[0], hit[1])[0]; var v := at - (me[0] as Vector3); var turn := absf(wrapf(atan2(-v.x, -v.z) - float(me[1]), -PI, PI))
	if (gap + 7.0 - absf(hit[0]) / 0.47) / maxf(ev.ctx.speed, 1.0) < 3.0: return false      # so far beside us that it leaves the lens before anybody has understood
	return turn < 0.38 and ev.clear_between(me[0], at)

## When each car that only drove by goes back to the traffic: once it has left the wreck behind, before the next junction, or at the end.
func _plan_return() -> void:
	_until.resize(plan.cars.size()); _until.fill(INF); var front := 1e9; var rest := plan.at(0, 99.0)
	for i in plan.cars.size(): if plan.cars[i].role != "by" or plan.cars[i].hit_t >= 0.0: rest = plan.at(i, 99.0); front = minf(front, rest[1])
	for i in plan.cars.size():
		var c := plan.cars[i]; var mine := c.role != "by" or c.hit_t >= 0.0
		if not mine: _until[i] = plan.seconds()
		for k in range(0, plan.samples(), 6):
			var z: float = c.track[k * CrashPlan.WIDTH + 1]; var s: float = line.mid - line.dirn * z; var out: bool = s < _zone.x - 6.0 if line.dirn < 0.0 else s > _zone.y + 6.0
			if mine and out: why = "would slide into the junction"; return
			if not mine and (out or z < front - 14.0): _until[i] = minf(_until[i], k / CrashPlan.RATE); break
	for w: Dictionary in ev.ctx.get("crossings", []):                              # nobody is hurt
		var l := line.local(w.at.x, w.at.z); if absf(l[0]) < 24.0 and l[1] < 60.0 and l[1] > -90.0: why = "somebody crosses there"; return

func _drop_cars() -> void:
	for c in get_children(): c.queue_free()
	cars = []; _todo = []; _smoke = []; _bits = null; _sparks = null; _marks = null; _bumper = null; _boxes = null; _steam = null; _cop = null; _lorry = null; _tow = {}

## While the thread works: one car a frame, so that no frame has to build them all.
func _prepare() -> void:
	if cars.size() < _d.cars.size(): var q: Dictionary = _d.cars[cars.size()]; var n := _car(q.kind); n._choose(q.id, q.seed); cars.append(n)
func _car(kind: String) -> TrafficCar:
	var n: TrafficCar = (load("res://vehicle/traffic/%s.tscn" % kind) as PackedScene).instantiate(); n.visible = false; add_child(n); return n

# ---------------------------------------------------------------- it happens
func _begin(traffic: Array) -> void:
	var late := clock - _start; _off = []; var real := {}
	for q: Dictionary in traffic: real[q.id] = q
	for i in plan.cars.size():
		var c := plan.cars[i]; var p := plan.at(i, late); var w := line.world(p[0], p[1])
		if after or _d.own[i]: _off.append([Vector3.ZERO, 0.0]); continue
		var q: Dictionary = real.get(c.id, {}); var gone := q.is_empty(); var d := Vector3.ZERO
		if not gone: d = Vector3(q.x, q.y, q.z) - (w[0] as Vector3)
		if gone or Vector2(d.x, d.z).length() > 2.2 or absf(float(q.speed) - p[3]) > 3.0: why = "the traffic did something else"; state = "look"; _ask = 0.5; _drop_cars(); return
		_off.append([d, wrapf(float(q.yaw) - (p[2] + float(w[1])), -PI, PI)])
	while cars.size() < _d.cars.size(): _prepare()
	while not _todo.is_empty(): (_todo.pop_front() as Callable).call()
	if not after:
		var dir: Object = ev.ctx.director
		for i in plan.cars.size(): if not _d.own[i] and not dir.take(plan.cars[i].id): push_warning("crash: car %d could not be taken over" % plan.cars[i].id)
	if after: _until.resize(plan.cars.size()); _until.fill(INF)
	_gone.resize(plan.cars.size()); _gone.fill(0); state = "play"; t = late if not after else plan.seconds() + 40.0; visible = true; _play(0.0)

func _here(x: float, z: float) -> Vector3: return (line.world(x, z)[0] as Vector3) - _anchor

func _make_bits() -> void:
	var r := RandomNumberGenerator.new(); r.seed = seed_; var rows := []; var fire := []
	for h: Dictionary in plan.hits:
		if h.dv < 0.35: continue
		var p := _here(h.x, h.z); var A: CrashPlan.Car = plan.cars[h.a]; var q := plan.at(h.a, h.t); var turn: float = line.world(h.x, h.z)[1]; var go := Vector3(-sin(q[2] + turn), 0, -cos(q[2] + turn)) * maxf(plan.at(h.a, h.t + 0.1)[3], q[3] * 0.4); var paints := [cars[h.a]._paint, cars[h.b]._paint if h.b >= 0 else Color(0.02, 0.02, 0.02)]
		var amount := clampi(int(h.dv * 34.0), 24, 190)
		for k in amount:
			var glass := r.randf() < 0.62; var a := r.randf() * TAU; var out = Vector3(cos(a), 0, sin(a)) * r.randf_range(0.2, 1.0) * (1.2 + h.dv * 0.45); var up := r.randf_range(0.2, 2.6) * minf(1.0, 0.4 + h.dv * 0.1); var hgt := r.randf_range(0.35, 0.8) if not glass else r.randf_range(0.45, 1.05); var size := r.randf_range(0.008, 0.022) if glass else 0.02 + 0.11 * pow(r.randf(), 3.0)
			var col := Color(0.55, 0.60, 0.60) if glass else (paints[r.randi() % 2] as Color) if r.randf() < 0.35 else Color(0.35, 0.012, 0.008) if r.randf() < 0.18 else Color(0.014, 0.014, 0.015); rows.append([p + Vector3(r.randf_range(-0.6, 0.6), hgt, r.randf_range(-0.6, 0.6)), go * r.randf_range(0.35, 0.95) + out + Vector3(0, up, 0), float(h.t) + r.randf() * 0.10, col, hgt, size])
		var glow: int = clampi(int(h.get("rub", 0.0) * 14.0 + h.dv * 5.0), 0, 90) if h.kind in ["rail", "wall", "post", "car"] else 0; var long := clampf(float(h.get("last", h.t)) - float(h.t), 0.06, 1.2)
		for k in glow: var u := r.randf(); var w := plan.at(h.a, h.t + u * long); var pp := _here(w[0] + (h.x - q[0]), w[1] + (h.z - q[1])); fire.append([pp + Vector3(0, 0.45, 0), go * r.randf_range(0.5, 1.0) + Vector3(r.randf_range(-2.4, 2.4), r.randf_range(0.2, 3.4), r.randf_range(-2.4, 2.4)), float(h.t) + u * long, Color(r.randf_range(0.25, 0.8), 0, 0), 0.45, 1.0])
		if _bumper == null and h.b >= 0 and h.dv > 3.0:
			var B := plan.cars[h.b]; _bumper = CrashParts.bumper(cars[h.b]._paint, B.hw * 1.86); add_child(_bumper); var s0 := plan.at(h.b, h.t); _bump = {"t": h.t, "x": h.x, "z": h.z, "v": clampf(absf(s0[3]) * 0.75, 1.5, 9.0), "yaw": r.randf_range(-1.4, 1.4), "side": r.randf_range(1.6, 2.0) * signf(plan.cars[0].x), "turn": turn}
	if rows.size() > 0: _bits = CrashParts.bits(rows); add_child(_bits)
	if fire.size() > 0 and not after: _sparks = CrashParts.bits(fire, true); add_child(_sparks)
	if plan.debris.size() > 0: _boxes = CrashParts.Boxes.new(13, seed_, plan.debris.v); add_child(_boxes)

func _make_marks() -> void: _marks = CrashParts.marks(_rubber); add_child(_marks)

func _make_smoke() -> void:
	if not after:
		for i in mini(plan.cars.size(), 3):
			if plan.cars[i].role == "by" and not plan.cars[i].trouble: continue
			var f := CastFx.cloud({"color": Color(0.70, 0.71, 0.72), "size": 2.7, "grow": 4.5, "life": 2.6, "n": 46, "speed": Vector3(0, 0.7, 0), "spread": 70.0, "box": Vector3(0.75, 0.05, 1.5), "alpha": 0.30, "drag": 0.6, "gravity": Vector3(ev.ctx.wind.x * 0.25, 0.15, ev.ctx.wind.y * 0.25)}); f.emitting = false; add_child(f); _smoke.append([f, i])
	for i in plan.cars.size():                                                     # a broken radiator steams
		if plan.cars[i].dents.any(func(e: Dictionary) -> bool: return e.z < 0.0 and e.d > 0.16) and _steam == null and plan.cars[i].m < 5000.0: _steam = CastFx.cloud({"color": Color(0.86, 0.87, 0.88), "size": 1.5, "grow": 5.0, "life": 3.4, "n": 30, "speed": Vector3(0, 1.1, 0), "spread": 16.0, "box": Vector3(0.5, 0.05, 0.25), "alpha": 0.24, "drag": 0.35, "gravity": Vector3(ev.ctx.wind.x * 0.35, 0.25, ev.ctx.wind.y * 0.35)}); _steam.emitting = false; _steam.set_meta("car", i); add_child(_steam)

func _play(delta: float) -> bool:
	t += delta; position = ev.rel(_anchor); var c: Dictionary = ev.ctx; var fade := 1.0 - smoothstep(0.0, 1.5, t); var ahead := false; var main_ahead := 1e9; var block := false
	for i in plan.cars.size():
		if _gone[i] == 2: continue
		if _gone[i] == 1: _gone[i] = 2; cars[i].visible = false; continue              # the traffic draws it from this picture on
		var car := plan.cars[i]; var q := plan.at(i, t); var goes: bool = t > plan.seconds() and _until[i] < INF and q[3] > 1.0
		if goes: q[1] -= q[3] * (t - plan.seconds())
		if _off_we_go > 0.0 and _until[i] == INF: q[1] -= _limp; q[3] = _limp_v; q[5] = 0.0; q[2] *= maxf(1.0 - _limp / 9.0, 0.0); q[11] = 0.0; goes = true      # out of our way
		var w := line.world(q[0], q[1]); var p: Vector3 = (w[0] as Vector3) + (_off[i][0] as Vector3) * fade; var yaw: float = q[2] + float(w[1]) + float(_off[i][1]) * fade; var n := cars[i]; var up: float = float(w[2]) * cos(q[2]); var lift := _towed(i, q)
		if not lift.is_empty(): p = lift[0]; up = lift[1]
		n.position = p - _anchor; n.rotation = Vector3(asin(clampf(up, -0.3, 0.3)), yaw, 0.0); var f := ev.along(p); n.visible = f > -70.0 and f < 900.0
		var bad := t > maxf(car.hit_t, plan.t0) + 1.3 and (car.hit_t >= 0.0 or car.role != "by") and plan.t0 >= 0.0; var full := not after
		n.drive({"id": car.id, "seed": car.seed_, "speed": q[3], "steer": q[4], "brake": q[5] if not after else 0.0, "night": c.night, "wetness": c.wetness, "lights": float(c.rain) > 0.2, "indicator": 2 if bad else 0, "occupied": full and not (_folk and car.role != "by"), "dents": plan.dents(i, t), "lean": Vector4(q[6], q[7], q[10], 0.0)}, delta)
		if f > -45.0 and (car.role != "by" or _until[i] == INF or f < 160.0): ahead = true
		if car.role != "by": main_ahead = minf(main_ahead, absf(f))
		if car.role != "by" and line.dirn > 0.0 and f > 0.0 and f < 40.0 and absf(ev.lateral(p)) < 2.6: block = true
		if n.visible and f < 420.0: ev.guests.append({"id": "wreck%d" % i, "x": p.x, "y": p.y, "z": p.z, "yaw": yaw, "speed": q[3], "length": car.hl * 2.0, "width": car.hw * 2.0, "hazard": q[11] > 0.5 and not goes, "ahead_m": f, "look": car.role != "by" and t > minf(plan.t0 + 0.4, plan.first - 2.5 if plan.first > 0.0 else 1e9)})
		if _off_we_go > 0.0 and _until[i] == INF and line.mid - q[1] > _zone.y: _until[i] = t
		if t >= _until[i] and _give(car, q, p, yaw): _gone[i] = 1
	# It stands in the lane we have to use and nobody lets us by: after a while they drive on, dented as they are.
	_stuck = _stuck + delta if block and c.speed < 1.0 else maxf(_stuck - delta, 0.0)
	if _stuck > 20.0 and not after: _off_we_go = 1.0
	if _off_we_go > 0.0: _limp_v = minf(_limp_v + 1.0 * delta, 7.0); _limp += _limp_v * delta
	_effects(delta, c)
	if after: _standing(delta, c)
	for h: Dictionary in plan.hits:
		if t >= h.t and not _told.has(h) and h.dv > 0.3 and not after: _told[h] = true; struck.emit(position + _here(h.x, h.z) + Vector3(0, h.y, 0), h.dv, h.kind)
	if not _folk and main_ahead < 128.0 and (after or t > plan.rest + 3.5 and plan.rest > 0.0): _folk = true; _people()
	if not _walk.is_empty(): _go(delta)
	return ahead and t < 600.0

func _give(car: CrashPlan.Car, q: PackedFloat32Array, p: Vector3, yaw: float) -> bool:
	var dir: Object = ev.ctx.director; return dir.has_method("give") and dir.give({"id": car.id, "kind": car.kind, "x": p.x, "y": p.y, "z": p.z, "yaw": yaw, "speed": maxf(q[3], 0.0)})

func _effects(_delta: float, c: Dictionary) -> void:
	for m: GeometryInstance3D in [_bits, _sparks, _marks]: if m: (m.material_override as ShaderMaterial).set_shader_parameter("now", t)
	(_marks.material_override as ShaderMaterial).set_shader_parameter("wet", c.wetness)
	if _sparks and t > plan.first + 4.0: _sparks.visible = false
	for s: Array in _smoke:
		var i: int = s[1]; var q := plan.at(i, t); var slip := maxf(q[8], q[9]); var f: GPUParticles3D = s[0]; f.position = _here(q[0] + sin(q[2]) * 1.0, q[1] + cos(q[2]) * 1.0) + Vector3(0, 0.25, 0); f.rotation.y = q[2] + float(line.world(q[0], q[1])[1]); f.emitting = slip > 4.0 and t < plan.seconds() and float(c.wetness) < 0.5; f.amount_ratio = clampf((slip - 3.0) / 12.0, 0.1, 1.0)
	if _steam:
		var i: int = _steam.get_meta("car"); var q := plan.at(i, t); var car := plan.cars[i]; _steam.position = _here(q[0] - sin(q[2]) * car.hl * 0.72, q[1] - cos(q[2]) * car.hl * 0.72) + Vector3(0, 0.85, 0); _steam.emitting = t > car.hit_t + 0.8 and t < car.hit_t + 75.0
	if _bumper:
		var u := t - float(_bump.t); _bumper.visible = u > 0.12                # it slips out from between them
		if u > 0.0:
			var v: float = _bump.v; var stop := v / 5.0; var k := minf(u, stop); var go := v * k - 2.5 * k * k; var part := clampf(k / stop, 0.0, 1.0); var fall := maxf(0.0, 0.35 - 4.9 * u * u); _bumper.position = _here(float(_bump.x) + float(_bump.side) * part * (2.0 - part), float(_bump.z) - go) + Vector3(0, fall + 0.01, 0); _bumper.rotation = Vector3(-PI * 0.42 * minf(1.0, u * 2.5), float(_bump.turn) + float(_bump.yaw) * part * (2.0 - part), 0.0)
	if _boxes:
		var b := plan.debris; _boxes.run(t - float(b.t), b.x, b.z, b.v, _here, line.world(b.x, b.z)[1])
		if t > float(b.t) + 0.8: for k in 3: var at := line.world(b.x, float(b.z) - float(b.v) * (0.7 + 0.5 * k)); var w: Vector3 = at[0]; if ev.along(w) < 260.0: ev.guests.append({"id": "load%d" % k, "x": w.x, "y": w.y, "z": w.z, "yaw": at[1], "speed": 0.0, "length": 4.0, "width": 2.4, "hazard": true, "ahead_m": ev.along(w)})

# ---------------------------------------------------------------- long after
func _seek_after(traffic: Array) -> String:
	if _near(traffic).any(func(q: Dictionary) -> bool: return q.sense == _sense and q.s > (370.0 if _sense < 0.0 else 310.0) and q.s < (500.0 if _sense < 0.0 else 440.0)): return "traffic stands there"      # in every lane: looking at its own lane only, cars drove through it
	var r := RandomNumberGenerator.new(); r.seed = seed_; var kinds := ["sedan", "suv", "hatch", "suv_large", "compact"]; var l: Vector2 = _found[-1]; var list := []; _d = {"ids": [], "own": []}; line.dirn = _sense; line.mid = 400.0; line.lift = PackedVector2Array(_found.map(func(q: Vector2) -> Vector2: return Vector2(absf(q.x), q.y)))
	for k in 2: var kind: String = kinds[r.randi() % 5]; var id := r.randi() & 0x7fffffff; list.append({"id": id, "seed": id, "kind": kind, "role": ["a", "b"][k], "x": l.x * _sense, "z": [22.0, 0.0][k], "speed": 13.0, "length": KINDS[kind][0], "width": KINDS[kind][1]}); _d.own.append(true)
	return _send("rear", list, _found, 0.0)

func _make_police() -> void:
	var a := plan.at(0, 99.0); var sd := signf(a[0]); var H := plan.cars[0].hl
	_cop = _car("suv"); _cop_bar = CrashParts.bar(false); _cop.add_child(_cop_bar); CastStreet.police_sides(_cop); _cop_at = Vector3(a[0] + sd * 0.1, a[1] + H + 9.5, 0.14 * sd)      # a little across, but inside its lane

func _make_lorry() -> void:
	var b := plan.at(1, 99.0)
	if ResourceLoader.exists("res://vehicle/traffic/box_truck.tscn"):
		_lorry = _car("box_truck"); var i: Dictionary = _lorry._now.info; var back: float = i.L * 0.5; var cab := -back + 2.15
		for m: MeshInstance3D in _lorry._now.parts:
			var was := m.mesh; m.mesh = CrashParts.strip(was, cab, 1.0)
			for k in m.mesh.get_surface_count(): m.set_surface_override_material(k, TrafficCar._glass if m.mesh.surface_get_material(k).resource_name.begins_with("glass") else TrafficCar._solid)
		if _lorry._now.get("shade"): _lorry._now.shade.visible = false; for m: MeshInstance3D in _lorry._now.parts: m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
		_deck = CrashParts.deck(back - cab - 0.15 + 0.4, 2.35); _lorry.add_child(_deck); var wall := MeshInstance3D.new(); var wb := BoxMesh.new(); var top := minf(float(i.H), 2.55); wb.size = Vector3(minf(float(i.W) - 0.22, 2.08), top - 0.95, 0.05); wall.mesh = wb; wall.material_override = CrashParts._solid(_lorry._paint, 0.35); wall.position = Vector3(0, 0.95 + wb.size.y * 0.5, cab - 0.05); _lorry.add_child(wall);      # the back of the cab, which the box had hidden
		_lorry_bar = CrashParts.bar(true); _lorry.add_child(_lorry_bar); _lorry_bar.position = Vector3(0, minf(float(i.H), 2.55) + 0.06, -back + 1.35); _tow = {"long": back - cab + 0.25, "back": back, "x": b[0], "z": b[1] - plan.cars[1].hl - back - 3.4, "on": 0.15}

func _make_cones() -> void:
	var a := plan.at(0, 99.0); var sd := signf(a[0]); var H := plan.cars[0].hl; var feet := PackedVector3Array()
	for k in 7: var u := k / 6.0; feet.append(_here(a[0] + sd * 1.35 - sd * 2.55 * u, a[1] + H + 30.0 - 15.0 * u))      # they lead away from the kerb lane
	for k in 4: feet.append(_here(a[0] - sd * 1.35, a[1] + H + 11.0 - k * 7.0))
	add_child(CrashParts.cones(feet))

func _standing(delta: float, c: Dictionary) -> void:
	var w := line.world(_cop_at.x, _cop_at.y); _cop.visible = true; _cop.position = (w[0] as Vector3) - _anchor; _cop.rotation = Vector3(0, float(w[1]) + _cop_at.z, 0); _cop.drive({"id": 41, "seed": 9, "speed": 0.0, "brake": 0.0, "steer": 0.3, "night": c.night, "wetness": c.wetness, "indicator": 0, "occupied": false}, delta); var pt: Array = CastEvents.POLICE.paint; _cop._put("paint", Vector4(pt[0], pt[1], pt[2], pt[3])); _cop_bar.position = Vector3(0, float(_cop._now.info.H) + 0.04, 0.1); var f := ev.along(w[0]); CrashParts.flash(_cop_bar, t, c.night, absf(f))
	if f < 260.0: ev.guests.append({"id": "police", "x": w[0].x, "y": w[0].y, "z": w[0].z, "yaw": _cop.rotation.y, "speed": 0.0, "length": 4.9, "width": 2.0, "hazard": true, "ahead_m": f})
	if _lorry == null: return
	var q := line.world(_tow.x, _tow.z); _lorry.visible = true; _lorry.position = (q[0] as Vector3) - _anchor; _lorry.rotation = Vector3(asin(clampf(float(q[2]), -0.2, 0.2)), q[1], 0); _lorry.drive({"id": 7, "seed": 3, "speed": 0.0, "brake": 0.0, "steer": 0.0, "night": c.night, "wetness": c.wetness, "indicator": 2, "occupied": false}, delta); CrashParts.flash(_lorry_bar, t + 0.13, c.night, absf(ev.along(q[0])))
	var g := ev.along(q[0]); if g < 260.0: ev.guests.append({"id": "lorry", "x": q[0].x, "y": q[0].y, "z": q[0].z, "yaw": _lorry.rotation.y, "speed": 0.0, "length": 8.4, "width": 2.5, "hazard": true, "ahead_m": g})
	if g < 200.0: _tow.on = minf(1.0, _tow.on + delta * 0.022)                      # the winch: about 0.15 m/s
	var tilt := 1.0 - smoothstep(0.88, 1.0, _tow.on); var high := 1.02; var slide := 2.7 * tilt; var ang := asin((high - 0.14) / _tow.long) * tilt; _deck.position = Vector3(0, lerpf(high, 0.14, tilt), _tow.back - 0.05 + slide); _deck.rotation.x = ang; _tow.ang = ang; _tow.slide = slide

## The car on the winch: [place, slope] on the deck, or nothing.
func _towed(i: int, q: PackedFloat32Array) -> Array:
	if i != 1 or _tow.is_empty() or not _tow.has("ang"): return []
	var c := plan.cars[1]; var part := clampf(_tow.on / 0.88, 0.0, 1.0); var ax := c.axle; var tail: float = float(_tow.z) + float(_tow.back) - 0.05 + float(_tow.slide); var goal := tail - 0.35 - ax - 0.75; var z := lerpf(q[1], goal, part) if _tow.on < 0.88 else tail - 0.35 - ax - 0.75; var sn := sin(float(_tow.ang)); var base: float = _deck.position.y
	var hi := func(at: float) -> float: var u := tail - at; return 0.0 if u < 0.0 else base * minf(1.0, u / 0.5) + u * sn
	var f: float = hi.call(z - ax); var r: float = hi.call(z + ax); var w := line.world(lerpf(q[0], _tow.x, minf(1.0, part * 3.0)), z); q[2] *= 1.0 - minf(1.0, part * 3.0); return [(w[0] as Vector3) + Vector3(0, (f + r) * 0.5, 0), (f - r) / (2.0 * ax) + float(w[2])]

## The drivers get out, unhurt: they stand up beside their door, walk to the kerb and turn to look at it; one telephones. In a scene that has long happened they stand there.
func _people() -> void:
	var P: CastPeople = ev.people
	if P == null or P.crowd.info.is_empty(): return
	var r := RandomNumberGenerator.new(); r.seed = seed_ + 5; var clips := ["phone", "hips", "look", "crossed", "chat"]; var k := 0; var up := 0.14 if ev.ctx.graph.urban else 0.0; var o: float = _d.outer
	for i in plan.cars.size():
		if plan.cars[i].role == "by" and plan.cars[i].hit_t < 0.0: continue
		var q := plan.at(i, 99.0); var c := plan.cars[i]; var sd := signf(q[0]); var b := P._body(); var clip: String = clips[(k + seed_) % 3]
		if not P.crowd.has_clip(b.x, clip): clip = "wait"
		var goal: Vector3 = (line.world(sd * (o + 0.9), q[1] + r.randf_range(-1.5, 1.5))[0] as Vector3) + Vector3(0, up, 0); var car: Array = line.world(q[0], q[1]); var door: Vector3 = line.world(q[0] - cos(q[2]) * (c.hw + 0.45) + sin(q[2]) * 0.2, q[1] + sin(q[2]) * (c.hw + 0.45) + cos(q[2]) * 0.2)[0]
		var way := PackedVector3Array([line.world(sd * minf(o + 0.2, absf(q[0]) + c.hl + 1.0), q[1] + c.hl + 1.3)[0], goal]); var d: Vector3 = car[0] - goal; var look := atan2(-d.x, -d.z) + r.randf_range(-0.5, 0.5); var one := {"key": "crash%d" % k, "p": goal, "yaw": look, "body": b.x, "col": b.y, "clip": clip, "phase": r.randf() * 9.0, "sit": false, "umb": r.randf() < 0.5}
		if not after and P.crowd.has_clip(b.x, "walk") and _free(door, i): one.p = door; one.clip = "walk"; one.umb = false; _walk.append([one, way, clip, look, k * 0.9])
		P.still.append(one); k += 1

## No car stands where the door opens.
func _free(p: Vector3, own: int) -> bool:
	var l := line.local(p.x, p.z); var v := Vector2(l[0], l[1])
	for i in plan.cars.size(): if i != own and _gone[i] == 0: var q := plan.at(i, t); if v.distance_to(Vector2(q[0], q[1])) < plan.cars[i].hw + 0.35 or absf(CrashPlan.to_car(_at(i, q), v).x) < plan.cars[i].hw + 0.3 and absf(CrashPlan.to_car(_at(i, q), v).y) < plan.cars[i].hl + 0.3: return false
	return absf(l[0]) - 0.3 > CrashPlan.FREE - 0.4
func _at(i: int, q: PackedFloat32Array) -> CrashPlan.Car: var c := CrashPlan.Car.new(); c.x = q[0]; c.z = q[1]; c.yaw = q[2]; c.hl = plan.cars[i].hl; c.hw = plan.cars[i].hw; return c

func _go(delta: float) -> void:
	for w: Array in _walk.duplicate():
		var m: Dictionary = w[0]; w[4] -= delta
		if w[4] > 0.0: continue
		var to: Vector3 = w[1][0]; var d := Vector2(to.x - m.p.x, to.z - m.p.z); var step := delta      # one metre a second: the walking clip counts metres
		if d.length() <= step:
			m.p = to; w[1].remove_at(0)
			if w[1].is_empty(): m.clip = w[2]; m.erase("track"); m.umb = true; m.yaw = w[3]; _walk.erase(w)
			continue
		d = d.normalized(); m.p += Vector3(d.x * step, clampf(to.y - m.p.y, -delta * 0.4, delta * 0.4), d.y * step); m.yaw = lerp_angle(m.yaw, atan2(-d.x, -d.y), minf(1.0, delta * 5.0))
