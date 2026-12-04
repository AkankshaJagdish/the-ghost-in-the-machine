import { fitWithin, ImageProcessingError, MAX_DIMENSION, prepareImageForUpload, TARGET_BYTES, type ImageIO } from "./imageResize";

/** Fake codec: encoded size is proportional to pixels and quality, like a real JPEG. */
function fakeIO(width: number, height: number, bytesPerPixelAtQ1 = 1): ImageIO & { calls: { w: number; h: number; q: number }[] } {
  const calls: { w: number; h: number; q: number }[] = [];
  return {
    calls,
    decode: async () => ({ width, height, source: {} as CanvasImageSource }),
    encode: async (_d, w, h, q) => {
      calls.push({ w, h, q });
      const size = Math.round(w * h * q * bytesPerPixelAtQ1);
      if (size > TARGET_BYTES) {
        // Report a huge size without allocating it.
        return Object.defineProperty(new Blob(["x"], { type: "image/jpeg" }), "size", { value: size });
      }
      return new Blob([new Uint8Array(size)], { type: "image/jpeg" });
    },
  };
}

describe("fitWithin", () => {
  it("shrinks a landscape phone photo and keeps the aspect ratio", () => {
    expect(fitWithin(4032, 3024)).toEqual({ width: 1920, height: 1440 });
  });
  it("shrinks a portrait phone photo", () => {
    expect(fitWithin(3024, 4032)).toEqual({ width: 1440, height: 1920 });
  });
  it("never upscales", () => {
    expect(fitWithin(800, 600)).toEqual({ width: 800, height: 600 });
  });
  it("handles extreme panoramas without a zero side", () => {
    expect(fitWithin(12000, 10)).toEqual({ width: 1920, height: 2 });
  });
});

describe("prepareImageForUpload", () => {
  it.each([
    ["landscape", 4032, 3024],
    ["portrait", 3024, 4032],
    ["high-resolution 48 MP", 8000, 6000],
  ])("resizes a %s photo to <= 1920 px and < 4 MB", async (_n, w, h) => {
    const io = fakeIO(w, h);
    const out = await prepareImageForUpload(new File(["x"], "IMG_0001.HEIC.png", { type: "image/png" }), io);
    const first = io.calls[0]!;
    expect(Math.max(first.w, first.h)).toBe(MAX_DIMENSION);
    expect(first.w / first.h).toBeCloseTo(w / h, 2);
    expect(out.type).toBe("image/jpeg");
    expect(out.name).toBe("IMG_0001.HEIC.jpg");
    expect(out.size).toBeLessThanOrEqual(TARGET_BYTES);
    expect(out.size).toBeGreaterThan(0);
  });

  it("lowers quality, then dimensions, until the file fits", async () => {
    const io = fakeIO(4000, 3000, 6); // 1920x1440 at q0.88 would be ~14 MB
    const out = await prepareImageForUpload(new File(["x"], "a.jpg", { type: "image/jpeg" }), io);
    expect(out.size).toBeLessThanOrEqual(TARGET_BYTES);
    expect(io.calls.some((c) => c.q < 0.88)).toBe(true);
    expect(io.calls.some((c) => c.w < 1920)).toBe(true);
  });

  it("does not upscale a small photo", async () => {
    const io = fakeIO(640, 480);
    await prepareImageForUpload(new File(["x"], "a.jpg", { type: "image/jpeg" }), io);
    expect(io.calls[0]).toMatchObject({ w: 640, h: 480 });
  });

  it("leaves the original file untouched", async () => {
    const original = new File(["original"], "a.jpg", { type: "image/jpeg" });
    const out = await prepareImageForUpload(original, fakeIO(3000, 2000));
    expect(out).not.toBe(original);
    expect(original.size).toBe(8);
    expect(original.name).toBe("a.jpg");
  });

  it("explains when the photo cannot be decoded", async () => {
    const io: ImageIO = { decode: () => Promise.reject(new Error("boom")), encode: async () => null };
    const err = await prepareImageForUpload(new File(["x"], "a.jpg", { type: "image/jpeg" }), io).catch((e: unknown) => e);
    expect(err).toBeInstanceOf(ImageProcessingError);
    expect((err as Error).message).toMatch(/could not read that photo/);
  });

  it("explains when the browser cannot encode", async () => {
    const io: ImageIO = { decode: async () => ({ width: 100, height: 100, source: {} as CanvasImageSource }), encode: async () => null };
    await expect(prepareImageForUpload(new File(["x"], "a.jpg", { type: "image/jpeg" }), io)).rejects.toThrow(/could not shrink/);
  });

  it("gives up with a clear message when nothing fits", async () => {
    const io = fakeIO(1920, 1920, 10_000);
    await expect(prepareImageForUpload(new File(["x"], "a.jpg", { type: "image/jpeg" }), io)).rejects.toThrow(/too detailed/);
  });

  it("releases the decoded image", async () => {
    const close = vi.fn();
    const io: ImageIO = {
      decode: async () => ({ width: 100, height: 100, source: {} as CanvasImageSource, close }),
      encode: async () => new Blob(["x"]),
    };
    await prepareImageForUpload(new File(["x"], "a.jpg", { type: "image/jpeg" }), io);
    expect(close).toHaveBeenCalled();
  });
});
