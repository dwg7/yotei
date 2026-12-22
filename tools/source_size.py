# Phase 0 survey (2026-12-22): size of the Hokkaido source files. Read-only. jpnational10 has no file_list in source-catalog, so it fails there (see reports/PHASE0.md).
import csv, gzip, math
R = 6378137.0
BB = (139.2, 41.3, 146.0, 45.6)
CAT = '/Volumes/Migrate-2025-04/github/hfu-mapterhorn/source-catalog/'
STORE = '/Volumes/Migrate-2025-04/github/hfu-mapterhorn/pipelines/source-store/'
for src in ('jpnational1', 'jpnational5', 'jpnational10', 'jpnationalsea'):
    size = {}
    for r in csv.DictReader(gzip.open(CAT + src + '/file_list.csv.gz', 'rt')):
        size[r['url'].rsplit('/', 1)[-1]] = int(r['size'])
    n = tot = 0
    for r in csv.DictReader(open(STORE + src + '/bounds.csv')):
        lon = (float(r['left']) + float(r['right'])) / 2 / R * 180 / math.pi
        lat = math.degrees(math.atan(math.sinh((float(r['bottom']) + float(r['top'])) / 2 / R)))
        if BB[0] <= lon <= BB[2] and BB[1] <= lat <= BB[3]:
            n += 1
            tot += size.get(r['filename'], 0)
    print(src, 'files', n, 'GB', round(tot / 1e9, 1))
