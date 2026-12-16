# Botanical & Fungi Field Guide for TRMNL

A TRMNL ePaper plugin and edge-cached Cloudflare Worker (`botany.trmnl.us`) that displays daily vintage botanical & mycological plates or local seasonal sightings via iNaturalist across all four TRMNL layouts (`full`, `half_horizontal`, `half_vertical`, `quadrant`).

## Monorepo Architecture

```text
trmnl-botanical-guide/
├── src/                         # TRMNL Framework 3.4 Liquid templates & settings.yml
├── tests/                       # RSpec headless browser tests & visual layout gallery
├── assets/                      # Marketplace SVG/PNG icon & demo payload
├── .trmnlp.yml                  # Local TRMNL preview config
├── bin/trmnlp                   # Official TRMNL CLI wrapper
└── worker/                      # Cloudflare Worker (Hono + TypeScript + Vitest)
    ├── wrangler.toml            # Worker config & botany.trmnl.us custom domain route
    ├── src/
    │   ├── index.ts             # Hono routes (/health, /v1/botanical/daily)
    │   ├── data/                # Curated Wikimedia Commons / Wikipedia specimen plates
    │   ├── services/            # Classic rotation, iNaturalist client, artwork URLs
    │   └── middleware/          # Cloudflare Edge Cache (caches.default)
    └── test/                    # Vitest unit & route tests
```

## Features

- **Classic Archive Mode (Zero-Config Default):** Rotates daily through 30 curated public-domain / CC botanical and mycological specimens (`worker/src/data/classic-plates.json`).
- **Local Sightings Mode (iNaturalist):** Fetches research-grade plant and fungi observations near your `lat_lon` coordinates with 1-decimal grid caching and automatic fallback to Classic mode if unavailable.
- **Built-In TRMNL Dithering & QR Codes:** Uses TRMNL Framework 3.4 `image-dither` for ePaper plates and the native `qr_code` Liquid filter linking to Wikipedia or iNaturalist.
- **All 4 TRMNL Views:** Responsive layouts for `full`, `half_horizontal`, `half_vertical`, and `quadrant` across OG, TRMNL X, Kindle, and Frame (landscape & portrait).

## API Endpoints (`https://botany.trmnl.us`)

- `GET /health` — Service health check (`{"ok":true,"service":"botanical-trmnl-worker","version":"1.0.0"}`)
- `GET /v1/botanical/daily` — Normalized specimen payload for TRMNL polling:
  - `mode`: `classic` (default) | `local`
  - `category`: `all` (default) | `botanical` | `fungi`
  - `lat_lon`: optional `"lat,lon"` string for `local` mode
  - `width` / `height`: optional target dimensions

## Local Development & Testing

### TRMNL Recipe (Root)

```bash
./bin/trmnlp serve               # Live preview at http://localhost:4567
./bin/trmnlp lint                # Run all 36 official TRMNL lint checks
./bin/trmnlp test --report report # Run headless Firefox RSpec suite
npm run layout:report            # Regenerate tests/LAYOUT_TESTS.md gallery
./bin/trmnlp build --png         # Render _build/*.png screenshots
```

### Cloudflare Worker (`worker/`)

```bash
cd worker
npm install
npm run typecheck && npm test    # Run TypeScript check & Vitest suite
npm run dev                      # Start local wrangler dev server
npm run deploy                   # Deploy to Cloudflare Workers (botany.trmnl.us)
```

## License

MIT — see [LICENSE](LICENSE).
