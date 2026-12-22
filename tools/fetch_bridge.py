# Fetches the bridge's public z16 Terrarium WebP tiles that cover the pilot window (read-only, public URL), 4 at a time.
# Run: /opt/homebrew/bin/python3 -I tools/fetch_bridge.py < /dev/null   (files go to work/bridge/16/{x}/{y}.webp)
import json, math, os, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "https://stars.optgeo.org/mapterhorn-japan-bridge"
Z = 16
w = json.load(open(os.path.join(root, "documentation", "reports", "pilot_inventory.json")))["window_lonlat"]

def tile(lon, lat, z):
    n = 2 ** z
    return int((lon + 180) / 360 * n), int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n)

x0, y1 = tile(w[0], w[1], Z); x1, y0 = tile(w[2], w[3], Z)
jobs = [(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)]

def get(xy):
    x, y = xy
    path = os.path.join(root, "work", "bridge", str(Z), str(x), f"{y}.webp")
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return xy, "have", os.path.getsize(path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    req = urllib.request.Request(f"{BASE}/{Z}/{x}/{y}", headers={"User-Agent": "yotei-pilot/0.1 (read-only comparison)"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read()
            with open(path + ".part", "wb") as fh:
                fh.write(data)
            os.replace(path + ".part", path)
            return xy, "ok", len(data)
        except Exception as e:      # 404 or network: retry, then report
            err = str(e)
            time.sleep(1 + attempt)
    return xy, "fail:" + err, 0

t0 = time.time(); stat = {"ok": 0, "have": 0}; fails = []; nbytes = 0
with ThreadPoolExecutor(4) as ex:
    for i, (xy, st, nb) in enumerate(ex.map(get, jobs), 1):
        if st in stat: stat[st] += 1
        else: fails.append((xy, st))
        nbytes += nb
        if i % 200 == 0 or i == len(jobs):
            print(f"{i}/{len(jobs)} {time.time() - t0:.0f} s, {nbytes / 1e6:.0f} MB, fails {len(fails)}", flush=True)
print(stat, "fails", fails[:5])
sys.exit(1 if fails else 0)
