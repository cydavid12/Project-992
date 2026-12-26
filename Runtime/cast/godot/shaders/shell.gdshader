shader_type spatial;
// One firework shell per instance: 120 burning stars, each a short streak along its own path. Everything moves here, nothing on the processor.
// VERTEX = (star, place on the streak 0 head .. 1 tail, side -1 .. 1). INSTANCE_CUSTOM = (seconds since it opened, type, seed, radius in metres). COLOR = light (picture values), a = dimming by haze.
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled, fog_disabled;
const float DRAG = 1.55;
varying vec3 c; varying float side;
float rnd(float x) { return fract(sin(x) * 43758.5453); }
vec3 path(vec3 v, float t, float fall) { t = max(t, 0.0); float e = (1.0 - exp(-DRAG * t)) / DRAG; return v * e - vec3(0.0, fall * (t - e) / DRAG, 0.0); }
void vertex() {
	float a = INSTANCE_CUSTOM.x, seed = INSTANCE_CUSTOM.z, R = INSTANCE_CUSTOM.w, k = VERTEX.x, s = VERTEX.y; int type = int(INSTANCE_CUSTOM.y + 0.5); side = VERTEX.z;
	float r1 = rnd(k * 12.9898 + seed), r2 = rnd(k * 78.233 + seed * 1.7);
	float z = 1.0 - 2.0 * (k + 0.5) / 120.0, f = k * 2.39996 + seed; vec3 d = vec3(sqrt(1.0 - z * z) * cos(f), z, sqrt(1.0 - z * z) * sin(f));
	float life = 1.9, tail = 0.07, fall = 5.5, width = 0.55, v = 0.92 + 0.16 * r1; vec3 tint = COLOR.rgb, ember = vec3(1.0, 0.46, 0.13) * dot(COLOR.rgb, vec3(0.33));
	if (type == 1) { life = 2.3; tail = 0.42; }                                                                      // chrysanthemum
	else if (type == 2) { life = 4.6; tail = 1.25; fall = 9.0; v *= 0.86; tint = ember * 1.35; }                      // willow: long gold threads
	else if (type == 3) { float q = k * 0.05236; vec3 n = normalize(vec3(sin(seed), 0.9 * cos(seed * 1.3), 0.6)), u = normalize(cross(n, vec3(0.3, 0.1, 1.0))); d = u * cos(q) + cross(n, u) * sin(q); v = 0.99 + 0.02 * r1; }   // ring
	else if (type == 4) { float b = floor(k / 9.0), y = 0.55 - 0.09 * rnd(b + seed); d = normalize(vec3(cos(b * 0.483 + seed), y * 1.6 - 0.45 + 0.5 * rnd(b * 3.1 + seed), sin(b * 0.483 + seed)) + 0.055 * (vec3(r1, r2, rnd(k + 0.5)) - 0.5)); life = 2.7; tail = 0.8; width = 0.9; tint = mix(tint, ember * 1.4, 0.6); v = 0.8 + 0.3 * r1; }      // palm
	else if (type == 5) { life = 3.6; fall = 4.0; v *= 0.8; }                                                         // glitter
	else if (type == 6) { life = 0.35; v *= 0.35; tint = vec3(dot(COLOR.rgb, vec3(0.6))); }                           // salute
	life *= 0.86 + 0.28 * r2; d *= v * R * DRAG;
	float t = max(a - s * min(tail, a), 0.0), dt = 0.02; vec3 at = (MODEL_MATRIX * vec4(0.0, 0.0, 0.0, 1.0)).xyz;
	vec4 p = PROJECTION_MATRIX * (VIEW_MATRIX * vec4(at + path(d, t, fall), 1.0)), q = PROJECTION_MATRIX * (VIEW_MATRIX * vec4(at + path(d, t + dt, fall), 1.0));
	vec2 px = VIEWPORT_SIZE * 0.5, along = (q.xy / q.w - p.xy / p.w) * px; along = length(along) > 1e-4 ? normalize(along) : vec2(0.0, 1.0);
	float real = width * PROJECTION_MATRIX[0][0] / p.w * px.x, w = max(real, 1.15);                                   // half width in pixels, thin ones dim instead
	p.xy += (vec2(-along.y, along.x) * side + along * (s < 0.01 ? 1.0 : 0.0)) * w / px * p.w;
	float u = a / life, burn = smoothstep(0.0, 0.03, a) * smoothstep(1.0, 0.62, u) * (1.0 - 0.45 * u);
	if (type == 5 && a > 0.7) burn *= rnd(floor(a * 13.0 + r1 * 13.0) + k * 3.7) > 0.72 ? 1.6 : 0.05;                  // single stars blink, never the picture as a whole
	if (type == 0 || type == 3) tint = mix(tint, tint.gbr, step(0.55, u) * step(0.6, fract(seed * 0.37)));             // some change colour on the way
	float back = pow(max(1.0 - s, 0.0), 1.7); vec3 light = mix(ember * 0.5, tint, clamp(back * 1.6 - 0.3, 0.0, 1.0)); light = mix(light, vec3(dot(tint, vec3(0.45))), smoothstep(0.30, 0.0, a));
	c = light * burn * back * COLOR.a * min(real / 0.55, 1.0) * (type == 2 || type == 4 ? 0.75 : 1.0);
	if (a <= 0.0 || u >= 1.0) p = vec4(2.0, 2.0, 2.0, 1.0);
	POSITION = p;
}
void fragment() { float e = 1.0 - side * side; ALBEDO = c * 8.0; ALPHA = e * 0.125; }
