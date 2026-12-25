extends RefCounted
## Lane graph of one place (file format: Runtime/director/API.md). Read only at run time.
## A "lane" index covers road lanes [0, lanes) and turns through junctions ("connectors") [lanes, lanes + connectors).

const BRIDGE := 1
const TUNNEL := 2
const PORTAL_OUT := 4
const PORTAL_IN := 8
const WATERFRONT := 16
const DOWNTOWN := 64
const HIGHWAY := 128
const RESIDENTIAL := 256
const SIGNAL_END := 2048
const RED := 0
const YELLOW := 1
const PERMISSIVE := 2
const GREEN := 3

var slug := ""
var meta := {}
var left := false
var urban := false
var cycle := 90.0
var nl := 0
var ne := 0
var names: Array = []
var destinations: Array = []
var px: PackedFloat32Array
var py: PackedFloat32Array
var pz: PackedFloat32Array
var pk: PackedFloat32Array
var pv: PackedFloat32Array
var lane_p0: PackedInt32Array
var lane_pn: PackedInt32Array
var lane_len: PackedFloat32Array
var lane_edge: PackedInt32Array
var lane_idx: PackedInt32Array
var lane_speed: PackedFloat32Array
var lane_width: PackedFloat32Array
var lane_conn0: PackedInt32Array
var edge_lane0: PackedInt32Array
var edge_lanes: PackedInt32Array
var edge_len: PackedFloat32Array
var edge_speed: PackedFloat32Array
var edge_class: PackedInt32Array
var edge_flags: PackedInt32Array
var edge_name: PackedInt32Array
var edge_way_hi: PackedInt32Array
var edge_way_lo: PackedInt32Array
var edge_cell: PackedInt32Array
var edge_j: PackedInt32Array
var conn_from: PackedInt32Array
var conn_to: PackedInt32Array
var conn_dir: PackedInt32Array
var conn_tls: PackedInt32Array
var conn_link: PackedInt32Array
var conn_state: PackedInt32Array
var conn_jump: PackedInt32Array
var conn_foe0: PackedInt32Array
var foe: PackedInt32Array
var wide0: PackedInt32Array               # turns that a long vehicle cannot share with another vehicle
var wide: PackedInt32Array
var wide_b: PackedFloat32Array
var foe_a: PackedFloat32Array
var foe_b: PackedFloat32Array
var foe_yield: PackedInt32Array
var sib0: PackedInt32Array
var sib: PackedInt32Array
var sib_d: PackedFloat32Array
var tls_state0: PackedInt32Array
var tls_phase0: PackedInt32Array
var tls_phases: PackedInt32Array
var tls_links: PackedInt32Array
var tls_offset: PackedFloat32Array
var phase_dur: PackedFloat32Array
var cell_time: PackedFloat32Array
var eadj0: PackedInt32Array
var eadj: PackedInt32Array
var eadj_turn: PackedInt32Array
var flow_goal: PackedInt32Array
var flow_time: PackedFloat32Array
var xing_x: PackedFloat32Array
var xing_y: PackedFloat32Array
var xing_z: PackedFloat32Array
var xing0: PackedInt32Array
var xing_lane: PackedInt32Array
var xing_s: PackedFloat32Array
var tls_states: PackedByteArray
var cells := 0
var portals_in: PackedInt32Array
var portals_out: PackedInt32Array
var lane_xing := {}
var _grid := {}
const GRID := 100.0


func load_file(path: String) -> bool:
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null or f.get_buffer(4).get_string_from_ascii() != "P9DG" or f.get_32() != 1:
		return false
	var n := f.get_32()
	meta = JSON.parse_string(f.get_buffer(n).get_string_from_utf8())
	var base := f.get_position()
	for e in meta.layout:
		f.seek(base + int(e[3]))
		var c := int(e[2])
		if e[1] == "f":
			set(e[0], f.get_buffer(c * 4).to_float32_array())
		elif e[1] == "i":
			set(e[0], f.get_buffer(c * 4).to_int32_array())
		else:
			set(e[0], f.get_buffer(c))
	slug = meta.place
	left = meta.left
	urban = int(meta.urban) == 1
	cycle = meta.cycle
	nl = int(meta.lanes)
	ne = int(meta.edges)
	cells = int(meta.cells)
	names = meta.names
	destinations = meta.destinations
	for e in ne:
		if edge_flags[e] & PORTAL_IN:
			portals_in.append(e)
		if edge_flags[e] & PORTAL_OUT:
			portals_out.append(e)
		var l := edge_lane0[e]
		var k := Vector2i(-99999, 0)
		for p in range(lane_p0[l], lane_p0[l] + lane_pn[l]):
			var q := Vector2i(floori(px[p] / GRID), floori(pz[p] / GRID))
			if q != k:
				k = q
				if not _grid.has(q):
					_grid[q] = PackedInt32Array()
				if not _grid[q].has(e):
					_grid[q].append(e)
	for x in xing0.size() - 1:
		for i in range(xing0[x], xing0[x + 1]):
			if not lane_xing.has(xing_lane[i]):
				lane_xing[xing_lane[i]] = []
			lane_xing[xing_lane[i]].append([xing_s[i], x])
	return true


