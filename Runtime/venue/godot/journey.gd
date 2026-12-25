extends Node3D
## The tunnels at the ends of a place, and the drive through one of them into the next place without a cut.
## A passage: X runs along the drive, 0 at the join, -140 at the mouth going in, +140 at the mouth going out. Until the join the car is in the old
## place (its portal_out edge), after it in the new one (portal_in edge); the two tunnel halves are drawn as one piece in whichever world holds.
const Link := preload("link.gd")
const G := preload("res://director/road_graph.gd")
const BORE := Link.BORE
const LAYER := 1 << 9                # tunnel pieces: baked light, so the lamps for the car leave them out
const NEAR := 700.0                  # mouths are drawn within this distance
const LEAD := 1200.0                 # metres of road before the portal at which the next place starts to load
const YELLOW := {"miami": true, "new-york": true, "nocturne": true, "norway": true}
var main: Node3D
var portals: Array = []
var act := {}                        # the passage under way
var next := {}                       # the next place while it loads
var inside := -999.0                 # metres the camera is inside a tunnel, negative outside
var x_now := INF                     # X of the car, INF on the open road
var log_line := PackedStringArray()
var _of: Node = null                 # the director whose portals are listed
var _ghosts: Array = []
var _seen := {}
var _leaving_tiles: Array = []       # old world, freed a little per frame
var _arriving: Array = []            # new world's tiles that still have to enter the scene
var _probe := ReflectionProbe.new()
var _pool: Array[OmniLight3D] = []
var _card := MeshInstance3D.new()
var _card_level := 0.0
var _deep := false
var _threads: Array = []

func _ready() -> void:
	_probe.interior = true; _probe.ambient_mode = ReflectionProbe.AMBIENT_COLOR; _probe.size = Vector3(26, 14, 300); _probe.max_distance = 90.0; _probe.box_projection = false
	_probe.cull_mask = LAYER; _probe.update_mode = ReflectionProbe.UPDATE_ALWAYS; _probe.visible = false; _probe.blend_distance = 3.0; add_child(_probe)
	for i in 10:
		var l := OmniLight3D.new(); l.omni_range = 16.0; l.omni_attenuation = 1.2; l.light_cull_mask = 0xFFFFF & ~LAYER; l.shadow_enabled = false; l.visible = false; add_child(l); _pool.append(l)
	var q := QuadMesh.new(); q.size = Vector2(26, 12); _card.mesh = q; _card.visible = false; _card.layers = LAYER; add_child(_card)
	var m := ShaderMaterial.new(); m.shader = load("res://venue/shaders/card.gdshader"); _card.material_override = m

# ---------------------------------------------------------------- portals of a place
static func _lanes(g: Object, e: int, at: float) -> Array:
	var a: Vector3 = g.pos(g.edge_lane0[e], at); var b: Vector3 = g.pos(g.edge_lane0[e] + g.edge_lanes[e] - 1, at); return [a, b]

static func _road_height(g: Object, e: int, entering: bool) -> float:
	var l: int = g.edge_lane0[e]
	if not entering: return g.pos(g.conn_to[g.lane_conn0[l]], 0.0).y if g.lane_conn0[l] < g.lane_conn0[l + 1] else NAN
	for c in g.conn_to.size():
		if g.conn_to[c] == l and g.conn_jump[c] == 0:
			for q in g.nl: if g.lane_conn0[q] <= c and c < g.lane_conn0[q + 1]: return g.pos(q, g.lane_len[q]).y
	return NAN

