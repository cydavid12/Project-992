extends RefCounted
## Checks that `name` is a plain relative path that stays inside `root`.
## Returns the full path when safe, else "".
static func inside(root: String, name: String) -> String:
	if name == "" or name.length() > 200: return ""
	if "\\" in name or "~" in name: return ""
	if name.begins_with("res://") or name.begins_with("user://"): return ""
	if name.length() >= 2 and name[0] >= "a" and name[0] <= "z" and name[1] == ":": return ""
	if name.length() >= 2 and name[0] >= "A" and name[0] <= "Z" and name[1] == ":": return ""
	if name.is_absolute_path(): return ""
	for i in name.length():
		var c := name[i]
		if c < " " or c == "\u007f": return ""
	if ".." in name.split("/"): return ""
	var p := root.path_join(name)
	if not p.begins_with(root.path_join("")): return ""
	return p
