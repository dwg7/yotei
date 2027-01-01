"""Moves one large file to another machine in checked chunks, pulled by that machine, and puts it together there.

On the machine that has the file:
    python3 -I tools/chunks.py manifest FILE [MANIFEST]
        writes MANIFEST (default work/upload/NAME.chunks.json): size, SHA-256 of the whole file and of each 1 GiB chunk.
        The chunks fall on the 16 MiB parts of tools/put_large.py.
On the machine that pulls it:
    python3 -I tools/chunks.py fetch HOST REMOTE_FILE MANIFEST FOLDER
        reads each chunk with `ssh HOST dd ...`, checks its SHA-256 and keeps it in FOLDER as NAME.NNNN; a chunk that does
        not match is read again. Run it again to go on: chunks already there and matching are kept. HOST "-" reads the
        file on this machine (for a test). UPLOAD_WORKERS (default 3) chunks at a time.
    python3 -I tools/chunks.py join MANIFEST FOLDER FILE
        appends the chunks to FILE in order, deleting each once appended, and checks the SHA-256 of the whole file.
Nothing here sees any credentials; the file is never sent anywhere but to the machine that pulls it."""
import hashlib, json, os, shlex, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor

BLOCK = 16 << 20           # as PART in tools/put_large.py
PER = int(os.environ.get("CHUNK_BLOCKS", "64"))   # blocks a chunk: 1 GiB (smaller only for a test)
CHUNK = BLOCK * PER
TRIES = int(os.environ.get("UPLOAD_TRIES", "12"))
WORKERS = int(os.environ.get("UPLOAD_WORKERS", "3"))


def sha_of(f, n):
    h = hashlib.sha256(); left = n
    while left:
        b = f.read(min(BLOCK, left))
        if not b:
            break
        h.update(b); left -= len(b)
    return h.hexdigest(), n - left


