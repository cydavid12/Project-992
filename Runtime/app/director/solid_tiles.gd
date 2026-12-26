extends RefCounted
## Fills solids.gd round the Porsche from solids.p9s (Runtime/worldgen/wg_solids.py): trunks, posts, rails, walls and houses of the packed city.
## The file is read once, about 6 MB. After that a few rows go in or out per picture, nearest block first; nothing is asked of the graphics chip.
const ROW := 9
const NEAR := 200.0                 # blocks nearer than this are in; an accident begins at most that far away in town
const FAR := 260.0                  # and leave behind this
const BIT := 12                     # rows between two looks at the clock
var rows := PackedFloat32Array()
var blocks := {}                    # Vector2i -> [first row, rows]
var size := 64.0
var _in := {}                       # block -> rows that are in; full when it equals the block's own number
var _todo: Array[Vector2i] = []
var _gone: Array = []               # keys of solids.gd to take out, one per picture step
var _at := Vector2.INF
var last_us := 0                    # what the last step took, for the profile and the tests


func open(file: String) -> bool:
	rows = PackedFloat32Array(); blocks = {}; _in = {}; _todo = []; _gone = []; _at = Vector2.INF
	var f := FileAccess.open(file, FileAccess.READ)
	if f == null:
		return false
	if f.get_buffer(4).get_string_from_ascii() != "P9S1":
		push_warning("solids: %s is not a list of solid things" % file)
		return false
	var n := f.get_32()
	size = float(f.get_32())
	var head := f.get_buffer(n * 16).to_int32_array()
	rows = f.get_buffer(f.get_length() - f.get_position()).to_float32_array()
	if head.size() != n * 4 or (n > 0 and (head[n * 4 - 2] + head[n * 4 - 1]) * ROW != rows.size()):
		push_warning("solids: %s is cut short" % file)
		rows = PackedFloat32Array()
		return false
	for i in n:
		blocks[Vector2i(head[i * 4], head[i * 4 + 1])] = Vector2i(head[i * 4 + 2], head[i * 4 + 3])
	return true


## The hash was emptied: everything goes in again.
func reset() -> void:
	_in = {}; _todo = []; _gone = []; _at = Vector2.INF


func waiting() -> int:
	return _todo.size() + _gone.size()


func _away(k: Vector2i, here: Vector2) -> float:
	var a := Vector2(k) * size
	return here.distance_to(here.clamp(a, a + Vector2(size, size)))


func _look(here: Vector2) -> void:
	_at = here
	for k: Vector2i in _in.keys():
		if _away(k, here) > FAR:
			for i in range(0, _in[k], BIT):
				_gone.append([k, i])
			_in.erase(k)
	_todo = []
	var a := Vector2i(((here - Vector2(NEAR, NEAR)) / size).floor())
	var b := Vector2i(((here + Vector2(NEAR, NEAR)) / size).floor())
	for x in range(a.x, b.x + 1):
		for z in range(a.y, b.y + 1):
			var k := Vector2i(x, z)
			if blocks.has(k) and _in.get(k, 0) < blocks[k].y and _away(k, here) < NEAR:
				_todo.append(k)
	_todo.sort_custom(func(p: Vector2i, q: Vector2i) -> bool: return _away(p, here) > _away(q, here))      # the last one is taken first


## Once per picture. us: how long it may take, about.
func step(solids: Object, here: Vector2, us: int) -> void:
	if rows.is_empty():
		return
	var t0 := Time.get_ticks_usec()
	if here.distance_squared_to(_at) > 144.0:
		_look(here)
	while Time.get_ticks_usec() - t0 < us:
		if not _gone.is_empty():
			solids.remove(_gone.pop_back())
		elif not _todo.is_empty():
			var k: Vector2i = _todo[-1]
			var b: Vector2i = blocks[k]
			var had: int = _in.get(k, 0)
			var to := mini(had + BIT, b.y)
			solids.take(rows, b.x + had, b.x + to, [k, had])
			_in[k] = to
			if to == b.y:
				_todo.pop_back()
		else:
			break
	last_us = Time.get_ticks_usec() - t0
