// Slender things keep a width that the camera can hold. A post narrower than one drawn pixel is hit by the camera's sub-pixel steps only now and then: it breaks into dashes that
// crawl, and no upscaler can mend it. So far posts, arms, pipes and wires grow to thin_px drawn pixels, at most to thin_most times their true width; near ones stay as modelled.
// thin = CUSTOM0 of StreetThin (thin.gd): way outward, half thickness in metres. Vertex work only, no texture, no pass. thin_px = 0 switches it off.
uniform float thin_px = 1.; uniform float thin_most = 2.5;
vec3 thin_grow(vec4 thin, vec3 eye_pos, float scale, float px_per_m) {      // offset in model space
	float hw = thin.w * scale; if (hw <= 0. || thin_px <= 0.) return vec3(0.);
	return thin.xyz * thin.w * (clamp(.5 * thin_px * length(eye_pos) / (hw * px_per_m), 1., thin_most) - 1.);
}
#define THIN_VERTEX if (!IN_SHADOW_PASS && PROJECTION_MATRIX[3][3] == 0.) VERTEX += thin_grow(CUSTOM0, (MODELVIEW_MATRIX * vec4(VERTEX, 1.)).xyz, length(MODEL_MATRIX[1].xyz), abs(PROJECTION_MATRIX[1][1]) * VIEWPORT_SIZE.y * .5);
// Flat marks on the road: a dash 90 m ahead is less than a pixel tall. side = way from the middle of the mark to this vertex, in one direction (metres, model space). Returns how many
// times wider it must become to be thin_px drawn pixels wide; the mark then covers by that much less (ALPHA / growth), so it neither brightens nor blinks.
float thin_flat(vec3 side, vec3 eye_pos, mat3 to_view, float px_per_m) {
	float l = length(side); if (l <= 0. || thin_px <= 0.) return 1.;
	vec3 u = to_view * side; vec2 s = (u.xy - eye_pos.xy * (u.z / eye_pos.z)) / eye_pos.z;
	return clamp(.5 * thin_px / max(length(s) * px_per_m, 1e-4), 1., min(6., 1. + 3. / l));      // never more than 3 m, or it would leave a road that bends
}
#define THIN_MARK(A, B, SHARE) { vec3 e_ = (MODELVIEW_MATRIX * vec4(VERTEX, 1.)).xyz; float px_ = abs(PROJECTION_MATRIX[1][1]) * VIEWPORT_SIZE.y * .5, ka_ = thin_flat(A, e_, mat3(MODELVIEW_MATRIX), px_), kb_ = thin_flat(B, e_, mat3(MODELVIEW_MATRIX), px_); \
	VERTEX += (A) * (ka_ - 1.) + (B) * (kb_ - 1.); SHARE = 1. / (ka_ * kb_); }
