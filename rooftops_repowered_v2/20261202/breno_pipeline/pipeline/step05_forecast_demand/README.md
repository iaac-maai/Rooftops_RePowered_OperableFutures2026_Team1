# Step 05: Demand for buildings without meters

**Question this step answers:** most buildings near a roof have no meter data we can see. How much power does each one use, hour by hour?

Today the answer is a **rule-based estimate**, not an AI model. It is what the guests' use in steps 07-08 is made of, so it matters a lot.

| File | What it does | Type |
|---|---|---|
| `baseline_profiles.py` | Yearly kWh from Catastro (dwellings, floor area, use) times a typical kWh per home or per m², spread over 8,760 hours with a day shape for homes, shops, offices and schools. Every number is marked ASSUMPTION | Formula (rules) |
| `bcn_data.py` | Reads real time-band, weekend and month patterns from Open Data BCN (postal code × sector × 6-hour band) and reshapes the baseline to follow them | Statistics from real data |

```
python -m step05_forecast_demand.bcn_data --site poblenou_quatre_cantons
```

| `train_profile_model.py` | **New (not yet run on real data).** Learns from real Spanish meters, by building type: (1) average kWh per day by month and weekday/weekend, (2) share of the day's use in each hour by season and weekday/weekend, (3) a gradient-boosting model of daily kWh (type, contracted power, month, weekday) tested on customers it never saw, against the plain averages | **Machine learning** + statistics |

```
python -m step05_forecast_demand.train_profile_model --metadata data\goiener\metadata.csv --series-dir data\goiener\imp-in --out data\models\demand_profile --max-series 3000
```

