import classicPlatesData from "../data/classic-plates.json" with { type: "json" };
import type { ClassicPlateRecord, SpecimenCategory, SpecimenPayload } from "../types.js";
import { buildArtworkUrl, truncateAtWordBoundary } from "./artwork.js";

const classicPlates = classicPlatesData as ClassicPlateRecord[];

export function getUtcDateIso(nowMs = Date.now()): string {
  return new Date(nowMs).toISOString().slice(0, 10);
}

export function getDayIndex(nowMs = Date.now()): number {
  return Math.floor(nowMs / 86_400_000);
}

export function filterPlatesByCategory(
  plates: ClassicPlateRecord[],
  category: SpecimenCategory
): ClassicPlateRecord[] {
  if (category === "botanical" || category === "fungi") {
    const filtered = plates.filter((plate) => plate.category === category);
    if (filtered.length > 0) return filtered;
  }
  return plates;
}

export function getClassicSpecimen(options: {
  category: SpecimenCategory;
  dateIso?: string;
  dayIndex?: number;
  width: number;
  height: number;
  artworkServiceUrl?: string;
  noteOverride?: string;
}): SpecimenPayload {
  const {
    category,
    dateIso = getUtcDateIso(),
    dayIndex = getDayIndex(),
    width,
    height,
    artworkServiceUrl,
    noteOverride
  } = options;

  const pool = filterPlatesByCategory(classicPlates, category);
  const selected = pool[Math.abs(dayIndex) % pool.length];

  return {
    has_data: true,
    mode: "classic",
    category: selected.category,
    plate_number: selected.plate_number,
    common_name: selected.common_name,
    latin_name: selected.latin_name,
    kingdom_label: selected.category === "fungi" ? "FUNGI • MYCOLOGY" : "BOTANICAL • FLORA",
    family: selected.family,
    region: selected.region,
    habitat: selected.habitat,
    season: selected.season,
    note: noteOverride ?? selected.note,
    field_notes: truncateAtWordBoundary(selected.field_notes, 190),
    image_url: buildArtworkUrl(selected.raw_image_url, width, height, artworkServiceUrl),
    source_name: selected.source_name,
    source_url: selected.source_url,
    date: dateIso
  };
}
