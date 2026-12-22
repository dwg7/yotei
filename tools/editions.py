# Which editions of the source data an area was made from, and whether a source folder now holds newer ones.
# The GSI file names carry the edition date: FG-GML-<mesh>-<product>-<yyyymmdd>.tif.
#   /opt/homebrew/bin/python3 -I tools/editions.py <source folder> < /dev/null
# compares the files behind the three published areas with the files in <source folder>/<tier>/.
import json, os, re, sys

NAME = re.compile(r"^(.*)-(\d{8})\.tif$")


def of(inv):
    """{tier: {yyyymmdd: number of files}} for an inventory written by pilot_inventory.py."""
    out = {}
    for tier, v in inv["sources"].items():
        count = {}
        for fn in v["files"]:
            m = NAME.match(fn)
            d = m.group(2) if m else "undated"
            count[d] = count.get(d, 0) + 1
        out[tier] = dict(sorted(count.items()))
    return out


def newer(inv, folder):
    """{tier: [(old file, new file)]} where the folder has a later edition of the same mesh and product."""
    out = {}
    for tier, v in inv["sources"].items():
        d = os.path.join(folder, tier)
        latest = {}
        for fn in os.listdir(d) if os.path.isdir(d) else []:
            m = NAME.match(fn)
            if m and m.group(2) > latest.get(m.group(1), ("", ""))[0]:
                latest[m.group(1)] = (m.group(2), fn)
        pairs = []
        for fn in v["files"]:
            m = NAME.match(fn)
            if m and latest.get(m.group(1), ("", ""))[0] > m.group(2):
                pairs.append((fn, latest[m.group(1)][1]))
        out[tier] = pairs
    return out


if __name__ == "__main__":
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for area in ("yotei", "chikyu", "shiripa"):
        inv = json.load(open(os.path.join(root, "documentation", "reports", f"final_{area}_inventory.json")))
        found = newer(inv, sys.argv[1])
        print(area, "editions used:", of(inv))
        print(area, "files with a newer edition:", {t: len(p) for t, p in found.items()})
