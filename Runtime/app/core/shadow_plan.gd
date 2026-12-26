extends Node
## What may throw a shadow, and into which light. Every cut has its own switch, so --profile can prove each one:
##   light_people  people in sun and moon light: a body of about 260 triangles, and only where its shadow can fall into the picture
##   near_people   people in lamp light: only within a few metres of the way ahead, the light body too; farther off a soft dark spot under the feet
##   few_lamps     only the nearest lamps cast shadows, faded in and out (core/lamp_shadows.gd), in a small atlas
##   lamp_parts    ground, houses, small street parts and distant cars throw no shadow in lamp light, nor do the lamp posts (a globe would ring the road with its own shadow)
##   light_cars    traffic and parked cars throw the shadow of their next coarser model
##   faint_light   a sun or moon too weak to be seen in the picture beside the other light gets no shadow pass
## The engine itself leaves out casters whose shadow cannot reach the picture (tighter_shadow_caster_culling) and draws a lamp's shadow again only when something in it moved.
const SUN_ONLY := 1 << 10; const CITY := 1 << 11; const PEOPLE := 1 << 12; const PEOPLE_LAMP := 1 << 13; const CAR := 2     # render layers; all are seen by cameras and probes
const ALL := 0xFFFFFFFF
const PEOPLE_M := 62.0; const BLOB_M := 45.0; const CAR_M := 18.0; const SMALL_M := 1.6; const STRIDE := 16
const TABLE := {   # street lamps with a shadow (one headlamp comes on top), metres for people, redrawn every n-th frame, houses too, atlas pixels, level of the people's body
	"battery": {"lamps": 1, "people": 8.0, "every": 3, "city": false, "atlas": 1024, "body": 3}, "balanced": {"lamps": 2, "people": 12.0, "every": 2, "city": false, "atlas": 2048, "body": 3},
	"high": {"lamps": 2, "people": 16.0, "every": 2, "city": true, "atlas": 2048, "body": 3}, "ultra": {"lamps": 3, "people": 24.0, "every": 1, "city": true, "atlas": 4096, "body": 2}}
var main: Node3D
var light_people := true
var near_people := true
var few_lamps := true
var lamp_parts := true
var light_cars := true
var faint_light := true
var contact := true                 # soft shade on the ground under cars and street objects; false hides it. The foot blob stays for when the script is missing.
var _crowd: Node3D; var _first: Variant = null; var _body := 0
var _pad: Object = null             # res://light/contact.gd, absent until the light track is copied in
var _feet: Array = []               # per tile: {root, cells: 32 m square of the world -> {rows: FOOT numbers a shade, from the tile's corner; who: its mesh}, todo: meshes whose places have not been asked for}: street meshes a shade can sit under
var _resumed := -1                  # after a start or a jump everything is read at once
var _foot_rows := PackedFloat32Array(); var _foot_origin := Vector3.INF      # the shades of street objects, worked out every fourth frame: they stand still
var _cover := 0.0                   # 0..1, how much a real sun or moon shadow already covers the ground
var _sun_mm: Array[MultiMeshInstance3D] = []; var _lamp_mm: Array[MultiMeshInstance3D] = []; var _blob: MultiMeshInstance3D
var _parts := []                     # [node, its own layers, group] of the tiles
var _beam: Array = []; var _frame := 0; var _wait := 0; var _atlas := ""; var _origin := Vector3.INF

func _ready() -> void:
	process_priority = 60            # after the cast has placed its people
	if ResourceLoader.exists("res://light/contact.gd"): _pad = load("res://light/contact.gd").new(); add_child(_pad)
	main.tiles.entered.connect(func(n: Node3D, _t: Vector2i, lod: int) -> void: if lod == 0: _tile(n))
	for t: Vector2i in main.tiles.loaded: if main.tiles.loaded[t].lod == 0: _tile(main.tiles.loaded[t].node)      # the first tiles came before this node
	_beam = main.car.find_children("*", "SpotLight3D", true, false)

