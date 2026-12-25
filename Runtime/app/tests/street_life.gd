extends SceneTree
## Densities by street and hour. Loads busy.gd directly. Does not touch traffic_sim.
const Busy := preload("res://director/busy.gd")

var bad := 0
var n := 0
func ok(c: bool, what: String) -> void:
	n += 1
	if not c:
		bad += 1
		print("FAIL ", what)

func _init() -> void:
	_names()
	_park()
	_causeway()
	_crowd()
	_clutter()
	_kerb()
	_paint()
	_off()
	print("street life tests: %d checks, %d failed" % [n, bad])
	quit(1 if bad else 0)

func _names() -> void:
	ok(Busy.street_class("MacArthur Causeway") == "causeway", "macarthur")
	ok(Busy.street_class("Venetian Causeway") == "causeway", "venetian")
	ok(Busy.street_class("Julia Tuttle Causeway") == "causeway", "tuttle")
	ok(Busy.street_class("Ocean Drive") == "ocean", "ocean")
	ok(Busy.street_class("Collins Avenue") == "collins", "collins")
	ok(Busy.street_class("Brickell Avenue") == "other", "brickell avenue is not a side street")
	ok(Busy.street_class("Brickell Avenue") != "brickell_side", "brickell avenue class")
	ok(Busy.street_class("Biscayne Boulevard") == "other", "biscayne")
	ok(Busy.street_class("SW 8th Street") == "brickell_side", "sw 8")
	ok(Busy.street_class("SW 10th Street") == "brickell_side", "sw 10")
	ok(Busy.street_class("South Miami Avenue") == "brickell_side", "south miami")
	ok(Busy.street_class("NW 2nd Avenue") == "wynwood", "nw 2")
	ok(Busy.street_class("NW 25th Street") == "wynwood", "nw 25")

func _park() -> void:
	for road in ["Ocean Drive", "Collins Avenue", "SW 10th Street", "NW 25th Street"]:
		for h in [10.0, 15.0, 20.0]:
			var f: float = Busy.park_fill("miami", h, road)
			ok(f >= 0.80 and f <= 0.95, "park %s %s = %s" % [road, h, f])
	ok(is_equal_approx(Busy.park_fill("tokyo", 15.0, "Ocean Drive"), Busy.old_fill(15.0)), "tokyo keeps the old fill")

func _causeway() -> void:
	var day_min := 100.0
	for i in range(7, 19):
		var h := float(i) + 0.2
		var c := Busy.cars_near("causeway", h)
		ok(c >= 8.0 and c <= 14.0, "causeway day %s = %s" % [h, c])
		day_min = minf(day_min, c)
		var near := Busy.cars_near("MacArthur Causeway", h)
		var t := Busy.moving_target(near, "causeway")
		var back := float(t) * 150.0 / Busy.span_m("causeway")
		ok(back >= 7.6 and back <= 14.4, "recovered %s = %s" % [h, back])
	for h in [2.0, 23.0]:
		var c := Busy.cars_near("causeway", h)
		ok(c < day_min and c < 5.0, "causeway night %s = %s" % [h, c])

func _crowd() -> void:
	var dry: Dictionary = Busy.crowd("ocean", 15.0, 0.0)
	ok(float(dry.seated) > 0.0 and float(dry.waiters) > 0.0 and float(dry.groups) > 0.0 and float(dry.beach) > 0.0, "ocean afternoon roles")
	ok(float(dry.walkers) > 4.0, "ocean walkers")
	var wet: Dictionary = Busy.crowd("ocean", 15.0, 0.5)
	ok(float(wet.beach) == 0.0 and float(wet.seated) == 0.0 and float(wet.walkers) < float(dry.walkers), "rain clears the tables")
	var night: Dictionary = Busy.crowd("ocean", 3.0, 0.0)
	ok(float(night.walkers) < float(dry.walkers) and float(night.beach) == 0.0 and float(night.seated) == 0.0, "ocean at 3")
	var cay: Dictionary = Busy.crowd("causeway", 15.0, 0.0)
	ok(float(cay.walkers) < float(dry.walkers), "causeway quieter than the drive")
	ok(float(Busy.crowd("ocean", 8.0, 0.0).dogs) > float(Busy.crowd("ocean", 14.0, 0.0).dogs), "dogs morning over midday")

func _clutter() -> void:
	var items: Array = Busy.clutter_at("ocean", 80.0)
	var have := {}
	var xs := true
	for it in items:
		have[it.kind] = true
		if float(it.x) <= 0.05:
			xs = false
	for kind in ["menu", "bike", "bin", "news", "plant", "crate", "poster", "leaf"]:
		ok(have.has(kind), "clutter has " + kind)
	ok(xs, "clutter stays off the lane")
	var leaves: Array = []
	for it in items:
		if it.kind == "leaf":
			leaves.append(float(it.s))
	leaves.sort()
	ok(leaves.size() >= 3, "enough leaves to see the spacing")
	if leaves.size() >= 3:
		var g0: float = leaves[1] - leaves[0]
		var g1: float = leaves[2] - leaves[1]
		ok(absf(g0 - g1) > 0.05, "leaf spacing is not a constant")

func _kerb() -> void:
	var row: Array = Busy.kerb_row(40, 15.0, 2.3)
	var share: float = Busy.park_fill("miami", 15.0, "Ocean Drive")
	var need := clampi(roundi(share * 40.0), 0, 40)
	var taken := 0
	var jitters := {}
	var van := false
	var scoot := false
	var lane_gap := 99.0
	var outer_max := 0.0
	for r in row:
		if r.taken:
			taken += 1
		jitters[snappedf(float(r.along), 0.0001)] = true
		lane_gap = minf(lane_gap, float(r.offset) - float(r.half))
		outer_max = maxf(outer_max, float(r.outer))
		if r.kind == "delivery_van" and int(r.row) == 2:
			van = float(r.outer) < 2.3 - 0.05
		if r.kind == "scooter":
			var between := false
			for o in row:
				if float(o.s) < float(r.s) - 0.2:
					for q in row:
						if float(q.s) > float(r.s) + 0.2:
							between = true
			if between and float(r.outer) < 2.3 and float(r.offset) - float(r.half) > 0.0:
				scoot = true
	ok(taken == need, "occupancy is round(share * bays) %s vs %s" % [taken, need])
	ok(float(taken) / 40.0 >= 0.80 and float(taken) / 40.0 <= 0.95, "taken fraction %s" % (float(taken) / 40.0))
	ok(40 - taken >= 1, "a gap is left")
	ok(jitters.size() > 1, "along jitter is not one value")
	ok(van, "delivery van in the second row, inside the bay")
	ok(scoot, "a scooter between cars, inside the bay")
	ok(lane_gap >= 0.12 - 1e-4 and outer_max < 2.3 - 0.04, "nothing stands in the lane gap %s outer %s" % [lane_gap, outer_max])

func _paint() -> void:
	var neutral := 0
	for i in 100:
		var p := Busy.pick_paint((float(i) + 0.5) / 100.0)
		if p in ["white", "pearl", "silver", "grey", "graphite", "black"]:
			neutral += 1
	ok(neutral >= 70, "neutral paints %s of 100" % neutral)

func _off() -> void:
	Busy.life = false
	for h in [2.0, 8.0, 10.0, 15.0, 17.0, 21.0]:
		ok(is_equal_approx(Busy.park_fill("miami", h, "Ocean Drive"), Busy.old_fill(h)), "life off %s" % h)
	Busy.life = true
