import type { NextRequest } from "next/server";
import { clientIp } from "@/lib/clientIp";
import { backendBase } from "@/lib/backendBase";
import { BodyTooLargeError, maxBodyBytes, readCapped } from "@/lib/bodyLimit";

export const dynamic = "force-dynamic";

const ALLOWED = [/^health$/, /^ready$/, /^haunt$/, /^haunt\/default$/, /^scenes\/[A-Za-z0-9_-]{1,64}$/];

// Upstream wait in ms (UPSTREAM_TIMEOUT_MS, default 120000). A spun-down free backend takes about a minute to wake.
function upstreamTimeoutMs(): number {
  const n = Number.parseInt(process.env.UPSTREAM_TIMEOUT_MS ?? "", 10);
  return Number.isFinite(n) && n >= 1000 ? n : 120_000;
}

async function proxy(req: NextRequest, ctx: { params: Promise<{ path: string[] }> }): Promise<Response> {
  const { path } = await ctx.params;
  const joined = path.join("/");
  if (!ALLOWED.some((re) => re.test(joined))) {
    return Response.json({ detail: "Not found" }, { status: 404 });
  }
  // Server-side only (BACKEND_URL or BACKEND_HOSTPORT). Never prefixed with NEXT_PUBLIC_, so it is not shipped to the browser.
  const base = backendBase();
  const headers = new Headers();
  const type = req.headers.get("content-type");
  if (type) headers.set("content-type", type);
  const hasBody = req.method === "POST";
  // Allowlist: only content-type is copied from the caller. Anything else they send (x-forwarded-for,
  // x-ghost-*, cookies, authorization) is dropped. The identity headers below are set by this server alone.
  const client = clientIp(req.headers.get("x-forwarded-for"));
  // Single trusted value, used by the backend only when it lists this server in TRUSTED_PROXIES (compose).
  if (client) headers.set("x-forwarded-for", client);
  // With a shared secret the backend accepts the client address only from a request carrying the token.
  const secret = process.env.PROXY_SHARED_SECRET;
  if (secret) {
    headers.set("x-ghost-proxy-token", secret);
    if (client) headers.set("x-ghost-client-ip", client);
  }
  try {
    const body = hasBody ? await readCapped(req, maxBodyBytes()) : undefined;
    const upstream = await fetch(`${base}/api/${joined}`, {
      method: req.method,
      headers,
      body,
      cache: "no-store",
      // A free-tier backend that was spun down needs time to wake. Bound the wait instead of hanging forever.
      signal: AbortSignal.timeout(upstreamTimeoutMs()),
    });
    return new Response(upstream.body, {
      status: upstream.status,
      headers: { "content-type": upstream.headers.get("content-type") ?? "application/json" },
    });
  } catch (err) {
    if (err instanceof BodyTooLargeError) return Response.json({ detail: "Upload is too large" }, { status: 413 });
    if ((err as { name?: string } | null)?.name === "TimeoutError") {
      return Response.json({ detail: "The ghosts are still waking up. Try again in a minute." }, { status: 504 });
    }
    return Response.json({ detail: "The haunted machinery is unreachable" }, { status: 502 });
  }
}

export const GET = proxy;
export const POST = proxy;
