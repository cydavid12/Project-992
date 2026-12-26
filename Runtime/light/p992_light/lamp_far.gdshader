shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled, fog_disabled;   // unshaded: the light goes out as ALBEDO, already exposed (`level`). Shaded, each pixel of these big quads computed all lamps around it, for nothing.
// Light pool on the ground (head = false) or the glare round the glass of a lamp (head = true).
uniform bool head = false;
uniform vec3 color = vec3(1.0);
uniform float nits = 10.0;
uniform float level = 1.0;                      // on .. off, times what turns nits into picture values
uniform vec4 beam = vec4(0.309, 2.4, 3.5, 3.4);   // cosine of the cone, its flatness, half width of the pool and reach of the lamp in lamp heights
uniform float near_m = 100.0;
uniform float near_full_m = 150.0;
uniform float far_m = 1400.0;
varying flat vec4 v;                            // fade, half width of the halo m, width of its core m, strength of the halo
void vertex() {
	vec3 w = (MODEL_MATRIX * vec4(0.0, 0.0, 0.0, 1.0)).xyz;
	float dist = distance(w, CAMERA_POSITION_WORLD);
	v = vec4(smoothstep(near_m, near_full_m, dist) * (1.0 - smoothstep(far_m * 0.8, far_m, dist)), 1.3, 0.16, 1.0);
	if (head) {   // faces the eye. Glare is the lamp's light spread by lens and air: it shrinks with the square of the distance, only the point itself stays at least a pixel wide
		vec3 c = (VIEW_MATRIX * vec4(w, 1.0)).xyz;
		float px = dist * 2.0 / (abs(PROJECTION_MATRIX[1][1]) * VIEWPORT_SIZE.y);
		v.z = max(0.16, 0.9 * px);
		v.y = max(1.3, 3.2 * v.z);
		v.w = min(1.0, pow(90.0 / dist, 2.0));
		VERTEX = (inverse(MODELVIEW_MATRIX) * vec4(c + vec3((UV - 0.5) * vec2(1.0, -1.0) * 2.0 * v.y, 0.25), 1.0)).xyz;
	}
	if (v.x <= 0.002) VERTEX = vec3(0.0);          // near ones are real lights: no area, no pixels
}
void fragment() {
	vec2 q = UV * 2.0 - 1.0;
	float shape;
	if (head) {
		float r = length(q) * v.y, d = r / v.z;
		shape = (exp(-d * d) + 0.10 * v.w * exp(-r * 3.85)) * smoothstep(1.0, 0.6, length(q));
	} else {   // the same beam as the near spot lights: candela(angle) * cos^3 * the engine's fall to nothing at the reach
		float mu = 1.0 / sqrt(1.0 + dot(q, q) * beam.z * beam.z), rim = clamp((1.0 - mu) / (1.0 - beam.x), 0.0, 1.0);
		float n = 1.0 / (mu * beam.w); n *= n; n = max(1.0 - n * n, 0.0);
		shape = (1.0 - pow(rim, beam.y)) * mu * mu * mu * n * n * (1.0 - smoothstep(0.7, 1.0, length(q)));
	}
	// What is added is ALBEDO * ALPHA. ALPHA itself stays small on purpose: it also piles up in the mask that tells FSR 2 and MetalFX to ignore the past.
	// At 1.0 a pool of 66 m switched the anti-aliasing off on the whole street under it. A pool lies still on the road; a halo stands in front of what moves behind it.
	float a = head ? 0.25 : 0.015625;
	ALBEDO = color * nits * level * v.x * shape / a;
	ALPHA = a;
}
