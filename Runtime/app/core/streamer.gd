class_name Streamer extends Node3D
## Loads world tiles ahead of the route on worker threads, swaps levels of detail, and frees what is behind. One finished tile enters
## the scene per frame at most. `source` is either a TileSet3D folder (world.json) or a stand-in with the same three methods:
##   wanted(x, z, radius) -> Array[Vector2i]    lods(tile) -> Array of {max_distance, bytes}    begin/poll/take(tile, lod)
signal entered(node: Node3D, tile: Vector2i, lod: int)
var source: Object
var tile_size := 256.0
var radius := 1400.0
var budget_mb := 2500.0
var max_jobs := 3
var origin := PackedFloat64Array([0.0, 0.0, 0.0])
var loaded := {}      # Vector2i -> {lod, node, bytes}
var jobs := {}        # Vector2i -> lod
var used_mb := 0.0
var added := 0
var late := 0         # tiles missing inside 150 m of the car
var pending_mb := 0.0 # of the tiles being loaded now
var patience_s := 60.0 # loading at once ends when nothing has arrived for so long
var _failed := {}     # Vector2i -> [times, next try in msec]: a tile that did not load is asked for again, ever more seldom, never in every plan
var _tick := 0
var _at_once := false
var _shaders := {}    # every shader a tile has brought, kept for good: it costs almost nothing, while compiling it again after a jump takes seconds

func start(src: Object) -> void:
	for t: Vector2i in loaded: (loaded[t].node as Node3D).queue_free()
	loaded.clear(); jobs.clear(); _failed.clear(); used_mb = 0.0; pending_mb = 0.0; source = src; tile_size = src.tile_size

func rebase(o: PackedFloat64Array) -> void:
	origin = o
	for t: Vector2i in loaded: _place(loaded[t].node, t)

func _place(n: Node3D, t: Vector2i) -> void: n.position = Vector3(t.x * tile_size - origin[0], -origin[1], t.y * tile_size - origin[2])

func _distance(t: Vector2i, x: float, z: float) -> float:
	var dx := maxf(maxf(t.x * tile_size - x, x - (t.x + 1) * tile_size), 0.0)
	var dz := maxf(maxf(t.y * tile_size - z, z - (t.y + 1) * tile_size), 0.0)
	return sqrt(dx * dx + dz * dz)

func _lod(t: Vector2i, d: float) -> int:
	var l: Array = source.lods(t)
	var held: int = loaded[t].lod if loaded.has(t) else -1
	for i in l.size():
		if d <= float(l[i].max_distance) * (1.12 if i == held else 1.0): return i
	return -1

## `ahead`: x, y, z triplets along the coming route, nearest first. `eager` finishes everything near before returning (start, screenshots).
func update(x: float, z: float, ahead: PackedFloat64Array, eager := false) -> void:
	if source == null: return
	_tick += 1
	if eager: _load_at_once(x, z, ahead); return
	if _tick % 6 == 0: _plan(x, z, ahead)
	_collect(1)

## Ends when every tile that belongs here and fits the budget is there, however long that takes on a slow machine; it gives up only when loading stands still.
func _load_at_once(x: float, z: float, ahead: PackedFloat64Array) -> void:
	var moved := Time.get_ticks_msec(); var had := added; _at_once = true
	while true:
		_plan(x, z, ahead); _collect(8)
		if jobs.is_empty() and _missing(x, z, ahead) == 0: break
		if added != had: had = added; moved = Time.get_ticks_msec()
		elif Time.get_ticks_msec() - moved > patience_s * 1000.0:
			push_warning("streamer: loading stands still for %d s: %d tiles missing, waiting for %s, %d of %d MB used" % [int(patience_s), _missing(x, z, ahead), jobs, int(used_mb), int(budget_mb)]); break
		OS.delay_msec(5)
	_at_once = false

func _need(x: float, z: float, ahead: PackedFloat64Array) -> Dictionary:
	var need := {}   # tile -> [priority, distance]
	for t: Vector2i in source.wanted(x, z, radius):
		var d := _distance(t, x, z); need[t] = [d, d]
	var n := ahead.size() / 3
	for i in n:
		var ax := ahead[i * 3]; var az := ahead[i * 3 + 2]
		for t: Vector2i in source.wanted(ax, az, tile_size * 0.6):
			var d := _distance(t, x, z)
			if not need.has(t): need[t] = [d * 0.5, d]
			else: need[t][0] = minf(need[t][0], d * 0.5)
	return need

