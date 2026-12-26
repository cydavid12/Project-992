class_name CastCrowd extends Node3D
## Draws people. add() everyone each frame, then flush(). Bodies, cloth and motion: export/folk.py. Near: one MultiMesh per body and level. Beyond REACH[1]: ONE MultiMesh for everybody (shaders/folk.gdshaderinc, FAR).
## A person who is given a key keeps his place in the buffer, so that the picture's motion vectors always compare him with himself. When he changes to another
## level, his new place is filled one frame before it is used (HIDE: the new body stands inside the old one): its first real frame then has a true frame before it.
const REACH := [9.0, 24.0, 62.0, 170.0]
const STRIDE := 16; const FEET_M := 42.0; const HIDE := 0.5; const BAG_M := 75.0
const PROPS := {"phone": 1, "walk_phone": 1, "sit_phone": 1, "call": 1, "photo": 1, "coffee": 1, "walk_coffee": 1, "umbrella": 2, "walk_umbrella": 2}
static var _shared := {}                 # asset path -> meshes, materials: a second crowd costs no memory
var info: Dictionary
var bodies: Array = []
var walkers := PackedInt32Array()        # bodies for the street; adults several times, children seldom
var hikers := PackedInt32Array()         # none in this cast; events then take walkers
var roles := {}                          # "jog" "beach" "police" "guard" "work" "evening" "office" "child" -> bodies
var count := 0
var lists: Array = []                    # one per MultiMesh: {mm, node, buf, n, top, slots, free, seen, level}
var _far: Array = []; var _thing: Dictionary; var _feet: Dictionary; var _near: Array = []; var _prop: Array = []; var _auto := 0; var _cast: Array = []
var _bags: Array = []; var _lead: Dictionary
var _was := {}                           # key -> the MultiMesh he was in last

func load_season(season: String) -> bool:
	var p := "res://cast/assets/people_folk.res"
	if not _shared.has(p):
		if not ResourceLoader.exists(p): return false
		_shared[p] = _open(load(p))
	var a: Dictionary = _shared[p]
	for c in get_children(): c.queue_free()
	info = a.info; bodies = info.bodies; lists = []; _was = {}; _near = []; _far = []; _prop = a.prop; _cast = a.cast; hikers = []; walkers = []; roles = {"jog": [], "beach": [], "police": [], "guard": [], "work": [], "evening": [], "office": [], "child": [], "dog": []}
	var warm := season == "summer"
	for i in bodies.size():
		var t: String = bodies[i].tags
		if ("s" if warm else "a") in t: walkers.append_array([i, i, i])
		if "c" in t and warm: walkers.append(i)
		if "o" in t: walkers.append(i)
		for q: Array in [["j", "jog"], ["b", "beach"], ["p", "police"], ["g", "guard"], ["w", "work"], ["e", "evening"], ["o", "office"], ["c", "child"], ["k", "dog"]]: if q[0] in t: roles[q[1]].append(i)
	if walkers.is_empty(): for i in bodies.size(): walkers.append(i)
	for i in bodies.size(): _near.append([_list(a.near[i][0], null, 0), _list(a.near[i][1], null, 1)])
	_far = [_list(a.blank[0], a.far[0], 2), _list(a.blank[1], a.far[1], 3)]; _thing = _list(a.things, a.thing_mat, 1); _thing.thing = true; _bags = []; for m: Mesh in a.bags: var q := _list(m, a.thing_mat, 3); q.thing = true; _bags.append(q)
	_lead = _list(a.lead, a.lead_mat, 3); _lead.thing = true; _feet = _list(a.feet, a.feet_mat, 3); return true

## Everything out of the file once: materials are shared by all crowds.
static func _open(r: Resource) -> Dictionary:
	var inf: Dictionary = r.get_meta("info"); var par := {"poses": _array(r, "poses"), "dress": ImageTexture.create_from_image(r.get_meta("dress")), "sheet": _array(r, "sheet"), "relief": _array(r, "relief"), "corners": ImageTexture.create_from_image(r.get_meta("corners"))}
	var mat := func(n: String, level := -1) -> ShaderMaterial:
		var m := ShaderMaterial.new(); m.shader = load("res://cast/shaders/%s.gdshader" % n); for k: String in par: m.set_shader_parameter(k, par[k])
		if level >= 0: m.set_shader_parameter("level", level)
		return m
	var body: ShaderMaterial = mat.call("folk"); var hair: ShaderMaterial = mat.call("folk_hair"); var near: Array = r.get_meta("near")
	for l: Array in near: for m: ArrayMesh in l: for s in m.get_surface_count(): m.surface_set_material(s, hair if m.surface_get_name(s) == "hair" else body)
	var prop := []
	for b: Dictionary in inf.bodies:
		var q := PackedByteArray(); q.resize(int(b.rows) + 1)
		for c: String in b.clips: if PROPS.has(c): for i in range(int(b.clips[c].row), int(b.clips[c].row) + int(b.clips[c].frames) + 1): q[i] = PROPS[c]
		prop.append(q)
	return {"info": inf, "near": near, "blank": r.get_meta("blank"), "things": r.get_meta("things"), "bags": r.get_meta("bags"), "lead": _line(), "lead_mat": _leather(), "far": [mat.call("folk_far", 0), mat.call("folk_far", 1)], "cast": [mat.call("folk_cast", 0), mat.call("folk_cast", 1)], "thing_mat": mat.call("folk_thing"), "feet": _soles(), "feet_mat": mat.call("folk_feet"), "prop": prop}

