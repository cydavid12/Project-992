extends RefCounted
## Traffic density multiplier for row TRA07: weekday/season/holiday shape, clamped to [0.4, 1.35]
## and slew-limited to 2 percent per simulated minute (also across midnight). Called once per
## simulated second from world_director._conditions.
const MIN := 0.4
const MAX := 1.35
const SLEW := 0.02            # max absolute change per simulated minute

var _last := 1.0              # last emitted factor
var _last_local := 0.0        # local time it was emitted at

## Circular distance in hours between two clock hours, in [0, 12].
static func _cdist(a: float, b: float) -> float:
	return absf(fposmod(a - b + 12.0, 24.0) - 12.0)

## Raised-cosine bump: 1 at center, 0 at width hours away, smooth in between.
static func _bump(h: float, center: float, width: float) -> float:
	var x := _cdist(h, center) / width
	if x >= 1.0:
		return 0.0
	return 0.5 * (1.0 + cos(PI * x))

static func _weekday(local: float) -> int:
	return Time.get_date_dict_from_unix_time(int(local)).weekday   # 0=Sun .. 6=Sat

static func _month(local: float) -> int:
	return Time.get_date_dict_from_unix_time(int(local)).month

static func _hour(local: float) -> float:
	return fposmod(local, 86400.0) / 3600.0

static func _is_holiday(local: float) -> bool:
	var d := Time.get_date_dict_from_unix_time(int(local))
	return (d.month == 1 and d.day == 1) or (d.month == 12 and d.day == 25)

## Raw (unsmoothed) density shape for this place and clock time.
static func _raw(place: String, local: float) -> float:
	var h := _hour(local)
	var wd := _weekday(local)
	var mo := _month(local)
	var weekend := wd == 0 or wd == 6
	var miami := place == "miami"
	var f := 1.0

	if wd >= 1 and wd <= 5:                       # working days: morning and evening peaks
		f += 0.25 * _bump(h, 8.0, 2.0)
		f += 0.20 * _bump(h, 18.0, 2.0)
	elif wd == 6:                                 # Saturday: late shopping peak and busy nights
		f += 0.30 * _bump(h, 16.0, 3.0)
		f += 0.20 * _bump(h, 22.0, 3.0)
	else:                                         # Sunday: calm mornings
		f -= 0.35 * _bump(h, 8.0, 4.0)

	if miami:                                     # Miami beach streets
		if weekend:
			f += 0.20 * _bump(h, 15.0, 5.0)     # weekend afternoons
			f += 0.15 * _bump(h, 22.0, 4.0)     # weekend nights
		if mo == 12 or mo == 1 or mo == 2 or mo == 3 or mo == 4:   # December to April
			f += 0.15

	if _is_holiday(local):                        # holidays: calm mornings
		f -= 0.30 * _bump(h, 8.0, 4.0)

	return clampf(f, 0.0, 2.0)

## Density factor for `place` at simulated unix time `local`; always in [MIN, MAX] and moving
## by at most SLEW per simulated minute.
func factor(place: String, local: float) -> float:
	var target := clampf(_raw(place, local), MIN, MAX)
	var dt := local - _last_local
	if dt < 0.0:
		dt = 0.0
	var max_delta := SLEW * dt / 60.0
	var lo := _last - max_delta
	var hi := _last + max_delta
	target = clampf(target, lo, hi)
	_last = target
	_last_local = local
	return clampf(target, MIN, MAX)


## Street life of Miami. false: the old fill curve, the old target, no extras. One switch for the whole row.
static var life := true

## What stands at the kerb, shares of 100 (as REGION in traffic_sim.gd, without buses and lorries). Paint is chosen in vehicle/traffic.gd: seven of ten white, silver, grey or black.
const KERB := [["sedan", 25], ["suv", 30], ["suv_large", 16], ["hatch", 6], ["compact", 8], ["estate", 2], ["van", 7], ["exotic_gt", 1], ["motorcycle", 3], ["delivery_van", 2]]

