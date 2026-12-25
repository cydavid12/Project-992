class_name Options extends RefCounted
## Command line after a lone "--": --key=value or --flag.
var values := {}

func _init(args := OS.get_cmdline_user_args()) -> void:
	for a: String in args:
		if not a.begins_with("--"): continue
		var kv := a.substr(2).split("=", true, 1)
		values[kv[0]] = kv[1] if kv.size() > 1 else "1"

func has(k: String) -> bool: return values.has(k)
func text(k: String, d := "") -> String: return values.get(k, d)
func num(k: String, d := 0.0) -> float: return float(values[k]) if values.has(k) else d
