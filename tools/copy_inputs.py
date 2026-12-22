# Copies the pilot's source files (from reports/pilot_inventory.json) out of the read-only source-store into
# inputs/<tier>/ and writes inputs/MANIFEST.tsv (tier, file, size, md5 of the copy, md5 of the original).
# The source-store is only read. Run: /opt/homebrew/bin/python3 -I tools/copy_inputs.py < /dev/null
import hashlib, json, os, shutil, sys

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import importlib.util as _iu
_sp = _iu.spec_from_file_location("site_", os.path.join(root, "tools", "site.py")); _site = _iu.module_from_spec(_sp); _sp.loader.exec_module(_site)
P = _site.paths(root)
SRC = os.environ.get("YOTEI_SOURCE_STORE", "/Volumes/Migrate-2025-04/github/hfu-mapterhorn/pipelines/source-store")
inv = json.load(open(P["inventory"]))["sources"]

def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 22), b""):
            h.update(chunk)
    return h.hexdigest()

rows, bad = [], 0
for tier, v in inv.items():
    os.makedirs(os.path.join(P["inputs"], tier), exist_ok=True)
    for fn in v["files"]:
        s, d = os.path.join(SRC, tier, fn), os.path.join(P["inputs"], tier, fn)
        if not os.path.exists(d) or os.path.getsize(d) != os.path.getsize(s):
            shutil.copyfile(s, d)
        a, b = md5(s), md5(d)
        bad += a != b
        rows.append((tier, fn, os.path.getsize(d), b, a))
with open(os.path.join(P["inputs"], "MANIFEST.tsv"), "w") as fh:
    fh.write("tier\tfile\tsize\tmd5_copy\tmd5_original\n")
    for r in rows:
        fh.write("\t".join(map(str, r)) + "\n")
print("files", len(rows), "md5 mismatches", bad)
sys.exit(1 if bad else 0)
