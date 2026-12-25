## How the drive answers to the Mac. Pure logic: pace, extras, sound and a short note.
## Pausing and saving live in power.gd; this file only answers.
extends RefCounted

const MIN_PACE := 0.75
const MAX_PACE := 1.12
const CITY_PUSH_CAP := 1.04
const PLUG_PACE := 1.12
const CALM_PACE := 0.94
const LOW_BATTERY_PACE := 0.88
const CALM_EXTRAS := 0.6
const LOW_BATTERY_EXTRAS := 0.3
const THERMAL_EXTRAS := 0.3
const LOW_POWER_EXTRAS := 0.45
const LOAD_EXTRAS := 0.5
const QUIET_EXTRAS := 0.2
const QUIET_SOUND := 0.35
const UNDER_MUSIC := 0.5         # our sound while another app plays
const NIGHT_SOUND := 0.6
const NIGHT := [23.0, 7.0]       # local hours
const PLUG_RISE := 2.0   # s to reach full push
const PLUG_HOLD := 4.0   # s at full push
const PLUG_FADE := 4.0   # s to fade back to 1.0
const RED_LIGHT_M := 200.0
const RED_RETURN := 0.5  # s to return to 1.0 under red light
const LOAD_HIGH := 0.85
const LOAD_HIGH_FOR := 5.0   # s
const LOAD_LOW := 0.6
const LOAD_LOW_FOR := 10.0   # s
const MUSIC_PACE_STEP := 0.02
const PACE_MAX_RATE := 0.12  # per second

var _pace_target: float = 1.0
var _extras_target: float = 1.0
var _sound_target: float = 1.0
var _plug_phase: String = ""
var _plug_timer: float = 0.0
var _had_battery: bool = false
var _load_high_timer: float = 0.0
var _load_low_timer: float = 0.0

## What the drive itself gets for `extras`: the city thins out but never empties, whatever comes together (people, traffic).
static func crowd(extras: float) -> float: return lerpf(0.55, 1.0, clampf(extras, 0.0, 1.0))

