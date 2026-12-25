shader_type spatial;
// A recorded actor: piece matrices (tracks) and, for bending parts, point positions (vat_p, vat_n), both by frame. Colours are square roots in COLOR.rgb, COLOR.a is the look.
render_mode cull_disabled, diffuse_burley;
uniform sampler2D tracks : filter_nearest, repeat_disable;
uniform sampler2D look : filter_nearest, repeat_disable;
uniform sampler2D vat_p : filter_nearest, repeat_disable;
uniform sampler2D vat_n : filter_nearest, repeat_disable;
uniform bool bends = false;
uniform int width = 2048;
uniform int rows = 1;
uniform float frame = 0.0;
uniform float gain = 1.0;        // strength of its own lamps
uniform float lamp = 1.0;
uniform vec4 paint = vec4(0.0);  // a = 1: replaces the main paint
global uniform float p992_wetness;
varying flat vec4 how;
varying flat vec3 glow;
varying vec3 colour;

mat4 piece(int p, int f) { return mat4(texelFetch(tracks, ivec2(p * 3, f), 0), texelFetch(tracks, ivec2(p * 3 + 1, f), 0), texelFetch(tracks, ivec2(p * 3 + 2, f), 0), vec4(0.0, 0.0, 0.0, 1.0)); }

void vertex() {
	int p = int(CUSTOM0.r * 255.0 + 0.5) + 256 * int(CUSTOM0.g * 255.0 + 0.5); int f = int(frame); float w = CUSTOM0.b > 0.5 ? 0.0 : fract(frame);
	mat4 a = piece(p, f); mat4 b = w > 0.002 ? piece(p, f + 1) : a;
	float la = dot(a[0].xyz, a[0].xyz) + dot(a[1].xyz, a[1].xyz); float lb = dot(b[0].xyz, b[0].xyz) + dot(b[1].xyz, b[1].xyz);
	bool whole = la > 1e-12 && lb > 1e-12; mat4 m = whole ? a * (1.0 - w) + b * w : a; if (!whole) w = 0.0;
	vec3 v = VERTEX; vec3 n = NORMAL;
	if (bends) {
		ivec2 at = ivec2(VERTEX_ID % width, VERTEX_ID / width);
		v = mix(texelFetch(vat_p, at + ivec2(0, f * rows), 0).xyz, texelFetch(vat_p, at + ivec2(0, (f + (w > 0.0 ? 1 : 0)) * rows), 0).xyz, w);
		n = mix(texelFetch(vat_n, at + ivec2(0, f * rows), 0).xyz, texelFetch(vat_n, at + ivec2(0, (f + (w > 0.0 ? 1 : 0)) * rows), 0).xyz, w) * 2.0 - 1.0;
	}
	VERTEX = (vec4(v, 1.0) * m).xyz; NORMAL = normalize((vec4(n, 0.0) * m).xyz + vec3(0.0, 1e-6, 0.0));
	int s = int(COLOR.a * 255.0 + 0.5); how = texelFetch(look, ivec2(s, 0), 0); glow = texelFetch(look, ivec2(s, f + 1), 0).rgb; colour = COLOR.rgb;
}

void fragment() {
	vec3 c = colour * colour;
	if (!FRONT_FACING) NORMAL = -NORMAL;
	float wet = p992_wetness * 0.5; ROUGHNESS = clamp(how.x * (1.0 - 0.4 * wet), 0.05, 1.0); METALLIC = how.y; ALBEDO = c * (1.0 - 0.25 * wet);
	if (how.z > 0.5 && how.z < 1.5) { ALBEDO = c * 0.06; ROUGHNESS = 0.05; SPECULAR = 0.6; }
	if (how.z > 1.5) ALBEDO = vec3(0.02);
	EMISSION = (how.z > 1.5 ? c * glow : glow) * gain * lamp;
}
