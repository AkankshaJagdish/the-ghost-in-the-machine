import type { NextRequest } from "next/server";
import { clientIp } from "@/lib/clientIp";
import { backendBase } from "@/lib/backendBase";
import { BodyTooLargeError, maxBodyBytes, readCapped } from "@/lib/bodyLimit";

export const dynamic = "force-dynamic";

const ALLOWED = [/^health$/, /^ready$/, /^haunt$/, /^haunt\/default$/, /^scenes\/[A-Za-z0-9_-]{1,64}$/];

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
    });
    return new Response(upstream.body, {
      status: upstream.status,
      headers: { "content-type": upstream.headers.get("content-type") ?? "application/json" },
    });
  } catch (err) {
    if (err instanceof BodyTooLargeError) return Response.json({ detail: "Upload is too large" }, { status: 413 });
    return Response.json({ detail: "The haunted machinery is unreachable" }, { status: 502 });
  }
}

export const GET = proxy;
export const POST = proxy;
