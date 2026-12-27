extends Node
## --profile [--out=<folder>]: where does the time of a frame go? The Porsche stands at fixed kilometres of the Miami drive; everything is held still,
## then one thing at a time is switched off or lowered, measured and put back. Writes report.json and profile.md and quits with code 0.
## --profile=passes   only the baselines (run it with and without --gpu-profile to see what the marks themselves cost); with Godot's own --gpu-profile in front of the "--" also the milliseconds of every render pass
## --pictures   also keeps the picture of every switch
## --limit=330        seconds from the start of the program after which it writes what it has      --spots=ocean-day,brickell      --switches=ssr,glow
## --frames=N --settle=N --warm=N    fixed numbers of frames instead of those worked out from the time left (software renderer)
const DATE := "2026-12-18T"
const SPOTS := [
	{"id": "ocean-day", "km": 0.7, "street": "Ocean Drive", "time": "10:00", "weather": "clear"},
	{"id": "ocean-dusk", "km": 0.7, "street": "Ocean Drive", "time": "17:50", "weather": "clear"},
	{"id": "ocean-night", "km": 0.7, "street": "Ocean Drive", "time": "21:00", "weather": "clear"},
	{"id": "ocean-rain", "km": 0.7, "street": "Ocean Drive", "time": "19:30", "weather": "rain"},
	{"id": "causeway", "km": 5.5, "street": "MacArthur Causeway", "time": "10:00", "weather": "clear"},
	{"id": "brickell", "km": 11.6, "street": "Brickell Avenue", "time": "10:00", "weather": "clear"}]
const LABEL := {
	"rain": "rain, splashes and spray off",
	"ssr": "SSR off", "ssao": "SSAO off", "ssil": "SSIL off", "fog": "volumetric fog off", "glow": "glow off", "probes": "reflection probes hidden", "sun_size": "sun shadow map at half size",
	"sun_far": "sun shadow distance halved", "lamp_shadows": "lamp and headlamp shadows off", "lamp_count": "half of the lamps lit (nearest stay)", "plants": "plants hidden", "plant_shadows": "plants: shadows only off",
	"cast": "people and events hidden", "parked": "parked cars hidden", "traffic": "traffic hidden", "facade_parts": "facades: small parts hidden", "street_parts": "streets: furniture and small parts hidden",
	"clouds": "clouds off (maps, shade, sky)", "ocean": "ocean off (mesh and simulation)", "msaa": "MSAA off", "motion_blur": "motion blur off (camera swaying)", "scale_077": "render scale 0.77", "scale_067": "render scale 0.67",
	"sun_shadows": "all sun and moon shadows off", "city_shadows": "city in the shadow passes: off", "small_shadows": "small street and facade parts: shadows only off", "lod": "mesh detail threshold doubled",
	"mirror": "sea mirror off (night)", "film": "air, blur and film passes off", "upscaler": "temporal upscaler off (plain scaling)", "cut_people": "shadow cut undone: whole people in sun and moon light", "cut_near": "shadow cut undone: all people in lamp light", "cut_lamps": "shadow cut undone: fixed lamps, large atlas", "cut_parts": "shadow cut undone: ground, houses, small parts, distant cars in lamp light",
	"cut_cars": "shadow cut undone: finest car models", "cut_faint": "shadow cut undone: moon or sun too weak to see", "cut_all": "all shadow cuts undone (as before them)",
	"cut_dof": "speed cut turned round: no depth of field", "cut_finish": "speed cut turned round: vignette and grain without reading the screen (day)", "cut_glow": "speed cut turned round: glare enlarged simply", "cut_contact": "speed cut turned round: no contact shadows (SSCS)",
	"cut_ssr": "speed cut turned round: SSR on wet streets only", "cut_lamp_count": "speed cut turned round: 20 real lamps, not 28", "cut_far": "speed cut turned round: plain shaders beyond 25 m", "cut_once": "speed cut turned round: nothing read whose share is 0", "cut_leaves": "speed cut turned round: coarser plants a quarter nearer",
	"cut_split": "speed cut turned round: one sun map a pixel, not two", "cut_sun": "speed cut turned round: a sun without size (hard shadows)", "cut_prepass": "speed cut turned round: no SSAO, no SSR, no depth pre-pass", "cut_clouds": "speed cut turned round: cloud maps over 144 frames",
	"cut_aniso": "speed cut turned round: anisotropic filter 2x, not 4x", "cut_sunmap": "speed cut turned round: sun map in 16 bits", "cut_sky": "speed cut turned round: sky reflection 128, not 256", "cut_ao": "speed cut turned round: no SSAO by day either, the walls carry their own shade", "cut_dark": "speed cut turned round: after dark no SSAO, on dry streets no depth pre-pass", "cut_dark_leaves": "speed cut turned round: after dark coarser plants a quarter nearer", "rung": "the governor's last rung (everything given but render size)", "scale_058": "render scale 0.58 (1705 pixels wide)", "cut_speed": "all speed cuts that are on: undone",
	"brighter": "diagnosis: exposed 1.5 stops brighter", "probe_draw": "while a reflection probe is being redrawn", "skyline": "far skyline hidden"}
const CUTS := {"cut_people": "light_people", "cut_near": "near_people", "cut_lamps": "few_lamps", "cut_parts": "lamp_parts", "cut_cars": "light_cars", "cut_faint": "faint_light"}
const SPEED := {"cut_dof": "no_dof", "cut_finish": "light_finish", "cut_glow": "plain_glow", "cut_contact": "no_contact", "cut_ssr": "dry_ssr", "cut_lamp_count": "fewer_lamps", "cut_far": "far_plain", "cut_once": "once", "cut_leaves": "fewer_leaves",
	"cut_split": "one_split", "cut_sun": "plain_sun", "cut_prepass": "no_prepass", "cut_clouds": "slow_clouds", "cut_aniso": "less_aniso", "cut_sunmap": "thin_sun", "cut_sky": "small_sky", "cut_dark": "dark_plain", "cut_dark_leaves": "dark_leaves", "cut_ao": "no_ao"}      # core/speed_plan.gd; on ones are taken off, off ones put on
## --switches=new: what has never been measured on a Mac yet, dearest guess first.
const FRESH := ["cut_prepass", "cut_split", "cut_sun", "cut_clouds", "cut_aniso", "cut_sunmap", "cut_sky", "cut_contact", "cut_dark", "cut_dark_leaves", "cut_ao", "cut_ssr", "rung", "scale_058", "ssao", "ssr", "clouds", "mirror", "probes", "sun_far"]
const PARTS := ["plants", "cast", "parked", "traffic", "facade_parts", "street_parts", "ocean"]
const COMPILED := [RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_CANVAS, RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_MESH, RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_SURFACE,
	RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_DRAW, RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_SPECIALIZATION]
