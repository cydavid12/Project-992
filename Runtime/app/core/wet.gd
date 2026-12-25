class_name P992Wet extends RefCounted
## How wet each kind of thing is, from the director's weather: fills the numbers of shaders/wet.gdshaderinc. The road follows the director's `wetness` exactly (grip, spray and sound
## use the same number); everything else has its own store: walls catch little and dry soon, pale paving darkens before the road and is dry before it, puddles fill last and stay longest.
## Runs on the clock's time, so sleep, jumps and a sped-up clock come out right. core/shelter.gd says where the rain cannot reach.
const SETTLE := 240.0                 # seconds of clock time without a step after which the state is worked out afresh
var walls := 0.0
var paving := 0.0
var road := 0.0
var pools := 0.0
var leaves := 0.0
var running := 0.0                    # water still on the move: 1 in rain, gone minutes after it
var blow := Vector2.ZERO
var shelter := Shelter.new()
var _utc := NAN

## d: director.weather() or the lab's fixed weather. sun: height of the sun, -1..1.
func step(d: Dictionary, utc: float, sun := 0.0) -> void:
	var rain := millimetres(d); var film := clampf(float(d.get("wetness", 0.0)), 0.0, 1.0); var dt := utc - _utc
	var wind := Vector2(d.get("wind_x", 0.0), d.get("wind_z", 0.0)); var storm := clampf(wind.length() / 14.0, 0.0, 1.0)
	var to := wind.normalized() * storm; blow = to if is_nan(_utc) or dt < 0.0 or dt > SETTLE else blow.lerp(to, 1.0 - exp(-dt / 8.0))
	if is_nan(_utc) or dt < 0.0 or dt > SETTLE: settle(rain, film, storm)
	elif dt > 0.0:
		var fall := minf(rain, 12.0) * 0.0009 * dt          # the director's own rate for the road film
		if rain >= 0.1:
			paving = minf(paving + fall * 1.8, 1.0); leaves = minf(leaves + fall * 4.0, 1.0); walls = minf(walls + fall * (0.6 + 1.0 * storm), 1.0)
			pools = minf(pools + fall * 0.6 * smoothstep(0.3, 0.7, film), 1.0)
		else:
			var day := clampf(sun, 0.0, 1.0) * (1.0 - float(d.get("cloud", 0.3)) * 0.75)
			var dry := (0.25 + maxf(float(d.get("temperature", 24.0)), 0.0) * 0.045 + wind.length() * 0.09 + day * 2.2) / 3600.0 * dt
			paving = maxf(paving - dry * 1.35, 0.0); leaves = maxf(leaves - dry * 4.0, 0.0); walls = maxf(walls - dry * 1.7, 0.0); pools = maxf(pools - dry * 0.45, 0.0)
		running += ((1.0 if rain >= 0.1 else 0.0) - running) * (1.0 - exp(-dt / (40.0 if rain >= 0.1 else 170.0)))
	road = film; _utc = utc

## A believable state when nobody watched: rain that has been falling, or a street that has been drying since the film was full.
func settle(rain: float, film: float, storm: float) -> void:
	if rain >= 0.1:
		paving = minf(film * 1.8, 1.0); leaves = minf(film * 4.0, 1.0); walls = minf(film * (0.6 + storm), 1.0) if film < 1.0 else 1.0; pools = 1.0 if film >= 1.0 else maxf(film - 0.3, 0.0) * 0.6; running = 1.0
	else:
		var gone := 1.0 - film
		paving = maxf(1.0 - gone * 1.35, 0.0); leaves = maxf(1.0 - gone * 4.0, 0.0); walls = maxf(1.0 - gone * 1.7, 0.0); pools = 1.0 - gone * 0.45 if film > 0.0 else 0.0; running = 0.0

static func millimetres(d: Dictionary) -> float: return float(d.get("rain_mm_h", 14.0 * pow(float(d.get("rain", 0.0)), 2.0)))

func any() -> bool: return walls + paving + road + pools + leaves > 0.0005

func show() -> void:
	RenderingServer.global_shader_parameter_set("p992_wet", Vector4(walls, paving, road, pools))
	RenderingServer.global_shader_parameter_set("p992_wet_air", Vector4(blow.x, blow.y, running, leaves))
