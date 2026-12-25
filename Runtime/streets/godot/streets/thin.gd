class_name StreetThin extends RefCounted
## Finds the slender parts of a mesh (posts, arms, pipes, pickets, wires) and writes into CUSTOM0 which way each vertex must move to make them wider: xyz = sum of the
## outward normals of the thin sides (model space, not of unit length), w = half the thickness in metres. thin.gdshaderinc uses it to keep them a pixel wide far away.
## Works on any mesh, whoever modelled it: thickness is measured by a ray through the part. Sheets without a back and everything thicker than MAX stay 0 and never move.
const MAX := 0.13       # half thickness in metres: 26 cm are a pixel wide as far as 400 m
const FORMAT := Mesh.ARRAY_CUSTOM_RGBA_HALF << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT
## Fills arr[ARRAY_CUSTOM0]; returns the format flag for add_surface_from_arrays, 0 when nothing in the mesh is thin or CUSTOM0 is taken.
static func fit(arr: Array) -> int:
	if arr[Mesh.ARRAY_CUSTOM0] != null: return 0
	var V: PackedVector3Array = arr[Mesh.ARRAY_VERTEX]; var N: PackedVector3Array = arr[Mesh.ARRAY_NORMAL]; if N.is_empty(): return 0
	var I: PackedInt32Array = arr[Mesh.ARRAY_INDEX] if arr[Mesh.ARRAY_INDEX] != null else PackedInt32Array(range(V.size()))
	var at := {}; var w := PackedInt32Array(); w.resize(V.size()); var up := PackedInt32Array()     # same place = same point; points joined by triangles = one part
	for i in V.size():
		var k := V[i].snappedf(2e-5); if not at.has(k): at[k] = up.size(); up.append(up.size())
		w[i] = at[k]
	for t in range(0, I.size(), 3):
		for j in 2:
			var a := _root(up, w[I[t + j]]); var b := _root(up, w[I[t + j + 1]]); if a != b: up[a] = b
	var faces := {}; var beside := PackedInt32Array(); beside.resize(V.size()); beside.fill(-1)
	for t in range(0, I.size(), 3):
		var r := _root(up, w[I[t]]); if not faces.has(r): faces[r] = PackedVector3Array()
		var F: PackedVector3Array = faces[r]
		for j in 3: F.append(V[I[t + j]]); beside[I[t + j]] = t
		faces[r] = F
	var solid := {}
	for r: int in faces: var tm := TriangleMesh.new(); solid[r] = tm if tm.create_from_faces(faces[r]) else null
	var sides := {}; var any := false                       # point -> [[normal, half thickness], ...]
	for i in V.size():
		if beside[i] < 0: continue
		var tm: TriangleMesh = solid[_root(up, w[i])]; if tm == null: continue
		var t := beside[i]; var n := N[i].normalized(); var mid := (V[I[t]] + V[I[t + 1]] + V[I[t + 2]]) / 3.0; var p := V[i].lerp(mid, 0.04) - n * 2e-5
		var hit := tm.intersect_ray(p, -n); if hit.is_empty(): continue
		var h := p.distance_to(hit.position) * 0.5; if h > MAX or h < 2e-4: continue
		if not sides.has(w[i]): sides[w[i]] = []
		if not (sides[w[i]] as Array).any(func(s: Array) -> bool: return n.dot(s[0]) > 0.94): sides[w[i]].append([n, h]); any = true
	if not any: return 0
	var half := PackedFloat32Array(); half.resize(V.size() * 4)
	for i in V.size():
		if not sides.has(w[i]): continue
		var least := INF; var d := Vector3.ZERO
		for s: Array in sides[w[i]]: least = minf(least, s[1])
		for s: Array in sides[w[i]]: if s[1] < least * 2.5: d += s[0]
		var most := 0.0; for s: Array in sides[w[i]]: most = maxf(most, d.dot(s[0]))      # no side moves more than the growth: tips, where many sides meet
		d /= maxf(most, 1.0)
		half[i * 4] = d.x; half[i * 4 + 1] = d.y; half[i * 4 + 2] = d.z; half[i * 4 + 3] = least
	var b := PackedByteArray(); b.resize(V.size() * 8)
	for k in half.size(): b.encode_half(k * 2, half[k])
	arr[Mesh.ARRAY_CUSTOM0] = b; return FORMAT
static func _root(up: PackedInt32Array, i: int) -> int:
	while up[i] != i: i = up[i]
	return i