const BY_COUNT := ["sun_far", "lamp_shadows", "plants", "plant_shadows", "cast", "parked", "traffic", "facade_parts", "street_parts", "sun_shadows", "city_shadows", "small_shadows", "lod", "cut_people", "cut_near", "cut_parts", "cut_cars", "cut_faint", "cut_all", "skyline"]      # these must change what is drawn
const BY_SIZE := ["scale_077", "scale_067", "scale_058", "msaa", "upscaler"]      # another picture size or method: read back from the engine, that is proof enough
const FIELDS := 10               # changed fields of the 40 x 26 picture that count as a changed picture
const EVERY := 6                 # switches between two baselines
const RESERVE := 6.0             # seconds kept for the last writing

## The clouds' share of the sky machine left out: it still makes air and sky.
class Cloudless extends P992AtmoGPU:
	var real: P992AtmoGPU
	func _init(r: P992AtmoGPU) -> void: real = r; ready = r.ready; map_size = r.map_size; map_sizes = r.map_sizes; cloud_tex = r.cloud_tex; sky_tex = r.sky_tex; trans_tex = r.trans_tex; shadow_tex = r.shadow_tex; aerial_tex = r.aerial_tex; shade_at_camera = r.shade_at_camera
	func frame(params: PackedFloat32Array, air: bool, sky: bool, shadow: bool, _target: int) -> void: real.frame(params, air, sky, shadow, -1)
	func resize_map(_i: int) -> void: pass      # no cloud map is written here, and this one has none

## The engine marks no time between our own lens pass and its MetalFX upscaler: "Process Post Transparent Compositor Effects" held both. This empty effect
## comes last and sets the missing mark, only when time marks are being taken (--gpu-profile).
class Mark extends CompositorEffect:
	func _init() -> void: effect_callback_type = EFFECT_CALLBACK_TYPE_POST_TRANSPARENT
	func _render_callback(_t: int, _r: RenderData) -> void:
		var rd := RenderingServer.get_rendering_device()
		if rd and rd.get_captured_timestamps_count() >= 8: rd.capture_timestamp("Temporal upscaler MetalFX (own mark)")

var main: Node3D
var limit := 330.0
var dir := ""
var report := {}
var _drive := 0.0                # seconds per frame the scene moves on; 0 = it stands still
var _warming := false
var _sway := false
var _flip := false
var _redraw := false
var _hold: Array = []            # what is switched now: [object or null, property or Callable, wanted, before]
var _still := Node3D.new()       # stands in for the ocean node while the ocean is off
var _spot_end := 0.0
var _frame_s := 0.05
var _pic_i := 0

static func prepare(opt: Options) -> void:
	var first: Dictionary = chosen(opt)[0]
	for kv: Array in [["world", "miami"], ["preset", "balanced"], ["seed", "992"], ["no-label", "1"]]: if not opt.has(kv[0]): opt.values[kv[0]] = kv[1]
	opt.values.km = str(first.km); opt.values.time = DATE + first.time; opt.values.weather = first.weather; opt.values.step = str(1.0 / 30.0)

static func chosen(opt: Options) -> Array:
	var ids := opt.text("spots").split(",", false); var out := SPOTS.filter(func(s: Dictionary) -> bool: return ids.is_empty() or s.id in ids)
	return out if not out.is_empty() else SPOTS

func _ready() -> void:
	process_priority = 100; main.set_process(false); _run()

func now() -> float: return Time.get_ticks_msec() / 1000.0

## One frame of the held scene: the app's own frame with no time passing, then the switch on top of it.
func _process(_d: float) -> void:
	main._frame(_drive, false)
	if _warming: main.rig.travel(main.car.position, main.director.route_ahead(260.0, 10.0), main.origin, 1.0 / 30.0)
	if _redraw and not main.rig.probes._live.is_empty():
		for s: Variant in main.rig.probes._live: main.rig.probes._live[s].age = 1e6
		main.rig.travel(main.car.position, main.director.route_ahead(260.0, 10.0), main.origin, 1.0 / 30.0)
	if _sway: _flip = not _flip; main.cam.position += main.cam.basis.z * (0.2 if _flip else -0.2)      # 0.4 m a frame: 43 km/h at 30 frames a second
	_apply(_hold, 2)

func _run() -> void:
	limit = main.opt.num("limit", limit); var mac := OS.get_name() == "macOS"
	if mac: get_window().size = DisplayServer.screen_get_size(); get_window().position = DisplayServer.screen_get_position(); get_window().always_on_top = true; Mac.keep_shown(get_window())      # macOS draws no covered window
	Mac.ask(Mac.ACTIVITY_BEGIN); DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED); Engine.max_fps = 0; main.automatic = false
	dir = main.opt.text("out", OS.get_user_data_dir().path_join("benchmarks/profile-" + Time.get_datetime_string_from_system().replace(":", "").replace("T", "-"))); DirAccess.make_dir_recursive_absolute(dir)
	var comp: Compositor = main.rig.world_env.compositor
	if comp: comp.compositor_effects = comp.compositor_effects + [Mark.new()]
	for i in 3: await RenderingServer.frame_post_draw
	var vp := get_viewport(); var spots := chosen(main.opt)
	# The preset was set while the window was still small, where no fewer than 1700 pixels across means full size. Once more, for the size that is measured.
	if not main.opt.has("scale"): vp.scaling_3d_scale = Presets.clamped(Presets.TABLE[main.preset_name].scale, vp.scaling_3d_mode, vp.get_visible_rect().size.x)
	report = {"schema": "p992.profile/1", "complete": false, "app": ProjectSettings.get_setting("application/config/version"), "engine": Engine.get_version_info().string, "os": OS.get_name() + " " + OS.get_version(),
		"cpu": OS.get_processor_name(), "cores": OS.get_processor_count(), "memory_mb": roundi(OS.get_memory_info().physical / 1048576.0), "gpu": RenderingServer.get_video_adapter_name(), "driver": RenderingServer.get_current_rendering_driver_name(),
		"software_renderer": RenderingServer.get_video_adapter_name().contains("llvmpipe"), "preset": main.preset_name, "picture": [vp.get_visible_rect().size.x, vp.get_visible_rect().size.y], "scale": snappedf(vp.scaling_3d_scale, 0.001), "upscaler": vp.scaling_3d_mode,
		"time_marks": RenderingServer.get_rendering_device() != null and RenderingServer.get_rendering_device().get_captured_timestamps_count() >= 8, "speed_cuts": SPEED.values().filter(func(k: String) -> bool: return main.speed.get(k)),
		"world": main.slug, "stand_ins": Array(main.standins), "seed": 992, "limit_s": limit, "start_s": snappedf(now(), 0.1), "spots": []}
	for i in spots.size():
		var s: Dictionary = spots[i]; var left := limit - RESERVE - now()
		if left < 6.0: report.spots.append({"id": s.id, "skipped": "time limit"}); continue
		_spot_end = now() + left / (spots.size() - i)
		await _open(s, i > 0); await _spot(s); _write()
	report.complete = report.spots.all(func(s: Dictionary) -> bool: return not s.has("skipped") and s.rows.all(func(r: Dictionary) -> bool: return r.status != "not measured (time limit)"))
	report.seconds = snappedf(now(), 0.1); _write(); _still.free()
	print("P992 profile written in ", report.seconds, " s, complete: ", report.complete); get_tree().quit(0)

