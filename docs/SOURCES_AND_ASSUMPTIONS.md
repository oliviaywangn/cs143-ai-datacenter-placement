# Sources and assumptions

## Verified acquisition and inspection (November 3, 2026)

- [ERCOT Market Prices](https://www.ercot.com/mktinfo/prices) identifies the annual DAM and RTM settlement price products separately from LMPs and ancillary-service prices.
- [Historical DAM Load Zone and Hub Prices, NP4-180-ER](https://www.ercot.com/mp/data-products/data-product-details?id=NP4-180-ER), report type **13060**. Public [MIS catalog](https://www.ercot.com/misapp/GetReports.do?reportTypeId=13060) lists the 2025 archive under **January 2026**, reflecting its posting date rather than delivery year.
- Verified [2025 ZIP download](https://www.ercot.com/misdownload/servlets/mirDownload?mimic_duns=000000000&doclookupId=1177667469): `rpt.00013060.0000000000000000.20260101.084409719.DAMLZHBSPP_2025.zip`. The inner workbook is `rpt.00013060.0000000000000000.DAMLZHBSPP_2025.xlsx` with sheets Jan–Dec. Source columns: `Delivery Date`, `Hour Ending`, `Repeated Hour Flag`, `Settlement Point`, `Settlement Point Price`. Original bytes remain in `data/raw/prices/2025/`.
- Actual 2025 codes: `LZ_AEN`, `LZ_CPS`, `LZ_HOUSTON`, `LZ_LCRA`, `LZ_NORTH`, `LZ_RAYBN`, `LZ_SOUTH`, `LZ_WEST`. Seven `HB_` codes are excluded and counted in the quality report. Codes are discovered from source, not hardcoded into the parser. The annual product contains hubs and zones; no node price is substituted.
- [2025 Census Gazetteer page](https://www.census.gov/geographies/reference-files/2025/geo/gazetter-file.html) and [national county ZIP](https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2025_Gazetteer/2025_Gaz_counties_national.zip). The actual downloaded file is pipe-delimited. Select USPS=TX; GEOID yields 254 string FIPS codes. INTPTLAT/INTPTLONG are Census internal points, used only as representative coordinates, never as county coverage or zone evidence. Geographic vintage 2025 matches the initial price year.

Raw checksums, exact URLs, retrieval dates, reporting periods and filename versions are in `data/raw/manifest.jsonl`. Initial shell-download timestamps were recovered from file modification times immediately after the verified downloads; that basis is explicitly recorded. Subsequent downloader runs record UTC retrieval times directly. For locally supplied files, registration time is not asserted to be download time. Each hourly row identifies the archive, member, sheet and Excel/CSV row. The manifest tracks archive hashes; inner members remain recoverable without extraction.

## Time conventions and evidence

ERCOT defines Central Prevailing Time as the Central standard/daylight time in effect in Austin: [official protocol definition](https://www.ercot.com/files/docs/2021/08/18/June_1__2021_Nodal_Protocols.pdf). The [official report-change notice](https://lists.ercot.com/cgi-bin/wa?A3=1111&B=--_000_B117FDA9B7BC68479362C1197F77D8790950ADCPW0005ercotcom_&E=quoted-printable&L=NOTICE_TRAINING&P=4519&T=text%2Fhtml%3B+charset%3Dus-ascii&XSS=3&header=1) describes repeated-hour flags. ERCOT's [2025 spring-transition notice](https://www.ercot.com/services/comm/mkt_notices/M-A030625-01) also documents dashboard-specific labeling defects; dashboards are not used as price inputs here.

The following interpretation is corroborated directly by the inspected **annual DAM file**, rather than assumed from dashboard behavior:

- HE01–HE24 label the delivery hour starting at local hour HE−1 on the operating date. HE24 ends the next local calendar day.
- March 9, 2025 has HE01, HE02, HE04 through HE24: 23 intervals. HE02 starts at 01:00 CST (07:00 UTC) and ends at 03:00 CDT (08:00 UTC). HE03 is absent. Local end time is calculated after adding one elapsed hour in UTC, not by localizing a nonexistent 02:00 end.
- November 2, 2025 has HE02/N and HE02/Y. N starts at 01:00 CDT (06:00 UTC); Y starts at 01:00 CST (07:00 UTC). The first ends at 01:00 CST and the second at 02:00 CST. These are distinct valid delivery hours.
- `Repeated Hour Flag=Y` identifies the second repeated hour; it does **not** mean every summer hour. The source column is preserved as `source_dst_indicator`. Legacy `DSTFlag` aliases are interpreted under this same repeated-hour convention. Other encodings are quarantined, requiring product-specific evidence before expansion.
- A missing flag is tolerated only for non-ambiguous hours. Missing/unknown flags at repeated hours, Y on ordinary hours, and nonexistent local starts are exported for review with no guessed UTC key.

The expected grid spans local January 1 midnight to the following January 1 midnight, converted to UTC: 8,760 elapsed hourly intervals in 2025, 8,784 in leap years under current Central-time rules. UTC date alone is not the operating date.

## Geography: evidence evaluated, assignments withheld

[ERCOT official maps page](https://www.ercot.com/news/mediakit/maps) provides separate county and load-zone images, both downloaded and visually inspected:

- [County map asset](https://www.ercot.com/files/assets/2022/12/13/ERCOT-Maps_Area-by-county.jpg): URL asset date 2022-12-13; electrical geographic effective date unspecified. Whole-county color fills do not establish inside/partial service boundaries.
- [Load-zone map asset](https://www.ercot.com/files/assets/2023/06/05/ERCOT-Maps_Load-Zone.jpg): URL asset date 2023-06-05; electrical effective date unspecified. Shows eight legend categories and embedded municipal/cooperative territories. The map label “RAYB” does not override the actual source price code `LZ_RAYBN`.

Neither image supplies a dated authoritative county service crosswalk or defensible polygon shares. Image asset dates predate the 2025 prices, but must not be claimed as geographic vintages. We do not interpret a turquoise whole county as proof of complete ERCOT coverage, nor extract precise area shares from map pixels.

Evaluated third-party [ERCOT_Load_Zones FeatureServer](https://services3.arcgis.com/fwwoCWVtaahwlvxO/ArcGIS/rest/services/ERCOT_Load_Zones/FeatureServer) and [item metadata](https://www.arcgis.com/sharing/rest/content/items/d2cbeefd41ad44838e100092ebc010c6?f=pjson). Saved metadata identifies an ICF account, creation/modification in June 2022, and empty description, documentation, attribution, and license fields. The service advertises Albers coordinates. Its extent metadata is in projected coordinates, so it cannot be treated as a geographic coverage assessment without fetching and inspecting geometry. Item dates are not boundary vintages. Provenance and 2025 consistency could not be established; this layer is **not used**. No claim is made that its polygons agree with the official maps.

No complete authoritative machine-readable electrical boundaries/crosswalk were established from these map sources. Follow-up research found official 2025 EIA county/utility data and dated ERCOT documents supporting 14 candidate associations; see [geography research](GEOGRAPHY_RESEARCH.md). All 254 counties still remain `unknown`/`unresolved` for complete coverage/zone assignment; this does not imply they lack ERCOT service. A dated footprint/crosswalk and separate load-zone evidence are required. Reviewed crosswalk input is implemented; automatic GIS overlay is not. Land-area shares remain blank, and nonempty supplied shares are rejected until a separate polygon validation workflow exists. Future overlays should check topology and coverage, distinguish land from water, and use an equal-area projection such as EPSG:5070; they would still be geographic screening, not parcel electrical-service proof.

## Calculations and exclusions

Population standard deviation (`ddof=0`), pandas linear 5th/95th percentiles, arithmetic mean and median of usable hourly prices. Negative prices and spikes are retained; price thresholds use strict `>` comparisons. Costs are `sum(price × 100 MW × elapsed hours)`. A two-hour example at $10/MWh and $20/MWh costs $3,000. Incomplete data produce an observed cost and blank annual cost; zero usable hours produce a blank observed cost, not zero. No annual scaling, imputation, clipping or conflict averaging is performed.

Exact source-record copies are audited before collapsing. Multiple different source records for one zone/UTC key are audited and yield one canonical row with blank price and `conflicting_records`. Source formatting discrepancies that survive normalization are conservatively treated as competing records even when prices agree. Statistics exclude every flagged interval. Timestamp-rejected records remain in a separate table; source files preserve their original strings. A complete set of valid prices can coexist with rejected extra records; the quality report exposes both.

County baseline eligibility requires independent approved `inside` coverage plus exactly one approved, high-confidence zone association with `needs_manual_review=false`, both vintages equal to the selected year. Partial counties never receive baseline metrics. Other candidates remain separate scenario rows. Evidence with another vintage is retained but does not qualify. The independent coverage input is header-only. The zone evidence input now contains 14 non-exhaustive candidate associations from the EIA/dated-ERCOT route, all requiring review and unapproved for baseline metrics. Real-time work is deferred.

## Follow-up geography evidence

The full source evaluation, selected approach, evidence dates, pilot limitations and reproduction commands are in [GEOGRAPHY_RESEARCH.md](GEOGRAPHY_RESEARCH.md). The targeted remaining manual action is in [ERCOT_DATA_REQUEST.md](ERCOT_DATA_REQUEST.md). Initial map-source limitations remain valid; candidate associations can be established without digitizing those images.

## Active fallback as of November 4, 2026

The user has submitted the ERCOT request and authorized the EIA industrial-price fallback while awaiting a response. The main county summary now includes complete proxy cost endpoints and a separately labeled utility-affiliation screen for all 254 counties. The full method, official Table 2.10 state benchmark, eligibility rules, observed/imputed treatment, source units, six state-fallback counties and upgrade path are documented in [EIA_PROXY_METHOD.md](EIA_PROXY_METHOD.md). These annual industrial retail proxies are separate from wholesale DAM expenditure and are never summed with it. The pending request does not block using the proxy comparison.