def manifest(path, out=None):
    size = os.path.getsize(path); name = os.path.basename(path)
    out = out or os.path.join("work", "upload", name + ".chunks.json")
    whole = hashlib.sha256(); chunks = []
    with open(path, "rb") as f:
        for i in range(-(-size // CHUNK)):
            h = hashlib.sha256(); left = min(CHUNK, size - i * CHUNK)
            while left:
                b = f.read(min(BLOCK, left)); h.update(b); whole.update(b); left -= len(b)
            chunks.append(h.hexdigest())
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    json.dump({"name": name, "size": size, "sha256": whole.hexdigest(), "chunk": CHUNK, "block": BLOCK, "chunks": chunks},
              open(out, "w"), indent=1)
    print(f"{out}: {name}, {size} bytes, {len(chunks)} chunks, sha256 {whole.hexdigest()}")


def chunk_size(m, i):
    return min(m["chunk"], m["size"] - i * m["chunk"])


def good(m, folder, i):
    p = os.path.join(folder, f"{m['name']}.{i:04d}")
    if not os.path.exists(p) or os.path.getsize(p) != chunk_size(m, i):
        return False
    with open(p, "rb") as f:
        return sha_of(f, chunk_size(m, i))[0] == m["chunks"][i]


def fetch_one(host, remote, m, folder, i):
    p = os.path.join(folder, f"{m['name']}.{i:04d}"); tmp = p + ".part"
    dd = ["dd", f"if={remote}", f"bs={m['block']}", f"skip={i * (m['chunk'] // m['block'])}", f"count={m['chunk'] // m['block']}"]
    cmd = dd if host == "-" else ["ssh", "-o", "BatchMode=yes", "-o", "ServerAliveInterval=30", host, " ".join(map(shlex.quote, dd))]
    for n in range(1, TRIES + 1):
        t0 = time.time()
        with open(tmp, "wb") as out:
            r = subprocess.run(cmd, stdout=out, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL)
        with open(tmp, "rb") as f:
            got, size = sha_of(f, chunk_size(m, i) + 1)
        if r.returncode == 0 and size == chunk_size(m, i) and got == m["chunks"][i]:
            os.replace(tmp, p)
            return size / max(time.time() - t0, 1e-3)
        why = f"exit {r.returncode}, {size} bytes" if r.returncode or size != chunk_size(m, i) else "SHA-256 differs"
        print(f"chunk {i}: try {n} failed ({why}) {r.stderr.decode(errors='replace').strip()[-200:]}", flush=True)
        time.sleep(min(60, 2 * n))
    raise SystemExit(f"chunk {i}: gave up after {TRIES} tries")


def fetch(host, remote, man, folder):
    m = json.load(open(man)); os.makedirs(folder, exist_ok=True)
    total = len(m["chunks"])
    with ThreadPoolExecutor(WORKERS) as ex:
        have = [i for i, ok in zip(range(total), ex.map(lambda i: good(m, folder, i), range(total))) if ok]
    todo = [i for i in range(total) if i not in set(have)]
    print(f"{m['name']}: {total} chunks of {m['chunk'] >> 20} MiB, {len(have)} already here", flush=True)
    t0 = time.time(); done = 0
    with ThreadPoolExecutor(WORKERS) as ex:
        for i, rate in zip(todo, ex.map(lambda i: fetch_one(host, remote, m, folder, i), todo)):
            done += 1; el = time.time() - t0
            print(f"{time.strftime('%H:%M:%S')} chunk {i} ok ({rate / 1e6:.1f} MB/s), {len(have) + done}/{total}, "
                  f"about {el / done * (len(todo) - done) / 60:.0f} min left", flush=True)
    print("all chunks here and checked; next: join")


def join(man, folder, path):
    m = json.load(open(man)); total = len(m["chunks"]); part = path + ".part"
    if os.path.exists(path):
        raise SystemExit(f"{path} exists; move it away first")
    # after a stop: what is in FILE.part already is whole chunks, checked again here, and joining goes on after them
    start, whole = 0, hashlib.sha256()
    if os.path.exists(part):
        have = os.path.getsize(part)
        if have % m["chunk"]:
            raise SystemExit(f"{part} does not end on a chunk: delete it and fetch the chunks again")
        start = have // m["chunk"]
        with open(part, "rb") as f:
            for i in range(start):
                h = hashlib.sha256()
                for _ in range(m["chunk"] // BLOCK):
                    b = f.read(BLOCK); h.update(b); whole.update(b)
                if h.hexdigest() != m["chunks"][i]:
                    raise SystemExit(f"{part}: chunk {i} does not match: delete it and fetch the chunks again")
        print(f"going on after {start} chunks already joined", flush=True)
    missing = [i for i in range(start, total) if not os.path.exists(os.path.join(folder, f"{m['name']}.{i:04d}"))]
    if missing:
        raise SystemExit(f"chunks missing: {missing[:10]}")
    with open(part, "ab") as out:
        for i in range(start, total):
            p = os.path.join(folder, f"{m['name']}.{i:04d}")
            h = hashlib.sha256()
            with open(p, "rb") as f:
                while b := f.read(BLOCK):
                    h.update(b); whole.update(b); out.write(b)
            out.flush()
            if h.hexdigest() != m["chunks"][i]:
                out.truncate(i * m["chunk"]); os.remove(p)
                raise SystemExit(f"chunk {i} changed since it was fetched: it is deleted; run fetch, then join again")
            os.fsync(out.fileno()); os.remove(p)
            print(f"chunk {i} joined, {i + 1}/{total}", flush=True)
    if whole.hexdigest() != m["sha256"] or os.path.getsize(part) != m["size"]:
        raise SystemExit("the whole file does not match the manifest")
    os.replace(part, path)
    print(f"{path}: {m['size']} bytes, sha256 {m['sha256']} as in the manifest")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["manifest"] and len(a) in (2, 3):
        manifest(*a[1:])
    elif a[:1] == ["fetch"] and len(a) == 5:
        fetch(*a[1:])
    elif a[:1] == ["join"] and len(a) == 4:
        join(*a[1:])
    else:
        raise SystemExit(__doc__)
