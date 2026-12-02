# A160 integration review — 2 December

This is a research-development record, not investment advice, a legal decision,
or a result from A160 meters. CEP9 and A160 are separate cases.

## Inputs and contract

- Team checkout: `55d0a39951faf394706bd9f65405404841e2ee6b`. The original
  pipeline passed 170 tests before changes.
- New demand inputs and their source generator were copied byte-for-byte from
  Breno's unmerged branch at `f942d10acdfffd91d81448680cf06c13011a359e`;
  this is a selective import, not a subtree merge or a claim that the branch was merged.
- The 12 A160 and 15 CEP9 building/scenario profiles each have 8,760 continuous
  hourly values; their totals match the accompanying annual assumptions within
  0.1%. Maximum peak-to-mean ratio is approximately 4.142. Values are synthetic,
  not observed meters or independent forecast-validation labels.
- The old loader changed values even when the requested UTC timestamps exactly
  matched a series spanning New Year. Exact UTC matching is now preserved;
  mismatched years stop instead of being silently shifted or filled. The step
  07 optimiser now passes the selected dataset through to candidate scoring.
- Source profiles claim `energy_sharing_eligible=true` as an assumption.
  Synthetic and simulated data remain restricted to explicit research runs;
  the original source bytes are retained. The assumed eligibility does not
  establish consent, legal eligibility, or measured demand.
- The new 2025 profiles supersede the earlier 2020–21 GoiEner templates for
  this experiment. The upstream team says the newer shapes use post-COVID
  GoiEner and Barcelona postcode/sector bands; they are still estimates. December
  is imputed from 2024 and some abnormal days, including the blackout, are replaced.
  Daria kept the blackout in her own cleaned-data analysis: these are different
  data treatments and must not be conflated. The postcode data is aggregate;
  it does not measure each individual building. Calendar and source handling
  remain subject to independent review.

## Isolated A160 scenario — not a real case

To exercise the pipeline with 2025 demand and the existing 2023 solar shape,
`python -m step04_read_host_demand.research_solar_replay` creates a cyclic,
UTC month/day/hour weather replay under `pipeline/data/research/a160_2025_replay/`.
It preserves annual modeled solar and its 30-minute sample offset; it is **not**
2025 measured weather, actual A160 generation, or an exact interval match. The
fixed 200.88 kWp, 233,865 kWh/year rooftop scenario is hypothetical. Existing
installed PV capacity remains unverified, and rooftop/infrastructure double
counting must be checked before combining any other generation series.

Using the four synthetic profiles, the team's candidate list and the 500 m
screening mode with its 50 m margin (effective 450 m), steps 04 and 07 run in
three scenarios. Distances are listed estimates, not meter-to-meter eligibility.
The optimisation uses demand from the same year to choose and assess the plan;
these figures are an in-sample diagnostic, not validation of a forecast or AI.

| Demand assumption | Host annual kWh | Host-only solar used | Host-only surplus kWh | Selected research candidates |
| --- | ---: | ---: | ---: | --- |
| Low | 521,650 | 79.9% | 47,023 | hotel and housing |
| Base | 865,279 | 94.9% | 12,024 | hotel |
| High | 1,395,900 | 99.5% | 1,226 | hotel |

The earlier smoke test used a different demand shape and reported about 91.5%
host use with 865,311 kWh demand; the difference is expected to depend on the
hourly profile and calendar assumptions. It is not evidence that either is more
accurate. Selected candidate identities are hypothetical; they are not agreements.

Steps 04–08 were also exercised with a separate proxy-office placeholder. That
smoke test exposed an important incompatibility: legal-mode partner selection
uses fixed shares, while the battery agent allocates flexibly as a wired system.
The latter cannot be used to calculate a fixed-share legal ROI. The CLI now
blocks that combination. The incompatible ROI diagnostic generated during this
check was removed. Resolve the
allocation and tariff assumptions, then rerun all options on consistent energy
flows before updating the website. Battery costs and the applicable connection,
tariff, metering and compensation terms require independent review.

