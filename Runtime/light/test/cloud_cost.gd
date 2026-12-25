extends SceneTree
## Counts, not times: args q=.. weather=.. hour=..; shaders patched by cloud_cost.sh so that the map holds (texture reads, loop steps, light rays)
func _init():
	var a := {"q": "low", "weather": "broken", "hour": "13"}
	for s in OS.get_cmdline_user_args(): var k := s.split("=", true, 1); a[k[0]] = k[1]
	var cam := Camera3D.new(); cam.position.y = 2; root.add_child(cam); cam.make_current()
	var rig := P992Light.new(); rig.quality = a.q; rig.manual = true; rig.set_weather(a.weather, 0.0); rig.set_time({"year": 2026, "month": 12, "day": 25}, float(a.hour)); root.add_child(rig)
	for i in 5: rig.step(0.0); await process_frame
	RenderingServer.call_on_render_thread(func():
		var id: RID = rig.gpu._rid["c%d" % rig._maps[1]]; var f: RDTextureFormat = rig.gpu._rd.texture_get_format(id)
		var v: PackedByteArray = rig.gpu._rd.texture_get_data(id, 0); var s := [0.0, 0.0, 0.0]; var n := f.width * f.height
		for i in range(0, n, 7): for k in 3: s[k] += v.decode_half(i * 8 + k * 2)
		var m := 7.0 / n; var rays: float = float(n) / rig._phases
		print("COST %s %s %s map %dx%d rays/frame %d | per ray: reads %.1f steps %.1f light rays %.2f | per frame: reads %.2f M steps %.2f M" % [a.q, a.weather, a.hour, f.width, f.height, rays, s[0] * m, s[1] * m, s[2] * m, s[0] * m * rays / 1e6, s[1] * m * rays / 1e6]))
	RenderingServer.force_sync(); quit()
