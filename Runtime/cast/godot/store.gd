class_name CastStore extends RefCounted
## Reads the exporters' raw arrays (export/store.py).
static func read(path: String) -> Dictionary:
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null or f.get_buffer(4).get_string_from_ascii() != "P9CA": return {}
	var n := f.get_32(); var h: Dictionary = JSON.parse_string(f.get_buffer(n).get_string_from_utf8()); var out := {"meta": h.meta}
	for k: String in h.arrays:
		var a: Array = h.arrays[k]; f.seek(8 + n + int(a[1])); var size: int = {"f4": 4, "f2": 2, "i4": 4, "u1": 1}[a[0]]; var b := f.get_buffer(int(a[2]) * size)
		out[k] = b.to_float32_array() if a[0] == "f4" else b.to_int32_array() if a[0] == "i4" else b
	return out

static func vec3(a: PackedFloat32Array) -> PackedVector3Array: return a.to_byte_array().to_vector3_array()
