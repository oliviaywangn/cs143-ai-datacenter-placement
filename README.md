# Texas data center placement: electricity

The pipeline now produces a **merge-ready electricity comparison for all 254 Texas counties** using official 2025 EIA utility memberships and industrial-price proxies. The main file is [county_electricity_summary.csv](data/processed/2025/county_electricity_summary.csv); join on string `county_fips` and `year`.

**Use `proxy_price_min_usd_per_mwh`, `proxy_price_max_usd_per_mwh`, `proxy_annual_expenditure_min_100mw_usd`, and `proxy_annual_expenditure_max_100mw_usd` for the current comparison.** There are no missing endpoints: 248 counties have ranges across listed utilities with usable industrial prices; six use the explicit Texas industrial benchmark, $63.50/MWh. State fallback is flagged in `proxy_state_fallback_used`. These are historical industrial retail averages applied to constant 100 MW total facility demand, including overhead; they do not establish a parcel's available tariff, capacity, or a 100 MW contract quote.

The proxy ranges preserve all eligible source values; `proxy_candidate_coverage_incomplete`, `proxy_single_priced_utility`, and `proxy_facility_exceeds_all_candidate_industrial_sales` flag limited coverage or small historical industrial samples. Equal endpoints do not imply certainty, and candidate extrema are not confidence bounds.

`county_ercot_affiliation_proxy` records whether county-listed utilities report ERCOT, other grids, or both at utility/state level. It is an affiliation screen, not a definitive county footprint or load-zone assignment. Verified `ercot_coverage_status`, `mapping_status`, and `selected_load_zone` remain evidence-dependent. ERCOT has confirmed it does not maintain a county-to-load-zone crosswalk. Historical electrical reports could support a separate assignment analysis; they do not block the selected EIA comparison. See [the response and decision](docs/ERCOT_RESPONSE.md).

The separate DAM dataset contains 70,080 hourly observations across eight zones with complete 2025 coverage. Its price/cost columns describe wholesale energy expenditure under a day-ahead scenario; delivery charges and retail terms are not modeled there. Fourteen supported county-zone candidates have conditional DAM scenarios. **Do not add retail proxy expenditure to DAM wholesale expenditure.** [Proxy quality report](data/processed/2025/PROXY_QUALITY_REPORT.md) · [Full quality report](data/processed/2025/QUALITY_REPORT.md) · [Proxy methodology](docs/EIA_PROXY_METHOD.md)

## Reproduce offline

