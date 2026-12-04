export const dynamic = "force-dynamic";

// Liveness only. Does not call the backend, so a slow or restarting backend cannot fail the frontend's health check.
export function GET(): Response {
  return Response.json({ status: "ok" });
}
