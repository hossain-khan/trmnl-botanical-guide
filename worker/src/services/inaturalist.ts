import type { SpecimenCategory, SpecimenPayload } from "../types.js";
import { buildArtworkUrl, truncateAtWordBoundary } from "./artwork.js";

export interface ParsedCoordinates {
  lat: number;
  lon: number;
  roundedLat: string;
  roundedLon: string;
}

interface InatObservation {
  id: number;
  uri?: string;
  place_guess?: string;
  observed_on?: string;
  description?: string;
  taxon?: {
    name?: string;
    preferred_common_name?: string;
    iconic_taxon_name?: string;
  };
  photos?: Array<{
    url?: string;
  }>;
}

interface InatResponse {
  results?: InatObservation[];
}

export function parseCoordinates(raw: string | undefined): ParsedCoordinates | null {
  if (!raw) return null;
  const parts = raw.split(",").map((part) => part.trim());
  if (parts.length !== 2) return null;

  const lat = Number.parseFloat(parts[0]);
  const lon = Number.parseFloat(parts[1]);
  if (!Number.isFinite(lat) || !Number.isFinite(lon)) return null;
  if (lat < -90 || lat > 90 || lon < -180 || lon > 180) return null;

  return {
    lat,
    lon,
    roundedLat: lat.toFixed(1),
    roundedLon: lon.toFixed(1)
  };
}

function getSeasonFromDate(dateIso: string): string {
  const month = Number.parseInt(dateIso.slice(5, 7), 10);
  if (month >= 3 && month <= 5) return "Spring";
  if (month >= 6 && month <= 8) return "Summer";
  if (month >= 9 && month <= 11) return "Autumn";
  return "Winter";
}

export async function fetchLocalSpecimen(options: {
  coords: ParsedCoordinates;
  category: SpecimenCategory;
  dateIso: string;
  dayIndex: number;
  width: number;
  height: number;
  artworkServiceUrl?: string;
}): Promise<SpecimenPayload | null> {
  const { coords, category, dateIso, dayIndex, width, height, artworkServiceUrl } = options;

  const iconicTaxa =
    category === "botanical" ? "Plantae" : category === "fungi" ? "Fungi" : "Plantae,Fungi";

  const params = new URLSearchParams({
    lat: coords.roundedLat,
    lng: coords.roundedLon,
    radius: "15",
    iconic_taxa: iconicTaxa,
    quality_grade: "research",
    photos: "true",
    order_by: "votes",
    per_page: "10"
  });

  try {
    const response = await fetch(`https://api.inaturalist.org/v1/observations?${params.toString()}`, {
      headers: {
        Accept: "application/json",
        "User-Agent": "trmnl-botanical-guide/1.0 (https://github.com/hossain-khan/trmnl-botanical-guide)"
      },
      signal: AbortSignal.timeout(4000)
    });

    if (!response.ok) return null;
    const data = (await response.json()) as InatResponse;
    const withPhotos = (data.results ?? []).filter(
      (obs) => obs.taxon?.name && obs.photos?.[0]?.url
    );
    if (withPhotos.length === 0) return null;

    const chosen = withPhotos[dayIndex % withPhotos.length];
    const isFungi = chosen.taxon?.iconic_taxon_name === "Fungi";
    const resolvedCategory: "botanical" | "fungi" = isFungi ? "fungi" : "botanical";
    const rawPhotoUrl = (chosen.photos?.[0]?.url ?? "").replace("square", "large");
    const latinName = chosen.taxon?.name ?? "Unknown species";
    const commonName = chosen.taxon?.preferred_common_name ?? latinName;
    const placeGuess = chosen.place_guess?.trim() || `${coords.roundedLat}, ${coords.roundedLon}`;
    const observedDate = chosen.observed_on || dateIso;
    const description =
      chosen.description?.trim() ||
      `Research-grade sighting recorded near ${placeGuess} on ${observedDate}.`;

    return {
      has_data: true,
      mode: "local",
      category: resolvedCategory,
      plate_number: `OBS #${chosen.id}`,
      common_name: commonName,
      latin_name: latinName,
      kingdom_label: isFungi ? "FUNGI • LOCAL SIGHTING" : "FLORA • LOCAL SIGHTING",
      family: chosen.taxon?.iconic_taxon_name ?? (isFungi ? "Fungi" : "Plantae"),
      region: placeGuess,
      habitat: "Field observation",
      season: getSeasonFromDate(observedDate),
      note: `Observed ${observedDate}`,
      field_notes: truncateAtWordBoundary(description, 190),
      image_url: buildArtworkUrl(rawPhotoUrl, width, height, artworkServiceUrl),
      source_name: "iNaturalist (Research Grade)",
      source_url: chosen.uri || `https://www.inaturalist.org/observations/${chosen.id}`,
      date: dateIso
    };
  } catch {
    return null;
  }
}
