// Single scattering through Rayleigh, Mie and ozone layers with an isotropic estimate of the higher orders. Kilometres.
const float R_GROUND = 6360.0;
const float R_TOP = 6460.0;
const vec3 RAYLEIGH = vec3(5.802e-3, 13.558e-3, 33.1e-3);
const float MIE_S = 3.996e-3;
const float MIE_E = 4.44e-3;
const vec3 OZONE = vec3(0.650e-3, 1.881e-3, 0.085e-3);
const float A_PI = 3.14159265;

float sphere_exit(vec3 o, vec3 d, float r) { float b = dot(o, d); float q = b * b - dot(o, o) + r * r; return q < 0.0 ? -1.0 : -b + sqrt(q); }
float sphere_enter(vec3 o, vec3 d, float r) { float b = dot(o, d); float q = b * b - dot(o, o) + r * r; return q < 0.0 ? -1.0 : -b - sqrt(q); }

vec3 extinction(float h, float haze) {
	return RAYLEIGH * exp(-h / 8.0) + vec3(MIE_E * haze * exp(-h / 1.2)) + OZONE * max(0.0, 1.0 - abs(h - 25.0) / 15.0);
}

vec3 sun_through(vec3 p, vec3 s, float haze) {
	if (sphere_enter(p, s, R_GROUND) > 0.0) { return vec3(0.0); }
	float len = sphere_exit(p, s, R_TOP); vec3 od = vec3(0.0); float last = 0.0;
	for (int i = 1; i <= 10; i++) {
		float t = len * pow(float(i) / 10.0, 2.0);
		od += extinction(max(length(p + s * (t + last) * 0.5) - R_GROUND, 0.0), haze) * (t - last); last = t;
	}
	return exp(-od);
}

vec3 sky_radiance(vec3 d, vec3 s, float haze) {
	vec3 o = vec3(0.0, R_GROUND + 0.05, 0.0);
	float ground = sphere_enter(o, d, R_GROUND);
	float len = ground > 0.0 ? ground : sphere_exit(o, d, R_TOP);
	float mu = dot(d, s); float g = 0.8;
	float pr = 3.0 / (16.0 * A_PI) * (1.0 + mu * mu);
	float pm = 3.0 / (8.0 * A_PI) * (1.0 - g * g) * (1.0 + mu * mu) / ((2.0 + g * g) * pow(1.0 + g * g - 2.0 * g * mu, 1.5));
	vec3 through = vec3(1.0); vec3 sum = vec3(0.0); float last = 0.0;
	for (int i = 1; i <= 32; i++) {
		float t = len * pow(float(i) / 32.0, 2.0); float dt = t - last;
		vec3 p = o + d * (t + last) * 0.5; last = t;
		float h = max(length(p) - R_GROUND, 0.0);
		vec3 sr = RAYLEIGH * exp(-h / 8.0); vec3 sm = vec3(MIE_S * haze * exp(-h / 1.2));
		vec3 ext = extinction(h, haze); vec3 step_t = exp(-ext * dt);
		vec3 up = normalize(p); float sun_up = dot(up, s);
		vec3 direct = sun_through(p, s, haze);
		// Light that bounced more than once comes down from higher, less reddened air, nearly even in direction, and outlasts the sunset.
		vec3 high = up * (length(p) + 9.0);
		vec3 many = (sun_through(high, s, haze) * 0.6 + sun_through(high, normalize(s + up * 0.10), haze) * 0.4) * 0.075 * smoothstep(-0.24, 0.12, sun_up);
		vec3 src = direct * (sr * pr + sm * pm) + many * (sr + sm);
		sum += through * src * (1.0 - step_t) / max(ext, vec3(1e-7)); through *= step_t;
	}
	return sum;
}
