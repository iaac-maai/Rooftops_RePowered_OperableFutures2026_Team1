# Step 03: Simulate generation

**Roadmap:** input = panel layout, LiDAR shadow horizon, PVGIS hourly weather → output = timestamped hourly PV generation G[h], annual kWh, shading losses.

Carried over from V1's steps 3 and 4. Step 3 places panel rows on the usable roof that step 02 found. Step 4 works out, hour by hour for a typical year, how much electricity each panel makes after shade from neighbours, trees and rooftop structures.

| | What it uses | What it gives |
|---|---|---|
| Layout, `../step02_pv_capacity/layout.py` | Step 2 usable area, building footprint | Panel rows of a panel from the catalogue (`../step02_pv_capacity/panels.csv`; default `residential_420`, 1.722 × 1.134 m), 10° tilt, facing the building side closest to south, rows spaced for no row-to-row shade at winter noon |
| Shade and yield, this folder | ICGC LiDAR within 150 m (roofs, ground, trees, rooftop structures), PVGIS typical year | kWh per panel per hour, shade loss per panel, yearly and monthly totals, kWh per kWp |

## Setup (once)

Download the sunshine data (free, no key). `--site` centres it on a test site in `../../sites`:

```
python -m step03_simulate_generation.weather --site upc_campus_nord
```

This writes `data\weather\barcelona_tmy.json` (8760 hours from PVGIS).

## One roof

```
python -m step03_simulate_generation.shade_yield "Camí Antic de València 35, Barcelona" --laz-dir data\lidar --usable cep9_usable.geojson --layout neat --out data\pv\cep9
```

`--usable` takes a step 02 reading you already have; leave it out and the roof is read from LiDAR.

Panels that lose more than 40% of their sun to shade are left out (for example on a lower terrace under the building's own top floors). Change the limit with `--max-shade 0.3`, or keep every panel with `--max-shade 1`.

Outputs (for `--out data\pv\cep9`):
- `cep9_yield.json`: panels, kWp, yearly kWh, kWh per kWp, mean shade loss, monthly kWh, every panel with its kWh and shade loss, all six layouts under `variants`, and the orientation tried
- `cep9_hourly.csv`: 8760 hours of kWh for the whole roof (input for step 04 and the sharing tool); one more file per layout, `cep9_hourly_<W>_<option>.csv`
- `cep9_panels.geojson`: panel outlines (EPSG:25831), opens in QGIS
- `cep9_panels.png` and `cep9_options.png`: the layout, and all layouts side by side
- `cep9_usable.geojson`: the usable roof it used (only when you leave out `--usable`)

## How the calculation works

1. **Sun path:** sun position for every hour of the year (`sun.py`, same formulas as the 3D map).
2. **Horizon:** a 1 m height grid from all LiDAR points within 150 m. From each panel, 36 directions are walked outwards and the steepest angle to anything taller is kept.
3. **Shade:** the sun is blocked when it is lower than the horizon in its direction. Diffuse sky light is scaled by the share of open sky.
4. **Sun on the panel:** direct + diffuse + light reflected by the roof (albedo 0.2), on the tilted panel.
5. **Electricity:** the panel's watts (420 W or 540 W), minus heat losses (−0.35% per °C above 25 °C, **ASSUMPTION**: a typical crystalline-silicon datasheet value) and 14% system losses (**ASSUMPTION**: PVGIS has no default for losses; 14 is the value in its own example request [PVGIS API page]; Sindhuja's repo uses it too; the usual range is 10-20%).

## Checks

Done: CEP9 school, 15 Nov 2026. With the real panels' spots our model gives 1,381 kWh per kWp, and on the whole roof 1,317, against 1,265 reported by CEP9 [CEP9 presentation]: 4-9% higher. Reasons not yet separated: weather year (PVGIS typical year vs the real years), the assumed 14% losses, and panels at a slightly different tilt.

To do:
- Compare yearly kWh with PVGIS's own tool for the same kWp, tilt and direction on 10 open roofs (target ±10%).
- Compare shade loss with Google Solar or Ladybug on a few shaded roofs.
- Check the temperature coefficient and system losses against a datasheet and an inverter spec.

## Known limits

- Trees are solid in winter too (LiDAR is captured with leaves on).
- Panels on a roof the LiDAR misses (new buildings since 2023) are not shaded correctly.
- No snow, no soiling seasons, no inverter clipping.

