// Small bulb of a string of lights: a round warm point with a soft halo, turned to the camera, added on top, only at night (by day the grey bead of `lamp` shows).
// The mesh gives four corners a millimetre round the bulb (UV = -1..1); UV2.x = reach of the halo in metres, UV2.y = strength.
// Far away it never gets smaller than two pixels across the halo and 0.75 across the point: it dims instead, so it does not flicker or turn into a square.
shader_type spatial;
render_mode blend_add, depth_draw_never, cull_disabled, shadows_disabled, ambient_light_disabled, specular_disabled, skip_vertex_transform;
global uniform float p992_night;
varying float k_core; varying float c_uv; varying float k_halo;
void vertex() {
	vec4 v = MODELVIEW_MATRIX * vec4(VERTEX - vec3(UV.x, 0.0, UV.y) * 0.001, 1.0);
	float px = UV2.x * abs(PROJECTION_MATRIX[1][1]) * VIEWPORT_SIZE.y * 0.5 / max(-v.z, 0.05);      // halo radius in pixels
	float big = max(px, 2.0); float core = 0.16 * px; float ce = max(core, 0.75);
	k_core = (core * core) / (ce * ce); c_uv = ce / big; k_halo = (px * px) / (big * big);
	v.xyz *= 1.0 - 0.07 / max(length(v.xyz), 0.2);      // a little towards the eye along the line of sight (the point stays on its bead), so the trunk behind does not cut the halo
	v.xy += UV * UV2.x * (big / px);
	VERTEX = v.xyz; NORMAL = vec3(0.0, 0.0, 1.0);
}
void fragment() {
	float r = length(UV); float aa = fwidth(r) * 0.75;
	float core = smoothstep(c_uv + aa, c_uv - aa, r) * k_core; float halo = pow(max(1.0 - r, 0.0), 3.0) * k_halo;
	ALBEDO = vec3(0.0); ROUGHNESS = 1.0; SPECULAR = 0.0;
	EMISSION = (mix(COLOR.rgb, vec3(1.0), 0.3) * core * 45.0 + COLOR.rgb * halo * 4.0) * UV2.y * p992_night;
}
