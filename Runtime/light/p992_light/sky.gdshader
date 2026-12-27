shader_type sky;
render_mode use_debanding;
// Works in kcd/m2 and applies the camera exposure itself (see light_rig.gd, `norm`).
uniform sampler2D sky_lut : filter_linear, repeat_enable;
uniform sampler2D trans_lut : filter_linear, repeat_disable;
uniform sampler2D map_a : filter_linear, repeat_disable;
uniform sampler2D map_b : filter_linear, repeat_disable;
uniform sampler2D star_grid : filter_nearest, repeat_disable;
uniform float probe_px = 0.0025;   // pixels wider than this belong to a reflection probe; larger when the picture itself is small (light_rig.gd)
uniform float exposure = 0.03;    // kcd/m2 to picture value
uniform float map_mix = 0.0;
uniform vec4 shift_a;   // metres the camera moved against the clouds since map a was taken (x, z), its heading, reference height above the camera
uniform vec4 shift_b;
uniform vec3 sun_dir;
uniform float sun_klux = 0.0;     // above the air
uniform vec3 moon_dir;
uniform float moon_klux = 0.0;
uniform float cam_height = 10.0;
uniform mat3 star_basis;
uniform float star_gain = 1.0;    // 1 = real brightness
uniform float has_clouds = 1.0;
uniform vec4 glow[4];             // azimuth, half width, strength kcd/m2, unused
uniform vec3 glow_color[4];
uniform vec4 night_blue = vec4(0.36, 0.50, 0.92, 0.17);   // colour of the city's light once it has come down from high air, and its share of the glow at the horizon; w = 0: the old flat sheet
uniform vec4 unlit_low = vec4(1.0, 1.0, 1.0, 0.0);    // the sky as light on things after dark: colour of its light from near the horizon, w = how far it takes that colour (0 = the sky's own)
uniform vec3 unlit_high = vec3(1.0);
uniform vec3 show_filter = vec3(1.0);   // before the sky one sees, not before its light: a photographer's graduated filter, sky and street in one exposure
uniform vec4 show = vec4(0.0, 1.0, 1.0, 0.0);   // x: how much the brightest parts are held back so that they keep their colour, y: strength of colour, z: the sky as light on things after dark, w: the red band over the place where the sun has set (dust and sea salt near the ground, which this air holds grey)
uniform vec3 flash = vec3(0.0);   // lightning inside the cloud, kcd/m2
uniform vec4 flash_dir;           // direction, width

