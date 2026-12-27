extends SceneTree
## Streets full of life: shares by street and hour, parked cars on the ground they stand on, nothing changing in view, causeway stock.  godot --headless --path Runtime/app -s tests/street_life.gd
const Busy := preload("res://director/busy.gd")
const Stock := preload("res://director/stock.gd")
var Parked: GDScript
var bad := 0
var n := 0
func ok(c: bool, what: String) -> void:
	n += 1
	if not c: bad += 1; print("FAIL ", what)

func _init() -> void:
	_numbers(); _stock()
	if ResourceLoader.exists("res://cast/parked.gd"): Parked = load("res://cast/parked.gd"); _ground(); _bays()
	else: print("street life: the cast is not plugged in, parked cars NOT tested")
	print("street life tests: %d checks, %d failed" % [n, bad]); quit(1 if bad else 0)

func _numbers() -> void:
	var names := {"MacArthur Causeway": "causeway", "Venetian Causeway": "causeway", "Julia Tuttle Causeway": "causeway", "Ocean Drive": "ocean", "Collins Avenue": "collins", "Brickell Avenue": "avenue", "Biscayne Boulevard": "avenue", "Southwest 8th Street": "brickell_side", "SW 10th Street": "brickell_side",
		"South Miami Avenue": "brickell_side", "Northwest 2nd Avenue": "wynwood", "NW 25th Street": "wynwood", "NW 2nd Street": "other", "NW 7th Street": "other", "SW 27th Street": "other", "Northeast 40th Street": "design", "41st Street": "other", "5th Street": "other", "": "other"}
	for q: String in names: ok(Busy.street_class(q) == names[q], "%s is %s" % [q, Busy.street_class(q)])
	var last: float = Busy.park_fill("miami", 23.99)
	for i in 240:
		var h := i * 0.1; var f: float = Busy.park_fill("miami", h); ok(absf(f - last) < 0.012, "the kerb changes slowly at %.1f" % h); last = f
		ok(f >= 0.795 and f <= 0.95, "kerb %.2f at %.1f" % [f, h])
	var day: float = Busy.causeway(13.0) * 6.0 * 140.0; var night: float = Busy.causeway(3.0) * 840.0
	ok(day >= 8.0 and day <= 14.0, "causeway by day %.1f" % day); ok(night < 4.0 and night > 1.0, "causeway at night %.1f" % night)
	var a: Dictionary = Busy.pavement("ocean", 14.0, 0.0); var b: Dictionary = Busy.pavement("ocean", 14.0, 0.5); var c: Dictionary = Busy.pavement("ocean", 4.0, 0.0)
	ok(a.crowd > 1.3 and b.crowd < 0.7 * a.crowd and c.crowd < a.crowd, "crowd by weather and hour"); ok(a.seats > 0.6 and b.seats == 0.0 and c.seats < 0.3, "seats"); ok(a.bags > 0.3 and c.bags < 0.01, "beach bags")
	var sum := 0; for k in Busy.KERB: sum += int(k[1])
	ok(sum == 100, "kerb shares add up"); ok(Busy.gap(50, 22.0) == "" and Busy.gap(50, 10.0) == "delivery_van", "deliveries only by day")
	Busy.life = false; ok(is_equal_approx(Busy.park_fill("miami", 13.0), Busy.old_fill(13.0)), "off is the old curve"); Busy.life = true

## (Without the measured lean the row gives the climb only: on this steep land up to 6 cm.) The fault "parked cars hang above the road": all four tyres on a street that climbs 6 in 100 and leans 2 in 100, whatever way the bay looks.
func _ground() -> void:
	var land := func(x: float, z: float) -> float: return 3.0 + 0.06 * x - 0.02 * z
	for turn in 12:
		var yaw := turn * TAU / 12.0; var f := Vector3(-sin(yaw), 0, -cos(yaw)); var r := Vector3(cos(yaw), 0, -sin(yaw)); var p := PackedVector3Array(); var w := PackedFloat32Array(); var t := PackedFloat32Array()
		for i in 5:
			var q := Vector3(100, 0, 50) + f * 6.7 * i; q.y = land.call(q.x, q.z); p.append(q); w.append(yaw); t.append_array([atan(0.06 * f.x - 0.02 * f.z), atan(0.06 * r.x - 0.02 * r.z)])
		for measured in [true, false]:
			var k = Parked.new(); k.bays(p, w, t if measured else PackedFloat32Array()); var worst := 0.0
			for h in [0, 0x5555555, 0x7ffffff, 12345678]:
				for left in [false, true]:
					var x: Transform3D = k.stand(2, h, 0.95, left)
					for u in [-0.8, 0.8]:
						for s in [-1.4, 1.4]: var tyre: Vector3 = x * Vector3(u, 0.0, s); worst = maxf(worst, absf(tyre.y - float(land.call(tyre.x, tyre.z))))
			ok(worst < (0.006 if measured else 0.06), "tyre %.3f m off the road, yaw %d, measured %s" % [worst, turn * 30, measured]); k.free()

