import { describe, expect, it } from "vitest";
import { clientIp } from "./clientIp";

describe("clientIp", () => {
  it("returns null without a header", () => {
    expect(clientIp(null, {})).toBeNull();
  });
  it("takes the right-most entry by default, ignoring caller-supplied hops to its left", () => {
    expect(clientIp("6.6.6.6, 9.9.9.9", {})).toBe("9.9.9.9");
  });
  it("skips one entry per trusted proxy hop", () => {
    expect(clientIp("6.6.6.6, 9.9.9.9, 10.0.0.2", { TRUSTED_PROXY_HOPS: "2" })).toBe("9.9.9.9");
  });
  it("returns null when the header has fewer entries than hops", () => {
    expect(clientIp("6.6.6.6", { TRUSTED_PROXY_HOPS: "2" })).toBeNull();
  });
  it("rejects values that are not addresses", () => {
    expect(clientIp("<script>", {})).toBeNull();
  });
});

describe("clientIp spoofing", () => {
  it("ignores any number of caller-prepended entries", () => {
    expect(clientIp("1.1.1.1, 2.2.2.2, 3.3.3.3, 9.9.9.9", {})).toBe("9.9.9.9");
    expect(clientIp("1.1.1.1, 2.2.2.2, 3.3.3.3, 9.9.9.9, 10.0.0.2", { TRUSTED_PROXY_HOPS: "2" })).toBe("9.9.9.9");
  });
  it("returns null when the picked entry is not an address", () => {
    expect(clientIp("9.9.9.9, evil", {})).toBeNull();
  });
});