vec3 sky_at(float az, float el) {
	float x = sign(el) * sqrt(abs(el) / (PI * 0.5)), rows = float(textureSize(sky_lut, 0).y);
	float v = clamp((x + 0.4) / 1.4, 0.0, 1.0);
	return textureLod(sky_lut, vec2(az / TAU, (v * (rows - 1.0) + 0.5) / rows), 0.0).rgb;
}
vec3 to_space(float mu) {
	vec2 u = vec2((sign(mu) * sqrt(abs(mu)) + 1.0) * 0.5, sqrt(clamp(cam_height / 100000.0, 0.0, 1.0))), s = vec2(textureSize(trans_lut, 0));
	return textureLod(trans_lut, (u * (s - 1.0) + 0.5) / s, 0.0).rgb;
}
vec4 cloud_at(sampler2D m, vec4 sh, vec3 d) {
	vec3 q = normalize(d * (sh.w / max(d.y, 0.015)) + vec3(sh.x, 0.0, sh.y));
	float el = asin(clamp(q.y, 0.0, 1.0)), a = atan(q.x, -q.z) - sh.z;
	a = a - TAU * floor(a / TAU + 0.5);
	float t = a * 4.0 / PI;           // solve x + 3x^3 = t (one real root)
	float k = sqrt(t * t * 0.25 / 9.0 + 1.0 / 729.0), u = t / 6.0;
	float x = pow(k + abs(u), 1.0 / 3.0) - pow(max(k - abs(u), 0.0), 1.0 / 3.0);
	x *= sign(t);
	vec2 s = vec2(textureSize(m, 0)), uv = vec2(x * 0.5 + 0.5, sqrt(el / (PI * 0.5)));
	return textureLod(m, clamp(uv, 0.5 / s, 1.0 - 0.5 / s), 0.0);
}
vec3 star_light(vec3 d, float px) {
	vec3 e = normalize(star_basis * d), q = e / (abs(e.x) + abs(e.y) + abs(e.z)), sum = vec3(0.0);
	vec2 u = q.z >= 0.0 ? q.xy : (1.0 - abs(q.yx)) * vec2(q.x >= 0.0 ? 1.0 : -1.0, q.y >= 0.0 ? 1.0 : -1.0);
	vec2 N = vec2(textureSize(star_grid, 0)), g = (u * 0.5 + 0.5) * N;
	for (int k = 0; k < 9; k++) {
		vec2 c = floor(g) + vec2(float(k % 3) - 1.0, float(k / 3) - 1.0);
		vec4 s = texelFetch(star_grid, ivec2(clamp(c, vec2(0.0), N - 1.0)), 0);
		if (s.z <= 0.0) continue;
		vec2 o = (c + s.xy) / N * 2.0 - 1.0;
		vec3 v = vec3(o, 1.0 - abs(o.x) - abs(o.y));
		if (v.z < 0.0) v.xy = (1.0 - abs(v.yx)) * vec2(v.x >= 0.0 ? 1.0 : -1.0, v.y >= 0.0 ? 1.0 : -1.0);
		vec3 w = normalize(v) - e;
		// A magnitude 0 star gives 2.54e-6 lux; spread over a disc of about one pixel.
		vec3 tint = mix(vec3(0.75, 0.86, 1.25), vec3(1.25, 0.95, 0.62), clamp((s.w + 0.2) / 1.6, 0.0, 1.0));
		sum += tint * s.z * 2.54e-9 * exp(-dot(w, w) / (px * px)) / (PI * px * px);
	}
	// Milky Way: about 1e-3 cd/m2 in the bright part, broken by dust.
	const vec3 pole = vec3(-0.8677, -0.1981, 0.4560), core = vec3(-0.0549, -0.8734, -0.4839);
	float b = asin(clamp(dot(e, pole), -1.0, 1.0)), c = dot(e, core), nz = sin(e.x * 17.0 + 3.0 * sin(e.y * 11.0)) * sin(e.y * 23.0 + 2.0 * sin(e.z * 13.0)) * 0.5 + 0.5;
	float band = exp(-b * b / (0.018 + 0.02 * smoothstep(0.3, 1.0, c))) * (0.25 + 0.75 * smoothstep(-0.6, 1.0, c));
	band *= 1.0 - 0.75 * exp(-b * b / 0.0022) * nz;
	return sum + vec3(0.95, 0.97, 1.05) * band * 6e-7 * (0.7 + 0.6 * nz);
}

// A flash lights the cloud from inside: brightest round its place, broken by the cloud's own lumps. Not in reflection maps: they are drawn over many frames and would keep it.
vec3 flashed(vec3 d, float clear) {
	float r = acos(clamp(dot(d, flash_dir.xyz), -1.0, 1.0)) / max(flash_dir.w, 0.01); vec2 p = d.xz / max(d.y + 0.10, 0.06); float n = 0.0, a = 0.5;
	for (int i = 0; i < 4; i++) { n += a * (sin(p.x * 1.9 + 1.3 * sin(p.y * 1.3 + float(i))) * sin(p.y * 2.1 + 1.1 * sin(p.x * 1.7)) * 0.5 + 0.5); p = mat2(vec2(1.5, 1.2), vec2(-1.2, 1.5)) * p; a *= 0.55; }
	return flash * (1.0 - clear) * (exp(-r * r) + 0.10 * exp(-r * 0.7)) * mix(0.35, 1.5, smoothstep(0.35, 0.85, n));
}

