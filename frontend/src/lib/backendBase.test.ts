import { describe, expect, it } from "vitest";
import { backendBase } from "./backendBase";

describe("backendBase", () => {
  it("defaults to localhost", () => {
    expect(backendBase({})).toBe("http://localhost:8000");
  });
  it("builds http:// from BACKEND_HOSTPORT", () => {
    expect(backendBase({ BACKEND_HOSTPORT: "ghost-backend:8000" })).toBe("http://ghost-backend:8000");
  });
  it("tolerates a scheme or trailing slash in BACKEND_HOSTPORT", () => {
    expect(backendBase({ BACKEND_HOSTPORT: "http://ghost-backend:8000/" })).toBe("http://ghost-backend:8000");
  });
  it("BACKEND_URL wins and loses its trailing slash", () => {
    expect(backendBase({ BACKEND_URL: "http://b:1/", BACKEND_HOSTPORT: "x:2" })).toBe("http://b:1");
  });
  it("ignores blank values", () => {
    expect(backendBase({ BACKEND_URL: " ", BACKEND_HOSTPORT: "" })).toBe("http://localhost:8000");
  });
});
