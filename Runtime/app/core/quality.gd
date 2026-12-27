class_name Quality extends RefCounted
## Carries the picture from one preset or rung (core/presets.gd) to another without a step anybody sees. Three kinds of settings:
##   sliding   STEPS of the ladder: a little per second
##   switched  change in one go: one every GAP_S seconds, so that no frame has to build two new things; all at once in a hidden moment (start, wake, uncovered, jump)
##   size      a new render size makes every buffer and the upscaler's memory anew, the picture is rough for some frames: a larger one in a hidden moment, or after LARGER_S seconds with time to spare (27 December: a whole night at 0.58, because no moment was hidden); a smaller one is asked for when
##             nothing else is left to give and pictures still come late: it waits a few seconds for such a moment and then comes. One soft moment is better than a minute of jerks
const RATE := {"lod": 0.1, "sun": 8.0, "radius": 25.0, "ssr": 3.0, "leaves": 0.015, "crowd": 0.02, "bare": 0.15}      # per second
const GRAIN := {"lod": 0.05, "sun": 4.0, "radius": 25.0, "ssr": 1.0, "leaves": 0.02, "crowd": 0.05, "bare": 0.05}      # smallest change worth writing: each costs the owner of the setting a refit
const SWITCHED := ["atlas", "ssao", "contact", "fall", "soft", "light", "cover"]
const HURRY := 3.0                   # while pictures come late the slides down go so much faster: still seconds each, but the ladder has to arrive
const RUSH := 6.0                    # while they come far too late: 30 instead of 45 ms is seen at once, a shadow edge 200 m away that draws in at 1.6 m a picture is not
const GAP_S := 2.0; const RUSH_GAP_S := 0.4; const RUSH_SIZE_S := 2.0; const DOWN_S := 4.0; const UP_S := 60.0; const SIZE_S := 4.0; const LARGER_S := 45.0
var main: Node3D
var view: Viewport                   # whose picture it is
var goal := {}                       # sliding values asked for
var now := {}                        # as they are, written or not
var size_goal := 0.0                 # 0: leave the render size alone
var _larger := false                 # the size asked for is a larger one
var _wish := 0.0                     # the share last asked for, before the floor in pixels of core/presets.gd least()
var _wide := 0.0                     # and the width of the picture it was worked out for
var hidden := false                  # the next step cannot be seen
var _set := {}                       # what was written last
var late := false                    # the governor says pictures come late
var rush := false                    # and by more than an eighth
var covered := false                 # something lies over the picture: every step is hidden
var _share := 1.0; var _queue: Array[String] = []; var _is := {}; var _gap := 0.0; var _size_in := 0.0

## A preset at once: start, pictures, tests, a choice by hand.
func jump(name: String, upscale := "auto") -> void:
	var mode := Presets.upscaler(upscale); view.scaling_3d_mode = mode as Viewport.Scaling3DMode; view.use_taa = mode in [Viewport.SCALING_3D_MODE_BILINEAR, Viewport.SCALING_3D_MODE_FSR]
	_is.clear(); _aim(name, Presets.values(Presets.rung_of(Presets.ORDER.find(name)))); size_goal = Presets.TABLE[name].scale; hidden = true; step(0.0)

## A rung, slowly. `richer` steps can wait much longer than those that keep frames in time.
func glide(rung: int) -> void:
	var name: String = Presets.ORDER[Presets.tier_of(rung)]; var richer := Presets.ORDER.find(name) > Presets.ORDER.find(_is.get("light", name)); var was := _queue.size()
	_aim(name, Presets.values(rung))
	if late and _larger: size_goal = 0.0; _larger = false      # a larger picture asked for in better times is off
	if not richer: _gap = clampf(_gap, 0.0, RUSH_GAP_S if rush else DOWN_S)
	elif _queue.size() > was: _gap = UP_S

## A new place brought parts that have never been told anything.
func renew() -> void: _set.clear()

## speed_plan.gd's own cut comes on top.
func set_leaf_share(s: float) -> void: _share = s; _set.erase("leaves")

func resize(scale: float, smaller: bool) -> void:
	if smaller and rush: _size_in = minf(_size_in, RUSH_SIZE_S) if size_goal > 0.0 else RUSH_SIZE_S; size_goal = scale; _larger = false; return
	var was := size_goal > 0.0 and _larger != smaller      # the same wish as before
	_size_in = minf(_size_in, SIZE_S if smaller else LARGER_S) if was else SIZE_S if smaller else LARGER_S; _larger = not smaller      # asked again: the minute goes on, it does not begin anew
	size_goal = scale
## Somebody set the render size by hand: a new window size leaves it alone.
func keep() -> void: _wish = 0.0
func width() -> float: return view.get_visible_rect().size.x if view.is_inside_tree() else 0.0
func waiting() -> bool: return size_goal > 0.0 or not _queue.is_empty()
## Slides still under way: what they save is not in the measured time yet.
func sliding() -> bool: return not goal.keys().all(func(k: String) -> bool: return is_equal_approx(goal[k], now.get(k, INF)))
func settled() -> bool: return not waiting() and not sliding()

