extends RefCounted
## Trains that cross the streets of the drive on the level, and the lamps and arms that stop the cars for them.
## Tracks: paths/<place>.rails.json (real positions, director/rail_lines.py). Every lane that meets a track on the ground gets a line to wait at.
## Order of one closing: lamps and bell, 4 s later the arms, 24 s after the first lamp the train; it opens when the last car is through.
## A train slows down and stops short of a crossing that is not empty and shut. So nobody is ever hit, whatever the traffic does.
## The traffic asks wall() for the way that is left, as for the bridges that open (bascule.gd).
const PASSED := 1.2               # metres past the line from which a car drives on; the train waits for it
const Graph := preload("road_graph.gd")
const Seeds := preload("seeds.gd")
enum {OPEN, WARN, SHUT, RISE}
const GATE := 4.7                 # metres from the middle of the outer track to the arm, square to the track
const LINE := 2.4                 # metres from the arm to the nose of the first car
const CLEAR := 2.6                # half the width that belongs to a train, with air
const LEAD := 24.0                # seconds from the first lamp to the train
const FIRST := 760.0              # a train begins this far away from the crossing it is meant for
const BRAKE := 1.1
## Share of the drives past a crossing that meet a train: [the Porsche waits, it passes while the car is still on its way]. main: passenger line; branch: freight to the port.
const MEET := {"main": [0.34, 0.24], "branch": [0.16, 0.14]}
var tracks: Array = []            # {p, s, len, up, mps, usage, cells}
var gates: Array = []             # one per street: {at, y, dir, along, lanes: [{l, s, id, out}], on: {track: s}, state, t, arm, lit, shut_at}
var train := {}                   # {k, s, dir, v, vmax, kind, cars, length, seed, id, meant}
var stat := {"trains": 0, "closed": 0, "held": 0, "waited": 0, "shortest_warning": 1e9, "touched": 0}
var g: Graph
var sim                           # the traffic sim
var masts: Array = []             # {gate, at [x, y, z], dir [x, z] of the cars, arm (metres)}, from worldgen/wg_rail.py
var line := {}                    # lane -> [[gate, its row in gate.lanes], ..]
var _tick := 0
var _said := {}                   # gate -> the lap's decision: "" | "wait" | "ahead" ...
var _n := 0
var _aim := {}


static func file(place: String) -> String: return "res://director/paths/%s.rails.json" % place


func load_place(place: String, graph: Graph, traffic) -> bool:
	tracks = []; gates = []; masts = []; line = {}; train = {}; _said = {}; g = graph; sim = traffic
	if not FileAccess.file_exists(file(place)): return false
	var d: Variant = JSON.parse_string(FileAccess.get_file_as_string(file(place)))
	if not d is Dictionary or not d.has("masts"): return false      # no rails and no masts in the city: no train
	masts = d.masts
	return build(d.tracks.filter(func(q: Dictionary) -> bool: return q.usage == "main"), graph, traffic)      # the port branch has no rails in the city yet: no train


func build(list: Array, graph: Graph, traffic) -> bool:
	g = graph; sim = traffic; tracks = []; gates = []; line = {}; train = {}
	for r: Dictionary in list:
		var p := PackedVector2Array(); var s := PackedFloat32Array(); var x := 0.0
		for q: Array in r.xz:
			var v := Vector2(q[0], q[1])
			if not p.is_empty():
				if v.distance_to(p[-1]) < 0.05: continue
				x += v.distance_to(p[-1])
			p.append(v); s.append(x)
		var y := PackedFloat32Array(); y.resize(p.size()); y.fill(INF)
		if r.has("y") and r.y.size() == p.size(): y = PackedFloat32Array(r.y)      # height of the rail, from the city build
		var up := PackedByteArray(r.up); var cells := {}
		for i in p.size() - 1:
			if i < up.size() and up[i] == 1 and up[mini(i + 1, up.size() - 1)] == 1: continue
			var n := ceili(p[i].distance_to(p[i + 1]) / 10.0)
			for j in n + 1:
				var c := Vector2i((p[i].lerp(p[i + 1], float(j) / n) / 20.0).floor())
				for a in range(-1, 2): for b in range(-1, 2):
					var k := c + Vector2i(a, b)
					if not cells.has(k): cells[k] = []
					if not cells[k].has(i): cells[k].append(i)
		tracks.append({"p": p, "s": s, "y": y, "len": x, "mps": float(r.mps), "usage": String(r.usage), "cells": cells})
	_find(); _lines()
	return not gates.is_empty()