func _open(s: Dictionary, move: bool) -> void:
	_hold = []; _sway = false; _redraw = false; main.elapsed = 0.0
	main.opt.values.km = str(s.km); main.opt.values.at = ""; main.opt.values.erase("at"); main.weather_fixed = load("res://core/lab.gd").sky_for(s.weather)
	main._set_clock(DATE + s.time)
	var cast := main.get_node_or_null("Cast")
	if cast: cast.set("_world", "")            # the same people and parked cars again, all at once
	if move:
		await get_tree().process_frame            # never from inside the drawing of a frame: textures loaded by other threads would wait for its end, and this for them
		main.resume_after_gap()
	var frames := int(main.opt.num("warm", 40)); _drive = 1.0 / 30.0
	for i in frames: await RenderingServer.frame_post_draw
	_drive = 0.0; main.rig.cut(); _warming = true       # bounce light of this hour, drawn anew
	var probes: Node = main.rig.probes
	for i in maxi(frames, 30) * 3:
		await RenderingServer.frame_post_draw
		if i >= mini(frames, 8) and _arrived() and (probes.settled() or i >= frames * 3): break
	_warming = false
	for i in mini(frames, 8): await RenderingServer.frame_post_draw

## Everything of the city that belongs here has been loaded: no tile may come in between two measurements.
func _arrived() -> bool:
	var e: Dictionary = main.director.ego(); var way: PackedFloat64Array = main.director.route_ahead(900.0, 96.0)
	return main.tiles.jobs.is_empty() and main.tiles._missing(e.x, e.z, way) == 0 and (main.nature == null or main.nature._job < 0)

# ------------------------------------------------------------------ measuring
func _compiled() -> int:
	var n := 0
	for k: int in COMPILED: n += RenderingServer.get_rendering_info(k)
	return n

func _measure(left: int, picture := true) -> Dictionary:
	var fixed := int(main.opt.num("frames", 0)); var least := int(main.opt.num("settle", 8)); var n := fixed if fixed > 0 else frames_for(_spot_end - now(), left, _frame_s, least)
	var quiet := 0; var was := _compiled(); var t0 := now(); var i := 0
	while i < least or (quiet < 3 and i < 60 and now() - t0 < 3.0):
		await RenderingServer.frame_post_draw
		i += 1; var c := _compiled(); quiet = quiet + 1 if c == was else 0; was = c
	var gpu := PackedFloat64Array(); var wall := PackedFloat64Array(); var cpu := PackedFloat64Array(); var last := Time.get_ticks_usec(); var passes := {}
	for k in n:
		await RenderingServer.frame_post_draw
		var t := Time.get_ticks_usec(); wall.append((t - last) / 1000.0); last = t; gpu.append(main.gpu_ms()); cpu.append(main.cpu_ms()); _passes(passes)
	var m := {"gpu": median(gpu), "frame": steady(wall), "cpu": median(cpu), "spread": spread(gpu), "frame_spread": spread(wall), "frames": n, "compiled_while_measuring": _compiled() - was}
	_frame_s = m.frame / 1000.0
	var vp := get_viewport().get_viewport_rid(); var R := RenderingServer
	for q: Array in [["visible", R.VIEWPORT_RENDER_INFO_TYPE_VISIBLE], ["shadow", R.VIEWPORT_RENDER_INFO_TYPE_SHADOW]]:
		m[q[0]] = {"triangles": R.viewport_get_render_info(vp, q[1], R.VIEWPORT_RENDER_INFO_PRIMITIVES_IN_FRAME), "draws": R.viewport_get_render_info(vp, q[1], R.VIEWPORT_RENDER_INFO_DRAW_CALLS_IN_FRAME), "objects": R.viewport_get_render_info(vp, q[1], R.VIEWPORT_RENDER_INFO_OBJECTS_IN_FRAME)}
	if not passes.is_empty():
		m.passes = {}
		for k: String in passes: m.passes[k] = snappedf(median(passes[k]), 0.001)
	if picture:
		m.full = get_viewport().get_texture().get_image(); m.image = m.full.duplicate(); m.image.convert(Image.FORMAT_RGB8); m.image.resize(40, 26, Image.INTERPOLATE_TRILINEAR)      # averaged over large fields: film grain and the shimmer of fine edges must not count
	return m

## Milliseconds between the engine's own time marks, when it was started with --gpu-profile.
func _passes(into: Dictionary) -> void:
	var rd := RenderingServer.get_rendering_device()
	if rd == null or rd.get_captured_timestamps_count() < 8: return
	var sum := {}
	for i in rd.get_captured_timestamps_count() - 1:
		var k: String = rd.get_captured_timestamp_name(i).trim_prefix("> ")
		if k.begins_with("vp_") or k.begins_with("< "): continue
		sum[k] = sum.get(k, 0.0) + (rd.get_captured_timestamp_gpu_time(i + 1) - rd.get_captured_timestamp_gpu_time(i)) / 1e6
	for k: String in sum:
		if not into.has(k): into[k] = PackedFloat64Array()
		into[k].append(sum[k])

