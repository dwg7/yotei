# Which source files an area needs: those whose bounds.csv rectangle (Web Mercator) comes near the data window.
# Used by pilot_inventory.py (to list the inputs) and editions.py (to see whether that list would change).
import csv, math, os

TIERS = ["jpnational1", "jpnational5", "jpnational10", "jpnationalsea"]
VIEW_KM = 10
R = 6378137.0


def merc(lon, lat):
    return (R * math.radians(lon), R * math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)))


def select(src, window, lat0):
    """{tier: (file names listed in bounds.csv for this window, those of them present on disk)}"""
    m0 = merc(window[0], window[1]); m1 = merc(window[2], window[3])
    out = {}
    for tier in TIERS:
        # the page lets the map move VIEW_KM beyond the window, and that margin is made from the same tiers (outside.py);
        # the sea tier also fills the rest of the coarse tiles, so it is taken further out
        far = (25000 if tier == "jpnationalsea" else VIEW_KM * 1000 + 3500) / math.cos(math.radians(lat0))
        files = []
        with open(os.path.join(src, tier, "bounds.csv")) as fh:
            for r in csv.DictReader(fh):
                l, b, rr, t = float(r["left"]), float(r["bottom"]), float(r["right"]), float(r["top"])
                if rr > m0[0] - far and l < m1[0] + far and t > m0[1] - far and b < m1[1] + far:
                    files.append(r["filename"])
        out[tier] = (sorted(files), sorted(fn for fn in files if os.path.exists(os.path.join(src, tier, fn))))
    return out
