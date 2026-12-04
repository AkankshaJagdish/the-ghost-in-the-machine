import type { NextRequest } from "next/server";
import { clientIp } from "@/lib/clientIp";
import { BodyTooLargeError, maxBodyBytes, readCapped } from "@/lib/bodyLimit";

export const dynamic = "force-dynamic";

const ALLOWED = [/^health$/, /^haunt$/, /^haunt\/default$/, /^scenes\/[A-Za-z0-9_-]{1,64}$/];

async function proxy(req: NextRequest, ctx: { params: Promise<{ path: string[] }> }): Promise<Response> {
  const { path } = await ctx.params;
  const joined = path.join("/");
  if (!ALLOWED.some((re) => re.test(joined))) {
    return Response.json({ detail: "Not found" }, { status: 404 });
  }
  // Server-side only. Never prefixed with NEXT_PUBLIC_, so it is not shipped to the browser.
  const base = (process.env.BACKEND_URL ?? "http://localhost:8000").replace(/\/$/, "");
  const headers = new Headers();
  const type = req.headers.get("content-type");
  if (type) headers.set("content-type", type);
  const hasBody = req.method === "POST";
  // Never forward the caller's own X-Forwarded-For. Set it to the one address we trust, for per-client rate limiting.
  const client = clientIp(req.headers.get("x-forwarded-for"));
  if (client) headers.set("x-forwarded-for", client);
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