func _spot(s: Dictionary) -> void:
	var where: Dictionary = main.whereabouts(); var cam: Transform3D = main.cam.global_transform; var o: PackedFloat64Array = main.origin
	if is_nan(where.above_road_m): where.above_road_m = null
	var out := {"id": s.id, "asked_km": s.km, "street_expected": s.street, "where": where, "right_place": where.street == s.street, "time": s.time, "weather": s.weather, "sun_height_deg": snappedf(rad_to_deg(asin(main.rig.sun_dir.y)), 0.1),
		"loaded": _arrived(), "camera": [snappedf(cam.origin.x + o[0], 0.01), snappedf(cam.origin.y + o[1], 0.01), snappedf(cam.origin.z + o[2], 0.01)], "seen": _seen(), "baselines": [], "rows": []}
	if not out.right_place: printerr("P992 ERROR spot %s should be on %s but is on %s at km %.2f" % [s.id, s.street, where.street, where.km])
	report.spots.append(out)
	var want: Array = [] if main.opt.text("profile") == "passes" else LABEL.keys()
	if main.opt.has("switches"): want = want.filter(func(k: String) -> bool: return k in main.opt.text("switches").replace("new", ",".join(FRESH)).split(","))
	var todo := []; var rows := []
	for id: String in want:
		var e := _entries(id)
		if e.is_empty(): rows.append({"id": id, "status": "not present", "at": 0.0})
		else: todo.append(id)
	var total: int = todo.size() + todo.size() / EVERY + 2 + int("motion_blur" in todo); var done := 0
	var base := await _measure(total); done += 1; var bases := [base]; var place := 0
	(base.full as Image).save_jpg(dir.path_join(s.id + ".jpg"), 0.9); base.erase("full")
	for id: String in todo:
		if now() > _spot_end - 1.0: rows.append({"id": id, "status": "not measured (time limit)", "at": 0.0}); continue
		if id == "probe_draw" and place % EVERY != 0: var b := await _measure(total - done); done += 1; b.erase("full"); bases.append(b)      # it comes last: afterwards the probes are not as they were
		var against: Dictionary = {}
		if id == "motion_blur": _sway = true; against = await _measure(total - done); done += 1
		var e := _entries(id); _redraw = id == "probe_draw"; _apply(e, 2); _hold = e if e.size() <= 80 else []
		var m := await _measure(total - done); done += 1; var kept := _apply(e, 0)
		_hold = []; _redraw = false; _sway = false; _apply(e, 3); place += 1
		var pic: Image = against.image if not against.is_empty() else bases[-1].image
		if main.opt.has("pictures"): (m.full as Image).save_jpg(dir.path_join("%s_%s.jpg" % [s.id, id]), 0.9)
		m.erase("full"); rows.append({"id": id, "m": m, "against": against, "kept": kept == 0, "entries": e.size(), "at": bases.size() - 1 + 0.5, "base": bases.size() - 1, "image": m.image, "pic": pic})
		if place % EVERY == 0 and id != "probe_draw": var b := await _measure(total - done); done += 1; _keep_base(b, s.id, bases.size()); bases.append(b)
	if want.size() > 0 and (bases.size() < 2 or place % EVERY != 0 and not (rows[-1].id == "probe_draw" and rows[-1].has("m"))): var b := await _measure(1); b.erase("full"); bases.append(b)
	var shimmer := noise_map(bases.map(func(b: Dictionary) -> PackedByteArray: return (b.image as Image).get_data()))
	for b: Dictionary in bases: out.baselines.append(_plain(b))
	out.gpu_ms = snappedf(median(PackedFloat64Array(bases.map(func(b: Dictionary) -> float: return b.gpu))), 0.01); out.frame_ms = snappedf(median(PackedFloat64Array(bases.map(func(b: Dictionary) -> float: return b.frame))), 0.01)
	out.drift_gpu_ms = snappedf(bases[-1].gpu - bases[0].gpu, 0.01);
	for r: Dictionary in rows: out.rows.append(_row(r, bases, shimmer))
	out.memory_mb = _memory()

func _keep_base(b: Dictionary, id: String, n: int) -> void:
	if main.opt.has("pictures"): (b.full as Image).save_jpg(dir.path_join("%s_base%d.jpg" % [id, n]), 0.9)
	b.erase("full")

func _row(r: Dictionary, bases: Array, shimmer: PackedByteArray) -> Dictionary:
	var out := {"id": r.id, "what": LABEL[r.id] + (" (now %s)" % ("on" if SPEED[r.id] in main.speed.ON[main.preset_name] else "off") if SPEED.has(r.id) else ""), "status": r.status if r.has("status") else ""}
	if r.has("status"): return out
	var a: Dictionary = r.against if not r.against.is_empty() else bases[r.base]; var b: Dictionary = r.against if not r.against.is_empty() else bases[mini(r.base + 1, bases.size() - 1)]; var m: Dictionary = r.m
	out.gpu_ms = snappedf(m.gpu, 0.01); out.frame_ms = snappedf(m.frame, 0.01); out.saved_gpu_ms = snappedf((a.gpu + b.gpu) * 0.5 - m.gpu, 0.01); out.saved_frame_ms = snappedf((a.frame + b.frame) * 0.5 - m.frame, 0.01)
	out.noise_gpu_ms = snappedf(maxf(maxf(absf(a.gpu - b.gpu), maxf(a.spread, m.spread)), 0.05), 0.01); out.noise_frame_ms = snappedf(maxf(maxf(absf(a.frame - b.frame), maxf(a.frame_spread, m.frame_spread)), 0.05), 0.01)
	for k: String in ["visible", "shadow"]: out[k] = {"triangles": a[k].triangles - m[k].triangles, "draws": a[k].draws - m[k].draws, "objects": a[k].objects - m[k].objects}
	if m.has("passes") and a.has("passes"): out.passes_gone = a.passes.keys().filter(func(k: String) -> bool: return b.get("passes", {}).has(k) and not m.passes.has(k))
	out.picture_change = differing((r.image as Image).get_data(), (r.pic as Image).get_data(), shimmer); out.switched = r.entries; out.frames = m.frames
	out.status = judge(r.kept, out); return out

func _plain(m: Dictionary) -> Dictionary:
	var out := m.duplicate(); out.erase("image"); out.erase("full")
	for k: String in ["gpu", "frame", "cpu", "spread", "frame_spread"]: out[k] = snappedf(out[k], 0.01)
	return out

func _seen() -> Dictionary:
	var c := main.get_node_or_null("Cast"); var l := _lamps()
	return {"tiles": main.tiles.loaded.size(), "traffic": main._traffic.size(), "parked": c.parked._on.size() if c else 0, "people": c.people.walkers.size() + c.people.still.size() if c else 0,
		"lamps_lit": l.size(), "lamps_with_shadow": l.filter(func(q: Light3D) -> bool: return q.shadow_enabled).size(), "probes": _probes().size(), "ev": snappedf(main.rig.ev, 0.01), "sun_klux": snappedf(main.rig.sun_klux.y, 0.1), "sky_klux": snappedf(main.rig.sky_klux.y, 0.01), "cloud_shade": snappedf(main.rig._shade, 0.01), "enclosed": snappedf(main.rig.enclosed, 0.01), "sun_or_moon": main.rig.sun.visible or main.rig.moon.visible}

