// What the signs and tubes of a front throw on its own wall. No texture read: at most five straight tubes worked out a pixel, at night only. pack.gd _lit() fills the values.
// the three strongest signs of the front as straight tubes: 0/1, 2/3, 4/5 = their two ends (xyz) with red and green in w, 6 = the three blues; nits times metres
instance uniform vec4 sign_0 : instance_index(3) = vec4(0.0); instance uniform vec4 sign_1 : instance_index(4) = vec4(0.0); instance uniform vec4 sign_2 : instance_index(5) = vec4(0.0);
instance uniform vec4 sign_3 : instance_index(6) = vec4(0.0); instance uniform vec4 sign_4 : instance_index(7) = vec4(0.0); instance uniform vec4 sign_5 : instance_index(8) = vec4(0.0); instance uniform vec4 sign_6 : instance_index(9) = vec4(0.0);
instance uniform vec4 edge_0 : instance_index(10) = vec4(0.0);      // tubes along the eyebrows: colour, how many storeys
instance uniform vec4 edge_1 : instance_index(11) = vec4(0.0);      // height of the lowest, storey height, metres in front of the wall
float line_light(vec3 p, vec3 n, vec3 a, vec3 b) {      // light of a straight tube on a surface, 1 / m
	vec3 t = b - a; float L = max(length(t), 0.01); t /= L; float s = dot(p - a, t); vec3 d = a + t * s - p; float q = dot(d, d) + 0.02;
	return max(dot(n, d), 0.0) / q * 0.5 * (s / sqrt(s * s + q) + (L - s) / sqrt((L - s) * (L - s) + q));
}
vec3 sign_light(vec3 p, vec3 n) {
	vec3 c = vec3(0.0);
	if (sign_0.w + sign_1.w + sign_6.x > 0.0) c += vec3(sign_0.w, sign_1.w, sign_6.x) * line_light(p, n, sign_0.xyz, sign_1.xyz);
	if (sign_2.w + sign_3.w + sign_6.y > 0.0) c += vec3(sign_2.w, sign_3.w, sign_6.y) * line_light(p, n, sign_2.xyz, sign_3.xyz);
	if (sign_4.w + sign_5.w + sign_6.z > 0.0) c += vec3(sign_4.w, sign_5.w, sign_6.z) * line_light(p, n, sign_4.xyz, sign_5.xyz);
	if (edge_0.w > 0.5 && p.z > -0.4) {      // the nearest tube below and the nearest above
		float k = floor((p.y - edge_1.x) / edge_1.y); for (int i = 0; i < 2; i++) { float f = k + float(i); if (f < 0.0 || f > edge_0.w - 0.5) continue;
			vec2 d = vec2(edge_1.x + f * edge_1.y - p.y, edge_1.z - p.z); c += edge_0.rgb * 26.0 * max(n.y * d.x + n.z * d.y, 0.0) / (dot(d, d) + 0.02); } }
	return c / PI;
}
