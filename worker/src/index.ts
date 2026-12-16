import { Hono } from "hono";
import pkg from "../package.json";
import { withEdgeCache } from "./middleware/cache.js";
import { clampDimension } from "./services/artwork.js";
import { getClassicSpecimen, getDayIndex, getUtcDateIso } from "./services/classic.js";
import { fetchLocalSpecimen, parseCoordinates } from "./services/inaturalist.js";
import type { DisplayMode, SpecimenCategory, WorkerEnv } from "./types.js";

const app = new Hono<{ Bindings: WorkerEnv }>();

function parseMode(raw: string | undefined): DisplayMode {
  return raw === "local" ? "local" : "classic";
}

function parseCategory(raw: string | undefined): SpecimenCategory {
  if (raw === "botanical" || raw === "fungi") return raw;
  return "all";
}

function parseTtl(raw: string | undefined, fallback: number): number {
  const parsed = Number.parseInt(raw ?? "", 10);
  return Number.isFinite(parsed) && parsed > 0 ? parsed : fallback;
}

app.get("/health", (c) => {
  return c.json({
    ok: true,
    service: "botanical-trmnl-worker",
    version: pkg.version
  });
});

app.get("/v1/botanical/daily", async (c) => {
  const mode = parseMode(c.req.query("mode"));
  const category = parseCategory(c.req.query("category"));
  const rawLatLon = c.req.query("lat_lon");
  const width = clampDimension(c.req.query("width"), 280, 120, 400);
  const height = clampDimension(c.req.query("height"), 350, 140, 440);

  const nowMs = Date.now();
  const dateIso = getUtcDateIso(nowMs);
  const dayIndex = getDayIndex(nowMs);
  const artworkServiceUrl = c.env?.ARTWORK_SERVICE_URL;

  const classicTtl = parseTtl(c.env?.DEFAULT_CACHE_TTL_CLASSIC, 86400);
  const localTtl = parseTtl(c.env?.DEFAULT_CACHE_TTL_LOCAL, 10800);

  if (mode === "local") {
    const coords = parseCoordinates(rawLatLon);
    if (coords) {
      const cacheKey = `https://cache.internal/botanical/local/${category}/${coords.roundedLat},${coords.roundedLon}/${width}x${height}/${dateIso}`;
      return withEdgeCache(cacheKey, localTtl, async () => {
        const localPayload = await fetchLocalSpecimen({
          coords,
          category,
          dateIso,
          dayIndex,
          width,
          height,
          artworkServiceUrl
        });

        if (localPayload) {
          return Response.json(localPayload);
        }

        const fallback = getClassicSpecimen({
          category,
          dateIso,
          dayIndex,
          width,
          height,
          artworkServiceUrl,
          noteOverride: "Archive fallback (no local sightings)"
        });
        return Response.json(fallback);
      });
    }

    const fallback = getClassicSpecimen({
      category,
      dateIso,
      dayIndex,
      width,
      height,
      artworkServiceUrl,
      noteOverride: "Archive fallback (set lat/lon for local)"
    });
    return c.json(fallback);
  }

  const cacheKey = `https://cache.internal/botanical/classic/${category}/${width}x${height}/${dateIso}`;
  return withEdgeCache(cacheKey, classicTtl, async () => {
    const payload = getClassicSpecimen({
      category,
      dateIso,
      dayIndex,
      width,
      height,
      artworkServiceUrl
    });
    return Response.json(payload);
  });
});

export default app;
