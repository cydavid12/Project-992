class_name CarHabits extends RefCounted
## What the Porsche does by itself when the caller does not say: the wing, the dirt it picks up, the pops at the exhaust. Numbers only, no picture (test/habits.gd).
var wing := 0.0          # 0 as set, 1 flat (less drag), below 0 raised as an air brake
var dirt := 0.06         # road film, 0..1
var pop := 0.0           # strength of the flame at the pipes now
var popped := false      # a new pop began in this frame (for sound)
var _flat := 0.0
var _pull := 0.0
var _left := 0
var _wait := 0.0
var _dice := RandomNumberGenerator.new()

func _init() -> void: _dice.seed = 992

## Flat after a second of fast, straight, open road; up at once for a bend, a lift of the foot or the brakes; past its rest under hard braking.
func blade(speed: float, accel: float, brake: float, lateral: float, delta: float) -> float:
	_flat = _flat + delta if speed > (23.0 if wing > 0.5 else 26.0) and accel > -0.4 and brake < 0.05 and absf(lateral) < 1.5 else 0.0
	var goal := 1.0 if _flat > 1.0 else -0.5 * smoothstep(3.0, 6.0, -accel) if brake > 0.05 and speed > 14.0 else 0.0
	wing = move_toward(wing, goal, delta * 3.0); return wing

## Film gathers with the road covered (two thirds of its limit after 30 km, one lap of Miami); spray on a wet road adds a little; falling rain takes it off within minutes.
func soil(speed: float, wet: float, rain: float, delta: float) -> float:
	dirt += (lerpf(0.30, 0.16, smoothstep(0.1, 0.5, wet)) - dirt) * maxf(0.0, 1.0 - exp(-speed * delta / 30000.0)) if dirt < (0.30 if wet < 0.1 else 0.16) else 0.0
	dirt = lerpf(dirt, 0.03, 1.0 - exp(-delta * rain / 150.0)); return snappedf(dirt, 0.002)      # steps: the materials are written only when it changes

## Lifting off after a hard pull: two to four short pops, then quiet for a while.
func crackle(speed: float, accel: float, delta: float) -> float:
	popped = false; _pull = maxf(_pull - delta * 2.5, accel); _wait -= delta; pop = maxf(pop - delta * 14.0, 0.0)
	if _pull > 1.6 and accel < 0.1 and speed > 13.0 and _left == 0 and _wait <= 0.0: _left = _dice.randi_range(2, 4); _wait = 0.08; _pull = 0.0
	if _left > 0 and _wait <= 0.0: _left -= 1; pop = _dice.randf_range(0.5, 1.0); popped = true; _wait = _dice.randf_range(0.07, 0.22) if _left > 0 else 6.0
	return pop
