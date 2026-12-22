# C5: height step across tile edges divided by the step inside tiles, Norder 13, on decoded grids (work/dec) and on the
# float grids (work/n13) for reference. Pairs of horizontally and vertically adjacent tiles that both exist.
# Run: /opt/homebrew/bin/python3 -I tools/check_seams.py < /dev/null
import os, numpy as np
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W = 512
def tiles():
    return sorted(tuple(map(int, f.split(".")[0].split("_"))) for f in os.listdir(os.path.join(root, "work", "n13")) if f.endswith(".h.npy"))
def get(kind, ix, iy):
    if kind == "decoded":
        return np.fromfile(os.path.join(root, "work", "dec", "13", f"{ix}_{iy}.f32"), dtype=np.float32).reshape(W, W)
    return np.load(os.path.join(root, "work", "n13", f"{ix}_{iy}.h.npy"))
T = set(tiles())
for kind in ("float", "decoded"):
    edge, inner, ne, ni = 0.0, 0.0, 0, 0
    for (ix, iy) in sorted(T):
        A = get(kind, ix, iy).astype(np.float64)
        inner += np.abs(np.diff(A, axis=1)).sum() + np.abs(np.diff(A, axis=0)).sum(); ni += A[:, 1:].size + A[1:, :].size
        if (ix + 1, iy) in T:      # neighbour along ix = next columns
            B = get(kind, ix + 1, iy).astype(np.float64)
            edge += np.abs(B[:, 0] - A[:, -1]).sum(); ne += W
        if (ix, iy + 1) in T:      # neighbour along iy = next rows
            B = get(kind, ix, iy + 1).astype(np.float64)
            edge += np.abs(B[0, :] - A[-1, :]).sum(); ne += W
    print(f"{kind:8s}: mean step across tile edges {edge / ne:.4f} m ({ne} pairs), inside tiles {inner / ni:.4f} m, ratio {edge / ne / (inner / ni):.3f}")