# ------------------------------------------------------------------ switches
## Sets (mode 2), counts what is not as wanted (0), or puts back (3). Entry: [object, property, wanted, before] or [Callable, null, wanted, before].
func _apply(entries: Array, mode: int) -> int:
	var off := 0
	for e: Array in entries:
		if e[0] is Callable:
			if mode == 3: e[0].call(e[3])
			elif mode == 2 and not e.has("set"): e[0].call(e[2]); e.append("set")
			continue
		if not is_instance_valid(e[0]): continue
		var v: Variant = e[0].get(e[1])
		if mode == 3: e[0].set(e[1], e[3])
		elif not same(v, e[2]):
			off += 1
			if mode == 2: e[0].set(e[1], e[2])
	return off

static func same(a: Variant, b: Variant) -> bool:
	if a is float or b is float: return a != null and b != null and is_equal_approx(float(a), float(b))
	return a == b

func _lamps() -> Array:
	var eye: Vector3 = main.cam.global_position; var l := get_tree().root.find_children("*", "SpotLight3D", true, false) + get_tree().root.find_children("*", "OmniLight3D", true, false)
	l = l.filter(func(q: Light3D) -> bool: return q.is_visible_in_tree()); l.sort_custom(func(a: Light3D, b: Light3D) -> bool: return a.global_position.distance_squared_to(eye) < b.global_position.distance_squared_to(eye)); return l
func _probes() -> Array: return get_tree().root.find_children("*", "ReflectionProbe", true, false).filter(func(q: Node3D) -> bool: return q.is_visible_in_tree())
func _suns() -> Array: return [main.rig.sun, main.rig.moon, main.rig.sun_for_probes].filter(func(l: Light3D) -> bool: return l.visible and l.shadow_enabled)
func _in_tiles(names: Array, not_named := "") -> Array:
	var out := []
	for t: Vector2i in main.tiles.loaded:
		for n: String in names:
			for q: GeometryInstance3D in (main.tiles.loaded[t].node as Node).find_children(n, "GeometryInstance3D", true, false): if not_named == "" or String(q.name) != not_named: out.append(q)
	return out

## The nodes of a part of the picture.
func nodes(part: String) -> Array:
	var c := main.get_node_or_null("Cast")
	match part:
		"plants": return get_tree().root.find_children("*", "NatureField", true, false) + get_tree().root.find_children("*", "NatureCover", true, false)
		"cast": return [c.people, c.events, c.movers, c.life] if c else []
		"parked": return c.parked._on.values() if c else []
		"traffic": return main._traffic.values()
		"facade_parts":
			var out := []
			for t: Vector2i in main.tiles.loaded:
				for f: Node in (main.tiles.loaded[t].node as Node).find_children("fx_*", "", true, false): out.append_array(f.find_children("*", "GeometryInstance3D", true, false).filter(func(q: Node) -> bool: return String(q.name) != "b"))
			return out
		"street_parts": return _in_tiles(["f_*", "st_*"])
		"ocean": return [main.ocean] if main.ocean.has_method("set_state") and main.ocean.visible else []
		"city": return _in_tiles(["houses*", "ground*", "bridge*", "b"])
		"porsche": return [main.car]
	return []

## The app on a rung of the governor, at once. The tiles stay: loading them again would spoil the next baseline.
func _to_rung(r: int) -> void:
	var t: Streamer = main.tiles; var kept := [t.radius, t.budget_mb, t.engine_mb]; main._climb(r); main.quality.hidden = true; main.quality.covered = r < 0
	main.quality.goal.radius = kept[0]; t.budget_mb = kept[1]; t.engine_mb = kept[2]

func _sets(objects: Array, prop: String, want: Variant) -> Array:
	var out := []
	for q: Object in objects:
		var v: Variant = q.get(prop)
		if not same(v, want): out.append([q, prop, want, v])
	return out