func edges_near(x: float, z: float, r: float) -> PackedInt32Array:
	var out := {}
	for i in range(floori((x - r) / GRID), floori((x + r) / GRID) + 1):
		for j in range(floori((z - r) / GRID), floori((z + r) / GRID) + 1):
			var g = _grid.get(Vector2i(i, j))
			if g != null:
				for e in g:
					out[e] = true
	return PackedInt32Array(out.keys())


## Position s metres along a lane or turn (clamped to its ends and carried on straight outside them).
func pos(l: int, s: float) -> Vector3:
	var n := lane_pn[l] - 1
	var t := s / maxf(lane_len[l], 0.001) * n
	var i := clampi(int(t), 0, n - 1)
	var u := t - i
	i += lane_p0[l]
	return Vector3(px[i] + (px[i + 1] - px[i]) * u, py[i] + (py[i + 1] - py[i]) * clampf(u, 0.0, 1.0), pz[i] + (pz[i + 1] - pz[i]) * u)


func dir(l: int, s: float) -> Vector2:
	var n := lane_pn[l] - 1
	var i := lane_p0[l] + clampi(int(s / maxf(lane_len[l], 0.001) * n), 0, n - 1)
	return Vector2(px[i + 1] - px[i], pz[i + 1] - pz[i]).normalized()


## Comfortable speed on a dry road at this point, bends ahead on the same lane included.
func comfort(l: int, s: float) -> float:
	var n := lane_pn[l] - 1
	return pv[lane_p0[l] + clampi(int(s / maxf(lane_len[l], 0.001) * n), 0, n)]


## The place on lane t beside place s of lane l (its ends may be cut differently). -1 when t does not reach there.
func beside(l: int, s: float, t: int) -> float:
	var q := pos(l, s)
	var x := clampf(s * lane_len[t] / maxf(lane_len[l], 0.1), 0.0, lane_len[t])
	var d := 0.0
	for k in 6:
		var p := pos(t, x)
		var h := dir(t, x)
		d = (q.x - p.x) * h.x + (q.z - p.z) * h.y
		if absf(d) < 0.2:
			break
		x = clampf(x + d, 0.0, lane_len[t])
	return x if absf(d) < 1.0 else -1.0


## Edge of a lane; for a turn, the edge it leads to.
func edge_of(l: int) -> int:
	return lane_edge[l] if l < nl else lane_edge[conn_to[l - nl]]


func jumps(l: int) -> bool:
	return l >= nl and conn_jump[l - nl] == 1


## What the lamp for this connector shows at time t (Unix seconds). GREEN when it has no lamp.
func signal_of(c: int, t: float) -> int:
	var k := conn_tls[c]
	if k < 0:
		return GREEN
	var x := fposmod(t + tls_offset[k], cycle)
	var p := tls_phase0[k]
	var i := 0
	while i < tls_phases[k] - 1 and x >= phase_dur[p + i]:
		x -= phase_dur[p + i]
		i += 1
	return tls_states[tls_state0[k] + i * tls_links[k] + conn_link[c]]


## Seconds until this connector's lamp turns red (0 when it is red, `cycle` when it never is).
func until_red(c: int, t: float) -> float:
	var k := conn_tls[c]
	if k < 0:
		return cycle
	var x := fposmod(t + tls_offset[k], cycle)
	var p := tls_phase0[k]
	var n := tls_phases[k]
	var i := 0
	while i < n - 1 and x >= phase_dur[p + i]:
		x -= phase_dur[p + i]
		i += 1
	var o := tls_state0[k] + conn_link[c]
	var w := tls_links[k]
	var r := -x
	for j in n:
		if tls_states[o + ((i + j) % n) * w] == RED:
			return maxf(r, 0.0)
		r += phase_dur[p + (i + j) % n]
	return cycle


## Seconds until this connector's lamp stops being red (0 when it is not red).
func until_green(c: int, t: float) -> float:
	var k := conn_tls[c]
	if k < 0:
		return 0.0
	var x := fposmod(t + tls_offset[k], cycle)
	var p := tls_phase0[k]
	var n := tls_phases[k]
	var i := 0
	while i < n - 1 and x >= phase_dur[p + i]:
		x -= phase_dur[p + i]
		i += 1
	var o := tls_state0[k] + conn_link[c]
	var w := tls_links[k]
	var r := -x
	for j in n:
		if tls_states[o + ((i + j) % n) * w] != RED:
			return maxf(r, 0.0)
		r += phase_dur[p + (i + j) % n]
	return cycle


func edge_mid(e: int) -> Vector3:
	return pos(edge_lane0[e], edge_len[e] * 0.5)


func way_id(e: int) -> int:
	return (edge_way_hi[e] << 24) | edge_way_lo[e]
