shader_type spatial;
render_mode cull_disabled, diffuse_burley, specular_schlick_ggx, alpha_to_coverage;
// Leaf cards while MSAA is on (Nature.msaa): the cut-out edge becomes covered samples. Solid blades keep leaf.gdshader, their edges are geometry.
#define N_A2C
#include "nature.gdshaderinc"
#include "leaf_body.gdshaderinc"
