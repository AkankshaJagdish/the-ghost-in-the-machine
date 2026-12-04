import type { HauntResponse } from "./types";

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

async function parse(res: Response): Promise<HauntResponse> {
  if (!res.ok) {
    let detail = "The machine could not haunt that room.";
    try {
      const body: unknown = await res.json();
      if (body && typeof body === "object" && "detail" in body && typeof body.detail === "string") {
        detail = body.detail;
      }
    } catch {
      // keep generic message
    }
    throw new ApiError(detail, res.status);
  }
  return (await res.json()) as HauntResponse;
}

/** All calls go to the same-origin proxy at /api, never to the backend directly. */
export async function hauntPhoto(file: File): Promise<HauntResponse> {
  const form = new FormData();
  form.append("file", file);
  return parse(await fetch("/api/haunt", { method: "POST", body: form }));
}

export async function hauntDefault(): Promise<HauntResponse> {
  return parse(await fetch("/api/haunt/default", { method: "POST" }));
}
