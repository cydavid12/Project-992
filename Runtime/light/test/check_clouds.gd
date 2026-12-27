extends SceneTree
## The sky never jumps: moving origin, turning weather, change of day. Headless, numbers only. godot --headless --path Runtime/app -s <this file>
class Owner extends Node:
	var origin := PackedFloat64Array([0.0, 0.0, 0.0])
var bad := 0
func ok(b: bool, what: String) -> void: print("ok   " if b else "FAIL ", what); bad += 0 if b else 1
## Place in the endless field of clouds over the car: metres / size, what field() of cloud_common.glslinc reads.
func over(rig, cam: Camera3D) -> Vector2: return (Vector2(cam.global_position.x + rig.world_origin.x, cam.global_position.z + rig.world_origin.z) - rig._low_wind) / float(rig._cw.scale)
func _init():
	var host := Owner.new(); root.add_child(host); var cam := Camera3D.new(); root.add_child(cam); cam.make_current()
	var rig := P992AppRig.new(); host.add_child(rig); await process_frame
	var w := {"cloud": 0.3, "rain": 0.0, "humidity": 0.5, "wind_x": 4.0, "wind_z": 1.0}; var t0 := 1766620800.0 + 17.0 * 3600.0
	rig.update(t0, 25.78, -80.13, w, 0.0); cam.position = Vector3(1000, 3, -900); rig.update(t0 + 1.0, 25.78, -80.13, w, 0.033)
	var a := over(rig, cam); host.origin = PackedFloat64Array([1024.0, 0.0, -1024.0]); cam.position -= Vector3(1024, 0, -1024); rig.update(t0 + 1.033, 25.78, -80.13, w, 0.033)
	ok((over(rig, cam) - a).length() * rig._cw.scale < 1.0, "origin moved by 1.4 km: the clouds moved %.2f m" % ((over(rig, cam) - a).length() * rig._cw.scale))
	var most := 0.0; var drift := 0.0; var s0: float = rig._cw.scale
	a = over(rig, cam)
	for i in 600:      # a deck closes within minutes, far from the zero point of the wind
		w.cloud = minf(1.0, 0.3 + i / 300.0); rig.update(t0 + 2.0 + i, 25.78, -80.13, w, 1.0); var b := over(rig, cam); var own: Vector2 = -rig._wind * (1.0 + rig.weather.base / 3500.0) / rig._cw.scale
		most = maxf(most, (b - a - own).length() * rig._cw.scale); a = b; drift = maxf(drift, rig._low_wind.length())
	ok(absf(rig._cw.scale - s0) > 100.0 and drift > 20000.0 and most < 2.0, "the size of the clouds went from %.0f to %.0f m, %.0f km from the wind's zero point: over the car nothing slid more than %.2f m a second beyond the wind" % [s0, rig._cw.scale, drift / 1000.0, most])
	var seen := {}; var step := 0.0; var last := {}; var same := P992AppRig.day_look(20000.6, 12) == P992AppRig.day_look(20000.6, 12); var towers := 0; var at_night := 0.0
	for m in 30 * 1440:
		var l := P992AppRig.day_look(20000.0 + m / 1440.0, 12)
		for k in l: if last.has(k): step = maxf(step, absf(l[k] - last[k]) / {"lift": 450.0}.get(k, 1.0))
		last = l; at_night = maxf(at_night, (l.towers + l.puffs) if m % 1440 < 300 else 0.0)
		if m % 1440 == 960: seen["%.2f %.2f %.2f %.2f" % [l.size, l.deep, l.ice, l.puffs]] = true; towers += 1 if l.towers > 0.15 else 0
	ok(same and seen.size() == 30 and step < 0.02, "30 days, %d different skies, largest change in a minute %.3f; %d of them with towers in the west at 16:00" % [seen.size(), step, towers])
	ok(at_night == 0.0 and towers > 3 and towers < 27, "heaps and towers grow by day only, and not on every day")
	# The map is laid round where the road will lead: 40 m on to the north, then east, at 15 m/s the map is shown 38 to 90 m on.
	var way := PackedVector3Array(); for i in 5: way.append(Vector3(0, 0, -10.0 * i - 10.0))
	for i in 20: way.append(Vector3(10.0 * i + 10.0, 0, -50.0))
	rig._phase = 0; for i in 60: rig._road_soon(Vector3(0, 0, -0.5 * i), way, 1.0 / 30.0)
	var h: float = rad_to_deg(rig._road_soon(Vector3(0, 0, -30.0), way, 1.0 / 30.0)); ok(h > 60.0 and h <= 90.0, "behind a corner to the right the clouds' map lies %.0f degrees to the right" % h)
	rig._pace = 0.0; h = rad_to_deg(rig._road_soon(Vector3(0, 0, -30.0), way, 0.0)); ok(absf(h) < 0.1, "standing at the lamp it lies straight ahead: %.1f" % h); ok(is_nan(rig._road_soon(Vector3.ZERO, PackedVector3Array(), 0.03)), "no road known: the camera's heading counts")
	quit(bad)
