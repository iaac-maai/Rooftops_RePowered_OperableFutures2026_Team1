# Research tab fixes, 12 Dec 2026: log

Branch `research-tab-12dec`, from `origin/main` 0a10d30d. One commit per task (tasks 1 to 19; task 18 has two commits).
No pipeline step was rerun. `site_data.json` was changed only through `Pipeline/step09_publish_report/cep9_real_blocks.py`
(`refresh_site`, which reads `Pipeline/examples/cep9_site_text.json`) and, for task 7 and 8, the files that write those fields
(`step01_select_host/cases.py`, `known_gaps.json`), so a rerun keeps the changes.

## Tasks

| # | What changed | Not done / notes |
|---|---|---|
| 1 | `index.html`: top-right "Project research ↗" link removed; the 7 evidence links now say "in the Research tab" and open the Research tab, scrolled to their section (`owner.js` `openResearchAt`, which sets the iframe `src` or posts `{researchAnchor}`; deep link `?tab=research&at=<anchor>`). `ai-models.html` now redirects to the Research tab. In embed mode the research top bar and "Owner view ↗" stay hidden. | No page says "research view". |
| 2 | Menu and eyebrows use 0 to 7. | |
| 3 | `data-rail` on `#synthetic-replay` (4), `#money` and `#roi` (5); the scroll-spy highlights the parent item. Eyebrows "4 - Sharing options · …", "5 - Investment · …". | `#battery` was removed in task 16. |
| 4 | Pipeline graphic at the top of Overview: 9 boxes with the real folder names `step01_select_host` … `step09_publish_report`, stacking on phones. | Only step 05 has an "AI" tag (with a caveat: trained models tested, GoiEner type average in use). Step 07 is an optimiser, not a trained model, so it is not tagged; see CHECK box 2. Box 4 is "Energy to spare" (`step04_read_host_demand`) and box 5 "Building demand" (`step05_forecast_demand`), following the folders, not the prompt's order. |
| 5 | Box 5a and 5b rewritten, chip LIMITATION; box 5c and `roof.below_note` removed. The boxes now live in `cep9_site_text.json` `warnings` (written by `cep9_real_blocks.py`; `update_roi.py` skips that key). | The page no longer says "85 panels" or "77,404". "108/85" is left only in the kept source row "CEP9 plant size since 8 Dec 2026" ("Replaces the 85-panel south run x 108/85"). "77,405" is left in "Which neighbours should share?" (CHECK box 1). |
| 6 | Choose a building: cards for all 14 buildings in `buildings.json`, worked examples first ("Worked example" / "Screening only"); the search filters by name or address; property card from `site_data.json` (CEP9, A160) or `<id>_owner.json` / `<id>_case.json`, with "—" and "not analysed for this building" for missing fields. | P180 is called "Pallars 180 (P180)", as in `buildings.json` (CHECK box 16). |
| 7 | Map: CEP9 and A160 only (`cases.py` `SITE_MAP_CASES`); project names; host `#bd1e32` and member colours as in `owner.js`. | A160 guests not on the A160 Sharing tab ranking are drawn grey `#c9b8a8` (CHECK box 10). |
| 8 | Data gaps: "Still open" (2) and a closed "Resolved" drop-down (4); "Plots with several buildings" removed (`known_gaps.json` and `site_data.json` `step01.gaps`). | |
| 9 | Roof potential: "Panel orientation" switch (East-West / South) with the South layouts from `cep9_owner.json`; the South sentence; layout names from `option-labels.js`. Neat blocks read 138 panels in 5 blocks from the data. | The South layouts face 128.6° (from `cep9_owner.json`), labelled "South" as on the Roof potential tab. |
| 10 | "What changed in the layout rules" removed; "Layout rules we use": 16 rules, each with file and constant. | All values matched the code. The "Neat blocks" text in `options.py` `OPTIONS[1]` (6 m², 75%) differs from `NEAT_RULES` (31 m²); the table uses `NEAT_RULES`, the code that runs (CHECK box 8). |
| 11 | "Solar production vs. building demand" now uses `HourlyCharts.drawDay` (exported from `hourly-charts.js`) with `data/hourly/cep9.json`, the three owner-tab days, and the note. | |
| 12 | Members' day chart on the three owner-tab days (the members' hourly data has them), each member in its own colour, host dashed on top, overlap note, solar fill `#d5a532`, new title. | |
| 13 | "Which neighbours should share? Institut Quatre Cantons (CEP9)": Sharing tab figures and words, colours, route names, top 5 groups named by partners, "What each building adds" table in a drop-down. | The data is still the old 85-panel run (CHECK box 1); updating it needs a step 07 + step 09 rerun. |
| 14 | "Within reach" is a Leaflet map (ICGC base) with the real outlines, labels, the 100 m ring, legend and both notes. | |
| 15 | A160 card moved under 4, renamed, long text in drop-downs. | |
| 16 | Battery section, both battery charts, option C and battery sentences removed from this page. | The owner Investment tab still shows option C (CHECK box 12). |
| 17 | Sources: 12 key sources on top, 8 topic drop-downs with counts, name as link, organisation and date, one sentence and "More about this source"; 10 rows left out in the renderer (`app.js` `DROP_SOURCES`). SOURCES.md is unchanged. | The `daily_demand_gradient_boosted` row is kept, because the page and the "Hotel demand" row cite it (CHECK box 13). ICGC LiDAR has no URL in SOURCES.md, so it is shown without a link (CHECK box 14). |
| 18 | Every chart names its project; "Five public roofs" card uses `buildings.json` names and owner-tab option, demand and route names; sharing-terms table names the host and members; the page's solar colour changed from `#d6a649` to `#d5a532`. | See the table below. |
| 19 | 16 CHECK boxes (see "To review"), in `cep9_site_text.json` `warnings` and `site_data.json`, each with `review: true`, `date: "12 Dec 2026"` and a `where` field (shown in a "Where each value comes from" drop-down). | To keep the Overview readable, the 16 boxes sit together in one drop-down, "16 CHECK boxes for the team to review", under the two LIMITATION boxes. |

