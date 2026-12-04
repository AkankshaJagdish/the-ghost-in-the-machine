import fs from "node:fs";
import path from "node:path";
import { expect, test, type Page } from "@playwright/test";

/** Screenshots land in docs/screenshots so reviewers can see what the browser rendered. */
const SHOTS = path.join(__dirname, "..", "..", "docs", "screenshots");
const shot = (page: Page, name: string) =>
  page.screenshot({ path: path.join(SHOTS, `${name}.jpg`), fullPage: true, type: "jpeg", quality: 60 });

/** A real PNG made by the browser's own canvas, so the backend validator accepts it. */
async function roomPng(page: Page): Promise<Buffer> {
  const b64 = await page.evaluate(() => {
    const c = document.createElement("canvas");
    c.width = 320;
    c.height = 240;
    const g = c.getContext("2d")!;
    g.fillStyle = "#3a3358";
    g.fillRect(0, 0, 320, 240);
    g.fillStyle = "#6b5a2e";
    g.fillRect(40, 60, 120, 120);
    g.fillStyle = "#24435a";
    g.fillRect(200, 30, 90, 110);
    return c.toDataURL("image/png").split(",")[1]!;
  });
  return Buffer.from(b64, "base64");
}

const fileInput = (page: Page) => page.locator('input[type="file"]');
const stage = (page: Page) => page.getByTestId("stage");
const hotspots = (page: Page) => page.locator("button.hotspot");
/** The upload error. Next.js also renders an empty role="alert" route announcer, so scope to the upload panel. */
const uploadAlert = (page: Page) => page.locator("#upload").getByRole("alert");

const FIXTURES = path.join(__dirname, "..", "..", "backend", "tests", "fixtures");
const fixture = (name: string) => ({ name, mimeType: "image/jpeg", buffer: fs.readFileSync(path.join(FIXTURES, name)) });

async function uploadRoom(page: Page) {
  await fileInput(page).setInputFiles({ name: "room.png", mimeType: "image/png", buffer: await roomPng(page) });
  await page.getByRole("button", { name: "Haunt it" }).click();
  await expect(page.getByRole("heading", { name: "The story" })).toBeVisible();
}

/** A real photo with objects the detector can find. */
async function uploadFixture(page: Page, name = "dining_room.jpg") {
  await fileInput(page).setInputFiles(fixture(name));
  await page.getByRole("button", { name: "Haunt it" }).click();
  await expect(page.getByRole("heading", { name: "Explore Your Haunted Room" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "The story" })).toBeVisible();
}

/** Width and height from the first JPEG start-of-frame marker in a buffer. */
function jpegSize(buf: Buffer): { width: number; height: number } {
  for (let i = buf.indexOf(Buffer.from([0xff, 0xd8])); i >= 0 && i < buf.length - 9; i++) {
    if (buf[i] === 0xff && [0xc0, 0xc1, 0xc2].includes(buf[i + 1]!)) {
      return { height: buf.readUInt16BE(i + 5), width: buf.readUInt16BE(i + 7) };
    }
  }
  throw new Error("no JPEG frame found");
}

/** Draw a large JPEG in the browser, like a phone camera would produce. Optionally tag EXIF orientation 6. */
async function bigJpeg(page: Page, width: number, height: number, exifRotate = false): Promise<Buffer> {
  const b64 = await page.evaluate(
    async ({ width, height }) => {
      const c = document.createElement("canvas");
      c.width = width;
      c.height = height;
      const g = c.getContext("2d")!;
      g.fillStyle = "#3a3358";
      g.fillRect(0, 0, width, height);
      for (let i = 0; i < 400; i++) {
        g.fillStyle = `hsl(${(i * 47) % 360} 50% ${20 + (i % 5) * 10}%)`;
        g.fillRect((i * 997) % width, (i * 613) % height, 40 + (i % 90), 40 + (i % 70));
      }
      const blob: Blob = await new Promise((r) => c.toBlob((b) => r(b!), "image/jpeg", 0.95));
      const bytes = new Uint8Array(await blob.arrayBuffer());
      let bin = "";
      for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
      return btoa(bin);
    },
    { width, height },
  );
  const jpg = Buffer.from(b64, "base64");
  if (!exifRotate) return jpg;
  const exif = Buffer.from("ffe100224578696600004d4d002a00000008000101120003000000010006000000000000", "hex");
  return Buffer.concat([jpg.subarray(0, 2), exif, jpg.subarray(2)]);
}

