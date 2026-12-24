# Writes the size and SHA-256 of every dist/<area>.equat into the table of source-coop/README.md (verified files only:
# make_area.sh gives a file its name after equat verify). tools/upload.sh refuses a file that differs from the table.
#   /opt/homebrew/bin/python3 -I tools/readme_sums.py < /dev/null
import hashlib, os, re

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
readme = os.path.join(root, "source-coop", "README.md")
with open(readme) as fh:
    text = fh.read()
for area in re.findall(r"^\| `(\w+)\.equat` \|", text, re.M):
    path = os.path.join(root, "dist", area + ".equat")
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for c in iter(lambda: fh.read(1 << 22), b""):
            h.update(c)
    row = re.compile(r"^(\| `%s\.equat` \|[^|]*\|)[^|]*\|[^|]*\|$" % area, re.M)
    text, n = row.subn(lambda m: f"{m[1]} {os.path.getsize(path):,} | `{h.hexdigest()}` |", text)
    assert n == 1, area
    print(area, f"{os.path.getsize(path):,}", h.hexdigest())
with open(readme, "w") as fh:
    fh.write(text)
