extends Node3D
## Cafe terraces beside the road: parasols, tables, chairs, what stands on them, menus, heaters, planters. Open by day, half cleared around closing time, stacked at night,
## taken in before a storm. Reads <world>/terraces.json (Runtime/cafes/collect.py); without that file it draws nothing. Models kit.gd, rules houses.gd.
## One MultiMesh per model and level of detail for the whole street, filled by cells of 9 m when the camera has moved 1.5 m; a house changes its state only where nobody looks.
const Kit := preload("res://cafes/kit.gd"); const Houses := preload("res://cafes/houses.gd")
const REACH := 420.0; const BEHIND := 14.0; const GROUND_M := 45.0; const SUN_ONLY := 1 << 10
const DETAIL := {"battery": 0.65, "balanced": 0.85, "high": 1.0, "ultra": 1.6}
static var _models := {}; static var _mat: ShaderMaterial; static var _clear: ShaderMaterial; static var _floor: ShaderMaterial; static var _dark: StandardMaterial3D
var anchor := Vector3.ZERO           # world point the rows count from
var houses: Array = []               # {id, at, items, key: state + 4 rain + 8 cold, cells, cold}
var detail := 1.0
var stats := {"draws": 0, "tris": 0, "shadow_tris": 0, "models": 0, "us": 0}
var _mm := {}; var _eye := Vector3.INF; var _look := Vector3.ZERO; var _dirty := true; var _clock := 0.0; var _todo: Array = []; var _origin := Vector3.INF

func setup(world_dir: String) -> bool:
	var f := world_dir.path_join("terraces.json")
	if not FileAccess.file_exists(f): return false
	var d: Variant = JSON.parse_string(FileAccess.get_file_as_string(f))
	if not d is Dictionary or d.get("schema") != "p992.terraces/1": push_warning("terraces.json is not of this version"); return false
	return take(d.houses)

func take(list: Array) -> bool:
	houses.clear(); anchor = Vector3.ZERO
	for h: Dictionary in list:
		var good: Array = (h.items as Array).filter(func(r: Array) -> bool: return Kit.KINDS.has(r[0]) and r.size() >= 10)
		if good.is_empty(): continue
		houses.append({"id": h.id, "at": Vector3(h.at[0], h.at[1], h.at[2]), "items": good, "key": -1, "want": -1, "cells": [], "cold": false}); anchor += houses[-1].at
	if houses.is_empty(): return false
	anchor /= houses.size(); _tools(); _dirty = true; return true

static func _tools() -> void:
	if _mat: return
	var t := Kit.patterns(); _mat = ShaderMaterial.new(); _mat.shader = load("res://cafes/cafe.gdshader"); _mat.set_shader_parameter("kit_t", t)
	_clear = ShaderMaterial.new(); _clear.shader = load("res://cafes/glass.gdshader"); _floor = ShaderMaterial.new(); _floor.shader = load("res://cafes/ground.gdshader")
	_dark = StandardMaterial3D.new(); _dark.cull_mode = BaseMaterial3D.CULL_DISABLED

static func model(kind: String) -> Array[Mesh]:
	if not _models.has(kind): _models[kind] = (Kit.new() as RefCounted).meshes(kind)
	return _models[kind]

## Once per frame. eye, look: camera in world metres; hour 0..24, weekday 0 = Sunday; w: the director's weather. jump: a cut, everything takes its state at once.
func follow(eye: Vector3, look: Vector3, origin: Vector3, hour: float, weekday: int, w: Dictionary, delta: float, jump := false) -> void:
	if houses.is_empty(): return
	if origin != _origin: _origin = origin; position = anchor - origin
	jump = jump or eye.distance_to(_eye) > 60.0; _clock -= delta
	if jump or _clock <= 0.0: _clock = 0.7; _states(eye, look, hour, weekday, w, jump)
	if not _todo.is_empty() and not jump: _change(_todo.pop_front())      # one house a frame
	if not _dirty and eye.distance_squared_to(_eye) < 2.25 and look.dot(_look) > 0.997: return
	_eye = eye; _look = look; _dirty = false; _fill()

func _states(eye: Vector3, look: Vector3, hour: float, weekday: int, w: Dictionary, jump: bool) -> void:
	var rain := float(w.get("rain", 0.0)); var wind := Vector2(w.get("wind_x", 0.0), w.get("wind_z", 0.0)).length(); _todo.clear()
	for h: Dictionary in houses:
		var d: Vector3 = h.at - eye; var far := Vector2(d.x, d.z).length()
		if far > REACH + 60.0:
			if h.key >= 0: h.key = -1; h.cells = []; _dirty = true      # forgotten: only the street around the car is kept
			continue
		var s := Houses.state(h.id, hour, weekday, wind, rain); var cold: bool = float(w.get("temperature", 24.0)) < 17.0
		var key := s | (4 if rain > (0.1 if h.key & 4 and h.key >= 0 else 0.2) else 0) | (8 if cold else 0)
		if key == h.key: continue
		h.want = key; var unseen := far > 230.0 or far > 25.0 and d.normalized().dot(look) < -0.35
		if jump: _change(h)
		elif h.key < 0 or unseen: _todo.append(h)

