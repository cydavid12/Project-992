shader_type spatial;
render_mode cull_back, specular_schlick_ggx;
#include "fleet.gdshaderinc"
uniform float unit = 1.0;                    // cd/m2 of one picture unit
uniform float lamp_day = 26000.0;            // cd/m2 of a lit module by day; at night a fifth, as real bars dim themselves
const vec3 LIGHT[4] = { vec3(1.0, 0.36, 0.012), vec3(1.0, 0.020, 0.012), vec3(0.022, 0.12, 1.0), vec3(0.95, 0.97, 1.0) };
const vec3 SHELL[4] = { vec3(0.24, 0.075, 0.006), vec3(0.16, 0.008, 0.007), vec3(0.010, 0.028, 0.15), vec3(0.34, 0.35, 0.36) };
void vertex() { lay_on(VERTEX, NORMAL, COLOR, MODELVIEW_MATRIX); }
// The same beat as FleetCar.pattern(): left and right in turn, three short pulses each; inner modules on the other half. At the scene slow and alternate, amber slow.
float pattern(int g) {
	int mode = int(call.x + 0.5); if (mode == 0) return 0.0; float t = call.y;
	if (g >= 8) return step(1.0, mod(t * 6.0, 14.0) - float(g - 8) * 1.0) * step(mod(t * 6.0, 14.0), 12.5);      // arrow board: builds up towards the free lane, stands, goes out
	if (g == 5) return mode == 2 ? 0.0 : 1.0;                                                                // work lamps only while standing
	float side = float(g & 1), inner = float((g >> 1) & 1);
	if (g == 4 || g == 6) return smoothstep(0.75, 1.0, sin(6.2832 * (t * 1.05 + inner * 0.37)));                 // battery lamps on drums: each its own beat
	if (mode == 1) return smoothstep(0.0, 0.35, sin(6.2832 * (t * 0.95 + side * 0.5)));
	if (mode == 3) return smoothstep(-0.1, 0.25, sin(6.2832 * (t * 0.7 + 0.5 * side))) * (1.0 - inner * 0.75);
	float half_ = fract(t * 1.25 + 0.5 * abs(side - inner)); return half_ > 0.5 ? 0.0 : smoothstep(-0.35, 0.1, sin(half_ * 2.0 * 6.2832 * 3.0 - 0.8)); }
void fragment() {
	float facing = clamp(dot(NORMAL, VIEW), 0.0, 1.0); int a = v_what.g; vec3 c = INK[clamp(a, 0, 7)]; float rough = 0.42, coat = 0.0; vec3 glow = vec3(0.0); vec2 p = UV; float px = max(length(dFdx(p)), length(dFdy(p)));
	if (v_what.r == 3) {                       // slanting stripes that fall away to both sides
		float s = (p.y + abs(p.x)) / 0.21; float f = abs(fract(s) - 0.5) - 0.25; float w = max(px / 0.21, 0.004); c = mix(INK[clamp(a, 0, 7)], INK[clamp(v_what.b, 0, 7)], smoothstep(-w, w, f)); glow = sheet_glow(c, facing);
	} else if (v_what.r == 2) glow = sheet_glow(c, facing);
	else if (v_what.r >= 4) {                 // lamp: ribs or beads behind a tinted shell
		a = clamp(a, 0, 3); float on = pattern(v_what.b); vec2 q = fract(p / 0.028) - 0.5; float bead = mix(exp(-dot(q, q) * 14.0), 0.5, smoothstep(0.006, 0.02, px)); if (v_what.r == 5) { bead = mix(bead, 0.6, 0.3) * smoothstep(0.054, 0.046, length(p)); if (length(p) > 0.052) discard; }
		c = SHELL[a] * (0.55 + 0.75 * bead); rough = 0.07; coat = 0.6; glow = LIGHT[a] * on * lamp_day * mix(1.0, 0.2, call.z) * (0.35 + 1.5 * bead) * mix(0.35, 1.0, facing); }
	float film = car.y * (0.35 + 0.65 * smoothstep(0.25, -0.05, p.y)); c = mix(c, vec3(0.115, 0.098, 0.080), v_what.r < 4 ? film : film * 0.4);
	ALBEDO = c; ROUGHNESS = rough * (1.0 - 0.6 * call.w); METALLIC = 0.0; SPECULAR = 0.5; CLEARCOAT = max(coat, call.w * 0.7); CLEARCOAT_ROUGHNESS = 0.05; EMISSION = glow * unit;
}
