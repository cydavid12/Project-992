shader_type spatial;
// Glass crumbs and torn plastic: thrown, bouncing once, sliding to rest. Everything follows from the start and the clock, the processor moves nothing.
// Instance: place in the transform, INSTANCE_CUSTOM = velocity and moment of birth, COLOR = colour and (alpha) height above the road / 2 m.
render_mode world_vertex_coords, cull_disabled, diffuse_burley;
uniform float now = 0.0;
varying vec4 c;
varying float shine;
void vertex() {
	vec3 at = MODEL_MATRIX[3].xyz, r = VERTEX - at, v = INSTANCE_CUSTOM.xyz; float t = now - INSTANCE_CUSTOM.w, h = COLOR.a * 2.0, g = 9.81;
	float t1 = (v.y + sqrt(max(v.y * v.y + 2.0 * g * h, 0.0))) / g, v1 = g * t1 - v.y, t2 = 0.44 * v1 / g; vec2 flat_ = v.xz; float sp = length(flat_) + 1e-4;
	float y = t < t1 ? h + v.y * t - 0.5 * g * t * t : t < t1 + t2 ? 0.22 * v1 * (t - t1) - 0.5 * g * (t - t1) * (t - t1) : 0.0;
	float s = min(t, t1) * sp, w = sp * 0.6, b = max(t - t1, 0.0), stop = w / 5.5; b = min(b, stop); s += w * b - 2.75 * b * b;      // friction of crumbs on asphalt
	float turn = min(t, t1 + t2) * (9.0 + 14.0 * fract(at.x * 7.13 + at.z * 3.7)), sn = sin(turn), cs = cos(turn); vec3 a = normalize(vec3(v.z, 0.02, -v.x) + 1e-4); vec3 q = r * cs + cross(a, r) * sn + a * dot(a, r) * (1.0 - cs); vec3 n = NORMAL * cs + cross(a, NORMAL) * sn + a * dot(a, NORMAL) * (1.0 - cs);
	VERTEX = t < 0.0 ? at + vec3(0.0, -50.0, 0.0) : at + vec3(flat_.x / sp * s, y - h + 0.012, flat_.y / sp * s) + q; NORMAL = n; c = COLOR; shine = step(0.5, fract(COLOR.b * 97.0));
}
void fragment() { ALBEDO = c.rgb; ROUGHNESS = 0.18; SPECULAR = 0.6; CLEARCOAT = 0.0; }
