import { readFileSync } from "node:fs";
import { join } from "node:path";

describe("global styles", () => {
  const css = readFileSync(join(__dirname, "../app/globals.css"), "utf8");
  it("disables animation under prefers-reduced-motion", () => {
    expect(css).toMatch(/@media \(prefers-reduced-motion: reduce\)[\s\S]*animation: none/);
  });
  it("keeps atmosphere decorations inert", () => {
    expect(css).toMatch(/\.moon \{[^}]*pointer-events: none/);
    expect(css).toMatch(/\.web \{[^}]*pointer-events: none/);
  });
});
