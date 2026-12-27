extends RefCounted
## Fills the causeways with traffic. The simulation sets cars down one by one, 80 m from any other and only out of sight, so on an open bridge it never gets past two near the
## Porsche. This puts them on the lanes far ahead (beyond `HAZE`, where a car is a few points wide) or outside the lens, with a driver's gap to the car in front, and leaves
## them to the simulation. Numbers: Busy.causeway(). It places through sim.place() like the simulation itself and moves nobody.
const Busy := preload("busy.gd")
const FAR := 1100.0
const HAZE := 780.0
const STEP := 25.0
var _g                                  # graph the names were read from
var _is := PackedByteArray()            # road -> 1 on a causeway
var _at := Vector2(1e9, 1e9)
var _lanes := PackedInt32Array()        # places on the causeway lanes near the car
var _s := PackedFloat32Array()
var _xy := PackedVector2Array()
var _y := PackedFloat32Array()
var _way := PackedVector2Array()

## Metres of causeway lane within reach: 0 = none near, nothing to do.
func near(g, at: Vector2) -> float:
	if g != _g:
		_g = g; _is.resize(g.ne); _at = Vector2(1e9, 1e9)
		for e in g.ne: _is[e] = 1 if g.edge_name[e] >= 0 and Busy.street_class(String(g.names[g.edge_name[e]])) == "causeway" and g.edge_speed[e] > 13.0 else 0
	if at.distance_to(_at) > 60.0:
		_at = at; _lanes = []; _s = []; _xy = []; _y = []; _way = []
		for e in g.edges_near(at.x, at.y, FAR + 60.0):
			if _is[e] == 0: continue
			for l in range(g.edge_lane0[e], g.edge_lane0[e] + g.edge_lanes[e]):
				for n in int((g.lane_len[l] - 24.0) / STEP):
					var s := 12.0 + n * STEP; var q: Vector3 = g.pos(l, s); _lanes.append(l); _s.append(s); _xy.append(Vector2(q.x, q.z)); _y.append(q.y); _way.append(g.dir(l, s))
	return _lanes.size() * STEP

## Two pictures a second is plenty. first: nothing has been drawn yet, so places in sight count too. Returns how many vehicles the causeway near the car should hold.
func fill(sim, share: float, sight: float, first := false) -> int:
	var g = sim.g; var at: Vector2 = sim.ego_xy()
	if near(g, at) <= 0.0: return 0
	var h: Vector2 = g.dir(sim.lane_of(0), sim.s_of(0)); var far := minf(FAR, sight + 150.0); var haze := minf(HAZE, sight); var rho: float = Busy.causeway(sim.hour) * share; var want := [0.0, 0.0]; var free := [[], []]
	for n in _xy.size():
		var v := _xy[n] - at; var f := v.dot(h); var r := v.length()
		if f < 0.0 or r > far: continue
		var side := 0 if _way[n].dot(h) > 0.0 else 1; want[side] += rho * STEP * (1.0 - sim.thin if side == 0 else 1.0)
		if (first and r > 45.0) or r > haze or (r > 90.0 and f < r * 0.72): free[side].append(n)
	var cars := []
	for i in sim.CAP:
		if sim.on[i] == 0: continue
		var l: int = sim.lane_of(i); var q: Vector3 = g.pos(l, sim.s_of(i)); var p := Vector2(q.x, q.z); cars.append([p, q.y, sim.v[i], l]); var v := p - at
		if i > 0 and v.dot(h) > 0.0 and v.length() < far and _is[g.edge_of(l)] == 1: want[0 if g.dir(l, sim.s_of(i)).dot(h) > 0.0 else 1] -= 1.0
	var need := 0
	for side in 2:
		need += maxi(0, roundi(want[side]))
		if free[side].is_empty(): continue
		for t in mini(400 if first else 4, ceili(want[side]) * 8):
			if want[side] < 0.5 or not _put(sim, free[side][sim.rng.randi() % free[side].size()], cars): continue
			want[side] -= 1.0
	return cars.size() + need

func _put(sim, n: int, cars: Array) -> bool:
	var g = sim.g; var l := _lanes[n]; var s: float = _s[n] + sim.rng.randf_range(-9.0, 9.0); var q: Vector3 = g.pos(l, s); var p := Vector2(q.x, q.z); var d := _way[n]; var kind: String = sim._draw_kind(g.edge_of(l))
	var sp: float = minf(g.lane_speed[l], g.comfort(l, s)) * 0.88 * sim.pace; sp = minf(sp, sqrt(2.4 * sim.mu * maxf(g.lane_len[l] - s - 2.0, 0.0)))
	for c: Array in cars:
		var v: Vector2 = c[0] - p; var lon := absf(v.dot(d)); var lat := absf(v.cross(d))
		if absf(c[1] - q.y) > 4.0 or lat > 4.6: continue
		if lon < (16.0 if lat > 2.0 else 18.0 + maxf(sp, c[2]) * 1.4): return false
	var i := 1
	while i < sim.CAP and sim.on[i] == 1: i += 1
	if i >= sim.CAP - 6: return false                       # the simulation keeps some room for cars that leave the kerb
	sim.place(i, kind, l, s, sp); cars.append([p, q.y, sp, l]); return true
