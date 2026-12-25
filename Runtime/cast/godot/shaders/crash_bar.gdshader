shader_type spatial;
// Light bar of a police car or a recovery lorry: twelve modules, double flashes that change sides. UV.x runs along the bar; `amber` for the lorry.
uniform float now = 0.0;
uniform float amber = 0.0;
uniform float gain = 4000.0;
varying vec3 p;
void vertex() { p = VERTEX; }
void fragment() {
	float u = p.x / 1.12 + 0.5, m = floor(u * 12.0), in_ = smoothstep(0.02, 0.09, fract(u * 12.0)) * smoothstep(0.98, 0.91, fract(u * 12.0)) * smoothstep(0.052, 0.040, abs(p.y)); float t = now * 2.3; float half_ = step(6.0, m);
	float a = fract(t + (amber > 0.5 ? mod(m, 2.0) * 0.5 : half_ * 0.5 + floor(mod(m, 6.0) / 3.0) * 0.25)); float on = step(a, 0.10) + step(0.16, a) * step(a, 0.26); vec3 c = amber > 0.5 ? vec3(1.0, 0.36, 0.02) : half_ > 0.5 ? vec3(0.03, 0.16, 1.0) : vec3(1.0, 0.03, 0.02);
	ALBEDO = mix(vec3(0.012), c * 0.18 + 0.01, in_); ROUGHNESS = 0.12; EMISSION = c * on * in_ * gain * 11.0;
}
