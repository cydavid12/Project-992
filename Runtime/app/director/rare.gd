extends RefCounted
## Rare cars of Miami: how many drive and how many stand at the kerb, by kind of street and hour. One place for the whole subject, asked by both traffic versions.
## Off: `Rare.on = false` before the start; then none of these kinds is drawn by lot (events still bring theirs).
const Busy := preload("busy.gd")
const Seeds := preload("seeds.gd")
static var on := true
## kind of the traffic (scene res://vehicle/traffic/<kind>.tscn): [length, width, acceleration, share of the moving rare cars, share of the parked ones]
const KINDS := {
	"exotic_mid": [4.6, 2.0, 2.5, 22, 17],       # wedge, concept
	"exotic_gt": [4.8, 2.0, 2.5, 22, 17],        # long bonnet
	"exotic_open": [5.45, 2.0, 1.8, 20, 18],     # big open four-seater, company on board
	"classic": [5.65, 2.0, 1.2, 14, 40],         # open cruiser of the fifties in pastel
	"offroad": [5.4, 2.15, 1.3, 16, 8],          # lifted off-roader
	"limo": [8.0, 1.95, 1.0, 6, 0]}              # too long for a painted bay
const MOVING := 1.0 / 30.0                       # of all moving cars, the city over
const PARKED := {"ocean": 1.0 / 25.0, "design": 1.0 / 8.0}      # the showrooms of the Design District have some at the door; everywhere else 1 / 100 (the owner, 27 December: rare is rare)

static func _night(hour: float) -> float: return clampf(maxf((hour - 17.5) / 2.5, (5.0 - hour) / 2.0), 0.0, 1.0)

## Times the usual number of moving ones on such a street.
static func times(klass: String, hour: float) -> float:
	if not on: return 0.0
	match klass:
		"ocean", "collins": return 1.35
		"design": return 2.0                                  # who shops here comes in such a car
		"wynwood": return lerpf(0.08, 0.8, _night(hour))      # workshops and lorries by day, restaurants at night
		"avenue", "brickell_side", "causeway": return 1.0
	return 0.75

## Share of the kerb that a rare car holds.
static func parked_share(klass: String, hour: float) -> float:
	if not on: return 0.0
	if klass == "wynwood": return lerpf(1.0 / 500.0, 1.0 / 100.0, _night(hour))
	return PARKED.get(klass, 1.0 / 100.0)

## The lot of bay n on road e in these three hours, 0..1. Evenly strewn along the kerb instead of thrown: with free lots 10 of the 73 bays of Ocean Drive held one where 6 were wanted.
static func lot(e: int, n: int, slot: int) -> float: return fposmod(n * 0.6180339887 + Seeds.at(e, 0, 101 + slot), 1.0)

## The rare car that stands in a bay, "" for an everyday one. u: the lot whether, w: the lot which, both 0..1.
static func parked(klass: String, hour: float, u: float, w: float) -> String:
	return pick(4, w) if u < parked_share(klass, hour) else ""

static func pick(column: int, u: float) -> String:
	var sum := 0.0
	for k: String in KINDS: sum += KINDS[k][column]
	var x := u * sum; var last := ""
	for k: String in KINDS:
		if KINDS[k][column] <= 0: continue
		last = k; x -= KINDS[k][column]
		if x <= 0.0: return k
	return last

## Weights for a table of traffic whose other kinds add up to `rest`, so that the rare ones are MOVING of all.
static func weights(rest: float) -> Dictionary:
	var out := {}; var sum := 0.0
	for k: String in KINDS: sum += KINDS[k][3]
	for k: String in KINDS: out[k] = rest * MOVING / (1.0 - MOVING) * KINDS[k][3] / sum
	return out