func _process(_d: float) -> void:
	if main.get("director") == null: return
	var p: Dictionary = TABLE[main.preset_name]; _frame += 1
	_lights(p)
	var use_pad := _pad != null and contact
	if _pad: _pad.set("visible", use_pad)
	if use_pad: _cover = float(_pad.call("sun_cover_of", main.rig)); _pad.call("open")
	_people(p)
	if use_pad:
		_read_feet(FEET_A_FRAME if _resumed == main.resumes else 1 << 30); _resumed = main.resumes; var o := Vector3(main.origin[0], main.origin[1], main.origin[2])
		if _frame % 4 == 0 or o != _foot_origin:
			var before: int = _pad._rows.size(); _feet_now(); _foot_rows = _pad._rows.slice(before); _foot_origin = o
		else: _pad._rows.append_array(_foot_rows)
		_cars_feet(); _pad.call("close")
	_wait -= 1
	if _wait <= 0: _wait = 6; _cars()

# ------------------------------------------------------------------ lights
## Share of white that this light alone gives a white thing in the picture.
static func in_picture(lux: float, kcd_to_picture: float) -> float: return lux / 1000.0 / PI * kcd_to_picture

func _lights(p: Dictionary) -> void:
	var rig: Node3D = main.rig; var lamps: Node3D = rig.lamps
	for l: DirectionalLight3D in [rig.sun, rig.moon, rig.sun_for_probes]:
		var v := in_picture(l.light_intensity_lux, rig.kcd_to_picture()); var was: bool = l.get_meta("casts", true)
		var on: bool = not faint_light or v > (0.008 if was else 0.012)
		if on != was: l.set_meta("casts", on); l.shadow_enabled = on
		var m := ALL & ~PEOPLE_LAMP & ~(PEOPLE if l == rig.sun_for_probes and light_people else 0)
		if l.shadow_caster_mask != m: l.shadow_caster_mask = m
	lamps.planned = few_lamps; lamps.most = p.lamps
	lamps.caster_mask = ALL & ~(SUN_ONLY | P992Light.LAYER_EYE | (0 if p.city else CITY) if lamp_parts else 0) & ~(PEOPLE if near_people else 0)
	for l: SpotLight3D in _beam:
		var m: int = ALL & ~(SUN_ONLY | CITY | CAR if lamp_parts else 0) & ~(PEOPLE if near_people else 0)
		if l.shadow_caster_mask != m: l.shadow_caster_mask = m
	var a := "%d" % p.atlas if few_lamps else "old"
	var fit := a != _atlas
	if fit:
		_atlas = a; var vp := get_viewport(); vp.positional_shadow_atlas_size = p.atlas if few_lamps else 4096; vp.positional_shadow_atlas_16_bits = false      # 16 bits step 5 cm under a street lamp: stripes on paint, or no shadows at all with the bias that hides them. Costs 8 MB at 2048
		for q in 4: vp.set_positional_shadow_atlas_quadrant_subdiv(q, Viewport.SHADOW_ATLAS_QUADRANT_SUBDIV_1 if few_lamps else [Viewport.SHADOW_ATLAS_QUADRANT_SUBDIV_4, Viewport.SHADOW_ATLAS_QUADRANT_SUBDIV_4, Viewport.SHADOW_ATLAS_QUADRANT_SUBDIV_16, Viewport.SHADOW_ATLAS_QUADRANT_SUBDIV_64][q])
	# Bias depends on the slot and on the filter. High and balanced share an atlas size, so this is not only inside the atlas change above.
	if lamps.get("soft_quality") != null and Presets.TABLE.has(main.preset_name):
		var soft := int(Presets.TABLE[main.preset_name].soft)
		if int(lamps.soft_quality) != soft: lamps.soft_quality = soft; fit = true
		if fit and lamps.has_method("_fit_all"): lamps._fit_all()

