export type DisplayMode = "classic" | "local";
export type SpecimenCategory = "all" | "botanical" | "fungi";

export interface ClassicPlateRecord {
  id: string;
  category: "botanical" | "fungi";
  plate_number: string;
  common_name: string;
  latin_name: string;
  family: string;
  region: string;
  habitat: string;
  season: string;
  note: string;
  field_notes: string;
  raw_image_url: string;
  source_name: string;
  source_url: string;
}

export interface SpecimenPayload {
  has_data: boolean;
  mode: DisplayMode;
  category: "botanical" | "fungi";
  plate_number: string;
  common_name: string;
  latin_name: string;
  kingdom_label: string;
  family: string;
  region: string;
  habitat: string;
  season: string;
  note: string;
  field_notes: string;
  image_url: string;
  source_name: string;
  source_url: string;
  date: string;
}

export interface WorkerEnv {
  ARTWORK_SERVICE_URL?: string;
  DEFAULT_CACHE_TTL_CLASSIC?: string;
  DEFAULT_CACHE_TTL_LOCAL?: string;
}