static func find_portals(g: Object, slug: String) -> Array:
	var out := []; var used := {}
	var one := func(e: int, entering: bool) -> Dictionary:
		var L: float = g.lane_len[g.edge_lane0[e]]; var s0 := 0.0 if entering else L; var s1 := Link.OPEN if entering else L - Link.OPEN
		var p0: Array = _lanes(g, e, s0); var p1: Array = _lanes(g, e, s1); var d: Vector2 = g.dir(g.edge_lane0[e], s0) * (1.0 if entering else -1.0)
		var road := _road_height(g, e, entering); var y0: float = (p0[0].y + p0[1].y) * 0.5
		if not is_nan(road) and absf(road - y0) > 0.3:            # the graph may give the portal another height than the road it belongs to: the road counts
			for q: Array in [p0, p1]: for i in 2: q[i].y = road
		return {"p0": (p0[0] + p0[1]) * 0.5, "p1": (p1[0] + p1[1]) * 0.5, "d": d, "ends": p1, "n": g.edge_lanes[e], "e": e}
	var ins: Array = Array(g.portals_in).map(func(e: int) -> Dictionary: return one.call(e, false))
	var singles := []
	for e: int in g.portals_out:
		var a: Dictionary = one.call(e, true); var mate := {}
		for b: Dictionary in ins:
			if used.has(b.e) or a.d.dot(b.d) < 0.985: continue
			var r := Vector2(b.p0.x - a.p0.x, b.p0.z - a.p0.z); var side := Vector2(-a.d.y, a.d.x)
			if absf(r.dot(a.d)) < 9.0 and absf(r.dot(side)) < 1.65 * (a.n + b.n) + 3.2 and absf(b.p0.y - a.p0.y) < 1.5: mate = b; used[b.e] = true; break
		out.append(_portal(slug, a, mate, g.left)); 
	for b: Dictionary in ins:
		if not used.has(b.e): singles.append(b)
	for b: Dictionary in singles: out.append(_portal(slug, {}, b, g.left))
	for p: Dictionary in out:                                # two bores side by side share the land between them
		for q: Dictionary in out:
			if is_same(p, q) or absf(cos(p.yaw - q.yaw)) < 0.9: continue
			var l := local(p, q.x, q.z); if absf(l.x) > 260.0 or absf(l.y) > 45.0: continue
			var edge: float = signf(l.y) * absf(l.y) * p.wide / (p.wide + q.wide)
			p.half = minf(p.half, absf(edge) - 1.25)           # wall, walkway and kerb stand 0.95 m outside the road
			if l.y > 0.0: p.clip.y = minf(p.clip.y, edge)
			else: p.clip.x = maxf(p.clip.x, edge)
	return out

static func _portal(slug: String, a: Dictionary, b: Dictionary, left: bool) -> Dictionary:
	var m: Dictionary = a if not a.is_empty() else b; var d: Vector2 = m.d; var side := Vector2(-d.y, d.x); var t := []
	for q: Dictionary in [a, b]:
		if not q.is_empty():
			for v: Vector3 in q.ends: t.append(Vector2(v.x - m.p1.x, v.z - m.p1.z).dot(side))
	var lo: float = t.min(); var hi: float = t.max(); var n: int = (0 if a.is_empty() else a.n) + (0 if b.is_empty() else b.n)
	var w: float = (hi - lo) / (n - 1) if n > 1 else 3.3; w = clampf(w, 3.0, 4.6); var c := (lo + hi) * 0.5
	var na: int = 0 if a.is_empty() else a.n; var nb: int = 0 if b.is_empty() else b.n
	var y: float = m.p1.y; var rise: float = clampf((m.p1.y - m.p0.y) / Link.OPEN, -0.07, 0.07)
	if not b.is_empty() and not a.is_empty(): y = (a.p1.y + b.p1.y) * 0.5; rise = clampf((y - (a.p0.y + b.p0.y) * 0.5) / Link.OPEN, -0.07, 0.07)
	return {"slug": slug, "x": m.p1.x + side.x * c, "y": y, "z": m.p1.z + side.y * c, "yaw": atan2(-d.x, -d.y), "rise": rise, "half": n * w * 0.5 + 1.05,
		"lanes": Vector3(nb, na, w) if left else Vector3(na, nb, w), "out": -1 if a.is_empty() else a.e, "wide": n * w * 0.5 + 1.05, "in": -1 if b.is_empty() else b.e, "node": null, "clip": Vector2(-1000.0, 1000.0)}

## Metres inside the mouth, metres to the right of the axis (looking in).
static func local(p: Dictionary, x: float, z: float) -> Vector2:
	var rx: float = x - p.x; var rz: float = z - p.z; var s := sin(p.yaw); var c := cos(p.yaw)
	return Vector2(-rx * s - rz * c, rx * c - rz * s)