## A row of 60 bays driven past: full enough, one car per bay, no change inside the lens, a driver's change at once.
func _bays() -> void:
	var scene := PackedScene.new(); var plain := Node3D.new(); plain.set_script(load("res://tests/dummy_car.gd")); scene.pack(plain); plain.free()
	var k = Parked.new(); for q in Parked.KINDS + Parked.EXTRA: k._scenes[q] = scene
	var p := PackedVector3Array(); var w := PackedFloat32Array(); for i in 120: p.append(Vector3(5, 0, -6.7 * i)); w.append(0.0)
	k.bays(p, w); k.fill = 0.9; var ctx := {"x": 0.0, "z": 60.0, "fwd": Vector2(0, -1), "origin": [0.0, 0.0, 0.0], "hour": 11.9, "wetness": 0.0, "cut": true, "slug": "miami"}
	k.step(0.5, ctx); ctx.cut = false; var were := {}; var popped := 0; var seen := 0; var full := 0
	for t in 400:
		ctx.z -= 2.0; ctx.hour += 0.005; k.step(0.5, ctx); var now := {}
		for i in k._on:
			var v := Vector2(p[i].x, p[i].z - ctx.z); if v.length() < Parked.SIGHT - 4.0 and -v.y > v.length() * 0.81: now[i] = k._look[i]
		for i in now: if t > 0 and (not were.has(i) or were[i] != now[i]): popped += 1
		were = {}; for i in k._on: were[i] = k._look[i]
		seen += now.size(); full += 1
	ok(popped == 0, "%d cars changed in view" % popped); ok(seen > 400 * 12, "cars in view on average %.1f" % (seen / 400.0)); ok(k._on.size() <= k.most, "no more than %d" % k.most)
	k.keep_out(Vector3(5, 0, ctx.z - 40.0), 20.0, Vector3(0, 0, -1), 1.0); ok(k._on.keys().all(func(i): return absf(p[i].z - ctx.z + 40.0) >= 20.0), "a scene gets its room"); k.free()

## Six straight lanes, a simulation of which only what stock.gd uses is there.
class Road:
	var ne := 2; var names := ["MacArthur Causeway"]; var edge_name := [0, 0]; var edge_speed := [20.0, 20.0]; var edge_lane0 := [0, 3]; var edge_lanes := [3, 3]; var lane_len := [3000.0, 3000.0, 3000.0, 3000.0, 3000.0, 3000.0]; var lane_speed := [20.0, 20.0, 20.0, 20.0, 20.0, 20.0]
	func edges_near(_x: float, _z: float, _r: float) -> Array: return [0, 1]
	func edge_of(l: int) -> int: return l / 3
	func dir(l: int, _s: float) -> Vector2: return Vector2(0, -1) if l < 3 else Vector2(0, 1)
	func pos(l: int, s: float) -> Vector3: return Vector3(4.0 + 3.5 * l, 3.0, -s) if l < 3 else Vector3(4.0 - 3.5 * (l - 1), 3.0, s - 3000.0)
	func comfort(_l: int, _s: float) -> float: return 99.0
class Sim:
	var CAP := 128; var g := Road.new(); var hour := 13.0; var pace := 1.0; var mu := 0.9; var rng := RandomNumberGenerator.new(); var on := PackedByteArray(); var v := PackedFloat32Array(); var lane := PackedInt32Array(); var s := PackedFloat32Array()
	func _init() -> void: on.resize(128); v.resize(128); lane.resize(128); s.resize(128); rng.seed = 5; place(0, "", 1, 500.0, 20.0)
	func place(i: int, _k: String, l: int, at: float, sp: float) -> void: on[i] = 1; v[i] = sp; lane[i] = l; s[i] = at
	func lane_of(i: int) -> int: return lane[i]
	func s_of(i: int) -> float: return s[i]
	func ego_xy() -> Vector2: var q := g.pos(lane[0], s[0]); return Vector2(q.x, q.z)
	func _draw_kind(_e: int) -> String: return "sedan"

func _stock() -> void:
	var sim := Sim.new(); var st := Stock.new(); st.fill(sim, 1.0, 950.0, true); var near := 0; var all := 0; var gap := 1e9
	for i in range(1, 128):
		if sim.on[i] == 0: continue
		all += 1; var q := sim.g.pos(sim.lane[i], sim.s[i]); var r := Vector2(q.x, q.z).distance_to(sim.ego_xy()); near += int(r < 150.0); ok(r > 45.0, "nobody is set down beside the Porsche")
		for j in range(i + 1, 128): if sim.on[j] == 1 and sim.lane[j] == sim.lane[i]: gap = minf(gap, absf(sim.s[i] - sim.s[j]))
	ok(all > 60 and all < 118, "%d on the causeway" % all); ok(gap > 35.0, "gaps in a lane from %.0f m" % gap); ok(near >= 4, "%d near at once" % near)
	for i in range(1, 128): if sim.on[i] == 1 and sim.s[i] > 1100.0: sim.on[i] = 0
	var had := sim.on.duplicate()
	for t in 40: st.fill(sim, 1.0, 950.0)
	for i in range(1, 128):
		if sim.on[i] == 1 and had[i] == 0: var q := sim.g.pos(sim.lane[i], sim.s[i]); var v := Vector2(q.x, q.z) - sim.ego_xy(); ok(v.length() > Stock.HAZE - 12.0 or -v.y < v.length() * 0.78, "a car came out of nothing at %.0f m" % v.length())
	sim.hour = 3.0; var few := Sim.new(); few.hour = 3.0; Stock.new().fill(few, 1.0, 950.0, true); var night := 0; for i in range(1, 128): night += few.on[i]
	ok(night < all / 3, "night %d against %d" % [night, all]); var fog := Sim.new(); Stock.new().fill(fog, 1.0, 150.0, true); var dim := 0; for i in range(1, 128): dim += fog.on[i]
	ok(dim < all / 2, "in fog only as far as one sees: %d" % dim)