## Layout options and panel size (`--layout`, `--panel-wp`, `--orient`)

Real installers build neat blocks on the best part of a roof and leave out single panels and weaker spots. So every run works out three layouts, for both 420 W and 540 W panels (`--compare-wp 420,540`):

| Option | What it keeps |
|---|---|
| `max` Fill the roof | every panel that fits and loses at most 40% of its sun (default) |
| `neat` Neat blocks | rectangles of at least 6 m² of panels (in practice 4 panels: 2 x 2), at least 2 panels wide both ways (an East-West pair counts as 2), each panel at least 75% of the roof's best (until 30 Nov 2026: 12 m² and 85%) |
| `best` Best blocks | rectangles of at least 16 m² of panels, at least 2 panels wide both ways (an East-West pair counts as 2), each panel at least 93% of the roof's best |

How a layout is made, step by step (the website shows these steps and the panels dropped at each one, with the reason):

1. **Fit:** lay panel rows on the usable roof, as many as fit.
2. **Shade:** drop panels that lose more than 40% of their sun.
3. **Cut-off:** for neat and best, drop panels below 75% / 93% of "the roof's best" (the 90th-percentile panel). Reason shown: *weak*.
4. **Blocks:** from the panels left, repeatedly take the biggest rectangle that is big enough and keep it as a block. Panels that are good but are in no big enough rectangle are dropped. Reason shown: *loose*.

Changes made 15 Nov 2026 after review: a block is judged the same whichever way it runs (2 × 3 and 3 × 2 panels are the same block; a single row never counts), and its size is an area, so the bigger 540 W panel needs fewer panels (5 instead of 6 for a neat block). The areas (12 and 16 m²), the "2 wide" rule and the 85% / 93% cut-offs are ASSUMPTIONS (see `options.py` and docs/SOURCES.md): they are meant to be adjusted once we see more real systems.

**Changed 30 Nov 2026 (general rules, the same on every roof; see the step 02 README, "General packing rules", for the full list, the panel loss table and the blind check):**
- Neat yield cut-off **75%** (was 85%), `--neat-min-share`; smallest neat block **6 m²** (was 12), `--neat-min-area`.
- In East-West layouts a back-to-back pair counts as 2 panels across, so **a single column of whole pairs is a block** (a narrow strip beside a courtyard or parapet is kept). A lone half or a single panel is never a block.
- East-West flags: `--ew-pair-gap` (default 0.40 m), `--ew-side-gap` (0.02 m). Every layout: `--edge-tolerance` (0.25 m, how far a panel may cross the usable boundary). East-West: the existing-panel rectangles next to `--usable` are filled first (`--existing-panels`, `--ignore-existing-panels`). Pairs always run along the building's long axis; each half's real azimuth goes into the yield. Without `--usable`: `--edge-setback`, `--obstacle-clearance` (default 0).
- `<out>_yield.json` now records the neat rule used (`rules`) and the East-West settings (`orientation.ew`).

Tests behind the new defaults (East-West, 540 W, the new good zone and packing; neat panels, then kWh a year). These were run before the 0.25 m edge tolerance and the real-rectangles-first rule were added (later on 30 Nov 2026, step 02 README), which add panels on both roofs (Institut neat 138 → 162, A160 276 → 291). The comparison between the cut-offs and block sizes is what they are for:

| Neat cut-off / smallest block | Institut 6 m² | Institut 12 m² | A160 6 m² | A160 12 m² |
|---|---|---|---|---|
| 70% | 142 (95,488) | 126 (84,936) | 280 (189,777) | 264 (179,264) |
| **75% (new default)** | **138 (93,227)** | 126 (84,936) | **276 (187,597)** | 256 (174,723) |
| 80% | 138 (93,227) | 126 (84,936) | 264 (182,069) | 248 (171,059) |
| 85% (old) | 130 (88,188) | 118 (79,897) | 232 (162,483) | 220 (153,885) |

(Institut columns rerun on 30 Nov 2026 after the long-axis fix; A160 was already on its long axis.) The cut-off matters most on A160, which has more shade: 85% drops 44 panels there and 8 on the Institut. 75% is a middle step. 70% adds only 4 panels on each roof and lets in panels making less than three-quarters of the roof's best. 6 m² keeps 12 more panels on the Institut and 20 more on A160 than 12 m². All of this is an ASSUMPTION, with no source.

