shader_type spatial;
render_mode cull_back, diffuse_burley, specular_schlick_ggx;
// The closed inside of a crown: opaque, drawn before the leaf cards it hides
#define N_CORE
#define N_SOLID
#include "nature.gdshaderinc"
#include "leaf_body.gdshaderinc"