static func world(p: Dictionary, q: Vector2) -> Vector2:
	var s := sin(p.yaw); var c := cos(p.yaw); return Vector2(p.x - s * q.x + c * q.y, p.z - c * q.x - s * q.y)

func _build(p: Dictionary) -> Node3D:
	var k: Node3D = Link.new(); add_child(k); k.setup(p.slug, p.half, p.rise, p.lanes, YELLOW.has(p.slug)); k.clip(p.clip.x, p.clip.y); k.name = "tunnel_%s_%d_%d" % [p.slug, p.out, p.in]
	for i: Node in k.get_children(): (i as MeshInstance3D).layers = LAYER | 1; (i as MeshInstance3D).cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_DOUBLE_SIDED
	return k

func _list() -> void:
	for p: Dictionary in portals:
		if p.node and not (act.has("a") and is_same(p, act.a)) and not (act.has("b") and is_same(p, act.b)): p.node.queue_free(); p.node = null
	_of = main.director; portals = []
	if act.has("b") and act.crossed and act.b.slug == main.slug: portals = act.list
	elif _of.get("core") and Link.have(main.slug): portals = find_portals(_of.core.graph, main.slug)

## Edges of the ways out whose mouth stands on built ground.
func usable() -> Array:
	if _of != main.director: _list()
	if _use_of != main.tiles.source or _use_n != portals.size():
		_use_of = main.tiles.source; _use_n = portals.size(); _use = []
		for p: Dictionary in portals:
			var q := world(p, Vector2(-Link.OPEN - 60.0, 0)); if p.out >= 0 and _use_of is WorldSource and _use_of.depth(q.x, q.y) > 0: _use.append(p.out)
	return _use
var _use: Array = []
var _use_of: Object = null
var _use_n := -1

# ---------------------------------------------------------------- the car
func _core() -> Object: return main.director.get("core") if main.director else null

func _edge() -> int:
	var c := _core(); if c == null: return -1
	var l: int = c.sim.lane_of(0)
	if not c.graph.jumps(l): _last_edge = c.graph.edge_of(l)      # on the leap itself the car still belongs to the road it leaves
	return _last_edge

## Called with the director's pose before anything is placed: keeps the car on the road of the passage.
func place_ego(e: Dictionary) -> void:
	if _core() == null: x_now = INF; return
	if _of != main.director: _list()
	var k := _edge(); var p := {}; var going_in := true
	for q: Dictionary in portals:
		if q.out == k: p = q; break
		if q.in == k: p = q; going_in = false; break
	if absf(e.get("pitch", 0.0)) > 0.17 and _level.size() == 2: e.y = _level[0]; e.pitch = _level[1]          # a step in the graph's heights, no slope a road could have
	_level = [e.y, e.get("pitch", 0.0)]
	if p.is_empty():
		x_now = INF
		if not act.is_empty(): _end()
		return
	var l := local(p, e.x, e.z)
	if going_in and (act.is_empty() or act.crossed): _begin(p)
	elif not going_in and (act.is_empty() or not act.crossed or not is_same(act.b, p)): _cross(p, e, l)
	var X := l.x - BORE if going_in else BORE - l.x; var u := l.y if going_in else -l.y
	if act.is_empty(): x_now = X; return
	# The simulation leaps from one road to the other here: around the join the car simply rolls on at its speed.
	if going_in:
		if X > -14.0 or act.X > -14.0: X = act.X + e.speed * _dt; u = act.u_in; e.yaw = p.yaw
		act.u_in = u
	else:
		if act.get("hold", 0.0) > 0.0: act.hold -= _dt; act.dx = act.X + e.speed * _dt - X; act.dx0 = act.dx; e.yaw = p.yaw + PI; u = act.u_out
		act.dx = move_toward(act.dx, 0.0, absf(act.dx0) * _dt / 6.0); X += act.dx; act.u_out = u
		u = lerpf(act.u_in, u, smoothstep(act.X0, BORE * 0.85, X))            # an unhurried lane change after the join
	var du: float = (act.u_out - act.u_in) * _dsmooth(act.X0, BORE * 0.85, X) if not going_in else 0.0
	x_now = X; act.speed = e.speed; act.X = X
	var x_in := X + BORE if going_in else BORE - X; var w := world(p, Vector2(x_in, u if going_in else -u)); e.x = w.x; e.z = w.y
	_height(p, e, x_in, going_in); e.yaw = p.yaw + (0.0 if going_in else PI) + (e.yaw - p.yaw - (0.0 if going_in else PI)) - atan(du)

