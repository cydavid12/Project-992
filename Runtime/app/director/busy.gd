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


## Street life. false: the old fill curve, the old target, no extras. One switch for the whole row.
static var life := true

## Shares of 100. White, pearl, silver, grey, graphite and black are 80 of them.
const PAINTS := [
	["white", 24], ["pearl", 6], ["silver", 16], ["grey", 14], ["graphite", 8], ["black", 12],
	["navy", 4], ["blue", 4], ["red", 4], ["green", 2], ["sand", 3], ["maroon", 3],
]
## Kerb mix of 100. No bus and no lorry: those stay in the moving lanes.
const KERB := [
	["sedan", 18], ["suv", 22], ["suv_large", 10], ["hatch", 8], ["compact", 7], ["estate", 6],
	["van", 6], ["scooter", 10], ["motorcycle", 4], ["exotic_gt", 3], ["delivery_van", 6],
]
const PARK := ["ocean", "collins", "brickell_side", "wynwood"]
## kind, spacing metres, chance of a repeat. The first of each kind is kept so a short block is not bare.
const CLUTTER := {
	"ocean": [["menu", 18.0, 0.72], ["bike", 24.0, 0.58], ["bin", 22.0, 0.75], ["news", 36.0, 0.5], ["plant", 16.0, 0.66], ["crate", 28.0, 0.48], ["poster", 20.0, 0.52], ["leaf", 7.0, 0.8]],
	"collins": [["menu", 20.0, 0.64], ["bike", 28.0, 0.5], ["bin", 24.0, 0.7], ["news", 40.0, 0.45], ["plant", 18.0, 0.55], ["crate", 32.0, 0.4], ["poster", 22.0, 0.46], ["leaf", 8.0, 0.7]],
	"wynwood": [["menu", 22.0, 0.5], ["bike", 26.0, 0.55], ["bin", 20.0, 0.7], ["news", 34.0, 0.42], ["plant", 20.0, 0.5], ["crate", 24.0, 0.55], ["poster", 16.0, 0.62], ["leaf", 9.0, 0.65]],
	"brickell_side": [["menu", 24.0, 0.48], ["bike", 30.0, 0.45], ["bin", 22.0, 0.68], ["news", 40.0, 0.4], ["plant", 22.0, 0.5], ["crate", 26.0, 0.5], ["poster", 24.0, 0.4], ["leaf", 10.0, 0.6]],
	"other": [["bin", 40.0, 0.35], ["leaf", 14.0, 0.45]],
	"causeway": [["leaf", 18.0, 0.3]],
}

static func _u(a: int, b: int) -> float:
	return fposmod(sin(float(a) * 12.9898 + float(b) * 78.233) * 43758.5453, 1.0)

## Class tokens pass through. Street names are read the way the graph stores them.
static func _klass(name: String) -> String:
	if name in PARK or name == "causeway" or name == "other":
		return name
	return street_class(name)

static func _nw_band(n: String) -> bool:
	for i in range(20, 30):
		if n.contains("nw %d" % i):
			return true
	return false

static func _se_sw(n: String) -> bool:
	for i in range(1, 16):
		var th := "st" if i == 1 else "nd" if i == 2 else "rd" if i == 3 else "th"
		var a := str(i)
		if n.contains("sw %s " % a) or n.contains("se %s " % a) or n.contains("sw %s%s" % [a, th]) or n.contains("se %s%s" % [a, th]):
			return true
	return false

## Brickell Avenue and Biscayne are through roads. Side streets south and west of downtown park; Wynwood is the NW grid.
static func street_class(name: String) -> String:
	var n := name.to_lower()
	if n.contains("causeway") or n.contains("macarthur") or n.contains("venetian") or n.contains("tuttle"):
		return "causeway"
	if n.contains("ocean drive"):
		return "ocean"
	if n.contains("collins"):
		return "collins"
	if n.contains("wynwood") or n.contains("nw 2nd") or n.contains("nw 2 ") or _nw_band(n):
		return "wynwood"
	if n.contains("brickell avenue") or n.contains("biscayne"):
		return "other"
	if n.contains("brickell") or n.contains("south miami avenue") or _se_sw(n):
		return "brickell_side"
	return "other"

## The curve world_director used before street life. Kept so life = false is the same number.
static func old_fill(h: float) -> float:
	return lerpf(0.86, 0.68, clampf((h - 7.0) / 3.0, 0.0, 1.0)) if h < 17.0 else lerpf(0.68, 0.86, clampf((h - 17.0) / 4.0, 0.0, 1.0))

