// Reads one .equat over HTTP Range for this page. Three things make the first view quick on a far host:
//  - cache: "no-store": Chrome otherwise queues concurrent requests for the same URL behind one another;
//  - the first bytes of the file (header, directory and the coarse levels, which are stored first) in one request;
//  - a tile's coarser ancestors, which hpxd needs one after another, are asked for all at once.
import type { EquatArchive } from "@equat/reader";

export class RangeSource {
  private head: Promise<{ data: ArrayBuffer; etag?: string }>;
  constructor(private url: string, private headBytes: number) {
    this.head = headBytes ? this.range(0, headBytes) : Promise.resolve({ data: new ArrayBuffer(0) });
    this.head.catch(() => {});
  }
  getKey() { return this.url; }
  private async range(offset: number, length: number, signal?: AbortSignal) {
    const r = await fetch(this.url, { headers: { Range: `bytes=${offset}-${offset + length - 1}` }, signal, cache: "no-store" });
    if (r.status !== 206) throw new Error(`HTTP ${r.status} for ${this.url}`);
    return { data: await r.arrayBuffer(), etag: r.headers.get("etag") ?? undefined };
  }
  async getBytes(offset: number, length: number, signal?: AbortSignal) {
    if (offset + length <= this.headBytes) {
      const h = await this.head;
      if (offset + length <= h.data.byteLength) return { data: h.data.slice(offset, offset + length), etag: h.etag };
    }
    return this.range(offset, length, signal);
  }
}

/** readTile for the plugin: each tile once, and its ancestors down to rootOrder at the same time. */
export function tileReader(eq: EquatArchive, rootOrder: number) {
  const seen = new Map<string, Promise<Uint8Array | undefined>>();
  const get = (f: number, o: number, x: number, y: number) => {
    const key = `${f}/${o}/${x}/${y}`;
    let p = seen.get(key);
    if (!p) {
      p = eq.getTile(f, o, x, y, { decompress: true });
      p.catch(() => seen.delete(key));
      seen.set(key, p);
    }
    return p;
  };
  return (f: number, o: number, x: number, y: number) => {
    for (let k = o - 1; k >= rootOrder; k--) get(f, k, x >> (o - k), y >> (o - k)).catch(() => {});
    return get(f, o, x, y);
  };
}
