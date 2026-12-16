import { afterEach, describe, expect, it, vi } from "vitest";
import app from "../src/index.js";

describe("botanical worker routes", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("GET /health returns ok", async () => {
    const res = await app.request("/health");
    expect(res.status).toBe(200);
    expect(await res.json()).toEqual({
      ok: true,
      service: "botanical-trmnl-worker",
      version: "1.0.0"
    });
  });

  it("GET /v1/botanical/daily defaults to classic mode", async () => {
    const res = await app.request("/v1/botanical/daily");
    expect(res.status).toBe(200);
    const body = (await res.json()) as Record<string, unknown>;
    expect(body.has_data).toBe(true);
    expect(body.mode).toBe("classic");
    expect(typeof body.common_name).toBe("string");
    expect(typeof body.latin_name).toBe("string");
    expect(typeof body.image_url).toBe("string");
    expect(String(body.field_notes).length).toBeLessThanOrEqual(190);
  });

  it("GET /v1/botanical/daily in local mode without lat_lon falls back gracefully to classic", async () => {
    const res = await app.request("/v1/botanical/daily?mode=local");
    expect(res.status).toBe(200);
    const body = (await res.json()) as Record<string, unknown>;
    expect(body.mode).toBe("classic");
    expect(String(body.note)).toContain("Archive fallback");
  });

  it("GET /v1/botanical/daily in local mode fetches and normalizes iNaturalist observation", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          results: [
            {
              id: 123456,
              uri: "https://www.inaturalist.org/observations/123456",
              place_guess: "Toronto, ON, Canada",
              observed_on: "2026-10-14",
              description: "Growing on a mossy birch log after autumn rain.",
              taxon: {
                name: "Amanita muscaria",
                preferred_common_name: "Fly Agaric",
                iconic_taxon_name: "Fungi"
              },
              photos: [
                {
                  url: "https://inaturalist-open-data.s3.amazonaws.com/photos/1/square.jpg"
                }
              ]
            }
          ]
        }),
        { status: 200, headers: { "Content-Type": "application/json" } }
      )
    );

    const res = await app.request("/v1/botanical/daily?mode=local&category=fungi&lat_lon=43.6532,-79.3832");
    expect(res.status).toBe(200);
    expect(fetchSpy).toHaveBeenCalledTimes(1);

    const body = (await res.json()) as Record<string, unknown>;
    expect(body.mode).toBe("local");
    expect(body.category).toBe("fungi");
    expect(body.common_name).toBe("Fly Agaric");
    expect(body.latin_name).toBe("Amanita muscaria");
    expect(body.plate_number).toBe("OBS #123456");
    expect(body.image_url).toBe("https://inaturalist-open-data.s3.amazonaws.com/photos/1/large.jpg");
    expect(body.source_url).toBe("https://www.inaturalist.org/observations/123456");
  });

  it("GET /v1/botanical/daily in local mode falls back to classic when iNaturalist fails", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(new Response("rate limited", { status: 429 }));

    const res = await app.request("/v1/botanical/daily?mode=local&lat_lon=43.6532,-79.3832");
    expect(res.status).toBe(200);
    const body = (await res.json()) as Record<string, unknown>;
    expect(body.mode).toBe("classic");
    expect(String(body.note)).toContain("Archive fallback");
  });
});
