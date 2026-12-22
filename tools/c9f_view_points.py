# Camera points for C9f: for each coastal site, the highest land pixel within 40 m of the sea (variant S truth), and the
# bearing that looks from the sea towards the land there. Run: /opt/homebrew/bin/python3 -I tools/c9f_view_points.py < /dev/null
import glob, json, os
import numpy as np
from osgeo import gdal
gdal.UseExceptions()
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import importlib.util as iu
sp = iu.spec_from_file_location("eq", os.path.join(root, "tools", "eqhealpix.py")); eq = iu.module_from_spec(sp); sp.loader.exec_module(eq)
W = 512; res = {}
for site in ("chikyu", "shiripa"):
    src = os.path.join(root, f"work_{site}", "n13")
    tiles = sorted(tuple(map(int, os.path.basename(f).split(".")[0].split("_"))) for f in glob.glob(os.path.join(src, "*.h.npy")))
    ix0, iy0 = min(t[0] for t in tiles), min(t[1] for t in tiles)
    nx, ny = max(t[0] for t in tiles) - ix0 + 1, max(t[1] for t in tiles) - iy0 + 1
    H = np.full((ny * W, nx * W), np.nan, np.float32); L = np.zeros((ny * W, nx * W), np.uint8)
    for ix, iy in tiles:
        sl = (slice((iy - iy0) * W, (iy - iy0 + 1) * W), slice((ix - ix0) * W, (ix - ix0 + 1) * W))
        H[sl] = np.load(os.path.join(src, f"{ix}_{iy}.h.npy")); L[sl] = np.load(os.path.join(src, f"{ix}_{iy}.l.npy"))
    sea = (L == 4) & (H <= 2.0); land = (~np.isnan(H)) & ~sea
    mem = gdal.GetDriverByName("MEM")
    a = mem.Create("", sea.shape[1], sea.shape[0], 1, gdal.GDT_Byte); a.GetRasterBand(1).WriteArray(sea.astype(np.uint8))
    d = mem.Create("", sea.shape[1], sea.shape[0], 1, gdal.GDT_Float32)
    gdal.ComputeProximity(a.GetRasterBand(1), d.GetRasterBand(1), ["VALUES=1", "DISTUNITS=PIXEL", "MAXDIST=40", "NODATA=1e9"])
    dist = d.GetRasterBand(1).ReadAsArray() * 1.55
    # keep away from the data rectangle: at least 400 px (620 m) inside
    inner = np.zeros_like(land); inner[400:-400, 400:-400] = True
    cand = land & (dist <= 40) & inner
    idx = np.where(cand, H, -1e9); j = np.unravel_index(np.argmax(idx), idx.shape)
    # direction to the sea within 600 m (pixels), in grid axes (col, row); row grows northwards in a face (row 0 south)
    r = 390; blk = sea[max(j[0] - r, 0):j[0] + r, max(j[1] - r, 0):j[1] + r]
    rr, cc = np.nonzero(blk); vy = rr.mean() - (j[0] - max(j[0] - r, 0)); vx = cc.mean() - (j[1] - max(j[1] - r, 0))
    def lonlat(rowpx, colpx):
        f, x, y = None, None, None
        ix = ix0 + colpx // W; iy = iy0 + rowpx // W
        lon, lat = eq.pixel_lonlat(13, 1, ix, iy, W, colpx % W, rowpx % W)
        return float(lon), float(lat)
    lon, lat = lonlat(j[0], j[1])
    lon2, lat2 = lonlat(int(round(j[0] + vy)), int(round(j[1] + vx)))      # mean sea position
    k = np.cos(np.radians(lat)); bearing_to_sea = (np.degrees(np.arctan2((lon2 - lon) * k, lat2 - lat))) % 360
    res[site] = {"lon": round(lon, 5), "lat": round(lat, 5), "height": float(H[j]), "bearing_to_sea": round(float(bearing_to_sea), 1), "bearing_look_landward": round(float((bearing_to_sea + 180) % 360), 1)}
print(json.dumps(res))
json.dump(res, open(os.path.join(root, "work", "c9f_points.json"), "w"))
