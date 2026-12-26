// Shared by every opaque car surface. Textures hold the clean car (baked from the Cycles materials); use, water and snow are added here,
// after the same rules as P992_Residue in Vehicle/materials_nodes.py. COLOR: r material number, g porosity, b standing dirt, a rest height / 1.4 m.
uniform sampler2D t_color : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D t_orm : hint_default_white, filter_linear_mipmap_anisotropic, repeat_disable;
uniform float car_wet = 0.0;
uniform float car_rain = 0.0;
uniform float car_dirt = 0.0;
uniform float car_snow = 0.0;
uniform bool turning = false;         // wheels: thrown clean of snow and standing drops, evenly wet
uniform vec3 dust_color = vec3(0.115, 0.098, 0.078);
global uniform float p992_time;
uniform mat3 body_up = mat3(1.0);      // mesh to world, for "which way is up"
uniform sampler2D t_pass : filter_nearest;      // no_ssr.gd: red 0 in the pass before the picture, 1 while it is drawn; green the width of that view
uniform bool two_pass = false;
varying vec3 v_pos;
varying flat int v_id;        // whole number per triangle: interpolated, it can leave the table on sliver triangles
varying vec3 v_nrm;

// 1 in the pass that only fills depth, normals and roughness for the screen effects.
float before_picture(float width) { if (!two_pass) return 0.0; vec2 now = texelFetch(t_pass, ivec2(0), 0).rg; return now.r < 0.5 && abs(now.g - width) < 0.5 ? 1.0 : 0.0; }

float h13(vec3 p) { p = fract(p * vec3(0.1031, 0.1030, 0.0973)); p += dot(p, p.yzx + 33.33); return fract((p.x + p.y) * p.z); }
vec3 h33(vec3 p) { p = fract(p * vec3(0.1031, 0.1030, 0.0973)); p += dot(p, p.yxz + 33.33); return fract((p.xxy + p.yxx) * p.zyx); }
float vnoise(vec3 p) {
	vec3 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
	return mix(mix(mix(h13(i), h13(i + vec3(1, 0, 0)), f.x), mix(h13(i + vec3(0, 1, 0)), h13(i + vec3(1, 1, 0)), f.x), f.y),
		mix(mix(h13(i + vec3(0, 0, 1)), h13(i + vec3(1, 0, 1)), f.x), mix(h13(i + vec3(0, 1, 1)), h13(i + vec3(1, 1, 1)), f.x), f.y), f.z); }
float fbm(vec3 p) { return vnoise(p) * 0.55 + vnoise(p * 2.07 + 3.1) * 0.29 + vnoise(p * 4.3 + 7.7) * 0.16; }
// 1 while a detail of the given size (metres) is larger than about two pixels, 0 when it would flicker.
float shows(float size, float px) { return smoothstep(0.35, 1.2, size / max(px, 1e-6)); }

struct Skin { vec3 color; float rough; float metal; float ao; float coat; float coat_rough; vec3 lean; vec3 coat_lean; float dry; float bead; vec3 bead_lean; float fuzz; };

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
	s.bead = 0.0; s.bead_lean = vec3(0.0); s.fuzz = 0.0;
	if (car_wet > 0.01 && !turning) {
		// Water beads on lacquer: domes of 4 to 9 mm on level parts, longer ones on the sides, and there a few that run down. Each is a small lens with its own reflection; one too small for the picture only blurs the gloss.
		float side = 1.0 - smoothstep(0.35, 0.75, abs(up)); float big = shows(0.0060, px), little = shows(0.0032, px); vec3 lean = vec3(0.0); float cover = 0.0;
		vec3 an = abs(n); vec3 U = an.x > max(an.y, an.z) ? vec3(0.0, 0.0, 1.0) : vec3(1.0, 0.0, 0.0), V = an.y > 0.62 ? vec3(0.0, 0.0, 1.0) : vec3(0.0, 1.0, 0.0); vec2 w = vec2(dot(p, U), dot(p, V)); if (an.y > 0.62) w = vec2(p.x, p.z);
		if (an.y > 0.62) U = vec3(1.0, 0.0, 0.0);
		w += (vec2(vnoise(p * 60.0), vnoise(p * 60.0 + 7.0)) - 0.5) * 0.006;         // no rows
		for (int k = 0; k < 3; k++) {
			float seen = k == 0 ? little : big; if (seen < 0.01 || k == 2 && side < 0.01) continue;
			vec2 q = w * (k == 0 ? 230.0 : k == 1 ? 95.0 : 42.0); q.y *= k == 2 ? 0.30 : mix(1.0, 0.66, side);
			if (k == 2) { float col = floor(q.x); q.y += h13(vec3(col, 3.0, 1.0)) * 20.0 + p992_time * (0.25 + 1.2 * h13(vec3(col, 7.0, 2.0))) * smoothstep(0.0, 0.05, car_rain); }
			vec3 h = h33(vec3(floor(q), float(k) + 5.0)); if (h.x > (k == 0 ? 0.42 : k == 1 ? 0.38 : 0.12 * side) * min(car_wet * 1.6, 1.0)) continue;
			float rad = mix(0.14, 0.40, h.x * h.y * 2.4 + 0.1 * h.z); vec2 o = fract(q) - 0.5 - (h.yz - 0.5) * (1.0 - 2.0 * min(rad, 0.45)); if (k == 2) { o.y /= 1.0 + 1.6 * step(0.0, o.y); rad = min(rad, 0.2); }
			float d = length(o) / rad; if (d > 1.0) continue;
			lean = (U * o.x + V * o.y) / rad * seen; cover = smoothstep(1.0, 0.82, d) * seen;
		}
		s.bead = cover * smoothstep(0.02, 0.2, car_wet); s.bead_lean = lean * 0.8; s.coat_lean += s.bead_lean * s.bead * 0.9; s.fuzz = car_wet * (1.0 - big);
		float rim = dot(lean, lean); c *= 1.0 - s.bead * mix(0.10, 0.55, rim * rim);        // light that enters near the edge is bent away
	}
	s.color = mix(c, vec3(0.80, 0.84, 0.88), sm); s.ao = mix(s.ao, 1.0, sm * 0.3);
}
