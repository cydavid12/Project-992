class_name PowerPolicy extends RefCounted
## What the wallpaper may spend, from what the Mac reports. Same order of rules as P992Core's PowerPolicy: hidden, then heat, then
## battery. A pure function, tested by tests/run.gd.
enum Mode { RUN, REDUCED, PAUSED }

## s: visible, asleep, locked, user_paused, on_battery, low_power, thermal (0 nominal .. 3 critical), pause_on_battery
static func decide(s: Dictionary) -> Dictionary:
	if s.get("user_paused", false): return {"mode": Mode.PAUSED, "why": "Paused"}
	if s.get("asleep", false) or s.get("locked", false): return {"mode": Mode.PAUSED, "why": "Paused: display off"}
	if not s.get("visible", true): return {"mode": Mode.PAUSED, "why": "Paused: covered by windows"}
	var heat := int(s.get("thermal", 0))
	if heat >= 3: return {"mode": Mode.PAUSED, "why": "Paused: the Mac is too hot"}
	if s.get("on_battery", false) and s.get("pause_on_battery", false): return {"mode": Mode.PAUSED, "why": "Paused: on battery"}
	if heat == 2: return {"mode": Mode.REDUCED, "why": "Reduced: the Mac is hot"}
	if s.get("low_power", false): return {"mode": Mode.REDUCED, "why": "Reduced: Low Power Mode"}
	if s.get("on_battery", false): return {"mode": Mode.REDUCED, "why": "Reduced: on battery"}
	return {"mode": Mode.RUN, "why": ""}
