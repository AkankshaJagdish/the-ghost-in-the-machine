import { expect, it } from "vitest";
import { GET } from "./route";

it("returns 200 without touching the backend", async () => {
  const res = GET();
  expect(res.status).toBe(200);
  expect(await res.json()).toEqual({ status: "ok" });
});