var _dt := 0.033
var _level := []
var _last_edge := -1
static func _dsmooth(a: float, b: float, x: float) -> float:
	var t := clampf((x - a) / (b - a), 0.0, 1.0); return 6.0 * t * (1.0 - t) / (b - a)

func _height(p: Dictionary, e: Dictionary, x_in: float, going_in: bool) -> void:
	var k := 1.0 if absf(e.y - p.y) > 1.5 else smoothstep(-Link.OPEN, -Link.OPEN + 14.0, x_in); var g := Link.grade(p.rise, x_in)
	e.y = lerpf(e.y, p.y + Link.rise(p.rise, x_in), k); e.pitch = lerpf(e.get("pitch", 0.0), atan(g) * (1.0 if going_in else -1.0), k); e.roll = lerpf(e.get("roll", 0.0), 0.0, k)

## Other cars inside a tunnel drawn now: the same road height as ours.
func settle(t: Dictionary) -> void:
	for p: Dictionary in portals:
		if p.node == null: continue
		var l := local(p, t.x, t.z)
		if l.x > -Link.OPEN and l.x < BORE + 45.0 and absf(l.y) < p.half: _height(p, t, l.x, cos(t.yaw - p.yaw) > 0.0); return

# ---------------------------------------------------------------- passage
func destination() -> String: return next.get("slug", main.slug) if not next.is_empty() and next.get("ready", false) else main.slug

func _begin(p: Dictionary) -> void:
	_end(); act = {"a": p, "b": {}, "crossed": false, "dx": 0.0, "dx0": 0.0, "u_in": 0.0, "to": destination(), "speed": 20.0, "X": -BORE - 40.0, "t0": Time.get_ticks_msec()}
	if p.node == null: p.node = _build(p)
	act.na = p.node; var b := {}
	if act.to != main.slug: b = next.portal; act.list = next.portals
	else:
		var c := _core(); var r: PackedInt32Array = c.sim.route; act.list = portals
		for i in range(c.sim.ridx, r.size()):
			for q: Dictionary in portals: if q.in == r[i]: b = q
			if not b.is_empty(): break
	if b.is_empty(): act.to = main.slug
	else: _far(b)
	log_line.append("in %s to %s" % [p.slug, act.to])

## Put the other half in place and shape both to meet.
func _far(b: Dictionary) -> void:
	if act.get("extra") != null: act.extra.queue_free(); act.extra = null
	act.b = b; var a: Dictionary = act.a
	if is_same(a, b): act.extra = _build(b); act.nb = act.extra           # out and in again by the same mouth: a second copy stands for the other end
	else:
		if b.node == null: b.node = _build(b)
		act.nb = b.node
	act.na = a.node; var w := maxf(a.half, b.half); act.na.reshape(w); act.nb.reshape(w); act.na.toward(b.slug, b.slug); act.nb.toward(b.slug)
	for i: Node in act.na.get_children() + act.nb.get_children(): (i as MeshInstance3D).layers = LAYER | 1

func _cross(p: Dictionary, e: Dictionary, l: Vector2) -> void:
	if act.is_empty() or act.crossed:
		act = {"a": {}, "b": p, "crossed": true, "dx": 0.0, "dx0": 0.0, "u_in": -l.y, "u_out": -l.y, "to": main.slug, "speed": e.speed, "X0": -1.0, "X": BORE - l.x, "t0": 0, "list": portals}
		if p.node == null: p.node = _build(p)
		act.nb = p.node; return
	if not is_same(act.b, p): _far(p)
	if is_same(act.a, p): act.na = act.extra; act.nb = p.node; act.na.toward(p.slug, p.slug)
	act.crossed = true; act.u_out = -l.y; act.hold = 0.6; act.X0 = act.X
	main.cam._yaw = wrapf(main.cam._yaw + p.yaw + PI - act.a.yaw, -PI, PI)
	_card_level = 1.0; _inject(p)
	log_line.append("crossed into %s, X %.1f, lanes %.1f to %.1f" % [main.slug, act.X, act.u_in, act.u_out])

