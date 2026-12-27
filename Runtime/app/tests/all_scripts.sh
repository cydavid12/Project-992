#!/bin/bash
# Does every script of every track load, also of those tracks that are not built on this machine (people, venue, vehicles, plants)? tests/run.gd only sees what is plugged in:
# on 26 December a stray indent in cast/godot/actor.gd took people, events and sky shows out of the app unnoticed. A throwaway project with the code of all tracks, no assets.
# And does every shader compile, and is it free of what only Metal trips over (tests/shader_check.py, 4 seconds)?
#   Runtime/app/tests/all_scripts.sh        exit 0: all good. About half a minute.
set -uo pipefail; cd "$(dirname "$0")/../../.."; R=$PWD; python3 Runtime/app/tests/shader_check.py; metal=$?; if grep -rnE 'PROJECTION_MATRIX\[1\]\[1\]' Runtime --include=*.gdshader --include=*.gdshaderinc --include=*.inc | grep -vE 'abs\(PROJECTION_MATRIX\[1\]\[1\]\)|/test/'; then echo "FAIL PROJECTION_MATRIX[1][1] is NEGATIVE in the engine (its picture stands on its head): abs() round it. A neon tube became 200 m wide by this"; metal=1; fi; T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
code() { mkdir -p "$T/$2"; rsync -a --include '*/' --include '*.gd' --include '*.gdshader' --include '*.gdshaderinc' --include '*.glsl' --include '*.tscn' --include '*.json' --exclude '*' "$R/$1/" "$T/$2/"; }
code Runtime/app .; for d in cast venue vehicle nature streets light skyline world package build; do rm -rf "${T:?}/$d"; done; cp Runtime/app/project.godot "$T/"; rm -rf "$T/native"
code Runtime/cast/godot cast; code Runtime/venue/godot venue; code Runtime/vehicle/godot vehicle; code Runtime/nature/godot nature; code Runtime/streets/godot/streets streets; code Runtime/light/p992_light light; code Runtime/skyline skyline; rm -rf "$T/skyline/light" "$T/skyline/test"
mkdir -p "$T/walls"; for d in worldgen/godot/shaders facades/godot/shaders places/miami/shaders; do cp Runtime/$d/*.* "$T/walls/"; done; cp Runtime/facades/godot/neon/neon_light.gdshaderinc "$T/walls/"; rm -f "$T"/walls/*.uid; cp Runtime/worldgen/godot/shaders/facade.gdshader "$T/walls/wg_facade.gdshader"; cp Runtime/scans/impostor.gdshader "$T/walls/scan_impostor.gdshader"
cat > "$T/all_scripts.gd" <<'G'
extends SceneTree
func _init() -> void:
	var bad := 0; var n := 0; var dirs := ["res://"]
	while not dirs.is_empty():
		var d: String = dirs.pop_back()
		for s in DirAccess.get_directories_at(d): if not s.begins_with("."): dirs.append(d.path_join(s))
		for f in DirAccess.get_files_at(d):
			if f.ends_with(".gdshader"): _shader(d.path_join(f)); continue
			if not f.ends_with(".gd") or f == "all_scripts.gd": continue
			n += 1; var g := load(d.path_join(f)) as GDScript
			if g == null or not g.can_instantiate() and not g.is_abstract(): bad += 1; print("FAIL does not load: ", d.path_join(f))
	print("P992 all scripts: %d, %d do not load; %d shaders, %d do not compile" % [n, bad, shaders, broken]); quit(1 if bad or broken else 0)
## A shader that compiles knows the uniform that is slipped into it. City walls (#include name without quotes) get their parts and levels as worldgen's pack.gd puts them together.
var shaders := 0; var broken := 0
func _shader(p: String) -> void:
	var code := FileAccess.get_file_as_string(p).replace('#include "', '#include "' + p.get_base_dir() + "/").replace(p.get_base_dir() + "/res://", "res://"); var levels := [""]      # a shader without a file knows no neighbours
	if p.begins_with("res://walls/"):
		for turn in 2: for i in ["common", "wallfn", "roomfn", "bounce"]: code = code.replace("#include " + i, FileAccess.get_file_as_string("res://walls/%s.inc" % i))
		if "#ifndef P992_LOD" in code: levels = ["#define P992_LOD 0\n", "#define P992_LOD 1\n", "#define P992_LOD 2\n", "#define P992_LOD 3\n"]
		elif "#ifndef P992_KIND" in code: levels = ["#define P992_KIND -1\n", "#define P992_KIND 0\n", "#define P992_KIND 1\n", "#define P992_KIND 2\n", "#define P992_KIND 3\n", "#define P992_KIND 4\n"]
	for l: String in levels:
		var at := code.find(";", code.find("shader_type")) + 1; var sh := Shader.new(); sh.code = code.substr(0, at) + "\n" + l + "uniform float p992_probe;\n" + code.substr(at); shaders += 1; var ok := false
		for u: Dictionary in sh.get_shader_uniform_list(): ok = ok or u.name == "p992_probe"
		if not ok: broken += 1; print("FAIL does not compile: ", p, " ", l.strip_edges())
G
timeout 600 godot --headless --path "$T" --import > "$T/import.log" 2>&1
timeout 600 godot --headless --path "$T" -s res://all_scripts.gd > "$T/run.log" 2>&1; r=$?
grep -E "^FAIL|^P992" "$T/run.log"; [ $r = 0 ] || grep -A1 -E "Parse Error|Compile Error" "$T/run.log" | grep -v "^--" | head -${SHOW:-24}; [ $r != 0 ] || r=$metal; exit $r
