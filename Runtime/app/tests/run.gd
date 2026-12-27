extends SceneTree
## Logic tests, no picture: godot --headless --path . -s tests/run.gd
var bad := 0; var n := 0
func ok(c: bool, what: String) -> void:
	n += 1
	if not c: bad += 1; print("FAIL ", what)

func _init() -> void:
	_scripts(); _power(); _governor(); _places(); _speed(); _motion(); _spread(); _set_path(); _profile(); _shadows(); _stream_limits(); _stream_memory(); _stream_disk(); _covered(); _stream_broken(); _skyline(); _neon(); _heavens(); _credits(); _bascule(); _car_weather(); _night(); _rain(); _drips(); _lists(); _stutter(); _sea(); _landmarks()
	print("P992 tests: %d checks, %d failed" % [n, bad]); quit(1 if bad else 0)

## The sky's own life (Runtime/cast/godot/sky_plan.gd): right nights, never a strobe, thunder after its flash, a true rainbow, planets where they stood.
func _heavens() -> void:
	var p: GDScript = load(ProjectSettings.globalize_path("res://").path_join("../cast/godot/sky_plan.gd")); var at := func(d: String) -> float: return Time.get_unix_time_from_datetime_string(d)
	ok(p.show_time(at.call("2027-07-04T21:05:00")) == 300.0 and p.show_time(at.call("2028-01-01T00:00:01")) == 1.0 and p.show_time(at.call("2027-07-04T20:59:59")) < 0.0 and p.show_time(at.call("2027-03-09T21:05:00")) < 0.0, "public fireworks on 4 July at nine and at the new year's midnight only")
	var other := 0; for d in 365: var t: float = at.call("2027-01-01T21:30:00") + d * 86400.0; if p.backyard(t) > 0.0: other += 1
	ok(other == 3 and p.backyard(at.call("2027-12-31T23:59:59")) > 0.9 and p.backyard(at.call("2028-01-01T03:00:00")) == 0.0, "private rockets on their nights only (%d evenings)" % other)
	var most := 0; var all := 0
	for i in 1091: var b: Array = p.beat(i, 1200.0, 0); all += b.size(); most = maxi(most, b.size())
	ok(most <= 5 and all > 1000 and p.beat(1090, 1200.0, 0).is_empty() and p.beat(7, 1200.0, 0) == p.beat(7, 1200.0, 0), "a display of %d shells, at most %d a beat, the same every time" % [all, most])
	var r := RandomNumberGenerator.new(); r.seed = 3; var worst := 0
	for k in 400:
		var s: Array = p.strokes(r, k % 2 == 0); var ups := 0; var rising := false
		for f in 30: var up: bool = p.glow(s, (f + 1) / 30.0) > p.glow(s, f / 30.0) + 0.1; ups += int(up and not rising); rising = up
		worst = maxi(worst, ups + 1)
	ok(worst <= 3, "lightning: at most three bright moments a second (%d)" % worst)
	ok(absf(p.thunder(3.43)[0] - 10.0) < 0.01 and p.thunder(20.0).is_empty() and p.thunder(1.0)[1] == "thunder_near" and p.thunder(1.0)[2] > p.thunder(9.0)[2], "thunder comes after its flash, at the speed of sound")
	var bow: PackedVector3Array = p.bow_table(); var red := 0; var blue := 0; var second := 160
	for i in range(140, 180): red = i if bow[i].x > bow[red].x else red; blue = i if bow[i].z > bow[blue].z else blue
	for i in range(196, 222): second = i if bow[i].x > bow[second].x or second == 160 else second
	ok(absf(red * 0.25 - 42.0) < 0.6 and absf(blue * 0.25 - 40.8) < 0.8 and red > blue and absf(second * 0.25 - 50.7) < 1.0 and bow[186].y < 0.3 * bow[red].y, "rainbow: red at %.1f, blue at %.1f, second bow at %.1f degrees, dark between" % [red * 0.25, blue * 0.25, second * 0.25])
	var q: Dictionary = p.planets(at.call("2020-12-21T18:00:00") / 86400.0 - 10957.5); ok(rad_to_deg(q.jupiter.dir.angle_to(q.saturn.dir)) < 0.4 and q.venus.mag < -3.7 and q.jupiter.mag < -1.8, "planets: Jupiter beside Saturn on 21 December 2020 (%.2f degrees)" % rad_to_deg(q.jupiter.dir.angle_to(q.saturn.dir)))
	var fly: Array = p.aircraft(at.call("2027-05-05T18:00:00"), true); var land: Array = p.aircraft(at.call("2027-05-05T18:00:00"), false); var small: Array = p.aircraft(at.call("2027-05-05T18:00:01"), true); var smooth := true
	for a: Dictionary in fly: for b: Dictionary in small: if a.id == b.id: smooth = smooth and a.p.distance_to(b.p) < 190.0 and a.d.dot((b.p - a.p).normalized()) > 0.97
	ok(fly.size() in range(2, 12) and land.size() in range(2, 12) and smooth and land.all(func(a: Dictionary) -> bool: return a.p.y < 1400.0 and a.d.x < 0.0), "aircraft: %d leave over the city with the east wind, %d land with the west wind, on smooth ways" % [fly.size(), land.size()])

## The text that names every source travels inside the app; the sentences some licences ask for word by word are in it.
func _credits() -> void:
	var t := FileAccess.get_file_as_string("res://CREDITS.txt")
	for s: String in ["© OpenStreetMap contributors", "Microsoft, Google, Esri Community Maps contributors", "U.S. Geological Survey", "© DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS", "do not incur any liability for any use of the Copernicus WorldDEM-30", "creativecommons.org/licenses/by/4.0", "Open-Meteo.com", "Poly Haven", "OFL-1.1"]:
		ok(t.contains(s), "credits name " + s)

## A tile that cannot be read once must come back; one that never can must neither be asked for in every plan nor hold up a start.
func _stream_broken() -> void:
	var dir := OS.get_cache_dir().path_join("p992-test-broken"); DirAccess.make_dir_recursive_absolute(dir.path_join("test")); var file := dir.path_join("test/a.scn")
	var j := FileAccess.open(dir.path_join("test/world.json"), FileAccess.WRITE); j.store_string(JSON.stringify({"schema": 1, "slug": "test", "tile_size": 256, "tiles": [{"x": 0, "y": 0, "lods": [{"file": "a.scn", "max_distance": 900.0, "bytes": 1000}]}]})); j.close()
	var b := FileAccess.open(file, FileAccess.WRITE); b.store_string("not a scene"); b.close()
	var t := Streamer.new(); root.add_child(t); t.radius = 300.0; t.start(WorldSource.find("test", dir)); var t0 := Time.get_ticks_msec(); t.update(128.0, 128.0, PackedFloat64Array(), true)
	ok(t.loaded.is_empty() and Time.get_ticks_msec() - t0 < 2000 and t._failed.has(Vector2i.ZERO), "a broken tile does not hold up the start")
	for i in 600: t.update(128.0, 128.0, PackedFloat64Array())
	ok(int(t._failed[Vector2i.ZERO][0]) == 1, "a broken tile rests before the next try (%d)" % t._failed[Vector2i.ZERO][0])
	var n3 := Node3D.new(); var p := PackedScene.new(); p.pack(n3); n3.free(); ResourceSaver.save(p, file); t._failed[Vector2i.ZERO][1] = 0; t.update(128.0, 128.0, PackedFloat64Array(), true)
	ok(t.loaded.has(Vector2i.ZERO) and t._failed.is_empty(), "the tile comes back when it can be read again"); t.free()

## The far city: plugged in under res://, its pack and shader load from there, and hiding one tile leaves the others.
func _skyline() -> void:
	ok(ResourceLoader.exists("res://skyline/skyline.gd"), "skyline plugged in (tools/plug_in.sh)")
	if not ResourceLoader.exists("res://skyline/skyline.gd"): return
	var s: Node = load("res://skyline/skyline.gd").new(); root.add_child(s)
	ok(s.setup(null), "skyline pack loads from res://")
	var why: String = s.prove() if s.buildings.size() else "empty"
	ok(why == "", "skyline " + why)
	var t := Vector2i(int(s.buildings[0].tx), int(s.buildings[0].ty)); var w := FarWorld.new(); s._main = w      # level 1 of this tile was built without towers
	s.follow(PackedFloat64Array(), {t: {"lod": 1}}, 1.0); ok(s._hidden(t) < .01, "far level without towers: the skyline stays")
	s.follow(PackedFloat64Array(), {t: {"lod": 0}}, 1.0); ok(s._hidden(t) > .99, "near level: the skyline gives way"); w.free(); s.free()
	var filter := FileAccess.get_file_as_string("res://export_presets.cfg")
	ok("*.bin" in filter and "*.json" in filter and ["skyline/pack.bin", "skyline/meta.json", "skyline/facade.gdshader", "skyline/skyline.gd", "skyline/*"].all(func(n: String) -> bool: return not n in filter.get_slice("exclude_filter", 1).get_slice("\n", 0)), "skyline pack goes into the package")

class FarWorld extends Node:
	class Src: func lods(_t: Vector2i) -> Array: return [{}, {"far_towers": true}]
	var tiles := {"source": Src.new()}

