class_name Pace extends RefCounted
## Even steps. The display shows a picture for whole refreshes, but the time the engine measures between two of them wavers by some milliseconds; a car moved by the
## measured time trembles against the road. So each step is a whole number of refreshes, and what is left over is worked off a little at a time: no time is lost or won.
const GAP := 0.1                     # longer than this the drive does not try to catch up (as before)
var refresh := 1.0 / 60.0
var _k := 2; var _debt := 0.0

func step(real: float) -> float:
	if real <= 0.0: return 0.0
	if real > GAP: _debt = 0.0; return GAP
	var t := real + _debt
	if absf(t - _k * refresh) > 0.75 * refresh: _k = maxi(1, roundi(t / refresh))      # really longer or shorter, not only measured so
	var out := _k * refresh; out += clampf((t - out) * 0.05, -0.0004, 0.0004); _debt = t - out      # at most 0.4 ms a frame, about 1 cm at 25 m/s
	return out

## The engine's limit for a time per picture. One more than wanted: the engine's timer is then a little early and the display's own beat decides (its Metal
## driver also asks for each picture to stay at least 1 / max_fps). With exactly 30 the two clocks drift apart, and each time they cross pictures stay 1 or 3 refreshes.
static func limit(ms: float) -> int: return floori(1000.0 / ms + 0.01) + 1
