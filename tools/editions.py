# Which editions of the source data an area was made from, and whether a source folder now holds newer ones.
# The GSI file names carry the edition date: FG-GML-<mesh>-<product>-<yyyymmdd>.tif.
#   /opt/homebrew/bin/python3 -I tools/editions.py <source folder> < /dev/null
# compares, for every area, the files it was made from with the files <source folder>'s bounds.csv would now give.
import json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import select_sources  # noqa: E402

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


def changes(inv, folder):
    """{tier: (files the area would now use and did not, files it used and would not)}: new editions and new cells."""
    now = select_sources.select(folder, inv["window_lonlat"], inv["summit_lonlat"][1])
    out = {}
    for tier, (listed, _) in now.items():
        old = set(inv["sources"][tier]["files"])
        out[tier] = (sorted(set(listed) - old), sorted(old - set(listed)))
    return out


if __name__ == "__main__":
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for area in ("yotei", "chikyu", "shiripa", "oshima"):
        inv = json.load(open(os.path.join(root, "documents", "reports", f"{area}_inventory.json")))
        found = changes(inv, sys.argv[1])
        print(area, "editions used:", of(inv))
        print(area, "files added / gone:", {t: (len(a), len(g)) for t, (a, g) in found.items()})