static func _array(r: Resource, k: String) -> Texture2DArray: var t := Texture2DArray.new(); t.create_from_images(r.get_meta(k)); return t      # images, not textures: a bake without a display cannot save arrays

## Three squares on the ground: under each sole and under the body.
static func _soles() -> ArrayMesh:
	var s := []; s.resize(Mesh.ARRAY_MAX); var p := PackedVector3Array(); var a := PackedVector2Array(); var b := PackedVector2Array()
	for k in 3: for c: Vector2 in [Vector2(0, 0), Vector2(1, 0), Vector2(1, 1), Vector2(0, 0), Vector2(1, 1), Vector2(0, 1)]: p.append(Vector3.ZERO); a.append(c); b.append(Vector2(k, 0))
	s[Mesh.ARRAY_VERTEX] = p; s[Mesh.ARRAY_TEX_UV] = a; s[Mesh.ARRAY_TEX_UV2] = b; var m := ArrayMesh.new(); m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, s); m.custom_aabb = AABB(Vector3(-1.0, -0.1, -1.0), Vector3(2.0, 0.3, 2.0)); return m

## A thin line one metre along y: a dog's lead, stretched between hand and collar.
static func _line() -> Mesh: var c := CylinderMesh.new(); c.top_radius = 0.006; c.bottom_radius = 0.006; c.height = 1.0; c.radial_segments = 4; c.rings = 1; c.cap_top = false; c.cap_bottom = false; return c
static func _leather() -> Material: var m := StandardMaterial3D.new(); m.albedo_color = Color(0.10, 0.04, 0.03); m.roughness = 0.7; return m

func _list(m: Mesh, mat: Material, l: int) -> Dictionary:
	var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.use_custom_data = true; mm.mesh = m; var n := MultiMeshInstance3D.new(); n.multimesh = mm; n.material_override = mat; n.gi_mode = GeometryInstance3D.GI_MODE_DISABLED; n.visible = false
	n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if l < 3 else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; add_child(n); var d := {"mm": mm, "node": n, "buf": PackedFloat32Array(), "n": 0, "top": 0, "slots": {}, "free": [], "seen": {}, "level": l}; lists.append(d); return d

## The mesh and material that throw everybody's shadow in one draw call (level 2 or 3), for core/shadow_plan.gd.
func caster(level: int) -> Array: return [(_far[level - 2].mm as MultiMesh).mesh, _cast[level - 2]] if level > 1 and not _far.is_empty() else []

func has_clip(body: int, clip: String) -> bool: return bodies[body].clips.has(clip)

## People differ in height by some percent; who they are decides.
static func size(body: int, colours: int) -> float: return 0.955 + 0.0113 * float((body * 5 + colours * 3) % 9)

## Row of the pose table. walk clips: at = metres walked; others: at = seconds. colours: gives the true stride of this person's height.
func row(body: int, clip: String, at: float, colours := -1) -> float:
	var c: Dictionary = bodies[body].clips.get(clip, bodies[body].clips.values()[0]); var f := float(c.frames)
	return float(c.row) + (fposmod(at / (float(c.stride) * (size(body, colours) if colours >= 0 else 1.0)), 1.0) * f if c.has("stride") else fposmod(at * float(c.fps), f))

