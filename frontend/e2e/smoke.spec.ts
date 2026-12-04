import path from "node:path";
import { expect, test, type Locator, type Page } from "@playwright/test";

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
const canvas = (page: Page) => page.locator(".scene canvas");
/** The upload error. Next.js also renders an empty role="alert" route announcer, so scope to the upload panel. */
const uploadAlert = (page: Page) => page.locator("#upload").getByRole("alert");

async function uploadRoom(page: Page) {
  await fileInput(page).setInputFiles({ name: "room.png", mimeType: "image/png", buffer: await roomPng(page) });
  await page.getByRole("button", { name: "Haunt it" }).click();
  await expect(page.getByRole("heading", { name: "The story" })).toBeVisible();
}

async function canvasPixels(c: Locator): Promise<Buffer> {
  return c.screenshot({ animations: "disabled" });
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

test("haunted scene renders with WebGL through the proxy", async ({ page }) => {
  const res = page.waitForResponse((r) => r.url().endsWith("/api/haunt") && r.request().method() === "POST");
  await uploadRoom(page);
  const body = await (await res).json();
  expect(body.scene_id).toMatch(/^[0-9a-f]{32}$/);
  await expect(canvas(page)).toBeVisible();
  await expect(page.getByTestId("fallback-scene")).toHaveCount(0);
  const ctx = await canvas(page).evaluate((c: HTMLCanvasElement) => (c.getContext("webgl2") ? "webgl2" : c.getContext("webgl") ? "webgl" : "none"));
  expect(ctx).not.toBe("none");
  await canvas(page).scrollIntoViewIfNeeded();
  await shot(page, "04-haunted-scene");

  // Scene persisted: the same id can be fetched back through the proxy.
  const again = await page.request.get(`/api/scenes/${body.scene_id}`);
  expect(again.status()).toBe(200);
  expect((await again.json()).scene_id).toBe(body.scene_id);
});

test("orbit drag changes the view and clicking an object reveals its story", async ({ page }) => {
  await uploadRoom(page);
  const c = canvas(page);
  await c.scrollIntoViewIfNeeded();
  const before = await canvasPixels(c);
  const box = (await c.boundingBox())!;
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width / 2 + 200, box.y + box.height / 2, { steps: 10 });
  await page.mouse.up();
  await page.waitForTimeout(500);
  const after = await canvasPixels(c);
  expect(after.equals(before)).toBe(false);

  // Click a grid of points until the raycaster hits an object; the beat box then shows its story.
  const beat = page.locator(".beat-box .beat");
  outer: for (const fy of [0.5, 0.6, 0.7, 0.4, 0.8, 0.3]) {
    for (const fx of [0.5, 0.3, 0.7, 0.2, 0.8, 0.4, 0.6, 0.1, 0.9]) {
      await page.mouse.click(box.x + box.width * fx, box.y + box.height * fy);
      if (await beat.count()) break outer;
    }
  }
  await expect(beat).toBeVisible();
  await expect(page.locator('[aria-label="Objects in the room"] [aria-pressed="true"]')).toHaveCount(1);
  await shot(page, "05-click-reveal");
});

test("audio mute toggle", async ({ page }) => {
  const toggle = page.getByRole("button", { name: /Sound off/ });
  await expect(toggle).toHaveAttribute("aria-pressed", "false");
  await toggle.click();
  const on = page.getByRole("button", { name: /Sound on/ });
  await expect(on).toHaveAttribute("aria-pressed", "true");
  await shot(page, "06-sound-on");
  await on.click();
  await expect(page.getByRole("button", { name: /Sound off/ })).toHaveAttribute("aria-pressed", "false");
});

test("keyboard navigation", async ({ page }) => {
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: "Skip to content" })).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(page.getByRole("button", { name: /Sound off/ })).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(page.getByRole("button", { name: "Haunt Your Room" })).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(fileInput(page)).toBeFocused();

  await uploadRoom(page);
  const c = canvas(page);
  await page.locator(".scene").focus();
  await expect(page.locator(".scene")).toBeFocused();
  const before = await canvasPixels(c);
  for (let i = 0; i < 4; i++) await page.keyboard.press("ArrowRight");
  await page.keyboard.press("+");
  await page.waitForTimeout(300);
  expect((await canvasPixels(c)).equals(before)).toBe(false);

  const first = page.locator('[aria-label="Objects in the room"] button').first();
  await first.focus();
  await page.keyboard.press("Enter");
  await expect(first).toHaveAttribute("aria-pressed", "true");
  await expect(page.locator(".beat-box")).not.toContainText("Select an object");
  await shot(page, "07-keyboard");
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
  await expect(canvas(page)).toBeVisible();
});

test("text fallback when WebGL is unavailable", async ({ page }) => {
  await page.addInitScript(() => {
    const orig = HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.getContext = function (this: HTMLCanvasElement, type: string, ...rest: unknown[]) {
      if (type.startsWith("webgl")) return null;
      return (orig as (...a: unknown[]) => unknown).call(this, type, ...rest);
    } as typeof orig;
  });
  await page.goto("/");
  await uploadRoom(page);
  const fallback = page.getByTestId("fallback-scene");
  await expect(fallback).toBeVisible();
  await expect(canvas(page)).toHaveCount(0);
  await fallback.getByRole("button").first().click();
  await expect(fallback.locator(".beat").first()).toBeVisible();
  await shot(page, "10-webgl-fallback");
});

test.describe("reduced motion", () => {
  test.use({ reducedMotion: "reduce" });
  test("animations are disabled and the scene still renders", async ({ page }) => {
    const anim = await page.locator(".fog-a").evaluate((el) => getComputedStyle(el).animationName);
    expect(anim).toBe("none");
    await uploadRoom(page);
    await expect(canvas(page)).toBeVisible();
    // With reduced motion the render loop is static, so two frames a moment apart are identical.
    const c = canvas(page);
    await c.scrollIntoViewIfNeeded();
    const a = await canvasPixels(c);
    await page.waitForTimeout(400);
    expect((await canvasPixels(c)).equals(a)).toBe(true);
    await shot(page, "11-reduced-motion");
  });
});

test.describe("mobile layout", () => {
  test.use({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, deviceScaleFactor: 2 });
  test("no horizontal overflow and full-width actions", async ({ page }) => {
    await expect(page.getByRole("button", { name: "Haunt Your Room" })).toBeVisible();
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    expect(overflow).toBeLessThanOrEqual(0);
    await shot(page, "12-mobile-landing");
    await uploadRoom(page);
    await expect(canvas(page)).toBeVisible();
    const overflowAfter = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    expect(overflowAfter).toBeLessThanOrEqual(0);
    await shot(page, "13-mobile-scene");
  });
});