static func at(t: Dictionary, s: float) -> Array:
	var i := clampi(t.s.bsearch(s) - 1, 0, t.s.size() - 2); var a: Vector2 = t.p[i]; var b: Vector2 = t.p[i + 1]; var d := (b - a).normalized()
	return [a + d * (s - t.s[i]), d]


## Where lanes and turns meet a track on the ground.
func _find() -> void:
	var hits: Array = []; var seen := {}
	for k in tracks.size():
		var t: Dictionary = tracks[k]; var s := 0.0
		while s < t.len + 40.0:
			var c: Vector2 = at(t, minf(s, t.len))[0]; s += 40.0
			for e in g.edges_near(c.x, c.y, 45.0):
				if seen.has(Vector2i(k, e)): continue
				seen[Vector2i(k, e)] = true
				if g.edge_flags[e] & (Graph.BRIDGE | Graph.TUNNEL | Graph.PORTAL_IN | Graph.PORTAL_OUT): continue
				for l in range(g.edge_lane0[e], g.edge_lane0[e] + g.edge_lanes[e]):
					_cross(k, l, hits)
					for c2 in range(g.lane_conn0[l], g.lane_conn0[l + 1]):
						if g.conn_jump[c2] == 0 and not g.edge_flags[g.lane_edge[g.conn_to[c2]]] & Graph.BRIDGE: _cross(k, g.nl + c2, hits)
	for h: Dictionary in hits:                          # hits near each other are one crossing
		var home := {}
		for q: Dictionary in gates:
			for o: Dictionary in q.hits:
				if o.p.distance_to(h.p) < 15.0: home = q; break
			if not home.is_empty(): break
		if home.is_empty(): gates.append({"hits": [h]})
		else: home.hits.append(h)
	var i := 0
	while i < gates.size():                             # chains that met late
		var j := i + 1
		while j < gates.size():
			var near := false
			for a: Dictionary in gates[i].hits:
				for b: Dictionary in gates[j].hits: near = near or a.p.distance_to(b.p) < 15.0
			if near: gates[i].hits.append_array(gates[j].hits); gates.remove_at(j); j = i + 1
			else: j += 1
		i += 1


func _cross(k: int, l: int, hits: Array) -> void:
	var t: Dictionary = tracks[k]; var a := g.lane_p0[l]; var n := g.lane_pn[l] - 1
	for i in range(a, a + n):
		var q := Vector2(g.px[i], g.pz[i]); var r := Vector2(g.px[i + 1], g.pz[i + 1]); var steps := ceili(q.distance_to(r) / 18.0); var done := {}
		for w in steps + 1:
			for j: int in t.cells.get(Vector2i((q.lerp(r, float(w) / maxi(steps, 1)) / 20.0).floor()), []):
				if done.has(j): continue
				done[j] = true
				var x: Variant = Geometry2D.segment_intersects_segment(q, r, t.p[j], t.p[j + 1])
				if x == null: continue
				var u: float = q.distance_to(x) / maxf(q.distance_to(r), 0.01); var lane := (r - q).normalized(); var rail: Vector2 = (t.p[j + 1] - t.p[j]).normalized()
				if absf(lane.cross(rail)) < 0.2: continue         # runs beside it
				hits.append({"k": k, "l": l, "s": g.lane_len[l] * (i - a + u) / n, "p": x, "y": lerpf(g.py[i], g.py[i + 1], u), "ts": t.s[j] + t.p[j].distance_to(x), "sin": absf(lane.cross(rail)), "lane": lane, "rail": rail})


