extends RefCounted
## Where to go next and how. Search over directed roads, legal turns only, time-sliced so that no frame waits for it.
## Speed-up in two levels: a table of travel times between areas gives the lower bound and rules out areas that cannot lie on a good route.
const Graph := preload("road_graph.gd")
const Seeds := preload("seeds.gd")
const PROFILE := {   # waterfront, downtown, bridge, scenic, highway, residential
	"miami": [30, 18, 16, 20, 9, 7], "new-york": [18, 32, 18, 14, 10, 8], "tokyo": [6, 44, 8, 14, 16, 12], "dubai": [18, 24, 10, 16, 26, 6],
	"amalfi": [30, 0, 4, 52, 4, 10], "norway": [30, 0, 16, 44, 6, 4], "iceland": [26, 0, 8, 56, 8, 2], "swiss-alps": [16, 0, 8, 62, 10, 4]}
const TURN_COST := [0.0, 4.0, 9.0, 30.0]
const F_MIN := 0.62          # no road is ever cheaper than this share of its travel time

var g: Graph
var rng: RandomNumberGenerator
var last_t := {}             # edge -> Unix time last driven
var count := {}              # edge -> times driven
var recent: Array = []       # names of the last destinations
var dest_count := {}
var weather_speed := 1.0
var traffic := {}            # edge -> seconds of queue seen by the simulation
var expanded := 0
var searches := 0
var failures := 0
var _jit := 0

var goal := -1
var goal_name := ""
var goal_cat := 0
var _from := -1
var _g := {}
var _p := {}
var _shut := {}
var _hk: PackedFloat32Array
var _hv: PackedInt32Array
var _now := 0.0
var _limit := 0.0
var _wide := false
var busy := false


func _init(graph: Graph, r: RandomNumberGenerator) -> void:
	g = graph
	rng = r


func factor(e: int, now: float) -> float:
	var f := g.edge_flags[e]
	var x := 1.0
	if f & Graph.WATERFRONT:
		x -= 0.14
	if f & 4096:             # scenic
		x -= 0.12
	if f & Graph.BRIDGE:
		x -= 0.08
	if g.edge_class[e] >= 10 and g.urban:
		x += 0.35
	var t = last_t.get(e)
	if t != null:
		x += 2.6 * exp(-(now - t) / 2700.0) + 0.55 * exp(-(now - t) / 90000.0) + 0.05 * log(1.0 + count[e])
	return maxf(x + 0.22 * Seeds.at(e, _jit), F_MIN)


## Chooses the next destination: kind by the place's character and how long ago it was seen, then a named spot at a sensible distance.
func choose(from_edge: int, now: float) -> void:
	var prof: Array = PROFILE.get(g.slug, [20, 20, 15, 20, 15, 10])
	var w := PackedFloat32Array()
	var a := g.edge_mid(from_edge)
	for d in g.destinations:
		var e := int(d.edge)
		var c := int(d.cat)
		var m := g.edge_mid(e)
		var km := Vector2(m.x - a.x, m.z - a.z).length() / 1000.0
		var far := 3.0 if g.urban else 12.0
		var x: float = prof[c] / (1.0 + dest_count.get(d.name, 0)) * (km / far) * exp(1.0 - km / far)
		var k := recent.rfind(d.name)
		if k >= 0:
			x *= 0.02
		for j in range(maxi(0, recent.size() - 2), recent.size()):
			if dest_cat(recent[j]) == c:
				x *= 0.5
		if e == from_edge or km < 0.5:
			x = 0.0
		w.append(x)
	var i := Seeds.pick(rng, w)
	var q: Dictionary = g.destinations[i]
	goal_name = q.name
	goal_cat = int(q.cat)
	recent.append(q.name)
	if recent.size() > 24:
		recent.pop_front()
	dest_count[q.name] = dest_count.get(q.name, 0) + 1
	start(from_edge, int(q.edge), now)


