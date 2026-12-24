"""Applies Effects/settings.json to a scene. The only place render, blur and colour values are set."""
from state import settings


def apply(scene, quality="draft", scale=100):
    s = settings(); r, c, m, t = s["render"], s["colour"], s["motion_blur"], s["timing"]
    rd, cy = scene.render, scene.cycles
    rd.engine = r["engine"]
    rd.resolution_x, rd.resolution_y, rd.resolution_percentage = r["width"], r["height"], scale
    rd.fps, rd.fps_base = t["fps"], t["fps_base"]
    rd.use_motion_blur = m["enabled"]
    rd.motion_blur_shutter = m["shutter_frames"]
    rd.motion_blur_position = m["position"]
    rd.filter_size = r["filter_width_px"]
    f = quality == "final"
    cy.device = "CPU" if not _gpu() else "GPU"
    cy.samples = r["samples_final" if f else "samples_draft"]
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = r["adaptive_threshold_final" if f else "adaptive_threshold_draft"]
    cy.use_denoising = True
    cy.denoiser = r["denoiser"]
    cy.denoising_input_passes = r["denoise_input"]
    b = r["bounces"]
    cy.max_bounces, cy.diffuse_bounces, cy.glossy_bounces = b["total"], b["diffuse"], b["glossy"]
    cy.transmission_bounces, cy.transparent_max_bounces, cy.volume_bounces = b["transmission"], b["transparent"], b["volume"]
    cy.sample_clamp_direct, cy.sample_clamp_indirect = r["clamp_direct"], r["clamp_indirect"]
    cy.caustics_reflective, cy.caustics_refractive = r["caustics_reflective"], r["caustics_refractive"]
    cy.use_light_tree = r["light_tree"]
    cy.volume_biased = True
    cy.volume_max_steps = r["volume_max_steps"]
    for vl in scene.view_layers:
        vl.use_pass_z = True
        vl.pass_alpha_threshold = s["passes"]["alpha_threshold"]
    v = scene.view_settings
    scene.display_settings.display_device = c["display"]
    v.view_transform = c["view_transform"]
    v.look = c["look"]
    v.exposure, v.gamma = c["exposure_ev"], c["gamma"]
    return s


def _gpu():
    """Use a GPU only when Blender already has one enabled (Metal on the Mac)."""
    import bpy
    a = bpy.context.preferences.addons.get("cycles")
    return bool(a and a.preferences.compute_device_type not in ("NONE", "") and
                any(d.use and d.type != "CPU" for d in a.preferences.devices))


def ffmpeg_args(mac=True):
    """Encoder arguments for a PNG sequence master, from the same settings file."""
    e = settings()["encode"]
    a = ["-c:v", e["encoder_mac"] if mac else e["encoder_software"], "-pix_fmt", "p010le" if mac else e["pixel_format"],
         "-profile:v", e["profile"], "-tag:v", e["tag"], "-b:v", f'{e["bitrate_mbps"]}M', "-maxrate", f'{e["maxrate_mbps"]}M',
         "-bufsize", f'{e["bufsize_mbit"]}M', "-g", str(e["gop_frames"]), "-color_primaries", e["primaries"],
         "-color_trc", e["transfer"], "-colorspace", e["matrix"], "-color_range", e["range"]]
    vf = "scale=out_color_matrix=bt709:out_range=tv"
    if not mac:
        a += ["-x265-params", f'keyint={e["gop_frames"]}:min-keyint={e["gop_frames"]}:open-gop=0:scenecut=0']
    return ["-vf", vf] + a
