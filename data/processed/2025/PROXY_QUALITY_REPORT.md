# EIA county electricity proxy quality report — 2025

Status: complete_proxy_for_county_comparison. Exactly 254 unique county-year rows; no missing proxy cost endpoints.

Utility candidate ranges: 248 counties; statewide fallback: 6 counties.
State fallback counties: Crane County, Fort Bend County, Loving County, Ward County, Wichita County, Winkler County.
Texas industrial benchmark: $63.5/MWh from the saved EIA Table 2.10.

Eligible bundled price utilities: 89; linked price utilities: 70; county/utility scenarios: 596.

Affiliation proxy counts: {"ercot_reported_only": 128, "ercot_and_other_reported": 96, "other_grid_reported_only": 30}.

Historical utility/state industrial average applied to 100 MW constant facility demand. County utility membership does not establish parcel availability, capacity, a quoted tariff, or an ERCOT load zone. Range covers priced candidates only; no utility or county consumption weights.

ERCOT coverage and load-zone fields remain evidence-dependent. Proxy prices are retail industrial averages; DAM metrics remain wholesale hourly scenarios. They must not be added together.

Passed: 254 unique string county FIPS and county-year keys; many-to-one utility price join; unique county-utility-year scenarios; no delivery-only price used as bundled price; reported BA components aggregated before price ratio; no cross-county consumption weights; no definite ERCOT footprint or load zone inferred; all counties have finite proxy cost endpoints.

Imputed EIA components are retained and flagged. Ineligible price records and reasons appear in utility_price_eligibility_audit.csv. State fallback endpoints coincide because one state benchmark is used, not because costs are known precisely.

Representativeness: 210 counties lack prices for some listed utilities; 48 have one priced utility; in 91 counties, annual facility energy exceeds every priced candidate's reported industrial sales. These flags describe proxy limitations; no values are clipped or automatically replaced.