## Share of kerb spaces that should be full. Day and evening on a parking street sit in 0.80..0.95.
static func park_fill(place: String, h: float, road: String) -> float:
	if not life or place != "miami":
		return old_fill(h)
	var k := _klass(road)
	if road != "" and not k in PARK:
		return old_fill(h)
	if h >= 8.0 and h < 22.0:
		return lerpf(0.82, 0.94, 1.0 - clampf(absf(h - 15.0) / 7.0, 0.0, 1.0))
	if h >= 22.0 or h < 6.0:
		return 0.60
	return 0.74

## taken() also demands a fixed 0.93 roll, so the knob has to sit above the share or the row never reaches it.
static func sim_fill(share: float) -> float:
	return clampf(share / 0.93, 0.0, 1.0)

## Cars inside 150 m, ahead and across, before the calendar factor. Causeway day stays inside 8..14.
static func cars_near(klass: String, h: float) -> float:
	var k := _klass(klass)
	var day := h >= 7.0 and h < 19.0
	var night := h < 5.5 or h >= 22.5
	if k == "causeway":
		if day:
			var up := clampf((h - 7.0) / 3.5, 0.0, 1.0)
			var down := 1.0 if h < 16.0 else clampf((19.0 - h) / 3.0, 0.0, 1.0)
			return lerpf(8.2, 13.2, up * down)
		return 2.6 if night else 5.5
	if k == "ocean" or k == "collins":
		return 6.5 if day else 2.2 if night else 4.2
	if k in PARK:
		return 4.8 if day else 1.8 if night else 3.2
	return 4.0 if day else 1.6 if night else 2.8

## How far the kept cars are spread. Short on a causeway so the same target sits inside the view.
static func span_m(klass: String) -> float:
	return 260.0 if _klass(klass) == "causeway" else 460.0

static func moving_target(near: float, klass: String) -> int:
	return clampi(roundi(near * span_m(klass) / 150.0), 2, 118)

## People on about 40 m of pavement. Rain is in here once; ped_rate already has its own cut.
static func crowd(klass: String, h: float, rain: float) -> Dictionary:
	var k := _klass(klass)
	var wet := rain > 0.12
	var open := 0.42 if wet else 1.0
	var day := h >= 8.0 and h < 18.5
	var eve := h >= 8.0 and h < 22.5
	var walkers := 3.2 if day else 2.2 if eve else 0.6
	if k == "causeway":
		walkers = 1.1 if day else 0.35
	elif k == "ocean":
		walkers = 9.5 if day else 6.2 if eve else 1.4
	elif k in PARK:
		walkers = 6.4 if day else 4.6 if eve else 1.1
	walkers *= open
	var cafe := k in PARK and eve and not wet
	var beach := 3.4 if k == "ocean" and day and not wet else 0.0
	var dog_h := (h >= 6.5 and h < 10.5) or (h >= 16.0 and h < 19.5)
	var dogs := (2.4 if dog_h else 0.7) * (0.25 if wet else 1.0) * (0.2 if k == "causeway" else 1.0)
	var seated := 0.0
	var waiters := 0.0
	if cafe:
		seated = 3.6 if k == "ocean" else 2.2
		if h >= 11.0:
			waiters = 0.55
	var groups := 0.4
	if not wet and eve:
		groups = 2.8 if k == "ocean" else 1.6 if k in PARK else 0.6
	var crossings := 0.4 if k == "causeway" or wet or not eve else 1.8
	return {"walkers": walkers, "groups": groups, "seated": seated, "waiters": waiters, "dogs": dogs, "beach": beach, "crossings": crossings}

## Pavement multiplier. Dry on purpose: ped_rate already halves rain and snow.
static func foot_scale(klass: String, h: float) -> float:
	var k := _klass(klass)
	if k == "causeway":
		return 0.3
	if k in PARK:
		return clampf(0.9 + float(crowd(k, h, 0.0).walkers) / 12.0, 0.85, 1.55)
	return 1.0

static func pick_paint(u: float) -> String:
	var x := u * 100.0
	for p in PAINTS:
		x -= float(p[1])
		if x <= 0.0:
			return String(p[0])
	return "white"

static func pick_kind(u: float) -> String:
	var x := u * 100.0
	for p in KERB:
		x -= float(p[1])
		if x <= 0.0:
			return String(p[0])
	return "sedan"

static func half_w(kind: String) -> float:
	if kind == "scooter" or kind == "motorcycle":
		return 0.38
	if kind == "delivery_van":
		return 1.05
	if kind == "van" or kind == "suv_large":
		return 1.0
	return 0.92

