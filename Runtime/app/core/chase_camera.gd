class_name ChaseCamera extends Camera3D
## Low rear three-quarter tracking shot (ART.md): steady, no shake, the car always in the middle. Frame-rate independent; the same drive gives the same picture. Position is relative to the car, so moving the
## origin never shakes it.
var distance := 7.2      # with these three the car takes about a third of the picture's width, road and traffic the rest
var height := 1.6
var side := -1.7         # metres to the left, the traffic side: its flank shows, no crown or lamp post comes between, and a car in the next lane passes 0.8 m beside the camera
var _yaw := 0.0
var _pull := 0.0
var _fresh := true

func _init() -> void:
	keep_aspect = Camera3D.KEEP_WIDTH; fov = 54.0; near = 0.15; far = 12000.0

func cut() -> void: _fresh = true

func follow(car: Transform3D, _speed: float, accel: float, delta: float) -> void:
	var f := -car.basis.z; var yaw := atan2(-f.x, -f.z)
	if _fresh: _yaw = yaw; _pull = 0.0; _fresh = false
	_yaw = lerp_angle(_yaw, yaw, 1.0 - exp(-delta * 3.2))
	_pull = lerpf(_pull, clampf(accel * 0.07, -0.5, 0.5), 1.0 - exp(-delta * 1.8))
	var b := Basis(Vector3.UP, _yaw)
	var eye := car.origin + b * Vector3(side, height, distance + _pull)
	look_at_from_position(eye, car.origin + b * Vector3(0.35, 0.95, -0.5))