## Does this tile fit the budget? What the car can reach is always loaded.
func _fits(t: Vector2i, lod: int, d: float) -> bool: return d <= 200.0 or loaded.has(t) or used_mb + pending_mb + _mb(t, lod) <= budget_mb
func _mb(t: Vector2i, lod: int) -> float: return float(source.lods(t)[lod].bytes) / 1048576.0

## Tiles that belong here, fit the budget and are not there yet.
func _missing(x: float, z: float, ahead: PackedFloat64Array) -> int:
	var n := 0; var need := _need(x, z, ahead)
	for t: Vector2i in need:
		if loaded.has(t) or _rests(t): continue
		var lod := _lod(t, need[t][1])
		if lod >= 0 and (jobs.has(t) or _fits(t, lod, need[t][1])): n += 1
	return n

func _plan(x: float, z: float, ahead: PackedFloat64Array) -> void:
	var need := _need(x, z, ahead); var order := need.keys()
	order.sort_custom(func(a: Vector2i, b: Vector2i) -> bool: return need[a][0] < need[b][0])
	for t: Vector2i in loaded.keys():
		if not need.has(t) and _distance(t, x, z) > radius * 1.1: _drop(t)
	# Over budget: the farthest tiles go first, never those the car can reach.
	if used_mb > budget_mb:
		for i in range(order.size() - 1, -1, -1):
			var t: Vector2i = order[i]
			if used_mb <= budget_mb * 0.95 or need[t][1] < 200.0: break
			if loaded.has(t): _drop(t)
	late = 0
	for t: Vector2i in order:
		if need[t][1] < 150.0 and not loaded.has(t): late += 1
		if jobs.size() >= max_jobs: continue
		if jobs.has(t) or _rests(t): continue
		var lod := _lod(t, need[t][1])
		if lod < 0 or (loaded.has(t) and loaded[t].lod == lod): continue
		if not _fits(t, lod, need[t][1]): continue
		if source.begin(t, lod): jobs[t] = lod; pending_mb += _mb(t, lod)
		else: _fail(t, lod)

## One hiccup of the disk must not leave a hole in the road for the rest of the night: again after 2, 8, 32 s and so on, at most every 5 minutes.
const TELL := 3        # a broken tile is reported so many times, not every lap
func _rests(t: Vector2i) -> bool: return _failed.has(t) and Time.get_ticks_msec() < int(_failed[t][1])
func _fail(t: Vector2i, lod: int) -> void:
	var n: int = _failed[t][0] + 1 if _failed.has(t) else 1
	_failed[t] = [n, Time.get_ticks_msec() + int(minf(2.0 * pow(4.0, mini(n - 1, 6)), 300.0) * 1000.0)]
	if n <= TELL: push_warning("tile %s lod %d failed (%d)" % [t, lod, n])

func _collect(limit: int) -> void:
	var done := 0
	for t: Vector2i in jobs.keys():
		if done >= limit: return
		var state: int = source.poll(t, jobs[t])
		if state == 0: continue
		var lod: int = jobs[t]; jobs.erase(t); pending_mb = maxf(pending_mb - _mb(t, lod), 0.0)
		var n: Node3D = source.take(t, lod) if state == 1 else null
		if n == null: _fail(t, lod); continue
		_failed.erase(t)
		if loaded.has(t): _drop(t)
		StreetLights.announce(n); StreetSignals.announce(n); _place(n, t); add_child(n); _keep_shaders(n); entered.emit(n, t, lod)
		var mb := _mb(t, lod)
		loaded[t] = {"lod": lod, "node": n, "bytes": mb}; used_mb += mb; added += 1; done += 1

func _keep_shaders(tile: Node3D) -> void:
	for g: GeometryInstance3D in tile.find_children("*", "GeometryInstance3D", true, false):
		var mesh: Mesh = g.mesh if g is MeshInstance3D else g.multimesh.mesh if g is MultiMeshInstance3D and g.multimesh else null; var m := g.material_override
		if m is ShaderMaterial: _shaders[m.shader] = true
		if mesh: for i in mesh.get_surface_count(): m = mesh.surface_get_material(i); if m is ShaderMaterial: _shaders[m.shader] = true

func _drop(t: Vector2i) -> void:
	used_mb -= loaded[t].bytes; var n: Node3D = loaded[t].node; loaded.erase(t)
	if _at_once: n.free()          # a jump: no frame ends while everything new is loaded, so waiting for one would keep the old place in memory beside it
	else: n.queue_free()
