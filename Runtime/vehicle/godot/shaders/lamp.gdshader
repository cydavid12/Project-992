shader_type spatial;
// Moulded lamp optics: a clear or coloured lens with prisms, lit from inside. Level of each material number comes from car.gd (power x channel).
render_mode cull_back, specular_schlick_ggx;
#include "surface.gdshaderinc"
uniform vec4 glow[96];                 // rgb colour, a radiance now
uniform float gain = 1.0;
uniform float clear_[96];               // share of light a lens lets through instead of scattering: unlit, it looks dark
uniform int line_id = -1; uniform int line_out_id = -1;      // the light bar
varying flat float v_first;
void vertex() { v_pos = VERTEX; v_nrm = NORMAL; v_id = clamp(int(COLOR.r * 255.0 + 0.5), 0, 95); v_first = before_picture(VIEWPORT_SIZE.x); }
void fragment() {
	if (v_first > 0.5) { ROUGHNESS = 1.0; }      // no reflections from the screen, see body.gdshader
	else {
	int id = v_id; vec4 g = glow[id]; float px = max(length(dFdx(v_pos)), length(dFdy(v_pos))); vec3 n = normalize(v_nrm);
	Skin s; s.color = texture(t_color, UV).rgb * (1.0 - 0.9 * smoothstep(0.0, 0.5, clear_[id])); s.ao = 1.0; s.rough = 0.18; s.metal = 0.0; s.coat = 0.8; s.coat_rough = 0.05; s.lean = vec3(0.0); s.coat_lean = vec3(0.0); s.dry = 1.0; s.bead = 0.0; s.bead_lean = vec3(0.0); s.fuzz = 0.0;
	float on = smoothstep(2.0, 4.0, 0.0029 / max(px, 1e-6)); vec3 cell = h33(floor(v_pos * 340.0)); s.lean = (cell - 0.5) * 0.35 * on; s.color *= mix(1.0, mix(0.35, 2.0, cell.x), on);
	weather(s, vec4(0.0, 0.0, 0.05, COLOR.a), v_pos, n, px);
	float facing = clamp(dot(NORMAL, VIEW), 0.0, 1.0); NORMAL = normalize(NORMAL + mat3(VIEW_MATRIX) * mat3(MODEL_MATRIX) * s.lean);
	ALBEDO = s.color; ROUGHNESS = s.rough; CLEARCOAT = s.coat; CLEARCOAT_ROUGHNESS = s.coat_rough;
	// The bar: a rod of light behind prisms, hot along its middle, deep red at its rims. Its middle sinks towards the sides with the shape of the tail.
	if (id == line_id || id == line_out_id) { float x2 = v_pos.x * v_pos.x, v = (v_pos.y - 0.781 + 0.012 * x2 + 0.060 * x2 * x2) / 0.0036; g.a *= mix(mix(0.42, 1.45, exp(-v * v)), 0.85, smoothstep(0.005, 0.012, px)); }
	EMISSION = g.rgb * g.a * gain * mix(0.40, 1.0, facing) * mix(1.0, mix(0.75, 1.25, cell.y), on) * mix(0.35, 1.0, s.dry);
}
}
