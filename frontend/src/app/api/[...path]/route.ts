import type { NextRequest } from "next/server";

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
  try {
    const upstream = await fetch(`${base}/api/${joined}`, {
      method: req.method,
      headers,
      body: hasBody ? await req.arrayBuffer() : undefined,
      cache: "no-store",
    });
    return new Response(upstream.body, {
      status: upstream.status,
      headers: { "content-type": upstream.headers.get("content-type") ?? "application/json" },
    });
  } catch {
    return Response.json({ detail: "The haunted machinery is unreachable" }, { status: 502 });
  }
}

export const GET = proxy;
export const POST = proxy;