## {on_battery, battery (0..1, below 0 unknown), low_power, thermal, load (of OTHER programs), quiet, music (0..1), hour (below 0 unknown), light_red, light_m, road, enabled}
func observe(s: Dictionary, delta: float) -> Dictionary:
	var enabled := bool(s.get("enabled", true))
	if not enabled:
		return {"pace": 1.0, "extras": 1.0, "sound": 1.0, "note": ""}

	var on_battery := bool(s.get("on_battery", false))
	var battery := float(s.get("battery", 1.0)); if battery < 0.0: battery = 1.0      # unknown is not empty
	var low_power := bool(s.get("low_power", false)); var hour := float(s.get("hour", -1.0))
	var thermal := int(s.get("thermal", 0))
	var load := float(s.get("load", 0.0))
	var quiet := bool(s.get("quiet", false))
	var music := float(s.get("music", 0.0))
	var light_red := bool(s.get("light_red", false))
	var light_m := float(s.get("light_m", 0.0))
	var road := String(s.get("road", "open"))

	var note := ""
	var target_pace := 1.0
	var target_extras := 1.0
	var target_sound := 1.0

	# Plug-in detection: on_battery true -> false since last call.
	# Starting the app while plugged in is not a plug-in (_had_battery starts false).
	var just_plugged := false
	if _had_battery and not on_battery:
		just_plugged = true
	_had_battery = on_battery

	# Plug-in push: rise over PLUG_RISE, hold PLUG_HOLD, fade over PLUG_FADE.
	# Quiet cancels the push.
	if not quiet:
		if just_plugged:
			_plug_phase = "rise"
			_plug_timer = 0.0
		if _plug_phase != "":
			_plug_timer += delta
			var phase_pace := 1.0
			match _plug_phase:
				"rise":
					phase_pace = 1.0 + (PLUG_PACE - 1.0) * clampf(_plug_timer / PLUG_RISE, 0.0, 1.0)
					if _plug_timer >= PLUG_RISE:
						_plug_phase = "hold"
						_plug_timer = 0.0
				"hold":
					phase_pace = PLUG_PACE
					if _plug_timer >= PLUG_HOLD:
						_plug_phase = "fade"
						_plug_timer = 0.0
				"fade":
					phase_pace = PLUG_PACE - (PLUG_PACE - 1.0) * clampf(_plug_timer / PLUG_FADE, 0.0, 1.0)
					if _plug_timer >= PLUG_FADE:
						_plug_phase = ""
			if road == "city":
				phase_pace = minf(phase_pace, CITY_PUSH_CAP)
			target_pace = phase_pace
			note = "Plugged in - easing up"

	# Low battery / calm when unplugged.
	if on_battery:
		if battery < 0.2:
			target_pace = minf(target_pace, LOW_BATTERY_PACE)
			target_extras = minf(target_extras, LOW_BATTERY_EXTRAS)
			note = "Low battery - calming down"
		else:
			target_pace = minf(target_pace, CALM_PACE)
			target_extras = minf(target_extras, CALM_EXTRAS)
			note = "On battery - calm"

	# Low Power Mode, also with the plug in: the person asked for less.
	if low_power:
		target_pace = minf(target_pace, CALM_PACE)
		target_extras = minf(target_extras, LOW_POWER_EXTRAS)
		if note == "": note = "Low Power Mode - calm"

	# Heat reduces extras only; pace is unchanged.
	if thermal >= 2:
		target_extras = minf(target_extras, THERMAL_EXTRAS)

	# Sustained high load raises extras until load stays low for LOAD_LOW_FOR.
	if load > LOAD_HIGH:
		_load_high_timer += delta
		_load_low_timer = 0.0
	elif load < LOAD_LOW:
		_load_low_timer += delta
		if _load_low_timer >= LOAD_LOW_FOR:
			_load_high_timer = 0.0
	if _load_high_timer >= LOAD_HIGH_FOR:
		target_extras = minf(target_extras, LOAD_EXTRAS)

	# Late in the evening and under somebody else's sound ours steps back.
	if hour >= NIGHT[0] or (hour >= 0.0 and hour < NIGHT[1]): target_sound = NIGHT_SOUND
	if music > 0.0: target_sound = minf(target_sound, UNDER_MUSIC)

	# Quiet: cancel push, reduce extras and sound.
	if quiet:
		target_extras = minf(target_extras, QUIET_EXTRAS)
		target_sound = minf(target_sound, QUIET_SOUND)
		note = "Quiet"
		_plug_phase = ""

	# Red light: cap pace at 1.0; if already above 1.0, return within RED_RETURN.
	var red_now := light_red and light_m < RED_LIGHT_M
	if red_now:
		target_pace = minf(target_pace, 1.0)
		note = "Red light"

	# Music nudges pace up by at most MUSIC_PACE_STEP, only when enabled.
	if music > 0.0 and not red_now:
		var nudge := clampf(music, 0.0, 1.0) * MUSIC_PACE_STEP
		target_pace = minf(target_pace + nudge, MAX_PACE)

	# Smooth pace slew. Red light returning from above 1.0 uses the fast rate.
	var rate_delta := PACE_MAX_RATE * delta
	if red_now and _pace_target > 1.0:
		var step := ((MAX_PACE - 1.0) / RED_RETURN) * delta
		_pace_target = maxf(1.0, _pace_target - step)
	else:
		var diff := target_pace - _pace_target
		if absf(diff) > rate_delta:
			_pace_target += sign(diff) * rate_delta
		else:
			_pace_target = target_pace
		_pace_target = clampf(_pace_target, MIN_PACE, MAX_PACE)

	# Extras and sound slew at the normal smooth rate.
	var diff_e := target_extras - _extras_target
	if absf(diff_e) > rate_delta:
		_extras_target += sign(diff_e) * rate_delta
	else:
		_extras_target = target_extras
	_extras_target = clampf(_extras_target, 0.0, 1.0)
	var diff_s := target_sound - _sound_target
	if absf(diff_s) > rate_delta:
		_sound_target += sign(diff_s) * rate_delta
	else:
		_sound_target = target_sound
	_sound_target = clampf(_sound_target, 0.0, 1.0)

	return {"pace": _pace_target, "extras": _extras_target, "sound": _sound_target, "note": note}
