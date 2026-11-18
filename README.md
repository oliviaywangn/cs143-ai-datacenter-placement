# Texas county data-center screening

Compare all 254 Texas counties for a hypothetical **100 MW IT load**, continuously operating at **PUE 1.3**. The baseline models **130 MW total facility demand**, a water-bill proxy at **WUE 0.5 L/kWh IT**, and annualized acquisition of **200 acres at 5% over 20 years**. These are assumptions, not a verified cooling design or parcel requirement.

Start with the generated [report](outputs/2025/REPORT.md), [annual cost table](outputs/2025/annual_cost_rankings.csv), and [completion status](outputs/2025/completion_status.csv). Open `outputs/2025/REPORT.html` or `annual_cost_map.html` in a browser for offline viewing. HTML reports embed their images; the interactive map embeds real county polygons and Plotly, with no paid basemap/API key.

## Install and run

Tested with Python 3.14 on macOS; package requires Python 3.11+. From the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.lock
python -m county_siting all --config configs/baseline.yaml
python -m streamlit run county_siting/dashboard.py --browser.gatherUsageStats false
```

The exact tested environment is in `requirements.lock`. For a fresh compatible environment instead of the lock, `python -m pip install -e '.[test]'` installs declared dependencies. The project never installs packages globally. No account, paid solver, or deployment is needed.

Regular analysis is offline. Official Census Texas polygons and verified BLS CPI annual values are cached in `data/reference/`. To reconstruct the boundary cache:

```bash
python -m county_siting prepare-data --config configs/baseline.yaml
```

To import a local official boundary file with `GEOID`/`NAME` columns:

```bash
python -m county_siting prepare-data --boundary /path/to/county_boundaries.zip
```

Stages are independently callable. `report` regenerates its upstream analysis to prevent stale results; `all` performs the full workflow:

```bash
python -m county_siting audit
python -m county_siting cost
python -m county_siting sensitivity
python -m county_siting suitability
python -m county_siting report
```

Configuration is [configs/baseline.yaml](configs/baseline.yaml). Output defaults to `outputs/2025/`. Changing analysis year requires matching-year source data. Dashboard controls are bounded by the saved comparison envelope; incompatible changes require a new explicit normalization reference.

## What is calculated

Annual IT energy = IT MW × utilization × calendar hours. Facility electricity = IT energy × PUE. Baseline: **876,000 MWh IT**, **1,138,800 MWh facility electricity**, **438,000,000 L** site-water proxy. Electricity price is a candidate minimum, midpoint, or maximum; none is a quoted tariff.

Annual operating subtotal = electricity + water-bill proxy. Annual cost adds land acquisition annualized with `r/[1-(1+r)^(-n)]`, or `1/n` for zero rate. Lease replaces purchase annualization and uses only the observed-rent county subset. Construction, IT equipment, taxes, labor, maintenance, connection, insurance, and outage losses are excluded.

The primary ranking minimizes unrounded annual dollar cost by exact enumeration. The broader model combines **one** normalized cost objective with hazard, climate, water-shortage, and optional proximity objectives. Principal preference weights are 25% each for the first four and zero for proximity. These are preferences, not estimated truths. Full equations, directions, normalization, source coverage, and caveats are in the generated report and [dictionary](outputs/2025/DATA_DICTIONARY.md).

The analysis includes 81 joint electricity/PUE/WUE/acreage cost cases, one-at-a-time sensitivities, observed-rent and CPI subsets, ERCOT-affiliation views, Pareto sets, cost under exposure constraints, worst-case and minimax-regret selection, 10,000 Dirichlet preferences per experiment, and descriptive comparisons against existing inventories and population.

## Material interpretation limits

- **Dollar-year limitation:** electricity and land use 2025 inputs; water survey years are 2024/2026/mixed/imputed. The statewide baseline deliberately retains source-year water prices and is **not uniformly 2025 dollars**. A separate 64-county known-year subset converts 2024 prices with verified CPI-U annual averages. No incomplete 2026 annual CPI is invented.
- Water prices are commercial 50,000-gallon effective bills **including base charge**, scaled as a bill proxy. They are not verified marginal/bulk tariffs. WUE-to-billed-volume compatibility is unverified. Source imputations are preserved; region E has very thin observed coverage.
- Agricultural land values are extrapolated proxies for industrial property. Annualization assumes no residual value; it does not claim actual land depreciation.
- Electricity candidate extrema are incomplete utility/state averages, not confidence bounds, offers, or service availability. Source industrial-sales flags retain their original 100 MW total-facility basis, not the new IT/PUE basis.
- Hazard indices are not outage probabilities. Baseline omits coastal flooding/hurricanes; expanded missingness scenarios show their influence. Water shortage is a median projected WUG demand-shortage percentage, not a verified site supply.
- ERCOT affiliation is not precise county electrical coverage. Generator queues are not load headroom or data-center wait times; tax-abatement counts are not dollar savings.
- Facility inventories have incomplete/uncertain definitions and vintages. Their comparisons exclude all facility-derived predictors and remain **descriptive**, not predictive accuracy. Ranking stability is not proof of accuracy or probability of true optimality.

Missing monetary components remain unranked rather than zero. Missing optional objectives produce explicitly labeled reduced models. Raw source CSVs and collection notebooks are preserved. No exact ERCOT crosswalk or new survey is required to run the proxy screening.

## Tests and verification

```bash
python -m pytest -q
python scripts/verify_siting_outputs.py --repeat
python -m playwright install chromium
python scripts/verify_siting_browser.py
```

Tests include hand-worked energy/water/cost calculations, source expenditure reconciliation, CPI direction, county joins, ties, normalized references, scenario selection, Pareto/regret, simulations, leakage controls, real geometry coverage, and headless dashboard interactions/parity. The browser script starts and stops only its own local servers, blocks external browser requests, checks offline report/map rendering and dashboard downloads, and saves screenshots under `/tmp/`.

`run_manifest.json` records configuration, code and input hashes, environment, reference provenance, scenario artifacts, and output hashes (excluding itself). Numerical outputs are deterministic under fixed inputs/configuration; timestamps and graphical metadata may differ.

## Code and outputs

`county_siting/`: ingestion/audit, costing, objectives, scenarios/simulations, maps/plots, reports, CLI, preparation, and dashboard. `tests/`: calculation/integration/UI checks. `outputs/2025/`: reproducible tables, report, maps, figures, dictionary, presentation outline, and status/verification records.

Original collection scripts remain under `scripts/`. See [data/README.md](data/README.md) for source notes; its older land filenames differ from the actual supplied panel. New collection is not needed for routine analysis.

In the dashboard, click a scenario-name button in **Scenario weights and best counties** to apply it to the map, leading county, ranking, comparisons, and downloads. The selected scenario keeps current facility/cost/filter controls and applies its named weights and non-cost definitions. Click **Use sidebar settings** to clear the named scenario. Dollar colors represent annual expenses; the scenario's preferred county is outlined and starred. Select **Weighted preference penalty** under Map colors to see the weighted scores instead of dollars.