# ------------------------------------------------------------------ people
func _open(c: Node3D, level: int) -> void:
	for n in _sun_mm + _lamp_mm: n.queue_free()
	_sun_mm = []; _lamp_mm = []; _first = c._mm[0] if not c._mm.is_empty() else null; _body = level
	if _first == null: return
	var full: ShaderMaterial = (_first.get_meta("node") as GeometryInstance3D).material_override; var mat := full.duplicate() as ShaderMaterial
	var code := full.shader.code; var at := "slot = floor("                      # a little inside the visible body, so that the coarse outline never darkens it
	if at in code: var s := Shader.new(); s.code = code.replace(at, "VERTEX -= NORMAL * 0.012;\n\t" + at); mat.shader = s
	for b in c.bodies.size():
		for k in 2:
			var n := MultiMeshInstance3D.new(); var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.use_custom_data = true; mm.mesh = c._mm[b * 4 + level].mesh
			n.multimesh = mm; n.material_override = mat; n.gi_mode = GeometryInstance3D.GI_MODE_DISABLED; n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY; n.visible = false
			n.layers = PEOPLE if k == 0 else PEOPLE_LAMP; add_child(n); (_sun_mm if k == 0 else _lamp_mm).append(n)
	if _blob == null:
		_blob = MultiMeshInstance3D.new(); var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.use_custom_data = true; var q := QuadMesh.new(); q.orientation = PlaneMesh.FACE_Y; q.size = Vector2(1.1, 1.1); mm.mesh = q
		var m := ShaderMaterial.new(); m.shader = load("res://shaders/foot_shade.gdshader"); _blob.multimesh = mm; _blob.material_override = m; _blob.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; _blob.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
		_blob.layers = P992Light.LAYER_EYE; _blob.visible = false; add_child(_blob)

## Can the line a-b, r metres thick, be in the picture? planes: Camera3D.get_frustum(), which look outwards.
static func in_view(planes: Array, a: Vector3, b: Vector3, r: float) -> bool:
	for i in planes.size():
		if i != 1 and (planes[i] as Plane).distance_to(a) > r and (planes[i] as Plane).distance_to(b) > r: return false      # 1 is the far plane
	return true

func _people(p: Dictionary) -> void:
	var cast: Node = main.get_node_or_null("Cast"); var c: Node3D = cast.people.crowd if cast else null
	if c == null or c._mm.is_empty(): return
	if c != _crowd or c._mm[0] != _first or p.body != _body: _crowd = c; _open(c, p.body)
	var rig: Node3D = main.rig; var night: float = rig.lamp_level
	for k: int in c._mm.size():
		if k % 4 == 3: continue
		var n: GeometryInstance3D = c._mm[k].get_meta("node"); var cs := GeometryInstance3D.SHADOW_CASTING_SETTING_OFF if light_people else GeometryInstance3D.SHADOW_CASTING_SETTING_ON; var ly := PEOPLE if near_people else 1
		if n.cast_shadow != cs: n.cast_shadow = cs
		if n.layers != ly: n.layers = ly
	var sun: DirectionalLight3D = rig.sun if rig.sun.visible else rig.moon; var sunlit: bool = light_people and (sun.visible and sun.shadow_enabled or not near_people)
	var o := Vector3(main.origin[0], main.origin[1], main.origin[2]); var again: bool = _frame % int(p.every) == 0 or o != _origin; _origin = o
	var lamplit: bool = near_people and night > 0.0
	var cam: Camera3D = main.cam; var planes := cam.get_frustum(); var eye := cam.global_position; var to: Vector3 = main.car.global_position - main.car.global_basis.z * 6.0
	var d := sun.global_basis.z; var fall := -d * minf(2.0 / maxf(d.y, 0.02), 60.0)          # from the feet to the end of a two metre shadow, seen from the head
	var blobs := PackedFloat32Array(); var use_pad := _pad != null and contact
	for b: int in c.bodies.size():
		var s_buf := PackedFloat32Array(); var l_buf := PackedFloat32Array()
		for l in 3:
			var k := b * 4 + l; var node: Node3D = c._mm[k].get_meta("node")
			if not node.visible: continue
			var q: PackedFloat32Array = c._buf[k]
			for i in c._mm[k].visible_instance_count:
				var at: int = i * STRIDE; var x := Vector3(q[at + 3], q[at + 7], q[at + 11]); var gone := Vector2(x.x - eye.x, x.z - eye.z).length()
				if sunlit and (not near_people or in_view(planes, x, x + Vector3.UP * 2.0 + fall, 1.2)): _put(s_buf, q, at, 1.0 - smoothstep(PEOPLE_M - 4.0, PEOPLE_M, gone))
				if not lamplit: continue
				var near := Geometry2D.get_closest_point_to_segment(Vector2(x.x, x.z), Vector2(eye.x, eye.z), Vector2(to.x, to.z)).distance_to(Vector2(x.x, x.z)); var s := 1.0 - smoothstep(float(p.people) - 3.0, float(p.people), near)
				if s > 0.0 and again: _put(l_buf, q, at, s)
				var edge := s < 1.0 and gone < BLOB_M and in_view(planes, x, x, 0.8)
				if edge and use_pad: _pad.call("put", Vector3(x.x, x.y + 0.03, x.z), Vector2(1.15, 1.15), 0.0, (1.0 - maxf(_cover, s)) * night * (1.0 - smoothstep(BLOB_M - 8.0, BLOB_M, gone)), 0.0, Vector2(0.45, 0.45))
				elif edge: blobs.append_array([1.0, 0.0, 0.0, x.x, 0.0, 1.0, 0.0, x.y + 0.025, 0.0, 0.0, 1.0, x.z, (1.0 - s) * night * (1.0 - smoothstep(BLOB_M - 8.0, BLOB_M, gone)), 0.0, 0.0, 0.0])
		_send(_sun_mm[b], s_buf)
		_sun_mm[b].layers = PEOPLE | (0 if near_people else PEOPLE_LAMP)
		if again or not lamplit: _send(_lamp_mm[b], l_buf)
	_send(_blob, blobs)