func _change(h: Dictionary) -> void:
	h.key = h.want; h.cold = h.key & 8 != 0; h.cells = Houses.cells(Houses.rows(h, h.key & 3, h.key & 4 != 0)); var o: Vector3 = h.at - anchor
	for c: Dictionary in h.cells:
		c.at += h.at
		for k: String in c.by: c.by[k] = _shift(c.by[k], o)
		c.shade = _shift(c.shade, o)
	_dirty = true

static func _shift(f: PackedFloat32Array, o: Vector3) -> PackedFloat32Array:
	for i in range(0, f.size(), 16): f[i + 3] += o.x; f[i + 7] += o.y; f[i + 11] += o.z
	return f

func _fill() -> void:
	var t0 := Time.get_ticks_usec(); var by := {}; var ground := PackedFloat32Array()
	for h: Dictionary in houses:
		if h.key < 0: continue
		for c: Dictionary in h.cells:
			var to: Vector3 = c.at - _eye; var along := to.dot(_look); var d := maxf(to.length() - 4.0, 0.0) / detail
			if along < -BEHIND: continue
			if d * detail < GROUND_M: ground.append_array(c.shade)
			for kind: String in c.by:
				var K: Array = Kit.KINDS[kind]
				for l in int(K[0]):
					if d < K[1][l]: _put(by, "%s|%d" % [kind, l], c.by[kind]); break
				if d * detail < K[2]: _put(by, kind + "|sun", c.by[kind])
	stats = {"draws": 0, "tris": 0, "shadow_tris": 0, "models": 0, "us": 0}
	if not ground.is_empty(): by["ground|0"] = ground
	for key: String in _mm: if not by.has(key): (_mm[key] as MultiMeshInstance3D).visible = false
	for key: String in by: _send(key, by[key])
	stats.us = Time.get_ticks_usec() - t0

static func _put(by: Dictionary, key: String, rows: PackedFloat32Array) -> void:
	if not by.has(key): by[key] = rows; return
	var f: PackedFloat32Array = by[key]; by[key] = PackedFloat32Array(); f.append_array(rows); by[key] = f

func _node(key: String) -> MultiMeshInstance3D:
	if _mm.has(key): return _mm[key]
	var kind := key.get_slice("|", 0); var lod := key.get_slice("|", 1); var n := MultiMeshInstance3D.new(); var m := MultiMesh.new(); m.transform_format = MultiMesh.TRANSFORM_3D; m.use_custom_data = true
	n.name = key.replace("|", "_"); n.gi_mode = GeometryInstance3D.GI_MODE_DISABLED; n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	if kind == "ground":
		var q := PlaneMesh.new(); q.size = Vector2.ONE; m.mesh = q; n.material_override = _floor; n.sorting_offset = -5.0
	elif lod == "sun":      # the coarsest model throws the shadow; a parasol's hangs a hand lower, so that the canvas is not in its own shadow and the sun shines through it
		m.mesh = model(kind)[-1]; n.material_override = _dark; n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY; n.layers = SUN_ONLY
		if kind.begins_with("parasol_") and kind != "parasol_shut": n.position.y = -0.14
	else: m.mesh = model(kind)[int(lod)]; n.material_override = _clear if kind in Kit.GLASS else _mat
	n.multimesh = m; add_child(n); _mm[key] = n; return n

func _send(key: String, f: PackedFloat32Array) -> void:
	var n := _node(key); var m := n.multimesh; var count := f.size() / 16
	if m.instance_count < count or m.instance_count > count * 4 + 64: m.instance_count = count + count / 4 + 4
	var full := f.duplicate(); full.resize(m.instance_count * 16); m.buffer = full; m.visible_instance_count = count; n.visible = true
	n.custom_aabb = AABB(_eye - anchor - Vector3(REACH, 30, REACH), Vector3(REACH * 2.0, 60, REACH * 2.0))
	var t := count * _count(m.mesh)
	if key.ends_with("|sun"): stats.shadow_tris += t
	else: stats.tris += t; stats.draws += 1; stats.models += count

static func _count(m: Mesh) -> int:
	if not m.has_meta("tris"): m.set_meta("tris", m.get_faces().size() / 3)
	return m.get_meta("tris")

## Chairs people can sit on now, within r metres of p: [{id, p: world point on the ground under the seat, yaw: looking to the table, table: world point}]. Only open houses. For Runtime/cast.
func seats(p: Vector3, r: float) -> Array:
	var out := []
	for h: Dictionary in houses:
		if h.key < 0 or h.key & 3 != Houses.OPEN or h.key & 4 or (h.at as Vector3).distance_to(p) > r + 40.0: continue
		var tables: Array = h.items.filter(func(q: Array) -> bool: return String(q[0]).begins_with("table")); var k := 0
		for q: Array in h.items:
			k += 1
			if not String(q[0]).begins_with("chair"): continue
			var at: Vector3 = h.at + Vector3(q[1], q[2], q[3])
			if at.distance_to(p) > r: continue
			var best := Vector3.INF
			for t: Array in tables: var c: Vector3 = h.at + Vector3(t[1], t[2], t[3]); if c.distance_to(at) < best.distance_to(at): best = c
			out.append({"id": hash([h.id, k]), "p": at, "yaw": float(q[4]), "table": best})
	return out