## Task 18: charts and maps on research.html

| Chart / map | Project shown | Colours OK | Names OK | Data file |
|---|---|---|---|---|
| Overview stats | Institut Quatre Cantons (CEP9) | n/a | yes | `site_data.json` facts |
| Where the buildings are (map) | CEP9 or A160 (buttons) | yes: host `#bd1e32`, members as owner.js | yes | `site_data.json` step01.cases |
| Choose a building cards | each card named | n/a | yes (`buildings.json`) | `buildings.json`, `site_data.json`, `<id>_owner.json`, `<id>_case.json` |
| Five public roofs, compared | the 5 roofs by name | yes | yes (fixed) | `<id>_case.json` (CHECK box 15 on its date) |
| Validation: layouts vs real panels | CEP9 | yes | yes | `site_data.json` roof |
| Solar output by month | CEP9 | yes (fixed to `#d5a532`) | yes | `site_data.json` roof, `cep9_owner.json` (South) |
| Panel layout | CEP9 | yes (one sequential scale) | yes | `site_data.json` roof, `cep9_owner.json` (South) |
| All layouts side by side | CEP9 | n/a (table) | yes | `site_data.json` roof, `cep9_owner.json` |
| Spare solar, every hour of the year | CEP9 | yes (one sequential scale) | yes | `site_data.json` host |
| Solar production vs. building demand | CEP9 | yes: `#d5a532`, `#438766` | yes | `hourly/cep9.json` (same as the owner tabs) |
| Solar and members' use across a day | CEP9 | yes: all different, host dashed | yes | `hourly/cep9.json` |
| Which neighbours should share? | CEP9 | yes: `#438766`, `#df8055`, `#9aa49d` | yes | `site_data.json` match: **old run** (CHECK box 1) |
| Within reach (map) | CEP9 | yes | yes | `cep9_sharing.geojson`, `cep9_owner.json` |
| A160: does sharing still help… | A160 (Almogàvers 160) | yes | yes | `research_experiment.json` (CHECK box 11 on its size) |
| Electricity price through the day | both projects | yes (3 years, 3 colours) | n/a | `site_data.json` prices (REE) |
| Can prices be estimated ahead? | both projects | yes | n/a | `site_data.json` forecast_test |
| Two ways to share: our tool vs. CEP9's terms | CEP9 | yes | yes (fixed) | `site_data.json` agreed, sharing (CHECK box 4) |
| Money the owner has made so far | CEP9 | yes (lines all different; no owner-tab equivalent) | yes | `site_data.json` money / roi (8 Dec rerun) |
| 25-year return, What moves the answer most | CEP9 | yes | yes (routes as owner tabs) | `site_data.json` roi (8 Dec rerun) |
| Hourly-demand methods tested | both projects | yes | n/a | `site_data.json` / model reports |

