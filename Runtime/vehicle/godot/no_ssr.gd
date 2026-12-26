class_name CarNoSSR extends CompositorEffect
## Keeps the engine's screen-space reflections off the Porsche. They are drawn at half size, only find what the screen shows, and stop where it ends:
## on the haunches, where pale road and bright sky meet, that end is a ragged border. The engine skips every surface rougher than 0.7, but it reads the
## roughness from the pass before the picture; so the car writes 1 there and its true roughness in the picture itself. A material cannot see which of the two
## passes it is in: this one-texel texture tells it (red 0 before the picture, 1 while it is drawn). Cost: two clears of one texel a frame. It saves the march and, in the
## first pass, all the grain and drops of the paint. The texel also holds the width of this view: in any other one (a shop window's mirror) the width differs and the car is drawn in full.
var pass_now := 1.0
var texture: Texture2DRD
var _own: Array        # the texel, shared by both effects

static func add_to(c: Compositor, mats: Array[ShaderMaterial]) -> Array:
	var rd := RenderingServer.get_rendering_device(); if rd == null or c == null: return []
	var t := Texture2DRD.new(); var own := [RID()]; var a := CarNoSSR.new(); var b := CarNoSSR.new()
	a.effect_callback_type = EFFECT_CALLBACK_TYPE_PRE_OPAQUE; b.effect_callback_type = EFFECT_CALLBACK_TYPE_POST_TRANSPARENT; b.pass_now = 0.0
	for e: CarNoSSR in [a, b]: e.texture = t; e._own = own
	var f := RDTextureFormat.new(); f.format = RenderingDevice.DATA_FORMAT_R32G32_SFLOAT; f.width = 1; f.height = 1
	f.usage_bits = RenderingDevice.TEXTURE_USAGE_SAMPLING_BIT | RenderingDevice.TEXTURE_USAGE_CAN_COPY_TO_BIT | RenderingDevice.TEXTURE_USAGE_STORAGE_BIT | RenderingDevice.TEXTURE_USAGE_COLOR_ATTACHMENT_BIT
	own[0] = rd.texture_create(f, RDTextureView.new(), [PackedFloat32Array([0.0, 0.0]).to_byte_array()]); t.texture_rd_rid = own[0]
	for m in mats: m.set_shader_parameter("t_pass", t); m.set_shader_parameter("two_pass", true)
	c.compositor_effects = [a] + c.compositor_effects + [b]; return [a, b]

func _render_callback(_t: int, d: RenderData) -> void:
	var b := d.get_render_scene_buffers() as RenderSceneBuffersRD
	if b and _own[0].is_valid(): RenderingServer.get_rendering_device().texture_clear(_own[0], Color(pass_now, b.get_internal_size().x, 0, 0), 0, 1, 0, 1)

func _notification(what: int) -> void:
	if what == NOTIFICATION_PREDELETE and pass_now > 0.5 and not _own.is_empty() and _own[0].is_valid():
		var r: RID = _own[0]; _own[0] = RID()
		if texture: texture.texture_rd_rid = RID()
		RenderingServer.get_rendering_device().free_rid(r)
