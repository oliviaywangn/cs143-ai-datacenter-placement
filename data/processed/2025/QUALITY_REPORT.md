# Electricity quality report — 2025

Wholesale energy expenditure under a day-ahead price scenario; 100 MW constant total facility demand, including overhead. Not a delivered bill.

Status: complete_proxy_analysis_ercot_assignments_unresolved. 70,080 hourly load-zone records across 8 discovered zones.
Missing priced intervals: 0; duplicate source copies: 0; conflicting source records: 0; unresolved timestamps: 0.

Passed: 254 unique string Texas FIPS; one county-year row per county; unique zone/UTC interval keys; load zones separate from hubs/nodes; resolved keys within expected delivery-year grid; one elapsed hour per DAM interval; mapping zones exist in selected year; no outside/unresolved baseline metrics; county joins validated many-to-one.

## County mapping status

- single_zone: 0
- multiple_zones: 0
- unresolved: 254
- outside: 0

Counties requiring review: 254. See mapping_review.csv and MANUAL_STEPS.md. Empty candidate tables mean no supported associations have been supplied, not that counties are outside ERCOT.

Evidence-supported candidate associations: 14 across 14 counties. Candidate lists may be incomplete; see mapping notes. A candidate does not qualify a county for baseline prices.

## Annual coverage

load_zone,expected_interval_count,observed_interval_count,missing_interval_count,annual_cost_status
LZ_AEN,8760,8760,0,complete
LZ_CPS,8760,8760,0,complete
LZ_HOUSTON,8760,8760,0,complete
LZ_LCRA,8760,8760,0,complete
LZ_NORTH,8760,8760,0,complete
LZ_RAYBN,8760,8760,0,complete
LZ_SOUTH,8760,8760,0,complete
LZ_WEST,8760,8760,0,complete

## Uncertainties

- ERCOT reports no maintained county/load-zone crosswalk (user-provided correspondence in docs/ERCOT_RESPONSE.md). Complete service/substation electrical assignments have not been reconstructed.
- Geographic screening never proves service to an individual parcel.
- Downloaded archive is a snapshot; no claim of future correction finality.

Population standard deviation (ddof=0); no annualization of incomplete data; no clipping or imputation. Duplicate/conflict/quarantine CSVs retain audit evidence. Source metadata/checksums: data/raw/manifest.jsonl.

## County comparison fallback

All 254 county rows have labeled EIA industrial proxy price and annual expenditure endpoints. 248 counties use utility candidate ranges; 6 use the statewide industrial benchmark.

Use proxy_* cost columns for the current merge. county_ercot_affiliation_proxy reports utility affiliations and does not establish county electrical boundaries or settlement zones. Pending ERCOT mapping review does not block the proxy comparison.

See PROXY_QUALITY_REPORT.md and county_utility_price_scenarios.csv. Proxy retail expenditure and wholesale DAM expenditure describe different scenarios; do not add them.