## The line where each lane waits, and the first place behind the tracks.
func _lines() -> void:
	var id := -1
	for q: Dictionary in gates:
		var c := Vector2.ZERO; var y := 0.0; var by := {}; var on := {}; var rail: Vector2 = q.hits[0].rail
		for h: Dictionary in q.hits:
			c += h.p; y += h.y
			if not by.has(h.l): by[h.l] = [h, h]
			elif h.s < by[h.l][0].s: by[h.l][0] = h
			elif h.s > by[h.l][1].s: by[h.l][1] = h
			if not on.has(h.k): on[h.k] = Vector2(h.ts, h.ts)
			on[h.k] = Vector2(minf(on[h.k].x, h.ts), maxf(on[h.k].y, h.ts))
		q.merge({"at": c / q.hits.size(), "y": y / q.hits.size(), "rail": rail, "on": on, "lanes": [], "edges": {}, "state": OPEN, "t": 0.0, "arm": 0.0, "lit": false, "shut_at": 0.0, "opened": -1e9})
		for l: int in by:
			var a: Dictionary = by[l][0]; var b: Dictionary = by[l][1]; var stop: float = a.s - (GATE + LINE) / a.sin; var out: float = b.s + (CLEAR + 0.6) / b.sin; var way := [[l, stop]]
			if stop < 0.4:                                 # the line lies before this piece: on whatever leads here
				way = []
				if l >= g.nl: var f := g.conn_from[l - g.nl]; way = [[f, maxf(g.lane_len[f] + stop, 0.5)]]
				else:
					for x in g.conn_to.size():
						if g.conn_to[x] == l:
							if g.lane_len[g.nl + x] + stop > 0.4: way.append([g.nl + x, g.lane_len[g.nl + x] + stop])
							else: var f2 := g.conn_from[x]; way.append([f2, maxf(g.lane_len[f2] + stop + g.lane_len[g.nl + x], 0.5)])
			for w: Array in way:
				var known := false
				for o: Dictionary in q.lanes: known = known or (o.l == w[0] and absf(o.s - w[1]) < 1.0)
				if known: continue
				if not line.has(w[0]): line[w[0]] = []
				q.lanes.append({"l": w[0], "s": w[1], "id": id, "over": l, "out": out, "dir": a.lane, "full": false}); line[w[0]].append([q, q.lanes[-1]]); id -= 1
			q.edges[g.edge_of(l) if l < g.nl else g.lane_edge[g.conn_from[l - g.nl]]] = a.s
		q.erase("hits")


## Is this vehicle, or its shade, on the tracks of a crossing?
func on_track(q: Dictionary, i: int, air := CLEAR) -> bool:
	if sim.on[i] != 1: return false
	var n := maxi(2, ceili(sim.ln[i] / 2.0))
	for j in n + 1:
		var p: Vector3 = sim._at(i, sim.odo[i] - sim.ln[i] * j / n)
		if absf(p.y - q.y) > 3.0 or Vector2(p.x, p.z).distance_squared_to(q.at) > 3600.0: return false
		for k: int in q.on:
			var t: Dictionary = tracks[k]; var o: Vector2 = q.on[k]; var a: Array = at(t, (o.x + o.y) * 0.5)
			for z in [a, at(t, o.x - 6.0), at(t, o.y + 6.0)]:
				if absf((Vector2(p.x, p.z) - z[0]).cross(z[1])) < air + sim.wd[i] * 0.5 * 0.7 and absf((Vector2(p.x, p.z) - z[0]).dot(z[1])) < 30.0: return true
	return false


func empty(q: Dictionary) -> bool:
	for i in sim.CAP:
		if sim.on[i] == 1 and on_track(q, i): return false
	for w: Dictionary in q.lanes:                            # nor between a line and the far side: those still drive on
		for i in sim.CAP:
			if sim.on[i] != 1: continue
			var m: int = sim.path[i].find(w.l); if m < 0: continue
			var o: int = sim.path[i].find(w.over, m)
			if o >= 0 and sim.odo[i] > sim.start[i][m] + w.s + PASSED - 0.4 and sim.odo[i] - sim.ln[i] < sim.start[i][o] + w.out: return false
	return true


## Metres from the nose of the Porsche to the middle of this crossing along its way, or INF.
func ahead(q: Dictionary) -> float:
	var x: float = -sim.s_of(0)
	for i in range(sim.ridx, sim.route.size()):
		var e: int = sim.route[i]
		if q.edges.has(e):
			var d: float = x + float(q.edges[e])
			if d > -30.0: return d
		x += g.edge_len[e]
		if x > 1500.0: break
	return INF