/** Capture the file the browser actually POSTs to /api/haunt. */
async function captureUpload(page: Page): Promise<() => Buffer> {
  let body: Buffer | null = null;
  await page.route("**/api/haunt", async (route) => {
    body = route.request().postDataBuffer();
    await route.continue();
  });
  return () => body!;
}

test.beforeEach(async ({ page }) => {
  await page.goto("/");
});

test("landing page and CTA", async ({ page }) => {
  await expect(page.getByRole("heading", { level: 1, name: "The Ghost in the Machine" })).toBeVisible();
  await shot(page, "01-landing");
  await page.getByRole("button", { name: "Haunt Your Room" }).click();
  await expect(fileInput(page)).toBeFocused();
  await expect(page.getByRole("heading", { name: "Show us your room" })).toBeInViewport();
});

test("upload validation: client rejects wrong type, server rejects a fake image", async ({ page }) => {
  await fileInput(page).setInputFiles({ name: "notes.txt", mimeType: "text/plain", buffer: Buffer.from("hello") });
  await expect(uploadAlert(page)).toHaveText("Please choose a JPEG, PNG, or WebP image.");
  await expect(page.getByRole("button", { name: "Haunt it" })).toBeDisabled();
  await expect(page.getByRole("button", { name: "Use the default haunted room" })).toBeVisible();
  await shot(page, "02-upload-validation-client");

  // Passes the client check (type and size) but is not an image: the backend must refuse it.
  await fileInput(page).setInputFiles({ name: "fake.png", mimeType: "image/png", buffer: Buffer.from("not really a png") });
  await page.getByRole("button", { name: "Haunt it" }).click();
  await expect(uploadAlert(page)).toBeVisible();
  await expect(page.getByRole("heading", { name: "The story" })).toHaveCount(0);
  await shot(page, "03-upload-validation-server");
});

test("haunted photo renders through the proxy with aligned hotspots", async ({ page }) => {
  const res = page.waitForResponse((r) => r.url().endsWith("/api/haunt") && r.request().method() === "POST");
  await fileInput(page).setInputFiles(fixture("dining_room.jpg"));
  await page.getByRole("button", { name: "Haunt it" }).click();
  await expect(page.getByRole("heading", { name: "Explore Your Haunted Room" })).toBeVisible();
  const body = await (await res).json();
  expect(body.scene_id).toMatch(/^[0-9a-f]{32}$/);
  expect(body.fallbacks.vision).toBe(false);
  expect(body.objects.length).toBeGreaterThan(0);

  const img = page.getByAltText("Your uploaded room, haunted");
  await expect(img).toBeVisible();
  await expect(hotspots(page)).toHaveCount(body.objects.length);
  await expect(page.getByTestId("generic-notice")).toHaveCount(0);
  await stage(page).scrollIntoViewIfNeeded();

  // Every hotspot sits exactly on its normalised bbox, at desktop and at phone width.
  const check = async () => {
    const box = (await img.boundingBox())!;
    for (const o of body.objects) {
      const hb = (await page.locator(`button.hotspot[data-object-id="${o.id}"]`).boundingBox())!;
      expect(hb.x - box.x).toBeCloseTo(o.bbox.x * box.width, 0);
      expect(hb.y - box.y).toBeCloseTo(o.bbox.y * box.height, 0);
      expect(hb.width).toBeCloseTo(o.bbox.w * box.width, 0);
      expect(hb.height).toBeCloseTo(o.bbox.h * box.height, 0);
    }
  };
  await check();
  await page.setViewportSize({ width: 390, height: 844 });
  await stage(page).scrollIntoViewIfNeeded();
  await check();
  await page.setViewportSize({ width: 1280, height: 900 });
  await stage(page).scrollIntoViewIfNeeded();
  await shot(page, "04-haunted-photo");

  // Scene persisted: the same id can be fetched back through the proxy.
  const again = await page.request.get(`/api/scenes/${body.scene_id}`);
  expect(again.status()).toBe(200);
  expect((await again.json()).scene_id).toBe(body.scene_id);
});