## Fixed-share financial research comparison

`python -m step08_compare_investment.research_fixed_comparison` now compares
**only** no investment, host-only and a fixed-share host-plus-hotel scenario, using the same
hourly allocation for energy and finance. A coefficient plan is generated from
the synthetic base year and saved before the low/base/high comparison. The hotel
was selected by the earlier in-sample screen; this is not an independent test.

The run in `pipeline/data/research/a160_2025_replay/fixed_comparison/` contains
the frozen plan, per-case results and source hashes. It covers three demand
scenarios, three saved price-year profiles, and central plus one-at-a-time
low/high cost variants relevant to these options: 99 combinations. Counts of which option has higher NPV
are scenario counts, **not probabilities or a recommendation**. Coefficients
apply to all generation, not merely host surplus. Unused guest shares are not
credited to the host. A 10% guest discount, the 200.88 kWp hypothetical system,
cost-book values and the commercial use of PVPC are assumptions requiring review.
Prices, like solar, are explicitly replayed by UTC calendar hour; they are not
an A160 tariff bill. Battery, fixed-share-plus-battery and private-wire scenarios
are not included. Do not copy these results into the owner-facing site as
validated returns; model consent, network rules and billing first.

## Daria's neighbour model — useful attributes, separate baseline

Reviewed [Daria's exact commit](https://github.com/iaac-maai/Rooftops_RePowered_OperableFutures2026_Team1/tree/302bcd03c8c4fd28db2b9dc47f2ce8e612ff0946/pipeline/demand).
Useful inputs include program/consumer and building IDs, use type, floor area,
number of meters or dwellings, location, source of area, weekday/Saturday/Sunday
opening hours, holidays and August closures, optional annual/monthly bills,
and weather sensitivity. These can improve candidate identification and a
transparent schedule baseline; actual meter and consent information still needs
to be sourced. Multiple programs can share one building, so do not equate one
building with one meter or silently sum overlapping floors.

The schedule/intensity model starts from CEA/Swiss standards adapted to Spanish
and Barcelona assumptions. Its reported 2025 tests compare postcode-sector
aggregates, not independent hourly consumption of the listed neighbours.
Treat the schedules as a separate baseline, not GoiEner training labels or
measured A160 profiles. Daria identified a services/industry relabeling from
24 September 2025; preserve that limitation when interpreting sector comparisons.
Her candidate IDs and locations need crosswalk and site verification before
adding them to the three A160 candidates already selected.

## Proposed evaluation gates before new independent results

These are research thresholds proposed for team review, not achieved scores:

1. **Data integrity:** 100% complete, unique hourly UTC values and annual totals
   within 0.1% of the declared benchmark; flag DST and sampling assumptions.
2. **Demand:** on held-out GoiEner supply points, compare like-for-like hourly
   MAE against a schedule baseline; target at least 5% improvement overall,
   and report each typology and worst subgroup. Use group-disjoint and
   chronological splits. Barcelona aggregate checks do not replace site validation.
3. **CEP9:** once matched-year monitored generation and export arrive, target
   modeled annual generation within 10% and export share within 5 percentage
   points of the measured value; report hourly error as well. The often-mentioned
   ~12% export is unconfirmed until the monitoring source and period are supplied.
4. **Sharing:** conserve energy in every hour, enforce fixed agreed coefficients,
   and compare against host-only using a plan frozen before evaluation. A negative
   benefit is a valid result. No participant should be labeled eligible solely
   from a mapped distance.
5. **Investment:** compare consistent flows across low/base/high demand, the
   three price years and sourced cost ranges; report NPV, losses and assumptions
   rather than a single guaranteed winner. Sensitivity ranges are not confidence
   intervals or probabilities unless a defensible probability model is supplied.