## pos relative to the drawing origin; far = metres to the camera; a, b, share: two rows of the pose table and how much of the second; key: who it is from frame to frame, any number but 0.
func add(body: int, colours: int, pos: Vector3, yaw: float, a: float, b: float, share: float, far: float, _umbrella := false, key := 0, bag := 0) -> void:
	if far > REACH[3]: return
	if key == 0: _auto += 1; key = -_auto
	var who := float(body * 64 + colours); var s := size(body, colours); var g: Array = _near[body]; count += 1; var old: Variant = _was.get(key); var k := 1.0
	if old != null and (old.level > 1 or is_same(old, g[0]) or is_same(old, g[1])): k = 0.95 if old.level > (0 if far < REACH[0] else 1 if far < REACH[1] else 2 if far < REACH[2] else 3) else 1.05      # no flicker at the border
	else: old = null
	var to: Dictionary = g[0] if far < REACH[0] * k else g[1] if far < REACH[1] * k else _far[0] if far < REACH[2] * k else _far[1]
	if old != null and not is_same(old, to): _place(old, key, pos, yaw, a, b, share, who, s); _place(to, key, pos, yaw, a, b, share, who + HIDE, s)
	else: _place(to, key, pos, yaw, a, b, share, who, s)
	_was[key] = to
	var p: int = _prop[body][mini(int(a), _prop[body].size() - 1)]
	if p == 2 or p == 1 and far < 30.0: _place(_thing, key, pos, yaw, a, b, share, who, s)
	if bag > 0 and far < BAG_M: _place(_bags[bag - 1], key, pos, yaw, a, b, share, who, s)
	if far < FEET_M: _place(_feet, key, pos, yaw, a, b, share, who, s)

## Where the right hand is, relative to the person's place; clips walk_walk and wait only.
func grip(body: int, clip: String, at: float, colours: int, yaw: float) -> Vector3:
	var c: Dictionary = bodies[body].clips[clip]; var f := row(body, clip, at, colours) - float(c.row); var i := int(f); var g: Array = c.grip; var u: Array = g[i]; var v: Array = g[mini(i + 1, g.size() - 1)]
	return Vector3(u[0], u[1], u[2]).lerp(Vector3(v[0], v[1], v[2]), f - i).rotated(Vector3.UP, yaw) * size(body, colours)

func lead(from: Vector3, to: Vector3, key: int) -> void:
	var y := to - from; var x := y.cross(Vector3.UP).normalized(); var z := x.cross(y.normalized()); var m := (from + to) * 0.5; _place(_lead, key, m, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0); var q: PackedFloat32Array = _lead.buf; var o: int = _lead.slots[key] * STRIDE
	q[o] = x.x; q[o + 1] = y.x; q[o + 2] = z.x; q[o + 4] = x.y; q[o + 5] = y.y; q[o + 6] = z.y; q[o + 8] = x.z; q[o + 9] = y.z; q[o + 10] = z.z

static func _place(d: Dictionary, key: int, p: Vector3, yaw: float, a: float, b: float, share: float, who: float, s: float) -> void:
	var i: int = d.slots.get(key, -1)
	if i < 0:
		if d.free.is_empty(): i = d.top; d.top = i + 1
		else: i = d.free.pop_back()
		d.slots[key] = i
		if (i + 1) * STRIDE > d.buf.size(): var g: PackedFloat32Array = d.buf; g.resize((i + (64 if d.level > 1 else 8)) * STRIDE); d.buf = g      # in large steps: a new buffer forgets the last frame
	d.seen[key] = true; d.n += 1; _put(d.buf, i * STRIDE, p, yaw, a, b, share, who, s)

static func _put(q: PackedFloat32Array, o: int, p: Vector3, yaw: float, a: float, b: float, share: float, who: float, size_ := 1.0) -> void:
	var c := cos(yaw) * size_; var s := sin(yaw) * size_
	q[o] = c; q[o + 1] = 0.0; q[o + 2] = s; q[o + 3] = p.x; q[o + 4] = 0.0; q[o + 5] = size_; q[o + 6] = 0.0; q[o + 7] = p.y; q[o + 8] = -s; q[o + 9] = 0.0; q[o + 10] = c; q[o + 11] = p.z
	q[o + 12] = a; q[o + 13] = b; q[o + 14] = share; q[o + 15] = who

func flush() -> void:
	for d: Dictionary in lists:
		if d.slots.size() > d.n:                                         # who was not named again: his place becomes empty (no size) until somebody needs it
			var q: PackedFloat32Array = d.buf
			for k: int in d.slots.keys():
				if d.seen.has(k): continue
				var i: int = d.slots[k]; for j in 12: q[i * STRIDE + j] = 0.0
				d.slots.erase(k); d.free.append(i)
			d.buf = q
			if d.n == 0: d.free = []; d.top = 0
		d.seen.clear(); _send(d); d.n = 0
	if _was.size() > 2 * count + 64: for k: int in _was.keys(): if not _was[k].slots.has(k): _was.erase(k)
	count = 0; _auto = 0

func _send(d: Dictionary) -> void:
	var node: MultiMeshInstance3D = d.node; node.visible = d.n > 0
	if d.n == 0: return
	var mm: MultiMesh = d.mm; var q: PackedFloat32Array = d.buf
	if mm.instance_count * STRIDE != q.size(): mm.instance_count = q.size() / STRIDE
	mm.buffer = q; mm.visible_instance_count = d.top
