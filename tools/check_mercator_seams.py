# Edge continuity of the Mercator Terrarium tiles the plugin builds from our bundle (work/mtiles/<tag>/<z>/<x>/<y>.png):
# for every pair of adjacent tiles, mean |height step| across the edge divided by the mean step inside the two tiles.
# Run: /opt/homebrew/bin/python3 -I tools/check_mercator_seams.py <tag> <z> < /dev/null
import os, sys, glob
import numpy as np
from osgeo import gdal
gdal.UseExceptions()
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
tag, z = sys.argv[1], int(sys.argv[2])
tiles = {}
for f in glob.glob(os.path.join(root, "work", "mtiles", tag, str(z), "*", "*.png")):
    x = int(os.path.basename(os.path.dirname(f))); y = int(os.path.basename(f)[:-4])
    a = gdal.Open(f).ReadAsArray().astype(np.float64)
    tiles[(x, y)] = a[0] * 256 + a[1] + a[2] / 256 - 32768
rows = []
for (x, y), A in sorted(tiles.items()):
    inner = np.mean(np.abs(np.diff(A, axis=0)))
    if (x, y + 1) in tiles:          # tile below (y grows southwards): last row of A vs first row of B
        B = tiles[(x, y + 1)]
        e = np.abs(B[0, :] - A[-1, :]); rows.append(("h-edge", x, y, e.mean() / max(np.mean(np.abs(np.diff(B, axis=0))) + inner, 1e-9) * 2, e.max()))
    inner_c = np.mean(np.abs(np.diff(A, axis=1)))
    if (x + 1, y) in tiles:
        B = tiles[(x + 1, y)]
        e = np.abs(B[:, 0] - A[:, -1]); rows.append(("v-edge", x, y, e.mean() / max(np.mean(np.abs(np.diff(B, axis=1))) + inner_c, 1e-9) * 2, e.max()))
r = np.array([t[3] for t in rows])
print(f"{tag} z{z}: {len(rows)} tile edges; step ratio (edge / inside): median {np.median(r):.2f}, max {r.max():.2f}; edges with ratio > 1.5: {(r > 1.5).sum()}")
for t in sorted(rows, key=lambda t: -t[3])[:4]:
    print("   worst:", t[0], "tile", t[1], t[2], "ratio %.2f" % t[3], "max abs step across edge %.1f m" % t[4])