func dest_cat(n: String) -> int:
	for d in g.destinations:
		if d.name == n:
			return int(d.cat)
	return -1


func start(from_edge: int, to_edge: int, now: float) -> void:
	_from = from_edge
	goal = to_edge
	_now = now
	_wide = false
	_jit = rng.randi() & 0xffff
	searches += 1
	_begin()


func _begin() -> void:
	_g = {_from: 0.0}
	_p = {}
	_shut = {}
	_hk = PackedFloat32Array()
	_hv = PackedInt32Array()
	var c := g.cells
	_limit = 1e9 if _wide else g.cell_time[g.edge_cell[_from] * c + g.edge_cell[goal]] * 1.7 + 240.0
	busy = true
	_push(0.0, _from)


func _push(k: float, v: int) -> void:
	var i := _hk.size()
	_hk.append(k)
	_hv.append(v)
	while i > 0:
		var p := (i - 1) >> 1
		if _hk[p] <= k:
			break
		_hk[i] = _hk[p]
		_hv[i] = _hv[p]
		i = p
	_hk[i] = k
	_hv[i] = v


func _pop() -> int:
	var top := _hv[0]
	var n := _hk.size() - 1
	var k := _hk[n]
	var v := _hv[n]
	_hk.resize(n)
	_hv.resize(n)
	if n == 0:
		return top
	var i := 0
	while true:
		var c := 2 * i + 1
		if c >= n:
			break
		if c + 1 < n and _hk[c + 1] < _hk[c]:
			c += 1
		if _hk[c] >= k:
			break
		_hk[i] = _hk[c]
		_hv[i] = _hv[c]
		i = c
	_hk[i] = k
	_hv[i] = v
	return top


## Runs at most `budget` steps. Returns the route (edges, first = start) when found, else an empty array; `busy` tells whether to go on.
func work(budget: int) -> PackedInt32Array:
	var c := g.cells
	var gc := g.edge_cell[goal]
	var sc := g.edge_cell[_from] * c
	while budget > 0:
		if _hk.is_empty():
			if not _wide:
				_wide = true
				_begin()
				return PackedInt32Array()
			busy = false
			failures += 1
			return PackedInt32Array()
		var e := _pop()
		if _shut.has(e):
			continue
		if e == goal and e != _from:
			var r := PackedInt32Array([e])
			while e != _from:
				e = _p[e]
				r.append(e)
			r.reverse()
			busy = false
			return r
		_shut[e] = true
		expanded += 1
		budget -= 1
		var base: float = _g[e]
		for i in range(g.eadj0[e], g.eadj0[e + 1]):
			var n := g.eadj[i]
			if _shut.has(n):
				continue
			var cn := g.edge_cell[n]
			if g.cell_time[sc + cn] + g.cell_time[cn * c + gc] > _limit:
				continue
			var q: float = base + g.edge_len[n] / g.edge_speed[n] * factor(n, _now) + TURN_COST[g.eadj_turn[i]] + minf(traffic.get(n, 0.0), 120.0)
			if g.edge_flags[n] & Graph.PORTAL_OUT and n != goal:
				q += 200.0
			if q < _g.get(n, 1e18):
				_g[n] = q
				_p[n] = e
				_push(q + g.cell_time[cn * c + gc] * F_MIN, n)
	return PackedInt32Array()


func drove(e: int, now: float) -> void:
	last_t[e] = now
	count[e] = count.get(e, 0) + 1


func save() -> Dictionary:
	var a := []
	for e in last_t:
		a.append([e, int(last_t[e]), count[e]])
	return {"roads": a, "recent": recent, "dest": dest_count}


func restore(d: Dictionary) -> void:
	for r in d.roads:
		if int(r[0]) < g.ne:
			last_t[int(r[0])] = float(r[1])
			count[int(r[0])] = int(r[2])
	recent = d.recent
	dest_count = d.dest
