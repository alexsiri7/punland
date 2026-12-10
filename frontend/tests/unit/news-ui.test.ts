import { describe, expect, it } from "vitest";
import type { Hotspot, World } from "../../src/domain";
import { createHotspotLayer } from "../../src/presentation/ui/hotspots";
import { createWorldSwitcher } from "../../src/presentation/ui/worlds";

// News in the online world flashes on the hotspots' buttons and the world switcher (`data-new`).

const spot = (id: string) =>
  ({
    id,
    name: id,
    target: { node: id },
    interactions: [],
  }) as unknown as Hotspot;

describe("flashing news", () => {
  it("marks the hotspots that are news, those placed later too", () => {
    let known = false;
    const layer = createHotspotLayer(
      document,
      [spot("a"), spot("b")],
      (h) =>
        h.id === "a" || known ? { x: 10, y: 10, width: 20, height: 20 } : null,
      true,
      { hover() {}, activate() {} },
    );
    layer.mark(new Set(["a", "b"]));
    expect(
      layer.element
        .querySelector('[data-hotspot="a"]')
        ?.hasAttribute("data-new"),
    ).toBe(true);
    known = true;
    layer.placePending();
    expect(
      layer.element
        .querySelector('[data-hotspot="b"]')
        ?.hasAttribute("data-new"),
    ).toBe(true);
    layer.mark(new Set(["b"]));
    expect(
      layer.element
        .querySelector('[data-hotspot="a"]')
        ?.hasAttribute("data-new"),
    ).toBe(false);
  });

  it("marks the worlds that hold news", () => {
    const worlds = [
      { id: "street", name: "Street", start: "x" },
      { id: "online", name: "Online", start: "y" },
    ] as unknown as World[];
    const switcher = createWorldSwitcher(
      document,
      worlds,
      "street",
      () => true,
      { enter() {} },
    );
    switcher.mark(new Set(["online"]));
    expect(
      switcher.element
        .querySelector('[data-world="online"]')
        ?.hasAttribute("data-new"),
    ).toBe(true);
    expect(
      switcher.element
        .querySelector('[data-world="street"]')
        ?.hasAttribute("data-new"),
    ).toBe(false);
  });
});