func _end() -> void:
	if act.get("extra") != null: act.extra.queue_free()
	for h: Dictionary in [act.get("a", {}), act.get("b", {})]:
		if h.get("node") == null: continue
		if h.slug != main.slug: h.node.queue_free(); h.node = null
		else: h.node.reshape(h.half); h.node.toward(h.slug)
	for g: Dictionary in _ghosts: _give_back(g)
	_ghosts = []; _seen = {}; act = {}

# ---------------------------------------------------------------- the next place loads while the car drives to the tunnel
func prepare(slug: String) -> void:
	if main.opt.has("talk"): print("prepare ", slug, " source ", WorldSource.find(slug, main.opt.text("world-root")) != null, " tunnel ", Link.have(slug))
	if next.get("slug", "") == slug: return
	cancel()
	var src: Object = WorldSource.find(slug, main.opt.text("world-root"))
	if src == null or not Link.have(slug): return
	var brain: GDScript = load("res://director/director.gd")
	if brain.graph_file(slug, src.dir) == "": return
	next = {"slug": slug, "source": src, "ready": false, "since": Time.get_ticks_msec()}
	var st: Dictionary = main.venue.memory(slug); var job := next
	var ctx := {"slug": slug, "world_dir": src.dir, "world": src.info, "seed": int(main.opt.num("seed", 992)), "civil_unix": main.civil_unix(), "keep": true, "state_dir": "user://state"}
	var th := Thread.new(); job.thread = th
	th.start(func() -> void:
		var d: Node = brain.new(); d.setup(ctx)
		if d.core and not st.is_empty(): d.load_state(st)
		job.director = d)
	for f in Link.files(slug): ResourceLoader.load_threaded_request(f)

func _keep_time(core: Object) -> void: core.local = main.civil_unix(); core.sim.now = core.local; core._saved_at = core.local

func cancel() -> void:
	if next.is_empty(): return
	if next.has("thread"): next.thread.wait_to_finish()
	if next.has("director"): next.director.free()
	if next.has("tiles"): next.tiles.free()
	next = {}

func _load_next() -> void:
	if next.is_empty(): return
	if next.has("thread"):
		if next.thread.is_alive(): return
		next.thread.wait_to_finish(); next.erase("thread")
		if next.director.core == null: next.director.free(); next = {}; return
		next.portals = find_portals(next.director.core.graph, next.slug)
		var good: Array = next.portals.filter(func(p: Dictionary) -> bool: return p.in >= 0)
		var deep := func(p: Dictionary) -> int: var q := world(p, Vector2(-Link.OPEN - 60.0, 0)); return next.source.depth(q.x, q.y)      # built ground before the mouth
		good = good.filter(func(p: Dictionary) -> bool: return deep.call(p) > 0)
		if main.opt.has("arrive"): good = good.filter(func(p: Dictionary) -> bool: return next.director.core.graph.names[next.director.core.graph.edge_name[p.in]] == main.opt.text("arrive"))
		if good.is_empty(): log_line.append("%s has no tunnel mouth on built ground" % next.slug); next.dead = true; return
		next.portal = good[hash([int(main.civil_unix() / 8640.0), main.opt.num("seed", 992)]) % good.size()]
		var t := Streamer.new(); t.radius = minf(main.tiles.radius, 1000.0); t.budget_mb = main.tiles.budget_mb * 0.6; t.max_jobs = 2; t.start(next.source); next.tiles = t
		# The car already waits at the start of the tunnel over there; at the join only its speed and the time have to be set.
		var st: Dictionary = next.director.save_state(); st.edge = next.portal.in; st.s = 6.0; next.director.load_state(st)
		t.rebase(PackedFloat64Array([snappedf(next.portal.x, 256.0), 0.0, snappedf(next.portal.z, 256.0)]))
	if next.get("dead", false): return
	var p: Dictionary = next.portal; var q := world(p, Vector2(-Link.OPEN, 0)); next.tiles.update(q.x, q.y, PackedFloat64Array())
	_keep_time(next.director.core)
	if not next.ready and next.tiles.jobs.is_empty() and next.tiles._tick > 12 and next.tiles._tick % 6 == 1 and next.tiles._missing(q.x, q.y, PackedFloat64Array()) == 0:
		next.ready = true; log_line.append("%s ready after %.1f s, %d tiles, %.0f MB" % [next.slug, (Time.get_ticks_msec() - next.since) / 1000.0, next.tiles.loaded.size(), next.tiles.used_mb])

