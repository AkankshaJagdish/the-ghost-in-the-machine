/** Upload cap for the proxy. Keep in step with the backend MAX_UPLOAD_MB (multipart framing adds a little). */
export function maxBodyBytes(env: Record<string, string | undefined> = process.env): number {
  const mb = Number.parseInt(env.MAX_UPLOAD_MB ?? "", 10);
  return (Number.isFinite(mb) && mb > 0 ? mb : 8) * 1024 * 1024 + 64 * 1024;
}

export class BodyTooLargeError extends Error {}

/** Reads a request body, failing as soon as `max` bytes are exceeded. Does not trust content-length alone. */
export async function readCapped(req: Request, max: number): Promise<Blob> {
  const declared = Number(req.headers.get("content-length"));
  if (Number.isFinite(declared) && declared > max) throw new BodyTooLargeError();
  if (!req.body) return new Blob();
  const reader = req.body.getReader();
  const chunks: Uint8Array[] = [];
  let total = 0;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    total += value.byteLength;
    if (total > max) {
      await reader.cancel();
      throw new BodyTooLargeError();
    }
    chunks.push(value);
  }
  return new Blob(chunks as BlobPart[]);
}