## To review (CHECK boxes added 12 Dec 2026, `review: true`)

1. "Which neighbours should share?" uses the old 85-panel run (77,405 kWh), the rest uses 72,398 kWh. Needs a step 07 + 09 rerun.
2. Pipeline graphic: prompt says step 07 is AI; the code and README say it is an optimiser. Only step 05 is tagged.
3. Usable roof area: `facts.usable_m2` 577.2 m² vs `roof.usable_m2` 896.8 m².
4. Per home under CEP9's split: `compare_note` 681 kWh / €80 / €102 vs `agreed.per_building.homes_30` 654 kWh / €77 / €97.
5. Owner page `text.small_print` ("earlier … kWp run") and `text.invest_note` ("ROI not rerun") vs the 8 Dec rerun.
6. Step 08 README 9,600 of 77,405 kWh (12.4%) vs 7,925 of 72,398 kWh (10.9%).
7. Llevant fire station stored with building type "shop".
8. "Neat blocks" option text (6 m², 75%) vs `NEAT_RULES` (31 m²).
9. A160 property card says the roof is not flat and out of scope, but A160 is a worked example.
10. A160 map guests (NH hotel, 18 social homes, ITAEB) are not in A160's Sharing tab ranking.
11. A160 demand test 200.88 kWp / 233,865 kWh vs owner tabs 196.56 kWp / 223,113 kWh.
12. Research page has no battery options, but the owner Investment tab still shows option C.
13. Source row `daily_demand_gradient_boosted` was to be removed but is still cited, so it is kept.
14. Sources: ICGC LiDAR has no URL; `site_data.json` sources (8 Dec export) miss 3 newer SOURCES.md rows.
15. "Five public roofs" card says 3 Dec 2026 but reads the 11 Dec case files.
16. "P180" (prompt) vs "Pallars 180 (P180)" (`buildings.json`).

## Tests

- `Pipeline/tests`: test_cep9_real_blocks, test_step01_cases, test_step01_select_host, test_step09_owner_data, test_step09_views, test_research_case, test_step08_roi, test_a160_chain: 76 passed.
- `UI/tests/test_local_links.py`: 3 passed. `UI/tests/research_smoke.py`: desktop and mobile passed.
- `UI/tests/candidates_smoke.py`: fails at the radar check (`.radar-beam` opacity not 0 within 3 s). It fails the same way on `origin/main`, so this branch did not cause it; not fixed here.

## Other notes

- Some ROI sensitivity rows in `site_data.json` may still name option C in `recommended_low` / `recommended_high`; the page strips the battery sentence from the recommendation but does not edit the data.
- CEP9 member colours follow owner.js's colour order (feature order in `cep9_sharing.geojson`); the 30 homes take the 4th colour `#5b1a8f`.
- Section intros of the old sources list were dropped in the new layout.