## What has to be set for a switch; empty when there is nothing to switch here (already off, or none in the scene).
func _entries(id: String) -> Array:
	var rig: SkyRig = main.rig; var env: Environment = rig.env; var vp := get_viewport(); var off := GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	match id:
		"ssr": return _sets([env], "ssr_enabled", false)
		"ssao": return _sets([env], "ssao_enabled", false)
		"ssil": return _sets([env], "ssil_enabled", false)
		"fog": return _sets([env], "volumetric_fog_enabled", false)
		"glow": return _sets([env], "glow_enabled", false)
		"probes": return _sets(_probes(), "visible", false)
		"sun_size":
			var was: int = Presets.TABLE[main.preset_name].shadow; return [] if _suns().is_empty() else [[func(v: int) -> void: RenderingServer.directional_shadow_atlas_set_size(v, main.speed.thin_sun), null, was / 2, was]]
		"sun_far":
			var out := []
			for l: DirectionalLight3D in _suns():
				if l == rig.sun_for_probes: continue
				var far := l.directional_shadow_max_distance * 0.5; out.append([l, "directional_shadow_max_distance", far, l.directional_shadow_max_distance])
				for q: Array in [["1", 12.0, 0.02, 0.3], ["2", 38.0, 0.05, 0.6], ["3", 110.0, 0.1, 0.9]]: var p := "directional_shadow_split_" + String(q[0]); out.append([l, p, clampf(q[1] / far, q[2], q[3]), l.get(p)])
			return out
		"sun_shadows": return _sets(_suns(), "shadow_enabled", false)
		"lamp_shadows": return _sets(_lamps(), "shadow_enabled", false)
		"lamp_count": var l := _lamps(); return [] if l.size() < 2 else _sets(l.slice(ceili(l.size() / 2.0)), "visible", false)
		"plants":
			var with := get_tree().root.find_children("*", "NatureField", true, false) + ([main.nature] if main.nature else [])
			return _sets(with, "visible", false)
		"plant_shadows":
			var out := []
			for f: Node in get_tree().root.find_children("*", "NatureField", true, false):
				for k: String in f.sets: if k.ends_with("|s") or k.ends_with("|t"): if f.sets[k].visible: out.append(f.sets[k])
			return [] if _suns().is_empty() and _lamps().filter(func(q: Light3D) -> bool: return q.shadow_enabled).is_empty() else _sets(out, "visible", false)
		"cast", "parked", "traffic", "facade_parts", "street_parts": return _sets(nodes(id), "visible", false)
		"city_shadows": 
			var body := func(q: GeometryInstance3D) -> bool: return q.cast_shadow == GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY      # shadow bodies are hidden: without the setting they would be drawn
			var all := nodes("city"); return _sets(all.filter(body), "visible", false) + _sets(all.filter(func(q: GeometryInstance3D) -> bool: return not body.call(q)), "cast_shadow", off)
		"small_shadows": return _sets(nodes("street_parts") + nodes("facade_parts"), "cast_shadow", off)
		"clouds": return [] if not rig.gpu.ready or rig.weather.cover <= 0.0 and rig.weather.ci_cover <= 0.0 else [[rig, "gpu", Cloudless.new(rig.gpu), rig.gpu], [rig.sky_mat, "shader_parameter/has_clouds", 0.0, 1.0], [rig.air, "shade", 0.0, rig.air.shade]]
		"ocean": var sea := nodes("ocean"); return [] if sea.is_empty() else [[main, "ocean", _still, sea[0]], [sea[0], "visible", false, true]]
		"mirror": return [] if main.ocean.get("_mirror") == null or rig.night < 0.25 else [[main.ocean, "_mwait", 1000, 6]]
		"rain": return [] if main.fall.effect == null or not main.fall.effect.enabled else _sets([main.fall], "on", false)
		"msaa": return _sets([vp], "msaa_3d", Viewport.MSAA_DISABLED)
		"motion_blur": return _sets([rig.lens], "shutter", 0.0)
		"film": return _sets([rig.air, rig.lens], "enabled", false)
		"scale_077": return _sets([vp], "scaling_3d_scale", Presets.clamped(0.77, vp.scaling_3d_mode, main.quality.width()))
		"scale_067": return _sets([vp], "scaling_3d_scale", Presets.clamped(0.67, vp.scaling_3d_mode, main.quality.width()))
		"scale_058": return _sets([vp], "scaling_3d_scale", Presets.clamped(0.58, vp.scaling_3d_mode, main.quality.width()))
		"rung": return [[func(r: int) -> void: _to_rung(r), null, Presets.LOWEST, Presets.rung_of(Presets.ORDER.find(main.preset_name))]]
		"upscaler": return _sets([vp], "scaling_3d_mode", Viewport.SCALING_3D_MODE_BILINEAR)
		"lod": return _sets([vp], "mesh_lod_threshold", Presets.TABLE[main.preset_name].lod * 2.0)
		"cut_all":
			var out := []
			for k: String in CUTS: out.append_array(_sets([main.shadows], CUTS[k], false))
			return out
		"cut_people", "cut_near", "cut_lamps", "cut_parts", "cut_cars", "cut_faint": return _sets([main.shadows], CUTS[id], false)
		"cut_speed":
			var out := []
			for k: String in SPEED: out.append_array(_sets([main.speed], SPEED[k], false))
			return out
		"cut_dof", "cut_finish", "cut_glow", "cut_contact", "cut_ssr", "cut_lamp_count", "cut_far", "cut_once", "cut_leaves", "cut_split", "cut_sun", "cut_prepass", "cut_clouds", "cut_aniso", "cut_sunmap", "cut_sky", "cut_dark", "cut_dark_leaves", "cut_ao": return _sets([main.speed], SPEED[id], not main.speed.get(SPEED[id]))
		"brighter": return _sets([rig], "ev_bias", rig.ev_bias + 1.5)
		"probe_draw": return [] if _probes().is_empty() else [[self, "_redraw", true, false]]
		"skyline": var far := main.get_node_or_null("Skyline"); return [] if far == null else _sets([far], "visible", false)
	return []

# ------------------------------------------------------------------ memory: counted from meshes and textures, because hiding a part frees nothing
func _memory() -> Dictionary:
	var by := {}; var owner := {}      # resource -> bytes per part; resource -> number of parts
	for part: String in ["city", "facade_parts", "street_parts", "plants", "cast", "parked", "traffic", "ocean", "porsche"]:
		by[part] = {}
		for n: Node in nodes(part):
			var l := n.find_children("*", "GeometryInstance3D", true, false); if n is GeometryInstance3D: l.append(n)
			for g: GeometryInstance3D in l: _count(g, by[part])
		for r: Variant in by[part]: owner[r] = owner.get(r, 0) + 1
	var out := {}
	for part: String in by:
		var all := 0.0; var own := 0.0
		for r: Variant in by[part]:
			all += by[part][r]
			if owner[r] == 1: own += by[part][r]
		out[part] = {"used": snappedf(all / 1048576.0, 0.1), "only_here": snappedf(own / 1048576.0, 0.1)}
	for q: Array in [["textures", RenderingServer.RENDERING_INFO_TEXTURE_MEM_USED], ["buffers", RenderingServer.RENDERING_INFO_BUFFER_MEM_USED], ["all", RenderingServer.RENDERING_INFO_VIDEO_MEM_USED]]: out[q[0]] = snappedf(RenderingServer.get_rendering_info(q[1]) / 1048576.0, 0.1)
	var size := {}; var whose := {}
	for part: String in by: for q: Variant in by[part]: size[q] = by[part][q]; whose[q] = part if owner[q] == 1 else "shared"
	var all := size.keys(); all.sort_custom(func(a: Variant, b: Variant) -> bool: return size[a] > size[b]); var counted := 0.0; for q: Variant in all: counted += size[q]
	out.largest = all.slice(0, 25).map(func(q: Resource) -> Array: return [snappedf(size[q] / 1048576.0, 0.1), whose[q], "%s %s" % [q.resource_path.get_file() if q.resource_path != "" else q.get_class(), "%d x %d" % [q.call("get_width"), q.call("get_height")] if q.has_method("get_width") else ""]])
	# What no part owns: screen buffers, shadow maps, probes, sky, sea simulation, and what is loaded but not placed. Then what the driver holds beyond textures
	# and buffers: heaps with free room (they come in blocks of 128 MB), Apple's upscaler, staging.
	out.engine_own = snappedf(out.textures + out.buffers - counted / 1048576.0, 0.1); out.driver_extra = snappedf(out.all - out.textures - out.buffers, 0.1); out.tiles_may_use = snappedf(minf(main.tiles.room(), 99999.0), 0.1)
	_tex_of.clear()          # it holds the textures of tiles that are gone
	return out

var _tex_of := {}      # material -> its textures
func _count(g: GeometryInstance3D, into: Dictionary) -> void:
	var mesh: Mesh = null; var mats := [g.material_override, g.material_overlay]
	if g is MultiMeshInstance3D and g.multimesh:
		mesh = g.multimesh.mesh; into[g.multimesh] = g.multimesh.instance_count * (48 + 16 * int(g.multimesh.use_colors) + 16 * int(g.multimesh.use_custom_data))
	elif g is MeshInstance3D:
		mesh = g.mesh
		if mesh: for i in g.get_surface_override_material_count(): mats.append(g.get_surface_override_material(i))
	if mesh:
		if mesh is ArrayMesh and not into.has(mesh): into[mesh] = mesh_bytes(mesh)
		for i in mesh.get_surface_count(): mats.append(mesh.surface_get_material(i))
	for m: Material in mats:
		if m == null: continue
		if not _tex_of.has(m): _tex_of[m] = _textures(m)
		for t: Texture in _tex_of[m]: if not into.has(t): into[t] = texture_bytes(t)