test("clicking a hotspot highlights the object and opens its story", async ({ page }) => {
  await uploadFixture(page);
  const first = hotspots(page).first();
  await first.scrollIntoViewIfNeeded();
  await first.click();
  await expect(first).toHaveAttribute("aria-pressed", "true");
  await expect(first).toHaveClass(/is-selected/);
  await expect(page.getByTestId("beat-card").locator(".beat")).toBeVisible();
  await expect(page.locator('[aria-label="Objects in the room"] [aria-pressed="true"]')).toHaveCount(1);
  await shot(page, "05-click-reveal");
});

test("before and after slider keeps working", async ({ page }) => {
  await uploadFixture(page);
  await expect(page.getByRole("heading", { name: "Before and after" })).toBeVisible();
  await page.getByRole("slider").fill("80");
  await expect(page.getByRole("slider")).toHaveAttribute("aria-valuetext", "80 percent haunted");
});

test("there is no sound control and no audio starts by itself", async ({ page }) => {
  await page.addInitScript(() => {
    (window as unknown as { __audio: number }).__audio = 0;
    const Orig = window.AudioContext;
    window.AudioContext = function (this: unknown, ...a: ConstructorParameters<typeof AudioContext>) {
      (window as unknown as { __audio: number }).__audio++;
      return new Orig(...a);
    } as unknown as typeof AudioContext;
  });
  await page.goto("/");
  await expect(page.getByRole("button", { name: /sound|unmute/i })).toHaveCount(0);
  await uploadFixture(page);
  await hotspots(page).first().click();
  expect(await page.evaluate(() => (window as unknown as { __audio: number }).__audio)).toBe(0);
});

test("keyboard navigation", async ({ page }) => {
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: "Skip to content" })).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(page.getByRole("button", { name: "Haunt Your Room" })).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(fileInput(page)).toBeFocused();

  await uploadFixture(page);
  const count = await hotspots(page).count();
  await hotspots(page).first().focus();
  await expect(hotspots(page).first()).toBeFocused();
  if (count > 1) {
    await page.keyboard.press("ArrowRight");
    await expect(hotspots(page).nth(1)).toBeFocused();
  }
  await page.keyboard.press("Enter");
  await expect(page.getByTestId("beat-card")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByTestId("beat-card")).toHaveCount(0);
  await shot(page, "07-keyboard");
});

test.describe("phone photos", () => {
  test.setTimeout(120_000);
  test("a large landscape photo is resized to 1920 px and under 4 MB before upload", async ({ page }) => {
    const sent = await captureUpload(page);
    await fileInput(page).setInputFiles({ name: "IMG_1.jpg", mimeType: "image/jpeg", buffer: await bigJpeg(page, 4032, 3024) });
    await page.getByRole("button", { name: "Haunt it" }).click();
    await expect(page.getByRole("heading", { name: "Explore Your Haunted Room" })).toBeVisible();
    const body = sent();
    expect(body.length).toBeLessThan(4 * 1024 * 1024);
    expect(jpegSize(body)).toEqual({ width: 1920, height: 1440 });
    // The on-screen preview is still the original photo.
    await expect(page.getByAltText("Your uploaded room, haunted")).toHaveJSProperty("naturalWidth", 4032);
  });

  test("a portrait photo tagged with EXIF rotation is sent upright", async ({ page }) => {
    const sent = await captureUpload(page);
    // Stored as 3000x2000, EXIF orientation 6: the phone shows it as 2000x3000 portrait.
    await fileInput(page).setInputFiles({ name: "IMG_2.jpg", mimeType: "image/jpeg", buffer: await bigJpeg(page, 3000, 2000, true) });
    await page.getByRole("button", { name: "Haunt it" }).click();
    await expect(page.getByRole("heading", { name: "Explore Your Haunted Room" })).toBeVisible();
    expect(jpegSize(sent())).toEqual({ width: 1280, height: 1920 });
    const img = page.getByAltText("Your uploaded room, haunted");
    await expect(img).toHaveJSProperty("naturalHeight", 3000);
  });
});