// The dark seas of the moon where they lie (selenographic places, sizes in degrees), its north towards the pole of the sky: up to 24 degrees wrong, as the tilt of its axis is left out. Only inside the disc, about 700 pixels.
const vec4 SEAS[14] = vec4[](vec4(-0.231, 0.545, 0.806, 10.22), vec4(0.266, 0.469, 0.842, 27.21), vec4(0.509, 0.148, 0.848, 19.51), vec4(0.820, 0.292, 0.493, 58.44), vec4(0.770, -0.139, 0.623, 27.21), vec4(0.554, -0.259, 0.791, 91.27), vec4(-0.273, -0.358, 0.893, 27.21), vec4(-0.575, -0.407, 0.710, 67.08), vec4(-0.788, 0.342, 0.512, 9.18), vec4(-0.695, 0.000, 0.719, 14.67), vec4(-0.386, -0.156, 0.909, 51.38), vec4(0.068, 0.225, 0.972, 131.40), vec4(-0.272, 0.839, 0.472, 67.08), vec4(0.076, 0.839, 0.539, 67.08));
float moon_face(vec3 n) {
	vec3 north = vec3(0.0, 0.0, 1.0) * star_basis; north = normalize(north - moon_dir * dot(north, moon_dir)); vec3 east = cross(moon_dir, north), p = vec3(dot(n, east), dot(n, north), -dot(n, moon_dir)); float dark = 0.0;
	float rough = 0.09 * sin(p.x * 19.0 + 4.0 * sin(p.y * 13.0)) * sin(p.y * 23.0 + 3.0 * sin(p.x * 11.0));
	for (int i = 0; i < 14; i++) dark = max(dark, smoothstep(1.45, 0.55, (1.0 - dot(p, SEAS[i].xyz)) * 2.0 * SEAS[i].w + rough * 4.0));
	float rays = exp(-pow(distance(p, vec3(-0.140, -0.682, 0.718)) * 7.0, 2.0)) + 0.6 * exp(-pow(distance(p, vec3(-0.337, 0.174, 0.925)) * 13.0, 2.0));
	return (1.08 - 0.50 * dark) * (1.0 + rough) + 0.28 * rays;
}

