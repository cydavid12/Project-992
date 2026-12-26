// When a sign burns: 0..1. seed = the sign, letter = which piece of it, at = its place on the map (x, z).
// Every sign has its own relay and comes on at its own moment of dusk with a few false starts. About one sign in twelve has one bad letter that fails for a second or two
// about twice a minute, one in forty a dead letter; all others burn steadily (at 30 pictures a second the 120 Hz of a real tube is not seen).
// p992_neon_wave = (x, z, radius, 1 while the event runs): only signs inside the radius burn, the ones at its rim are just starting.
global uniform float p992_night; global uniform float p992_time; global uniform vec4 p992_neon_wave;
float neon_hash(float p) { p = fract(p * 0.1031); p *= p + 33.33; p *= p + p; return fract(p); }
float neon_on(float seed, float letter, vec2 at) {
	float id = floor(seed * 1000.0 + 0.5); float h = neon_hash(id + 3.0); float tick = floor(p992_time * 13.0);
	float x = (p992_night - 0.15 - 0.45 * neon_hash(id + 11.0)) / 0.05; float on = x >= 1.0 ? 1.0 : x <= 0.0 ? 0.0 : step(neon_hash(tick + id), x * x);
	if (p992_neon_wave.w > 0.5) { float d = p992_neon_wave.z - distance(at, p992_neon_wave.xy); on *= d > 9.0 ? 1.0 : d < 0.0 ? 0.0 : step(neon_hash(tick + id), d / 9.0); }
	if (h < 0.105 && abs(letter - floor(neon_hash(id + 5.0) * 6.0)) < 0.5) {
		if (h < 0.025) return on * 0.03;
		float t = p992_time + id * 1.7; float round_ = floor(t / 31.0); float at_ = 4.0 + 22.0 * neon_hash(round_ + id); float b = t - round_ * 31.0 - at_;
		if (b > 0.0 && b < 0.8 + 1.6 * h * 9.0) on *= neon_hash(tick * 1.7 + id) > 0.45 ? 0.9 : 0.07;
	}
	return on;
}