Shade limit (`--max-shade`), same runs: 0.4 → 0.5 → 0.6 lets more panels through the shade step (Institut 168 → 170 → 171; A160 357 → 368 → 374), but **not one of them joins a neat block**: they are all below the 75% cut-off. The neat counts above are the same for 0.4, 0.5 and 0.6, so the default stays **0.4** (it still decides what "fill the roof" keeps).

The run prints a table of all six layouts and draws them in `<out>_options.png`. All layouts are listed under `variants` in `<out>_yield.json`, each with its `funnel` (how many panels at each step) and `left_out` (which panels and why). `--layout neat --panel-wp 540` makes that layout the main output (`<out>_hourly.csv`), which steps 04-09 use.

First test, CEP9 Institut (15 Nov 2026): the real system is 108 panels of 540 W in tidy rows; our "fill the roof" placed 197 of 420 W, including about 85 scattered on the cluttered south roof. **The numbers on the website for neat and best blocks were made with the old rule (6+ panels, 3+ per row); rerun step 03 and step 09 to refresh them.**

## Fewer panels (`--max-panels`)

By default every panel that fits is placed (team decision, 15 Nov 2026: fill the roof). After seeing the money in step 08, you can try a smaller system: `--max-panels 30` keeps the 30 panels that produce most and writes a new hourly file. Then run steps 04 to 09 again with it.

## Panel size and several roofs (added 15 Nov 2026)

- **Panel and size:** `--panel cep9_540` (or `residential_420`) picks a panel from the catalogue, `step02_pv_capacity/panels.csv`, the only place panel sizes live. `--panel-wp 540` does the same by watts. `--panel-size 2.38x1.13` replaces the catalogue size for one run (length x width in metres), and `--portrait` puts the long side up the slope. The 540 W size (2279 × 1134 mm) is the real CEP9 panel from the tender; the 420 W size (1722 × 1134 mm) is a typical residential panel and stays an ASSUMPTION until a datasheet is checked. The layout block rules count an area, so a bigger panel needs fewer cells per block.
- **A host with panels on more than one building** (for example the CEP9 "what if the school next door joined" case: Escola Pere IV plus the Institut Quatre Cantons; the real CEP9 is the Institut only): run this step once per roof, then `python -m step03_simulate_generation.combine_roofs --roof red=data\pv\cep9_red_yield.json --roof yellow=data\pv\cep9_yellow_yield.json --out data\pv\cep9`. It adds panels, kWp and hourly solar for every layout and keeps a `roof` label on each panel.

## East-West layouts, one-deep rows and `--case` (27 Nov 2026)

- `--orient eastwest`: back-to-back pairs along the building, 10°, pair + 0.40 m gap + pair ... (step 02 README, "East-West layout"). Each half's yield uses its own azimuth (`energy.plane_of_array` takes one azimuth per panel). On the Institut: 1,261 kWh per kWp, against 1,327 for south rows and the real 1,265.
- In the neat and best blocks, an East-West panel is compared with the 90th-percentile panel **facing the same way** (`options.reference_kwh`), not with the whole roof's. Before this, every north-east half looked "weak" and East-West best blocks gave 0 panels.
- `--one-deep-rows 4`: neat and best blocks also accept a single row of at least 4 panels (ASSUMPTION; real CEP9 strips 3 and 5 are one row deep). Off by default.
- `--case cep9`: takes `orient` and `one_deep_rows` from the case file's host roof `layout` block (only CEP9 has one: East-West, one-deep rows 4). An explicit `--orient` or `--one-deep-rows` wins.

```
python -m step03_simulate_generation.shade_yield --lat 41.404361 --lon 2.2 --laz-dir data\lidar --usable data\roof\cep9_yellow_usable.geojson --panel cep9_540 --layout neat --case cep9 --out data\pv\cep9_institut_ew
```

