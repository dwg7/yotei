# Post-hoc: what candidate rewordings of C9e would give on the blended result (10 m limit, Y13). Changes no criterion.
# A tier-boundary pair is "closable" when the two tiers differ by at most 10 m under the finer pixel (the offset the blend
# is allowed to remove), "cliff" when they differ by more, "no data under" when the coarser tier is absent there.
# The inside step is taken from the composite BEFORE blending, so that bending the coarse side cannot help the ratio.
# Run: .venv/bin/python -I tools/c9e_options.py < /dev/null
import glob, os
import numpy as np
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); W = 512
for site in ("chikyu", "shiripa"):
    base = os.path.join(root, f"work_{site}")
    tiles = sorted(tuple(map(int, os.path.basename(f).split(".")[0].split("_"))) for f in glob.glob(os.path.join(base, "n13", "*.h.npy")))
    ix0, iy0 = min(t[0] for t in tiles), min(t[1] for t in tiles)
    shape = ((max(t[1] for t in tiles) - iy0 + 1) * W, (max(t[0] for t in tiles) - ix0 + 1) * W)

    def mos(d, name, dtype=np.float32, fill=np.nan):
        a = np.full(shape, fill, dtype=dtype)
        for ix, iy in tiles:
            f = os.path.join(d, f"{ix}_{iy}.{name}.npy")
            if os.path.exists(f):
                a[(iy - iy0) * W:(iy - iy0 + 1) * W, (ix - ix0) * W:(ix - ix0 + 1) * W] = np.load(f)
        return a

    L = mos(os.path.join(base, "n13"), "l", np.uint8, 0); H0 = mos(os.path.join(base, "n13"), "h")
    F = mos(os.path.join(root, f"work_{site}_F10", "n13"), "h")
    lay = {t: mos(os.path.join(base, "n13L"), f"t{t}") for t in (1, 2, 3)}
    land = (~np.isnan(H0)) & ~((L == 4) & (H0 <= 2.0))
    for t1, t2, name in ((1, 2, "1m|5m"), (2, 3, "5m|10m"), (1, 3, "1m|10m")):
        cross, off, inside = [], [], []
        for ax in (0, 1):
            cut = lambda a, k: (a[:-1] if k == 0 else a[1:]) if ax == 0 else (a[:, :-1] if k == 0 else a[:, 1:])
            la, lb = cut(L, 0), cut(L, 1)
            m = cut(land, 0) & cut(land, 1)
            d_blend = np.abs(cut(F, 0) - cut(F, 1)); d0 = np.abs(cut(H0, 0) - cut(H0, 1))
            diff = lay[t1] - lay[t2]
            for first, sel in ((0, m & (la == t1) & (lb == t2)), (1, m & (la == t2) & (lb == t1))):
                cross.append(d_blend[sel]); off.append(np.abs(cut(diff, first))[sel])      # offset under the finer pixel
            inside.append(d0[m & (la == lb) & ((la == t1) | (la == t2))])
        c, o, i = np.concatenate(cross), np.concatenate(off), np.concatenate(inside)
        if not c.size:
            continue
        closable = o <= 10; cliff = o > 10; nodata = np.isnan(o)
        cc = c[closable]
        print(f"{site} {name}: pairs {c.size}; closable {closable.mean()*100:.1f}% cliff {cliff.mean()*100:.1f}% none-under {nodata.mean()*100:.1f}% | "
              f"mean ratio on closable {cc.mean()/i.mean():.2f} | median closable {np.median(cc):.2f} inside {np.median(i):.2f} | p95 closable {np.percentile(cc,95):.2f} inside {np.percentile(i,95):.2f} -> ratio {np.percentile(cc,95)/np.percentile(i,95):.2f}")