Run from the repository root with Python 3.11 or newer (tested with Python 3.14.5):

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-lock.txt
.venv/bin/python -m electricity run --config config.json
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python scripts/verify_2025_source.py
.venv/bin/python scripts/verify_proxy_source.py
.venv/bin/python scripts/validate_handoff.py
```

The original ERCOT archive, Census Gazetteer, EIA-861 ZIP, and saved EIA state-price table are included under `data/raw/`; no network is needed after installing dependencies. `requirements.txt` specifies direct dependencies; `requirements-lock.txt` captures the full tested environment. No GIS dependency is required.

The source-verification commands independently check the included 2025 workbooks. The DAM check uses openpyxl and decimal arithmetic, without importing pipeline cleaning code. It verifies all eight annual costs to the cent and the 23/25-hour transition days. It is specific to the included 2025 snapshot.

## Advance county mapping

Official 2025 EIA county/utility data and dated ERCOT entity/zone evidence now support 14 candidate associations. The processing code and full source assessment are in [geography research](docs/GEOGRAPHY_RESEARCH.md). Reproduce them with:

```sh
.venv/bin/python -m electricity.geography build --apply-candidates
.venv/bin/python -m electricity run --year 2025
```

The new evidence tables cover all 254 counties and contain 978 county/utility records. Candidates generate scenarios and remain unapproved for baseline metrics. ERCOT has replied that no county-to-load-zone crosswalk is maintained; historical report retrieval is optional further work. [Request details](docs/ERCOT_DATA_REQUEST.md) are retained for the later upgrade. The EIA fallback needs no further manual mapping work. Share the main CSV with [SHARE_WITH_TEAMMATES.md](data/processed/2025/SHARE_WITH_TEAMMATES.md); [handoff_validation.json](data/processed/2025/handoff_validation.json) records the audited file checksum and checks.

## Acquire or supply another year

```sh
.venv/bin/python -m electricity download --year 2025
.venv/bin/python -m electricity run --year 2025
```

`download` discovers `DAMLZHBSPP_<year>.zip` in ERCOT report type 13060, preserves all listed versions and the discovery page, and downloads the configured Census vintage. With `eia_proxy.enabled=true`, it also obtains the matching EIA-861 ZIP and state-price table. It makes at most two attempts per request by default (maximum three). It skips existing files after checking registered checksums. Never overwrite a registered raw file: save revisions under their original distinct filenames. Conflicting versions produce audit records and missing canonical prices, not an automatic choice of version.

To process local files, save the original ZIP, XLSX, or CSV under `data/raw/prices/<year>/`, preserving filenames, then run `run --year <year>`. The parser accepts the inspected monthly workbook schema and equivalent long CSVs. It rejects unrecognized schemas. Do not put both an archive and its extracted workbook in that folder unless you intend to audit exact duplicate copies. No live API account is required for the verified public 2025 archive. Locally supplied files receive checksums and registration times; unknown download dates/URLs stay null instead of being invented.

`--year` changes delivery year and year-specific paths. County geography remains the explicit `county_vintage` in [config.json](config.json); change both that value and `county_gazetteer` to select another Gazetteer. Evidence vintages must match the price year before baseline county assignment; other vintages remain review items. Required spike thresholds 100 and 500 can be supplemented with additional numeric thresholds. Cost columns are fixed to 100 MW; changing `facility_mw` is rejected to prevent mislabeled results. No incomplete-year DAM estimation option is enabled. EIA proxy inputs must match the requested year; the current state-price table contains only two years, so older runs require a matching saved archived table. Set `eia_proxy.enabled=false` to generate only the original DAM and verified-mapping outputs.

## Outputs

All outputs are in `data/processed/<year>/`:

| File | Grain and purpose |
| --- | --- |
| `county_reference.csv` | 254 counties; string FIPS, Census internal point, independent coverage and mapping status |
| `dam_prices_hourly.csv` | One row per load zone and resolved UTC delivery hour |
| `load_zone_annual_summary.csv` | One zone/year; coverage, population volatility, price tails and facility costs |
| `county_load_zone_mapping.csv` | One evidence-supported candidate county/zone association |
| `county_electricity_summary.csv` | 254 county/year rows; complete EIA proxy ranges and affiliation screen, alongside evidence-dependent DAM fields |
| `county_electricity_proxy_summary.csv` | EIA-only county summary with all 254 price/cost ranges |
| `county_ercot_affiliation_proxy.csv` | 254 county/year utility-affiliation screens; no footprint/zone inferred |
| `county_utility_membership.csv` | All 978 county/utility links with reported RTO/BA evidence |
| `utility_industrial_price_proxy.csv` | Usable bundled utility/state industrial averages, with observed/imputed flags |
| `county_utility_price_scenarios.csv` | 596 eligible county/utility/year proxy scenarios |
| `utility_price_eligibility_audit.csv` | Source components and reasons for price inclusion/exclusion |
| `PROXY_QUALITY_REPORT.md`, `proxy_quality_report.json` | Complete fallback coverage, six statewide fallbacks and limitations |
| `county_zone_scenarios.csv` | Candidate county/zone/year metrics for split or unresolved mappings; never averaged |
| `mapping_review.csv` | Counties needing review, candidate zones, evidence and the decision required |
| `exact_duplicate_records.csv` | Every copy of duplicated source records, including the retained copy |
| `conflicting_records.csv` | All competing records for a UTC key; canonical price is blank |
| `unresolved_price_records.csv` | Invalid or ambiguous timestamps, preserved outside canonical hourly keys |
| `missing_intervals.csv` | Expected UTC hours without a usable price, by zone |
| `daily_interval_counts.csv` | Observed and expected daily counts, including 23/25-hour days |
| `source_inventory.csv` | Source file/member, monthly sheet and row counts |
| `QUALITY_REPORT.md`, `quality_report.json` | Coverage, validations, limitations and mapping counts |
| `run_metadata.json`, `input_county_*.csv` | Configuration, versions, mapping input hashes and copies |

[Data dictionary](docs/DATA_DICTIONARY.md) · [Sources and assumptions](docs/SOURCES_AND_ASSUMPTIONS.md) · [Manual steps](MANUAL_STEPS.md)

## Join to teammates' data

Always read FIPS as text. For a table with county/year rows:

```python
import pandas as pd

teammate = pd.read_csv("teammate.csv", dtype={"county_fips": "string"})
electricity = pd.read_csv(
    "data/processed/2025/county_electricity_summary.csv",
    dtype={"county_fips": "string"},
)
# Keep source/basis flags with the proxy costs when sharing results.
columns = ["county_fips", "year", "county_ercot_affiliation_proxy",
           "proxy_price_basis", "proxy_state_fallback_used",
           "proxy_price_min_usd_per_mwh", "proxy_price_max_usd_per_mwh",
           "proxy_annual_expenditure_min_100mw_usd",
           "proxy_annual_expenditure_max_100mw_usd"]
joined = teammate.merge(
    electricity[columns], on=["county_fips", "year"], how="left", validate="many_to_one"
)
assert len(joined) == len(teammate)
```

For county-only data, first select one electricity year and join on `county_fips` alone. Blank ERCOT costs mean missing/unsupported, not free electricity. A runnable join example is in [examples/join_counties.py](examples/join_counties.py).

Real-time prices are intentionally deferred until county evidence is resolved; no day-ahead and real-time expenditure estimates are combined.
