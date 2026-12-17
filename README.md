# Rooftops (Re)Powered

Decision support for rooftop solar investments and potential energy sharing in Barcelona. The tool presents eight worked examples in Poblenou (CEP9, Escola Pere IV, Escola Bogatell, P180, A160, CEM Bogatell, CEM Mar Bella and Incubadora 165), plus roof screening and an experimental AI estimate (beta) for other Barcelona addresses.

**Project links:** [Website](https://iaac-maai.github.io/Rooftops_RePowered_OperableFutures2026_Team1/) · [Final presentation](https://rooftops-repowered-maai-finals.companionableatoll256.chatgpt.site/?v=3) · [IAAC blog](https://blog.iaac.net/rooftops-repowered/)

The tool combines rooftop geometry and PV production, hourly demand scenarios, sharing options, and investment comparisons. It labels measured inputs, modelled outputs, and assumptions separately. Synthetic or modelled demand is for research only: it is not measured building consumption, proof of site eligibility, or permission to share energy.

## Featured walkthrough: Escola Pere IV

Escola Pere IV is a worked screening scenario, shown here to make the roof, nearby buildings, and modelled solar profile concrete. CEP9 (Institut Quatre Cantons) remains the project's actual case study. Pere IV is not part of CEP9, and the panels and demand below are modelled scenarios rather than an installed system or investment recommendation.

![Escola Pere IV in the project interface, with the school selected and nearby candidate buildings shown on the map](Project%20Notes/ui_handover/screenshots/after/after-esc_pereiv-sharing-radar-end.png)

*The map shows candidate neighbours within the screening radius. The sharing allocation has not been run in this screenshot.*

| Roof layout scenarios | Modelled hourly production and school demand |
| --- | --- |
| ![Two hypothetical Escola Pere IV panel layouts compared on the usable roof](Pipeline/data/pv/esc_pereiv_blocks_options.png) | ![Modelled open-weekday solar production and synthetic host demand for Escola Pere IV](Project%20Notes/ui_handover/screenshots/after/after-esc_pereiv-production-vs-consumption-open-weekday.png) |
| Two 540 W panel layout scenarios. These are design estimates, not installed panels. | Example open weekday: solar production is modelled, and school demand uses a synthetic profile. Nearby sharing is not shown in this chart. |

More project detail: [research and evidence](https://iaac-maai.github.io/Rooftops_RePowered_OperableFutures2026_Team1/research.html) · [AI estimate beta](https://iaac-maai.github.io/Rooftops_RePowered_OperableFutures2026_Team1/ai-beta.html).

## Method and evidence

The full pipeline selects a host, estimates roof PV and hourly generation, builds or reads the demand profiles, evaluates prices and storage, screens energy-sharing guests, then compares investment scenarios and exports the results. CEP9 (Institut Quatre Cantons) is the actual case study; the other seven detailed examples are worked screening scenarios. The [site configuration](Pipeline/examples/properties.json) records the current selection.

The [experimental AI surrogate](Pipeline/surrogate/README.md) is a separate, fast approximation of this pipeline: the final model uses 1,494 completed simulation runs from 24 buildings and 26,500 generated variants. In leave-one-building-out evaluation, its A/B option agrees with the pipeline in 93% of runs, while sharing and NPV B are less reliable. These are comparisons with simulated pipeline outputs, not field validation or proof of financial outcomes.

![Surrogate learning curve on held-out buildings](UI/data/ai_learning_curve.png)

## Project layout

| Folder | Contents |
| --- | --- |
| [`Datasets`](Datasets/README.md) | Raw public inputs, processed reference profiles, and synthetic research datasets. |
| [`Pipeline`](Pipeline/README.md) | Executable project steps, supporting scripts, tests, examples, and generated working data. |
| [`Models`](Models/README.md) | Model references, model-specific tests, and retained evaluation results. |
| [`Pipeline/surrogate`](Pipeline/surrogate/README.md) | Experimental AI estimator, training, validation and city-scale screening. |
| [`UI`](UI/README.md) | Owner-facing website, research views, and UI design reference. |
| [`Project Notes`](Project%20Notes/README.md) | Sources, methods, handovers, project decisions, and exported research graphics. |
| [`Sites`](Sites/README.md) | Site configurations used by pipeline commands. |
| [`Old Preview`](Old%20Preview/README.md) | The first version (V1, Eixample co-investment communities, Oct–Nov 2026), kept for reference. Not used by the pipeline or the website. |

## Quick start

Use Python 3.11 or newer. From the project root:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Set-Location Pipeline
python -m pytest tests
Set-Location ..
python -m pytest Models/tests
```

With Google Chrome installed, run the desktop/mobile website smoke checks with `.venv\Scripts\python.exe UI/tests/research_smoke.py` and `.venv\Scripts\python.exe UI/tests/candidates_smoke.py`.

Run the static website from the project root with:

```powershell
python -m http.server 8000 --directory UI
```

Open `http://localhost:8000`. The owner view, research evidence and AI estimate beta are static pages. See the [pipeline README](Pipeline/README.md) for individual model steps and data requirements.

## Data and model status

- Daria's aggregate GoiEner hourly shape tables and Barcelona comparison materials are retained under `Models/model_02_demand/daria_reference/`. Her raw per-meter readings are intentionally not included.
- The historical gradient-boosted daily-demand experiment is saved in `Models/model_02_demand/daily_demand_gradient_boosted/`; it is not the active A160 estimator. The price forecaster is experimental, while sharing and investment remain transparent calculations.
- The A160 Daria-shape output under `Datasets/synthetic/` redistributes existing hypothetical daily demand across hours. Its annual totals remain assumptions; the result is not independent validation.
- Roof PV, sharing, and finance calculations are model outputs with stated assumptions. They do not establish installed PV specifications, legal eligibility, participant consent, or a recommendation.
- Some raw source files exceed GitHub's 100 MB file limit and are ignored by Git. Some generated partner-demand inputs are also excluded, so the corresponding data-dependent tests skip on a fresh checkout rather than claim a validation pass. See [`Datasets/metadata/README.md`](Datasets/metadata/README.md) for what is present locally and how to obtain restricted or omitted sources.

## Project references

Start with [`Project Notes/references/SOURCES.md`](Project%20Notes/references/SOURCES.md), [`Project Notes/references/DARIA_INTEGRATION.md`](Project%20Notes/references/DARIA_INTEGRATION.md), and the latest handover in [`Project Notes/handovers`](Project%20Notes/handovers/).

