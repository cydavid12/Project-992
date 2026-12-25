shader_type spatial;
// One light of a drone show. The whole flight is worked out here, so the show costs the processor nothing: MODEL = place in the figure,
// CUSTOM.xyz = the way from there back to where it comes from (metres), CUSTOM.w = 0..1 by chance, COLOR = lamp.
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled, fog_disabled;
uniform float rise = 0.0;       // 0 where they come from .. 1 in the figure
uniform float dark = 0.25;      // lamp on the way, as a share
uniform float power = 1.0;
uniform float clock = 0.0;
uniform float gust = 0.0;       // metres of sway
varying flat vec3 c;
void vertex() {
	float w = INSTANCE_CUSTOM.w; float k = smoothstep(0.0, 1.0, clamp(rise * 1.6 - w * 0.6, 0.0, 1.0));      // not all at once
	vec3 p = MODEL_MATRIX[3].xyz + INSTANCE_CUSTOM.xyz * (1.0 - k);
	vec3 sway = vec3(sin(clock * 0.9 + w * 40.0), sin(clock * 0.7 + w * 71.0), sin(clock * 0.8 + w * 23.0)) * gust;
	vec4 o = VIEW_MATRIX * vec4(p + sway, 1.0); float size = 1.1;
	float least = -o.z * 2.2 / (VIEWPORT_SIZE.x * PROJECTION_MATRIX[0][0]); float s = max(size, least);      // never under about a pixel: it dims instead of flickering
	float wave = 0.82 + 0.18 * sin(clock * 1.6 - (MODEL_MATRIX[3].x + MODEL_MATRIX[3].z) * 0.03);
	c = COLOR.rgb * power * wave * mix(dark, 1.0, k) * (size * size) / (s * s);
	POSITION = PROJECTION_MATRIX * (o + vec4(VERTEX.xy * s, 0.0, 0.0));
}
void fragment() { float d = length(UV - 0.5) * 2.0; ALBEDO = c * (exp(-d * d * 5.0) * smoothstep(1.0, 0.8, d)); }
