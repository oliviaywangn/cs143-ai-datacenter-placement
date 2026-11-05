# EIA fallback for county electricity comparison

This is the active comparison method following ERCOT's response that it does not maintain a county-to-load-zone crosswalk; [response record](ERCOT_RESPONSE.md). No additional manual mapping is needed to reproduce it. The output covers all 254 Texas counties, including counties with non-ERCOT utilities.

## Files to use

`data/processed/2025/county_electricity_summary.csv` is the main merge file: exactly one row per string county_fips and integer year. The EIA proxy columns are appended to the original evidence-dependent ERCOT fields. Use these populated columns for the current comparison:

- `proxy_price_min_usd_per_mwh` and `proxy_price_max_usd_per_mwh`
- `proxy_annual_expenditure_min_100mw_usd` and `proxy_annual_expenditure_max_100mw_usd`
- `proxy_price_basis`, `proxy_state_fallback_used`, `priced_utility_count`, `priced_utility_fraction`
- `county_ercot_affiliation_proxy`, retaining `affiliation_evidence_scope` and `utilities_without_grid_evidence`

`county_electricity_proxy_summary.csv` contains just the EIA summary. `county_utility_price_scenarios.csv` preserves every priced county/utility alternative (596 rows). There is no automatically selected supplier or county consumption-weighted average.

## Official sources and actual parsing

