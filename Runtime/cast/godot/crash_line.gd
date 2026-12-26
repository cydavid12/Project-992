class_name CrashLine extends RefCounted
## The road under an accident as a ruler that follows the bends: sideways and along (the frame of CrashPlan) to the world and back.
var p := PackedVector3Array()            # the Porsche's way, `gap` metres apart
var gap := 4.0
var mid := 0.0                           # metres along p where z = 0
var dirn := 1.0                          # 1: the cars drive our way, -1: towards us
var lift := PackedVector2Array()         # |x| of a lane and how much higher than our way it lies

## Place on the way and heading (yaw) s metres along it.
func along(s: float) -> Array:
	var f := clampf(s / gap, 0.0, p.size() - 1.001); var i := int(f); var u := f - i; var a := p[i]; var b := p[i + 1]; var d := (b - a).normalized(); var e := (p[mini(i + 2, p.size() - 1)] - p[mini(i + 1, p.size() - 2)]).normalized(); var c := (a - p[i - 1]).normalized() if i > 0 else d
	d = (c + d).lerp(d + e, u).normalized(); return [a.lerp(b, u) + Vector3(d.x, 0, d.z).normalized() * minf(s, 0.0), atan2(-d.x, -d.z), d.y]

func _up(x: float) -> float:
	if lift.is_empty(): return 0.0
	var ax := absf(x); var last := Vector2.ZERO
	for q in lift:
		if ax <= q.x: return lerpf(last.y, q.y, (ax - last.x) / maxf(q.x - last.x, 0.01))
		last = q
	return last.y

## [place, what to add to a yaw of this frame, slope of the road in the driving direction]
func world(x: float, z: float) -> Array:
	var q := along(mid - dirn * z); var y: float = q[1]; var side := dirn * x; return [(q[0] as Vector3) + Vector3(cos(y) * side, _up(x), -sin(y) * side), y + (0.0 if dirn > 0.0 else PI), float(q[2]) * dirn]

## [x, z] of a place in the world, by the nearest piece of the way.
func local(wx: float, wz: float, off := -1.0) -> Array:      # off: how far it is from the first point, if known: then only the pieces that can be meant are looked at
	var best := 1e18; var s := 0.0; var side := 0.0; var a0 := 0; var a1 := p.size() - 1
	if off >= 0.0: a0 = clampi(int(off / gap) - 7, 0, a1 - 1); a1 = mini(a0 + 26, a1)
	for i in range(a0, a1):
		var a := Vector2(p[i].x, p[i].z); var b := Vector2(p[i + 1].x, p[i + 1].z); var d := b - a; var q := Vector2(wx, wz) - a; var u := clampf(q.dot(d) / maxf(d.length_squared(), 1e-6), 0.0, 1.0); var r := (q - d * u).length_squared()
		if r < best: best = r; s = (i + u) * gap; side = d.normalized().cross(q)      # x right, z down the page: positive is to the right
	return [side * dirn, (mid - s) * dirn]
