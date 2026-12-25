// Shared by every opaque car surface. Textures hold the clean car (baked from the Cycles materials); use, water and snow are added here,
// after the same rules as P992_Residue in Vehicle/materials_nodes.py. COLOR: r material number, g porosity, b standing dirt, a rest height / 1.4 m.
uniform sampler2D t_color : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D t_orm : hint_default_white, filter_linear_mipmap_anisotropic, repeat_disable;
uniform float car_wet = 0.0;
uniform float car_dirt = 0.0;
uniform float car_snow = 0.0;
uniform bool turning = false;         // wheels: thrown clean of snow and standing drops, evenly wet
uniform vec3 dust_color = vec3(0.115, 0.098, 0.078);
uniform mat3 body_up = mat3(1.0);      // mesh to world, for "which way is up"
varying vec3 v_pos;
varying flat int v_id;        // whole number per triangle: interpolated, it can leave the table on sliver triangles
varying vec3 v_nrm;

float h13(vec3 p) { p = fract(p * vec3(0.1031, 0.1030, 0.0973)); p += dot(p, p.yzx + 33.33); return fract((p.x + p.y) * p.z); }
vec3 h33(vec3 p) { p = fract(p * vec3(0.1031, 0.1030, 0.0973)); p += dot(p, p.yxz + 33.33); return fract((p.xxy + p.yxx) * p.zyx); }
float vnoise(vec3 p) {
	vec3 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
	return mix(mix(mix(h13(i), h13(i + vec3(1, 0, 0)), f.x), mix(h13(i + vec3(0, 1, 0)), h13(i + vec3(1, 1, 0)), f.x), f.y),
		mix(mix(h13(i + vec3(0, 0, 1)), h13(i + vec3(1, 0, 1)), f.x), mix(h13(i + vec3(0, 1, 1)), h13(i + vec3(1, 1, 1)), f.x), f.y), f.z); }
float fbm(vec3 p) { return vnoise(p) * 0.55 + vnoise(p * 2.07 + 3.1) * 0.29 + vnoise(p * 4.3 + 7.7) * 0.16; }
// 1 while a detail of the given size (metres) is larger than about two pixels, 0 when it would flicker.
float shows(float size, float px) { return smoothstep(0.35, 1.2, size / max(px, 1e-6)); }

struct Skin { vec3 color; float rough; float metal; float ao; float coat; float coat_rough; vec3 lean; vec3 coat_lean; float dry; };

// lean: tilt of the normal in mesh space.
void weather(inout Skin s, vec4 mark, vec3 p, vec3 n, float px) {
	float up = normalize(body_up * n).y; float h = mark.a * 1.4;
	float dirt = clamp(mark.b * 0.8 + car_dirt, 0.0, 1.0);
	float mott = smoothstep(0.25, 0.7, fbm(p * 7.0)) * 0.65 + 0.35; float fine = mix(0.65, 1.2, mix(0.5, vnoise(p * 160.0), shows(0.006, px)));
	float dust = (mix(1.0, 0.18, smoothstep(0.12, 0.85, h)) + 0.25 * smoothstep(0.5, 1.0, up)) * mott * fine;
	float dm = clamp(dirt * dust, 0.0, 1.0);
	float sm = 0.0;
	if (car_snow > 0.001 && !turning) sm = smoothstep(0.30, 0.42, (smoothstep(0.15, 0.85, up) + (fbm(p * 18.0) - 0.5) * 0.9) * car_snow);
	s.dry = (1.0 - dm) * (1.0 - sm);
	vec3 c = mix(s.color, s.color * 0.55, car_wet * mark.g);
	c = mix(c, mix(dust_color, dust_color * 0.39, car_wet), dm);
	s.metal *= s.dry;
	float film = car_wet * mix(1.0, 0.55, dm); float grain = smoothstep(0.22, 0.5, s.rough) * (1.0 - smoothstep(0.7, 1.0, s.coat));       // lacquer stays a sharp mirror under water, moulded grain does not
	s.coat = mix(mix(s.coat * (1.0 - dm), 1.0, film), 0.0, sm); s.coat_rough = mix(s.coat_rough, turning ? 0.38 : mix(0.03, 0.32, grain), film);
	float r = mix(s.rough, s.rough * 0.6, car_wet * mark.g); r = mix(r, 0.82, dm); s.rough = mix(r, 0.55, sm);
	if (car_wet > 0.01 && !turning) {     // standing drops on level parts, runs on the sides; both lean the reflection and darken their rim
		vec3 w = p + (h33(floor(p * 260.0)) - 0.5) * 0.0004; vec3 tilt = vec3(0.0);
		for (int k = 0; k < 2; k++) {
			float sc = k == 0 ? 150.0 : 380.0; vec3 q = w * sc; q.y *= mix(0.30, 1.0, smoothstep(0.2, 0.7, abs(up))); vec3 c0 = floor(q); vec3 o = fract(q) - 0.5 - (h33(c0) - 0.5) * 0.35;
			float rad = mix(0.12, 0.40, h13(c0 + 9.0)); float d = length(o); float in_drop = (1.0 - smoothstep(rad * 0.8, rad, d)) * step(0.35, h13(c0 + 4.0));
			tilt += o / rad * in_drop * shows(0.7 / sc, px) * (k == 0 ? 1.0 : 0.7);
		}
		s.coat_lean += tilt * 0.85 * car_wet; s.lean -= tilt * 0.40 * car_wet; c *= 1.0 - 0.45 * min(pow(length(tilt), 3.0), 1.0) * car_wet;
	}
	s.color = mix(c, vec3(0.80, 0.84, 0.88), sm); s.ao = mix(s.ao, 1.0, sm * 0.3);
}
