# EqualTiles A geometry in numpy: HEALPix face coordinates <-> (lon, lat) with the authalic latitude.
# Written from EqualTiles SPEC.md sections 2 to 5 (CC BY 4.0) and the HEALPix projection (Gorski et al. 2005);
# checked against the MIT reference vendor/healpix.ts by tools/check_eqhealpix.py. Licence: CC0 planned (Y8).
import numpy as np

JRLL = np.array([2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4])
JPLL = np.array([1, 3, 5, 7, 0, 2, 4, 6, 1, 3, 5, 7])

ELLIPSOIDS = {
    "WGS84": 0.0066943799901413165,   # e^2 = f(2 - f), f = 1/298.257223563
    "GRS80": 0.006694380022900787,    # f = 1/298.257222101
}
# Yotei declares GRS80 (Y10): the ellipsoid of JGD2011/JGD2024, the datum of the source data.
DEFAULT_ELLIPSOID = "GRS80"


def _q(sinphi, e2):
    e = np.sqrt(e2)
    return (1 - e2) * (sinphi / (1 - e2 * sinphi**2) + np.arctanh(e * sinphi) / e)


def geodetic_to_z(lat_deg, ellipsoid=DEFAULT_ELLIPSOID):
    """z = sin(authalic latitude) of a geodetic latitude in degrees (SPEC section 2).
    ellipsoid="SPHERE_GEODETIC" gives z = sin(lat), the pre-2026-12-08 convention (for tests only)."""
    s = np.sin(np.radians(np.clip(lat_deg, -90.0, 90.0)))
    if ellipsoid == "SPHERE_GEODETIC":
        return s
    e2 = ELLIPSOIDS[ellipsoid]
    return _q(s, e2) / _q(1.0, e2)


def z_to_geodetic(z, ellipsoid=DEFAULT_ELLIPSOID):
    """Inverse of geodetic_to_z, Newton iteration on q(phi) = z q(pi/2); degrees."""
    z = np.asarray(z, dtype=np.float64)
    if ellipsoid == "SPHERE_GEODETIC":
        return np.degrees(np.arcsin(np.clip(z, -1, 1)))
    e2 = ELLIPSOIDS[ellipsoid]
    qp = _q(1.0, e2)
    target = np.clip(z, -1, 1) * qp
    phi = np.arcsin(np.clip(z, -1, 1))          # authalic latitude as the first guess
    for _ in range(8):
        s, c = np.sin(phi), np.cos(phi)
        f = _q(np.clip(s, -1 + 1e-15, 1 - 1e-15), e2) - target
        dq = 2 * (1 - e2) * c / (1 - e2 * s * s) ** 2
        step = f / np.maximum(dq, 1e-12)
        phi = phi - step
        if np.max(np.abs(step)) < 1e-15:
            break
    return np.degrees(phi)


def xyf_to_zphi(face, x, y):
    """Face coordinates (x along ix, y along iy, in [0,1)) -> (z, phi in [0, 2 pi)). healpix_base xyf2loc."""
    face = np.asarray(face)
    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    jr = JRLL[face] - x - y
    eq = (face >= 4) & (face < 8)
    north = (jr < 1) & ~eq
    south = (jr > 3) & ~eq
    nr = np.where(north, jr, np.where(south, 4 - jr, 1.0))
    z = np.where(north, 1 - nr * nr / 3, np.where(south, nr * nr / 3 - 1, (2 - jr) * 2 / 3))
    tmp = JPLL[face] * nr + x - y
    tmp = np.where(tmp < 0, tmp + 8 * nr, tmp)
    tmp = np.where(tmp >= 8 * nr, tmp - 8 * nr, tmp)
    with np.errstate(divide="ignore", invalid="ignore"):
        phi = np.where(nr < 1e-15, 0.0, (np.pi / 4) * tmp / nr)
    return z, phi


def xyf_to_lonlat(face, x, y, ellipsoid=DEFAULT_ELLIPSOID):
    z, phi = xyf_to_zphi(face, x, y)
    lon = np.degrees(phi)
    lon = np.where(lon >= 180, lon - 360, lon)
    return lon, z_to_geodetic(z, ellipsoid)


def zphi_to_xyf(z, phi):
    """(z, phi in radians) -> (face, x, y). healpix_base loc2pix."""
    z = np.asarray(z, dtype=np.float64)
    tt = np.mod(phi * 2 / np.pi, 4.0)
    tt = np.where(tt >= 4, 0.0, tt)
    za = np.abs(z)
    # equatorial belt
    jp = 0.5 + tt - 0.75 * z
    jm = 0.5 + tt + 0.75 * z
    ifp = np.floor(jp).astype(int)
    ifm = np.floor(jm).astype(int)
    face_eq = np.where(ifp == ifm, ifp | 4, np.where(ifp < ifm, ifp, ifm + 8))
    x_eq = jm - ifm
    y_eq = 1 - (jp - ifp)
    # polar caps
    ntt = np.minimum(3, np.floor(tt).astype(int))
    tp = tt - ntt
    tmp = np.sqrt(3 * (1 - np.minimum(za, 1.0)))
    jpp = tp * tmp
    jmp = (1 - tp) * tmp
    north = z > 0
    face_p = np.where(north, ntt, ntt + 8)
    x_p = np.where(north, 1 - jmp, jpp)
    y_p = np.where(north, 1 - jpp, jmp)
    belt = za <= 2 / 3
    face = np.where(belt, face_eq, face_p)
    x = np.where(belt, x_eq, x_p)
    y = np.where(belt, y_eq, y_p)
    x = np.clip(x, 0, 1 - 2.0**-53)
    y = np.clip(y, 0, 1 - 2.0**-53)
    return face, x, y


def lonlat_to_xyf(lon, lat, ellipsoid=DEFAULT_ELLIPSOID):
    phi = np.mod(np.radians(np.asarray(lon, dtype=np.float64)), 2 * np.pi)
    return zphi_to_xyf(geodetic_to_z(lat, ellipsoid), phi)


def pixel_lonlat(order, face, ix, iy, W, cols, rows, ellipsoid=DEFAULT_ELLIPSOID):
    """Centres of pixels (cols, rows may be fractional for sub-samples) of tile (order, face, ix, iy) of width W."""
    n = 2.0**order
    x = (ix + (np.asarray(cols, dtype=np.float64) + 0.5) / W) / n
    y = (iy + (np.asarray(rows, dtype=np.float64) + 0.5) / W) / n
    return xyf_to_lonlat(face, x, y, ellipsoid)
