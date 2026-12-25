shader_type spatial;
render_mode cull_disabled, diffuse_burley;
uniform vec4 car = vec4(0.0);           // where the Porsche is, and its speed
global uniform vec2 p992_wind;
varying vec3 c;
void vertex() {
	vec3 at = MODEL_MATRIX[3].xyz; float h = INSTANCE_CUSTOM.x; float g = INSTANCE_CUSTOM.y; float w = length(p992_wind);
	float gust = max(0.0, sin(TIME * (0.35 + 0.2 * g) + at.x * 0.07 + at.z * 0.05 + h * 6.0) - 0.45) * clamp(w / 6.0, 0.0, 1.5);
	float wake = smoothstep(6.0, 1.5, distance(at.xz, car.xz)) * clamp(car.w / 14.0, 0.0, 1.0); float up = gust * 0.10 + wake * (0.35 + 0.5 * h);
	VERTEX.y += abs(VERTEX.x) * (0.25 + 0.4 * g); float r = up * 9.0; mat2 m = mat2(vec2(cos(r), sin(r)), vec2(-sin(r), cos(r))); VERTEX.xy = m * VERTEX.xy; VERTEX.y += up + 0.004;
	vec3 push = vec3(p992_wind.x, 0.0, p992_wind.y) * gust * 0.12; VERTEX += (transpose(mat3(MODEL_MATRIX)) * push); c = COLOR.rgb;
}
void fragment() { ALBEDO = c; ROUGHNESS = 0.8; }