## Lamp light: things as low as a kerbstone keep their shadow, few lamps a pixel, one light with a shadow for the beams. tests/night.gd draws and counts it.
func _night() -> void:
	if not ResourceLoader.exists("res://light/street_lamps.gd"): return
	var L: GDScript = load("res://light/street_lamps.gd"); var flat := 0
	for kind: String in L.KIND:
		var k: Dictionary = L.KIND[kind]; ok(k.reach <= 34.0 and k.reach >= 3.0 * k.height, "reach of a %s lamp %s" % [kind, k.reach])
		for px: int in [512, 1024, 2048]: for q: int in [1, 2, 3, 4]:
			var h: float = k.height; var soft := maxf(1.4 * float(L._FILTER_R[q]), 1.0); var add: float = L.shadow_fit(k.cone, h, px, 1.4, q).x / 100.0 * soft
			var low := h - 1.0 / (1.0 / h + add / 0.025)      # lowest thing over the ground that still darkens it: near / z is compared
			if low > 0.36 or low < 0.01: flat += 1
	ok(flat == 0, "in lamp light everything above 36 cm throws a shadow, at every filter and map size")
	var planes := [Plane(Vector3(0, 0, 1), -1.0), Plane(Vector3(0, 0, -1), 1000.0), Plane(Vector3(-1, 0, 0), 5.0), Plane(Vector3(1, 0, 0), 5.0)]
	ok(L.reaches(planes, Vector3(0, 4, 20), 30.0) and not L.reaches(planes, Vector3(0, 4, 40), 30.0) and L.reaches(planes, Vector3(0, 4, -900), 30.0) and not L.reaches(planes, Vector3(60, 4, -50), 30.0), "a lamp counts only where its light can reach the picture")
	if ResourceLoader.exists("res://light/light_rig.gd"):
		var R: GDScript = load("res://light/light_rig.gd"); var g: Vector3 = R.white_gains(3900.0); var was: Vector3 = Vector3(0.95, 0.93, 0.86) * g; var moon: Vector3 = R.unlit(Vector3(0.95, 0.93, 0.86), g, 0.78); var now: Vector3 = moon * g
		ok(1.0 - now.x / now.z < 0.45 * (1.0 - was.x / was.z) and now.z > now.x and absf(moon.dot(R.LUMA) - Vector3(0.95, 0.93, 0.86).dot(R.LUMA)) < 1e-4, "moonlight on a grey road: a hint of blue, not cobalt, as bright as before %.2f %.2f" % [1.0 - was.x / was.z, 1.0 - now.x / now.z])
	if ResourceLoader.exists("res://light/neon.gd"):
		var N: Node3D = load("res://light/neon.gd").new(); var tile := Node3D.new()
		for lod in 2:
			for i in 2:
				var fx := Node3D.new(); fx.name = "fx_%d_%d" % [lod, i]; tile.add_child(fx); var b := MeshInstance3D.new(); b.name = "b"; b.mesh = BoxMesh.new(); fx.add_child(b); b.set_instance_shader_parameter("flood", Vector4(0.2, 0.1, 0.4, float(i)))
		N.adopt(tile); ok(N._fronts.size() == 2 and is_equal_approx(N._fronts[0][2].b, 1.0) and N._fronts[0][1].z > 0.4, "coloured fronts are found, dark ones left out, the lamp stands before them"); N.free(); tile.free()
	var path := ProjectSettings.globalize_path("res://").path_join("../vehicle/godot/headlamps.gd")
	var H := GDScript.new(); H.source_code = FileAccess.get_file_as_string(path); ok(H.reload() == OK, "headlamps parse")
	ok(H.candela(0.0, -1.5) > 0.9 and H.candela(0.0, 1.0) < 0.02 and H.candela(0.0, -10.0) > 0.03 and H.candela(4.0, 0.0) > H.candela(-4.0, 0.0), "dipped beam: bright under the line, dark above it, lifted to the kerb")
	var b: SpotLight3D = H.spot(2, true); ok(b.shadow_enabled and b.light_projector != null and b.light_cull_mask & 2 == 0, "the beam has the shadow its picture needs and spares the car"); b.free()
	ok(H.patch_energy(1.0, 1.0) < 0.2 * H.patch_energy(1.0, 0.0), "a wet road throws little of the beam back")
	var o: SpotLight3D = H.plain(0.2, true); ok(rad_to_deg(o.rotation.x) + o.spot_angle < 2.5 and o.light_color.b < 0.8, "other cars light the road, not the crowns; old lamps are warm"); o.free()

## Two straight roads over a bridge, one each way, and a car that is somewhere on them.
class BridgeRoads:
	var nl := 2; var lane_len := [400.0, 400.0]; var edge_lane0 := [0, 1]; var edge_lanes := [1, 1]; var lane_conn0 := [0, 0, 0]
	func edges_near(_x: float, _z: float, _r: float) -> PackedInt32Array: return PackedInt32Array([0, 1])
	func pos(l: int, s: float) -> Vector3: return Vector3(3.0, 9.0, s - 200.0) if l == 0 else Vector3(-3.0, 9.0, 200.0 - s)
class BridgeTraffic:
	var on := [1]; var path := [PackedInt32Array([0])]; var ln := [4.5]; var hour := 11.0; var now := 1766145600.0; var at := 60.0; var g: BridgeRoads
	func ego_xy() -> Vector2: var p := g.pos(0, at); return Vector2(p.x, p.z)
	func lane_of(_i: int) -> int: return 0
	func s_of(_i: int) -> float: return at
## A bridge that opens: everybody stops at the line, the leaves rise only over an empty span, all goes down again; the leaves meet when shut and rise in the middle.
func _bascule() -> void:
	var B: GDScript = load("res://director/bascule.gd"); var f := "user://test_bascule.json"; var h := FileAccess.open(f, FileAccess.WRITE)
	h.store_string(JSON.stringify({"t": [{"name": "far", "centre": [9000, 0], "axis": [0, 1], "leaf": 19, "half": 21, "deck": 9, "pivots": [], "stop": 34}, {"name": "x", "centre": [0, 0], "axis": [0, 1], "leaf": 19, "half": 21, "deck": 9, "pivots": [[0, 8, -19], [0, 8, 19]], "stop": 34}]})); h.close()
	var g := BridgeRoads.new(); var q := BridgeTraffic.new(); q.g = g; var r := RandomNumberGenerator.new(); r.seed = 5; var b: Object = B.new(g, r, "t", f)
	ok(b.list.size() == 1 and b.list[0].id == 1 and b.line.size() == 2 and absf(b.line[0][1] - 166.0) < 0.1 and absf(b.line[1][1] - 166.0) < 0.1, "bridge: a stop line on every lane, each way")
	ok(b.list[0].gates.size() == 2 and absf(b.list[0].gates[0][1] + 4.75) < 0.1 and absf(b.list[0].gates[0][2] - 4.75) < 0.1, "bridge: gates as wide as the lanes")
	var way := func(v: float) -> float: return b.wall(PackedInt32Array([0]), PackedFloat64Array([0.0]), 0, q.at, v, 1.0)
	ok(way.call(12.0) > 1e8, "bridge: open to traffic when shut")
	b.chance = 0.0; b.step(0.1, q); ok(b.list[0].state == B.IDLE and b.list[0].roll and not b.list[0].due, "bridge: one throw per approach"); b.start(b.list[0])
	ok(absf(way.call(12.0) - 105.6) < 0.1, "bridge: the line holds the car"); q.at = 160.0; ok(way.call(12.0) > 1e8, "bridge: too near to stop, drives on"); q.at = 175.0; ok(way.call(12.0) > 1e8, "bridge: over the line, drives on")
	q.at = 200.0; for i in 400: b.step(0.1, q)
	ok(b.list[0].state == B.CLEAR and b.shown()[0].open == 0.0 and b.shown()[0].gate == 1.0, "bridge: stays shut while a car is on it"); q.at = 160.0
	var most := 0.0; var jump := 0.0; var was := 0.0; var n := 0; var ship := false
	while b.list[0].state != B.IDLE and n < 4000:
		b.step(0.1, q); n += 1; var o: float = b.shown()[0].open; jump = maxf(jump, absf(o - was)); was = o; most = maxf(most, o)
		if b.boats().size() > 0 and absf(b.list[0].boat) < 21.0: ship = true; jump = jump if o > 71.9 else 99.0
	ok(is_equal_approx(most, B.ANGLE) and jump < 0.6 and was == 0.0, "bridge: rises and sinks smoothly, the boat only under open leaves %s" % jump); ok(ship and n < 1500, "bridge: a boat passes and it ends, %d s" % (n / 10)); ok(way.call(3.0) > 1e8, "bridge: free again")
	var L: Vector3 = BridgeShow.leaf(Vector3(0, 8, -19), Vector2(0, 1), 0, 72.0) * Vector3(0, 8, 0); var R: Vector3 = BridgeShow.leaf(Vector3(0, 8, 19), Vector2(0, 1), 1, 72.0) * Vector3(0, 8, 0)
	ok(L.y > 25.0 and R.y > 25.0 and L.z < -12.0 and R.z > 12.0, "bridge: both leaves rise in the middle and give way")
	b.chance = 1.0; q.at = 0.0; q.hour = 8.0; b.list[0].roll = false; b.step(0.1, q); ok(not b.list[0].due, "bridge: not in the rush hour of a working day")

