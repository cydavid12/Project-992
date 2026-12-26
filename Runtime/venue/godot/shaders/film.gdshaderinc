// Invented advertising films for screens: ten seconds each, one or two flat colours, large slow shapes, a wipe between them. uv 0..1.
float f_h(float x) { return fract(sin(x * 91.7) * 4375.5); }
vec3 film(vec2 uv, float t, float who) {
	float n = floor(t / 10.0 + who * 0.37), k = fract(t / 10.0 + who * 0.37) * 10.0; vec2 p = uv - 0.5; vec3 c = vec3(0.0);
	for (int i = 0; i < 2; i++) {
		float s = n - float(i) + floor(who * 13.0 + 0.01); float a = f_h(s), b = f_h(s + 7.0); float tt = i == 0 ? k : k + 10.0;
		vec3 bg = a < 0.2 ? vec3(0.55, 0.02, 0.03) : a < 0.4 ? vec3(0.01, 0.07, 0.30) : a < 0.6 ? vec3(0.75, 0.72, 0.66) : a < 0.8 ? vec3(0.02, 0.02, 0.025) : vec3(0.70, 0.32, 0.02);
		vec3 fg = a < 0.4 ? vec3(0.9, 0.86, 0.78) : a < 0.6 ? vec3(0.06, 0.06, 0.07) : a < 0.8 ? vec3(0.9, 0.55, 0.12) : vec3(0.95, 0.93, 0.88);
		vec3 f = bg * (1.0 - 0.45 * length(p)); float m;
		if (b < 0.34) { float r = 0.26 + 0.02 * sin(tt * 0.6); m = smoothstep(r, r - 0.012, length(p - vec2(0.12 * sin(tt * 0.35), 0.04))) - 0.85 * smoothstep(r * 0.62, r * 0.62 - 0.012, length(p - vec2(0.12 * sin(tt * 0.35) + 0.03, 0.04))); }
		else if (b < 0.67) { float d = dot(p, vec2(0.8, 0.6)) + tt * 0.03; m = smoothstep(0.02, 0.0, abs(fract(d * 3.0) - 0.5) - 0.16) * smoothstep(0.42, 0.40, abs(p.y)); }
		else { vec2 q = p - vec2(0.0, -0.05 + 0.02 * sin(tt)); m = smoothstep(0.008, 0.0, max(abs(q.x) - 0.10, abs(q.y) - 0.26)) + smoothstep(0.008, 0.0, max(abs(q.x) - 0.045, abs(q.y - 0.32) - 0.07)); m = clamp(m, 0.0, 1.0); }
		f = mix(f, fg, clamp(m, 0.0, 1.0)); f = mix(f, fg, smoothstep(0.006, 0.0, abs(p.y + 0.40) - 0.018) * step(abs(p.x), 0.22) * step(0.35, fract(p.x * 21.0 + f_h(s) * 3.0)) * step(1.5, tt));      // a line that reads as lettering from afar
		if (i == 0) c = f; else c = mix(f, c, smoothstep(0.0, 0.03, k * 1.6 - uv.x - uv.y * 0.2));
	}
	return c;
}
