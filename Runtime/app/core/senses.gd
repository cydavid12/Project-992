class_name Senses extends RefCounted
## What the Mac and the road say, once a second, in the words of core/reactions.gd. Nothing here asks macOS for a permission: every answer comes
## from public system calls that need none, and an unknown answer (-1) never changes the drive.
const HOLD := 4.0             # s another app must play before it counts: a message ping is not music
const HOT := 45.0             # s at "serious" heat during which only the extras go; after that the picture gets lighter too (power.gd)
const LIGHT_M := 200.0
const QUIET_FILE := "quiet"   # while this empty file lies in the settings folder the wallpaper is quiet (a Focus automation in Shortcuts can put it there)
var ask: Callable = Mac.ask   # a test puts its own Mac here
var dir := "user://"
var _cpu := PackedFloat64Array()
var _plays := 0.0
var _hot := 0.0

## Share of the processors that OTHER programs use since the last call. 0 the first time and where unknown.
func others_cpu() -> float:
	var now := PackedFloat64Array([ask.call(Mac.CPU_TICKS, 0), ask.call(Mac.CPU_TICKS, 1), ask.call(Mac.CPU_SECONDS)]); var was := _cpu; _cpu = now
	if was.is_empty() or now[0] < 0.0 or now[2] < 0.0 or was[0] < 0.0 or now[1] - was[1] < 0.5: return 0.0       # also when the system's counter starts again
	return clampf((now[0] - was[0] - (now[2] - was[2])) / (now[1] - was[1]), 0.0, 1.0)

## The graphics chip without our own share: `ours` milliseconds per picture of `every`. Our own work must never make the city emptier by itself.
static func others_gpu(percent: float, ours: float, every: float) -> float:
	return 0.0 if percent < 0.0 or ours <= 0.0 or every <= 0.0 else clampf(percent / 100.0 - ours / every, 0.0, 1.0)

## 0 to 1: another app plays, long enough to be music or a film.
func music(delta: float) -> float:
	_plays = minf(_plays + delta, HOLD * 2.0) if ask.call(Mac.OTHERS_AUDIO) > 0.0 else 0.0
	return clampf(_plays / HOLD - 1.0, 0.0, 1.0)

## Focus (when macOS lets us see it), a call that is going on, or the file.
func quiet() -> bool: return ask.call(Mac.FOCUS) == 1.0 or ask.call(Mac.OTHERS_AUDIO) == 2.0 or FileAccess.file_exists(dir.path_join(QUIET_FILE))

## Heat as power.gd gets it: "serious" counts as "fair" at first, so that people and traffic thin out before the picture loses anything.
func heat_for_picture(thermal: int, delta: float) -> int:
	_hot = _hot + delta if thermal >= 2 else maxf(0.0, _hot - delta)
	return 1 if thermal == 2 and _hot < HOT else thermal

## The next lamp on our own way: {light_red, light_m}. Follows the planned lane, so the lamp of a side street never counts.
static func lamp(core: Object) -> Dictionary:
	var none := {"light_red": false, "light_m": 0.0}
	if core == null: return none
	var g: Object = core.graph; var sim: Object = core.sim; var p: PackedInt32Array = sim.path[0]
	for m in range(sim.pi[0], p.size()):
		var c: int = p[m] - g.nl; var d: float = sim.start[0][m] - sim.odo[0]
		if d > LIGHT_M: break
		if c >= 0 and d >= 0.0 and g.conn_tls[c] >= 0: return {"light_red": g.until_red(c, sim.now) <= 2.0, "light_m": d}
	return none

func read(main: Node, hour: float, delta: float) -> Dictionary:
	var battery: float = ask.call(Mac.BATTERY); var fps: float = maxf(1.0, float(main.preset.get("fps", 30)))
	var s := {"on_battery": ask.call(Mac.ON_BATTERY) == 1.0, "battery": battery / 100.0 if battery >= 0.0 else -1.0, "low_power": ask.call(Mac.LOW_POWER) == 1.0,
		"thermal": int(maxf(0.0, ask.call(Mac.THERMAL))), "load": maxf(others_cpu(), others_gpu(ask.call(Mac.GPU_PERCENT), main.gpu_ms(), 1000.0 / fps)),
		"quiet": quiet(), "music": music(delta), "hour": hour, "road": "city" if main.director.ego().get("stretch", "") == "city" else "open"}
	s.merge(lamp(main.director.get("core"))); return s
