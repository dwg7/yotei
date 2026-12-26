# Seam blending between the GSI tiers (C9e; numpy and scipy, from the local .venv). Rule: the finer tier is never changed. Outside its edge the
# coarser data is shifted to meet it: with d = finer - coarser at the finer tier's edge pixels, a coarser pixel x at
# distance r from the nearest edge pixel gets  coarser(x) + w(r) * d,  w falling smoothly from 1 (r = 1) to 0
# (r = DIST). d is taken from the nearest edge pixel next to the edge and from a smoothed field further out (no
# streaks). Applied from coarse to fine (10 m under 5 m, then that under 1 m). The sea tier is never changed.
# Water that the coarser data holds as exactly 0 m (patches of about 1 ha or more; smaller ones are gaps in the 10 m data
# or land) is not shifted, and the shift grows from 0 over WATER pixels from it (Y41); else it became a hollow or a mound
# at the shore. The shift takes nothing below 0 m, unless the coarser value or the finer edge there is lower itself (Y41).
# The offset is limited to +-10 m (Y13). Writes work_<site>_F10/n13 (YOTEI_BLEND_CAP=0: no limit, work_<site>_F)
# from work_<site>/n13L (tools/resample.py --layers), tile by tile with a halo.
# Setup once: /opt/homebrew/bin/python3 -m venv --system-site-packages .venv && .venv/bin/python -m pip install scipy
# Run: YOTEI_SITE=chikyu .venv/bin/python -I tools/blend.py < /dev/null
import glob, json, os, shutil, sys, time
import numpy as np
from scipy import ndimage

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, DIST, SIGMA, RAMP, HALO = 512, 64, 8, 4, 384
FRINGE = 64   # pixels (about 100 m): no 10 m data this close to both the sea and the 1 m / 5 m data (Y15)
WATER = 8     # pixels (about 12 m, one 10 m post) from water at 0 m over which the shift comes in (Y41)
WATER_AREA = 4000   # pixels (about 1 ha): smaller patches at 0 m are not taken for water
CAP = float(os.environ.get("YOTEI_BLEND_CAP", "10"))   # edge offsets limited to +-CAP metres, a larger real step stays (Y13); 0 = no limit
RAMP = int(os.environ.get("YOTEI_BLEND_RAMP", str(RAMP)))   # pixels over which the edge offset turns into the smoothed one
SUFFIX = "_F" + (str(int(CAP)) if CAP > 0 else "") + (os.environ.get("YOTEI_BLEND_TAG", ""))


def nearest_seed(seed, reach):
    """for every pixel the (row, col) of the nearest seed and the Euclidean distance to it (exact; reach is unused)"""
    dist, (sr, sc) = ndimage.distance_transform_edt(~seed, return_indices=True)
    return sr, sc, dist


def gauss(a, sigma):
    return ndimage.gaussian_filter(a, sigma, mode="constant", cval=0.0, truncate=3.0)


def large(mask):
    """the patches of the mask with at least WATER_AREA pixels"""
    if not mask.any():
        return mask
    lab, _ = ndimage.label(mask)
    keep = np.bincount(lab.ravel()) >= WATER_AREA
    keep[0] = False
    return keep[lab]


def feather(fine, under):
    """composite of `fine` over `under` (both NaN where absent); returns (composite, edge offsets used)"""
    fv, uv = ~np.isnan(fine), ~np.isnan(under)
    out = np.where(fv, fine, under)
    other = ~fv & uv                                                 # coarser-only pixels
    if not fv.any() or not other.any():
        return out, np.zeros(0)
    nb = np.zeros_like(fv)
    nb[1:] |= other[:-1]; nb[:-1] |= other[1:]; nb[:, 1:] |= other[:, :-1]; nb[:, :-1] |= other[:, 1:]
    seed = fv & uv & nb
    if not seed.any():
        return out, np.zeros(0)
    d = np.where(seed, fine - under, 0).astype(np.float64)
    if CAP > 0:
        d = np.clip(d, -CAP, CAP)
    sr, sc, dist = nearest_seed(seed, DIST + 4 * SIGMA)
    zone = other & (dist <= DIST + 3 * SIGMA)
    near = np.zeros(d.shape); near[zone] = d[sr[zone], sc[zone]]
    num = gauss(near, SIGMA); den = gauss(zone.astype(np.float64), SIGMA)
    smooth = np.divide(num, den, out=np.zeros_like(num), where=den > 1e-12)
    s = np.clip((dist - 1) / RAMP, 0, 1)
    off = (1 - s) * near + s * smooth
    t = np.clip(1 - (dist - 1) / DIST, 0, 1)
    w = t * t * (3 - 2 * t)
    apply = other & (dist < DIST + 1)
    water = large(other & (under == 0))
    if (water & apply).any():
        w = w * np.clip(ndimage.distance_transform_edt(~water) / WATER, 0, 1)
    moved = under[apply] + w[apply] * off[apply]
    floor = np.minimum(np.minimum(under[apply], fine[sr[apply], sc[apply]]), 0)   # land is not pushed under 0 m (Y41)
    out[apply] = np.maximum(moved, floor).astype(np.float32)
    return out, d[seed]