static func _textures(m: Material) -> Array:
	var out := []
	if m is ShaderMaterial and m.shader:
		for u: Dictionary in m.shader.get_shader_uniform_list():
			var v: Variant = m.get_shader_parameter(u.name)
			if v is Texture: out.append(v)
			elif v is Array: for q: Variant in v: if q is Texture: out.append(q)
	elif m is BaseMaterial3D:
		for i in BaseMaterial3D.TEXTURE_MAX: if m.get_texture(i): out.append(m.get_texture(i))
	return out

static func mesh_bytes(m: ArrayMesh) -> int:
	var b := 0; var R := RenderingServer
	for i in m.get_surface_count():
		var n := m.surface_get_array_len(i); var f := m.surface_get_format(i)
		b += n * (R.mesh_surface_get_format_vertex_stride(f, n) + R.mesh_surface_get_format_normal_tangent_stride(f, n) + R.mesh_surface_get_format_attribute_stride(f, n) + R.mesh_surface_get_format_skin_stride(f, n)) + m.surface_get_array_index_len(i) * (4 if n > 65535 else 2)
	return b

static func texture_bytes(t: Texture) -> int:
	if not t.has_method("get_format") or not t.has_method("get_width"): return 0
	var f: int = t.call("get_format"); var bits := 32.0
	if f in [Image.FORMAT_DXT1, Image.FORMAT_RGTC_R, Image.FORMAT_ETC2_RGB8]: bits = 4.0
	elif f in [Image.FORMAT_DXT3, Image.FORMAT_DXT5, Image.FORMAT_RGTC_RG, Image.FORMAT_BPTC_RGBA, Image.FORMAT_BPTC_RGBF, Image.FORMAT_BPTC_RGBFU, Image.FORMAT_ASTC_4x4, Image.FORMAT_ETC2_RGBA8, Image.FORMAT_L8, Image.FORMAT_R8]: bits = 8.0
	elif f in [Image.FORMAT_LA8, Image.FORMAT_RG8, Image.FORMAT_RH]: bits = 16.0
	elif f in [Image.FORMAT_RGBAH, Image.FORMAT_RGF]: bits = 64.0
	elif f == Image.FORMAT_RGBAF: bits = 128.0
	var depth: int = t.call("get_layers") if t.has_method("get_layers") else t.call("get_depth") if t.has_method("get_depth") else 1
	return int(float(t.call("get_width")) * float(t.call("get_height")) * depth * bits / 8.0 * (4.0 / 3.0 if t.has_method("has_mipmaps") and t.call("has_mipmaps") else 1.0))

# ------------------------------------------------------------------ figures
static func median(a: PackedFloat64Array) -> float:
	if a.is_empty(): return 0.0
	var s := a.duplicate(); s.sort(); var n := s.size(); return s[n / 2] if n % 2 == 1 else (s[n / 2 - 1] + s[n / 2]) * 0.5

## Frame time: some work comes only every sixth frame (the sea's mirror), so whole groups of six are averaged and the middle group counts.
static func steady(a: PackedFloat64Array) -> float:
	if a.size() < 6: return median(a)
	var g := PackedFloat64Array()
	for i in range(0, a.size() - 5, 6):
		var sum := 0.0
		for k in 6: sum += a[i + k] / 6.0
		g.append(sum)
	return median(g)

## Uncertainty of a median: the middle half of the frames, over the square root of their number.
static func spread(a: PackedFloat64Array) -> float:
	if a.is_empty(): return 0.0
	var s := a.duplicate(); s.sort()
	return s[-1] - s[0] if s.size() < 4 else (s[s.size() * 3 / 4] - s[s.size() / 4]) / sqrt(float(s.size()))

## Frames per measurement so that all that are left fit in the time that is left: 6 to 30, in sixes.
static func frames_for(seconds: float, left: int, frame_s: float, settle: int) -> int:
	return clampi(int((seconds / maxi(left, 1) / maxf(frame_s, 0.001) - settle - 2) / 6.0) * 6, 6, 30)

## How much every field of the small picture differs between pictures of the same thing (its neighbours counted in).
static func noise_map(pics: Array, w := 40, h := 26) -> PackedByteArray:
	var own := PackedByteArray(); own.resize(w * h); var out := own.duplicate()
	for a in pics.size(): for b in a: for i in w * h: for c in 3: own[i] = maxi(own[i], absi(pics[a][i * 3 + c] - pics[b][i * 3 + c]))
	for y in h: for x in w:
		for j in range(maxi(y - 1, 0), mini(y + 2, h)): for i in range(maxi(x - 1, 0), mini(x + 2, w)): out[y * w + x] = maxi(out[y * w + x], own[j * w + i])
	return out

## Fields of the small picture that changed clearly more than their noise.
static func differing(a: PackedByteArray, b: PackedByteArray, noise: PackedByteArray) -> int:
	var n := 0
	for i in noise.size():
		var d := 0
		for c in 3: d = maxi(d, absi(a[i * 3 + c] - b[i * 3 + c]))
		n += int(d > noise[i] * 1.5 + 1.5)
	return n

## Did the switch act? What hides or thins things must change the number of things drawn; an effect must change the picture (or its render pass is
## gone); work that leaves both alone (a map computed elsewhere) needs time well beyond the noise. Never a bare 0 ms.
static func judge(kept: bool, r: Dictionary) -> String:
	if not kept: return "no effect (the app sets it back)"
	var counts: bool = r.visible.triangles != 0 or r.visible.draws != 0 or r.shadow.triangles != 0 or r.shadow.draws != 0
	var acts: bool = counts if r.id in BY_COUNT else r.id in BY_SIZE or r.picture_change >= FIELDS or not r.get("passes_gone", []).is_empty()
	if r.id in BY_COUNT and not acts: return "no effect"
	var k := 1.0 if acts else 2.0
	if absf(r.saved_gpu_ms) > r.noise_gpu_ms * k or absf(r.saved_frame_ms) > r.noise_frame_ms * k: return "measured" if acts else "measured, same picture"
	return "acts, time below the noise" if acts else "no effect"

static func worth(r: Dictionary) -> float: return maxf(r.get("saved_gpu_ms", 0.0), r.get("saved_frame_ms", 0.0))

static func scrub(t: String) -> String:
	for v: String in ["HOME", "USERPROFILE"]: if OS.get_environment(v).length() > 3: t = t.replace(OS.get_environment(v), "~")
	return t

