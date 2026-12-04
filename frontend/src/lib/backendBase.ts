/**
 * Backend base URL, server side only. BACKEND_HOSTPORT (host:port, no scheme) is what a Render Blueprint can
 * supply through fromService hostport; the http:// prefix is added here. BACKEND_URL (full URL) is the
 * alternative used by compose and local development. If both are set, BACKEND_URL wins.
 */
export function backendBase(env: Record<string, string | undefined> = process.env): string {
  const url = env.BACKEND_URL?.trim();
  if (url) return url.replace(/\/+$/, "");
  const hostport = env.BACKEND_HOSTPORT?.trim().replace(/^https?:\/\//, "").replace(/\/+$/, "");
  if (hostport) return `http://${hostport}`;
  return "http://localhost:8000";
}