This needs internet for Catastro (the building lookup); the LiDAR and the PVGIS typical year are local. Result (30 Nov 2026, after Breno's second photo check): 540 W neat blocks, 95 panels, 51.30 kWp, 64,789 kWh a year, against the real 108 panels and 73,750 kWh (27 Nov: 91 panels, 62,150 kWh).

## Block-first placement (30 Nov 2026, the default)

**What changed.** Until now every layout was "fill the usable area, then keep the good panels". That left panels scattered along corridors and around plant rooms, single half-rows, and blocks on different offsets. Real plants (CEP9: 4 tidy rectangles, all whole pairs, on one grid lined up with the walls) are built the other way round. Now every option, every panel size in `panels.csv` and both row types are placed **block-first** (`step02_pv_capacity/blocks.py`):

1. Work in the roof's own frame (the building's long axis). Lay **one shared grid** of units over the LiDAR good zone. A unit is a whole East-West pair (2 panels back to back) or one south-row panel slot. The grid offset is the one that fits the most units, tried every 5 cm.
2. Take the **largest rectangle** of free units that meets the option's rules, keep it as a block, and repeat until none is left. A rectangle on another offset (tried every 0.5 m) is only used if it holds at least one more full row or column than the best shared-grid block on the same spot (`own_offset_gain`).
3. After each block, keep its gaps free (0.02 m side gap, 0.40 m pair gap, or the access path if larger).
4. **Sunlight per block:** the block's mean yield, with each panel judged against the 90th-percentile point facing the same way, must reach `min_share`, and its mean shade loss must stay under `max_shade`. The sunlight comes from a field computed once on points 1 m apart over the good zone (`yield_field.py`; ASSUMPTION: 1 m spacing). The placed panels are then computed exactly as before (`energy.yield_for_layout`).
5. Never single panels, never lone half-rows. **Only placed panels are drawn.**

**The three client options differ only in strictness** (`options.make_block_options`). All rules are in metres or m² of panel surface, so they mean the same for 420 W (1.72 m) and 540 W (2.28 m) panels:

| Option | Rules |
|---|---|
| `max` Fill the roof | smallest blocks (1 pair, or 2 panels of a south row), no yield cut, block shade loss at most 40% |
| `neat` Neat blocks | at least **31 m²** of panels and **4.5 m** along the rows, **0.6 m walkway** around skylights and plant rooms, block yield at least **75%** of the roof's best, shade at most 40% |
| `best` Best blocks | the neat rules with a block yield of at least **93%** |

Flags: `--placement blocks|legacy` (legacy = the earlier method), `--target-kwp 58.32` (sunniest blocks first, stop at the cap, every option; whole pairs or rows), `--neat-min-area`, `--neat-min-length`, `--neat-min-depth`, `--walkway`, `--access-path`, `--neat-min-share`, `--best-min-share`, `--max-shade`, `--ew-pair-gap`, `--ew-side-gap`, `--edge-tolerance`. Obstacles for the walkway are the non-usable parts more than 1 m inside the roof outline and larger than 1 m² (`blocks.EDGE_BAND_M`, `MIN_OBSTACLE_M2`; ASSUMPTIONS). Parapets and courtyard walls get no walkway.

**Seeding is off.** The layout never sees the real panels: neither step 02's detected rectangles (`--merge-existing-panels` in step 02 and `--existing-panels` in step 03 are opt-in, legacy only) nor the answer key below.

### Calibration on CEP9 (540 W, East-West, neat)

**Answer key** (`data\roof\cep9_real_blocks_reference.geojson`, scoring only): the four real blocks redrawn from Breno's count on the Google Maps photo (`research/cep9/cep9-panels-counted-on-aerial.png`, 30 Nov 2026):
- D, big SE block: 7 along × 5 pairs = 70
- C, centre: 7 × 2 = 28
- B, top strip: 5 × 1 = 10
- A, NW strip: 2 × 5 + 1 extra pair = 22

Total 130; the official figure is 108 [CEP9 tender; CEP9, 27 Nov 2026]. Sizes come from the panel (2.279 × 1.134 m at 10°), the 0.02 m side gap and the 0.40 m pair gap. Picture: `data\roof\cep9_real_blocks_reference.png`. Step 02's old traces are kept in `data\roof\cep9_old_traces_step02.geojson` for the record. They were one column and one pair short on A, half a pair deep on B, and 1-2 columns short on C and D.

```
python -m step03_simulate_generation.calibrate_blocks --lat 41.404361 --lon 2.2 --laz-dir data\lidar --usable data\roof\cep9_yellow_good_usable.geojson --reference data\roof\cep9_real_blocks_reference.geojson --photo-count 130 --official-count 108 --real-kwh 73750 --real-blocks 4 --out data\pv\calibration\cep9
```

