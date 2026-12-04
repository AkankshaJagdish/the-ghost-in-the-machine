import { describe, expect, it } from "vitest";
import { BodyTooLargeError, maxBodyBytes, readCapped } from "./bodyLimit";

function post(body: BodyInit, headers: Record<string, string> = {}): Request {
  return new Request("http://x/api/haunt", { method: "POST", body, headers, duplex: "half" } as RequestInit);
}

describe("readCapped", () => {
  it("returns the body when under the cap", async () => {
    const out = await readCapped(post(new Uint8Array([1, 2, 3])), 10);
    expect(out.size).toBe(3);
  });

  it("rejects by content-length without reading", async () => {
    const req = new Request("http://x", { method: "POST", headers: { "content-length": "999" } });
    await expect(readCapped(req, 10)).rejects.toBeInstanceOf(BodyTooLargeError);
  });

  it("rejects a streamed body that exceeds the cap with no content-length", async () => {
    const stream = new ReadableStream<Uint8Array>({
      start(c) {
        for (let i = 0; i < 5; i++) c.enqueue(new Uint8Array(4));
        c.close();
      },
    });
    await expect(readCapped(post(stream), 10)).rejects.toBeInstanceOf(BodyTooLargeError);
  });
});

describe("maxBodyBytes", () => {
  it("defaults to 8 MB plus framing and honors MAX_UPLOAD_MB", () => {
    expect(maxBodyBytes({})).toBe(8 * 1024 * 1024 + 64 * 1024);
    expect(maxBodyBytes({ MAX_UPLOAD_MB: "2" })).toBe(2 * 1024 * 1024 + 64 * 1024);
    expect(maxBodyBytes({ MAX_UPLOAD_MB: "junk" })).toBe(8 * 1024 * 1024 + 64 * 1024);
  });
});