void sky() {
	vec3 d = EYEDIR;
	float el = asin(clamp(d.y, -1.0, 1.0)), az = atan(d.x, -d.z);
	vec3 L = sky_at(az, el);
	bool lights = AT_CUBEMAP_PASS;   // drawn as light on things (ambient, reflection probes), not to be looked at
	if (!AT_CUBEMAP_PASS) {
		vec3 T = to_space(d.y) * vec3(1.1084, 0.9762, 0.9174);
		float r = acos(clamp(dot(d, sun_dir), -1.0, 1.0)) / 0.00465;
		// Reflection probes draw this sky as a plain background. Their pixels are wider than the disc: leave it out there, or the sun lamp counts twice.
		float px = length(vec2(length(dFdx(d)), length(dFdy(d)))) * 0.6;
		bool coarse = px > probe_px;
		lights = coarse;
		if (r < 1.1 && sun_klux > 0.0 && !coarse) {
			float mu = sqrt(max(0.0, 1.0 - min(r, 1.0) * min(r, 1.0)));
			vec3 limb = vec3(1.0) - vec3(0.42, 0.55, 0.72) * (1.0 - mu);
			L += T * min(sun_klux / 6.79e-5 * 1.25, 4e5) * limb * smoothstep(1.04, 0.96, r);
		}
		float mr = acos(clamp(dot(d, moon_dir), -1.0, 1.0)) / 0.00452;
		if (mr < 1.1 && !coarse) {   // the lit side follows from the real place of the sun
			vec3 side = normalize(d - moon_dir * dot(d, moon_dir) + 1e-7), n = normalize(side * min(mr, 1.0) - moon_dir * sqrt(max(0.0, 1.0 - min(mr, 1.0) * min(mr, 1.0))));
			float lit = smoothstep(-0.02, 0.12, dot(n, sun_dir));
			float maria = moon_face(n);
			L = mix(L, L + T * vec3(1.0, 0.97, 0.9) * 3.4 * maria * (lit + 2e-4), smoothstep(1.05, 0.95, mr));
		} else if (sun_dir.y < -0.05 && d.y > 0.0) {
			L += T * star_light(d, max(px, 0.0004)) * star_gain;
		}
	}
	vec3 city = vec3(0.0), under = vec3(0.0);   // under: what the bellies of clouds get
	// Near the horizon one looks along the lit haze over the streets: the lamps' own colour. Higher up only clean air sends light back, and that is blue.
	float low = exp(-max(el, 0.0) * 7.0);
	for (int i = 0; i < 4; i++) {
		if (glow[i].z <= 0.0) continue;
		float a = az - glow[i].x;
		a = a - TAU * floor(a / TAU + 0.5);
		float k = glow[i].z * exp(-a * a / (glow[i].y * glow[i].y));
		under += glow_color[i] * k * (0.3 + 0.7 * exp(-max(el, 0.0) * 5.0));
		city += night_blue.w > 0.0 ? k * (glow_color[i] * (0.8 * low + 3.2 * exp(-max(el, 0.0) * 13.0)) + night_blue.rgb * night_blue.w * (1.0 - 0.6 * low)) : glow_color[i] * k * (0.3 + 0.7 * exp(-max(el, 0.0) * 5.0));
	}
	L += city;
	if (has_clouds > 0.5 && d.y > -0.003) {
		vec4 c = mix(cloud_at(map_a, shift_a, d), cloud_at(map_b, shift_b, d), map_mix);
		c = mix(vec4(0.0, 0.0, 0.0, 1.0), c, smoothstep(-0.003, 0.006, d.y));
		L = L * c.a + c.rgb + (night_blue.w > 0.0 ? under * 0.12 + city * (0.10 + 0.80 * exp(-max(el, 0.0) * 6.0)) : under * 0.35) * (1.0 - c.a);   // the lit haze between the street and the clouds stays in front of them: nearly all of the glow at the horizon, little of it high up
		if (!AT_CUBEMAP_PASS && flash.g > 0.0) L += flashed(d, c.a);
	}
	if (show.w > 0.0) { float da = az - atan(sun_dir.x, -sun_dir.z); da -= TAU * floor(da / TAU + 0.5); L *= mix(vec3(1.0), vec3(1.30, 0.75, 0.52), show.w * exp(-max(el, 0.0) * 8.0 - da * da * 0.7)); }
	float grey = dot(L, vec3(0.2126, 0.7152, 0.0722));
	// Burning clouds over half the sky made the whole street salmon pink (causeway, 27 December, 17:45): as light on things their red counts for less than half, as a camera balancing on the street takes it out. Blue sky is left alone.
	if (lights) L = mix(L, vec3(grey), 0.62 * clamp(show.x / 0.35, 0.0, 1.0) * smoothstep(0.95, 1.6, L.r / max(L.b, 1e-7)));
	L = max(vec3(grey) + (L - vec3(grey)) * (lights ? mix(1.0, show.y, 0.1) : show.y), vec3(0.0)) * (lights ? vec3(show.z) : show_filter);
	if (!lights && show.x > 0.0) { float m = max(L.r, max(L.g, L.b)) * exposure; L /= 1.0 + m * show.x * smoothstep(400.0, 40.0, m); }   // the sun itself and its rim stay as bright as they are
	// The camera is balanced for the lamps, so all light that is not lamp light turns blue. In the sky that is right. On asphalt, walls and paint it made cobalt:
	// there the sky lights with its own strength, but nearly in the grey of the camera's balance.
	if (lights && unlit_low.w > 0.0) L = mix(L, dot(L, vec3(0.2126, 0.7152, 0.0722)) * mix(unlit_high, unlit_low.rgb, exp(-max(el, 0.0) * 4.0)), unlit_low.w);
	COLOR = min(L * exposure, vec3(30000.0));
}
