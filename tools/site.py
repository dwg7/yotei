# Paths for the site a tool runs on. YOTEI_SITE unset or "yotei": the Mt. Yotei pilot (work/, inputs/, out/).
# Any other name: work_<name>/, inputs_<name>/, out_<name>/. The list of source files is <work>/inventory.json; the one
# behind each published area is kept as documents/reports/<area>_inventory.json (make_area.sh).
import os
SITE = os.environ.get("YOTEI_SITE", "yotei")
def paths(root):
    s = "" if SITE == "yotei" else "_" + SITE
    return {"work": os.path.join(root, "work" + s), "inputs": os.path.join(root, "inputs" + s), "out": os.path.join(root, "out" + s),
            "inventory": os.path.join(root, "work" + s, "inventory.json")}
