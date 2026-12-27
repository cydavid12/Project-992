extends SceneTree
## godot --headless --path Runtime/app -s tests/parked_bikes.gd     Nobody sits on a parked scooter or motorcycle, one that rides has its rider. Needs the vehicles (plug_in.sh).
## Looked at twice: in the meshes (everything that stays when the rider is left out is as low as a bike) and at the kerb, with bays filled by cast/parked.gd itself.
const TWO := ["scooter", "motorcycle"]; const DIR := "res://vehicle/assets/traffic/"
var bad := 0; var n := 0
func ok(c: bool, what: String) -> void:
	n += 1
	if not c: bad += 1; print("FAIL ", what)
func _init() -> void: _run.call_deferred()
func _run() -> void:
	if not ResourceLoader.exists(DIR + "scooter.glb"): print("SKIPPED: the vehicles are not plugged in"); quit(); return
	for k: String in TWO + ["scooter_box"]:
		var src: Node = (load(DIR + k + ".glb") as PackedScene).instantiate()
		for m: MeshInstance3D in src.find_children("*", "MeshInstance3D", true, false):
			var top := {}; var wide := 0
			for s in m.mesh.get_surface_count():
				var a := m.mesh.surface_get_arrays(s); var p: PackedVector3Array = a[Mesh.ARRAY_VERTEX]; var c: PackedColorArray = a[Mesh.ARRAY_COLOR]
				for i in p.size(): var part := roundi(c[i].b * 255.); top[part] = maxf(top.get(part, 0.), p[i].y); wide = maxi(wide, part)
			ok(top.get(3, 0.) > 1.4, "%s %s: the rider is a part of his own (top %.2f m)" % [k, m.name, top.get(3, 0.)])
			for part: int in top: if part != 3: ok(top[part] < 1.42, "%s %s: part %d of the bike reaches %.2f m, that is a rider" % [k, m.name, part, top[part]])
		src.free()
	var P = load("res://cast/parked.gd").new(); root.add_child(P); await process_frame
	var at := PackedVector3Array(); var yaw := PackedFloat32Array(); for i in 400: at.append(Vector3(4. + 3. * (i % 2), 0., -i * 1.2)); yaw.append(0.)
	P.bays(at, yaw); P.most = 400; P._hash().clear() if P._hash() and P._hash().has_method("clear") else null
	var seen := {}; var colours := {}
	for h in [1., 10., 13., 19., 22.]:
		P._new = true; P.step(1., {"x": 0., "z": -200., "origin": [0., 0., 0.], "fwd": Vector2(0., -1.), "wetness": 0., "hour": h, "slug": "miami", "cut": true})
		for i: int in P._on.keys():
			for b in [P._on[i]] + P._more.get(i, []):
				var k: String = b.get_meta("kind"); if not k in TWO: continue
				seen[k] = seen.get(k, 0) + 1; colours[b._paint] = true
				ok(not b.manned(), "a rider on a parked " + k); ok(b.basis.y.dot(-b.basis.x.slide(Vector3.UP).normalized()) > .1, "a parked %s stands without leaning on its stand" % k); ok(absf(b._sent.roll.z) > .2, "its bar is not turned")
				ok(b._now.shade.mesh == b._now.shades[1], "a parked %s throws the shadow of a rider" % k)
		for i: int in P._on.keys(): P._drop(i)
	ok(seen.get("scooter", 0) > 5, "scooters at the kerb: %s" % seen); ok(colours.size() > 3, "colours: %d" % colours.size())
	var r := TrafficCar.new(); r.kinds = ["motorcycle"]; root.add_child(r); r.drive({"id": 7, "seed": 7, "speed": 9., "brake": 0.}, .03); ok(r.manned(), "a riding motorcycle lost its rider"); ok(r._now.shade.mesh == r._now.shades[0], "its shadow lost him")
	print("parked bikes: %d checks, %d failed, looked at %s, %d colours" % [n, bad, seen, colours.size()]); quit(1 if bad else 0)
