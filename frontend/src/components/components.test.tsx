import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { result } from "@/test/fixtures";
import { FallbackScene } from "@/components/FallbackScene";
import { Hero } from "@/components/Hero";
import { SceneView } from "@/components/SceneView";
import { SoundToggle } from "@/components/SoundToggle";
import { Upload } from "@/components/Upload";
import { BeforeAfter } from "@/components/BeforeAfter";
import { DEFAULT_SOURCE_URL, SiteFooter } from "@/components/SiteFooter";

afterEach(() => vi.restoreAllMocks());

describe("Hero", () => {
  it("shows the exact CTA and fires onStart", async () => {
    const onStart = vi.fn();
    render(<Hero onStart={onStart} />);
    await userEvent.click(screen.getByRole("button", { name: "Haunt Your Room" }));
    expect(onStart).toHaveBeenCalled();
  });
});

describe("SoundToggle", () => {
  it("is muted by default and toggles", async () => {
    render(<SoundToggle />);
    const btn = screen.getByRole("button");
    expect(btn).toHaveAttribute("aria-pressed", "false");
    expect(btn).toHaveTextContent(/Sound off/);
    await userEvent.click(btn);
    expect(btn).toHaveAttribute("aria-pressed", "true");
    await userEvent.click(btn);
    expect(btn).toHaveAttribute("aria-pressed", "false");
  });
  it("does not create audio until the user clicks", () => {
    const ctor = vi.fn();
    vi.stubGlobal("AudioContext", ctor);
    render(<SoundToggle />);
    expect(ctor).not.toHaveBeenCalled();
    vi.unstubAllGlobals();
  });
});

describe("Upload", () => {
  it("rejects a bad file and offers the default room", async () => {
    const onDefault = vi.fn();
    render(<Upload busy={false} error={null} onSubmit={vi.fn()} onUseDefault={onDefault} />);
    const input = document.querySelector<HTMLInputElement>("input[type=file]")!;
    await userEvent.upload(input, new File(["x"], "a.pdf", { type: "application/pdf" }), { applyAccept: false });
    expect(screen.getByRole("alert")).toHaveTextContent(/JPEG, PNG, or WebP/);
    await userEvent.click(screen.getByRole("button", { name: "Use the default haunted room" }));
    expect(onDefault).toHaveBeenCalled();
  });
  it("submits a valid file", async () => {
    const onSubmit = vi.fn();
    render(<Upload busy={false} error={null} onSubmit={onSubmit} onUseDefault={vi.fn()} />);
    const file = new File(["x"], "room.png", { type: "image/png" });
    await userEvent.upload(document.querySelector<HTMLInputElement>("input[type=file]")!, file);
    await userEvent.click(screen.getByRole("button", { name: "Haunt it" }));
    expect(onSubmit).toHaveBeenCalledWith(file);
  });
  it("offers the default room on server error", () => {
    render(<Upload busy={false} error="boom" onSubmit={vi.fn()} onUseDefault={vi.fn()} />);
    expect(screen.getByRole("button", { name: "Use the default haunted room" })).toBeInTheDocument();
  });
});

describe("BeforeAfter", () => {
  it("has a keyboard-operable slider", () => {
    render(<BeforeAfter photoUrl={null} />);
    const slider = screen.getByRole("slider");
    // Arrow-key stepping is native <input type="range"> behavior; jsdom does not emulate it.
    expect(slider.tagName).toBe("INPUT");
    expect(slider).not.toHaveAttribute("tabindex", "-1");
    fireEvent.change(slider, { target: { value: "80" } });
    expect(slider).toHaveValue("80");
    expect(slider).toHaveAttribute("aria-valuetext", "80 percent haunted");
  });
});

describe("FallbackScene", () => {
  it("lists objects and reveals a beat on selection", async () => {
    const onSelect = vi.fn();
    const { rerender } = render(<FallbackScene scene={result.scene} selectedId={null} onSelect={onSelect} />);
    await userEvent.click(screen.getByRole("button", { name: "sofa" }));
    expect(onSelect).toHaveBeenCalledWith("o1");
    rerender(<FallbackScene scene={result.scene} selectedId="o1" onSelect={onSelect} />);
    expect(screen.getByText("Someone sat here a moment ago.")).toBeInTheDocument();
  });
});

describe("SceneView", () => {
  it("renders the accessible fallback when WebGL is unavailable", async () => {
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
    render(<SceneView result={result} />);
    expect(await screen.findByTestId("fallback-scene")).toBeInTheDocument();
    expect(screen.queryByRole("application")).not.toBeInTheDocument();
    await userEvent.click(screen.getAllByRole("button", { name: "sofa" })[0]!);
    expect(screen.getAllByText("Someone sat here a moment ago.").length).toBeGreaterThan(0);
  });
});

describe("SiteFooter", () => {
  it("links to the source code and names the AGPL component", () => {
    vi.stubEnv("NEXT_PUBLIC_SOURCE_URL", "");
    render(<SiteFooter />);
    expect(screen.getByRole("link", { name: "Source code" })).toHaveAttribute("href", DEFAULT_SOURCE_URL);
    expect(screen.getByText(/AGPL-3\.0/)).toBeInTheDocument();
    vi.unstubAllEnvs();
  });

  it("uses NEXT_PUBLIC_SOURCE_URL when set", () => {
    vi.stubEnv("NEXT_PUBLIC_SOURCE_URL", "https://example.org/src");
    render(<SiteFooter />);
    expect(screen.getByRole("link", { name: "Source code" })).toHaveAttribute("href", "https://example.org/src");
    vi.unstubAllEnvs();
  });
});