## The director names the new place from inside the dark: from this call on the app lives there. No drawing happens in between.
func swap(slug: String) -> bool:
	if act.is_empty() or act.to != slug or next.get("slug", "") != slug or not next.ready: return false
	var d: Node = next.director; var core: Object = d.core; var g: Object = core.graph; var t: Streamer = next.tiles; var old: Streamer = main.tiles
	main.venue.remember(main.slug, main.director.save_state())
	if main.director.is_connected("place_due", main.venue.due): main.director.disconnect("place_due", main.venue.due)
	main.director.queue_free(); main.director = d; main.add_child(d); d.connect("place_due", main.venue.due)
	main.slug = slug; var i: Array = Places.INFO.get(slug, ["", 0.0, 0.0, 0.0]); main.place = {"lat": i[1], "lon": i[2], "utc_offset_hours": i[3], "sea_level": 0.0}; main.place.merge(next.source.info, true)
	core.travel = false; core.fixed_place = slug; core.opened = Places.ORDER[core.Clock.slot(main.civil_unix())]
	_keep_time(core); core._conditions(); core.sim.place(0, "porsche", core.sim.lane_of(0), 6.0, act.speed); d.now = core.frame(0.0, false)
	# Tiles enter the scene two a frame, nearest first, while the mouth ahead is still only glare.
	for k: Vector2i in t.loaded: _arriving.append([t._distance(k, next.portal.x, next.portal.z), t.loaded[k].node])
	_arriving.sort_custom(func(a: Array, b: Array) -> bool: return a[0] < b[0]); t.loaded.values().map(func(v: Dictionary) -> void: t.remove_child(v.node))
	for v: Dictionary in old.loaded.values(): _leaving_tiles.append(v.node)
	old.loaded.clear(); old.jobs.clear(); old.source = null; old.hide(); _leaving_tiles.append(old)
	t.radius = old.radius; t.budget_mb = old.budget_mb; t.max_jobs = old.max_jobs; main.tiles = t; main.add_child(t)
	main.origin = t.origin.duplicate(); RenderingServer.global_shader_parameter_set("p992_origin", Vector3(t.origin[0], 0.0, t.origin[2]))
	portals = next.portals; _of = d
	next = {}; main.venue.arrived(slug); return true

# ---------------------------------------------------------------- cars ahead of us in the tunnel
func _follow(delta: float) -> void:
	if act.is_empty() or act.crossed or act.b.is_empty(): return
	var now := {}
	for t: Dictionary in main.director.traffic():
		var l := local(act.a, t.x, t.z)
		if l.x > BORE - 40.0 and l.x < BORE + 8.0 and absf(l.y) < act.a.half and cos(t.yaw - act.a.yaw) > 0.5: now[t.id] = {"kind": t.kind, "seed": t.seed, "X": l.x - BORE, "u": l.y, "v": t.speed}
	for id: Variant in _seen:
		if not now.has(id) and _seen[id].X > -8.0 and _seen[id].X > act.X + 4.0: var g: Dictionary = _seen[id]; g.node = main._traffic_car(g.kind, int(g.seed)); _ghosts.append(g)
	_seen = now
	for g: Dictionary in _ghosts.duplicate():
		g.X += g.v * delta
		if g.X > BORE + 30.0: _give_back(g); _ghosts.erase(g); continue
		var x_in: float = BORE - g.X; var c := {"id": g.seed, "seed": g.seed, "kind": g.kind, "speed": g.v, "x": 0.0, "y": 0.0, "z": -g.X, "yaw": 0.0, "steer": 0.0, "brake": 0.0, "night": main.rig.night, "lamps": true, "lights": true}
		g.node.transform = _joined() * Transform3D(Basis(), Vector3(g.u, Link.rise(act.b.rise, x_in) - Link.rise(act.b.rise, BORE), -g.X))
		if g.node.has_method("drive"): g.node.drive(c, delta)