The search covered 1,536 sets in 21 minutes on 8 cores (`calibrate_blocks.GRID`):
- min area 20.7 / 25.8 / 31.0 / 41.3 m² (8 / 10 / 12 / 16 panels of 540 W)
- min depth 0 / 4.5 m (1 / 2 pairs)
- min length 4.5 / 6.5 / 11.0 m (2 / 3 / 5 panels)
- walkway 0.6 / 1.0 m
- access path 0 / 1.0 m
- block yield 70 / 75 / 80 / 85%
- pair gap 0.25 / 0.40 m
- edge tolerance 0 / 0.25 m

It produced only 50 distinct layouts. On this roof **the block yield cut, the access path and the minimum depth change nothing**: the roof is evenly sunny, and the blocks sit far enough apart. Every set is in `data\pv\calibration\cep9_grid.csv`; its kWh are estimated from the sunlight field. The top 5 distinct outcomes, with exact kWh (`data\pv\calibration\cep9_top5.json`; picture `data\pv\calibration\cep9_top5.png`, the real plant first):

| # | Min area | Min length | Walkway | Pair gap | Edge tol. | Panels | Blocks (sizes) | kWh/yr | kWh/kWp | IoU | Panels outside |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 41.3 m² | 4.5 m | 0.6 m | 0.25 m | 0.25 m | 108 | 3 (72, 20, 16) | 73,098 | 1,253 | **0.587** | 7 |
| **2 (chosen)** | **31.0 m²** | **4.5 m** | **0.6 m** | **0.40 m** | 0.25 m | **106** | **4 (60, 20, 14, 12)** | 70,586 | 1,233 | 0.547 | 14 |
| 3 | 20.7 m² (+4.5 m depth) | 4.5 m | 0.6 m | 0.25 m | 0.25 m | 120 | 4 (72, 20, 16, 12) | 80,549 | 1,243 | 0.546 | 19 |
| 4 | 20.7 m² | 4.5 m | 0.6 m | 0.40 m | 0.25 m | 116 | 5 (60, 20, 14, 12, 10) | 77,207 | 1,233 | 0.543 | 19 |
| 5 | 20.7 m² (+4.5 m depth) | 4.5 m | 0.6 m | 0.40 m | 0.25 m | 104 | 4 (60, 20, 12, 12) | 69,357 | 1,235 | 0.532 | 14 |
| Real | | | | 0.40 m (measured) | | 130 photo / 108 official | 4 (70, 28, 22, 10) | 73,750 | 1,265 | 1 | 0 |

Block yield 75%, access path 0, min depth 0 unless shown; IoU = overlap of the panels with the real blocks; outside = panel centres more than 0.3 m outside them.

**Why #2.** #1 has the best overlap and hits 108 panels and 73,098 kWh, but only by shrinking the pair gap to 0.25 m. That contradicts the 0.40 m measured on this same roof (photo and LiDAR; step 02 README), which the answer key itself is drawn with, so choosing it would mean tuning a measured number to fit. Of the sets that keep the measured gap, #2 scores best:
- 4 blocks, like the real plant;
- 106 panels against the official 108 (−2%) and the photo 130 (−18%);
- 70,586 kWh against 73,750 (−4.3%);
- IoU 0.55.

**What #2 still gets wrong, and which rule causes it:**
Each block is measured in the roof frame against its real block (u = along the rows, v = across):
- **Big SE block D: 60 of 70.** It has the same 5 pairs, but 6 panels along instead of 7 (13.78 m against 16.07 m). The shared grid's columns start 0.14 m further along than the real ones, so a 7th column would end past the good zone (+0.25 m tolerance) at the south-east end. The cause is the one shared grid.
- **NW strip A: 20 of 22.** It has the 2 × 5 pairs. The extra pair (1 panel along, 2 panels, 5.2 m²) is under the minimum block area (31 m²) and length (4.5 m).
- **Centre block C: 14 of 28.** It has all 7 panels along, but 1 pair instead of 2: the 0.6 m walkway around the skylights removes the upper pair, which the real plant places right under them.
- **Top strip B: 0 of 10.** At 25.8 m² it is under the 31 m² minimum.
- **A block of 12** (2 along × 3 pairs) by the plant room north-east of the east courtyard, where the real plant has none. No rule removes it: the plant probably keeps that area free for access.

