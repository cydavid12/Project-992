#!/bin/bash
# Does every script of every track load, also of those tracks that are not built on this machine (people, venue, vehicles, plants)? tests/run.gd only sees what is plugged in:
# on 26 December a stray indent in cast/godot/actor.gd took people, events and sky shows out of the app unnoticed. A throwaway project with the code of all tracks, no assets.
#   Runtime/app/tests/all_scripts.sh        exit 0: all good. About half a minute.
set -uo pipefail; cd "$(dirname "$0")/../../.."; R=$PWD; T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
code() { mkdir -p "$T/$2"; rsync -a --include '*/' --include '*.gd' --include '*.gdshader' --include '*.gdshaderinc' --include '*.glsl' --include '*.tscn' --include '*.json' --exclude '*' "$R/$1/" "$T/$2/"; }
code Runtime/app .; for d in cast venue vehicle nature streets light skyline world package build; do rm -rf "${T:?}/$d"; done; cp Runtime/app/project.godot "$T/"; rm -rf "$T/native"
code Runtime/cast/godot cast; code Runtime/venue/godot venue; code Runtime/vehicle/godot vehicle; code Runtime/nature/godot nature; code Runtime/streets/godot/streets streets; code Runtime/light/p992_light light; code Runtime/skyline skyline; rm -rf "$T/skyline/light" "$T/skyline/test"
cat > "$T/all_scripts.gd" <<'G'
extends SceneTree
func _init() -> void:
	var bad := 0; var n := 0; var dirs := ["res://"]
	while not dirs.is_empty():
		var d: String = dirs.pop_back()
		for s in DirAccess.get_directories_at(d): if not s.begins_with("."): dirs.append(d.path_join(s))
		for f in DirAccess.get_files_at(d):
			if not f.ends_with(".gd") or f == "all_scripts.gd": continue
			n += 1; var g := load(d.path_join(f)) as GDScript
			if g == null or not g.can_instantiate() and not g.is_abstract(): bad += 1; print("FAIL does not load: ", d.path_join(f))
	print("P992 all scripts: %d, %d do not load" % [n, bad]); quit(1 if bad else 0)
G
timeout 100 godot --headless --path "$T" --import > "$T/import.log" 2>&1
timeout 100 godot --headless --path "$T" -s res://all_scripts.gd > "$T/run.log" 2>&1; r=$?
grep -E "^FAIL|^P992" "$T/run.log"; [ $r = 0 ] || grep -A1 -E "Parse Error|Compile Error" "$T/run.log" | grep -v "^--" | head -${SHOW:-24}; exit $r