The included [2025 EIA-861 ZIP](https://www.eia.gov/electricity/data/eia861/zip/f8612025.zip) is preserved under `data/raw/geography/f8612025.zip`. The [official detailed-data page](https://www.eia.gov/electricity/data/eia861/) documents the source files.

- `Service_Territory_2025.xlsx`, `Counties_States`: 978 Texas county/utility records, 150 distinct utility identifiers, all 254 counties. County names are normalized for spaces/punctuation and matched exactly to Census names/FIPS; no fuzzy assignment is made.
- `Sales_Ult_Cust_2025.xlsx`, `States`: actual three-row headers identify industrial revenue in **thousand dollars**, sales in **MWh**, and customer counts. The parser checks the sector labels and units before reading. Prices use only rows explicitly reporting **Bundled** service. Parts A and D occur in the inspected Texas file; delivery-only revenue is not treated as a bundled price. Duplicate named utility/state/BA/part/service keys fail processing.
- `Utility_Data_2025.xlsx`, `States`: reported utility/state RTO participation. `Sales_Ult_Cust`, `Delivery_Companies`, and `Short_Form` supply additional utility/state balancing-authority evidence. Delivery and short-form data are used only for affiliation membership here, not sector price calculations.
- [Electric Power Annual, Table 2.10](https://www.eia.gov/electricity/annual/table.php?t=epa_02_10.html): saved unmodified as `data/raw/geography/epa_02_10_2025.html`. The parser checks table identity, units and requested year. Texas industrial average in 2025 is **6.35 cents/kWh = $63.50/MWh**. This published statewide benchmark is not calculated by averaging the county candidates.

The state table is a changing URL. The saved source and its checksum identify the snapshot used. The current table includes 2025 and 2024; it must not be silently used for another year. Raw file hashes and source URLs are recorded in `data/raw/manifest.jsonl`, with the proxy input hashes also recorded in `proxy_quality_report.json`. The state HTML retrieval time uses its mtime immediately following the verified download on November 4, 2026.

## Price calculation and eligibility

For each identified utility, Texas, year:

```
industrial_price_proxy_usd_per_mwh
    = 1000 × sum(reported industrial revenue in thousand USD)
           / sum(reported industrial sales in MWh)
```

Reported BA components are summed before dividing. Component prices are not averaged. The ratio describes the utility's Texas industrial customer mix across its reported BA components; there is no county-specific split.

Exclude anonymous/withheld identities and state adjustments (IDs 88888/99999), non-bundled service, non-finite/unparseable components, negative components, and utilities without positive total industrial revenue and sales. A missing component excludes the entire utility from price eligibility, rather than silently deriving an average from an incomplete subset. Zero/zero components can coexist with other valid components. Every source component and eligibility reason is exported to `utility_price_eligibility_audit.csv`; nothing is clipped or filled at the raw utility level.

Imputed EIA components are retained with `contains_imputed_data=true` and their observed/imputed codes. This is source imputation, not an imputation performed by this pipeline. The resulting 2025 price file has 89 eligible utility/state averages; 70 match county membership records. The earlier exploratory count of 91 positive industrial utility identifiers included anonymous/adjustment identifiers that are now excluded. The remaining eligible utility averages without county membership are not geographically assigned.

## County ranges and statewide fallback

For the 248 counties with at least one priced member utility, use the minimum and maximum of those eligible utility/state averages as separate scenarios. The candidate set is partial: other listed utilities may lack usable industrial prices. `priced_utility_count` and `priced_utility_fraction` expose that limitation. Neither endpoint is a guaranteed available offer, a statistical confidence bound, or proof that any parcel can choose the supplier. No land, customer-count, consumption or procurement weights are inferred.

Six counties have no eligible utility-price association: **Crane, Fort Bend, Loving, Ward, Wichita and Winkler**. Both endpoints are set to the published $63.50/MWh state benchmark, with `proxy_state_fallback_used=true` and `proxy_price_basis=texas_industrial_average_fallback`. Equal endpoints mean that one benchmark is used; they do not mean the county's cost is known precisely. These six rows provide no county-specific price variation. Their actual utility memberships are preserved.

Annual energy is constant **100 MW total facility demand** times the elapsed hours in the selected calendar year: **876,000 MWh in 2025**, 878,400 MWh in a leap year. Multiply each price endpoint by this annual energy. The statewide 2025 proxy expenditure is **$55,626,000**. A simple known check is $10/MWh × 876,000 MWh = $8,760,000.

These annual historical industrial retail proxies do not provide hourly prices, volatility, negative-price hours or wholesale spikes. Such metrics remain available only in the separate DAM results. Do not add the two expenditure estimates.

## County-to-ERCOT affiliation proxy

`county_ercot_affiliation_proxy` summarizes the affiliations of the utility/state records associated with each county:

| Value | Exact meaning |
| --- | --- |
| ercot_reported_only | At least one county-listed utility reports ERCOT or BA ERCO; no listed utility has positive evidence of another grid |
| ercot_and_other_reported | County-listed utility/state evidence includes ERCOT and at least one other grid; a single utility can report both |
| other_grid_reported_only | Positive evidence exists for another grid, with no positive ERCOT evidence among listed utilities |
| unknown | No usable positive grid-affiliation evidence among county-listed utilities |

2025 counts: **128 / 96 / 30 / 0**, respectively. Utility/state RTO flags and BA codes are unioned as evidence, not treated as parcel/county-specific geography. `utilities_without_grid_evidence` exposes unmatched or unreported affiliations; absence of a flag does not prove absence of service. Anonymous placeholder IDs never connect separate records. Generic `Other` RTO participation alone does not establish a named non-ERCOT grid. An EIA BA code other than ERCO supplies other-grid evidence, with recognized unknown placeholders excluded.

**These values do not establish inside/outside/partial geographic coverage or a settlement load zone.** Consequently `ercot_coverage_status`, `mapping_status`, `selected_load_zone` and the original unprefixed DAM metrics retain their original evidence requirements. They are not filled with retail prices or inferred zone codes. The county affiliation proxy has its own CSV for safe use independent of the original mapping schema.

## Reproduction and later upgrade

```sh
.venv/bin/python -m electricity run --year 2025
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python scripts/verify_proxy_source.py
```

The ordinary run now builds the proxy automatically; all sources needed for the included year are local. `download` also obtains EIA inputs when `eia_proxy.enabled=true`. Another year requires matching EIA source ZIP and an official state-price HTML table containing that year; configure their paths in `config.json`.

If historical electrical reports are obtained later, inspect those files and update the independent mapping inputs. ERCOT has already replied that it does not maintain a county crosswalk. Running the pipeline can then populate supported DAM county metrics alongside these proxy columns. Set `eia_proxy.enabled=false` to omit the fallback from new main summary outputs. No price-parser changes are needed to replace the geography evidence.

## Additional handoff audit

The main CSV now includes three explicit representativeness flags:

- `proxy_candidate_coverage_incomplete`: priced_utility_count is smaller than reported_utility_count (also true for state-fallback counties).
- `proxy_single_priced_utility`: exactly one priced candidate supplies both range endpoints.
- `proxy_facility_exceeds_all_candidate_industrial_sales`: at least one candidate exists and 100 MW annual facility energy exceeds the reported industrial sales of every priced candidate. This compares the proposed facility with the source sample; it does not measure utility supply capacity. False for state fallbacks because no candidate sample exists.

Some reported prices are high because the historical industrial sample is small. For example, Fannin County Electric Coop reports $197,000 over 363 MWh, producing about $542.70/MWh; it is Lamar County's sole priced candidate in this dataset. These values are preserved and flagged. They must not be presented as a confirmed 100 MW offer or a definitive county cost ranking. Use the statewide benchmark as a common sensitivity scenario and retain the source coverage flags when comparing counties.

Run `scripts/validate_handoff.py` after rebuilding to validate the actual CSV against Census IDs, utility scenarios, annual cost arithmetic, state fallbacks, representativeness flags and raw checksums. It exercises both one-to-one and many-to-one joins and writes `handoff_validation.json` with the main CSV's SHA-256. Share the CSV with `SHARE_WITH_TEAMMATES.md` from the same output folder.