## One person: the row of the crowd's own buffer, smaller towards the edge of the reach, so that a shadow draws in to the feet instead of vanishing.
static func _put(into: PackedFloat32Array, q: PackedFloat32Array, at: int, s: float) -> void:
	if s <= 0.0: return
	var n := into.size(); into.append_array(q.slice(at, at + STRIDE))
	if s < 1.0: for i: int in [0, 1, 2, 4, 5, 6, 8, 9, 10]: into[n + i] *= s

func _send(n: MultiMeshInstance3D, q: PackedFloat32Array) -> void:
	var count := q.size() / STRIDE; var mm := n.multimesh; n.visible = count > 0
	if count == 0: return
	if mm.instance_count < count or mm.instance_count > count * 3 + 64: mm.instance_count = count + count / 4 + 16      # with room: every new count is a new buffer on the graphics chip
	q.resize(mm.instance_count * STRIDE); mm.buffer = q; mm.visible_instance_count = count

# ------------------------------------------------------------------ city and cars
static func group(n: GeometryInstance3D, small: float) -> int:
	var s := String(n.name)
	if s == "ground": return SUN_ONLY
	if s.begins_with("houses") or s == "b": return CITY
	if "lamp_" in s or s.begins_with("bridge"): return 0
	if String(n.get_parent().name).begins_with("fx_"): return SUN_ONLY
	return SUN_ONLY if (s.begins_with("f_") or s.begins_with("st_")) and small < SMALL_M else 0

func _tile(t: Node3D) -> void:
	_parts = _parts.filter(func(q: Array) -> bool: return is_instance_valid(q[0])); _read = _read.filter(func(u: Array) -> bool: return is_instance_valid(u[0]))      # nobody reads them while the shades are off
	_feet = _feet.filter(func(f: Dictionary) -> bool: return is_instance_valid(f.root)); var feet := {"root": t, "cells": {}, "todo": []}; _feet.append(feet)
	for n: GeometryInstance3D in t.find_children("*", "GeometryInstance3D", true, false):
		if n.cast_shadow == GeometryInstance3D.SHADOW_CASTING_SETTING_OFF or n.layers != 1: continue
		var mesh: Mesh = n.mesh if n is MeshInstance3D else n.multimesh.mesh if n is MultiMeshInstance3D and n.multimesh else null
		if mesh == null: continue
		if _foot_ok(n, mesh): feet.todo.append(n)
		var g := group(n, mesh.get_aabb().get_longest_axis_size())
		if g == 0: continue
		_parts.append([n, 1, g])
		if lamp_parts: n.layers = g

