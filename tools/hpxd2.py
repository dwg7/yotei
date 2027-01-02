# hpxd versions 1 and 2 for EqualTiles elevation: closed-loop encoder, a numpy model of the decoder, PMTiles v3 writer.
# Written from the CC0 decoder of yuiseki/maplibre-gl-equaltiles (src/dem.ts) and the PMTiles v3 specification.
# The decoder model reproduces, operation for operation, what dem.ts computes (see decode_tile), because the encoder
# is closed loop: each tile is predicted from the DECODED parent, as the reader will do. Licence: CC0 planned (Y8).
#
# Tile (inflated): "HD", version (1 if div == 1 else 2), flags (bit 0: mask follows), tol (u8), width (u16 LE),
# [version 2: div (u8)], [mask: width^2/8 bytes, row-major, low bit first, 1 = valid], then one zigzag varint per valid
# pixel. Stored as raw DEFLATE. Height = round(prediction * div) / div + q * (2 tol + 1) / div; the prediction is the
# parent quadrant stretched 2x bilinearly (pixel centres aligned); 0 where a parent neighbour is invalid; a root tile
# has no prediction (height = q * step); an invalid pixel shows the unrounded prediction (root: 0).
import json, os, struct, zlib
import numpy as np

W = 512


def _axes(ox):
    """Column (or row) indices and weights of the 2x stretch, as dem.ts predictChild/decodeChildHeights."""
    u = ox + np.arange(W) * 0.5 - 0.25
    u = np.clip(u, 0, W - 1)
    c0 = np.floor(u).astype(np.int64)
    c1 = np.where(c0 < W - 1, c0 + 1, W - 1)
    return c0, c1, u - c0