## Ten times a second, before the traffic moves.
func step(dt: float, now: float, lap: int, hour: float) -> void:
	_tick += 1
	if gates.is_empty(): return
	if train.is_empty() and _tick % 5 == 0: _plan(now, lap, hour)
	if not train.is_empty(): _move(dt)
	var me: Vector2 = sim.ego_xy()
	for n in gates.size():
		var q: Dictionary = gates[n]
		if q.state == OPEN and not _coming(q) and q.at.distance_squared_to(me) > 90000.0: continue
		_gate(q, dt, now)
		if (_tick + n) % 2 == 0: _hold(q)


## Seconds until the train is at a crossing (INF: none is coming), and whether all of it is through.
func _coming(q: Dictionary) -> bool: return eta(q) < LEAD and not through(q)


func _dist(q: Dictionary) -> float:
	if train.is_empty() or not q.on.has(train.k): return INF
	var o: Vector2 = q.on[train.k]
	return o.x - train.s if train.dir > 0 else train.s - o.y


func eta(q: Dictionary) -> float:
	var d := _dist(q)
	return d / maxf(train.vmax, 1.0) if d < INF else INF


func through(q: Dictionary) -> bool:
	if train.is_empty() or not q.on.has(train.k): return true
	var o: Vector2 = q.on[train.k]
	return _dist(q) < -(train.length + (o.y - o.x) + 8.0)


func _gate(q: Dictionary, dt: float, now: float) -> void:
	var come := _coming(q); q.t += dt
	match q.state:
		OPEN:
			if come: q.state = WARN; q.t = 0.0; q.lit = true; q.shut_at = now; stat.closed += 1
		WARN:
			if q.t > 4.0: q.arm = move_toward(q.arm, 1.0 if _free_under(q) else 0.0, dt / 8.0)
			if q.arm >= 1.0: q.state = SHUT
			if not come: q.state = RISE; q.t = 0.0
		SHUT:
			if not come: q.state = RISE; q.t = 0.0
		RISE:
			q.arm = move_toward(q.arm, 0.0, dt / 6.0)
			if come: q.state = WARN; q.t = 4.0
			elif q.arm <= 0.0: q.state = OPEN; q.lit = false; q.t = 0.0; q.opened = now


## No roof under an arm that comes down.
func _free_under(q: Dictionary) -> bool:
	for w: Dictionary in q.lanes:
		for i in sim.CAP:
			if sim.on[i] != 1: continue
			var m: int = sim.path[i].find(w.l)
			if m < 0: continue
			var f: float = sim.odo[i] - sim.start[i][m] - w.s
			if f > LINE - 0.4 and f - sim.ln[i] < LINE + 0.6: return false
	return true


## Nobody stops on the tracks because of a queue or a red lamp behind them.
func _hold(q: Dictionary) -> void:
	for w: Dictionary in q.lanes: w.full = _full(w)


static func closed(q: Dictionary) -> bool: return q.state == WARN or q.state == SHUT or q.state == RISE and q.arm > 0.35


## Metres from the nose to the line before the tracks on the way of this car, or 1e9. p, st: its lanes and where they start; k: the one it is on; f: its odometer.
func wall(p: PackedInt32Array, st: PackedFloat64Array, k: int, f: float, vi: float, mu: float) -> float:
	for m in range(k, p.size()):
		var off: float = st[m] - f
		if off > 160.0: break
		var here: Variant = line.get(p[m])
		if here == null: continue
		for w: Array in here:
			var q: Dictionary = w[0]; var l: Dictionary = w[1]
			if not (l.full or closed(q)): continue
			var d: float = off + float(l.s) - 0.3
			if d < -PASSED: continue
			if l.over != l.l and p.find(l.over, m) < 0 and p.size() > m + 2: continue      # it turns off before the tracks
			if d > vi * vi / (6.0 * mu) + vi * 0.3 or q.state == SHUT or vi < 1.0: return maxf(d, 0.02)
	return 1e9


