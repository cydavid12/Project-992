shader_type spatial;
render_mode diffuse_burley;
// Red flashing lamp of a bridge gate: COLOR.r = lit. Same brightness as the red of the traffic lights (streets/furniture.gdshader). No texture.
global uniform float p992_night;
uniform float lamp_nits = 14000.0;                   // physical light units, as in the app
void fragment() {
	float ring = smoothstep(0.1, 0.35, abs(NORMAL.z));
	ALBEDO = vec3(0.06, 0.004, 0.003); ROUGHNESS = 0.25; METALLIC = 0.0; SPECULAR = 0.5;
	EMISSION = vec3(1.0, 0.03, 0.01) * COLOR.r * lamp_nits * mix(1.0, 0.04, p992_night) * mix(0.6, 1.0, ring);
}
