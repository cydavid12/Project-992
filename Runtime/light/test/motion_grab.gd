extends "res://core/capture.gd"
## Replaces the app's capture in a scratch copy: after `frames` it writes 60 consecutive small pictures <shot>_000.png ... (motion.sh)
func _shot() -> void:
	var out: String = main.opt.text("shot")
	for i in int(main.opt.num("frames", 40)): await RenderingServer.frame_post_draw
	for i in int(main.opt.num("grab", 60)):
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png("%s_%03d.png" % [out.get_basename(), i])
	get_tree().quit()
