shader_type sky;
render_mode use_half_res_pass;
uniform sampler2D view_table : filter_linear, repeat_disable;
uniform vec3 sun_dir = vec3(0.0, 1.0, 0.0);
uniform vec3 moon_dir = vec3(0.0, -1.0, 0.0);
uniform vec3 sun_colour = vec3(1.0);
uniform float moon_lit = 0.5;
uniform float sun_power = 20.0;
uniform float cloud_cover = 0.3;
uniform float cloud_grey = 0.0;
uniform vec2 cloud_shift = vec2(0.0);
uniform float city_glow = 0.0;
uniform float star_turn = 0.0;

float hash(vec2 p) { p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
float noise(vec2 p) {
	vec2 i = floor(p); vec2 f = fract(p); f = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
	return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y);
}
float fbm(vec2 p, int n) { float a = 0.5; float s = 0.0; for (int i = 0; i < n; i++) { s += a * noise(p); p = mat2(vec2(0.8, 0.6), vec2(-0.6, 0.8)) * p * 2.03 + 17.1; a *= 0.5; } return s; }

vec3 clear_sky(vec3 d) {
	vec2 a = normalize(d.xz + 1e-6); vec2 b = normalize(sun_dir.xz + 1e-6);
	float az = acos(clamp(dot(a, b), -1.0, 1.0)) / PI; float el = asin(clamp(d.y, -1.0, 1.0)) / (PI * 0.5);
	return textureLod(view_table, vec2(az, 0.5 - 0.5 * sign(el) * sqrt(abs(el))), 0.0).rgb * sun_power;
}

float cover(vec2 p, int n) {
	float w = fbm(p * 0.35 + 3.7, 3); float t = 1.0 - cloud_cover;
	return smoothstep(t * 0.72, t * 0.72 + 0.28, fbm(p + w, n) * 0.75 + w * 0.42);
}

void sky() {
	vec3 d = EYEDIR; vec3 c = clear_sky(d);
	if (AT_HALF_RES_PASS || AT_CUBEMAP_PASS) {
		// Cloud layer at about 1.6 km on a curved shell; density toward the sun gives the shading.
		COLOR = vec3(0.0); ALPHA = 0.0;
		if (d.y > 0.004 && cloud_cover > 0.01) {
			float t = 1.6 / (d.y + 0.035); vec2 p = d.xz * t * 0.55 + cloud_shift; int n = AT_CUBEMAP_PASS ? 4 : 6;
			float a = cover(p, n);
			vec2 s = sun_dir.xz / max(sun_dir.y + 0.35, 0.15) * 0.09;
			float shade = exp(-1.7 * (cover(p + s, 4) + 0.6 * cover(p + s * 2.4, 3)));
			float mu = max(dot(d, sun_dir), 0.0);
			vec3 amb = clear_sky(vec3(d.x, max(d.y, 0.25), d.z)) * 0.85 + clear_sky(vec3(0.0, 1.0, 0.0)) * 0.6;
			vec3 lit = sun_colour * sun_power * (0.115 * shade * (1.0 + 3.0 * pow(mu, 12.0)) + 0.012) * smoothstep(-0.08, 0.04, sun_dir.y);
			vec3 col = mix(lit + amb, vec3(dot(amb, vec3(0.33))) * 0.75, cloud_grey) + vec3(1.0, 0.74, 0.52) * city_glow * 0.0035;
			float haze = exp(-t * 0.028); ALPHA = a * haze * smoothstep(0.004, 0.05, d.y); COLOR = col;
		}
	}
	if (!AT_HALF_RES_PASS) {
	// Blue of deep twilight: light scattered several times high up, which the table leaves out. Set by eye, not computed.
	c += vec3(0.20, 0.36, 1.0) * 0.011 * smoothstep(-0.03, -0.11, sun_dir.y) * smoothstep(-0.30, -0.14, sun_dir.y) * (0.35 + 0.65 * max(d.y, 0.0));
	vec4 cloud = AT_CUBEMAP_PASS ? vec4(COLOR, ALPHA) : HALF_RES_COLOR;
	if (!AT_CUBEMAP_PASS) {
		float night = smoothstep(-0.05, -0.2, sun_dir.y);
		if (night > 0.0 && d.y > 0.0) {
			mat2 r = mat2(vec2(cos(star_turn), -sin(star_turn)), vec2(sin(star_turn), cos(star_turn)));
			vec3 q = d; q.xz = r * q.xz; vec2 uv = q.xz / (1.0 + q.y) * 210.0; vec2 id = floor(uv);
			float h = hash(id); vec2 o = vec2(hash(id + 7.0), hash(id + 13.0)) * 0.6 + 0.2;
			c += vec3(1.0, 0.95, 0.9) * step(0.985, h) * smoothstep(0.16, 0.0, length(fract(uv) - o)) * (h - 0.984) * 1.6 * night * smoothstep(0.0, 0.25, d.y) * (1.0 - 0.8 * city_glow);
		}
		// Discs: 0.53 degrees across, limb darkened. The sun disc is held below its true radiance so glow stays stable.
		float ang = acos(clamp(dot(d, sun_dir), -1.0, 1.0)); float x = ang / 0.00465;
		if (x < 1.0 && d.y > -0.01) { c += sun_colour * sun_power * 400.0 * (0.4 + 0.6 * sqrt(1.0 - x * x)); }
		vec3 mr = normalize(cross(moon_dir, vec3(0.0, 1.0, 0.0))); vec3 mu = cross(mr, moon_dir);
		vec2 m = vec2(dot(d, mr), dot(d, mu)) / 0.0046;
		if (dot(d, moon_dir) > 0.0 && dot(m, m) < 1.0) {
			vec3 n = vec3(m, sqrt(1.0 - dot(m, m))); float ph = acos(1.0 - 2.0 * moon_lit);
			c += vec3(0.95, 0.93, 0.88) * 0.25 * max(dot(n, vec3(sin(ph), 0.0, -cos(ph))), 0.0) * (0.75 + 0.4 * fbm(m * 2.6 + 4.0, 4)) * smoothstep(-0.01, 0.05, d.y);
		}
	}
	c += vec3(1.0, 0.74, 0.52) * city_glow * 0.0022 * exp(-max(d.y, 0.0) * 5.0);
	COLOR = mix(c, cloud.rgb, cloud.a);
	}
}