def predict(parent_fill, parent_valid, child, div):
    """Returns (h, ok): h float64 bilinear stretch of the parent's quadrant (unrounded); ok = all 4 parent neighbours valid."""
    ox, oy = (child & 1) * (W // 2), (child >> 1) * (W // 2)
    c0, c1, fx = _axes(ox)
    r0, r1, fy = _axes(oy)
    P = parent_fill.astype(np.float64)
    fx0, fy0 = (1 - fx)[None, :], (1 - fy)[:, None]
    fxx, fyy = fx[None, :], fy[:, None]
    p00, p01 = P[r0][:, c0], P[r0][:, c1]
    p10, p11 = P[r1][:, c0], P[r1][:, c1]
    h = (p00 * fx0 + p01 * fxx) * fy0 + (p10 * fx0 + p11 * fxx) * fyy
    if parent_valid is None:
        ok = np.ones((W, W), dtype=bool)
    else:
        V = parent_valid
        ok = V[r0][:, c0] & V[r0][:, c1] & V[r1][:, c0] & V[r1][:, c1]
    return h, ok


def _round_half_up(x):
    return np.floor(x + 0.5)


def decode_tile(q_full, valid, tol, div, parent=None, child=0):
    """The decoder's result for one tile. q_full: int array (W, W) with q at valid pixels (ignored elsewhere);
    valid: bool (W, W) or None; parent: (fill float32, valid bool or None) or None for a root tile.
    Returns (fill float32 (W, W), valid)."""
    step = (2 * tol + 1) / div
    inv = 1.0 / div
    if parent is None:
        fill = (q_full.astype(np.float64) * step)
        if valid is not None:
            fill = np.where(valid, fill, 0.0)
        return fill.astype(np.float32), valid
    h, ok = predict(parent[0], parent[1], child, div)
    base = np.where(ok, (_round_half_up(h * div) if div != 1 else _round_half_up(h)) * (inv if div != 1 else 1.0), 0.0)
    val = base + q_full.astype(np.float64) * step
    if valid is not None:
        val = np.where(valid, val, h)
    return val.astype(np.float32), valid


def encode_tile(height, tol, div, parent=None, child=0, level=9):
    """height: float32 (W, W) with NaN for invalid. Returns (stored bytes, decoded fill, decoded valid, q count) or None if
    no pixel is valid."""
    valid = ~np.isnan(height)
    if not valid.any():
        return None
    allvalid = bool(valid.all())
    step = (2 * tol + 1) / div
    if parent is None:
        base = np.zeros((W, W))
    else:
        h, ok = predict(parent[0], parent[1], child, div)
        base = np.where(ok, (_round_half_up(h * div) if div != 1 else _round_half_up(h)) * (1.0 / div if div != 1 else 1.0), 0.0)
    t = np.where(valid, height.astype(np.float64), 0.0)
    q = np.rint((t - base) / step).astype(np.int64)
    q = np.where(valid, q, 0)
    fill, _ = decode_tile(q, None if allvalid else valid, tol, div, parent, child)
    qv = q[valid]                       # row-major order of valid pixels
    zz = ((qv << 1) ^ (qv >> 63)).astype(np.uint64)
    payload = _varints(zz)
    version = 1 if div == 1 else 2
    head = b"HD" + bytes([version, 0 if allvalid else 1, tol]) + struct.pack("<H", W) + (bytes([div]) if version == 2 else b"")
    mask = b"" if allvalid else np.packbits(valid.ravel(), bitorder="little").tobytes()
    raw = head + mask + payload
    co = zlib.compressobj(level, zlib.DEFLATED, -15)
    stored = co.compress(raw) + co.flush()
    return stored, fill, (None if allvalid else valid), int(qv.size)


def _varints(zz):
    n = np.ones(zz.shape, dtype=np.int64)
    for s in (7, 14, 21, 28):
        n += (zz >= (np.uint64(1) << np.uint64(s)))
    out = np.zeros((zz.size, 5), dtype=np.uint8)
    for k in range(5):
        byte = ((zz >> np.uint64(7 * k)) & np.uint64(0x7F)).astype(np.uint8)
        cont = (n > k + 1).astype(np.uint8) << 7
        out[:, k] = byte | cont
    keep = np.arange(5)[None, :] < n[:, None]
    return out[keep].tobytes()


# ----------------------------------------------------------------------------------------------- PMTiles v3

def tile_id(z, x, y):
    acc = (4 ** z - 1) // 3
    n = 1 << z
    d = 0
    s = n // 2
    while s > 0:
        rx = 1 if (x & s) else 0
        ry = 1 if (y & s) else 0
        d += s * s * ((3 * rx) ^ ry)
        if ry == 0:
            if rx == 1:
                x = n - 1 - x
                y = n - 1 - y
            x, y = y, x
        s //= 2
    return acc + d


def _varint(v):
    out = bytearray()
    while v >= 0x80:
        out.append((v & 0x7F) | 0x80)
        v >>= 7
    out.append(v)
    return bytes(out)


def write_pmtiles(path, tiles, metadata, bounds, zoom_range):
    """tiles: dict {(z, x, y): bytes, the path of a file holding them, or (path, offset, length) within a file}. One root directory (uncompressed), clustered, tile data without compression."""
    items = sorted((tile_id(z, x, y), data) for (z, x, y), data in tiles.items())
    entries, offset = [], 0
    for tid, data in items:
        size = os.path.getsize(data) if isinstance(data, str) else data[2] if isinstance(data, tuple) else len(data)
        entries.append((tid, offset, size))
        offset += size
    d = bytearray(_varint(len(entries)))
    last = 0
    for tid, _, _ in entries:
        d += _varint(tid - last); last = tid
    for _ in entries:
        d += _varint(1)
    for _, _, ln in entries:
        d += _varint(ln)
    prev_end = None
    for _, off, ln in entries:
        d += _varint(0 if prev_end == off else off + 1)
        prev_end = off + ln
    root = bytes(d)
    meta = json.dumps(metadata, separators=(",", ":")).encode()
    root_off = 127
    meta_off = root_off + len(root)
    data_off = meta_off + len(meta)
    lon0, lat0, lon1, lat1 = bounds
    hdr = bytearray(b"PMTiles" + bytes([3]))
    hdr += struct.pack("<11Q", root_off, len(root), meta_off, len(meta), data_off, 0, data_off, offset, len(entries), len(entries), len(entries))
    hdr += bytes([1, 1, 1, 0, zoom_range[0], zoom_range[1]])      # clustered, internal none, tile none, type unknown
    hdr += struct.pack("<4i", *(int(round(v * 1e7)) for v in (lon0, lat0, lon1, lat1)))
    hdr += bytes([zoom_range[1]]) + struct.pack("<2i", int(round((lon0 + lon1) / 2 * 1e7)), int(round((lat0 + lat1) / 2 * 1e7)))
    assert len(hdr) == 127, len(hdr)
    with open(path, "wb") as fh:
        fh.write(hdr); fh.write(root); fh.write(meta)
        sources = {}                    # a few open files at a time, the least recently used closed first
        for _, data in items:
            if isinstance(data, tuple):
                src = sources.pop(data[0], None) or open(data[0], "rb")
                sources[data[0]] = src
                if len(sources) > 64:
                    sources.pop(next(iter(sources))).close()
                src.seek(data[1]); fh.write(src.read(data[2]))
            elif isinstance(data, str):
                with open(data, "rb") as part:
                    fh.write(part.read())
            else:
                fh.write(data)
    return len(root), len(meta), offset