## The sea works only where water is in the picture: the depth map's count of wet squares, the blocks of the mesh, and no lost wet cell.
func _sea() -> void:
	var im := Image.create(256, 128, false, Image.FORMAT_RGH); im.fill(Color(2.0, 0, 0)); im.set_pixel(37, 90, Color(-1.5, 0, 0)); var s: Ocean992 = Ocean992.new()
	s._clipmap(64, 10, .5); ok(s._blocks.size() == 124, "the sea's rings are cut into blocks"); var area := 0.0; for b: Array in s._blocks: var m: ArrayMesh = b[0].mesh; area += m.surface_get_array_index_len(0) / 6.0 * pow(m.surface_get_arrays(0)[Mesh.ARRAY_TEX_UV2][0].x, 2.0)
	ok(area >= pow(128 * 256.0, 2.0), "no hole between the blocks")
	s._bed_im = im; s.bed_rect = Rect2(-256, -128, 512, 256); ok(s.has_water(Rect2(0, 0, 4, 4)), "before the count everything may be water")
	s._sum = Ocean992.water_sum(im); s._sw = 17; ok(s._sum[-1] == 1 and s.has_water(Rect2(-190, 40, 20, 20)) and not s.has_water(Rect2(-60, -60, 100, 100)), "one wet cell of 2 m is found, dry land rests"); ok(s.has_water(Rect2(250, 0, 20, 4)), "outside the map is sea")
	ok(not Ocean992.PLACES.miami.solver and FileAccess.get_file_as_string("res://ocean/ocean_bay.gdshader").count("#define SOLVER") == 0, "Miami's water throws no pixel away"); s.free()
	var gpu := FileAccess.get_file_as_string("res://ocean/ocean_gpu.gd"); for f: String in ["_flow", "_run", "_uset", "_copy"]: ok(not "RenderingServer." in gpu.get_slice("func %s(" % f, 1).get_slice("\nfunc ", 0), "no question to the RenderingServer inside a compute list (%s)" % f)
	var q := Ocean992.hull_of(Transform3D(Basis(Vector3.UP, 1.0), Vector3(30, 0, -40)), [15.0, 9.0, 2.6], Vector3(1000, 0, 500)); ok(is_equal_approx(q.x, 1030.0) and is_equal_approx(q.z, 460.0) and is_equal_approx(q.yaw, 1.0) and q.speed == 15.0, "a boat of the events leaves its wake where it is")
	var inc := FileAccess.get_file_as_string("res://ocean/ocean.gdshaderinc"); ok("ring(1.037)" in inc and not "now * .004" in inc and fmod(Ocean992.LOOP, 72.0) == 0.0, "the sea's clock starts again without a jump")

## The known buildings of Miami: placed beside the drive, never on it; models that are packed keep to their sizes and levels; only one of model and far skyline shows.
func _landmarks() -> void:
	var up := ProjectSettings.globalize_path("res://").path_join("..")
	var d: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(up.path_join("venue/miami/place.json"))); var line: Array = JSON.parse_string(FileAccess.get_file_as_string(up.path_join("director/paths/miami.json"))).line
	ok(d.landmarks.size() == 6 and "ODbL" in d.credit, "six landmarks and their credit")
	var L := GDScript.new(); L.source_code = FileAccess.get_file_as_string(up.path_join("venue/godot/landmarks.gd")); ok(L.reload() == OK, "landmark loader compiles")
	ok(L.shown({}, -2831.0, -830.0, 256.0, false) and not L.shown({}, -2831.0, -830.0, 256.0, true) and L.shown({Vector2i(-12, -4): {}}, -2831.0, -830.0, 256.0, true), "a model gives way to the far skyline until its tile is there")
	for l: Dictionary in d.landmarks:
		var f := "res://venue/assets/landmarks/%s.scn" % l.kind; if not ResourceLoader.exists(f): continue
		var n: Node3D = (load(f) as PackedScene).instantiate(); var t := Transform3D(Basis(Vector3.UP, l.yaw), Vector3(l.at[0], l.y, l.at[1])); var last := 1 << 30; var near := INF
		for i: MeshInstance3D in n.get_children():
			var tri := 0; for s in i.mesh.get_surface_count(): tri += i.mesh.surface_get_array_index_len(s) / 3
			ok(i.mesh.get_surface_count() == 1 and tri < last, "%s %s: one draw call, fewer triangles than the level before (%d)" % [l.kind, i.name, tri]); last = tri
		ok(last < 9000, "%s: last level is light" % l.kind)
		for v: Vector3 in (n.get_child(1) as MeshInstance3D).mesh.get_faces():
			var w := t * v; if w.y > 6.5: continue
			for k in range(1700, 2000): near = minf(near, Vector2(line[k][0] - w.x, line[k][2] - w.z).length())
		ok(near > 7.0, "%s stands clear of the drive (%.1f m)" % [l.kind, near]); n.free()

## Light of the signs: a picture made here is found, copied to the right place, follows the car, goes out by day, and the wave runs once. The shader text is the same in every track.
func _neon() -> void:
	var top := ProjectSettings.globalize_path("res://").path_join("../facades/godot/neon"); var code := GDScript.new(); code.source_code = FileAccess.get_file_as_string(top.path_join("neon_city.gd"))
	ok(code.reload() == OK, "neon city compiles")
	var text := FileAccess.get_file_as_string(top.path_join("neon_light.gdshaderinc"))
	for f: String in ["streets/godot/streets", "vehicle/godot/shaders", "cast/godot/shaders"]: ok(text != "" and text == FileAccess.get_file_as_string(top.path_join("../../..").path_join(f).path_join("neon_light.gdshaderinc")), "neon light is the same in " + f)
	var d := OS.get_user_data_dir().path_join("neon_test/facades/neon"); DirAccess.make_dir_recursive_absolute(d)
	var im := Image.create_empty(512, 256, false, Image.FORMAT_RGB8); im.set_pixel(200, 100, Color(1, 0, 0)); im.set_pixel(456, 100, Color(0, 1, 0)); im.save_png(d.path_join("-1_2.png"))
	var j := FileAccess.open(d.path_join("neon.json"), FileAccess.WRITE); j.store_string('{"schema":"p992.neon/1","tile":256,"top":8.0,"tiles":[[-1,2]]}'); j.close()
	var n: Node = code.new(); root.add_child(n); ok(n.open("user://nothing_here") == 0, "no signs, no light"); ok(n.open(OS.get_user_data_dir().path_join("neon_test")) == 1, "one picture found")
	var o := PackedFloat64Array([-256.0, 0.0, 512.0]); n.follow(Vector3(200, 2, 100), Vector3.FORWARD, o, 0.0, 0.03); ok(n._at == Vector2.INF, "by day nothing is copied")
	n.follow(Vector3(200, 2, 100), Vector3.FORWARD, o, 1.0, 0.03); var p := Vector2i(Vector2(-56, 612) - n._at)      # the red pixel lies at x -56, z 612 on the map
	ok(n._pic.get_pixel(p.x, p.y).r > 0.9 and n._pic.get_pixel(p.x + 256, p.y).g > 0.9, "colour and direction at the right place")
	var before: Vector2 = n._at; n.follow(Vector3(203, 2, 100), Vector3.FORWARD, o, 1.0, 0.03); ok(n._at == before, "standing still copies nothing"); n.follow(Vector3(200, 2, 20), Vector3.FORWARD, o, 1.0, 0.03); ok(n._at != before, "driving on moves the picture")
	ok(not n.wave(Vector2(9000, 9000)) and n.wave(Vector2(-56, 612)), "the wave runs only where there are signs")
	for i in 400: n.follow(Vector3(200, 2, 20), Vector3.FORWARD, o, 1.0, 0.03)
	ok(n._wave == 0.0, "the wave ends"); n.close(); n.free()

func _scripts() -> void:
	for d: String in ["res://", "res://core", "res://standin", "res://director", "res://vehicle", "res://ocean"]:
		if DirAccess.dir_exists_absolute(d):
			for f in DirAccess.get_files_at(d):
				if f.ends_with(".gd"): ok((load(d.path_join(f)) as GDScript).can_instantiate(), "script parses: " + f)

## The Porsche hears of rain, wet, snow and blown sand; sand only on dry streets.
func _car_weather() -> void:
	var M: GDScript = load("res://main.gd"); var e := {}
	M.weather_on(e, {"wetness": 1.0, "rain": 0.7, "gust": 18.0}); ok(e.wetness == 1.0 and e.rain == 0.7 and e.snow == 0.0 and e.loose == 0.0, "car in rain %s" % e)
	M.weather_on(e, {"gust": 18.0}); ok(e.rain == 0.0 and e.loose > 0.1, "sand in a dry gale %s" % e)
	M.weather_on(e, {}); ok(e.wetness == 0.0 and e.loose == 0.0, "car in calm dry air %s" % e)

func _power() -> void:
	var M := PowerPolicy.Mode
	ok(PowerPolicy.decide({}).mode == M.RUN, "nothing known runs")
	ok(PowerPolicy.decide({"visible": false, "on_battery": true}).mode == M.PAUSED, "covered pauses")
	ok(PowerPolicy.decide({"on_battery": true}).mode == M.REDUCED, "battery reduces")
	ok(PowerPolicy.decide({"on_battery": true, "pause_on_battery": true}).mode == M.PAUSED, "battery pauses on request")
	ok(PowerPolicy.decide({"thermal": 1}).mode == M.RUN and PowerPolicy.decide({"thermal": 2}).mode == M.REDUCED and PowerPolicy.decide({"thermal": 3}).mode == M.PAUSED, "heat steps")
	for k: String in ["asleep", "locked", "user_paused"]: ok(PowerPolicy.decide({k: true}).mode == M.PAUSED, k)

## A machine whose frame costs `cost` ms at scale 1 on preset 1; each preset is 1.5 times the one below.
func _run_governor(cost: float, seconds: float) -> Dictionary:
	var g := Governor.new(); var scale := 0.67; var t := 0.0; var over := 0.0
	while t < seconds:
		var work := cost * scale * scale * pow(1.5, g.tier - 1) + 3.0; var dt := maxf(work, 33.3) / 1000.0; t += dt
		if t > seconds * 0.5 and work > 33.3: over += dt
		var r := g.observe(work, dt, scale, Presets.FLOOR, 1.0)
		if r.has("scale"): scale = r.scale
	return {"tier": g.tier, "scale": scale, "over": over / (seconds * 0.5), "changes": g.changes, "work": cost * scale * scale * pow(1.5, g.tier - 1) + 3.0}
