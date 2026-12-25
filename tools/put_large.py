"""Sends one large file to Source Cooperative in parts, and can be started again where it stopped.

    python3 -I tools/put_large.py FILE BUCKET KEY

`aws s3 cp` gives up the whole file when one part fails for good. Here each part is tried again by itself, and the parts
that arrived are kept in work/upload/NAME.json: run the same command again to go on, also after a new login. The server
checks each part against its MD5. Only the aws command line tool sees the credentials."""
import base64, concurrent.futures as cf, hashlib, json, os, pathlib, subprocess, sys, tempfile, threading, time

PART = 16 << 20
WORKERS = int(os.environ.get("UPLOAD_WORKERS", "4"))
TRIES = int(os.environ.get("UPLOAD_TRIES", "12"))
PAUSE = float(os.environ.get("UPLOAD_PAUSE", "2"))
# trying again does not help with these; the parts that arrived stay recorded
FATAL = ("ExpiredToken", "InvalidToken", "AccessDenied", "InvalidAccessKeyId", "SignatureDoesNotMatch", "Unable to locate credentials",
         "credentials", "NoSuchUpload")
ENV = {**os.environ, "AWS_MAX_ATTEMPTS": "2", "AWS_REQUEST_CHECKSUM_CALCULATION": "when_required", "AWS_PAGER": ""}
stop = threading.Event()


class Fatal(Exception):
    pass


def aws(*args):
    r = subprocess.run(["aws", "s3api", *args, "--profile", "source-coop", "--output", "json", "--cli-read-timeout", "120"],
                       capture_output=True, text=True, env=ENV, stdin=subprocess.DEVNULL)
    if r.returncode == 0:
        return json.loads(r.stdout or "{}"), ""
    return None, " ".join(r.stderr.split())[-300:]


def again(what, *args):
    """Runs a call until it works, at most TRIES times."""
    err = ""
    for n in range(1, TRIES + 1):
        if stop.is_set():
            raise Fatal("stopped")
        out, err = aws(*args)
        if out is not None:
            return out
        if any(f in err for f in FATAL):
            break
        print(f"  {what}: try {n} of {TRIES} failed: {err}", flush=True)
        stop.wait(min(60, PAUSE * 2 ** (n - 1)))
    if not stop.is_set():
        print(f"  {what}: {err}", flush=True)
    stop.set()
    raise Fatal(f"{what}: {err}")


def main(path, bucket, key):
    path = pathlib.Path(path)
    size = path.stat().st_size
    sha = hashlib.sha256()
    with open(path, "rb") as f:
        while b := f.read(PART):
            sha.update(b)
    sha = sha.hexdigest()
    where = ["--bucket", bucket, "--key", key]
    folder = pathlib.Path(__file__).resolve().parent.parent / "work/upload"
    folder.mkdir(parents=True, exist_ok=True)
    note = folder / f"{path.name}.json"
    me = {"sha256": sha, "size": size, "part": PART, "to": f"{bucket}/{key}"}
    sent_note = folder / f"{path.name}.sent.json"       # a finished upload is not sent again when a later step failed
    if sent_note.exists():
        was = json.loads(sent_note.read_text())
        head, _ = aws("head-object", *where)
        if head and {k: was.get(k) for k in me} == me and was["etag"] == head.get("ETag") and head["ContentLength"] == size:
            print(f"{path.name}: already there, not sent again", flush=True)
            return
    st = json.loads(note.read_text()) if note.exists() else {}
    if {k: st.get(k) for k in me} != me:
        up = again("start", "create-multipart-upload", *where, "--content-type", "application/octet-stream")["UploadId"]
        st = {**me, "upload": up, "etags": {}}

    def save():
        tmp = note.with_suffix(".tmp")
        tmp.write_text(json.dumps(st))
        tmp.replace(note)
    save()
    total = -(-size // PART)
    todo = [n for n in range(1, total + 1) if str(n) not in st["etags"]]
    print(f"{path.name}: {total} parts of {PART >> 20} MiB, {total - len(todo)} already there", flush=True)
    lock, t0, sent = threading.Lock(), time.time(), 0

    def send(n):
        nonlocal sent
        if stop.is_set():
            raise Fatal("stopped")
        with open(path, "rb") as f:
            f.seek((n - 1) * PART)
            b = f.read(PART)
        with tempfile.NamedTemporaryFile(dir=folder) as t:
            t.write(b)
            t.flush()
            r = again(f"part {n}", "upload-part", *where, "--upload-id", st["upload"], "--part-number", str(n), "--body", t.name,
                      "--content-md5", base64.b64encode(hashlib.md5(b).digest()).decode())
        with lock:
            st["etags"][str(n)] = r["ETag"]
            sent += len(b)
            save()
            done = len(st["etags"])
            if done % 10 == 0 or done == total:
                rate = sent / (time.time() - t0)
                left = (total - done) * PART / rate / 60
                print(f"{time.strftime('%H:%M:%S')} {done}/{total} parts, {rate / 1e6:.1f} MB/s, about {left:.0f} min left", flush=True)

    ex = cf.ThreadPoolExecutor(WORKERS)
    try:
        for j in cf.as_completed([ex.submit(send, n) for n in todo]):
            j.result()
    except BaseException:
        stop.set()
        ex.shutdown(cancel_futures=True)
        raise
    ex.shutdown()
    parts = folder / f"{path.name}.parts.json"
    parts.write_text(json.dumps({"Parts": [{"PartNumber": n, "ETag": st["etags"][str(n)]} for n in range(1, total + 1)]}))
    # the answer to this call can be lost although it worked, so the object itself decides; its tag is made of the parts' tags
    tags = b"".join(bytes.fromhex(st["etags"][str(n)].strip('"')) for n in range(1, total + 1))
    tag = f'"{hashlib.md5(tags).hexdigest()}-{total}"'
    for n in range(1, TRIES + 1):
        _, err = aws("complete-multipart-upload", *where, "--upload-id", st["upload"], "--multipart-upload", f"file://{parts}")
        head, _ = aws("head-object", *where)
        if head and head["ContentLength"] == size and (not err or head.get("ETag") == tag):
            sent_note.write_text(json.dumps({**me, "etag": head.get("ETag")}))
            break
        print(f"  finish: try {n} of {TRIES}: {err or 'the object is not there yet'}", flush=True)
        if n == TRIES or any(f in err for f in FATAL):
            raise Fatal(f"finish: {err}")
        time.sleep(min(60, PAUSE * 2 ** (n - 1)))
    note.unlink()
    parts.unlink()
    print(f"{path.name}: sent, {size} bytes", flush=True)


if __name__ == "__main__":
    try:
        main(*sys.argv[1:])
    except Fatal as e:
        gone = "NoSuchUpload" in str(e)
        sys.exit(f"{e}\n" + ("the server has forgotten this upload: delete work/upload/*.json and start again" if gone
                 else "stopped; what arrived is kept, run the same command again to go on"))
    except KeyboardInterrupt:
        sys.exit("stopped; what arrived is kept, run the same command again to go on")