func _aim(name: String, values: Dictionary) -> void:
	goal = values; _queue.clear()
	for k: String in SWITCHED: if _is.get(k, "") != name and (not _is.has(k) or _value(k, name) != _value(k, _is[k])): _queue.append(k)
	# What does not differ between the two presets belongs to the new one already.
	for k: String in SWITCHED: if not k in _queue: _is[k] = name

static func _value(k: String, name: String) -> Variant:
	var p: Dictionary = Presets.TABLE[name]
	return {"atlas": p.shadow, "ssao": p.ssao, "contact": p.contact, "fall": name == "battery", "soft": p.soft, "light": name, "cover": p.leaves}[k]

func step(delta: float) -> void:
	hidden = hidden or covered
	for k: String in goal: now[k] = goal[k] if hidden or not now.has(k) else move_toward(now[k], goal[k], RATE[k] * delta * (RUSH if rush else HURRY if late else 1.0))
	_gap -= delta
	if hidden:
		while not _queue.is_empty(): _switch(_queue.pop_front())
	elif _gap <= 0.0 and not _queue.is_empty() and _slid(): _switch(_queue.pop_front()); _gap = RUSH_GAP_S if rush else GAP_S * 0.5 if late else GAP_S
	if size_goal > 0.0:
		_size_in -= delta
		if hidden or _size_in <= 0.0: _wish = size_goal; _wide = width(); view.scaling_3d_scale = Presets.clamped(size_goal, view.scaling_3d_mode, _wide); size_goal = 0.0
	# The window has become another size (a small one at the start grows to the whole screen): the floor in pixels is another share now. Without this the Mac drew 2940 x 1912 real pixels
	# instead of 67 percent, because the share had been worked out for a small start window. A new window size makes all buffers anew anyway, so it comes at once.
	elif _wish > 0.0 and width() > 0.0 and absf(width() - _wide) > 1.0: _wide = width(); view.scaling_3d_scale = Presets.clamped(_wish, view.scaling_3d_mode, _wide)
	hidden = false
	for k: String in now: if not _set.has(k) or absf(_set[k] - now[k]) >= GRAIN[k] or now[k] == goal[k] and _set[k] != now[k]: _set[k] = now[k]; _write(k, now[k])

## Down, the switched settings wait for the slides that prepare them (shadows drawn in, reflections shortened).
func _slid() -> bool: return ["sun", "ssr"].all(func(k: String) -> bool: return now[k] <= goal[k])

func _write(k: String, v: float) -> void:
	match k:
		"lod": view.mesh_lod_threshold = v
		"sun": if main.rig.has_method("shadow_distance"): main.rig.shadow_distance(v)
		"radius": main.tiles.radius = v
		"ssr": if main.rig.get("env"): main.rig.env.ssr_max_steps = int(v)
		"bare": main.speed.set("bare", v)      # the ambient occlusion fades out first; at 1 the passes go (core/speed_plan.gd)
		"crowd": var core: Object = main.director.get("core") if main.director else null; if core: core.density_scale = v
		"leaves":      # where plants change model. The grass is another matter (it is laid out anew): that is "cover"
			RenderingServer.global_shader_parameter_set("nature_lod", leaves())
			if main.nature and main.nature.field: main.nature.field.set_lod(leaves())
			main._street_plants()

func leaves() -> float: return maxf(now.get("leaves", 1.0) * _share, 0.6)      # both cuts together stop here: below it near crowns get coarse

func _switch(k: String) -> void:
	var name: String = main.preset_name; var p: Dictionary = Presets.TABLE[name]; var rs := RenderingServer; _is[k] = name
	match k:
		"atlas": rs.directional_shadow_atlas_set_size(p.shadow, main.speed.thin_sun if main.get("speed") else false)
		"soft": rs.directional_soft_shadow_filter_set_quality(p.soft); rs.positional_soft_shadow_filter_set_quality(p.soft)
		"ssao": rs.environment_set_ssao_quality(maxi(p.ssao, 0), p.ssao < 3, 0.5, 2, 50.0, 300.0)
		"contact": main.speed.set("_for", "")         # the speed plan has the last word there and sets its cuts again
		"fall": main.fall.quality = 0.75 if name == "battery" else 1.0      # 0.4 before: thin rain, for a pass of half a millisecond at most
		"cover": if main.nature: main.nature.set_quality(p.leaves); _set.erase("leaves")
		"light":
			if not OS.has_environment("P992_LIGHT"): main.rig.apply_quality(p.light)
			rs.environment_set_ssr_half_size(name != "ultra"); rs.gi_set_use_half_resolution(name != "ultra")
			_set.erase("sun"); _set.erase("ssr")      # the light rig has just written its own
			main.speed.set("_for", "")
