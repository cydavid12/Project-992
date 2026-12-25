class_name ChaseCamera extends Camera3D
## Camera behind the car. Frame-rate independent; the same drive gives the same picture. Position is relative to the car, so moving the
## origin never shakes it.
var distance := 7.2      # with the height: the car takes a third of the picture's width, road and traffic the rest (LOOK.md, target 1; before 6.6 and 1.75)
var height := 2.05
var _yaw := 0.0
var _pull := 0.0
var _clock := 0.0
var _fresh := true

func _init() -> void:
	keep_aspect = Camera3D.KEEP_WIDTH; fov = 54.0; near = 0.15; far = 12000.0

func cut() -> void: _fresh = true

func follow(car: Transform3D, speed: float, accel: float, delta: float) -> void:
	var f := -car.basis.z; var yaw := atan2(-f.x, -f.z)
	if _fresh: _yaw = yaw; _pull = 0.0; _fresh = false
	_yaw = lerp_angle(_yaw, yaw, 1.0 - exp(-delta * 3.2))
	_pull = lerpf(_pull, clampf(accel * 0.07, -0.5, 0.5), 1.0 - exp(-delta * 1.8))
	_clock += delta
	var b := Basis(Vector3.UP, _yaw)
	var buzz := Vector3(sin(_clock * 7.1) + sin(_clock * 11.3), sin(_clock * 9.7) + sin(_clock * 13.9), 0.0) * 0.0009 * clampf(speed / 30.0, 0.0, 1.5)
	var eye := car.origin + b * (Vector3(0.0, height, distance + _pull) + buzz)
	look_at_from_position(eye, car.origin + b * Vector3(0.0, 0.95, -3.0))
