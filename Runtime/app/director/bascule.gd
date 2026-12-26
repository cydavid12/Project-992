extends RefCounted
## Bascule bridges on the drive (bascule.json, written by Runtime/worldgen/wg_bridge.py). Now and then one opens: lamps flash, everybody stops at the
## line, the gates go down, the span is empty, the leaves rise, a boat passes, and back. Traffic asks wall(); the picture asks shown().
## Nothing here moves a car. The Porsche stops like everybody else: it never passes a closed line that it could still have stopped at.
enum {IDLE, WARN, GATES, CLEAR, RISE, UP, SINK, LIFT}
const SPAN := [0.0, 7.0, 8.0, 2.0, 34.0, 42.0, 34.0, 7.0]     # seconds of each step; CLEAR lasts until the span is empty
const ANGLE := 72.0                       # degrees of an open leaf
const NEAR := 420.0                       # here the die is cast: once per approach
const LEAD := 170.0                       # and here the lamps begin, so that the Porsche sees all of it
const CHANCE := 0.07                      # the drive comes past about four times an hour: once in some four hours
const PASSED := 1.2
const BOAT := [200.0, 45.0, 3.5]          # comes into sight, waits, metres (from the middle); metres a second

var list: Array = []                      # {name, at, axis, half, stop, leaf, deck, state, t, pivots and gates (for the picture), roll (die cast), due (will open)}
var line := {}                            # lane or turn -> [bridge, metres along it to the stop line]
var rng: RandomNumberGenerator
var chance := CHANCE
var g


func _init(graph, r: RandomNumberGenerator, place: String, file := "") -> void:
	g = graph
	rng = r
	var f: String = file if file != "" else (get_script() as Script).resource_path.get_base_dir().path_join("bascule.json")
	var j = JSON.parse_string(FileAccess.get_file_as_string(f)) if FileAccess.file_exists(f) else null
	if not j is Dictionary:
		return
	var no := -1
	for b: Dictionary in j.get(place, []):
		no += 1
		var q := {"name": b.name, "at": Vector2(b.centre[0], b.centre[1]), "axis": Vector2(b.axis[0], b.axis[1]).normalized(), "half": float(b.half), "stop": float(b.stop), "leaf": float(b.leaf), "deck": float(b.deck), "state": IDLE, "t": 0.0, "roll": false, "due": false, "boat": 1e9, "way": 1.0, "id": no, "pivots": b.pivots, "gates": []}
		if _lines(q, list.size()) > 0:
			q.gates = _gates(q)
			list.append(q)


## Where every lane that crosses the bridge meets its stop line.
func _lines(b: Dictionary, no: int) -> int:
	var n := 0
	var ends := {}
	for e: int in g.edges_near(b.at.x, b.at.y, b.stop + 40.0):
		for l in range(g.edge_lane0[e], g.edge_lane0[e] + g.edge_lanes[e]):
			n += _line(b, no, l)
			for c in range(g.lane_conn0[l], g.lane_conn0[l + 1]):
				ends[c + g.nl] = true
	for l: int in ends:
		n += _line(b, no, l)
	return n


func _line(b: Dictionary, no: int, l: int) -> int:
	var length: float = g.lane_len[l]
	var was := 0.0
	var x := _along(b, g.pos(l, 0.0))
	for i in range(1, maxi(int(length / 2.0), 1) + 1):
		var s := length * i / maxi(int(length / 2.0), 1)
		var p: Vector3 = g.pos(l, s)
		var y := _along(b, p)
		if absf(p.y - b.deck) < 5.0 and absf(_across(b, p)) < b.half:
			for sg: float in [-1.0, 1.0]:                     # both ways: the line lies before the bridge in the direction of travel
				var to: float = -sg * float(b.stop)
				if (y - x) * sg > 0.0 and (x - to) * sg <= 0.0 and (y - to) * sg > 0.0:
					line[l] = [no, was + (s - was) * (to - x) / (y - x)]
					return 1
		was = s
		x = y
	return 0


## Where the gates stand: at both ends the width of the lanes there. [side (-1, 1), metres across from .. to, height of the road]
func _gates(b: Dictionary) -> Array:
	var r := []
	for sg: float in [-1.0, 1.0]:
		var lo := 1e9; var hi := -1e9; var y := 0.0; var n := 0
		for e: int in g.edges_near(b.at.x, b.at.y, b.stop + 40.0):
			for l in range(g.edge_lane0[e], g.edge_lane0[e] + g.edge_lanes[e]):
				for i in int(g.lane_len[l] / 1.5) + 1:
					var p: Vector3 = g.pos(l, i * 1.5)
					if absf(_along(b, p) - sg * (float(b.stop) - 3.0)) < 0.8 and absf(_across(b, p)) < b.half and absf(p.y - b.deck) < 5.0:
						lo = minf(lo, _across(b, p)); hi = maxf(hi, _across(b, p)); y += p.y; n += 1
		if n > 0:
			r.append([sg, lo - 1.75, hi + 1.75, y / n])
	return r


