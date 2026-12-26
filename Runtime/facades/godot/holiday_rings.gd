extends SceneTree
## Rings of the palm trunks (height, x, z, radius) for Runtime/facades/holiday.py; only needed again when the palms are modelled anew.
##   godot --headless --path Runtime/app -s <abs>/holiday_rings.gd -- <cache/nature/built/mesh> <rings.json>
func _init() -> void:
	var a := OS.get_cmdline_user_args(); var out := {}
	for sp: String in ["palm_coconut", "palm_royal", "palm_sabal", "palm_date"]:
		for v in 4:
			var s: Array = (load(a[0].path_join("%s_%d_0.res" % [sp, v])) as ArrayMesh).surface_get_arrays(0); var p: PackedVector3Array = s[Mesh.ARRAY_VERTEX]; var u: PackedVector2Array = s[Mesh.ARRAY_TEX_UV]; var by := {}; var rows := []
			for i in p.size(): by.get_or_add(snappedf(u[i].y, 0.001), []).append(p[i])
			for r: Array in by.values():
				if r.size() < 5: continue
				var c := Vector3.ZERO; var d := 0.0
				for i in r.size() - 1: c += r[i] / (r.size() - 1.0)
				for q: Vector3 in r: d = maxf(d, q.distance_to(c))
				rows.append([c.y, c.x, c.z, d])
			rows.sort(); out["%s|%d" % [sp, v]] = rows
	var f := FileAccess.open(a[1], FileAccess.WRITE); f.store_string(JSON.stringify(out)); quit()
