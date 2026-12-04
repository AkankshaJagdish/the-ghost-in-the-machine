import { result } from "@/test/fixtures";
import { ApiError, hauntDefault, hauntPhoto } from "./api";

afterEach(() => vi.restoreAllMocks());

describe("api client", () => {
  it("posts the file to the same-origin proxy", async () => {
    const spy = vi.spyOn(globalThis, "fetch").mockResolvedValue(Response.json(result));
    const res = await hauntPhoto(new File(["x"], "r.png", { type: "image/png" }));
    expect(res.scene_id).toBe("abc");
    expect(spy.mock.calls[0]?.[0]).toBe("/api/haunt");
  });
  it("surfaces backend detail on error", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(Response.json({ detail: "Unsupported file type" }, { status: 415 }));
    await expect(hauntDefault()).rejects.toMatchObject({ message: "Unsupported file type", status: 415 });
    expect(new ApiError("x", 1).status).toBe(1);
  });
});
