// Neon tube along an edge: a ribbon that turns to the camera (fx/neon.py tube). NORMAL = the way the tube runs, UV = (side -1..1, metres along),
// UV2 = (sign, radius in metres). Milky glass by day. Never thinner than 1.2 pixels: it dims instead, so far tubes neither break nor sparkle.
// Two triangles a piece, no texture read.
shader_type spatial;
render_mode cull_disabled, depth_draw_never, blend_premul_alpha, shadows_disabled, skip_vertex_transform;
#include "neon_on.gdshaderinc"
global uniform vec3 p992_origin;
const float TUBE = 36.0;
varying flat float on; varying float thin; varying float edge; varying float seen; varying flat float phase;
void vertex() {
	vec3 p = (MODELVIEW_MATRIX * vec4(VERTEX, 1.0)).xyz, e = normalize(p), T = normalize(mat3(VIEW_MATRIX) * mat3(MODEL_MATRIX) * NORMAL); vec3 S = cross(T, e); S /= max(length(S), 0.001);
	float ppm = max(abs(PROJECTION_MATRIX[1][1]) * VIEWPORT_SIZE.y * 0.5 / max(-p.z, 0.05), 0.01); float r = UV2.y * ppm, c = max(r, 0.6), h = max(UV2.y * 7.0 * ppm, c + 1.5);
	thin = r / c; edge = c / h; seen = clamp(r - 0.7, 0.0, 1.0); phase = fract(UV2.x * 17.0); p += S * UV.x * h / ppm; p -= e * 0.01; VERTEX = p; NORMAL = -e; BINORMAL = vec3(0.0); TANGENT = vec3(0.0);
	on = neon_on(fract(UV2.x), 0.0, (MODEL_MATRIX * vec4(VERTEX, 1.0)).xz + p992_origin.xz);
}
void fragment() {
	float x = abs(UV.x), aa = max(fwidth(UV.x), 0.001); float c = clamp((edge - x) / aa + 0.5, 0.0, 1.0) * thin; float mid = 1.0 - min(x * x / (edge * edge), 1.0);
	float gap = abs(fract(UV.y / 2.3 + phase) - 0.5) * 2.3; float glass = mix(1.0, smoothstep(0.02, 0.035, gap), seen);      // tubes are bent in lengths of 2.3 m: painted dark at the joints
	float piece = floor(UV.y / 2.3 + phase); float gas = 0.80 + 0.32 * neon_hash(piece + phase * 97.0); gas *= mix(1.0, 0.72 + 0.28 * smoothstep(0.0, 0.25, gap), seen);      // every length has its own transformer and age; weaker at its electrodes
	float air = pow(max(1.0 - x, 0.0), 3.0);
	ALBEDO = mix(vec3(0.6, 0.6, 0.57), COLOR.rgb, 0.25) * mix(0.1, 1.0, glass) * c * (1.0 - 0.8 * on); ALPHA = c; ROUGHNESS = 0.2; PREMUL_ALPHA_FACTOR = 1.0;
	EMISSION = (mix(COLOR.rgb, vec3(1.0), 0.10 + 0.42 * mid * mid) * c * glass * TUBE + COLOR.rgb * air * 1.2 * thin * (1.0 - c)) * on * gas;
}
