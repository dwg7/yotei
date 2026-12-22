# Lists the Norder-13 tiles of the Yotei pilot area and the source files that cover them. Read-only.
# Run: /opt/homebrew/bin/python3 -I tools/pilot_inventory.py < /dev/null   (writes work/inventory.json)
import csv, json, math, os, importlib.util
import numpy as np

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("eqhealpix", os.path.join(root, "tools", "eqhealpix.py"))
eq = importlib.util.module_from_spec(spec); spec.loader.exec_module(eq)

# the folder of source tiers ({tier}/bounds.csv and GeoTIFFs); read only. Point it at new editions to rebuild from them.
SRC = os.environ.get("YOTEI_SOURCE_STORE", os.path.join(root, "source-store") )
SUMMIT = tuple(map(float, os.environ.get("YOTEI_CENTER", "140.8114,42.8253").split(",")))   # lon, lat; default Mt. Yotei
HALF_KM = float(os.environ.get("YOTEI_HALF_KM", "10"))
ORDER, W = 13, 512
VIEW_KM = 10

R = 6378137.0
def merc(lon, lat):
    return (R * math.radians(lon), R * math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)))

dlat = HALF_KM / 111.2
dlon = HALF_KM / (111.32 * math.cos(math.radians(SUMMIT[1])))
bbox = (SUMMIT[0] - dlon, SUMMIT[1] - dlat, SUMMIT[0] + dlon, SUMMIT[1] + dlat)   # lon0, lat0, lon1, lat1

# Tiles whose centre lies in the box: scan the face-index range of the corners.
corners_lon = [bbox[0], bbox[2], bbox[0], bbox[2]]; corners_lat = [bbox[1], bbox[1], bbox[3], bbox[3]]
f, x, y = eq.lonlat_to_xyf(np.array(corners_lon), np.array(corners_lat))
assert len(set(f.tolist())) == 1, "pilot area crosses a face"
face = int(f[0]); n = 2 ** ORDER
i0, i1 = int(x.min() * n) - 1, int(x.max() * n) + 1
j0, j1 = int(y.min() * n) - 1, int(y.max() * n) + 1
ii, jj = np.meshgrid(np.arange(i0, i1 + 1), np.arange(j0, j1 + 1), indexing="ij")
lon_c, lat_c = eq.xyf_to_lonlat(np.full(ii.shape, face), (ii + 0.5) / n, (jj + 0.5) / n)
keep = (lon_c >= bbox[0]) & (lon_c <= bbox[2]) & (lat_c >= bbox[1]) & (lat_c <= bbox[3])
tiles = sorted(zip(ii[keep].tolist(), jj[keep].tolist()))

# Footprint of all kept tiles (pixel-corner extremes) -> lon/lat window the sources must cover, plus a margin.
tx = np.array([t[0] for t in tiles]); ty = np.array([t[1] for t in tiles])
cl = []; cb = []
for (a, b) in [(0, 0), (1, 0), (0, 1), (1, 1)]:
    lo, la = eq.xyf_to_lonlat(np.full(tx.shape, face), (tx + a) / n, (ty + b) / n)
    cl.append(lo); cb.append(la)
cl = np.concatenate(cl); cb = np.concatenate(cb)
MARGIN = 0.002   # about 200 m, for the sub-sample footprint at the edges
win = (cl.min() - MARGIN, cb.min() - MARGIN, cl.max() + MARGIN, cb.max() + MARGIN)
m0 = merc(win[0], win[1]); m1 = merc(win[2], win[3])

inv = {}
for tier in ["jpnational1", "jpnational5", "jpnational10", "jpnationalsea"]:
    p = os.path.join(SRC, tier, "bounds.csv")
    # the page lets the map move VIEW_KM beyond the window, and that margin is made from the same tiers (outside.py);
    # the sea tier also fills the rest of the coarse tiles, so it is taken further out
    far = (25000 if tier == "jpnationalsea" else VIEW_KM * 1000 + 3500) / math.cos(math.radians(SUMMIT[1]))
    files = []
    with open(p) as fh:
        for r in csv.DictReader(fh):
            l, b, rr, t = float(r["left"]), float(r["bottom"]), float(r["right"]), float(r["top"])
            if rr > m0[0] - far and l < m1[0] + far and t > m0[1] - far and b < m1[1] + far:
                files.append(r["filename"])
    exist = [fn for fn in files if os.path.exists(os.path.join(SRC, tier, fn))]
    inv[tier] = {"listed": len(files), "present": len(exist), "files": sorted(exist)}

out = {"summit_lonlat": SUMMIT, "half_km": HALF_KM, "order": ORDER, "face": face, "tile_count": len(tiles),
       "ix_range": [min(tx.tolist()), max(tx.tolist())], "iy_range": [min(ty.tolist()), max(ty.tolist())],
       "tiles": tiles, "bbox_lonlat": bbox, "window_lonlat": win, "sources": inv,
       "view_lonlat": (win[0] - VIEW_KM / (111.32 * math.cos(math.radians(SUMMIT[1]))), win[1] - VIEW_KM / 111.2,
                       win[2] + VIEW_KM / (111.32 * math.cos(math.radians(SUMMIT[1]))), win[3] + VIEW_KM / 111.2)}
import importlib.util as _iu
_sp = _iu.spec_from_file_location("site_", os.path.join(root, "tools", "site.py")); _site = _iu.module_from_spec(_sp); _sp.loader.exec_module(_site)
P = _site.paths(root)
os.makedirs(os.path.dirname(P["inventory"]), exist_ok=True)
with open(P["inventory"], "w") as fh:
    json.dump(out, fh)
print("face", face, "tiles", len(tiles), "ix", out["ix_range"], "iy", out["iy_range"])
print("window lon/lat", [round(v, 4) for v in win])
for k, v in inv.items():
    sz = sum(os.path.getsize(os.path.join(SRC, k, fn)) for fn in v["files"])
    print(k, "listed", v["listed"], "present", v["present"], "size MB", round(sz / 1e6, 1))