## No room behind the tracks: a car stands there, or a red lamp follows directly.
func _full(w: Dictionary) -> bool:
	var need := 6.5; var l: int = w.over; var end: float = g.lane_len[l] - w.out
	if l < g.nl and end < need:
		var red := false; var go := false
		for c in range(g.lane_conn0[l], g.lane_conn0[l + 1]):
			if g.conn_tls[c] < 0: go = true
			elif g.signal_of(c, sim.now) == Graph.RED or g.until_red(c, sim.now) < 4.0: red = true
			else: go = true
		if red and not go: return true
	for i in sim.CAP:
		if sim.on[i] != 1 or sim.v[i] > 2.0: continue
		var m: int = sim.path[i].find(l)
		if m < 0 or m > sim.pi[i]: continue
		var f: float = sim.odo[i] - sim.start[i][m]
		if f > w.out - 3.0 and f - sim.ln[i] < w.out + need - 1.0: return true
	return false


func _plan(now: float, lap: int, hour: float) -> void:
	for n in gates.size():
		var q: Dictionary = gates[n]; var d := ahead(q)
		if d == INF: _said.erase(n) ; continue
		if d < 30.0: continue
		if not _said.has(n):
			if d > 1300.0: continue
			var k: int = q.on.keys()[0]; var m: Array = MEET.get(tracks[k].usage, MEET.branch); var quiet := 0.35 if hour < 5.0 else 1.0; var u := Seeds.at(lap + sim.seed_of[0] * 7, n, int(now / 1800.0))
			_said[n] = "wait" if u < m[0] * quiet else "ahead" if u < (m[0] + m[1]) * quiet else ""
			_aim[n] = 70.0 + 70.0 * Seeds.at(lap, n, 5) if _said[n] == "wait" else 210.0 + 160.0 * Seeds.at(lap, n, 6)
		if _said[n] in ["wait", "ahead"]:
			var ks: Array = q.on.keys(); var k: int = ks[int(Seeds.at(lap, n, 8) * ks.size()) % ks.size()]; var v: float = tracks[k].mps; var way := _way(n, k, 1 if Seeds.at(lap, n, 9) < 0.5 else -1); var far := _first(n, k, way)
			if far <= 0.0: _said[n] = ""; continue
			if d < _aim[n] + maxf(sim.v[0], 7.0) * (far / v - LEAD): _said[n] = "came"; send(n, k, way, lap * 31 + n)


## Each of two tracks has its own direction: right hand.
func _way(n: int, k: int, dir: int) -> int:
	var t: Dictionary = tracks[k]; var o: Vector2 = gates[n].on[k]
	if tracks.size() < 2 or t.usage != "main": return dir
	return 1 if (at(t, o.x)[1] as Vector2).orthogonal().dot(gates[n].at - at(t, o.x)[0]) > 0.0 else -1


## How far before crossing n a train on track k begins: at least FIRST, and never on another crossing or too near before one for its lamps. 0: no such place.
func _first(n: int, k: int, dir: int) -> float:
	var t: Dictionary = tracks[k]; var o: Vector2 = gates[n].on[k]; var room: float = t.mps * (LEAD + 4.0); var d := FIRST
	while true:
		var s := o.x - d if dir > 0 else o.y + d
		if s < 0.0 or s > t.len: return 0.0
		var good := true
		for q: Dictionary in gates:
			if not q.on.has(k): continue
			var w: Vector2 = q.on[k]; var ahead_: float = w.x - s if dir > 0 else s - w.y
			if ahead_ > -260.0 and ahead_ < room: good = false; break      # 260: the train itself lies behind its nose
		if good: return d
		d += 20.0
	return 0.0


## Puts a train on track k that will reach crossing n. false: not now.
func send(n: int, k: int, dir: int, seed_: int) -> bool:
	if not train.is_empty(): return false
	var q: Dictionary = gates[n]; var t: Dictionary = tracks[k]; var o: Vector2 = q.on[k]
	dir = _way(n, k, dir)
	var far := _first(n, k, dir)
	if far <= 0.0: return false
	var s := o.x - far if dir > 0 else o.y + far
	if (o.x - s if dir > 0 else s - o.y) < t.mps * (LEAD + 3.0): return false
	var goods: bool = t.usage != "main"; var cars := 9 + int(Seeds.at(seed_, 3) * 6.0) if goods else 4 + int(Seeds.at(seed_, 3) * 3.0)
	train = {"k": k, "s": s, "dir": dir, "v": t.mps, "vmax": t.mps * (0.86 + 0.14 * Seeds.at(seed_, 4)), "kind": "goods" if goods else "coaches", "cars": cars, "seed": seed_, "meant": n, "id": 600000 + _n}
	train.length = length_of(train); _n += 1; stat.trains += 1
	return true


