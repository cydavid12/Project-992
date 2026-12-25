shader_type spatial;
// Cloth letters on a towed net: they flutter more towards the free end. Local x runs from the pole (0) to the tail (+ length).
render_mode cull_disabled, diffuse_lambert_wrap;
uniform vec3 dye : source_color = vec3(0.55, 0.02, 0.02);
uniform float clock = 0.0;
void vertex() {
	float s = max(VERTEX.x, 0.0), a = 0.10 + 0.022 * s;
	float f = s * 0.55 - clock * 7.0;
	VERTEX.z += a * sin(f) + a * 0.35 * sin(f * 2.3 + 1.0 + VERTEX.y * 0.6); VERTEX.y += 0.05 * a * sin(f * 0.6) * s * 0.2 - 0.0009 * s * s;
	NORMAL = normalize(vec3(-a * 0.55 * cos(f), 0.0, 1.0));
}
void fragment() { ALBEDO = dye; ROUGHNESS = 0.8; SPECULAR = 0.2; BACKLIGHT = dye * 0.5; if (!FRONT_FACING) NORMAL = -NORMAL; }
