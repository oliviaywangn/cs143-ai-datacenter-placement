# Electricity data handoff — 2025

Share this guide with county_electricity_summary.csv. The file has 254 Texas counties, one row per county/year, and complete labeled industrial-price proxy endpoints.

## Merge keys

- county_fips: five-digit string Census FIPS, not a county-name join.
- year: integer delivery/data year (2025 in this file).
- County-level teammates' data can use validate="one_to_one". If their dataset has several records per county/year, use validate="many_to_one" with electricity on the right.
- Preserve row counts and inspect unmatched keys. For a county-only dataset, select one electricity year before joining only on county_fips.

## Fields for the current cost comparison

- proxy_price_min_usd_per_mwh, proxy_price_max_usd_per_mwh: extrema of historical utility/state industrial retail averages among priced county-listed utilities.
- proxy_annual_expenditure_min_100mw_usd, proxy_annual_expenditure_max_100mw_usd: each endpoint × constant 100 MW total facility demand × annual hours. Annual energy is 876,000 MWh.
- Keep proxy_price_basis, proxy_state_fallback_used, priced_utility_count, priced_utility_fraction, proxy_has_imputed_utility_prices and all three representativeness flags with the metrics.
- county_ercot_affiliation_proxy describes county-listed utilities' state-level grid affiliations. It does not determine county boundaries, parcel service or a settlement load zone.

## Interpretation and limitations

248 counties use available utility candidates. 6 use the explicit Texas statewide benchmark. Those six rows provide no county-specific price variation; equal endpoints do not imply certainty. The endpoints are candidate scenarios, not statistical confidence intervals or guaranteed offers for a new 100 MW facility.

210 counties have prices for only some listed utilities. 48 have one priced utility. In 91 counties, facility annual energy exceeds every priced candidate's reported industrial sales. The corresponding boolean flags disclose these limitations; the last flag is a sample-size comparison, not a utility capacity assessment. High or low source values have not been clipped.

Do not treat the extrema as measured county tariffs or rank counties as definitively cheap/expensive using them alone. Compare alternative endpoint assumptions and the common statewide benchmark to assess sensitivity. Candidate utilities are not necessarily available to a particular parcel, and industrial classification does not establish a data center's actual tariff class.

The original unprefixed DAM price/cost fields and selected_load_zone are blank where verified electrical assignments are unavailable. These intentional blanks are not zero costs or missing EIA results. Do not fill them with the retail proxies. Annual EIA averages cannot provide hourly volatility/spikes. Never add EIA retail proxy expenditure to DAM wholesale expenditure.

ERCOT told the project it does not maintain a county-to-load-zone crosswalk; zones follow electrical service/substation relationships. Historical reports could support a separate electrical-assignment analysis. No further request is required for this proxy handoff.

## Example join

```python
import pandas as pd

team = pd.read_csv("teammate.csv", dtype={"county_fips": "string"})
power = pd.read_csv("county_electricity_summary.csv", dtype={"county_fips": "string"})
assert team["county_fips"].notna().all()
assert team["county_fips"].str.fullmatch(r"\d{5}").all()
assert not power.duplicated(["county_fips", "year"]).any()
joined = team.merge(power, on=["county_fips", "year"], how="left",
                    validate="many_to_one", suffixes=("", "_electricity"), indicator=True)
assert len(joined) == len(team)
print(joined["_merge"].value_counts())
```

## Provenance and validation

Official sources: EIA-861 2025 county utility memberships and bundled industrial revenue/sales; EIA Electric Power Annual Table 2.10 for the Texas statewide industrial benchmark. Source paths and flags are in the CSV; original inputs/checksums are in the repository. Full methodology: docs/EIA_PROXY_METHOD.md. User-pasted ERCOT correspondence: docs/ERCOT_RESPONSE.md.

handoff_validation.json records the audited CSV SHA-256, source integrity, cost arithmetic, Census keys, scenario consistency and row-preserving joins. Re-run `.venv/bin/python scripts/validate_handoff.py 2025` after rebuilding the pipeline. Matching checksum: add9fe673d6bd6be585a4bc4ccc83797b32a381787c5ba127f0decd0c9c7f8ff.
