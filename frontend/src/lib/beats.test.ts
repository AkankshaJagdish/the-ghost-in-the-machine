import { result } from "@/test/fixtures";
import { mapObjectsToBeats } from "./beats";

describe("mapObjectsToBeats", () => {
  it("joins beats and assets per object, with null for quiet objects", () => {
    const items = mapObjectsToBeats(result.scene);
    expect(items[0]).toMatchObject({ id: "o1", beat: "Someone sat here a moment ago.", assets: ["Seated Silhouette"] });
    expect(items[1]).toMatchObject({ id: "o2", beat: null, assets: [] });
  });
});
