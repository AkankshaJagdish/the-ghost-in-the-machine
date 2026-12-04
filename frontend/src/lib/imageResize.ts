/** Browser-side photo preparation: bake in EXIF orientation, shrink, and re-encode before upload. */

export const MAX_DIMENSION = 1920;
export const TARGET_BYTES = 4 * 1024 * 1024;
const QUALITIES = [0.88, 0.8, 0.7, 0.6, 0.5];
const MAX_SHRINKS = 4;

export class ImageProcessingError extends Error {}

export interface Decoded {
  width: number;
  height: number;
  source: CanvasImageSource;
  close?: () => void;
}

/** Browser primitives, injectable so the sizing logic can be tested without a canvas. */
export interface ImageIO {
  decode(file: Blob): Promise<Decoded>;
  encode(d: Decoded, width: number, height: number, quality: number): Promise<Blob | null>;
}

/** Scale to fit inside max x max, preserving aspect ratio. Never upscales. */
export function fitWithin(width: number, height: number, max = MAX_DIMENSION): { width: number; height: number } {
  const scale = Math.min(1, max / Math.max(width, height));
  return { width: Math.max(1, Math.round(width * scale)), height: Math.max(1, Math.round(height * scale)) };
}

function loadImageElement(file: Blob): Promise<Decoded> {
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(file);
    const img = new Image();
    img.onload = () => {
      // Browsers apply EXIF orientation to <img> by default, so natural sizes are upright.
      resolve({ width: img.naturalWidth, height: img.naturalHeight, source: img, close: () => URL.revokeObjectURL(url) });
    };
    img.onerror = () => {
      URL.revokeObjectURL(url);
      reject(new Error("decode failed"));
    };
    img.src = url;
  });
}

export const browserIO: ImageIO = {
  async decode(file) {
    if (typeof createImageBitmap === "function") {
      try {
        const bmp = await createImageBitmap(file, { imageOrientation: "from-image" });
        return { width: bmp.width, height: bmp.height, source: bmp, close: () => bmp.close() };
      } catch {
        // Fall through to the <img> path.
      }
    }
    return loadImageElement(file);
  },
  encode(d, width, height, quality) {
    const canvas = document.createElement("canvas");
    canvas.width = width;
    canvas.height = height;
    const ctx = canvas.getContext("2d");
    if (!ctx) return Promise.resolve(null);
    // JPEG has no alpha: paint a dark backdrop so transparent PNGs do not turn black-on-black unpredictably.
    ctx.fillStyle = "#101018";
    ctx.fillRect(0, 0, width, height);
    ctx.imageSmoothingQuality = "high";
    ctx.drawImage(d.source, 0, 0, width, height);
    return new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", quality));
  },
};

/**
 * Returns an upright JPEG no larger than 1920 px on its long side and under 4 MB.
 * The original File is untouched so the caller can keep using it for the on-screen preview.
 */
export async function prepareImageForUpload(file: File, io: ImageIO = browserIO): Promise<File> {
  let decoded: Decoded;
  try {
    decoded = await io.decode(file);
  } catch {
    throw new ImageProcessingError(
      "We could not read that photo. Try a different JPEG, PNG, or WebP, or take the picture again.",
    );
  }
  try {
    if (!(decoded.width > 0 && decoded.height > 0)) {
      throw new ImageProcessingError("That photo has no readable pixels. Please choose another one.");
    }
    let { width, height } = fitWithin(decoded.width, decoded.height);
    for (let shrink = 0; shrink <= MAX_SHRINKS; shrink++) {
      for (const q of QUALITIES) {
        let blob: Blob | null;
        try {
          blob = await io.encode(decoded, width, height, q);
        } catch {
          blob = null;
        }
        if (!blob) {
          throw new ImageProcessingError(
            "Your browser could not shrink that photo. Try a smaller image or a different browser.",
          );
        }
        if (blob.size <= TARGET_BYTES) {
          const name = file.name.replace(/\.[^./\\]+$/, "") || "photo";
          return new File([blob], `${name}.jpg`, { type: "image/jpeg" });
        }
      }
      width = Math.max(1, Math.round(width * 0.8));
      height = Math.max(1, Math.round(height * 0.8));
    }
    throw new ImageProcessingError("That photo is too detailed to shrink under 4 MB. Please choose another one.");
  } finally {
    decoded.close?.();
  }
}