func _governor() -> void:
	var slow := _run_governor(85.0, 600.0); ok(slow.work < 33.3 and slow.over < 0.02 and slow.tier == 0, "slow machine sheds detail and settles under target %s" % slow)
	var weak := _run_governor(200.0, 600.0); ok(weak.tier == 0 and absf(weak.scale - Presets.FLOOR) < 0.01, "far too slow: detail gone, but never below the pixel floor %s" % weak)
	var fast := _run_governor(12.0, 600.0); ok(fast.tier == 2 and fast.scale > 0.99, "fast machine reaches native size and stops where the next preset would not fit %s" % fast)
	var faster := _run_governor(5.0, 900.0); ok(faster.tier == 3 and faster.scale > 0.97, "very fast machine reaches native size %s" % faster)
	for c: float in [30.0, 45.0, 60.0, 75.0, 85.0]:
		var r := _run_governor(c, 1800.0); ok(r.over < 0.05 and r.changes < 60, "cost %s stays calm %s" % [c, r])

class FakeLamps extends Node3D:
	var _pool: Array[SpotLight3D] = []; var _tick := 0
## Speed cuts: each has its own profile switch, every preset names known ones only, and the cheap finish takes the values the light rig sets.
func _speed() -> void:
	var plan: GDScript = load("res://core/speed_plan.gd"); var prof: GDScript = load("res://core/profile.gd"); var all: Array = plan.CUTS; var by: Dictionary = prof.SPEED; var node: Node = plan.new()
	ok(all.all(func(k: String) -> bool: return k in by.values() and k in node) and by.size() == all.size() and by.keys().all(func(k: String) -> bool: return prof.LABEL.has(k)), "every speed cut has its own switch")
	ok(Presets.ORDER.all(func(p: String) -> bool: return plan.ON.has(p) and plan.ON[p].all(func(k: String) -> bool: return k in all)), "speed cuts of every preset are known")
	node.choose("balanced"); ok(node.no_dof and node.light_finish and not node._new("x", false) == false and not node._new("x", false), "a preset sets its cuts, and a setting is written once"); node.free()
	node = plan.new(); var fake := FakeLamps.new(); for i in 28: fake._pool.append(SpotLight3D.new())
	var first: Object = fake._pool[0]; node._lamps(fake, true); var few: int = fake._pool.size(); node._lamps(fake, false); ok(few == plan.LAMPS and fake._pool.size() == 28 and fake._pool[0] == first, "20 lamps and back to 28, the nearest untouched")
	for l: Node in fake._pool: l.free()
	fake.free(); node.free()
	var full := FileAccess.get_file_as_string("res://light/finish.gdshader"); var lens := FileAccess.get_file_as_string("res://light/shaders/lens.glsl")
	ok(["vignette", "grain", "seed"].all(func(u: String) -> bool: return full.contains("uniform float " + u)) and full.contains("0.55 * pow(dot(q, q), 1.5)") and lens.contains("0.55 * pow(dot(q, q), 1.5)"), "the lens makes the same vignette as the finish pass")
	var g := OceanGpu992.new(); g.waiting = 3; for i in 500: g._readback({"t": 0.0, "shore": true, "corner": Vector2.ZERO})
	ok(g.asked_n == 0 and g.held_n == 500 and g.waiting == 3, "the sea asks for no new heights before the last have come")
	ok(FileAccess.get_file_as_string("res://ocean/ocean_gpu.gd").count("texture_get_data_async(") == 1, "one guarded place reads the sea back")

## Camera: the Porsche's tail (as measured in the Mac pictures: 1.62 m wide, 2.2 m behind its middle) takes about a third of the picture. Motion record: mended only after a free that came late.
class FakeMain extends Node3D:
	var car: Node3D
	var _traffic := {}
class FakeBend extends Node3D:
	var origin := PackedFloat64Array([0.0, 0.0, 0.0]); var car := Node3D.new()
	func _init() -> void: add_child(car)
func _motion() -> void:
	var c := ChaseCamera.new(); var share := 1.62 / (2.0 * (c.distance - 2.2) * tan(deg_to_rad(c.fov) * 0.5)); ok(share > 0.29 and share < 0.35 and c.height < 1.9 and c.side == 0.0, "low, straight behind, the tail a third of the picture (%.2f)" % share)
	var ends := []; for hz: float in [10.0, 60.0]:        # a van at the left kerb: the eye glides in once, without a jump or overshoot, back later, and alike at every frame rate
		var e := ChaseCamera.new(); e.side = -1.7; e.cut(); e.room(e.side, 0.0); e._fresh = false; var before := e._at; var fast := 0.0; var over := -9.0
		for k in int(9.0 * hz): e.room(-1.1 if k < int(3.0 * hz) else e.side, 1.0 / hz); fast = maxf(fast, absf(e._at - before) * hz); over = maxf(over, e._at); before = e._at; if k == int(3.0 * hz) - 1: ends.append(e._at)
		ends.append(e._at); ok(fast < 0.7 and over <= -1.09, "camera glides, at most %.2f m/s" % fast); e.free()
	ok(absf(ends[0] + 1.1) < 0.02 and absf(ends[0] - ends[2]) < 0.005 and absf(ends[1] - ends[3]) < 0.03 and ends[1] < -1.55, "camera makes room and returns %s" % str(ends))
	var at: Array[Vector3] = []; for i in 40: c.follow(Transform3D(Basis(), Vector3(0, 0, -i)), 30.0, 0.0, 1.0 / 30.0); at.append(c.position + Vector3(0, 0, i))
	ok(at.all(func(q: Vector3) -> bool: return q.distance_to(at[0]) < 0.001), "the camera does not shake at speed"); c.free()
	var bend := FakeBend.new(); var widest := []      # a bend to the right of 12 m radius: the eye stays in the lane the car came along; posts stand from 2.2 m on
	for on: bool in [true, false]:
		var e := ChaseCamera.new(); e.side = -1.7; e.make_room = false; var line: Array[Vector2] = []; var wide := 0.0; var jerk := 0.0; var last := Vector3.INF; e.cut()
		for i in 320:
			var s := i * 0.2; var a := clampf((s - 24.0) / 12.0, 0.0, PI * 0.5); var p := Vector3(12.0 - 12.0 * cos(a), 0.0, -minf(s, 24.0) - 12.0 * sin(a)) if s < 24.0 + 6.0 * PI else Vector3(12.0 + s - 24.0 - 6.0 * PI, 0.0, -36.0)
			bend.car.transform = Transform3D(Basis(Vector3.UP, -a), p); if on: e.look_round(bend, 1.0 / 30.0)
			e.follow(bend.car.transform, 6.0, 0.0, 1.0 / 30.0); line.append(Vector2(p.x, p.z)); if i < 60: continue
			var q := Vector2(e.position.x, e.position.z); var n := 1; for k in range(1, line.size()): if line[k].distance_to(q) < line[n].distance_to(q): n = k
			var d := (line[n] - line[n - 1]).normalized(); wide = maxf(wide, -(q - line[n]).dot(Vector2(-d.y, d.x)))
			if last != Vector3.INF: jerk = maxf(jerk, (e.position - p - last).length() * 30.0)
			last = e.position - p
		widest.append(wide); ok(jerk < 5.0, "the eye goes round a bend without a jump, %.1f m/s against the car" % jerk); e.free()
	ok(widest[0] < 1.8 and widest[1] > 2.0, "in a bend the eye keeps to the lane: %.2f m aside, %.2f without" % widest); bend.free()
	var near := ChaseCamera.new(); near.cut(); near.approach(near.distance, 0.0); near._fresh = false; near._reach = near.distance; var rate := 0.0; var low := 9.0
	for i in 420: var r0 := near._reach; near.approach(5.6 if i < 120 else 9.0, 1.0 / 30.0); rate = maxf(rate, absf(near._reach - r0) * 30.0); low = minf(low, near._reach)
	ok(rate < 2.0 and low > 5.59 and low < 5.62 and absf(near._reach - near.distance) < 0.05, "a lorry close behind: the eye comes up to %.2f m, at most %.1f m/s, and goes back" % [low, rate]); near.free()
	if ResourceLoader.exists("res://cast/events.gd"):      # our way jumps a lane to the left when the Porsche begins to change: a visitor beside us stays where it is on the road
		var ev: Node = load("res://cast/events.gd").new(); ev.ctx = {"speed": 15.0, "x": 0.0, "y": 0.0, "z": 0.0, "fwd": Vector2(0, -1)}; var car := {"s": -9.0}; var off := 3.3; var hop := 0.0; var air := 9.0; var plain := 0.0; var at_x := 3.3
		for i in 90:                                       # it comes up from behind, our own car takes 4.6 s to get over
			var z := -i * 1.5; var lane := -3.3 if i > 12 else 0.0; var x_us := -3.3 * smoothstep(12.0, 58.0, i); ev.ctx.z = z; ev.ctx.x = x_us; car.s = -9.0 + i * 0.3
			ev._ahead = []; for k in 30: ev._ahead.append(Vector3(lane, 0, z - k * 4.0))
			if ev._trail.is_empty() or ev._trail[-1].distance_to(Vector3(x_us, 0, z)) > 2.0: ev._trail.append(Vector3(x_us, 0, z))
			off += ev._slip(car, 0.1); var x: float = ev.way(car.s, off)[0].x; if i > 8: hop = maxf(hop, absf(x - at_x)); plain = maxf(plain, absf(ev.way(car.s, 3.3)[0].x - 3.3))
			at_x = x; if i > 8: air = minf(air, x - x_us)
		ok(hop < 0.35 and air > 3.1 and plain > 2.5, "a visitor in the next lane stays there: moves %.2f m sideways in one picture and never comes nearer than %.2f m, before it moved %.2f" % [hop, air, plain]); ev.free()
	# What is drawn ends every tick exactly where the traffic has the vehicle, also when it was held at a line.
	var sim: Object = load("res://director/traffic_sim.gd").new(load("res://director/road_graph.gd").new(), RandomNumberGenerator.new(), RandomNumberGenerator.new())
	sim.odo0[1] = 50.0; sim.v0[1] = 6.0; sim.v[1] = 0.0; sim.odo[1] = 50.0; ok(absf(sim.shown(1, 1.0) - 50.0) < 1e-6 and sim.shown(1, 0.5) < 50.08, "held back at a touch: drawn there, not %.2f m further" % 0.3)
	sim.odo[1] = 50.62; sim.v[1] = 6.4; ok(absf(sim.shown(1, 1.0) - 50.62) < 1e-6 and sim.shown(1, 0.0) == 50.0, "an ordinary tick is drawn as before")
	var file := "res://main.tscn"; Loads.ask(file); Loads.ask(file); ok(Loads._open.size() == 1 and Loads.take(file) != null and Loads._open.is_empty() and ResourceLoader.load_threaded_get_status(file) == ResourceLoader.THREAD_LOAD_INVALID_RESOURCE, "a file asked for twice is handed back whole")
	var m := FakeMain.new(); m.car = Node3D.new(); var body := MeshInstance3D.new(); body.mesh = BoxMesh.new(); m.car.add_child(body); m.add_child(m.car); var other := Node3D.new(); m.add_child(other); m._traffic = {1: other}; root.add_child(m)
	var st: Node = load("res://core/steady_motion.gd").new(); st.main = m; st._process(0.1); m.car.position.z = -1.0; st._process(0.1)
	st._mend(); ok(st.mended == 0, "nothing freed, nothing mended")
	st._freed = true; st._mend(); st._mend(); ok(st.mended == 1 and st._parts_was.size() == 1, "a late free is mended once"); st.free(); m.free()