var _was_parts := true
func _cars() -> void:
	if lamp_parts != _was_parts:
		_was_parts = lamp_parts
		for q: Array in _parts: if is_instance_valid(q[0]): q[0].layers = q[2] if lamp_parts else q[1]
	var cast: Node = main.get_node_or_null("Cast"); var eye: Vector3 = main.cam.global_position; var to: Vector3 = main.car.global_position
	for n: Node3D in main._traffic.values() + (cast.parked._on.values() if cast else []):
		if not n.has_meta("shades"): _shades(n)
		var at: Vector3 = n.global_position; var far := minf(at.distance_to(eye), at.distance_to(to)); var in_lamps: bool = not lamp_parts or far < (CAR_M + 3.0 if n.get_meta("in_lamps", true) else CAR_M)
		if in_lamps != n.get_meta("in_lamps", true):
			n.set_meta("in_lamps", in_lamps)
			for m: Variant in n.get_meta("bodies"): if is_instance_valid(m): m.layers = 1 if in_lamps else SUN_ONLY
		if light_cars != n.get_meta("light", false):
			n.set_meta("light", light_cars)
			for q: Array in n.get_meta("shades"): q[1].visible = light_cars; q[0].cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF if light_cars else GeometryInstance3D.SHADOW_CASTING_SETTING_ON

## Beside every part of a near model that still casts itself an invisible twin with the next coarser mesh, which throws the shadow in its place. Vehicles that bring a caster of their own keep it.
func _shades(n: Node3D) -> void:
	var by := {}; var out := []; var all := []
	for m: MeshInstance3D in n.find_children("*", "MeshInstance3D", true, false):
		if m.layers != 1: continue
		if m.has_meta("lod"): by[[m.get_parent(), int(m.get_meta("lod"))]] = m
		if m.has_meta("lod") or m.cast_shadow == GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY: all.append(m)
	for key: Array in by.keys():
		var m: MeshInstance3D = by[key]; var next: MeshInstance3D = by.get([key[0], key[1] + 1])
		if key[1] > 1 or next == null or m.cast_shadow != GeometryInstance3D.SHADOW_CASTING_SETTING_ON: continue
		var s := MeshInstance3D.new(); s.mesh = next.mesh; s.transform = next.transform; s.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY; s.gi_mode = GeometryInstance3D.GI_MODE_DISABLED; s.visible = false
		s.visibility_range_begin = m.visibility_range_begin; s.visibility_range_end = m.visibility_range_end; s.visibility_range_begin_margin = m.visibility_range_begin_margin; s.visibility_range_end_margin = m.visibility_range_end_margin
		for i in next.get_surface_override_material_count(): s.set_surface_override_material(i, next.get_surface_override_material(i))
		m.get_parent().add_child(s); out.append([m, s]); all.append(s)
	n.set_meta("shades", out); n.set_meta("bodies", all)

# ------------------------------------------------------------------ contact shade
func _foot_ok(n: GeometryInstance3D, mesh: Mesh) -> bool:
	var s := String(n.name)
	if s == "ground" or s.begins_with("houses") or s == "b" or "lamp_" in s or s.begins_with("bridge"): return false
	if n.get_parent() and String(n.get_parent().name).begins_with("fx_"): return false
	if n.cast_shadow == GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY: return false
	var a := mesh.get_aabb().size
	var h := maxf(a.x, a.z)
	return h >= 0.12 and h <= 8.0 and a.y <= 12.0

