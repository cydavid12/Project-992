extends RefCounted
## Pure logic for the car-show intro: main.gd only applies the numbers.
## Every curve is continuous (no step above 0.12 per frame except crank, hold, done).

var reduced_motion := false   ## accessibility: skip the black cover and the body shake

const OPEN_START := 2.6
const OPEN_END := 4.2
const TAIL_START := 0.8
const TAIL_END := 2.0
const CRANK_START := 2.0
const CRANK_END := 2.9
const CATCH := 2.9
const CATCH_END := 3.15
const LAMPS_START := 3.2
const LAMPS_END := 3.5
const HOLD_END := 5.6
const DONE_AT := 7.0
const SHAKE_AMP := 0.35
const SHAKE_RISE := 0.3
const SHAKE_FADE_START := 5.3

## Ease in-out with a continuous derivative.
func _smoothstep(x: float) -> float:
	x = clampf(x, 0.0, 1.0)
	return x * x * (3.0 - 2.0 * x)

## State of the intro `t` seconds after everything loaded.
func at(t: float) -> Dictionary:
	var black := 1.0
	if t > OPEN_START:
		black = 1.0 - _smoothstep((t - OPEN_START) / (OPEN_END - OPEN_START))
	if t >= OPEN_END:
		black = 0.0
	var tail := 0.0
	if t > TAIL_START:
		tail = _smoothstep((t - TAIL_START) / (TAIL_END - TAIL_START))
	if t >= TAIL_END:
		tail = 1.0
	var crank := t >= CRANK_START and t < CRANK_END
	var engine := 0.0
	if t >= CATCH:
		engine = clampf((t - CATCH) / (CATCH_END - CATCH), 0.0, 1.0)
	var headlamps := 0.0
	if t > LAMPS_START:
		headlamps = _smoothstep((t - LAMPS_START) / (LAMPS_END - LAMPS_START))
	if t >= LAMPS_END:
		headlamps = 1.0
	var hold := t < HOLD_END
	var shake := 0.0
	if t > CATCH and t < HOLD_END:
		if t < CATCH + SHAKE_RISE:
			shake = SHAKE_AMP * _smoothstep((t - CATCH) / SHAKE_RISE)
		elif t < HOLD_END - SHAKE_RISE:
			shake = SHAKE_AMP
		else:
			shake = SHAKE_AMP * (1.0 - _smoothstep((t - (HOLD_END - SHAKE_RISE)) / SHAKE_RISE))
	if t >= HOLD_END:
		shake = 0.0
	var done := t >= DONE_AT
	if reduced_motion:
		black = 0.0
		shake = 0.0
	return {"black": black, "tail": tail, "engine": engine, "crank": crank, "headlamps": headlamps, "hold": hold, "shake": shake, "done": done}

## Short version after sleep: 1.2 s, no black, tail dips to 0.55 and returns, nothing else.
func wake(t: float) -> Dictionary:
	var tail := 1.0
	if t > 0.0 and t < 1.2:
		var d := sin(PI * t / 1.2)
		tail = 1.0 - 0.45 * d * d
	if t >= 1.2:
		tail = 1.0
	return {"black": 0.0, "tail": tail, "engine": 1.0, "crank": false, "headlamps": 1.0, "hold": false, "shake": 0.0, "done": t >= 1.2}

## Idle body shake in metres: at most 0.0008, only below 0.5 m/s, faded by 2 m/s. The slow beat of a flat six at idle, once per turn of its
## camshaft (6.7 Hz at 800 rpm): 30 pictures a second can show that; the firings (40 Hz) would only shimmer. main.gd hands it to the car.
static func idle_shake(time: float, rpm: float, speed: float) -> Vector3:
	if speed >= 2.0:
		return Vector3.ZERO
	var amp := 0.0008
	if speed > 0.5:
		amp *= 1.0 - clampf((speed - 0.5) / 1.5, 0.0, 1.0)
	if amp <= 0.0:
		return Vector3.ZERO
	var freq := fmod(rpm / 120.0, 12.0)
	var phase := time * freq * TAU
	var v := Vector3(
		sin(phase) * amp,
		sin(phase * 1.3 + 0.7) * amp * 0.5,
		sin(phase * 0.7 + 2.1) * amp * 0.5)
	if v.length() > 0.0008:
		v = v.normalized() * 0.0008
	return v