func _write() -> void:
	report.seconds = snappedf(now(), 0.1)
	for q: Array in [["report.json", JSON.stringify(report, "  ")], ["profile.md", markdown(report)]]:
		var f := FileAccess.open(dir.path_join(q[0]), FileAccess.WRITE)
		if f == null: printerr("P992 ERROR cannot write ", q[0]); continue
		f.store_string(scrub(q[1])); f.close()

static func _k(n: float) -> String: return "%.0f k" % (n / 1000.0) if absf(n) < 1e6 else "%.2f M" % (n / 1e6)

static func markdown(r: Dictionary) -> String:
	var o := PackedStringArray(["# Frame profile", "", "%s, %s, %s, Godot %s, %s. Preset %s, picture %d x %d, render scale %s, upscaler %s. World %s, seed %s. %s s, %s." % [r.gpu, "%d MB" % r.memory_mb, r.os, r.engine, r.driver, r.preset, r.picture[0], r.picture[1], r.scale, r.upscaler, r.world, r.seed, r.get("seconds", 0), "complete" if r.complete else "not complete"], ""])
	if r.software_renderer: o.append("**Software renderer: the milliseconds here say nothing about a real graphics chip.** Triangles and draw calls are valid.\n")
	if r.has("time_marks"): o.append("%s Speed cuts that were on: %s.\n" % ["Started WITH --gpu-profile: a time mark at every render pass, which can itself cost time. Compare the total with a run without it." if r.time_marks else "Started without --gpu-profile: only the beginning and the end of the picture are timed. This is the figure that counts.", ", ".join(PackedStringArray(r.speed_cuts)) if not r.speed_cuts.is_empty() else "none"])
	if not r.stand_ins.is_empty(): o.append("**Stand-ins in the picture: %s.**\n" % ", ".join(PackedStringArray(r.stand_ins)))
	o.append_array(["GPU ms: the main picture (median). Frame ms: from picture to picture, so it also holds what is computed outside the main picture (sky, sea, mirror, probes). Saved = neighbouring baselines minus the variant; negative = costs more. ± = noise. Triangles and draw calls: what the switch removes per frame, seen by the camera / in the shadow passes. The engine keeps a lamp's shadow picture until something in its reach moves; the walkers count as moving also while they stand still here, so hiding them can save all lamp shadows at once.", ""])
	for s: Dictionary in r.spots:
		if s.has("skipped"): o.append_array(["## " + s.id, "Not measured: %s." % s.skipped, ""]); continue
		if not s.has("gpu_ms"): o.append_array(["## " + s.id, "Not finished.", ""]); continue
		var w: Dictionary = s.where; var b: Dictionary = s.baselines[0]
		o.append_array(["## %s" % s.id, "km %.2f, %s%s, x %.1f z %.1f, %s, %s, sun %.1f degrees. Car over the drawn road: %s. Loaded: %s." % [w.km, w.street, "" if s.right_place else " (**should be %s**)" % s.street_expected, w.x, w.z, s.time, s.weather, s.sun_height_deg, "%.2f m" % w.above_road_m if w.above_road_m != null else "**no road drawn there**", JSON.stringify(s.seen).replace("\"", "").trim_prefix("{").trim_suffix("}").replace(",", ", ")] + ("" if s.loaded else " **The city was still loading: the figures of this spot are not reliable.**"), "",
			"**Everything on: GPU %.2f ms, frame %.2f ms (%.1f fps), CPU %.2f ms.** Drift over the spot %.2f ms. Seen %s triangles in %d draw calls, shadows %s in %d. Video memory %.0f MB." % [s.gpu_ms, s.frame_ms, 1000.0 / maxf(s.frame_ms, 0.01), b.cpu, s.drift_gpu_ms, _k(b.visible.triangles), b.visible.draws, _k(b.shadow.triangles), b.shadow.draws, s.memory_mb.all], ""])
		if b.has("passes"):
			o.append_array(["| render pass | ms |", "|---|---|"]); var names: Array = b.passes.keys(); names.sort_custom(func(x: String, y: String) -> bool: return b.passes[x] > b.passes[y])
			for n: String in names: if b.passes[n] >= 0.05: o.append("| %s | %.2f |" % [n, b.passes[n]])
			o.append("")
		var rows: Array = s.rows.filter(func(q: Dictionary) -> bool: return q.has("saved_gpu_ms") and not q.status.begins_with("no effect")); rows.sort_custom(func(x: Dictionary, y: Dictionary) -> bool: return worth(x) > worth(y))
		if not rows.is_empty(): o.append_array(["| switch | GPU ms saved | frame ms saved | triangles seen / shadow | draw calls seen / shadow | |", "|---|---|---|---|---|---|"])
		for q: Dictionary in rows: o.append("| %s | %.2f ±%.2f | %.2f ±%.2f | %s / %s | %d / %d | %s |" % [q.what, q.saved_gpu_ms, q.noise_gpu_ms, q.saved_frame_ms, q.noise_frame_ms, _k(q.visible.triangles), _k(q.shadow.triangles), q.visible.draws, q.shadow.draws, ("" if q.status == "measured" else q.status) + (" (gone: %s)" % ", ".join(PackedStringArray(q.passes_gone)) if not q.get("passes_gone", []).is_empty() else "")])
		o.append("")
		for st: String in ["not present", "no effect", "no effect (the app sets it back)", "not measured (time limit)"]:
			var l: Array = s.rows.filter(func(q: Dictionary) -> bool: return q.status == st).map(func(q: Dictionary) -> String: return q.what)
			if not l.is_empty(): o.append("%s%s: %s.\n" % [st.left(1).to_upper(), st.substr(1), ", ".join(PackedStringArray(l))])
		var mem := PackedStringArray()
		for p: String in s.memory_mb: if s.memory_mb[p] is Dictionary: mem.append("%s %.0f (%.0f only there)" % [p.replace("_", " "), s.memory_mb[p].used, s.memory_mb[p].only_here])
		o.append_array(["Graphics memory of the parts in MB, counted from their meshes and textures: " + ", ".join(mem) + ".", ""])
		var y: Dictionary = s.memory_mb
		if y.has("largest"): o.append_array(["Textures %.0f, buffers %.0f; of these %.0f belong to no part (screen buffers, shadows, probes, sky, sea, spare). The driver holds %.0f more (heap room, upscaler, staging). Largest: %s." % [y.textures, y.buffers, y.engine_own, y.driver_extra, ", ".join(y.largest.slice(0, 12).map(func(q: Array) -> String: return "%s: %s, %.0f" % [q[1], q[2].strip_edges(), q[0]]))], ""])
	return "\n".join(o)
