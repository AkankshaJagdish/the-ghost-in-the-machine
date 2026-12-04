import { MAX_INPUT_BYTES, MAX_UPLOAD_BYTES, validateImageFile } from "./validation";

describe("validateImageFile", () => {
  it("accepts a small png", () => {
    expect(validateImageFile({ type: "image/png", size: 1000 })).toEqual({ ok: true });
  });
  it("rejects wrong type, empty, and oversize files", () => {
    expect(validateImageFile({ type: "application/pdf", size: 10 }).ok).toBe(false);
    expect(validateImageFile({ type: "image/png", size: 0 }).ok).toBe(false);
    expect(validateImageFile({ type: "image/jpeg", size: MAX_INPUT_BYTES + 1 }).ok).toBe(false);
    // A phone photo above the backend limit is fine: it is resized before upload.
    expect(validateImageFile({ type: "image/jpeg", size: MAX_UPLOAD_BYTES + 1 }).ok).toBe(true);
  });
});
