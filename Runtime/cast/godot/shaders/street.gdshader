shader_type spatial;
// Everything that stands at an event, one material: colour in COLOR (square roots), COLOR.a = how far the wind moves that point; UV = roughness, metal; UV2 = own light in cd/m2, 1 = only at night.
// No texture reads. Dirt and wear come from two octaves of value noise, only within 30 m.
render_mode cull_disabled, diffuse_burley;      // the engine itself turns the normal of a back face
global uniform float p992_night;
global uniform float p992_wetness;
global uniform vec2 p992_wind;
uniform float power = 1.0;
varying vec3 at;
varying vec3 up;
float h(vec3 p) { p = fract(p * vec3(0.1031, 0.1030, 0.0973)); p += dot(p, p.yxz + 33.33); return fract((p.x + p.y) * p.z); }
float n3(vec3 p) { vec3 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f); return mix(mix(mix(h(i), h(i + vec3(1, 0, 0)), f.x), mix(h(i + vec3(0, 1, 0)), h(i + vec3(1, 1, 0)), f.x), f.y), mix(mix(h(i + vec3(0, 0, 1)), h(i + vec3(1, 0, 1)), f.x), mix(h(i + vec3(0, 1, 1)), h(i + vec3(1, 1, 1)), f.x), f.y), f.z); }
void vertex() {
	at = VERTEX; up = NORMAL;
	if (COLOR.a > 0.01) { float w = min(length(p992_wind), 14.0); float t = TIME * (1.1 + 0.25 * w); vec3 o = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; float s = COLOR.a * (0.012 + 0.012 * w); VERTEX += NORMAL * s * (sin(t * 2.1 + VERTEX.x * 2.3 + VERTEX.y * 1.7) + 0.5 * sin(t * 4.3 + VERTEX.z * 5.1 + VERTEX.y * 3.0)) + vec3(p992_wind.x, 0.0, p992_wind.y) * COLOR.a * 0.006 * sin(t + VERTEX.x); }
}
void fragment() {
	vec3 c = COLOR.rgb * COLOR.rgb; float r = UV.x; float near = clamp(1.0 - length(VERTEX) / 30.0, 0.0, 1.0);
	if (near > 0.0) { float d = n3(at * 5.0) * 0.65 + n3(at * 23.0) * 0.35; c *= 1.0 + (d - 0.55) * 0.35 * near; r = clamp(r + (d - 0.5) * 0.22 * near, 0.04, 1.0); }
	c *= mix(0.80, 1.0, smoothstep(0.0, 0.35, at.y));                                // dust and shade at the foot
	float wet = p992_wetness * clamp(up.y * 0.6 + 0.5, 0.0, 1.0);
	ALBEDO = c * (1.0 - 0.3 * wet * (1.0 - UV.y)); ROUGHNESS = mix(r, r * 0.45, wet); METALLIC = UV.y; SPECULAR = 0.45;
	EMISSION = COLOR.rgb * COLOR.rgb * UV2.x * mix(1.0, p992_night, UV2.y) * power;
	if (COLOR.a > 0.01) BACKLIGHT = c * 0.45;                                          // cloth lets the sun through
}