**Tuned on CEP9:** neat min area 31 m², min length 4.5 m, walkway 0.6 m. The edge tolerance 0.25 m was kept: 0 m scored lower. **Not tuned** (no effect on CEP9): block yield 75%, min depth 0, access path 0, best 93%, fill rules. The pair gap stays the measured 0.40 m. **A160 is the independent test**, run unchanged below.

### Results with the chosen settings (unchanged on both buildings, East-West, roof treated as empty)

```
python -m step03_simulate_generation.shade_yield --lat 41.404361 --lon 2.2 --laz-dir data\lidar --usable data\roof\cep9_yellow_good_usable.geojson --panel cep9_540 --compare-wp 420,540 --layout neat --orient eastwest --out data\pv\cep9_institut_blocks
python -m step03_simulate_generation.shade_yield --lat 41.404361 --lon 2.2 --laz-dir data\lidar --usable data\roof\cep9_yellow_good_usable.geojson --panel cep9_540 --compare-wp 540 --layout neat --orient eastwest --target-kwp 58.32 --out data\pv\cep9_institut_blocks_58kwp
python -m step03_simulate_generation.shade_yield --lat 41.39920581 --lon 2.19309956 --laz-dir data\lidar --usable data\roof\a160_good_usable.geojson --panel cep9_540 --compare-wp 420,540 --layout neat --orient eastwest --out data\pv\a160_blocks
```

**Institut** (`data\pv\cep9_institut_blocks_grid.png`; IoU against the answer key):

| Option | Panel | Panels | kWp | kWh/yr | kWh/kWp | Blocks | IoU | Outside |
|---|---|---|---|---|---|---|---|---|
| Fill the roof | 420 W | 306 | 128.52 | 155,792 | 1,212 | 18 | 0.44 | 141 |
| Neat blocks | 420 W | 138 | 57.96 | 70,863 | 1,223 | 4 | 0.37 | 48 |
| Best blocks | 420 W | 100 | 42.00 | 52,476 | 1,249 | 2 | 0.45 | 8 |
| Fill the roof | 540 W | 222 | 119.88 | 144,170 | 1,203 | 16 | 0.45 | 98 |
| **Neat blocks** | **540 W** | **106** | **57.24** | **70,586** | **1,233** | **4** | **0.55** | **14** |
| Best blocks | 540 W | 94 | 50.76 | 63,709 | 1,255 | 3 | 0.59 | 2 |
| Real plant | 540 W | 108 official / 130 photo | 58.32 | 73,750 | 1,265 | 4 | 1 | 0 |

Like for like at the real size (`--target-kwp 58.32`): fill the roof stops at **108 panels, 58.32 kWp, 72,169 kWh** (−2.1% against 73,750); neat and best are already under the cap. With 420 W panels the same metre rules give a different neat layout (4 blocks, IoU 0.37). The 4.5 m minimum length is 3 panels of 420 W, against 2 of 540 W, so the NW strip no longer makes a block.

**A160, the independent test** (`data\pv\a160_blocks_grid.png`; the real roof has PV of unknown size, so it is treated as empty; no answer key):

| Option | Panel | Panels | kWp | kWh/yr | kWh/kWp | Blocks |
|---|---|---|---|---|---|---|
| Fill the roof | 420 W | 542 | 227.64 | 260,068 | 1,142 | 8 |
| Neat blocks | 420 W | 464 | 194.88 | 221,956 | 1,139 | 3 |
| Best blocks | 420 W | 316 | 132.72 | 164,990 | 1,243 | 3 |
| Fill the roof | 540 W | 404 | 218.16 | 246,616 | 1,130 | 5 |
| Neat blocks | 540 W | 356 | 192.24 | 222,347 | 1,157 | 3 |
| Best blocks | 540 W | 234 | 126.36 | 159,455 | 1,262 | 3 |

On A160 the block yield cut finally matters: 75% (neat) keeps big blocks with shaded parts (1,157 kWh per kWp), while 93% (best) keeps only the sunny side (1,262). Before block-first, A160 540 W neat was 291 panels (fill first, then keep; 2183f5f). Now it is 356 panels in 3 blocks. The 75% cut is judged on block means, so shaded corners inside big blocks no longer break them up. In the photo the panels on the west side seem to spill past the roof edge: that is the 7-floor building leaning in the orthophoto, not panels off the LiDAR outline.

**The tables above this section** (cut-offs, block sizes, shade limit, "real panel rectangles first") describe the earlier fill-then-keep method, still available as `--placement legacy`.
