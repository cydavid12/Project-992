class_name BackOnWay extends CanvasLayer
## The city is built along the set drive only. A car that has left it (a turn missed, a saved place that no longer fits) would drive through houses that nobody looked at. Then the picture goes dark for half
## a second and comes back with the car on its drive, a little further on. It should never happen; director/world_director.gd says when (`astray`). Off: on = false.
var main: Node3D
var on := true
var times := 0
var _dark := ColorRect.new()
var _t := -1.0
var _far := 0.0

func _init() -> void:
	layer = 90; name = "BackOnWay"; _dark.color = Color.BLACK; _dark.set_anchors_preset(Control.PRESET_FULL_RECT); _dark.mouse_filter = Control.MOUSE_FILTER_IGNORE; _dark.modulate.a = 0.0; _dark.visible = false; add_child(_dark)

## Once per picture, after the car has moved.
func watch(delta: float) -> void:
	var core: Object = main.director.get("core") if main.director else null
	if core == null or not on or not core.has_method("astray"): return
	if _t < 0.0:
		_far = _far + delta if core.astray() else 0.0
		if _far < 0.6: return
		_t = 0.0; _far = 0.0; print("P992 the car has left its drive (%s); it is put back" % core.sim.why[0])
	var was := _t; _t += delta; _dark.visible = true
	_dark.modulate.a = clampf(_t / 0.3, 0.0, 1.0) if _t < 0.4 else clampf(1.0 - (_t - 0.6) / 0.6, 0.0, 1.0)
	if was < 0.4 and _t >= 0.4: times += 1; _t = 0.4; core.back_on_drive(); main.resume_after_gap()
	if _t > 1.2: _t = -1.0; _dark.visible = false