func _places() -> void:
	ok(Places.scheduled(0.0, []) == "nocturne" and Places.scheduled(6 * 8640.0, []) == "miami" and Places.scheduled(86399.0, []) == "tokyo", "clock order")
	ok(Places.scheduled(0.0, ["miami"]) == "miami" and Places.scheduled(8 * 8640.0, ["miami", "norway"]) == "norway", "places without data are skipped")

func _spread() -> void:
	var a := PackedFloat64Array(); for i in 100: a.append(100.0 - i)
	var s: Dictionary = load("res://core/capture.gd")._spread(a); ok(s.p50 == 50.0 and s.p99 == 99.0 and s.max == 100.0 and s.mean == 50.5, "percentiles %s" % s)

## A drive of three straight roads east, 100 m each, with 20 m turns between; one road off the drive.
class FakeRoads:
	var nl := 4; var edge_lane0 := [0, 1, 2, 3]; var edge_lanes := [1, 1, 1, 1]; var lane_len := [100.0, 100.0, 100.0, 100.0, 20.0, 20.0, 20.0]
	func pos(l: int, s: float) -> Vector3: return Vector3(l * 120.0 + s, 5.0, 0.0) if l < 3 else Vector3(s, 5.0, 900.0)
func _set_path() -> void:
	var p := SetPath.new(); p.graph = FakeRoads.new(); p.edges = PackedInt32Array([0, 1, 2]); p.turns = [0, 1, 2]
	p.streets = [{"first": 0, "from_m": 0.0, "to_m": 240.0, "street": "A"}, {"first": 2, "from_m": 240.0, "to_m": 360.0, "street": "B"}]; p._measure()
	ok(is_equal_approx(p.length, 360.0), "drive length with its turns %s" % p.length)
	var k := p.at_km(0.17); ok(k.i == 1 and is_equal_approx(k.s, 50.0) and is_equal_approx(k.x, 170.0), "km along the drive %s" % k)
	var t := p.at_km(0.111); ok(is_equal_approx(t.x, 126.0) or is_equal_approx(t.x, 94.0), "km inside a turn: nearest road %s" % t)
	ok(p.at_km(0.4).is_empty() and p.at_km(-0.1).is_empty(), "km beyond the drive is refused")
	var n := p.nearest(170.0, 150.0); ok(n.i == 1 and absf(n.x - 170.0) < 2.1 and absf(n.off - 150.0) < 0.1, "nearest point of the drive %s" % n)
	ok(p.nearest(170.0, 201.0).is_empty() and p.nearest(50.0, 900.0).is_empty(), "farther than 200 m is refused, also beside another road")
	ok(p.street(0.2) == "A" and p.street(0.3) == "B", "street names")
	var tile := Node3D.new(); root.add_child(tile)
	for y: float in [0.0, 12.0]: var m := MeshInstance3D.new(); m.name = "ground" if y == 0.0 else "bridges"; var a := ArrayMesh.new(); var q := PlaneMesh.new(); q.size = Vector2(40, 40); a.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, q.get_mesh_arrays()); m.mesh = a; m.position.y = y; tile.add_child(m)
	ok(absf(SetPath.gap(tile, Vector3(1, 12.1, 1)) - 0.1) < 0.01 and absf(SetPath.gap(tile, Vector3(1, 0.0, 1))) < 0.01, "height over the road under or over a bridge")
	ok(absf(SetPath.gap(tile, Vector3(1, 20.0, 1)) - 8.0) < 0.01 and is_nan(SetPath.gap(tile, Vector3(99, 0, 0))), "car 8 m above the road, and no road at all"); tile.free()

func _profile() -> void:
	var P: GDScript = load("res://core/profile.gd"); var o := Options.new(PackedStringArray(["--profile", "--spots=brickell,causeway"])); P.prepare(o)
	ok(o.text("km") == "5.5" and o.text("preset") == "balanced" and o.text("seed") == "992" and o.text("time").ends_with("T10:00") and P.chosen(o).size() == 2, "profile options")
	ok(P.chosen(Options.new(PackedStringArray(["--profile"]))).size() == 6, "six spots")
	ok(P.median(PackedFloat64Array([3.0, 1.0, 2.0])) == 2.0 and P.median(PackedFloat64Array([4.0, 1.0, 2.0, 3.0])) == 2.5 and P.median(PackedFloat64Array()) == 0.0, "median")
	var w := PackedFloat64Array(); for i in 18: w.append(50.0 + (12.0 if i % 6 == 0 else 0.0) + (300.0 if i == 8 else 0.0))
	ok(is_equal_approx(P.steady(w), 52.0), "every sixth frame counts, one hitch does not %s" % P.steady(w))
	ok(P.frames_for(280.0, 150, 0.055, 8) == 18 and P.frames_for(1.0, 40, 0.055, 8) == 6 and P.frames_for(900.0, 10, 0.02, 8) == 30, "frames fit in the time left")
	var none := {"triangles": 0, "draws": 0, "objects": 0}; var r := {"id": "ssao", "visible": none, "shadow": none, "saved_gpu_ms": 0.02, "noise_gpu_ms": 0.1, "saved_frame_ms": 0.05, "noise_frame_ms": 0.3, "picture_change": 2}
	ok(P.judge(true, r) == "no effect" and P.judge(false, r).begins_with("no effect"), "nothing changed: no effect, never 0 ms")
	r.picture_change = 40; ok(P.judge(true, r) == "acts, time below the noise", "the picture proves an effect"); r.saved_gpu_ms = 1.5; ok(P.judge(true, r) == "measured", "time beyond the noise")
	r.id = "lod"; ok(P.judge(true, r) == "no effect", "a detail switch that draws the same triangles has no effect, whatever the clock says"); r.shadow = {"triangles": 900, "draws": 0, "objects": 0}; ok(P.judge(true, r) == "measured", "fewer triangles in the shadows")
	r.id = "mirror"; r.shadow = none; r.picture_change = 0; ok(P.judge(true, r) == "measured, same picture", "work outside the picture")
	var p0 := PackedByteArray(); p0.resize(40 * 26 * 3); p0.fill(100); var p1 := p0.duplicate(); p1[0] = 110; var p2 := p0.duplicate(); for i in range(1500, 1560): p2[i] = 130
	var nm: PackedByteArray = P.noise_map([p0, p1]); ok(nm[0] == 10 and nm[1] == 10 and nm[41] == 10 and nm[2] == 0, "noise with its neighbours"); ok(P.differing(p1, p0, nm) == 0 and P.differing(p2, p0, nm) == 20, "changed fields")
	var node := Node3D.new(); var h: Node = P.new(); var e: Array = h._sets([node], "visible", false); ok(e.size() == 1 and h._sets([node], "visible", true).is_empty(), "already so: not present")
	h._apply(e, 2); var hidden := not node.visible; node.visible = true; var lost: int = h._apply(e, 0); h._apply(e, 2); h._apply(e, 3); ok(hidden and lost == 1 and node.visible, "switch, notice when the app sets it back, restore")
	ok(P.LABEL.keys().all(func(k: String) -> bool: return FileAccess.get_file_as_string("res://core/profile.gd").contains("\"%s\":" % k)), "every switch is written"); h._still.free(); h.free(); node.free()
	var im := ImageTexture.create_from_image(Image.create(64, 32, false, Image.FORMAT_RGBA8)); ok(P.texture_bytes(im) == 8192, "texture bytes")
	var keep: Node = P.new(); var tex := ImageTexture.create_from_image(Image.create(8, 8, false, Image.FORMAT_RGBA8)); var gi := MeshInstance3D.new(); var mt := StandardMaterial3D.new(); mt.albedo_texture = tex; gi.material_override = mt
	keep._count(gi, {}); var held: bool = not keep._tex_of.is_empty(); keep._tex_of.clear(); keep._still.free(); keep.free(); gi.free(); ok(held and FileAccess.get_file_as_string("res://core/profile.gd").count("_tex_of.clear()") == 1, "the memory count lets go of the textures it has counted")
	var probes: Object = load("res://light/street_probes.gd").new(); var room: int = ProjectSettings.get_setting("rendering/reflections/reflection_atlas/reflection_count"); ok(room >= probes.ahead + probes.behind + 5 and room <= 20, "room for every reflection probe, and not for 64 (%d)" % room); probes.free()
	var home := OS.get_environment("HOME"); ok(home.length() < 4 or not P.scrub("at %s/x" % home).contains(home), "no home path in the output")

