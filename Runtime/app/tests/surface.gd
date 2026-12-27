extends SceneTree
## Glass of the houses (Runtime/teamb/surface.md), without a picture:  godot --headless --path Runtime/app -s tests/surface.gd
var n := 0; var bad := 0
func ok(what: String, good: bool, more := "") -> void:
	n += 1; if not good: bad += 1
	print("ok   " if good else "FAIL ", what, "  ", more)
func _init() -> void: _go.call_deferred()
func _text(p: String) -> String: return FileAccess.get_file_as_string(ProjectSettings.globalize_path("res://").path_join("..").simplify_path().path_join(p))
func _go() -> void:
	# every pane of a house keeps its reflection after dark and at eye level
	for f in ["worldgen/godot/shaders/pane", "worldgen/godot/shaders/facade", "places/miami/shaders/shopglass", "places/miami/shaders/wyn_glass", "facades/godot/shaders/window", "facades/godot/shaders/tower_face", "facades/godot/shaders/vitrine"]:
		ok(f.get_file() + ": the engine does not dim its reflection by ambient light", "specular_occlusion_disabled" in _text(f + ".gdshader"))
	for f in ["worldgen/godot/shaders/pane", "worldgen/godot/shaders/facade", "places/miami/shaders/shopglass", "places/miami/shaders/wyn_glass"]:
		ok(f.get_file() + ": near panes are not cut for low rays", not RegEx.create_from_string("[^_\\w]mirror\\(").search(_text(f + ".gdshader")))
	var g := RegEx.create_from_string("GLASS = ([0-9.]+)").search(_text("worldgen/godot/shaders/roomfn.inc")); var f0 := 0.16 * pow(float(g.get_string(1)), 2.0) if g else 0.0
	ok("a pane mirrors 8 to 13 % head on", f0 >= 0.08 and f0 <= 0.13, str(f0))
	# job real: shade that needs no pass of its own, one paint a house, grids that melt into their mean before they flicker
	ok("walls carry their shade in the colour", "ALBEDO = c * mix(1.0, open" in _text("worldgen/godot/shaders/wall.gdshader") and "ALBEDO *= mix(1.0, AO" in _text("worldgen/godot/shaders/facade.gdshader"))
	ok("wall and window wall of a house wear the same paint", "house_paint(COLOR.rgb, wall_house())" in _text("worldgen/godot/shaders/wall.gdshader") and "house_paint(COLOR.rgb, wall_house())" in _text("worldgen/godot/shaders/facade.gdshader"))
	for f in ["facades/godot/shaders/tower_face", "facades/godot/shaders/tower_solid", "facades/godot/shaders/tower_rail"]:
		ok(f.get_file() + ": lines of under three pixels are their mean", "smoothstep(0.25, 0.55, w)" in _text(f + ".gdshader") and not "smoothstep(0.5, 1.2, w)" in _text(f + ".gdshader"))
	print("P992 surface: ", n, " checks, ", bad, " failed"); quit(1 if bad else 0)
