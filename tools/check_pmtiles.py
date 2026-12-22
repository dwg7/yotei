# Reads every tile of out/face1.pmtiles with the Go pmtiles CLI and compares it with the encoder output in work/hpxd.
import os, subprocess
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
same = diff = 0
for k in range(5, 14):
    for f in os.listdir(f"{root}/work/hpxd/{k}"):
        ix, iy = f[:-4].split("_")
        out = subprocess.run(["/opt/homebrew/bin/pmtiles", "tile", f"{root}/out/face1.pmtiles", str(k), ix, iy], capture_output=True).stdout
        if out == open(f"{root}/work/hpxd/{k}/{f}", "rb").read(): same += 1
        else: diff += 1
print("tiles read back by the pmtiles CLI identical to the encoder output:", same, "different:", diff)