## The plan for shadows (core/shadow_plan.gd, core/lamp_shadows.gd).
func _shadows() -> void:
	var L: GDScript = load("res://core/lamp_shadows.gd"); var S: GDScript = load("res://core/shadow_plan.gd"); var held := {}; var most := 0; var jump := 0.0; var swaps := 0; var last := ""
	for i in 600:                                      # ten lamps 30 m apart, driven past at 14 m/s, 30 pictures a second
		var far := {}
		for k in 10: far[k] = absf(k * 30.0 - i * 14.0 / 30.0)
		var next: Dictionary = L.choose(held, far, 2, 1.0 / 30.0 / 0.5); most = maxi(most, next.size())
		if i > 0: for k: int in range(10): jump = maxf(jump, absf(next.get(k, 0.0) - held.get(k, 0.0)))
		held = next; var now := str(held.keys()); swaps += int(now != last); last = now
	ok(most == 2 and jump < 0.07 and swaps > 8 and swaps < 30, "lamp shadows: at most two, no jump when the nearest changes (%d lamps, %.3f a picture, %d changes)" % [most, jump, swaps])
	ok(L.choose({}, {"a": 5.0, "b": 9.0, "c": 7.0}, 2, 0.1) == {"a": 1.0, "c": 1.0}, "lamp shadows: the first ones are there at once")
	ok(L.choose({"a": 1.0}, {"a": 10.0, "b": 9.0}, 1, 0.1) == {"a": 1.0} and L.choose({"a": 1.0}, {"a": 10.0, "b": 5.0}, 1, 0.1) == {"a": 0.9}, "lamp shadows: a lamp keeps its shadow until another is clearly nearer")
	ok(L.choose({"a": 1.0}, {"b": 5.0}, 1, 0.1).keys() == ["b"], "lamp shadows: a lamp out of reach gives its place away")
	var box: Array = [Plane(Vector3.BACK, 0.0), Plane(Vector3.FORWARD, 100.0), Plane(Vector3.LEFT, 5.0), Plane(Vector3.UP, 5.0), Plane(Vector3.RIGHT, 5.0), Plane(Vector3.DOWN, 5.0)]      # looks to -Z, 10 m wide
	ok(S.in_view(box, Vector3(0, 0, -9), Vector3(0, 2, -9), 1.0) and not S.in_view(box, Vector3(0, 0, 9), Vector3(0, 2, 9), 1.0) and S.in_view(box, Vector3(0, 0, 9), Vector3(0, 0, -3), 1.0) and not S.in_view(box, Vector3(9, 0, -9), Vector3(9, 0, -20), 1.0), "a shadow counts when it can reach the picture")
	var q := PackedFloat32Array(); q.resize(16); for i in 16: q[i] = 1.0
	var into := PackedFloat32Array(); S._put(into, q, 0, 0.5); S._put(into, q, 0, 0.0); ok(into.size() == 16 and into[0] == 0.5 and into[3] == 1.0 and into[7] == 1.0 and into[10] == 0.5 and into[15] == 1.0, "a person at the edge of the reach: smaller, same place")
	var tile := Node3D.new(); var fx := Node3D.new(); fx.name = "fx_12"; tile.add_child(fx); var groups := []
	for r: Array in [["ground", tile, 200.0], ["houses", tile, 200.0], ["houses_7_body", tile, 60.0], ["bridges", tile, 200.0], ["f_hydrant_1_1_0", tile, 0.7], ["f_lamp_acorn_1_1_0", tile, 0.7], ["f_sign_us_stop_1_1_0", tile, 3.0], ["b", fx, 40.0], ["near", fx, 40.0]]:
		var n := MeshInstance3D.new(); n.name = r[0]; (r[1] as Node).add_child(n); groups.append(S.group(n, r[2]))
	ok(groups == [S.SUN_ONLY, S.CITY, S.CITY, 0, S.SUN_ONLY, 0, 0, S.CITY, S.SUN_ONLY], "who throws no shadow in lamp light %s" % [groups]); tile.free()
	var moon: float = S.in_picture(0.17, 1000.0 / (1.2 * pow(2.0, 3.0))); var sun: float = S.in_picture(80000.0, 1000.0 / (1.2 * pow(2.0, 15.0))); ok(moon < 0.008 and sun > 0.3, "a full moon over a lit street is too weak for a shadow, the sun is not (%.4f, %.2f)" % [moon, sun])
	for k: String in Presets.ORDER: ok(S.TABLE.has(k) and S.TABLE[k].lamps + 1 <= 4, "at most four lamps with a shadow: " + k)

func _drive(source: Object, frames: int, what: String) -> Streamer:
	var t := Streamer.new(); root.add_child(t); t.radius = 900.0; t.budget_mb = 60.0; t.start(source)
	var z := 0.0; var worst := 0; var most := 0.0; var director: Node = load("res://standin/director.gd").new(); director.setup({"seed": 0})
	t.update(director.ego().x, 0.0, director.route_ahead(1200.0, 96.0), true)
	for i in frames:
		director.step(1.0 / 30.0, {}); var e: Dictionary = director.ego(); z = e.z
		t.update(e.x, z, director.route_ahead(1200.0, 96.0)); worst = maxi(worst, t.late); most = maxf(most, t.used_mb); OS.delay_usec(300)
	ok(worst == 0, "%s: no tile near the car is ever missing (%d)" % [what, worst]); ok(most <= 62.0, "%s: budget kept (%.1f MB)" % [what, most])
	var behind := t.loaded.keys().filter(func(k: Vector2i) -> bool: return (k.y * t.tile_size) - z > 1300.0).size(); ok(behind == 0, "%s: tiles behind are freed" % what)
	director.free(); return t
## Loads without content: every tile the same size, ready `wait_ms` after it was asked for (one at a time), or never.
class SlowSource:
	var tile_size := 256.0; var mb := 10.0; var wait_ms := 0; var never := false; var _next := 0; var _ready := {}; var live := []; var last: WeakRef
	func wanted(x: float, z: float, r: float) -> Array[Vector2i]:
		var out: Array[Vector2i] = []
		for j in range(floori((z - r) / 256.0), floori((z + r) / 256.0) + 1): for i in range(floori((x - r) / 256.0), floori((x + r) / 256.0) + 1): out.append(Vector2i(i, j))
		return out
	func lods(_t: Vector2i) -> Array: return [{"max_distance": 9000.0, "bytes": mb * 1048576.0}]
	func forget(t: Vector2i, _l: int) -> void: _ready.erase(t)      # as WorldSource
	func begin(t: Vector2i, _l: int) -> bool: _next = maxi(_next, Time.get_ticks_msec()) + wait_ms; _ready[t] = _next; return true
	func poll(t: Vector2i, _l: int) -> int: return int(not never and Time.get_ticks_msec() >= _ready[t])
	func take(_t: Vector2i, _l: int) -> Node3D:
		var n := Node3D.new(); var g := MeshInstance3D.new(); var q := QuadMesh.new(); var m := ShaderMaterial.new(); m.shader = Shader.new(); m.shader.code = "shader_type spatial;"; q.material = m; g.mesh = q; n.add_child(g); last = weakref(m.shader); live.append(weakref(n)); return n
func _stream_limits() -> void:
	var here := PackedFloat64Array(); var S := func(mb: float, budget: float, wait: int) -> Streamer:
		var q := SlowSource.new(); q.mb = mb; q.wait_ms = wait; var s := Streamer.new(); root.add_child(s); s.radius = 700.0; s.budget_mb = budget; s.patience_s = 0.3; s.start(q); return s
	var t: Streamer = S.call(10.0, 145.0, 0); var t0 := Time.get_ticks_msec(); t.update(128.0, 128.0, here, true); var ms := Time.get_ticks_msec() - t0
	ok(t.loaded.size() == 14 and t._missing(128.0, 128.0, here) == 0 and ms < 280, "loading at once ends when the budget is full (%d tiles, %d ms)" % [t.loaded.size(), ms])
	var a := t.added; for i in 200: t.update(128.0, 128.0, here)
	ok(t.added == a and t.used_mb <= t.budget_mb, "a full budget: nothing is loaded and thrown away in turn (%d more)" % (t.added - a)); t.free()
	t = S.call(10.0, 145.0, 0); t.max_jobs = 1; t0 = Time.get_ticks_msec(); t.update(128.0, 128.0, here, true); ms = Time.get_ticks_msec() - t0
	ok(t.loaded.size() == 14 and ms < 280, "a tile that no longer fits the budget is not waited for (%d tiles, %d ms)" % [t.loaded.size(), ms]); t.free()
	t = S.call(10.0, 5.0, 0); t.update(128.0, 128.0, here, true); ok(t.loaded.has(Vector2i.ZERO), "the ground under the car comes whatever the budget"); t.free()
	t = S.call(1.0, 500.0, 15); t.update(128.0, 128.0, here, true); ok(t.loaded.size() == 49 and t._missing(128.0, 128.0, here) == 0, "a slow machine: longer than the patience in all, but always moving (%d of 49)" % t.loaded.size())
	var shader: WeakRef = t.source.last; t.update(7808.0, 128.0, here, true); ok(shader.get_ref() != null, "a jump does not throw the shaders away"); var alive: int = t.source.live.filter(func(w: WeakRef) -> bool: return w.get_ref() != null).size()
	ok(t.loaded.size() == 49 and alive == 49, "after a jump the old place is gone from memory at once (%d nodes)" % alive); t.free()
	t = S.call(1.0, 500.0, 0); t.source.never = true; t0 = Time.get_ticks_msec(); t.update(128.0, 128.0, here, true); ms = Time.get_ticks_msec() - t0; ok(ms > 250 and ms < 1500 and t._missing(128.0, 128.0, here) == 49, "loading that stands still is given up (%d ms)" % ms); t.free()
	_engine_limit(S)

