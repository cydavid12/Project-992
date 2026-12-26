class_name FallEffect extends CompositorEffect
## Draws rain, snow, splashes and tyre spray in one pass of its own, after the shutter blur of the light rig and before the upscaler.
## Why not as ordinary transparent meshes: these carry no motion of their own, so the shutter blur smeared every thin streak sideways by the movement of the
## road behind it, twelve samples four pixels apart: the ladder pattern in the Mac's rain pictures. A streak already is its own motion blur.
const BYTES := 64 * 3 + 16 * 11 + 48 * 16 + 64 * 12 + 16 * 8 + 16 * 24
var data := PackedFloat32Array()       # everything of the uniform block after the three matrices; written by core/fall.gd once a frame
var draws: Array = []                  # [kind, instances]
var _rd: RenderingDevice
var _shader: RID; var _pipe := {}; var _buf: RID; var _near: RID; var _noise: RID; var _soft: RID
var runs := 0

func _init() -> void:
	effect_callback_type = EFFECT_CALLBACK_TYPE_POST_TRANSPARENT; access_resolved_color = true; access_resolved_depth = true
	if DisplayServer.get_name() != "headless": RenderingServer.call_on_render_thread(_build)

## The program is translated when the app starts; core/fall.gd then has it drawn once, behind the still picture, because a driver finishes a pipeline only at its first use.
func _build() -> void:
	if _rd: return
	_rd = RenderingServer.get_rendering_device(); if _rd == null: return
	_shader = _rd.shader_create_from_spirv((load("res://shaders/fall.glsl") as RDShaderFile).get_spirv(), "p992_fall")
	_buf = _rd.uniform_buffer_create(BYTES); _near = _rd.sampler_create(RDSamplerState.new()); _make_noise()

func _notification(what: int) -> void:
	if what == NOTIFICATION_PREDELETE and _rd:
		for r: RID in [_shader, _buf, _near, _noise, _soft]: if r.is_valid(): _rd.free_rid(r)      # the pipelines go with their shader

func _render_callback(_t: int, d: RenderData) -> void:
	var todo := draws; var rest := data
	if todo.is_empty() or rest.is_empty(): return
	var b: RenderSceneBuffersRD = d.get_render_scene_buffers(); var s: RenderSceneDataRD = d.get_render_scene_data(); var size := b.get_internal_size()
	if size.x < 8 or not b.get_velocity_texture().is_valid(): return                 # a probe or mirror: too small a picture for rain
	_build()
	if not _shader.is_valid(): return
	var cam := s.get_cam_transform(); var turn := Projection(Transform3D(cam.basis.inverse(), Vector3.ZERO)); var p := s.get_view_projection(0); var back := (p * turn).inverse(); var all := PackedFloat32Array()
	for m: Projection in [turn, p, back]: for i in 4: all.append_array([m[i].x, m[i].y, m[i].z, m[i].w])
	rest = rest.duplicate(); rest[0] = size.x; rest[1] = size.y; all.append_array(rest)
	_rd.buffer_update(_buf, 0, BYTES, all.to_byte_array())
	var u0 := RDUniform.new(); u0.uniform_type = RenderingDevice.UNIFORM_TYPE_UNIFORM_BUFFER; u0.binding = 0; u0.add_id(_buf)
	var u1 := RDUniform.new(); u1.uniform_type = RenderingDevice.UNIFORM_TYPE_SAMPLER_WITH_TEXTURE; u1.binding = 1; u1.add_id(_near); u1.add_id(b.get_depth_layer(0))
	var u2 := RDUniform.new(); u2.uniform_type = RenderingDevice.UNIFORM_TYPE_SAMPLER_WITH_TEXTURE; u2.binding = 2; u2.add_id(_soft); u2.add_id(_noise)
	var fb := FramebufferCacheRD.get_cache_multipass([b.get_color_layer(0)], [], 1); var fmt := _rd.framebuffer_get_format(fb)
	if not _pipe.has(fmt): _pipe[fmt] = _pipeline(fmt)
	var sets := UniformSetCacheRD.get_cache(_shader, 0, [u0, u1, u2]); var l := _rd.draw_list_begin(fb)
	_rd.draw_list_bind_render_pipeline(l, _pipe[fmt]); _rd.draw_list_bind_uniform_set(l, sets, 0)
	for q: Array in todo:
		_rd.draw_list_set_push_constant(l, PackedInt32Array([q[0], 0, q[1], 0]).to_byte_array(), 16); _rd.draw_list_draw(l, false, 1 if q[0] == 4 else q[1], 3 if q[0] == 4 else 6)
	_rd.draw_list_end(); runs += 1

func _make_noise() -> void:
	var r := RandomNumberGenerator.new(); r.seed = 992; var px := PackedByteArray(); px.resize(4096); for i in 4096: px[i] = r.randi() & 255
	var f := RDTextureFormat.new(); f.width = 64; f.height = 64; f.format = RenderingDevice.DATA_FORMAT_R8_UNORM; f.usage_bits = RenderingDevice.TEXTURE_USAGE_SAMPLING_BIT | RenderingDevice.TEXTURE_USAGE_CAN_UPDATE_BIT
	_noise = _rd.texture_create(f, RDTextureView.new(), [px]); var q := RDSamplerState.new(); q.mag_filter = RenderingDevice.SAMPLER_FILTER_LINEAR; q.min_filter = RenderingDevice.SAMPLER_FILTER_LINEAR; q.repeat_u = RenderingDevice.SAMPLER_REPEAT_MODE_REPEAT; q.repeat_v = RenderingDevice.SAMPLER_REPEAT_MODE_REPEAT; _soft = _rd.sampler_create(q)

## Colours come multiplied by their cover. The alpha of the picture is the upscaler's mask for things without motion of their own: the cover is added there too.
func _pipeline(fmt: int) -> RID:
	var a := RDPipelineColorBlendStateAttachment.new(); a.enable_blend = true
	a.src_color_blend_factor = RenderingDevice.BLEND_FACTOR_ONE; a.dst_color_blend_factor = RenderingDevice.BLEND_FACTOR_ONE_MINUS_SRC_ALPHA; a.src_alpha_blend_factor = RenderingDevice.BLEND_FACTOR_ONE; a.dst_alpha_blend_factor = RenderingDevice.BLEND_FACTOR_ONE_MINUS_SRC_ALPHA
	var c := RDPipelineColorBlendState.new(); c.attachments = [a]
	return _rd.render_pipeline_create(_shader, fmt, -1, RenderingDevice.RENDER_PRIMITIVE_TRIANGLES, RDPipelineRasterizationState.new(), RDPipelineMultisampleState.new(), RDPipelineDepthStencilState.new(), c)