func _along(b: Dictionary, p: Vector3) -> float: return Vector2(p.x - b.at.x, p.z - b.at.y).dot(b.axis)
func _across(b: Dictionary, p: Vector3) -> float: return Vector2(p.x - b.at.x, p.z - b.at.y).cross(b.axis)


## Metres from the nose to a closed line on the way of this car, or 1e9. p, st: its lanes and where they start; k: the one it is on; f: its odometer.
func wall(p: PackedInt32Array, st: PackedFloat64Array, k: int, f: float, vi: float, mu: float) -> float:
	for m in range(k, p.size()):
		var off: float = st[m] - f
		if off > 160.0:
			break
		var q = line.get(p[m])
		if q == null:
			continue
		var s: int = list[q[0]].state
		if s == IDLE or s == LIFT and list[q[0]].t > SPAN[LIFT] - PASSED:
			continue
		var d: float = off + q[1] - 0.4
		if d < -PASSED:                                        # over the line already: it drives on, and CLEAR waits for it
			continue
		if d > vi * vi / (6.0 * mu) + vi * 0.3 or s > WARN or vi < 1.0:
			return maxf(d, 0.02)
	return 1e9


## Ten times a second. Not saved: after a start every bridge is down.
func step(dt: float, sim) -> void:
	if list.is_empty() or sim.on[0] == 0:
		return
	var me: Vector2 = sim.ego_xy()
	for b: Dictionary in list:
		var d: float = me.distance_to(b.at)
		if b.boat < BOAT[0] and (b.state == UP or absf(b.boat + BOAT[1]) > 1.0 or b.boat > 0.0):      # it waits before the closed bridge
			b.boat += BOAT[2] * dt
		if b.state == IDLE:
			if d > NEAR * 1.6:
				b.roll = false
				b.due = false
			elif d < NEAR and not b.roll:
				b.roll = true
				b.due = _allowed(sim) and rng.randf() < chance
			if b.due and d < LEAD and d > float(b.stop) + 45.0:
				b.due = false
				start(b)
			continue
		b.t += dt
		if b.state == CLEAR:
			if b.t >= SPAN[CLEAR] and _empty(b, sim):
				_next(b)
		elif b.state == UP:
			if b.boat > float(b.half) + 25.0:
				_next(b)
		elif b.t >= SPAN[b.state]:
			_next(b)


func start(b: Dictionary) -> void:
	if b.state == IDLE:
		b.state = WARN
		b.t = 0.0
		b.boat = -BOAT[0]
		b.way = -1.0 if rng.randf() < 0.5 else 1.0


func _next(b: Dictionary) -> void:
	b.state = (int(b.state) + 1) % SPAN.size()
	b.t = 0.0


## As on the real river: not in the rush hours of a working day.
func _allowed(sim) -> bool:
	var h: float = sim.hour
	var day: int = Time.get_datetime_dict_from_unix_time(int(sim.now)).weekday
	return day == 0 or day == 6 or not (h > 7.5 and h < 9.1 or h > 12.0 and h < 13.1 or h > 16.5 and h < 18.1)


func _empty(b: Dictionary, sim) -> bool:
	for i in sim.on.size():
		if sim.on[i] == 0 or i >= sim.path.size() or sim.path[i].is_empty():
			continue
		for q: float in [0.0, sim.ln[i]]:
			var p: Vector3 = g.pos(sim.lane_of(i), sim.s_of(i) - q)
			if absf(_along(b, p)) < float(b.leaf) + 6.0 and absf(_across(b, p)) < b.half and absf(p.y - b.deck) < 5.0:
				return false
	return true


static func ease_(x: float) -> float: return x * x * x * (x * (x * 6.0 - 15.0) + 10.0)


## What there is to draw: [{id, open (degrees), gate (0 up .. 1 down), lamps (red flashing), state, left (seconds in this step)}]
func shown() -> Array:
	var r := []
	for b: Dictionary in list:
		var x := clampf(b.t / SPAN[b.state], 0.0, 1.0) if b.state != IDLE else 0.0
		var up := 0.0
		match int(b.state):
			RISE: up = ease_(x)
			UP: up = 1.0
			SINK: up = 1.0 - ease_(x)
		var gate := 0.0
		match int(b.state):
			GATES: gate = ease_(x)
			CLEAR, RISE, UP, SINK: gate = 1.0
			LIFT: gate = 1.0 - ease_(x)
		r.append({"id": b.id, "open": up * ANGLE, "gate": gate, "lamps": b.state != IDLE and not (b.state == LIFT and x > 0.8), "state": b.state, "left": maxf(SPAN[b.state] - b.t, 0.0)})
	return r


## The boat it opens for, as a row of the director's movers.
func boats() -> Array:
	var r := []
	for b: Dictionary in list:
		if b.boat < BOAT[0]:
			var d := Vector2(-b.axis.y, b.axis.x) * float(b.way)
			var waits: bool = b.state < UP and absf(b.boat + BOAT[1]) <= 1.0
			r.append({"what": "boat", "kind": "yacht", "xz": b.at + d * float(b.boat), "dir": d, "speed": 0.0 if waits else BOAT[2], "id": 910000 + int(b.id)})
	return r