## The budget follows the engine's own figure: other parts grow, the farthest tiles go; they shrink, the tiles come back, and nothing swings.
func _engine_limit(S: Callable) -> void:
	var here := PackedFloat64Array(); var other := [500.0]; var late := []
	var t: Streamer = S.call(10.0, 2500.0, 0); t.engine_mb = 1200.0
	t.measure = func() -> float:      # the engine lets go of a tile three looks later
		late.append(t.used_mb)
		if late.size() > 4: late.remove_at(0)
		return other[0] + float(late.max())
	t.update(128.0, 128.0, here, true); ok(t.loaded.size() == 49, "room enough in the engine: every tile (%d of 49)" % t.loaded.size())
	other[0] = 1000.0; for i in 300: t.update(128.0, 128.0, here)
	var held := t.loaded.size(); ok(held >= 18 and held <= 20 and t.used_mb + 1000.0 <= 1200.0 and t.loaded.has(Vector2i.ZERO), "other parts take 500 MB more: %d tiles stay, the engine's limit holds" % held)
	var far: Array = t.loaded.keys().map(func(k: Vector2i) -> float: return t._distance(k, 128.0, 128.0)); ok(far.max() <= 640.0, "the farthest go first (farthest left %d m)" % int(far.max()))
	var a := t.added; for i in 600: other[0] = 1000.0 + 6.0 * (i / 30 % 2); t.update(128.0, 128.0, here)
	ok(t.added - a <= 2, "small swings of the others move no tiles (%d loaded again)" % (t.added - a))
	other[0] = 5000.0; for i in 300: t.update(128.0, 128.0, here)
	ok(t.loaded.has(Vector2i.ZERO) and t.used_mb >= 38.0, "memory far too full: the street near the car stays (%d tiles)" % t.loaded.size())
	other[0] = 500.0; for i in 1400: t.update(128.0, 128.0, here)      # a tile thrown out for memory waits 900 looks (_out)
	ok(t.loaded.size() == 49, "room again: every tile is back (%d of 49)" % t.loaded.size())
	t.measure = func() -> float: return 0.0
	t.update(128.0, 128.0, here, true); ok(t.room() == 2500.0, "nobody knows the engine's figure: the tiles' own budget counts"); t.free()

## A covered window: the engine goes on without drawing. No picture, no step; and a jump never takes a whole place into one frame.
func _covered() -> void:
	var g: Node = preload("res://core/draw_guard.gd").new(); g.on = false; g.tree = self
	g.look(1, 0); ok(not paused and g.held == 0, "a drawn picture: the drive goes on")
	for i in 500: g.look(1, 7 * i)
	ok(paused and g.held == 500 and g._said, "nothing drawn: held, and said once")
	g.look(2, 3600, false); ok(paused, "the engine drew unseen, only to free something: still held")
	g.look(2, 4000); ok(not paused and not g._said, "drawn again: the drive goes on"); g.free()
	var q := SlowSource.new(); q.mb = 20.0; var s := Streamer.new(); root.add_child(s); s.radius = 700.0; s.start(q); var at := [0, 0.0, 0]
	s.breathe = func() -> void: at[1] = maxf(at[1], s.used_mb - at[0]); at[0] = s.used_mb; at[2] += 1
	s.update(128.0, 128.0, PackedFloat64Array(), true)
	ok(s.loaded.size() == 49 and at[2] >= 10 and at[1] <= Streamer.AT_ONCE_MB + 80.0, "a jump of 980 MB is spread over %d frames, at most %d MB in one" % [at[2], at[1]]); s.free()

func _stream_memory() -> void:
	var t := _drive(StandinWorld.new(), 3000, "memory")
	var before := (t.loaded.values()[0].node as Node3D).position; t.rebase(PackedFloat64Array([256.0, 0.0, -2048.0]))
	ok(((t.loaded.values()[0].node as Node3D).position - before).is_equal_approx(Vector3(-256.0, 0.0, 2048.0)), "rebase moves tiles")
	while not t.jobs.is_empty(): t._collect(8); OS.delay_msec(1)
	t.free()

func _stream_disk() -> void:
	# Real binary scenes on disk, loaded through ResourceLoader threads.
	var dir := OS.get_cache_dir().path_join("p992-test"); DirAccess.make_dir_recursive_absolute(dir.path_join("test")); var g := StandinWorld.new(); var list := []
	for y in range(-12, 5):
		for x in [-1, 0, 1]:
			var lods := []
			for l in 2:
				var node := g._build(Vector2i(x, y), l)
				for c in node.get_children(): c.owner = node
				var p := PackedScene.new(); p.pack(node); var f := "tile_%d_%d_%d.scn" % [x, y, l]; ResourceSaver.save(p, dir.path_join("test").path_join(f), ResourceSaver.FLAG_COMPRESS)
				lods.append({"file": f, "max_distance": StandinWorld.LODS[l].max_distance, "bytes": StandinWorld.LODS[l].bytes}); node.free()
			list.append({"x": x, "y": y, "lods": lods})
	var j := FileAccess.open(dir.path_join("test/world.json"), FileAccess.WRITE); j.store_string(JSON.stringify({"schema": 1, "slug": "test", "tile_size": 256, "tiles": list})); j.close()
	var w := WorldSource.find("test", dir); ok(w != null, "world.json found")
	var t := _drive(w, 1500, "disk"); ok(t.added > 30, "disk tiles entered (%d)" % t.added)
	while not t.jobs.is_empty(): t._collect(8); OS.delay_msec(1)
	t.free()

## Rain: gusts stay within their mean and peak, umbrellas do not all open at once, wipers rest between strokes, the shader compiles, and a windscreen is found on a car but not on a box.
func _rain() -> void:
	var lo := 9.0; var hi := 0.0; var step_ := 0.0; var last := Fall.gust_at(0.0, 1.8)
	for i in 6000: var g := Fall.gust_at(i * 0.1, 1.8); lo = minf(lo, g); hi = maxf(hi, g); step_ = maxf(step_, absf(g - last)); last = g
	ok(lo >= 0.33 and hi <= 1.81 and hi > 1.5 and step_ < 0.05, "gusts swell softly between lull and peak %s" % [[lo, hi, step_]])
	var up := func(share: float) -> int: return range(1000).filter(func(k: int) -> bool: return Fall.umbrella_up(share, k)).size()
	ok(up.call(0.0) == 0 and up.call(1.0) == 1000 and up.call(0.5) > 400 and up.call(0.5) < 600 and range(1000).all(func(k: int) -> bool: return not Fall.umbrella_up(0.3, k) or Fall.umbrella_up(0.6, k)), "umbrellas open one after another")
	var rest := 0; for i in 600: rest += int(Wipers.swing(i * 0.01, 0.1) < 0.001)
	ok(rest > 300 and Wipers.swing(0.675, 0.3) > 0.9 and Wipers.swing(0.4, 1.0) > 0.99, "wipers rest in drizzle and hurry in a cloudburst")
	var code: RDShaderFile = load("res://shaders/fall.glsl"); var spv := code.get_spirv(); ok(spv.compile_error_vertex + spv.compile_error_fragment == "" and spv.bytecode_vertex.size() > 1000, "rain shader compiles " + spv.compile_error_vertex + spv.compile_error_fragment)
	var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES); var m := StandardMaterial3D.new(); m.resource_name = "glass"; st.set_material(m)
	for v: Vector3 in [Vector3(-0.7, 0.95, -1.2), Vector3(0.6, 1.40, -0.5), Vector3(0.7, 0.95, -1.2), Vector3(-0.7, 0.95, -1.2), Vector3(-0.6, 1.40, -0.5), Vector3(0.6, 1.40, -0.5), Vector3(0.0, 0.95, -1.2), Vector3(0.0, 1.40, -0.5), Vector3(0.1, 0.95, -1.2)]: st.add_vertex(v)
	st.index(); var s := Wipers.find(st.commit()); ok(not s.is_empty() and absf(s.half - 0.7) < 0.01 and s.up.y > 0.4 and s.up.z > 0.4 and s.out.y > 0.4 and s.out.z < -0.3, "windscreen found: %s" % s)
	var box := BoxMesh.new(); box.material = m; box.size = Vector3(1.0, 0.4, 1.0); ok(Wipers.find(box).is_empty(), "no windscreen on a low box")