## Where the nose of the train is between two ticks (u 0..1), measured along its track.
func nose(u: float) -> float: return train.s - train.dir * train.v * 0.1 * (1.0 - u)


## The train as a row of the director's movers, every car on its two bogies; u: share of the current step (world_director.frame).
func shown_train(u: float) -> Array:
	if train.is_empty(): return []
	var t: Dictionary = tracks[train.k]; var z := size_of(train.kind); var s: float = nose(u); var x := 0.0; var cars := []; var n: int = train.cars + 2
	for i in n:
		var l: float = z.x if i == 0 or i == n - 1 else z.y; var m: float = s - train.dir * (x + l * 0.5); x += l
		if m < l or m > t.len - l: continue                 # still, or already, beyond the end of the mapped track
		var a := _on(t, m + train.dir * l * 0.33); var b := _on(t, m - train.dir * l * 0.33)
		var what := "coach" if i > 0 and i < n - 1 else "engine"
		if train.kind == "goods": what = "hauler" if i < 2 else "well"
		cars.append([(a + b) * 0.5, (a - b).normalized(), what])
	if cars.is_empty(): return []
	return [{"what": "train", "kind": "commuter" if train.kind == "coaches" else "freight", "xz": Vector2(cars[0][0].x, cars[0][0].z), "dir": Vector2(cars[0][1].x, cars[0][1].z), "speed": train.v, "length": train.length, "cars": cars, "raised": 0.0, "y": cars[0][0].y, "id": train.id}]


func _on(t: Dictionary, s: float) -> Vector3:
	var i := clampi(t.s.bsearch(s) - 1, 0, t.s.size() - 2); var u: float = clampf((s - t.s[i]) / maxf(t.s[i + 1] - t.s[i], 0.01), 0.0, 1.0); var p: Vector2 = t.p[i].lerp(t.p[i + 1], u)
	return Vector3(p.x, lerpf(t.y[i], t.y[i + 1], u), p.y)


## Crossings with their lamps, for the picture and for the sound: {at (world), bell (the lamps blink: ring), arm (0 up, 1 down), masts}. Sound: ring while `bell`, horn from "horn" (metres of the train to the crossing, INF without one).
func shown() -> Array:
	var r := []
	for n in gates.size():
		var q: Dictionary = gates[n]; r.append({"id": n, "at": Vector3(q.at.x, q.y, q.at.y), "bell": q.lit, "arm": q.arm, "horn": _dist(q), "speed": train.get("v", 0.0), "masts": masts.filter(func(m: Dictionary) -> bool: return int(m.gate) == n)})
	return r


## Lengths over couplers: locomotive, car.
static func size_of(kind: String) -> Vector2: return Vector2(18.0, 21.6) if kind == "goods" else Vector2(21.4, 26.0)
static func length_of(t: Dictionary) -> float: var z := size_of(t.kind); return 2.0 * z.x + float(t.cars) * z.y


func _move(dt: float) -> void:
	var t: Dictionary = tracks[train.k]; var want: float = train.vmax
	for q: Dictionary in gates:
		var d := _dist(q)
		if d == INF or d > 420.0 or d < -4.0: continue
		if q.state == SHUT and (d > 40.0 or not q.get("clear", false)): q.clear = empty(q)
		if q.state != SHUT or not q.clear:
			if d <= train.vmax * LEAD: want = minf(want, sqrt(2.0 * BRAKE * maxf(d - 14.0, 0.0)))
	for q: Dictionary in gates:
		if q.state == OPEN: q.clear = false
	train.v = clampf(want, train.v - 2.2 * BRAKE * dt, train.v + 0.35 * dt)
	train.s += train.dir * train.v * dt
	if (train.s - train.length > t.len) if train.dir > 0 else (train.s + train.length < 0.0): train = {}


## After sleep or a jump of the clock: no train, all arms up.
func rest() -> void:
	train = {}
	for q: Dictionary in gates:
		q.state = OPEN; q.t = 0.0; q.arm = 0.0; q.lit = false
		for w: Dictionary in q.lanes: w.full = false
