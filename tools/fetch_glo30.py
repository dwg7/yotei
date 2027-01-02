"""Fetch the Copernicus GLO-30 cells of a range of longitude (public bucket, no login).

    python3 -I tools/fetch_glo30.py <folder> <west> <east> [--dry-run]
    python3 -I tools/fetch_glo30.py <folder> --list <file of cell names> [--dry-run]

Cells whose western edge is in [west, east) and that the bucket's tileList.txt holds. The stages of PLAN-strip.md come
first: 20 to 60 degrees north, then 50 south to 20 north, then the rest. Safe to run again: a finished file is kept, a
file is written to <name>.part and renamed only when its length is what the server announced. Exit 1 if a cell failed."""
import concurrent.futures as cf
import os, re, shutil, sys, time, urllib.request

BUCKET = "https://copernicus-dem-30m.s3.amazonaws.com"
KEEP_FREE = 100 << 30      # stop rather than fill the disk


def stage(lat):
    return 0 if 20 <= lat < 60 else 1 if -50 <= lat < 20 else 2


def cells(folder, west, east):
    path = os.path.join(folder, "tileList.txt")
    if not os.path.exists(path):
        urllib.request.urlretrieve(f"{BUCKET}/tileList.txt", path)
    got = []
    for name in open(path).read().split():
        m = re.fullmatch(r"Copernicus_DSM_COG_10_([NS])(\d\d)_00_([EW])(\d{3})_00_DEM", name)
        assert m, name
        lat = int(m[2]) * (1 if m[1] == "N" else -1)
        lon = int(m[4]) * (1 if m[3] == "E" else -1)
        if west <= lon < east:
            got.append((stage(lat), abs(lat - 35), lon, name))
    return [g[3] for g in sorted(got)]


def fetch(folder, name):
    out = os.path.join(folder, name + ".tif")
    if os.path.exists(out):
        return 0
    if shutil.disk_usage(folder).free < KEEP_FREE:
        raise RuntimeError("less than 100 GiB free")
    for attempt in range(5):
        try:
            with urllib.request.urlopen(f"{BUCKET}/{name}/{name}.tif", timeout=120) as r, open(out + ".part", "wb") as f:
                want = int(r.headers["content-length"])
                shutil.copyfileobj(r, f, 1 << 20)
            if os.path.getsize(out + ".part") != want:
                raise IOError(f"{os.path.getsize(out + '.part')} of {want} bytes")
            os.replace(out + ".part", out)
            return want
        except OSError as e:
            if attempt == 4:
                raise
            print(f"retry {name}: {e}", flush=True)
            time.sleep(5 << attempt)


def main():
    folder = sys.argv[1]
    os.makedirs(folder, exist_ok=True)
    if sys.argv[2] == "--list":          # the cells that tasuki.py plan wrote, nearest to 35 degrees north first
        def key(n):
            lat = int(n[23:25]) * (1 if n[22] == "N" else -1)
            return stage(lat), abs(lat - 35), n
        names = sorted(open(sys.argv[3]).read().split(), key=key)
    else:
        names = cells(folder, int(sys.argv[2]), int(sys.argv[3]))
    have = sum(os.path.exists(os.path.join(folder, n + ".tif")) for n in names)
    print(f"{len(names)} cells, {have} already here", flush=True)
    if "--dry-run" in sys.argv:
        return
    t0, done, size, failed = time.time(), 0, 0, []
    with cf.ThreadPoolExecutor(int(os.environ.get("FETCH_WORKERS", "3"))) as pool:
        jobs = {pool.submit(fetch, folder, n): n for n in names}
        for job in cf.as_completed(jobs):
            done += 1
            try:
                size += job.result()
            except Exception as e:  # noqa: BLE001 - report every cell that failed, fetch the others
                failed.append(jobs[job])
                print(f"FAILED {jobs[job]}: {e}", flush=True)
            if done % 100 == 0 or done == len(names):
                t = time.time() - t0
                print(f"{done}/{len(names)} cells, {size / 1e9:.1f} GB, {t / 60:.0f} min, {size / 1e6 / max(t, 1):.1f} MB/s", flush=True)
    print(f"done: {len(failed)} failed", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