def coastal_fringe(layers, h, l):
    """10 m pixels in the strip between the shoreline of the finer data and the sea: the finer coastline is kept"""
    ten = (l == 3)
    sea = (l == 4) & (h <= 2.0)
    fine = ~np.isnan(layers[1]) | ~np.isnan(layers[2])
    if not (ten.any() and sea.any() and fine.any()):
        return np.zeros(h.shape, dtype=bool)
    return ten & (ndimage.distance_transform_edt(~sea) <= FRINGE) & (ndimage.distance_transform_edt(~fine) <= FRINGE)


def apply_fringe(layers, h, l, sea_layer):
    """drop the 10 m tier in the fringe: those pixels get the sea tier's own value"""
    fr = coastal_fringe(layers, h, l)
    layers = {**layers, 3: np.where(fr, np.nan, layers[3]).astype(np.float32)}
    h = np.where(fr, sea_layer, h).astype(np.float32)
    l = np.where(fr, np.where(np.isnan(sea_layer), 0, 4), l).astype(np.uint8)
    h = np.where(clamp_sea(layers, h, l), 0.0, h).astype(np.float32)
    return layers, h, l


def clamp_sea(layers, h, l):
    """pixels of the sea tier that stand above 0 m in the same fringe (GLO-30's 30 m pixels carry the cliff out over
    the water that the finer data leaves empty): True where they are to be set to 0 m (Y22)"""
    up = (l == 4) & (h > 0)
    open_sea = (l == 4) & (h <= 2.0)
    fine = ~np.isnan(layers[1]) | ~np.isnan(layers[2])
    if not (up.any() and open_sea.any() and fine.any()):
        return np.zeros(h.shape, dtype=bool)
    return up & (ndimage.distance_transform_edt(~open_sea) <= FRINGE) & (ndimage.distance_transform_edt(~fine) <= FRINGE)


def blend(layers, h):
    """layers: dict tier -> array (NaN) for tiers 1..3; h: the priority composite including the sea tier"""
    comp = layers[3]
    offs = []
    for t in (2, 1):
        comp, o = feather(layers[t], comp); offs.append(o)
    return np.where(np.isnan(comp), h, comp).astype(np.float32), np.concatenate(offs)


def blend_tile(src, ix, iy):
    """(height, lineage) of one tile from the layers in src, looking one tile around it (HALO)"""
    def window(name, fill, halo):
        a = np.full((W + 2 * halo, W + 2 * halo), fill, dtype=np.float32)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                f = os.path.join(src, f"{ix + dx}_{iy + dy}.{name}.npy")
                if not os.path.exists(f):
                    continue
                y0 = halo + dy * W; x0 = halo + dx * W
                ys = slice(max(y0, 0), min(y0 + W, a.shape[0])); xs = slice(max(x0, 0), min(x0 + W, a.shape[1]))
                a[ys, xs] = np.load(f, mmap_mode="r")[ys.start - y0:ys.stop - y0, xs.start - x0:xs.stop - x0]
        return a

    h = np.load(os.path.join(src, f"{ix}_{iy}.h.npy")); l = np.load(os.path.join(src, f"{ix}_{iy}.l.npy"))
    layers = {t: window(f"t{t}", np.nan, HALO) for t in (1, 2, 3)}
    if sum((~np.isnan(a)).any() for a in layers.values()) > 1 or (l == 4).any():   # also 1 m and sea only (Y22)
        hw = window("h", np.nan, HALO)
        lw = window("l", 0, HALO).astype(np.uint8)
        layers, hw, lw = apply_fringe(layers, hw, lw, window("t4", np.nan, HALO))
        res, _ = blend(layers, hw)
        h = res[HALO:HALO + W, HALO:HALO + W].copy()
        l = lw[HALO:HALO + W, HALO:HALO + W].copy()
    return h, l


def main():
    import importlib.util as iu
    sp = iu.spec_from_file_location("site_", os.path.join(root, "tools", "site.py")); site = iu.module_from_spec(sp); sp.loader.exec_module(site)
    P = site.paths(root)
    src = os.path.join(P["work"], "n13L"); out = os.path.join(P["work"] + SUFFIX, "n13")
    shutil.rmtree(out, ignore_errors=True); os.makedirs(out)
    tiles = sorted(tuple(map(int, os.path.basename(f).split(".")[0].split("_"))) for f in glob.glob(os.path.join(src, "*.h.npy")))
    have = set(tiles)

    t0 = time.time()
    for i, (ix, iy) in enumerate(tiles):
        h, l = blend_tile(src, ix, iy)
        np.save(os.path.join(out, f"{ix}_{iy}.h.npy"), h); np.save(os.path.join(out, f"{ix}_{iy}.l.npy"), l)
    shutil.copyfile(P["inventory"], os.path.join(P["work"] + SUFFIX, "inventory.json"))
    print(f"blended {len(tiles)} tiles in {time.time() - t0:.0f} s -> {out}")


if __name__ == "__main__":
    main()
