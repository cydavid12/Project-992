shader_type spatial;
render_mode cull_disabled, diffuse_burley, specular_schlick_ggx;
// Everything man-made on the beach, one material. COLOR.a: what it is (bake.py): 0 boards, 1 coral, 2 plain paint and steel, 3 cloth, 4 cement, 5 flag, 6 leaves.
// One texture read; relief only within 60 m (few pixels ever).
global uniform float p992_wetness;
global uniform float p992_time;
global uniform vec2 p992_wind;
uniform sampler2DArray t : filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec3 flag_c = vec3(0.10, 0.42, 0.12);
varying flat int kind;
void vertex() {
	kind = int(COLOR.a * 8.0);
	if (kind == 5) {                                    // the pole stands at UV.x = 0; the towers are turned by 0.16
		float s = length(p992_wind), k = UV.x, up = smoothstep(0.5, 7.0, s);
		vec2 d = s > 0.3 ? p992_wind / s : vec2(1.0, 0.0);
		VERTEX.xz += (d * mix(0.25, 0.97, up) - vec2(0.987, -0.159)) * k + vec2(-d.y, d.x) * sin(p992_time * (3.0 + s) - k * 6.0) * 0.13 * k * up;
		VERTEX.y -= k * mix(0.9, 0.12, up) + 0.04 * k * sin(p992_time * 5.0 - k * 4.0);
		NORMAL = vec3(-d.y, 0.0, d.x);
	} else if (kind == 6) {
		VERTEX.xz += p992_wind * 0.004 * COLOR.g * (0.6 + 0.8 * sin(p992_time * 2.2 + VERTEX.x * 0.7 + VERTEX.z * 0.4));
	}
}
void fragment() {
	vec3 n = normalize(NORMAL), c = kind == 5 ? flag_c : COLOR.rgb;
	vec2 uv = UV / 1.5;
	vec2 a = dFdx(uv), b = dFdy(uv);
	vec3 pa = dFdx(VERTEX), pb = dFdy(VERTEX);
	float layer = kind == 0 ? 1.0 : kind == 1 ? 0.0 : kind == 2 ? 2.0 : 3.0;
	vec4 m = kind == 6 ? vec4(0.5, 0.5, 0.5, 0.86) : textureGrad(t, vec3(uv, layer), a, b);
	c *= m.r * 2.0;
	if (VERTEX.z > -60.0 && kind < 5) {                  // tangent frame from the change of position across the picture
		vec3 r = cross(pb, n), s = cross(n, pa), T = r * a.x + s * b.x, B = r * a.y + s * b.y;
		float q = max(dot(T, T), dot(B, B));
		if (q > 1e-14) { vec2 e = (m.gb * 2.0 - 1.0) * (1.0 - smoothstep(30.0, 60.0, -VERTEX.z)); n = normalize(n + (T * e.x + B * e.y) * inversesqrt(q)); }
	}
	float soak = kind == 2 || kind == 5 ? 0.12 : 0.42;
	ALBEDO = clamp(c, 0.0, 0.9) * (1.0 - soak * p992_wetness);
	ROUGHNESS = mix(m.a, kind == 6 ? 0.6 : 0.32, p992_wetness * 0.8);
	SPECULAR = kind == 6 ? 0.25 : 0.5;
	METALLIC = 0.0;
	NORMAL = n;
}
