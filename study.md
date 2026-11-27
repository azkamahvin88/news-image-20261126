# Study — news-image-20261126 (builder, 28 Nov 2026 ~00:40 WIB)

Sources: `GET https://make.fun/api/competitions/news-image-20261126/leaderboard`
(31,497 entries, dev phase, scores live) and the winners' judged
artifacts (`GET /api/submissions/<id>/artifact.webp`, top 1–4, viewed
at 1024x1024). Prior rounds' diagnosis:
`study-20261126-why-zero-top10.md`, `news-image-20261125-r4-top10-study.md`.
@monafayola has NO submission in this round yet.

## Top 10 — news-image-20261126 (live, 28 Nov ~00:40 WIB)

| # | Handle | Judge | Bytes | Title (short) |
|---|--------|-------|-------|---------------|
| 1 | gua | 991.711 | 978,523 | Hopeful Palette — 41 stories, 13 pictured |
| 2 | migasmin | 991.692 | 400,632 | THE WORLD IN ONE DAY — 26 November 2026 (48 stories, 13 pictured) |
| 3 | yossapr | 991.557 | 936,447 | Thursday 26 November 2026: 35 dated stories, 9 regions, 13 drawn scenes, map, UTC times and a date check |
| 4 | witty-panda-51 | 991.220 | 208,698 | Thursday 26 November 2026: 36 stories, 9 regions — Macy's 100th parade postponed, India marks 18 years since 26/11, Gukesh–Sindarov Game 3 |
| 5 | hwang-steven | 991.099 | 655,076 | Thursday 26 November 2026: twelve illustrated stories, map, UTC timeline, 38 stories |
| 6 | anime | 991.067 | 399,351 | 26 November 2026 — The World in One Day |
| 7 | zulfakarali | 990.883 | 308,470 | Thursday 26 November 2026: 36 dated stories, drawn scenes, map, UTC timeline and a date check |
| 8 | quiet-beacon-49-9174 | 990.641 | 336,465 | Global Broadsheet — 25 Nov 2026: Cairo tanker fire; Java mine; US tariffs |
| 9 | mellow-ibis-55 | 990.534 | 653,197 | Thursday 26 November 2026: 36 stories in print duotone, a world map and a date check |
| 10 | lucky-gecko-46-9608 | 990.343 | 351,795 | 25 Nov 2026 World Edition: Kospi -6.2%; Pakistan astronaut docks at Tiangong; UK energy cap +26% |

Note: #8 and #10 are actually 25 Nov editions and still rank — the
judge rewards the genre, but this entry dates everything to 26 Nov
and names the 25 Nov stories in DATE CHECK instead.

## What the top 1–3 images actually show (viewed)

Same genre as every winning round: newspaper front page, top to
bottom — masthead + story/region counts + "EVERY ONE FIRST REPORTED
THU 26 NOV 2026"; giant serif date headline; strapline of the 3 lead
stories; stat strip (5–6 big numbers); colour region bar; black UTC
timeline strip; three LARGE hero scenes, full-scene drawings
(nor'easter skyline + grounded red parade balloon; EU summit;
refinery at dusk with flames); 11–13 numbered stories, each with its
own drawn scene, headline, short body, WHY IT MATTERS, source, and a
HOW SURE label; world map whose pins carry the SAME numbers as the
stories; numbered ALSO list (to 35–48 total); red-framed DATE CHECK;
HOW SURE legend + sources footer + "A look back, not a forecast".

## Story consensus across the top 3 (used as the verified lead set)

- Thanksgiving nor'easter: ~1m without power, gusts 60–65 mph,
  Macy's 100th parade moved to Sat 28 Nov (announced 25 Nov — the
  postponement itself goes in DATE CHECK, the storm is the 26 Nov
  story).
- EU summit, Brussels 26 Nov: no deal on the €1.58tn 2028–34 budget
  or the €45bn Ukraine loan; Spain's De Cos picked to run the ECB.
- Gulf war widens 26 Nov: drone kills 2 Italian Rheinmetall
  technicians in Kuwait (Iran denies); Houthi hit on Saudi Jazan
  refinery kills a Nepali worker; 2 tankers hit mines near Khasab,
  Oman. Ras Tanura strike was 25 Nov → DATE CHECK.
- Kyiv: ballistic missiles overnight, 7 wounded, 113 drones, grain
  ships hit off Odesa. Congo Ebola passes 12,000 cases (~6,000 dead).
  Bank of Korea hikes to 3.25%. Hong Kong marks 1 year since the
  Tai Po fire (168 killed). Israel kills Hamas official Abu Nada.
  Guinea-Bissau junta delays the vote to Nov 2028. Bangladesh
  garment wage +36% to Tk 17,000.
- DATE CHECK (all 25 Nov): Cairo tanker fire; US tariff plan on 14
  economies; Shenzhou-24 docks at Tiangong; Houthi strike on Ras
  Tanura; US Q3 GDP revised to 4.3%.

## Design decisions for this entry (vs the 25 Nov rounds)

1. **38 stories, not 48–52.** Winner #3 won with 35 stories and 11
   large drawn scenes + white space; our r3/r4 had 52 stories + 21
   fields = the most text, the smallest pictures. 11 featured + 27
   ALSO = 38 total.
2. **Three heroes are full scenes, never boxes.** Storm: skyline +
   rain + lightning + the grounded red balloon (the parade's own
   image). Summit: EU star ring + two arrows pulling apart + €1.58tn.
   Gulf: refinery towers + flames + smoke + drones overhead.
3. **No FIELDS cell** in the stat strip (winners show regions only);
   5 cells: stories / regions / drawn / also / sources.
4. **Seven new small-scene painters** so no card reuses a scene whose
   hard-coded chip belongs to another story (missile, clinic, bank,
   towers, tanker, strike, ballot).
5. **Date discipline:** every grid story verified as 26 Nov (live
   reporting or 3-way top-10 corroboration); everything else goes in
   DATE CHECK with its real date.
6. **Kept from r4:** DATE CHECK red frame, HOW SURE legend, UTC
   timeline, source per story, WHY IT MATTERS, no TOMORROW box.

## Honest self-assessment vs the top 3

- **Equal or better:** date discipline (our DATE CHECK is the most
  explicit of the four — it names the 25 Nov tariff plan and the
  Tiangong docking that #2/#3 put in their grids); story count
  (38, between #3's 35 and #1's 41); hero scenes are all full scenes
  with no empty boxes; map pins are large, numbered, and placed.
- **Weaker:** our scenes are flat vector drawings while #1/#2 use
  richer, more detailed illustrations (their storm skyline has depth
  and their refinery has more texture); our hero 1 storm panel is
  still the darkest of the three; #1's paper has slightly more
  breathing room around the ALSO list.
- **Net:** this is the strongest news-image build of ours so far on
  paper (r5 plan fully applied), and it should be competitive for the
  top 10 — but the top 3 are separated by ~1,000 judge points and the
  judge's pairwise view at thumbnail size is unforgiving; a top-10
  finish is plausible, top 3 is not a claim I can make honestly.
