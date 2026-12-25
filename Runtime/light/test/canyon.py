"""A street canyon for judging indirect light. python3 canyon.py > canyon.json   boxes: centre, size, colour (Godot axes, metres)"""
import json, random
r = random.Random(4); B = [[[0, -.5, -60], [400, 1, 500], [.12, .12, .125]]]
for side in (-1, 1):
    for z0, y0 in ((10, 0),):
        z = z0
        for k in range(9):
            w = r.uniform(14, 24); h = r.uniform(14, 34); c = [[.62, .55, .44], [.5, .17, .12], [.7, .7, .68], [.3, .36, .42]][(k + (side > 0)) % 4]
            B.append([[side * (11 + 9), h / 2, z - w / 2], [18, h, w - .02], c])
            if k in (1, 4): B.append([[side * 9.4, 3.9, z - w / 2], [3.2, .3, w * .8], [.75, .74, .7]])     # canopy
            z -= w
    B.append([[side * 9, .075, -60], [4, .15, 300], [.42, .41, .39]])                                        # pavement
B += [[[-3.2, .75, -9], [1.8, 1.1, 4.4], [.6, .62, .65]], [[3.4, .8, -20], [1.9, 1.2, 4.6], [.45, .04, .03]], [[8.8, 1.6, -13], [1.2, 3, 1.2], [.1, .3, .12]]]
json.dump(B, open("canyon.json", "w"))