func _give_back(g: Dictionary) -> void:
	if g.get("node") == null: return
	g.node.hide(); main._spare.get_or_add(g.kind, []).append(g.node); g.node = null

## Into the new traffic with the same looks; whatever the simulation had set up inside our tunnel goes, because it would appear from nothing.
func _inject(p: Dictionary) -> void:
	var c := _core(); var s: Object = c.sim; var g: Object = c.graph
	for i in range(1, s.CAP):
		if s.on[i] == 1 and g.edge_of(s.lane_of(i)) in [p.in, p.out]: s.remove(i)
	for q: Dictionary in _ghosts:
		var i := 1
		while i < s.CAP and s.on[i] == 1: i += 1
		if i < s.CAP and q.X > 14.0 and q.X < g.lane_len[g.edge_lane0[p.in]] - 4.0:
			var n: int = g.edge_lanes[p.in]; s.place(i, q.kind, g.edge_lane0[p.in] + clampi(n - 1 - int((q.u + n * 1.65) / 3.3), 0, n - 1), q.X, q.v); s.seed_of[i] = int(q.seed)
		_give_back(q)
	_ghosts = []; _seen = {}; main.director.now = c.frame(0.0, false)

# ---------------------------------------------------------------- each picture
## Transform of the join in the world that holds now, looking along the drive.
func _joined() -> Transform3D:
	if act.crossed: return act.nb.transform * Transform3D(Basis(Vector3.UP, PI), Vector3(0, Link.rise(act.b.rise, BORE), -BORE))
	return act.na.transform * Transform3D(Basis(), Vector3(0, Link.rise(act.a.rise, BORE), -BORE))

func frame(e: Dictionary, w: Dictionary, delta: float) -> void:
	_dt = delta
	if main.director == null: return
	if _of != main.director: _list()
	var budget := 1
	for p: Dictionary in portals:
		var held: bool = act.has("a") and (is_same(p, act.a) or is_same(p, act.b)); var d := Vector2(p.x - e.x, p.z - e.z).length()
		if p.node == null and budget > 0 and (d < NEAR or held): p.node = _build(p); budget -= 1
		elif p.node and d > NEAR * 1.25 and not held: p.node.queue_free(); p.node = null
		if p.node: p.node.visible = held or inside < 3.0        # from inside only the own bore is to be seen
		if p.node: p.node.transform = main.pose({"x": p.x, "y": p.y, "z": p.z, "yaw": p.yaw})
	var rig: Node = main.rig; var sky: Vector3 = rig.sky_klux * 1000.0 / PI; inside = -999.0
	if not act.is_empty():
		var a: Dictionary = act.a; var b: Dictionary = act.b
		if act.crossed and act.get("na") != null: act.na.transform = _joined() * Transform3D(Basis(), Vector3(0, -Link.rise(a.rise, BORE), BORE))
		elif not act.crossed and act.get("nb") != null: act.nb.transform = _joined() * Transform3D(Basis(Vector3.UP, PI), Vector3(0, -Link.rise(b.rise, BORE), -BORE))
		inside = BORE - absf(x_now - 6.6) if x_now < INF else -999.0
	for p: Dictionary in portals: if p.node: p.node.daylight(sky)
	if act.get("nb") != null: act.nb.daylight(sky)
	if act.get("na") != null: act.na.daylight(act.get("sky_a", sky) if act.crossed else sky)
	if not act.is_empty() and not act.crossed: act.sky_a = sky
	if act.has("b") and not act.b.is_empty() or act.is_empty() or act.crossed: _follow(delta)
	_light(w, delta, sky)
	for i in 2:
		if not _arriving.is_empty(): var q: Array = _arriving.pop_front(); if is_instance_valid(q[1]): main.tiles.add_child(q[1])
		if not _leaving_tiles.is_empty(): var n: Variant = _leaving_tiles.pop_front(); if is_instance_valid(n): n.queue_free()
	_load_next()