## Sorts the instances of new tiles into squares, at most `most` a frame: a street has thousands, and only those within REACH of the camera ever matter.
## Their places are on the graphics chip; core/rows.gd brings them without stopping it. What a shade needs is worked out once, here: nothing of it moves.
const CELL_M := 32.0; const REACH := 55.0; const FEET_A_FRAME := 400; const ASK_A_FRAME := 24
var _read: Array = []                # [mesh, entry of _feet, rows, numbers an instance has, next instance]: come, not sorted yet
func _read_feet(most: int) -> void:
	var asks := ASK_A_FRAME if most < 1 << 30 else most
	for f in _soon():
		while asks > 0 and not f.todo.is_empty():
			var n: Variant = f.todo.pop_back()
			if not is_instance_valid(n): continue
			asks -= 1
			if n is MultiMeshInstance3D: Rows.ask(n.multimesh, _rows_in.bind(Rows.stride(n.multimesh), weakref(n), f))
			else: _sort_foot(n, Transform3D.IDENTITY, f)
	while most > 0 and not _read.is_empty():
		var u: Array = _read[0]
		if not is_instance_valid(u[0]): _read.pop_front(); continue
		var mm: MultiMesh = u[0].multimesh; var count: int = mini((u[2] as PackedFloat32Array).size() / int(u[3]), mm.visible_instance_count if mm.visible_instance_count >= 0 else mm.instance_count); var end := mini(count, int(u[4]) + most)
		for i in range(u[4], end): _sort_foot(u[0], Rows.at(u[2], i * int(u[3])), u[1])
		most -= maxi(end - int(u[4]), 1); u[4] = end
		if end >= count: _read.pop_front()

## Tiles with something not asked for that the camera reaches in some seconds. The others may never be driven through.
func _soon() -> Array[Dictionary]:
	var out: Array[Dictionary] = []; var eye: Vector3 = main.cam.global_position; var wide: float = main.tiles.tile_size
	for f: Dictionary in _feet:
		if f.todo.is_empty() or not is_instance_valid(f.root): continue
		var c: Vector3 = eye - (f.root as Node3D).global_position; if maxf(maxf(-c.x, c.x - wide), maxf(-c.z, c.z - wide)) < REACH + 90.0: out.append(f)
	return out

func _rows_in(rows: PackedFloat32Array, stride: int, who: WeakRef, feet: Dictionary) -> void:
	if who.get_ref(): _read.append([who.get_ref(), feet, rows, stride, 0])

func _sort_foot(n: GeometryInstance3D, at: Transform3D, feet: Dictionary) -> void:
	if not is_instance_valid(feet.root): return
	var f := foot(n.global_transform * at, (n.multimesh.mesh if n is MultiMeshInstance3D else n.mesh).get_aabb()); var root: Vector3 = (feet.root as Node3D).global_position
	var c := Vector2i(floori((f[0] + main.origin[0]) / CELL_M), floori((f[2] + main.origin[2]) / CELL_M)); f[0] -= root.x; f[1] -= root.y; f[2] -= root.z
	if not feet.cells.has(c): feet.cells[c] = {"rows": PackedFloat32Array(), "who": []}
	feet.cells[c].rows.append_array(f); feet.cells[c].who.append(n)

## Middle, lower edge, turn and size of a shade under a mesh with this box: x y z, width and length of the card, yaw, share of the body in the card.
const FOOT := 8
static func foot(it: Transform3D, ab: AABB) -> PackedFloat32Array:
	var c := it * ab.get_center(); var w := ab.size.x + 0.9; var l := ab.size.z + 0.9
	return PackedFloat32Array([c.x, (it * ab).position.y + 0.03, c.z, w, l, it.basis.get_euler().y, ab.size.x / w, ab.size.z / l])

