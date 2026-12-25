// Shape of one tunnel half. Pieces are built straight, level and three lanes wide; here they take the width and the slope of the road they stand on.
// Local frame: mouth of the bore at z = 0, tunnel to -Z, join at z = -140. Same formulas in venue/link.gd (width_at, rise_at).
instance uniform vec4 shape = vec4(6.0, 6.0, 0.0, 0.0);     // half width at the mouth, at the join; metres of rise per metre inwards; 1 = lamps on
instance uniform vec2 clip = vec2(-1000.0, 1000.0);      // a neighbouring road keeps its side: nothing of the land around the mouth beyond these
const float BASE = 6.0;
const float BORE = 140.0;
varying vec3 lpos;
float width_at(float d) { return mix(shape.y, shape.x, smoothstep(20.0, 110.0, d)); }
float rise_at(float x) {
	float t = clamp((x - 30.0) / 80.0, 0.0, 1.0);
	return shape.z * (x < 30.0 ? x : 30.0 + 80.0 * (t - t * t * t + 0.5 * t * t * t * t));
}
void warp(inout vec3 v) {
	float w = width_at(BORE + v.z);
	v.x += clamp(v.x / BASE, -1.0, 1.0) * (w - BASE);
	v.y += rise_at(-v.z);
}
