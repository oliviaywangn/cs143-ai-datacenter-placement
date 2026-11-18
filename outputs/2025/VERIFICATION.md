# Implementation verification and handoff

Verified 2026-11-17 using the supplied county CSVs and `configs/baseline.yaml`.

- `python -m county_siting all --config configs/baseline.yaml`: completed; 254 statewide baseline totals, 92 unique cost scenarios (81 joint grid members), 15 preference cases, reports, real county choropleths, and scenario/simulation tables.
- `python -m pytest -q`: **34 passed**, including hand-calculated energy/water/annualization, joins, CPI, source expenditure reconciliation, optional water, filters, objective calculations, Pareto/regret, simulations, geometry, and headless dashboard interactions/parity.
- `python scripts/verify_siting_outputs.py --repeat`: independent Decimal checks for all 254 baseline counties; maximum component error **5.38492190127842272689581e-8 USD**; all 3,810 preference rows reconcile; **20 CSV outputs identical** after a full repeat run. Input source hashes unchanged.
- `python scripts/verify_siting_browser.py`: exported HTML report images load; all 254 polygon traces render; dashboard has 254 baseline rows; CSV/configuration downloads succeed; no browser page errors or external browser requests. Temporary test servers terminated. Static dollar map and constraint curve and browser screenshots visually inspected.

## Actual findings under named assumptions

Baseline: 100 MW IT, utilization 100%, PUE 1.3, WUE 0.5 L/kWh IT, midpoint utility proxy, purchase 200 acres, 5%/20-year annualization. Water retains mixed source-year effective commercial bills; these totals are not uniformly 2025 dollars.

| County | Partial annual cost | Important source notes |
|---|---:|---|
| Carson | $57,612,609 | One priced utility; water survey year 2026 |
| Midland | $58,263,992 | One priced utility, incomplete utility candidates, imputed water price |
| Ector | $58,897,931 | One priced utility, incomplete utility candidates, water survey year 2024 |

Carson minimizes both worst-case annual cost and maximum regret over the 81 comparable joint electricity/PUE/WUE/acreage cases. Its worst tested cost is about $62.55 million/year and maximum regret about $7.96 million/year. These are scenario extrema, not confidence bounds.

Equal non-proximity cost/hazard/climate/water preferences select Parmer, at $78,978,474/year: approximately $21.37 million/year above the baseline cost minimum. This is an illustration of preference trade-offs, not independent evidence of a better real-world site. The report records how normalization, missing coastal/hurricane exposure, and humidity assumptions change the shortlist.

## Remaining evidence limits

The full statewide water-inclusive proxy analysis is complete. Fully harmonized 2025-dollar water-inclusive totals are limited to **64 counties** with known 2024 price years. No full-year 2026 CPI or source year for mixed/imputed prices was fabricated. Water is a retail bill proxy including a base charge; WUE billing-volume compatibility is unverified. Land is agricultural/extrapolated; electricity is a historical utility average and does not verify a 130 MW connection. Facility inventories and some hazard/distance vintages remain incompletely documented. See `completion_status.csv` for explicit reduced-scope items.

## Scenario selection update

Scenario names are native buttons within the scrolling weights/winners table. Clicking a name applies that scenario to the map, ranking, comparisons, and downloads. The preferred county is outlined and starred on the annual-dollar map; a separate map-color control shows weighted preference penalties. Dollar costs do not change merely because preference weights change. The sidebar reset button restores custom controls.

Targeted dashboard/summary tests passed (3 tests). Actual browser verification clicked `equal_nonproximity`, confirmed Parmer County, checked its map marker, and downloaded the selected scenario configuration successfully, with no page errors or external browser requests. Downloads do not trigger unrelated reruns.

## Reproduce and explore

```bash
.venv/bin/python -m county_siting all --config configs/baseline.yaml
.venv/bin/python -m streamlit run county_siting/dashboard.py --browser.gatherUsageStats false
```

Open `REPORT.html` or `annual_cost_map.html` for standalone offline viewing. Consult `REPORT.md`, `DATA_AUDIT.md`, `DATA_DICTIONARY.md`, `PRESENTATION_OUTLINE.md`, and the run manifest. All original input CSVs and collection notebooks are preserved. No commit, push, publication, or deployment was performed.