func _light(w: Dictionary, delta: float, sky: Vector3) -> void:
	var rig: Node = main.rig; var k := smoothstep(-6.0, 30.0, inside); rig.enclosed = k
	var veil := 1.0 - smoothstep(-10.0, 5.0, inside)
	if veil < 1.0: var c: Color = rig.air.esky; c.a *= veil; rig.air.esky = c
	# Far from both mouths nothing may mirror or fill from the sky; nearer, the probe below does it.
	var deep: bool = inside > 45.0; var env: Environment = rig.env
	if deep != _deep: _deep = deep; env.reflected_light_source = Environment.REFLECTION_SOURCE_DISABLED if deep else Environment.REFLECTION_SOURCE_SKY; env.ambient_light_source = Environment.AMBIENT_SOURCE_DISABLED if deep else Environment.AMBIENT_SOURCE_SKY
	if k > 0.0:                                                          # no daylight haze between the car and a tunnel wall
		for n: String in ["rain", "snowfall"]: if w.has(n): w[n] = w[n] * (1.0 - smoothstep(-1.0, 4.0, inside))       # nor rain under the roof
	_probe.visible = inside > -45.0
	var lamps := []
	if not act.is_empty() and inside > -50.0:
		var j := _joined(); _probe.transform = j; _probe.origin_offset = Vector3(0, 2.2, clampf(-x_now - 9.0, -BORE + 6.0, BORE - 6.0)); var tone := Color(0, 0, 0); var sum := 0.0
		for n: Node3D in [act.get("na"), act.get("nb")]:
			if n == null: continue
			for l: Array in n.lamps:
				var v: Vector3 = l[0]; v.x += clampf(v.x / 6.0, -1.0, 1.0) * (n.width_at(-v.z) - 6.0); v.y += Link.rise(n.slope, -v.z)
				var at: Vector3 = n.transform * v; var d := at.distance_to(main.car.position)
				if d < 30.0: lamps.append([d, at, l[1], l[2]]); tone += l[1] * (30.0 - d); sum += 30.0 - d
		lamps.sort_custom(func(p: Array, q: Array) -> bool: return p[0] < q[0])
		if sum > 0.0 and k > 0.0:                                # the camera balances for the lamps it is under, though never fully
			var t := Vector3(tone.r, tone.g, tone.b) / sum; var g := Vector3(pow(t.x, -0.6), pow(t.y, -0.6), pow(t.z, -0.6)); g /= g.dot(Vector3(0.2126, 0.7152, 0.0722)); rig.lens.balance = rig.lens.balance.lerp(g, k)
		_probe.ambient_color = (tone / sum if sum > 0.0 else Color(1, 1, 1)); _probe.ambient_color_energy = 14.0 * clampf(sum / 60.0, 0.06, 1.0)
	for i in _pool.size():
		var l := _pool[i]; l.visible = i < lamps.size()
		if l.visible: l.position = lamps[i][1]; l.light_color = (lamps[i][2] as Color).linear_to_srgb(); l.light_intensity_lumens = 15000.0 * clampf(lamps[i][3] / 220.0, 0.4, 2.0) * smoothstep(30.0, 20.0, lamps[i][0])
	# What stands before the far mouth is not there yet: until its tiles are in the scene it is glare, as daylight is to eyes used to a tunnel.
	var show := 0.0
	if not act.is_empty() and not act.b.is_empty():
		if not act.crossed: show = 1.0; _card_level = 1.0
		else: _card_level = move_toward(_card_level, 0.0 if _arriving.is_empty() and main.tiles.late == 0 else 1.0, delta / 1.2); show = _card_level
	_card.visible = show > 0.0
	if _card.visible:
		_card.transform = _joined() * Transform3D(Basis(), Vector3(0, 4.0 + Link.rise(act.b.rise, 0.0) - Link.rise(act.b.rise, BORE), -BORE - 3.0))
		var m: ShaderMaterial = _card.material_override; m.set_shader_parameter("nits", sky * 0.8); m.set_shader_parameter("level", show)
