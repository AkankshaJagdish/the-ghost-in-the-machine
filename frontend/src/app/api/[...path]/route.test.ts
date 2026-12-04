import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { GET, POST } from "./route";

const fetchMock = vi.fn();

function ctx(path: string) {
  return { params: Promise.resolve({ path: path.split("/") }) };
}

function sent(): Headers {
  return new Headers(fetchMock.mock.calls[0]![1].headers);
}

beforeEach(() => {
  fetchMock.mockReset();
  fetchMock.mockResolvedValue(new Response('{"status":"ok"}', { headers: { "content-type": "application/json" } }));
  vi.stubGlobal("fetch", fetchMock);
  vi.stubEnv("BACKEND_URL", "http://backend:8000");
  vi.stubEnv("PROXY_SHARED_SECRET", "");
  vi.stubEnv("TRUSTED_PROXY_HOPS", "0");
});

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

const spoof = {
  "x-forwarded-for": "6.6.6.6, 9.9.9.9",
  "x-ghost-client-ip": "6.6.6.6",
  "x-ghost-proxy-token": "guess",
  authorization: "Bearer x",
  cookie: "a=b",
};

describe("proxy route", () => {
  it("drops caller identity headers and uses the last forwarded entry with hops 0, with or without a secret", async () => {
    const req = () => new Request("http://x/api/haunt/default", { method: "POST", headers: spoof });
    await POST(req() as never, ctx("haunt/default"));
    let h = sent();
    expect(h.get("x-forwarded-for")).toBe("9.9.9.9");
    expect(h.get("x-ghost-client-ip")).toBeNull();
    expect(h.get("x-ghost-proxy-token")).toBeNull();
    expect(h.get("authorization")).toBeNull();
    expect(h.get("cookie")).toBeNull();

    fetchMock.mockClear();
    vi.stubEnv("PROXY_SHARED_SECRET", "real-secret");
    await POST(req() as never, ctx("haunt/default"));
    h = sent();
    expect(h.get("x-ghost-proxy-token")).toBe("real-secret");
    expect(h.get("x-ghost-client-ip")).toBe("9.9.9.9");
    expect(h.get("x-forwarded-for")).toBe("9.9.9.9");
  });

  it("accepts a single caller-supplied entry as-is with hops 0 (compose without a reverse proxy)", async () => {
    await POST(
      new Request("http://x/api/haunt/default", { method: "POST", headers: { "x-forwarded-for": "9.9.9.9" } }) as never,
      ctx("haunt/default"),
    );
    expect(sent().get("x-forwarded-for")).toBe("9.9.9.9");
  });

  it("with hops 1 ignores the caller-prepended entry and uses the edge-appended one", async () => {
    vi.stubEnv("TRUSTED_PROXY_HOPS", "1");
    vi.stubEnv("PROXY_SHARED_SECRET", "real-secret");
    await POST(
      new Request("http://x/api/haunt/default", {
        method: "POST",
        headers: { "x-forwarded-for": "6.6.6.6, 203.0.113.7" },
      }) as never,
      ctx("haunt/default"),
    );
    expect(sent().get("x-ghost-client-ip")).toBe("203.0.113.7");
  });

  it("sends the token but no client address when none can be derived", async () => {
    vi.stubEnv("PROXY_SHARED_SECRET", "real-secret");
    await GET(new Request("http://x/api/health") as never, ctx("health"));
    const h = sent();
    expect(h.get("x-ghost-proxy-token")).toBe("real-secret");
    expect(h.get("x-ghost-client-ip")).toBeNull();
  });

  it("proxies ready", async () => {
    const res = await GET(new Request("http://x/api/ready") as never, ctx("ready"));
    expect(res.status).toBe(200);
    expect(fetchMock.mock.calls[0]![0]).toBe("http://backend:8000/api/ready");
  });

  it("404s paths outside the allowlist without calling the backend", async () => {
    for (const p of ["admin", "scenes/a/b", "haunt/other", "../etc", "scenes/bad id"]) {
      const res = await GET(new Request("http://x/api/x") as never, ctx(p));
      expect(res.status).toBe(404);
    }
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("413s an oversized body without calling the backend", async () => {
    vi.stubEnv("MAX_UPLOAD_MB", "1");
    const body = new Uint8Array(1024 * 1024 + 64 * 1024 + 1);
    const res = await POST(new Request("http://x/api/haunt", { method: "POST", body }) as never, ctx("haunt"));
    expect(res.status).toBe(413);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("502s when the backend is unreachable", async () => {
    fetchMock.mockRejectedValue(new TypeError("fetch failed"));
    const res = await GET(new Request("http://x/api/health") as never, ctx("health"));
    expect(res.status).toBe(502);
    expect(JSON.stringify(await res.json())).not.toContain("fetch failed");
  });

  it("504s with a friendly message when the backend does not answer in time", async () => {
    fetchMock.mockRejectedValue(new DOMException("timed out", "TimeoutError"));
    const res = await GET(new Request("http://x/api/health") as never, ctx("health"));
    expect(res.status).toBe(504);
    expect((await res.json()).detail).toContain("waking up");
  });

  it("passes an abort signal and an https public backend URL through", async () => {
    vi.stubEnv("BACKEND_URL", "https://ghost-backend.example.invalid/");
    await GET(new Request("http://x/api/health") as never, ctx("health"));
    expect(fetchMock.mock.calls[0]![0]).toBe("https://ghost-backend.example.invalid/api/health");
    expect(fetchMock.mock.calls[0]![1].signal).toBeInstanceOf(AbortSignal);
  });
});
