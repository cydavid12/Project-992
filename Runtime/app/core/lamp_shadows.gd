extends "res://light/street_lamps.gd"
## The street lamps of rt/light with a plan for their shadows: only `most` lamps cast one, the nearest to what the camera looks at. A lamp keeps its
## shadow until another is clearly nearer, fades it out, and only then the next one fades in, so nothing pops when the nearest lamp changes.
const FADE_S := 0.5
var most := 2
var planned := true                  # false: the first two of the pool, switched hard (for comparison)
var caster_mask := 0xFFFFFFFF        # what may throw a shadow in lamp light (core/shadow_plan.gd)
var held := {}                       # lamp (its place in the world, 10 cm) -> strength of its shadow 0..1
var _moved := Vector3.ZERO

func _init() -> void: shadowed = 0

func shift(d: Vector3) -> void:
	super.shift(d); _moved += d

func update(camera: Camera3D, lamp_level: float, rig: P992Light) -> void:
	super.update(camera, lamp_level, rig)
	var by := {}; var flat := Vector3(-camera.global_basis.z.x, 0.0, -camera.global_basis.z.z).normalized(); var focus := camera.global_position + flat * 12.0; var far := {}
	for i in _pool.size():
		var l := _pool[i]
		if not l.visible: _shade(l, 0.0); continue
		if not planned: _shade(l, 1.0 if i < 2 else 0.0); continue
		var k := Vector3i(((l.global_position - _moved) * 10.0).round()); by[k] = l; far[k] = Vector2(l.global_position.x - focus.x, l.global_position.z - focus.z).length()
	if not planned: held.clear(); return
	held = choose(held, far, most, minf(get_process_delta_time(), 0.1) / FADE_S)
	for k: Vector3i in by: _shade(by[k], held.get(k, 0.0))

## held: lamp -> strength; far: lamp -> metres; step: how much a strength may change now. Never more than `n` lamps at a time.
static func choose(held_: Dictionary, far: Dictionary, n: int, step: float) -> Dictionary:
	var keys := far.keys(); var out := {}
	keys.sort_custom(func(a: Variant, b: Variant) -> bool: return far[a] * (0.8 if held_.has(a) else 1.0) < far[b] * (0.8 if held_.has(b) else 1.0))
	var want := keys.slice(0, n); var fresh := held_.is_empty()
	for k: Variant in held_:
		if not far.has(k): continue                    # its light has gone out of reach
		var s := move_toward(held_[k], 1.0 if k in want else 0.0, step)
		if s > 0.0 or k in want: out[k] = s
	for k: Variant in want:
		if not out.has(k) and out.size() < n: out[k] = 1.0 if fresh else minf(step, 1.0)
	return out

func _shade(l: SpotLight3D, s: float) -> void:
	if l.get_meta("shade", -1.0) != s: l.set_meta("shade", s); l.shadow_enabled = s > 0.0; l.shadow_opacity = maxf(s, 0.001)
	if l.shadow_caster_mask != caster_mask: l.shadow_caster_mask = caster_mask
	_fit(l)   # the frame a shadow fades in, before the next lamp tick
