"""Step 4: bleed colour under the impostor's transparent pixels and compress it. finish.py NODE_DIR OUT_DIR..."""
import os, subprocess, sys
import numpy as np
from PIL import Image
from scipy import ndimage
jobs = []
for o in sys.argv[2:]:
    a = np.asarray(Image.open(o + "/imp_albedo.png").convert("RGBA")); n = np.asarray(Image.open(o + "/imp_normal.png").convert("RGBA"))
    ii = ndimage.distance_transform_edt(a[..., 3] < 200, return_distances=False, return_indices=True)
    Image.fromarray(np.dstack([a[ii[0], ii[1], :3], a[..., 3]])).save(o + "/t_imp_albedo.png"); Image.fromarray(n[ii[0], ii[1], :3]).save(o + "/t_imp_normal.png")
    jobs += [o + "/t_imp_albedo.png", o + "/imp_albedo.ktx2", "srgb", o + "/t_imp_normal.png", o + "/imp_normal.ktx2", "linear"]
subprocess.run(["node", os.path.dirname(os.path.abspath(__file__)) + "/encode.mjs", sys.argv[1]] + jobs, check=True, stdout=subprocess.DEVNULL)