test("loading, server error, and default room recovery", async ({ page }) => {
  let release!: () => void;
  const gate = new Promise<void>((r) => (release = r));
  await page.route("**/api/haunt", async (route) => {
    await gate;
    await route.fulfill({ status: 500, contentType: "application/json", body: JSON.stringify({ detail: "Something went wrong in the haunted machinery" }) });
  });
  await fileInput(page).setInputFiles({ name: "room.png", mimeType: "image/png", buffer: await roomPng(page) });
  await page.getByRole("button", { name: "Haunt it" }).click();
  await expect(page.getByRole("button", { name: "Summoning..." })).toBeDisabled();
  await expect(fileInput(page)).toBeDisabled();
  await shot(page, "08-loading");
  release();
  await expect(uploadAlert(page)).toHaveText("Something went wrong in the haunted machinery");
  await shot(page, "09-error");
  await page.getByRole("button", { name: "Use the default haunted room" }).click();
  await expect(page.getByRole("heading", { name: "The story" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Explore Your Haunted Room" })).toBeVisible();
});

test("works without WebGL, since the main flow does not use it", async ({ page }) => {
  await page.addInitScript(() => {
    const orig = HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.getContext = function (this: HTMLCanvasElement, type: string, ...rest: unknown[]) {
      if (type.startsWith("webgl")) return null;
      return (orig as (...a: unknown[]) => unknown).call(this, type, ...rest);
    } as typeof orig;
  });
  await page.goto("/");
  await uploadFixture(page);
  await expect(page.locator("canvas")).toHaveCount(0);
  await expect(hotspots(page).first()).toBeVisible();
});

test("labelled generic experience when vision falls back", async ({ page }) => {
  await page.route("**/api/haunt", async (route) => {
    const res = await route.fetch();
    const json = await res.json();
    json.fallbacks.vision = true;
    await route.fulfill({ response: res, json });
  });
  await uploadRoom(page);
  await expect(page.getByTestId("generic-notice")).toContainText("Generic haunted experience");
  await expect(hotspots(page)).toHaveCount(0);
  await expect(page.locator('[data-effect="generic"]')).toBeVisible();
  await shot(page, "10-generic-fallback");
});

test.describe("reduced motion", () => {
  test.use({ reducedMotion: "reduce" });
  test("animations are disabled and the haunted photo still renders", async ({ page }) => {
    const anim = await page.locator(".fog-a").evaluate((el) => getComputedStyle(el).animationName);
    expect(anim).toBe("none");
    await uploadFixture(page);
    await expect(hotspots(page).first()).toBeVisible();
    expect(await page.locator(".stage .fog-a").evaluate((el) => getComputedStyle(el).animationName)).toBe("none");
    await expect(page.getByRole("checkbox")).toHaveCount(0);
    await shot(page, "11-reduced-motion");
  });
});

test.describe("mobile layout", () => {
  test.use({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, deviceScaleFactor: 2 });
  test("no horizontal overflow, tappable hotspots", async ({ page }) => {
    await expect(page.getByRole("button", { name: "Haunt Your Room" })).toBeVisible();
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    expect(overflow).toBeLessThanOrEqual(0);
    await shot(page, "12-mobile-landing");
    await uploadFixture(page);
    const overflowAfter = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    expect(overflowAfter).toBeLessThanOrEqual(0);
    await hotspots(page).first().scrollIntoViewIfNeeded();
    await hotspots(page).first().tap();
    await expect(page.getByTestId("beat-card")).toBeVisible();
    await shot(page, "13-mobile-scene");
  });
});