func _feet_now() -> void:
	var eye: Vector3 = main.cam.global_position; var lamps: Node = main.rig.lamps; var nput: int = _pad.call("count"); var at := Vector2(eye.x + main.origin[0], eye.z + main.origin[2]) / CELL_M
	for c: Vector2i in near_cells(at, REACH / CELL_M):      # nearest first: if there are too many, those far off go without
		for f: Dictionary in _feet:
			if not f.cells.has(c) or not is_instance_valid(f.root): continue
			var rows: PackedFloat32Array = f.cells[c].rows; var who: Array = f.cells[c].who; var root: Vector3 = (f.root as Node3D).global_position
			for k in who.size():
				if nput >= 900: return
				if is_instance_valid(who[k]) and _put_row(rows, k * FOOT, root, eye, lamps, who[k]): nput += 1

## The squares of a grid that a circle touches, nearest first. In units of a square.
static func near_cells(at: Vector2, r: float) -> Array[Vector2i]:
	var out: Array[Vector2i] = []; var far := {}
	for j in range(floori(at.y - r), floori(at.y + r) + 1): for i in range(floori(at.x - r), floori(at.x + r) + 1):
		var c := Vector2i(i, j); var d := Vector2(maxf(maxf(i - at.x, at.x - i - 1.0), 0.0), maxf(maxf(j - at.y, at.y - j - 1.0), 0.0)).length()
		if d <= r: far[c] = d; out.append(c)
	out.sort_custom(func(a: Vector2i, b: Vector2i) -> bool: return far[a] < far[b]); return out

func _put_foot(it: Transform3D, ab: AABB, eye: Vector3, lamps: Node, n: GeometryInstance3D) -> bool: return _put_row(foot(it, ab), 0, Vector3.ZERO, eye, lamps, n)
func _put_row(q: PackedFloat32Array, i: int, root: Vector3, eye: Vector3, lamps: Node, n: GeometryInstance3D) -> bool:
	var at := root + Vector3(q[i], q[i + 1], q[i + 2])
	if Vector2(at.x - eye.x, at.z - eye.z).length() > REACH: return false
	var casts := (n.layers & 1) != 0 and (int(lamps.caster_mask) & 1) != 0
	var kind := 0.0   # tyre spots are only for cars (_cars_feet). A bench would get four dots.
	_pad.call("put", at, Vector2(q[i + 3], q[i + 4]), q[i + 5], 1.0 - maxf(_cover, float(_pad.call("lamp_on", at, lamps, casts))), kind, Vector2(q[i + 6], q[i + 7]))
	return true

func _cars_feet() -> void:
	var eye: Vector3 = main.cam.global_position; var lamps: Node = main.rig.lamps
	var cast: Node = main.get_node_or_null("Cast"); var list: Array = [main.car]
	if main.get("_traffic"):
		for n in main._traffic.values(): list.append(n)
	if cast and cast.get("parked"):
		for n in cast.parked._on.values(): list.append(n)
	for n in list:
		if not is_instance_valid(n) or _pad.call("count") >= 1100: continue
		var at: Vector3 = n.global_position
		if Vector2(at.x - eye.x, at.z - eye.z).length() > 60.0: continue
		var sz: Vector3 = n.get_meta("foot", Vector3.ZERO)
		if sz.x < 0.2: sz = _span(n); n.set_meta("foot", sz)
		var quad := Vector2(sz.x + 1.15, sz.z + 1.25)
		var in_lamps := true if n == main.car else bool(n.get_meta("in_lamps", true))
		var wide: float = 1.0 - maxf(_cover, float(_pad.call("lamp_on", at + Vector3(0, 0.03, 0), lamps, in_lamps)))
		_pad.call("put", Vector3(at.x, at.y + 0.03, at.z), quad, n.global_rotation.y, wide, 1.0, Vector2(sz.x / quad.x, sz.z / quad.y))

func _span(n: Node3D) -> Vector3:
	var box := AABB(); var any := false
	for m in n.find_children("*", "MeshInstance3D", true, false):
		if m.mesh == null or m.cast_shadow == GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY: continue
		var local: AABB = n.global_transform.affine_inverse() * m.global_transform * m.mesh.get_aabb()
		box = local if not any else box.merge(local); any = true
	return box.size if any else Vector3(1.8, 1.5, 4.5)
