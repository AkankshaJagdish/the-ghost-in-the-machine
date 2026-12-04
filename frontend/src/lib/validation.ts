export const MAX_UPLOAD_BYTES = 8 * 1024 * 1024;
export const ACCEPTED_TYPES = ["image/jpeg", "image/png", "image/webp"] as const;

export type ValidationResult = { ok: true } | { ok: false; message: string };

/** Client-side check for fast feedback. The backend validates again and is the authority. */
export function validateImageFile(file: { type: string; size: number }): ValidationResult {
  if (!(ACCEPTED_TYPES as readonly string[]).includes(file.type)) {
    return { ok: false, message: "Please choose a JPEG, PNG, or WebP image." };
  }
  if (file.size === 0) {
    return { ok: false, message: "That file is empty." };
  }
  if (file.size > MAX_UPLOAD_BYTES) {
    return { ok: false, message: "That image is larger than 8 MB." };
  }
  return { ok: true };
}