It needs the GoiEner data (download steps are in the script's header). The script passed its offline tests on made-up meters, but the real column names were not checked, so the first run may stop with a message telling you which name to fix.

### Datasets we looked at (read 15 Nov 2026)

| Dataset | What it holds | Fit |
|---|---|---|
| **GoiEner** [Zenodo 10.5281/zenodo.7362094; Scientific Data 2024] | Hourly kWh of 25,559 Spanish supply points, Nov 2014 to Jun 2022, with a CNAE activity code and contracted power each. Households dominate; public administration, transport, retail, hospitality have 300+ series each; some offices and industry. Basque Country 72.5%, Navarre 13.8%, Madrid 4.4%. CC BY 4.0 per the paper (the record text says CC BY-SA) | **Best open choice, used by the script.** Not Barcelona, and few offices or schools |
| **Open Data BCN, electricity by postal code, sector and time slot** [opendata-ajuntament.barcelona.cat/data/dataset/consum-electricitat-bcn] | Datadis data for the city, per day, postal code, economic sector and time slot (MWh), CC BY 4.0, updated monthly | Real Barcelona day shape by sector; already used in `bcn_data.py`. Aggregates, so no per-building model |
| **Madrid municipal buildings, monthly** [datos.madrid.es, 'Consumo de energía en edificios municipales. Datos mensuales'] | Monthly kWh (and gas) per building and sensor since 2020; types: administrative, cultural, sports, schools, social, health, safety; with coordinates | Yearly totals and seasons for schools, offices and fire stations; **monthly only, no hours**. Licence and file format not read. Not yet used |
| **Building Data Genome 2** [Zenodo 3887306; CC BY 4.0] | Hourly 2016-2017, 3,053 meters in 1,636 non-residential buildings on 19 sites in North America and Europe | Many building types, hourly, but we could not confirm any site in Spain. Not yet used |

Madrid was asked for by name. Its data is monthly, so it helps the daily and seasonal averages for schools and offices but not the time of day. For time of day we need GoiEner or the Barcelona time-slot data.

## What this step is good and bad at

- Good: the day shape (offices busy in office hours, homes in the evening) is right in kind.
- Bad: the yearly total of a building can be off by a factor of two. For CEP9 the first estimate for Can Felipa was 1.17 GWh a year; the measured 2018 average of Barcelona's civic centres is 85,100 kWh [Consums Energètics Edificis 2008-2018]. That is why the CEP9 case now takes yearly totals from the measured averages and only the day shape from here.

## How to improve it

1. **Yearly totals from measured averages by building type** (done for CEP9: institut 108,700, school 81,700, civic centre 85,100, fire station 172,800 kWh [Consums Energètics Edificis 2008-2018]). Do the same for shops, offices and hotels if the city publishes them.
2. **Day shapes from real hourly data.** The GoiEner dataset has hourly use of 25,559 Spanish supply points, some of them offices, shops and public buildings [GoiEner, Scientific Data 2024]. Averaging them by activity gives real Spanish day, week and season shapes to replace our invented ones. Building Data Genome 2 (1,636 non-residential buildings) can do the same for schools and offices, with the caution that it is not Spanish.
3. **A trained model** (gradient boosting on hour, weekday, month, temperature, use, floor area) only once we have real meter data from Barcelona. Test it on held-out buildings and report the error against the baseline. Do not claim accuracy on Barcelona buildings from other cities' data.
4. **Ask for meters** of the actual guests (Datadis with their consent; CEP9 members through the energy community).

The questions for the team are in the pipeline README ("Open questions").

## Result of the first training run (15 Nov 2026, 2,960 GoiEner supply points)

Run on Breno's laptop; tables are saved in `examples/demand_model/` (`daily_averages.csv`, `hourly_shape.csv`, `report.json`).

- **Model vs plain averages**, on 592 customers never seen in training: 27.05 vs 46.37 kWh a day (office 12.5 vs 26.3, education 35.1 vs 65.6, households 4.8 vs 5.9). Most of the gain comes from the model knowing contracted power, which our buildings do not have, so it is **not wired in**; only the two tables are.
- **Our rule-of-thumb shapes vs the real ones** (weekday, share of the day's use):

| Type | 10:00-16:00, our rule | 10:00-16:00, real | Night 0:00-6:00, our rule | Night, real |
|---|---|---|---|---|
| Office | 50% | 32-38% | 7% | 15-19% |
| School (education) | 47-56% | 32-40% | 7-12% | 13-20% |
| Shop (retail) | 44% | 33-37% | 9% | 14-17% |
| Home | 27% | 26-27% | 15% | 20-26% |

  So the real buildings use less in the middle of the day and more at night than we assumed. Weekend use is about 40-55% of a weekday for schools, offices and shops (median kWh per day), more than our rule gives. Caution: GoiEner's non-household supply points are mostly small businesses, so a big school may be less flat than these shapes.
- **Switch:** set `DEMAND_MODEL_DIR=examples/demand_model` (PowerShell: `$env:DEMAND_MODEL_DIR="examples/demand_model"`) and `profile_shapes` uses these tables (`learned_shapes()` in `baseline_profiles.py`) for every guest and for a proxy host. Default is still our rule.
- **Effect on CEP9** (guests only; the host's own use is read from step 04's file): wired, 98.6% -> 99.9% of the solar used; legal, 93.9% -> 96.9%. Money moves by under 2% for the owner. The conclusion that the four members absorb almost all of the roof does not depend on which shapes we use.

**School holidays in the rule-based shape (27 Nov 2026):** schools are closed in July and August, 23 December-7 January and, new, at Easter: Monday of Holy Week to Easter Monday (`baseline_profiles.easter_holidays`; 2023: 3-10 April, as in the Catalan school calendar, Ordre EDU/113/2022). The yearly total stays the same; it is spread over fewer open days. On CEP9 this moves 1,042 kWh a year from the Institut's own use to spare solar and changes no step 08 recommendation.

## Can the model predict the A160 neighbours? (2 Dec 2026)

The A160 case study proposes three neighbours (Sindhuja's `datasets/inputs/case_study_candidates.csv`, now also in `step01_select_host/cases/a160.json` with their use). `baseline_profiles.demand_model_fit` checks each building against the pipeline as it really runs. The owner view of the website shows the result in A160's sharing tab:

| Building | Use | Distance | Trained GoiEner type (held-out error, kWh a day: model / plain averages) | What the pipeline does today | Verdict |
|---|---|---|---|---|---|
| A160 (host) | Office | 0 m | office, 252 meters (12.5 / 26.3) | Catastro 4_1_office → office | **ready** |
| NH Barcelona Diagonal Poblenou (129 rooms) | Hospitality | 105 m | hospitality, 180 meters (20.1 / 31.6) | Catastro 4_2_retail → **shop** (open 9:00-20:00, Monday-Saturday) | **not covered** |
| Municipal social-rent housing | Residential | 199 m | household, 504 meters (4.8 / 5.9) | home, but Catastro lists **1 dwelling**, the source 18 | **fix first** |
| Institut ITAEB | Education | 235 m | education, 168 meters (35.1 / 65.6) | Catastro has **no building** on the plot (no use) → **shop** | **fix first** |

What it means:
- **The trained tables cover all four building types**, but the pipeline only wires four kinds to them: home, shop, office and school (`LEARNED_TYPE`).
- **The hotel is the real gap.** As a "shop" it would use 0.64 as much on a weekend day as on a weekday. The GoiEner hospitality meters show 1.02, and weekends are exactly when the office host has the most spare solar.
  - To cover it, add a "hospitality" kind: its shape is the trained `hospitality` table, plus a yearly level (kWh per room or per m²) that needs a source.
  - GoiEner hospitality (CNAE 55-56) is mostly small Basque bars, restaurants and hotels, not a 129-room city hotel. Even then the shape is an approximation.
- **The housing and the school need one input each:** 18 dwellings, and the type "school" in `data/building_types.csv`.
- **None of the three is within the tool's default 100 m wired reach** (105, 199 and 235 m). They can only share through the legal route: RD 244/2019 allows 500 m, and 5 km for PV up to 5 MW since RDL 7/2026 (`docs/SOURCES.md`).
- **The yearly level is never measured:** it comes from floor area × kWh per m² (ASSUMPTION). Sindhuja's synthetic A160 cluster (`datasets/synthetic/a160_goiener`) uses the same GoiEner shapes scaled to literature totals, and is marked not for real-case sharing.
- **For model 2 of the team plan** (an XGBoost partner model, `docs/TEAM_PLAN.md`), this step can supply shapes for all four types. It cannot yet supply a hotel through the pipeline, and it has no metered validation for any of them.

**Update, same day: ready for the team's demand dataset.**
- **The loader:** `demand_dataset.py` reads, checks and lines up a team dataset (format: `docs/DEMAND_DATA_CONTRACT.md`). Steps 04 and 07 take `--dataset`, `--dataset-id`, `--dataset-scenario` and `--allow-ineligible-demand`. A building not in the dataset keeps the estimate below.
- **The hotel kind:** it uses the trained `hospitality` table when the trained tables are switched on (`DEMAND_MODEL_DIR`). Without them it uses the home shape. ASSUMPTION, based on the meters: weekday share 22:00-07:00 is 35% for hospitality and 37% for households; a weekend day uses 1.02 and 0.99 times a weekday. A hotel needs a yearly kWh, a meter or the dataset; there is no sourced kWh per m² for hotels.
- **The A160 neighbours:** `examples/a160_members.csv` sets ITAEB as a school, the housing at 18 homes and the NH as a hotel. Their yearly kWh are the base values of Sindhuja's provenance file, with its sources in each row's note: R15 ICAEN, R16 IDAE, R17/R18 GrowSmarter.
- **Result:** all four A160 buildings now check **ready**.
