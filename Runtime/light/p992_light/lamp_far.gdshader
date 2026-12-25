shader_type spatial;
render_mode blend_add, depth_draw_never, cull_disabled, shadows_disabled, fog_disabled, ambient_light_disabled, specular_disabled;   // not unshaded: Godot drops EMISSION there
// Light pool on the ground (head = false) or the glowing glass of a lamp (head = true). EMISSION is in nits when physical units are on.
uniform bool head = false;
uniform vec3 color = vec3(1.0);
uniform float nits = 10.0;
uniform float level = 1.0;
uniform vec3 beam = vec3(0.309, 2.4, 3.5);   // cosine of the cone, its flatness, half width of the pool in lamp heights
uniform float near_m = 100.0;
uniform float near_full_m = 150.0;
uniform float far_m = 1400.0;
uniform float air = 0.0;            // extinction per metre: these layers are drawn after the air pass, so they fade in haze and fog by themselves
varying float dist;
varying float murk;                 // 0 clear .. 1 fog
void vertex() {
	vec3 w = (MODEL_MATRIX * vec4(0.0, 0.0, 0.0, 1.0)).xyz;
	dist = distance(w, CAMERA_POSITION_WORLD);
	murk = smoothstep(4e-4, 5e-3, air);
	if (head) {   // faces the eye, and never shrinks below a few pixels: the far street stays a string of lights
		vec3 c = (VIEW_MATRIX * vec4(w, 1.0)).xyz;
		float g = clamp(dist / 160.0, 1.0, 4.0);
		VERTEX = (inverse(MODELVIEW_MATRIX) * vec4(c + vec3((UV - 0.5) * vec2(1.0, -1.0) * 2.6 * g * (1.0 + 1.5 * murk), 0.25), 1.0)).xyz;
	}
}
void fragment() {
	float fade = smoothstep(near_m, near_full_m, dist) * (1.0 - smoothstep(far_m * 0.8, far_m, dist));
	vec2 q = UV * 2.0 - 1.0;
	float shape;
	if (head) { float r = length(q) * (1.0 + 1.5 * murk); shape = (exp(-r * r * 38.0) + mix(0.10 * exp(-r * 5.0), 0.16 * exp(-r * 2.6), murk))   // fog hangs a wide soft ball of light on every lamp
			 * smoothstep(1.0, 0.6, length(q)); }
	else {   // the same beam as the near spot lights: candela(angle) * cos^3
		float mu = 1.0 / sqrt(1.0 + dot(q, q) * beam.z * beam.z), rim = clamp((1.0 - mu) / (1.0 - beam.x), 0.0, 1.0);
		shape = (1.0 - pow(rim, beam.y)) * mu * mu * mu * (1.0 - smoothstep(0.7, 1.0, length(q)));
	}
	ALBEDO = vec3(0.0);
	SPECULAR = 0.0;
	// What is added is EMISSION * ALPHA. ALPHA itself stays small on purpose: it also piles up in the mask that tells FSR 2 and MetalFX to ignore the past.
	// At 1.0 a pool of 66 m switched the anti-aliasing off on the whole street under it. A pool lies still on the road; a halo stands in front of what moves behind it.
	float a = head ? 0.25 : 0.015625;
	EMISSION = color * nits * level * fade * shape * exp(-dist * air) / a;
	ALPHA = a;
}
