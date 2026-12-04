/**
 * Picks the client address from X-Forwarded-For. Next.js 15.5 (checked against `next start`) fills the header from
 * the socket only when the caller sent none and never appends to a caller-supplied one, so entries to the left of
 * the trusted proxies' hops are caller supplied and are ignored.
 * `hops` is the number of trusted reverse proxies in front of this server (TRUSTED_PROXY_HOPS, default 0).
 * Each such proxy appends the address it saw, so the client is `max(hops, 1)` entries from the right.
 * This holds only if the platform edge appends the real client address to the header. That is not verified for
 * any specific host, so do not rely on it alone: the backend also supports PROXY_SHARED_SECRET and a global
 * rate limit, which bound abuse even if this value is wrong or attacker chosen.
 */
export function clientIp(header: string | null, env: Record<string, string | undefined> = process.env): string | null {
  if (!header) return null;
  const parsed = Number.parseInt(env.TRUSTED_PROXY_HOPS ?? "", 10);
  const hops = Math.max(Number.isFinite(parsed) ? parsed : 0, 1);
  const parts = header.split(",").map((p) => p.trim()).filter(Boolean);
  const pick = parts[parts.length - hops]; // too few entries: null, so the backend buckets on the proxy peer
  return pick && /^[0-9A-Fa-f:.]{2,45}$/.test(pick) ? pick : null;
}
