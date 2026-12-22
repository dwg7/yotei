# Paths for the site a tool runs on. YOTEI_SITE unset or "yotei": the Mt. Yotei pilot (work/, inputs/, out/,
# reports/pilot_inventory.json). Any other name: work_<name>/, inputs_<name>/, out_<name>/, reports/<name>_inventory.json.
import os
SITE = os.environ.get("YOTEI_SITE", "yotei")
def paths(root):
    s = "" if SITE == "yotei" else "_" + SITE
    return {"work": os.path.join(root, "work" + s), "inputs": os.path.join(root, "inputs" + s), "out": os.path.join(root, "out" + s),
            "inventory": os.path.join(root, "documentation", "reports", "pilot_inventory.json" if SITE == "yotei" else SITE + "_inventory.json")}
