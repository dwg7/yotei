// Reads one .equat over HTTP Range for this page. Two things make the first view quick on a far host:
//  - cache: "no-store": Chrome otherwise queues concurrent requests for the same URL behind one another;
//  - the first bytes of the file (header, directory and the coarse levels, which are stored first) in one request.
// (A tile's coarser ancestors, which hpxd decoding needs, are already asked for together by the plugin.)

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
