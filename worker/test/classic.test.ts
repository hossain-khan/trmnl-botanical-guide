import { describe, expect, it } from "vitest";
import classicPlates from "../src/data/classic-plates.json" with { type: "json" };
import { filterPlatesByCategory, getClassicSpecimen } from "../src/services/classic.js";
import type { ClassicPlateRecord } from "../src/types.js";

const plates = classicPlates as ClassicPlateRecord[];

describe("classic plate selector", () => {
  it("contains both botanical and fungi plates", () => {
    expect(plates.length).toBeGreaterThanOrEqual(20);
    expect(filterPlatesByCategory(plates, "botanical").length).toBeGreaterThan(0);
    expect(filterPlatesByCategory(plates, "fungi").length).toBeGreaterThan(0);
  });

  it("rotates deterministically by dayIndex", () => {
    const day0 = getClassicSpecimen({
      category: "all",
      dayIndex: 0,
      dateIso: "2026-12-16",
      width: 280,
      height: 350
    });
    const day1 = getClassicSpecimen({
      category: "all",
      dayIndex: 1,
      dateIso: "2026-12-17",
      width: 280,
      height: 350
    });
    expect(day0.latin_name).not.toEqual(day1.latin_name);
  });

  it("filters strictly by category", () => {
    const fungi = getClassicSpecimen({
      category: "fungi",
      dayIndex: 3,
      width: 280,
      height: 350
    });
    expect(fungi.category).toBe("fungi");
    expect(fungi.kingdom_label).toBe("FUNGI • MYCOLOGY");

    const botanical = getClassicSpecimen({
      category: "botanical",
      dayIndex: 3,
      width: 280,
      height: 350
    });
    expect(botanical.category).toBe("botanical");
    expect(botanical.kingdom_label).toBe("BOTANICAL • FLORA");
  });

  it("routes through ARTWORK_SERVICE_URL when configured", () => {
    const specimen = getClassicSpecimen({
      category: "all",
      dayIndex: 0,
      width: 240,
      height: 300,
      artworkServiceUrl: "https://art.example.com/"
    });
    expect(specimen.image_url).toContain("https://art.example.com/dither?");
    expect(specimen.image_url).toContain("w=240");
    expect(specimen.image_url).toContain("h=300");
    expect(specimen.image_url).toContain("method=atkinson");
  });
});
