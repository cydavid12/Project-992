extends Node
## Says what was going on in every picture that came far too late. One line each in the log, the same entries in endurance_report.json:
##   P992 hitch 412 ms at km 5.12 (312 s): scripts 31, drawing 240, waiting 141 | gpu 38 | pipelines while drawing 2, specialised 3 | tile (5, 3) step 2 | plants: 1 tile, 14 uploads | +22 MB textures
## scripts: from the start of the frame until drawing began. drawing: the engine's own work for the picture, with every upload and every wait inside it. waiting: the rest,
## that is the chip, the display and what the system did. Cost: a dozen numbers read a frame. Off: P992_NO_HITCHES=1.
const FIRST_S := 6.0             # after a start or a jump everything loads at once
const MOST := 200                # lines a run
var main: Node3D
var limit := 120.0               # ms
var list: Array[Dictionary] = []
var count := 0
var own := 0                     # frames that somebody announced as his own (the endurance report asking the system): not counted
var _begin := 0; var _draw := 0; var _done := 0; var _was := {}; var _resumes := -1; var _calm_from := 0
var _last := {}                  # ms of the frame that ended last: scripts, drawing

func _init() -> void: process_priority = -9999; name = "Hitches"
func _ready() -> void:
	if OS.has_environment("P992_NO_HITCHES"): set_process(false); return
	RenderingServer.frame_pre_draw.connect(func() -> void: _draw = Time.get_ticks_usec())
	RenderingServer.frame_post_draw.connect(func() -> void: _done = Time.get_ticks_usec())

func _process(_d: float) -> void:
	var now := Time.get_ticks_usec(); var ms := (now - _begin) / 1000.0
	if _begin > 0:
		var scripts := (_draw - _begin) / 1000.0 if _draw > _begin else ms; var drawing := (_done - _draw) / 1000.0 if _done > _draw and _draw > _begin else 0.0
		look(ms, scripts, drawing, now)
	_begin = now; own = maxi(own - 1, 0)

## One frame from the start of its scripts to the start of the next one's.
func look(ms: float, scripts: float, drawing: float, now: int) -> void:
	var is_ := _state()
	if main.warm and not main.warm.done: _calm_from = now + int(FIRST_S * 1e6)      # the still picture stands before everything
	if main.resumes != _resumes: _resumes = main.resumes; _calm_from = now + int(FIRST_S * 1e6)
	if ms > limit and own == 0 and now > _calm_from and not _was.is_empty():
		count += 1; var e := {"ms": roundi(ms), "scripts": roundi(scripts), "drawing": roundi(drawing), "waiting": roundi(maxf(ms - scripts - drawing, 0.0)), "s": roundi(now / 1e6), "km": _km(), "why": reasons(_was, is_)}
		if list.size() < MOST: list.append(e); print("P992 hitch %d ms at km %.2f (%d s): scripts %d, drawing %d, waiting %d | gpu %d%s" % [e.ms, e.km, e.s, e.scripts, e.drawing, e.waiting, roundi(main.gpu_ms()), "".join(e.why.map(func(q: String) -> String: return " | " + q))])
	_was = is_

func _state() -> Dictionary:
	var R := RenderingServer; var t: Streamer = main.tiles; var f: Object = main.nature.field if is_instance_valid(main.nature) else null
	return {"draw": R.get_rendering_info(R.RENDERING_INFO_PIPELINE_COMPILATIONS_DRAW) + R.get_rendering_info(R.RENDERING_INFO_PIPELINE_COMPILATIONS_CANVAS), "special": R.get_rendering_info(R.RENDERING_INFO_PIPELINE_COMPILATIONS_SPECIALIZATION),
		"ahead": R.get_rendering_info(R.RENDERING_INFO_PIPELINE_COMPILATIONS_MESH) + R.get_rendering_info(R.RENDERING_INFO_PIPELINE_COMPILATIONS_SURFACE),
		"tex": R.get_rendering_info(R.RENDERING_INFO_TEXTURE_MEM_USED) / 1048576.0, "buf": R.get_rendering_info(R.RENDERING_INFO_BUFFER_MEM_USED) / 1048576.0, "nodes": int(Performance.get_monitor(Performance.OBJECT_NODE_COUNT)),
		"tile": "%s step %d" % [t._entry.t, t._entry.stage] if not t._entry.is_empty() else "", "added": t.added, "gone": t._gone.size(), "loading": t.jobs.size(),
		"plants": f.tiles.size() if f else 0, "sets": f.sets.size() if f else 0, "uploads": f.uploads if f else 0, "rows": Rows.came, "traffic": main._traffic.size()}

## What changed between two frames, the likeliest cause first.
static func reasons(a: Dictionary, b: Dictionary) -> Array:
	var out := []
	if b.draw != a.draw: out.append("pipelines while drawing %d" % (b.draw - a.draw))
	if b.special != a.special: out.append("specialised %d" % (b.special - a.special))
	if b.ahead != a.ahead: out.append("prepared %d" % (b.ahead - a.ahead))
	if b.tile != "" or a.tile != "": out.append("tile %s" % (b.tile if b.tile != "" else a.tile + ", shown"))
	if b.gone < a.gone: out.append("a tile freed")
	if b.plants != a.plants or b.sets != a.sets or b.uploads - a.uploads > 24: out.append("plants: %+d tiles, %+d sets, %d uploads" % [b.plants - a.plants, b.sets - a.sets, b.uploads - a.uploads])
	if b.rows != a.rows: out.append("%d rows came" % (b.rows - a.rows))
	if absf(b.tex - a.tex) >= 1.0 or absf(b.buf - a.buf) >= 1.0: out.append("%+d MB textures, %+d MB buffers" % [roundi(b.tex - a.tex), roundi(b.buf - a.buf)])
	if absi(b.nodes - a.nodes) >= 20: out.append("%+d nodes" % (b.nodes - a.nodes))
	if b.traffic > a.traffic: out.append("%d cars came" % (b.traffic - a.traffic))
	if out.is_empty(): out.append("nothing of ours changed, %d tiles loading" % b.loading)
	return out

func _km() -> float:
	var core: Variant = main.director.get("core") if main.director else null; var way := SetPath.of(core) if core else null
	if way == null: return -1.0
	var e: Dictionary = main.director.ego(); var there := way.nearest(e.x, e.z); return there.km if not there.is_empty() else -1.0