## The kind of street by the names in the road graph. Brickell Avenue and Biscayne are through roads; Wynwood is the grid of NW 20th to 29th Street.
static func street_class(name: String) -> String:
	var n := name.to_lower()
	for w in ["causeway", "macarthur", "venetian", "tuttle"]: if w in n: return "causeway"
	if "ocean drive" in n: return "ocean"
	if "collins" in n: return "collins"
	if "brickell avenue" in n or "biscayne" in n: return "avenue"
	if n in ["northeast 38th street", "northeast 39th street", "northeast 40th street", "northeast 41st street"]: return "design"      # the Design District
	var p := n.replace("northwest", "nw").replace("southwest", "sw").replace("southeast", "se").split(" ", false)
	var k := int(p[1]) if p.size() > 1 and p[0] in ["nw", "sw", "se"] else 0      # "nw 2nd avenue" -> 2
	if "wynwood" in n or p.size() > 2 and p[0] == "nw" and (k >= 20 and k < 30 and p[2] == "street" or k == 2 and p[2] == "avenue"): return "wynwood"
	if "brickell" in n or "south miami avenue" in n or p.size() > 2 and p[0] in ["sw", "se"] and k > 0 and k < 16: return "brickell_side"
	return "other"

static func old_fill(h: float) -> float:
	return lerpf(0.86, 0.68, clampf((h - 7.0) / 3.0, 0.0, 1.0)) if h < 17.0 else lerpf(0.68, 0.86, clampf((h - 17.0) / 4.0, 0.0, 1.0))

## Share of the kerb spaces that are full, the whole city alike, by hour (joined by straight lines): residents and hotel guests at night, shops and beach by day, restaurants last.
const FULL := [[0, 0.88], [3, 0.80], [6, 0.80], [8, 0.84], [12, 0.90], [17, 0.90], [20, 0.94], [22, 0.94], [24, 0.88]]
static func park_fill(place: String, h: float) -> float:
	if not life or place != "miami": return old_fill(h)
	for i in FULL.size() - 1: if h < FULL[i + 1][0]: return lerpf(FULL[i][1], FULL[i + 1][1], (h - FULL[i][0]) / float(FULL[i + 1][0] - FULL[i][0]))
	return 0.88

## traffic_sim keeps 7 of 100 spaces free for ever, so the knob has to sit above the share.
static func sim_fill(share: float) -> float: return clampf(share / 0.93, 0.0, 1.0)

## Vehicles on a causeway, per metre of lane. 0.014 = one every 70 m in each lane: with three lanes each way about ten within 150 m ahead of the camera.
static func causeway(h: float) -> float:
	return lerpf(0.0030, 0.0142, smoothstep(5.0, 7.5, h) * (1.0 - smoothstep(19.0, 23.5, h))) + 0.0025 * (_bump(h, 8.2, 1.6) + _bump(h, 17.6, 2.0))

## What stands in a single gap between two parked cars, too short for a driver to use: a rank of hired scooters, a motorcycle, a van at its deliveries. "": nothing.
static func gap(h: int, hour: float) -> String:
	var u := h % 100
	if u < 34: return "scooter"
	if u < 42: return "motorcycle"
	return "delivery_van" if u < 60 and hour > 6.5 and hour < 18.0 else ""

static func pick_kind(u: float) -> String:
	var x := u * 100.0
	for p in KERB:
		x -= float(p[1])
		if x <= 0.0: return String(p[0])
	return "sedan"

## The pavement by kind of street and hour, before the city's own curve in people.gd: {crowd: times the usual number, groups: share of couples and threes, seats: share of
## taken seats, bags: share of single walkers with a bag for the beach}. Rain empties seats and thins the rest.
static func pavement(klass: String, h: float, rain: float) -> Dictionary:
	var day := smoothstep(7.0, 10.0, h) * (1.0 - smoothstep(17.5, 20.0, h)); var eve := smoothstep(16.0, 19.0, h) * (1.0 - smoothstep(22.5, 24.0, h)) + (1.0 - smoothstep(0.0, 2.5, h)); var wet := rain > 0.12
	var c: Array = {"ocean": [1.45, 1.6, 0.62], "collins": [1.15, 1.2, 0.5], "wynwood": [0.9, 1.45, 0.58], "brickell_side": [1.15, 1.1, 0.42], "design": [1.15, 1.1, 0.6], "avenue": [1.1, 0.95, 0.4], "causeway": [0.3, 0.1, 0.3]}.get(klass, [1.0, 1.0, 0.4])
	return {"crowd": lerpf(1.0, c[0] if day >= eve else c[1], maxf(day, eve)) * (0.45 if wet else 1.0), "groups": c[2], "seats": 0.0 if wet else lerpf(0.12, 0.9 if klass in ["ocean", "wynwood", "collins", "design"] else 0.65, maxf(day * 0.85, eve)), "bags": 0.6 * day if klass in ["ocean", "collins"] and not wet else 0.0}
