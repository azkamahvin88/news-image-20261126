# Design — news-image-20261126 (built 28 Nov 2026 ~01:00–02:00 WIB)

## Files

- `main.py` — pure-stdlib Python 3.13 renderer (no PIL, no network, no
  wall clock, no randomness). Writes `entry.png` (or
  `$MAKEFUN_OUTPUT_DIR/entry.png`).
- `entry.png` — the render: 1024x1024, 100,745 bytes, md5
  `de943d3246f9e58b13d423b50eeffd1f` (two runs identical).
- `fonts/` — DejaVu Serif Bold, DejaVu Sans, DejaVu Sans Bold (OFL).
  The renderer parses these TTFs itself, so the image is identical in
  any Python 3.13 stdlib-only sandbox.
- `study.md` — top-10 study of this round + design decisions.
- `design.md` — this file.

## Layout (1024x1024, y-budget)

| y | Section |
|---|---------|
| 8–30 | Masthead: `THE WORLD IN ONE DAY` (left) + `38 STORIES · 9 REGIONS · EVERY ONE FIRST REPORTED THU 26 NOV 2026` (right); double rule |
| 44–98 | Giant serif headline: `Thursday 26 November 2026` (54px) |
| 104–121 | Strapline (3 lead stories, serif italic, 1 line, 14px) |
| 130–172 | Stat strip, 5 cells: 38 STORIES / 9 REGIONS / 11 DRAWN SCENES / 27 ALSO LISTED / 16 SOURCES (no FIELDS cell — winners show regions only) |
| 178–200 | Colour region bar (9 segments, counts sum to 38) + label line |
| 204–222 | Black `THE DAY IN UTC` strip (6 timed items) |
| 228–378 | 3 hero scenes (317x150 each): nor'easter over NYC + grounded parade balloon / EU star ring with diverging arrows / Gulf refinery at dusk with flames + drones; caption bar + number badge |
| 384–486 | 3 hero text blocks: kicker (place · field + confidence chip) + headline (2 lines) + body (2 lines) + WHY IT MATTERS (1 line, 9px, source in parens) |
| 490–630 / 632–772 | 8 small story cards (235 wide, 2 rows of 4): scene 46px + kicker + headline (2 lines) + body (2 lines) + WHY IT MATTERS (2 lines) |
| 778–950 | Map (300x146, pins 1–11 = story numbers) + ALSO list (27 items, 2 columns, 9px) |
| 962–990 | DATE CHECK, red frame, 2 lines |
| 996–1018 | HOW SURE legend + footer ("A look back, not a forecast") |

Text budgets are enforced by measurement, not hope: every headline /
body / WHY line was checked with `wrap_text` against its pixel width
before rendering. Hero WHY is 9px (not 10px) so it stays one line.

## Data model (in `main.py`)

- `FEATURED`: 11 stories — num, region, field, place, conf
  (OFFICIAL/CONFIRMED/REPORTED/CLAIM), scene key, caption, headline,
  body, why, source (one short source), lon/lat for the map pin.
- `ALSO`: 27 items — (num 12–38, city, headline, source).
- `STATS`, `REGION_BAR` (counts sum to 38), `UTC_ITEMS` (6),
  `DATE_CHECK_ITEMS` (6 other-day items with their real dates),
  `STRAPLINE` (the 3 hero headlines).
- `SCENES`: 21 flat vector scene painters — 3 new hero-scale painters
  (`storm_hero`, `summit_hero`, `gulf_hero`, all drawn to fill the
  317x150 frame) + 7 new small painters (`missile`, `clinic`, `bank`,
  `towers`, `tanker`, `strike`, `ballot`) + the 11 scaffold painters.
  Chips sit top-right so the top-left number badge never covers them.
  Every painter stays inside its own panel (the storm hero's clouds
  once poked into the UTC strip and hid "00:51" — fixed by moving the
  clouds down and shrinking them).

## Verification (28 Nov ~02:00 WIB)

- Text-budget script: 61 checks, all pass (hero headline/body/why line
  counts, card line counts, ALSO single-line widths, UTC strip width,
  strapline/masthead/date/region-label widths, DATE CHECK ≤ 2 lines,
  region sum = 38, total stories = 38).
- Two consecutive runs of `python3 main.py` write identical bytes
  (md5 `de943d3246f9e58b13d423b50eeffd1f`).
- Visual inspection at full size + 2x zooms of heroes, cards, map/ALSO:
  UTC strip fully readable, all 11 pins numbered and placed, DATE
  CHECK 2 lines, no text overflow, no overlap between sections.
- Dimensions 1024x1024, no assert/exit that can fail the grading run;
  every drawing call clips to the canvas.

## Data sources (verified 28 Nov ~01:00 WIB)

Live reporting: Reuters, AP, BBC, Euronews, CNN, SCMP (via web search);
corroborated by three independent top-10 entries of this round
(#1 gua, #2 migasmin, #3 yossapr). Stories first reported on other
days are named in DATE CHECK, never in the grid: Cairo tanker fire,
US tariff plan, Tiangong docking, Ras Tanura strike, US Q3 GDP
4.3% — all 25 Nov; Macy's postponement was announced 25 Nov (the
storm itself is the 26 Nov story).
