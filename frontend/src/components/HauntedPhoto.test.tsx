import { fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { result } from "@/test/fixtures";
import { HauntedPhoto } from "@/components/HauntedPhoto";
import { playReveal } from "@/lib/sound";
import type { HauntResponse } from "@/lib/types";

vi.mock("@/lib/sound", () => ({ playReveal: vi.fn() }));

afterEach(() => vi.clearAllMocks());

const hotspot = (name: string) => screen.getByRole("button", { name: `${name}: reveal its story` });

describe("HauntedPhoto", () => {
  it("shows the uploaded photo as the background with the section title", () => {
    render(<HauntedPhoto result={result} photoUrl="blob:room" />);
    expect(screen.getByRole("heading", { name: "Explore Your Haunted Room" })).toBeInTheDocument();
    expect(screen.getByAltText("Your uploaded room, haunted")).toHaveAttribute("src", "blob:room");
  });

  it("places hotspots at the bbox percentages of the photo box", () => {
    render(<HauntedPhoto result={result} photoUrl="blob:room" />);
    const sofa = hotspot("sofa");
    expect(sofa.style.left).toBe("10%");
    expect(sofa.style.top).toBe("50%");
    expect(sofa.style.width).toBe("40%");
    expect(sofa.style.height).toBe("30%");
    // Same box as the stage: it follows the photo, whatever size the layout gives it.
    expect(sofa.parentElement).toBe(screen.getByTestId("stage"));
  });

  it("matches the stage aspect ratio to the photo, portrait or landscape", () => {
    render(<HauntedPhoto result={result} photoUrl="blob:room" />);
    const img = screen.getByAltText("Your uploaded room, haunted");
    Object.defineProperty(img, "naturalWidth", { value: 3024 });
    Object.defineProperty(img, "naturalHeight", { value: 4032 });
    fireEvent.load(img);
    const stage = screen.getByTestId("stage");
    expect(Number(stage.dataset.ratio)).toBeCloseTo(0.75, 3);
    expect(stage.style.width).toContain("vh");
  });

  it("selects an object, highlights it and opens its story", async () => {
    render(<HauntedPhoto result={result} photoUrl={null} />);
    expect(screen.queryByTestId("beat-card")).not.toBeInTheDocument();
    await userEvent.click(hotspot("sofa"));
    expect(hotspot("sofa")).toHaveAttribute("aria-pressed", "true");
    expect(hotspot("sofa")).toHaveClass("is-selected");
    const card = screen.getByTestId("beat-card");
    expect(within(card).getByText("Someone sat here a moment ago.")).toBeInTheDocument();
    expect(within(card).getByText("Seated Silhouette")).toBeInTheDocument();
    await userEvent.click(hotspot("tv"));
    expect(hotspot("sofa")).toHaveAttribute("aria-pressed", "false");
    expect(screen.getByText("The screen hums to itself.")).toBeInTheDocument();
  });

  it("supports keyboard: arrows move between markers, Enter selects, Escape closes", async () => {
    render(<HauntedPhoto result={result} photoUrl={null} />);
    hotspot("sofa").focus();
    await userEvent.keyboard("{ArrowRight}");
    expect(hotspot("tv")).toHaveFocus();
    await userEvent.keyboard("{ArrowRight}");
    expect(hotspot("sofa")).toHaveFocus();
    await userEvent.keyboard("{ArrowLeft}");
    expect(hotspot("tv")).toHaveFocus();
    await userEvent.keyboard("{Enter}");
    expect(screen.getByTestId("beat-card")).toHaveTextContent("The screen hums to itself.");
    await userEvent.keyboard("{Escape}");
    expect(screen.queryByTestId("beat-card")).not.toBeInTheDocument();
  });

  it("offers a list of objects as an alternative to the photo markers", async () => {
    render(<HauntedPhoto result={result} photoUrl={null} />);
    await userEvent.click(within(screen.getByRole("group", { name: "Objects in the room" })).getByRole("button", { name: "tv" }));
    expect(screen.getByTestId("beat-card")).toBeInTheDocument();
  });

  it("renders a distinct effect per object type", () => {
    const { container } = render(<HauntedPhoto result={result} photoUrl={null} />);
    expect(container.querySelector('[data-effect="sofa"]')).toBeInTheDocument();
    expect(container.querySelector('[data-effect="tv"]')).toBeInTheDocument();
  });

  it("shows a labelled generic experience, with no hotspots, when vision fell back", () => {
    const fb: HauntResponse = { ...result, fallbacks: { ...result.fallbacks, vision: true } };
    const { container } = render(<HauntedPhoto result={fb} photoUrl="blob:room" />);
    expect(screen.getByTestId("generic-notice")).toHaveTextContent("Generic haunted experience");
    expect(screen.getByTestId("haunted-photo")).toHaveAttribute("data-mode", "generic");
    expect(screen.queryByRole("button", { name: /reveal its story/ })).not.toBeInTheDocument();
    expect(container.querySelector('[data-effect="generic"]')).toBeInTheDocument();
    expect(container.querySelector('[data-effect="sofa"]')).not.toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "The story" })).toBeInTheDocument();
  });

  it("keeps sound off by default and only plays after opt-in", async () => {
    render(<HauntedPhoto result={result} photoUrl={null} />);
    await userEvent.click(hotspot("sofa"));
    expect(playReveal).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole("checkbox", { name: /short chime/ }));
    await userEvent.click(hotspot("tv"));
    expect(playReveal).toHaveBeenCalledTimes(1);
  });

  it("hides the sound option under prefers-reduced-motion", () => {
    window.matchMedia = ((q: string) =>
      ({ matches: true, media: q, addEventListener: vi.fn(), removeEventListener: vi.fn() }) as unknown as MediaQueryList) as typeof window.matchMedia;
    render(<HauntedPhoto result={result} photoUrl={null} />);
    expect(screen.queryByRole("checkbox")).not.toBeInTheDocument();
    // @ts-expect-error jsdom has no matchMedia; remove the stub again
    delete window.matchMedia;
  });
});