## Metres from the lane edge of the bay toward the kerb. The outer face stays inside the bay.
static func kerb_offset(kind: String, bay_w: float) -> float:
	var half := half_w(kind)
	var want := bay_w - (0.42 + half) if kind == "scooter" or kind == "motorcycle" else bay_w * 0.46
	var lo := half + 0.12          # keeps the body 12 cm off the travel lane
	var hi := bay_w - 0.05 - half
	return clampf(want, lo, maxf(hi, lo))

## One parking row. Occupancy is exactly round(share * bays). Scooters sit nearer the kerb; the van uses the car line.
static func kerb_row(bays: int, hour: float, bay_w: float = 2.3) -> Array:
	var share := park_fill("miami", hour, "Ocean Drive")
	var need := clampi(roundi(share * float(bays)), 0, bays)
	var mark := PackedByteArray()
	mark.resize(bays)
	var got := 0
	var s := 0.0
	var guard := 0
	while s < float(bays) and got < need and guard < bays * 3:
		var i := clampi(int(s), 0, bays - 1)
		if mark[i] == 0:
			mark[i] = 1
			got += 1
		s += lerpf(0.55, 1.65, _u(guard, 4 + int(hour)))
		guard += 1
	if got < need:
		var order: Array = []
		for i in bays:
			order.append(i)
		order.sort_custom(func(a, b): return _u(a, 91) < _u(b, 91))
		for i in order:
			if got >= need:
				break
			if mark[i] == 0:
				mark[i] = 1
				got += 1
	var idx: Array = []
	for i in bays:
		if mark[i] == 1:
			idx.append(i)
	var kinds: Array = []
	for i in idx:
		kinds.append(pick_kind(_u(i, 11 + int(hour * 3.0))))
	if bays >= 8 and idx.size() > 0 and not kinds.has("delivery_van"):
		kinds[mini(1, kinds.size() - 1)] = "delivery_van"
	var scoot_between := false
	for j in kinds.size():
		if (kinds[j] == "scooter" or kinds[j] == "motorcycle") and j > 0 and j < kinds.size() - 1:
			scoot_between = true
	if not scoot_between and kinds.size() >= 3:
		var mid := kinds.size() / 2
		if kinds[mid] == "delivery_van":
			mid = mid + 1 if mid + 1 < kinds.size() else mid - 1
		kinds[mid] = "scooter"
	var out: Array = []
	for j in idx.size():
		var i: int = idx[j]
		var kind := String(kinds[j])
		var half := half_w(kind)
		var off := kerb_offset(kind, bay_w)
		var row := 2 if kind == "delivery_van" else 0 if kind == "scooter" or kind == "motorcycle" else 1
		var sign := 1.0 if _u(i, 6) < 0.5 else -1.0
		var along := sign * lerpf(0.35, 0.7, _u(i, 5))
		out.append({
			"bay": i, "kind": kind, "row": row, "taken": true,
			"along": along, "s": 6.6 * float(i) + along,
			"offset": off, "half": half, "outer": off + half,
			"paint": pick_paint(_u(i, 21)),
			"dirt": lerpf(0.02, 0.16, _u(i, 8)),
			"tilt": lerpf(0.012, 0.04, _u(i, 9)),
		})
	return out

static func _cx(kind: String, u: float) -> float:
	# x = 0 at the kerb, positive toward the shops. The lane is the other way.
	if kind == "leaf":
		return lerpf(0.12, 0.45, u)
	if kind == "bike":
		return lerpf(0.35, 0.70, u)
	if kind == "menu":
		return lerpf(2.1, 2.6, u)
	if kind == "poster" or kind == "crate":
		return lerpf(2.55, 3.15, u)
	return lerpf(1.9, 2.5, u)

## Stands, bikes, bins, papers, plants, crates, posters, leaves. Spacing is jittered so it is not a grid.
static func clutter_at(klass: String, length: float) -> Array:
	var spec: Array = CLUTTER.get(_klass(klass), CLUTTER["other"])
	var out: Array = []
	for item in spec:
		var kind := String(item[0])
		var every := float(item[1])
		var p := float(item[2])
		if length < every * 0.45:
			continue
		var s := every * (0.28 + 0.4 * _u(kind.hash(), 3))
		var n := 0
		while s < length - 0.8 and n < 24:
			var roll := _u(n * 17 + kind.hash(), 2)
			if n == 0 or roll < p:
				var jit := (_u(n + 1, kind.hash()) - 0.5) * minf(every * 0.45, 2.4)
				out.append({"kind": kind, "s": s + jit, "x": _cx(kind, _u(n + 4, kind.hash()))})
			s += every * (0.85 + 0.3 * _u(n + 9, kind.hash()))
			n += 1
	return out