## Awnings drip: the loose rim of a sloping cloth with a scalloped valance is found once, as one run, and an app that opens that file lets the nearest one drip.
func _drips() -> void:
	var D: GDScript = load("res://tools/drips.gd"); var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in 10:
		var x0 := i * 0.3; var x1 := x0 + 0.3; var y0 := 2.5 - 0.05 * (i % 2); var y1 := 2.45 + 0.05 * (i % 2)
		for v: Vector3 in [Vector3(x0, 3.4, 0), Vector3(x1, 3.4, 0), Vector3(x1, 2.7, 1.5), Vector3(x0, 3.4, 0), Vector3(x1, 2.7, 1.5), Vector3(x0, 2.7, 1.5), Vector3(x0, 2.7, 1.5), Vector3(x1, 2.7, 1.5), Vector3(x1, y1, 1.5), Vector3(x0, 2.7, 1.5), Vector3(x1, y1, 1.5), Vector3(x0, y0, 1.5)]: st.add_vertex(v)
	st.index(); var m := st.commit(); var mat := StandardMaterial3D.new(); mat.resource_name = "awning"; m.surface_set_material(0, mat); var tile := Node3D.new(); var n := MeshInstance3D.new(); n.mesh = m; n.position = Vector3(5, 0, -20); tile.add_child(n)
	var got: Array = D.of(tile); ok(got.size() == 1 and absf(got[0][0].distance_to(got[0][1]) - 3.0) < 0.05 and absf(got[0][0].z + 18.5) < 0.01, "one rim, 3 m long, at its place %s" % [got]); tile.free()
	var dir := "user://test-rims"; DirAccess.make_dir_recursive_absolute(dir); var f := FileAccess.open(dir.path_join("drips.bin"), FileAccess.WRITE); f.store_32(0x31445039); f.store_32(1); var e := PackedFloat32Array()
	if got.size(): for p: Vector3 in got[0]: e.append_array([p.x, p.y, p.z])
	f.store_buffer(e.to_byte_array()); f.close(); var fall := Fall.new(); fall.open_rims(dir); fall._rims_of = ""
	var rows: PackedFloat32Array = fall._drips(self.root, Vector3(6, 1.5, 0), Vector3(0, 0, -1), 0.8, 1.0, 0.0); ok(fall._dripping == 1 and absf(rows[3] - 3.0) < 0.05 and rows[7] > 0.9 and rows.size() == Fall.RIMS * 8, "the nearest rim drips"); fall._drips(self.root, Vector3(6, 1.5, -40), Vector3(0, 0, -1), 0.8, 1.0, 0.0); ok(fall._dripping == 0, "a rim behind the camera does not"); fall.free()

## While a compute list is open nobody may ask the RenderingServer anything: every question first carries out what the loading threads have ordered, and inside a list
## the engine refuses those uploads and forgets them (the instances of a tile that is just being loaded; tried: 22 of 200 lost).
func _lists() -> void:
	var seen := 0
	for d: String in ["res://core", "res://ocean", "res://light", "res://vehicle", "res://venue", "res://cast", "res://nature", "res://nature/scripts", "res://skyline", "res://director"]:
		for f in ResourceLoader.list_directory(d):
			if not f.ends_with(".gd"): continue
			var text := FileAccess.get_file_as_string(d.path_join(f)); var open := false; var at := 0
			if not text.contains("compute_list_begin"): continue
			for line in text.split("\n"):
				at += 1; line = line.get_slice("#", 0); var from := line.find("compute_list_begin"); var to := line.find("compute_list_end"); if from >= 0: seen += 1
				var inside := line.substr(from if from >= 0 else 0, (to - maxi(from, 0)) if to > from else -1) if open or from >= 0 else ""
				if inside.contains("RenderingServer."): ok(false, "%s:%d asks the RenderingServer inside a compute list" % [f, at])
				open = from > to if from >= 0 or to >= 0 else open
	ok(seen >= 2, "compute lists read: %d, none asks the RenderingServer inside" % seen)

## Nothing of a tile is looked up on the graphics chip while driving (core/rows.gd), every late frame has a reason (core/hitches.gd), every shader is known at the start (core/warm.gd).
func _stutter() -> void:
	var tile := Node3D.new(); var made := []
	for q: String in ["f_signal_mast_0_1_0", "f_signal_ped_post_0_1_0", "st_lamp_double_0", "st_lamp_led_0"]:
		var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.use_custom_data = true; mm.mesh = BoxMesh.new(); mm.instance_count = 2
		mm.buffer = PackedFloat32Array([0, 0, 1, 5, 0, 1, 0, 1, -1, 0, 0, 7, .5, 0, 0, 1, 1, 0, 0, 9, 0, 1, 0, 0, 0, 0, 1, 3, .5, 0, 0, 1]); var n := MultiMeshInstance3D.new(); n.name = q; n.multimesh = mm; tile.add_child(n); made.append(n)
	root.add_child(tile); var first: MultiMesh = made[0].multimesh; StreetSignals.announce(tile); StreetLights.announce(tile)
	ok(made[0].is_in_group("p992_signals") and made[0].multimesh != first and made[0].multimesh.buffer == first.buffer and not made[1].is_in_group("p992_signals"), "the city's traffic lights can be switched, each tile its own")
	var heads := tile.get_children().filter(func(n: Node) -> bool: return n.is_in_group("p992_lamps")); ok(heads.size() == 2 and heads.reduce(func(a: int, n: Node) -> int: return a + n.get_meta("lamps").size(), 0) == 6, "lamps of two kinds: 2 x 2 and 2 heads")
	var t := Rows.at(first.buffer, 0); ok(t.is_equal_approx(Transform3D(Basis(Vector3.UP, PI * .5), Vector3(5, 1, 7))) and Rows.stride(first) == 16, "a row is a place %s" % t)
	var S: GDScript = load("res://core/shadow_plan.gd"); var f: PackedFloat32Array = S.foot(t, AABB(Vector3(-1, 0, -.5), Vector3(2, 3, 1)))
	ok(f.size() == S.FOOT and Vector3(f[0], f[1], f[2]).is_equal_approx(Vector3(5, 1.03, 7)) and is_equal_approx(f[3], 2.9) and is_equal_approx(f[4], 1.9) and is_equal_approx(f[5], PI * .5), "a shade lies under its thing %s" % f); tile.free()
	var H: GDScript = load("res://core/hitches.gd"); var a := {"draw": 0, "special": 0, "ahead": 0, "tex": 100.0, "buf": 10.0, "nodes": 500, "tile": "", "added": 3, "gone": 1, "loading": 2, "plants": 4, "sets": 9, "uploads": 5, "rows": 0, "traffic": 6}
	var b := a.duplicate(); ok(H.reasons(a, b) == ["nothing of ours changed, 2 tiles loading"], "a late frame without cause of ours says so"); b.draw = 2; b.tile = "(5, 3) step 2"; b.tex = 122.0; b.gone = 0
	ok(H.reasons(a, b) == ["pipelines while drawing 2", "tile (5, 3) step 2", "a tile freed", "+22 MB textures, +0 MB buffers"], "reasons %s" % [H.reasons(a, b)])
	var P: GDScript = load("res://core/profile.gd"); ok(P.FRESH.all(func(k: String) -> bool: return P.LABEL.has(k)), "--switches=new knows its switches")
	var W: GDScript = load("res://core/warm.gd"); var l: Array = W.shaders(""); ok(not l.is_empty() and FileAccess.get_file_as_string("res://core/fall.gd").contains("_first") and l.all(func(q: String) -> bool: return ResourceLoader.exists(q)), "%d shaders to warm" % l.size())
	_programs()

## No picture waits for the graphics chip's programs (core/programs.gd, core/warm.gd). The proof with the real renderer is tests/freeze.gd.
func _programs() -> void:
	var p := Programs.new(); var l := p.open(); var lost := l.filter(func(q: Array) -> bool: return str(q[0]).begins_with("res://") and not ResourceLoader.exists(q[0]) or str(q[0]).begins_with("code:"))
	ok(l.size() > 100 and lost.is_empty(), "%d pairs of shader and mesh known, all shaders there, none written by a script at run time %s" % [l.size(), lost.slice(0, 3)])
	var m := MeshInstance3D.new(); var a := StandardMaterial3D.new(); a.cull_mode = BaseMaterial3D.CULL_DISABLED; a.albedo_color = Color.RED; m.mesh = BoxMesh.new(); m.material_override = a; var one: Array = p.of(m).values(); m.visibility_range_end_margin = 2.0; m.visibility_range_fade_mode = GeometryInstance3D.VISIBILITY_RANGE_FADE_SELF
	var b := StandardMaterial3D.new(); b.cull_mode = BaseMaterial3D.CULL_DISABLED; b.albedo_color = Color.BLUE; ok(one.size() == 1 and p.name_of(b) == one[0][0][0] and p.name_of(p.material(one[0][0][0])) == one[0][0][0] and p.of(m).values()[0][0][4] == 1, "colours need no new program, a slow fade does %s" % [one[0][0]]); m.free()
	if ResourceLoader.exists("res://vehicle/shade.gd"): var C: GDScript = load("res://vehicle/shade.gd"); ok(C.caster(0.01).shader == C.caster(0.03).shader and C.caster(0.03).get_shader_parameter("inset") == 0.03, "one shadow program for every kind of car")
	var s := Streamer.new(); root.add_child(s); var src := SlowSource.new(); src.mb = 1.0; s.radius = 10.0; s.start(src); var asked := [0]; s.gate = func(_n: Node3D, _d: float) -> bool: asked[0] += 1; return asked[0] < 30
	for i in 24: s.update(128.0, 128.0, PackedFloat64Array())
	var early := s.loaded.size(); for i in 24: s.update(128.0, 128.0, PackedFloat64Array())
	ok(early == 0 and s.loaded.size() == 1 and asked[0] >= 30, "a tile waits unseen for its programs, then comes (%d, %d)" % [early, s.loaded.size()]); s.free()
