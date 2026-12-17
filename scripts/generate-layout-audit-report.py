#!/usr/bin/env python3
"""
Generate a rich static HTML layout audit report from the persistent JSON
assessment file.

Usage:
    python3 scripts/generate-layout-audit-report.py
    python3 scripts/generate-layout-audit-report.py \
        --json docs/layout-audit/layout-render-assessments.json \
        --output docs/layout-audit/layout-audit-report.html

The JSON file is the source of truth. The script validates the schema and
cross-checks renderings against tests/images so stale or missing assessments
fail loudly.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_JSON = ROOT / "docs" / "layout-audit" / "layout-render-assessments.json"
DEFAULT_OUTPUT = ROOT / "docs" / "layout-audit" / "layout-audit-report.html"
IMAGES_DIR = ROOT / "tests" / "images"

STATUS_ORDER = ["pass", "warning", "broken"]
STATUS_ICON = {"pass": "✅", "warning": "⚠️", "broken": "❌"}
STATUS_LABEL = {"pass": "Looks correct", "warning": "Issues seen", "broken": "Broken"}


class AuditError(Exception):
    pass


def load_and_validate(json_path: Path) -> dict:
    try:
        data = json.loads(json_path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise AuditError(f"Assessment JSON not found: {json_path}") from exc
    except json.JSONDecodeError as exc:
        raise AuditError(f"Invalid JSON in {json_path}: {exc}") from exc

    for key in (
        "schema_version",
        "title",
        "updated_at",
        "status_legend",
        "devices",
        "views",
        "variations",
        "findings",
        "renderings",
    ):
        if key not in data:
            raise AuditError(f"Missing top-level key: {key}")

    findings = data["findings"]
    if not isinstance(findings, dict):
        raise AuditError("findings must be an object")
    for fid, finding in findings.items():
        for field in ("severity", "title", "description", "fix"):
            if not finding.get(field):
                raise AuditError(f"Finding {fid!r} missing {field!r}")
        if finding["severity"] not in ("warning", "broken"):
            raise AuditError(f"Finding {fid!r} has invalid severity {finding['severity']!r}")

    renderings = data["renderings"]
    if not isinstance(renderings, list) or not renderings:
        raise AuditError("renderings must be a non-empty array")

    seen_ids: set[str] = set()
    referenced_images: set[str] = set()
    for index, item in enumerate(renderings):
        for field in (
            "id",
            "variation",
            "device",
            "orientation",
            "view",
            "image",
            "status",
            "issue_ids",
            "assessment",
        ):
            if field not in item:
                raise AuditError(f"rendering[{index}] missing {field!r}")
        rid = item["id"]
        if rid in seen_ids:
            raise AuditError(f"Duplicate rendering id: {rid}")
        seen_ids.add(rid)
        if item["variation"] not in data["variations"]:
            raise AuditError(f"{rid}: unknown variation {item['variation']!r}")
        if item["device"] not in data["devices"]:
            raise AuditError(f"{rid}: unknown device {item['device']!r}")
        if item["orientation"] not in ("landscape", "portrait"):
            raise AuditError(f"{rid}: invalid orientation {item['orientation']!r}")
        if item["view"] not in data["views"]:
            raise AuditError(f"{rid}: unknown view {item['view']!r}")
        if not isinstance(item["issue_ids"], list):
            raise AuditError(f"{rid}: issue_ids must be an array")
        for issue_id in item["issue_ids"]:
            if issue_id not in findings:
                raise AuditError(f"{rid}: unknown issue id {issue_id!r}")
        expected_status = "pass"
        if item["issue_ids"]:
            severities = {findings[i]["severity"] for i in item["issue_ids"]}
            expected_status = "broken" if "broken" in severities else "warning"
        if item["status"] != expected_status:
            raise AuditError(
                f"{rid}: status {item['status']!r} does not match issue_ids "
                f"(expected {expected_status!r}). Update issue_ids or finding severity."
            )
        image_path = ROOT / item["image"]
        if not image_path.exists():
            raise AuditError(f"{rid}: image does not exist: {item['image']}")
        referenced_images.add(image_path.name)

    # Ensure every generated test image is assessed (catches new scenarios/dimensions)
    if IMAGES_DIR.exists():
        on_disk = {p.name for p in IMAGES_DIR.glob("*.png")}
        unassessed = sorted(on_disk - referenced_images)
        if unassessed:
            sample = ", ".join(unassessed[:8])
            raise AuditError(
                f"{len(unassessed)} image(s) in tests/images are not in the assessment JSON "
                f"(first: {sample}). Run `npm run layout:report`, review the new screenshots, "
                "and add/update corresponding renderings in the JSON."
            )
    return data


def build_html(data: dict, output_path: Path) -> str:
    renderings = data["renderings"]
    findings = data["findings"]
    variations = data["variations"]
    devices = data["devices"]
    views = data["views"]

    issue_counts: Counter[str] = Counter()
    status_counts: Counter[str] = Counter()
    variation_counts: dict[str, Counter[str]] = defaultdict(Counter)
    for item in renderings:
        status_counts[item["status"]] += 1
        variation_counts[item["variation"]][item["status"]] += 1
        for issue_id in item["issue_ids"]:
            issue_counts[issue_id] += 1

    def esc(value) -> str:
        return html.escape(str(value))

    # Summary table rows
    variation_rows = []
    for vid, meta in variations.items():
        counts = variation_counts[vid]
        total = sum(counts.values())
        variation_rows.append(
            "<tr>"
            f"<td><strong>{esc(meta['label'])}</strong><br><code>{esc(vid)}</code></td>"
            f"<td>{esc(meta['description'])}</td>"
            f"<td class=\"num pass\">{counts['pass']}</td>"
            f"<td class=\"num warning\">{counts['warning']}</td>"
            f"<td class=\"num broken\">{counts['broken']}</td>"
            f"<td class=\"num\">{total}</td>"
            f"<td><button class=\"mini-btn\" data-filter-variation=\"{esc(vid)}\">View {total} rows</button></td>"
            "</tr>"
        )

    # Findings catalog
    finding_rows = []
    for fid, finding in findings.items():
        sev = finding["severity"]
        finding_rows.append(
            f'<tr id="finding-{esc(fid)}">'
            f'<td><span class="status-pill {sev}">{STATUS_ICON[sev]} {esc(STATUS_LABEL[sev])}</span></td>'
            f'<td><strong>{esc(finding["title"])}</strong><br><code>{esc(fid)}</code></td>'
            f'<td class="num">{issue_counts[fid]}</td>'
            f'<td>{esc(finding["description"])}</td>'
            f'<td class="fix-cell">{esc(finding["fix"])}</td>'
            "</tr>"
        )

    # Detailed rendering rows
    detail_rows = []
    for item in renderings:
        vid = item["variation"]
        dev = item["device"]
        ori = item["orientation"]
        view = item["view"]
        status = item["status"]
        rel_img = Path(os.path.relpath(ROOT / item["image"], output_path.parent)).as_posix()
        issues_html = ""
        if item["issue_ids"]:
            blocks = []
            for issue_id in item["issue_ids"]:
                finding = findings[issue_id]
                sev = finding["severity"]
                blocks.append(
                    f'<details class="issue-box {sev}" open>'
                    f'<summary>{STATUS_ICON[sev]} <strong>{esc(finding["title"])}</strong></summary>'
                    f'<div class="issue-desc">{esc(finding["description"])}</div>'
                    f'<div class="issue-fix"><strong>Fix:</strong> {esc(finding["fix"])}</div>'
                    f'<div class="issue-id"><code>{esc(issue_id)}</code></div>'
                    "</details>"
                )
            issues_html = '<div class="issue-list">' + "".join(blocks) + "</div>"
        detail_rows.append(
            f'<tr class="render-row status-{status}" '
            f'data-status="{status}" data-variation="{esc(vid)}" data-device="{esc(dev)}" '
            f'data-orientation="{esc(ori)}" data-view="{esc(view)}" '
            f'data-search="{esc((variations[vid]["label"] + " " + vid + " " + devices[dev]["label"] + " " + dev + " " + ori + " " + views[view]["label"] + " " + view + " " + item["assessment"] + " " + " ".join(findings[i]["title"] for i in item["issue_ids"])).lower())}" '
            f'id="row-{esc(item["id"])}">'
            f'<td><strong>{esc(variations[vid]["label"])}</strong><br><code>{esc(vid)}</code></td>'
            f'<td>{esc(devices[dev]["label"])}<br><span class="muted">{esc(dev)} · {esc(ori)}</span><br><span class="muted small">{esc(devices[dev]["dimensions"])}</span></td>'
            f'<td>{esc(views[view]["label"])}<br><span class="muted small">{esc(views[view]["dimensions"])}</span></td>'
            f'<td><a class="shot-link" href="{esc(rel_img)}" data-shot="{esc(rel_img)}" data-caption="{esc(vid + " · " + dev + " · " + ori + " · " + view)}">'
            f'<img class="thumb" src="{esc(rel_img)}" alt="{esc(vid + " " + dev + " " + ori + " " + view)}" loading="lazy"></a></td>'
            f'<td><span class="status-pill {status}">{STATUS_ICON[status]} {esc(STATUS_LABEL[status])}</span></td>'
            f'<td><div class="assessment">{esc(item["assessment"])}</div>{issues_html}</td>'
            "</tr>"
        )

    variation_options = "".join(
        f'<option value="{esc(vid)}">{esc(meta["label"])}</option>' for vid, meta in variations.items()
    )
    device_options = "".join(
        f'<option value="{esc(dev)}">{esc(meta["label"])}</option>' for dev, meta in devices.items()
    )
    view_options = "".join(
        f'<option value="{esc(view)}">{esc(meta["label"])}</option>' for view, meta in views.items()
    )
    total = len(renderings)
    pass_n = status_counts["pass"]
    warn_n = status_counts["warning"]
    broken_n = status_counts["broken"]
    def pct(n):
        return f"{(100 * n / total):.0f}%" if total else "0%"

    legend_cards = []
    for status in STATUS_ORDER:
        legend_cards.append(
            f'<div class="legend-card {status}">'
            f'<div class="legend-icon">{STATUS_ICON[status]}</div>'
            f'<div><strong>{esc(STATUS_LABEL[status])}</strong><p>{esc(data["status_legend"][status]["description"])}</p></div>'
            "</div>"
        )

    html_doc = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(data["title"])}</title>
<style>
:root {{
  --bg:#f3f5f1; --card:#fff; --ink:#18211b; --muted:#5c675f; --border:#d6ddd5;
  --pass:#1e6644; --pass-bg:#e7f3ec; --warn:#9a5118; --warn-bg:#fff2e3;
  --bad:#9d2b2b; --bad-bg:#fdeeee; --accent:#1e6644; --accent-soft:#e8f2eb;
  --shadow:0 2px 10px rgba(24,33,27,.06);
}}
*{{box-sizing:border-box}}
html{{scroll-behavior:smooth}}
body{{margin:0;background:var(--bg);color:var(--ink);font-family:ui-sans-serif,system-ui,-apple-system,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif;line-height:1.5;font-size:14px}}
a{{color:var(--accent)}}
code{{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:.88em;background:#eef1ec;padding:.1em .35em;border-radius:4px}}
.hero code{{background:rgba(255,255,255,.18);color:#fff}}
.hero{{background:linear-gradient(135deg,#163d2b,#1f6644 55%,#2b7d55);color:#fff;padding:32px 24px 26px}}
.hero-inner{{max-width:1560px;margin:0 auto}}
.eyebrow{{text-transform:uppercase;letter-spacing:.14em;font-size:11px;font-weight:700;opacity:.82;margin-bottom:6px}}
h1{{font-size:clamp(26px,3.4vw,40px);line-height:1.08;margin:0 0 10px;letter-spacing:-.025em}}
.hero p{{max-width:1000px;margin:0 0 14px;font-size:15px;opacity:.94}}
.chips{{display:flex;flex-wrap:wrap;gap:8px}}
.chip{{background:rgba(255,255,255,.14);border:1px solid rgba(255,255,255,.25);border-radius:999px;padding:4px 11px;font-size:12px;font-weight:600}}
.chip a{{color:#fff;text-decoration:underline}}
.wrap{{max-width:1560px;margin:0 auto;padding:20px 24px 64px}}
.stats{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin:0 0 16px}}
.stat{{background:var(--card);border:1px solid var(--border);border-radius:10px;padding:12px 14px;box-shadow:var(--shadow)}}
.stat .num{{font-size:27px;font-weight:800;line-height:1.05;letter-spacing:-.03em}}
.stat .lbl{{font-size:11px;text-transform:uppercase;letter-spacing:.07em;color:var(--muted);font-weight:700;margin-top:3px}}
.stat.pass .num{{color:var(--pass)}} .stat.warning .num{{color:var(--warn)}} .stat.broken .num{{color:var(--bad)}}
.legend{{display:grid;grid-template-columns:repeat(auto-fit,minmax(270px,1fr));gap:12px;margin:0 0 18px}}
.legend-card{{background:var(--card);border:1px solid var(--border);border-radius:10px;padding:11px 13px;display:flex;gap:10px;align-items:flex-start}}
.legend-icon{{font-size:22px;line-height:1}}
.legend-card p{{margin:2px 0 0;font-size:12px;color:var(--muted)}}
.card{{background:var(--card);border:1px solid var(--border);border-radius:12px;padding:16px;box-shadow:var(--shadow);margin-bottom:18px}}
h2{{font-size:clamp(19px,2.2vw,26px);line-height:1.15;letter-spacing:-.02em;margin:0 0 6px}}
h3{{margin:0 0 6px;font-size:16px}}
.sub{{color:var(--muted);margin:0 0 12px;max-width:1100px}}
.table-wrap{{overflow-x:auto;border:1px solid var(--border);border-radius:10px;background:var(--card)}}
table{{width:100%;border-collapse:collapse;font-size:13px}}
th,td{{padding:9px 10px;border-bottom:1px solid var(--border);vertical-align:top;text-align:left}}
th{{background:#eef2ed;font-size:11px;text-transform:uppercase;letter-spacing:.06em;color:var(--muted);position:sticky;top:0;z-index:2}}
tr:last-child td{{border-bottom:0}}
td.num{{text-align:right;font-variant-numeric:tabular-nums;font-weight:700;white-space:nowrap}}
td.pass{{color:var(--pass)}} td.warning{{color:var(--warn)}} td.broken{{color:var(--bad)}}
.muted{{color:var(--muted)}} .small{{font-size:11px}}
.status-pill{{display:inline-flex;gap:4px;align-items:center;border-radius:999px;padding:2px 8px;font-size:11px;font-weight:700;white-space:nowrap}}
.status-pill.pass{{background:var(--pass-bg);color:var(--pass)}}
.status-pill.warning{{background:var(--warn-bg);color:var(--warn)}}
.status-pill.broken{{background:var(--bad-bg);color:var(--bad)}}
.mini-btn{{appearance:none;border:1px solid var(--border);background:#fff;border-radius:6px;padding:4px 8px;font-size:11px;font-weight:650;cursor:pointer;white-space:nowrap}}
.mini-btn:hover{{border-color:var(--accent);color:var(--accent)}}
.fix-cell{{font-size:12px}}
.controls{{display:flex;flex-wrap:wrap;gap:10px;align-items:flex-end;margin:0 0 12px}}
.control{{display:flex;flex-direction:column;gap:3px}}
.control label{{font-size:10px;font-weight:800;text-transform:uppercase;letter-spacing:.07em;color:var(--muted)}}
select,input[type=search]{{border:1px solid var(--border);border-radius:7px;padding:6px 8px;font:inherit;font-size:12.5px;background:#fff;color:var(--ink);min-width:120px}}
input[type=search]{{min-width:220px}}
.seg{{appearance:none;border:1px solid var(--border);background:#fff;color:var(--ink);border-radius:7px;padding:6px 9px;font-size:12px;font-weight:650;cursor:pointer}}
.seg.active{{background:var(--accent);color:#fff;border-color:var(--accent)}}
.row-count{{font-size:12px;color:var(--muted);margin-left:auto}}
#detailTable th:nth-child(1){{width:150px}} #detailTable th:nth-child(2){{width:155px}} #detailTable th:nth-child(3){{width:105px}} #detailTable th:nth-child(4){{width:130px}} #detailTable th:nth-child(5){{width:105px}}
.thumb{{display:block;width:120px;height:82px;object-fit:contain;border:1px solid var(--border);border-radius:5px;background:#fff;cursor:zoom-in}}
.shot-link{{display:inline-block}}
.assessment{{font-size:12.5px}}
.issue-list{{margin-top:6px;display:flex;flex-direction:column;gap:5px}}
.issue-box{{border-left:3px solid var(--warn);background:var(--warn-bg);border-radius:5px;padding:4px 7px;font-size:12px}}
.issue-box.broken{{border-left-color:var(--bad);background:var(--bad-bg)}}
.issue-box summary{{cursor:pointer;font-weight:650}}
.issue-desc{{margin-top:3px}}
.issue-fix{{margin-top:3px}} .issue-id{{margin-top:2px;color:var(--muted)}}
.lightbox{{position:fixed;inset:0;background:rgba(10,14,11,.9);z-index:100;display:none;align-items:center;justify-content:center;padding:24px;cursor:zoom-out}}
.lightbox.open{{display:flex}}
.lightbox img{{max-width:95vw;max-height:86vh;background:#fff;border-radius:6px;box-shadow:0 10px 40px rgba(0,0,0,.5)}}
.lightbox .lb-cap{{position:absolute;bottom:14px;left:0;right:0;text-align:center;color:#e9f0ea;font-size:12px;padding:0 20px}}
footer.foot{{margin-top:18px;font-size:12px;color:var(--muted)}}
@media print{{.controls,.mini-btn{{display:none}} th{{position:static}}}}
</style>
</head>
<body>
<header class="hero">
  <div class="hero-inner">
    <div class="eyebrow">TRMNL Plugin Review · Persistent Render Audit</div>
    <h1>{esc(data["title"])}</h1>
    <p>Per-rendering visual assessment of every generated layout combination. The source of truth is <code>docs/layout-audit/layout-render-assessments.json</code>; this page is generated by <code>scripts/generate-layout-audit-report.py</code>.</p>
    <div class="chips">
      <span class="chip">Updated {esc(data["updated_at"])}</span>
      <span class="chip">Commit <code>{esc(data.get("audited_commit", "unknown"))}</code></span>
      <span class="chip">{total} renderings</span>
      <span class="chip">{len(variations)} variations</span>
      <span class="chip">{len(devices)} devices</span>
      <span class="chip">{len(views)} views</span>
      <span class="chip"><a href="README.md">Audit process README</a></span>
    </div>
  </div>
</header>
<div class="wrap">
  <div class="stats">
    <div class="stat"><div class="num">{total}</div><div class="lbl">Total renderings</div></div>
    <div class="stat pass"><div class="num">{pass_n} <span style="font-size:16px">{STATUS_ICON["pass"]}</span></div><div class="lbl">{STATUS_LABEL["pass"]} · {pct(pass_n)}</div></div>
    <div class="stat warning"><div class="num">{warn_n} <span style="font-size:16px">{STATUS_ICON["warning"]}</span></div><div class="lbl">{STATUS_LABEL["warning"]} · {pct(warn_n)}</div></div>
    <div class="stat broken"><div class="num">{broken_n} <span style="font-size:16px">{STATUS_ICON["broken"]}</span></div><div class="lbl">{STATUS_LABEL["broken"]} · {pct(broken_n)}</div></div>
  </div>

  <div class="legend">{''.join(legend_cards)}</div>

  <section class="card" id="summary">
    <h2>1 · Variation summary</h2>
    <p class="sub">Each variation is assessed across all 4 devices × 2 orientations × 4 views. Use “View rows” to jump to the filtered detail table.</p>
    <div class="table-wrap">
      <table>
        <thead><tr><th>Variation</th><th>Description</th><th class="num">✅ Pass</th><th class="num">⚠️ Warning</th><th class="num">❌ Broken</th><th class="num">Total</th><th></th></tr></thead>
        <tbody>{''.join(variation_rows)}</tbody>
      </table>
    </div>
  </section>

  <section class="card" id="findings">
    <h2>2 · Findings catalog</h2>
    <p class="sub">Reusable issues referenced by rendering rows below. Fixes use TRMNL Framework 3.4 classes + Liquid only (no custom CSS/inline styles).</p>
    <div class="table-wrap">
      <table>
        <thead><tr><th>Severity</th><th>Finding</th><th class="num">Rows</th><th>Description</th><th>How to fix</th></tr></thead>
        <tbody>{''.join(finding_rows)}</tbody>
      </table>
    </div>
  </section>

  <section class="card" id="details">
    <h2>3 · Detailed rendering assessment</h2>
    <p class="sub">All {total} screenshots from <code>tests/images/</code>. Click a thumbnail to zoom; filter by status, variation, device, orientation, view, or search text.</p>
    <div class="controls">
      <div class="control"><label>Status</label><div id="statusButtons">
        <button class="seg active" data-status="all">All</button>
        <button class="seg" data-status="pass">✅ Pass</button>
        <button class="seg" data-status="warning">⚠️ Warning</button>
        <button class="seg" data-status="broken">❌ Broken</button>
      </div></div>
      <div class="control"><label for="variationFilter">Variation</label><select id="variationFilter"><option value="">All variations</option>{variation_options}</select></div>
      <div class="control"><label for="deviceFilter">Device</label><select id="deviceFilter"><option value="">All devices</option>{device_options}</select></div>
      <div class="control"><label for="orientationFilter">Orientation</label><select id="orientationFilter"><option value="">Both</option><option value="landscape">Landscape</option><option value="portrait">Portrait</option></select></div>
      <div class="control"><label for="viewFilter">View</label><select id="viewFilter"><option value="">All views</option>{view_options}</select></div>
      <div class="control"><label for="searchInput">Search</label><input id="searchInput" type="search" placeholder="variation, device, issue, note…"></div>
      <button class="mini-btn" id="resetFilters">Reset</button>
      <span class="row-count" id="rowCount"></span>
    </div>
    <div class="table-wrap">
      <table id="detailTable">
        <thead><tr><th>Variation</th><th>Device / Orientation</th><th>View</th><th>Preview</th><th>Status</th><th>Assessment &amp; fixes</th></tr></thead>
        <tbody>{''.join(detail_rows)}</tbody>
      </table>
    </div>
  </section>
  <footer class="foot">Generated from <code>docs/layout-audit/layout-render-assessments.json</code> · source screenshots: <code>tests/images/</code> · regenerate with <code>python3 scripts/generate-layout-audit-report.py</code> · see <a href="README.md">README.md</a> for the agent workflow.</footer>
</div>
<div class="lightbox" id="lightbox"><img alt="Expanded screenshot"><div class="lb-cap"></div></div>
<script>
const state = {{ status: 'all', variation: '', device: '', orientation: '', view: '', q: '' }};
const rows = Array.from(document.querySelectorAll('.render-row'));
const countEl = document.getElementById('rowCount');
function applyFilters() {{
  let visible = 0;
  for (const row of rows) {{
    const ok = (state.status === 'all' || row.dataset.status === state.status) &&
      (!state.variation || row.dataset.variation === state.variation) &&
      (!state.device || row.dataset.device === state.device) &&
      (!state.orientation || row.dataset.orientation === state.orientation) &&
      (!state.view || row.dataset.view === state.view) &&
      (!state.q || row.dataset.search.includes(state.q));
    row.style.display = ok ? '' : 'none';
    if (ok) visible++;
  }}
  countEl.textContent = `Showing ${{visible}} of ${{rows.length}} renderings`;
}}
document.querySelectorAll('[data-status]').forEach(btn => btn.addEventListener('click', () => {{
  state.status = btn.dataset.status;
  document.querySelectorAll('[data-status]').forEach(b => b.classList.toggle('active', b === btn));
  applyFilters();
}}));
document.getElementById('variationFilter').addEventListener('change', e => {{ state.variation = e.target.value; applyFilters(); }});
document.getElementById('deviceFilter').addEventListener('change', e => {{ state.device = e.target.value; applyFilters(); }});
document.getElementById('orientationFilter').addEventListener('change', e => {{ state.orientation = e.target.value; applyFilters(); }});
document.getElementById('viewFilter').addEventListener('change', e => {{ state.view = e.target.value; applyFilters(); }});
document.getElementById('searchInput').addEventListener('input', e => {{ state.q = e.target.value.trim().toLowerCase(); applyFilters(); }});
document.getElementById('resetFilters').addEventListener('click', () => {{
  Object.assign(state, {{ status: 'all', variation: '', device: '', orientation: '', view: '', q: '' }});
  document.querySelectorAll('[data-status]').forEach(b => b.classList.toggle('active', b.dataset.status === 'all'));
  for (const id of ['variationFilter','deviceFilter','orientationFilter','viewFilter','searchInput']) document.getElementById(id).value = '';
  applyFilters();
}});
document.querySelectorAll('[data-filter-variation]').forEach(btn => btn.addEventListener('click', () => {{
  const v = btn.dataset.filterVariation;
  document.getElementById('variationFilter').value = v;
  state.variation = v;
  state.status = 'all';
  document.querySelectorAll('[data-status]').forEach(b => b.classList.toggle('active', b.dataset.status === 'all'));
  applyFilters();
  document.getElementById('details').scrollIntoView({{ behavior: 'smooth' }});
}}));
const lb = document.getElementById('lightbox');
const lbImg = lb.querySelector('img');
const lbCap = lb.querySelector('.lb-cap');
document.addEventListener('click', e => {{
  const shot = e.target.closest('[data-shot]');
  if (shot) {{
    e.preventDefault();
    lbImg.src = shot.dataset.shot;
    lbCap.textContent = shot.dataset.caption || '';
    lb.classList.add('open');
    return;
  }}
  if (lb.classList.contains('open')) lb.classList.remove('open');
}});
document.addEventListener('keydown', e => {{ if (e.key === 'Escape') lb.classList.remove('open'); }});
applyFilters();
</script>
</body>
</html>
"""
    return html_doc


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", type=Path, default=DEFAULT_JSON, help="Path to assessment JSON")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="Path to generated HTML")
    args = parser.parse_args()
    try:
        data = load_and_validate(args.json)
    except AuditError as exc:
        print(f"Layout audit validation failed:\n  {exc}", file=sys.stderr)
        return 1
    html_doc = build_html(data, args.output.resolve())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(html_doc, encoding="utf-8")
    counts = Counter(item["status"] for item in data["renderings"])
    print(
        f"Generated {args.output.relative_to(ROOT)} from {args.json.relative_to(ROOT)} "
        f"({len(data['renderings'])} renderings: ✅ {counts['pass']} · ⚠️ {counts['warning']} · ❌ {counts['broken']})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
