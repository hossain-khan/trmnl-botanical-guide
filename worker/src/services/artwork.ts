export function clampDimension(value: string | undefined, fallback: number, min: number, max: number): number {
  const parsed = Number.parseInt(value ?? "", 10);
  if (Number.isNaN(parsed)) return fallback;
  return Math.max(min, Math.min(max, parsed));
}

export function buildArtworkUrl(
  rawImageUrl: string,
  width: number,
  height: number,
  artworkServiceUrl?: string
): string {
  const base = artworkServiceUrl?.trim().replace(/\/+$/, "");
  if (!base) {
    return rawImageUrl;
  }

  const params = new URLSearchParams({
    url: rawImageUrl,
    w: String(width),
    h: String(height),
    method: "atkinson"
  });
  return `${base}/dither?${params.toString()}`;
}

export function truncateAtWordBoundary(text: string, maxLength = 190): string {
  const normalized = text.replace(/\s+/g, " ").trim();
  if (normalized.length <= maxLength) return normalized;

  const sliced = normalized.slice(0, maxLength - 3);
  const lastSpace = sliced.lastIndexOf(" ");
  const boundary = lastSpace > Math.floor(maxLength * 0.6) ? sliced.slice(0, lastSpace) : sliced;
  return `${boundary.trimEnd()}...`;
}
