# Manual steps

**No manual action is needed for the current EIA fallback analysis.** `county_electricity_summary.csv` has all 254 counties and complete, labeled industrial price/expenditure ranges: 248 counties use utility candidates and six use the Texas statewide benchmark. Use the `proxy_*` columns and retain their basis/fallback flags. See [EIA proxy methodology](docs/EIA_PROXY_METHOD.md) and `data/processed/2025/PROXY_QUALITY_REPORT.md`.

ERCOT has replied that it does not maintain a county-to-load-zone crosswalk; see [the supplied response](docs/ERCOT_RESPONSE.md). Reconstructing electrical assignments from historical reports is an optional further analysis. Do not resubmit the original crosswalk request merely to reproduce the current outputs. The 254-row `mapping_review.csv` concerns verified ERCOT assignments, not readiness of the proxy comparison.

If you separately obtain historical reports, save original files under `data/raw/geography/received_2025/`, preserving filenames and the effective-date explanation. Tell Codex their paths for inspection and import. [Request details](docs/ERCOT_DATA_REQUEST.md) and [research findings](docs/GEOGRAPHY_RESEARCH.md) are retained for that step.

## 1. Future verified ERCOT geography (not required for the EIA fallback)

1. Exact reference page: https://www.ercot.com/news/mediakit/maps. Reports: **ERCOT County Map** and **ERCOT Load Zone Map**. Both images were downloaded and visually inspected in this implementation; original copies are in `data/raw/evidence/`.
2. There is no year filter or shapefile download exposed in the inspected page. The page displays **Download Image** controls beside the named maps. If downloading fresh reference images, use those controls and save the original JPG filenames in `data/raw/evidence/`. Preserve originals; never trace precise boundary shares from them. These controls and image links were verified; a 2025 geographic effective date was not.
3. Obtain independent dated coverage evidence and load-zone crosswalks/polygons applicable to **2025**. The official contact page is https://www.ercot.com/about/contact and the information-request page is https://www.ercot.com/about/contact/inforequest (use the contact page to locate the current request form if the latter redirects). Asking ERCOT for machine-readable county/market coverage and separate load-zone boundaries/crosswalks is a proposed manual research step, **not a verified downloadable product or a verified form submission**. Ask for source lineage, effective dates, treatment of split counties, municipal/cooperative zones, and limits of using the result for service screening. No request has been sent on your behalf.
4. Save any received CSV crosswalk or original GIS ZIP/GeoJSON and its metadata in `data/raw/evidence/`, preserving original names. A GIS layer must be reviewed for provenance, effective vintage, topology, coverage and consistency with both official maps before use. The ICF-hosted ArcGIS layer evaluated here is not approved; see `docs/SOURCES_AND_ASSUMPTIONS.md`.
5. Record coverage decisions independently in `data/mappings/county_coverage.csv`, keeping its header. One row per supported county, with five-digit string FIPS, `inside/outside/partial/unknown`, source URL or evidence path, `coverage_vintage=2025`, method, explicit `approved=true/false`, and limitations in notes. Do not turn whole-county map coloring into proof of complete electrical coverage. Unknown evidence stays unknown.
6. Record every supported candidate county-zone association separately in `data/mappings/county_zone_evidence.csv`. Use the exact discovered `LZ_` codes, method, evidence URL/path, `mapping_vintage=2025`, `high/medium/low` confidence, explicit boolean approval and manual-review flags, and notes. For split counties add multiple rows. Leave `land_area_share` empty: this implementation does not validate polygon shares. Do not put a hub code in this table. Do not mark one zone approved just to obtain complete-looking metrics.
7. Preserve original evidence filenames. The two editable crosswalks have fixed configured names; their snapshots and hashes are saved per processing run. Source/assumption notes should explain human decisions and any vintage mismatch. An approved single-zone county must have independent approved inside coverage, high confidence, no review flag and matching year vintages. Partial counties never receive baseline metrics.
8. Resume exactly:

   ```sh
   .venv/bin/python -m electricity run --config config.json --year 2025
   .venv/bin/python -m unittest discover -s tests -v
   ```

**Already completed:** original price acquisition, hourly cleaning, all eight annual zone summaries, 254-county reference and join table, audit reports, and review CSV. **Pending ERCOT evidence:** definitive county footprint classification, baseline DAM prices/costs and complete load-zone candidate sets. The current EIA proxy price/cost comparison is fully populated and does not depend on these. Fourteen non-exhaustive candidate scenarios are already populated. Baselines populate as individual counties qualify; split counties receive separate scenarios. Empty scenarios are not evidence that all counties are single-zone.

## 2. Price download fallback (only if obtaining another year or automatic access fails)

Verified exact product page: https://www.ercot.com/mp/data-products/data-product-details?id=NP4-180-ER — **Historical DAM Load Zone and Hub Prices (NP4-180-ER)**, report type 13060. The verified legacy public listing is https://www.ercot.com/misapp/GetReports.do?reportTypeId=13060.

For delivery year 2025, the inspected listing contains:

- Expand **January 2026**, then locate `rpt.00013060.0000000000000000.20260101.084409719.DAMLZHBSPP_2025.zip`.
- Select **zip** in the **Other** column. The exact verified download is https://www.ercot.com/misdownload/servlets/mirDownload?mimic_duns=000000000&doclookupId=1177667469.
- Save the original ZIP to `data/raw/prices/2025/`, **preserving its original filename**. Do not convert it to load data, raw LMPs or ancillary-service prices. Do not save an access-denied HTML page with a ZIP extension.
- Resume with `.venv/bin/python -m electricity run --config config.json --year 2025`.

For another year, select the archive with `DAMLZHBSPP_<year>` in its filename; the posting section may be in the following year. The 2025 listing/buttons were verified. Future year placement and modern product-page history filters are inferred and may change; no unverified filter/button names are asserted here. Stop after the bounded automated retry failure, use the public listing manually, and preserve the source URL and actual download date alongside the archive. Locally supplied unknown metadata are explicitly null in the manifest.

If the public product requires an account in your environment, follow ERCOT's official account/API guidance linked from https://www.ercot.com/services/mdt/data-portal. Account setup was **not needed or tested** for the downloaded 2025 ZIP. Use the official site's registration flow locally; never share passwords, API secrets or credentials in chat. The ingestion path accepts local downloads without account integration.

**Blocked without prices:** hourly and zone summary outputs and any county scenario metrics for that year. The included 2025 outputs remain available. County mapping review and source research can proceed independently.

## 3. Census reference fallback

Exact page: https://www.census.gov/geographies/reference-files/2025/geo/gazetter-file.html. Product: **2025 National Counties Gazetteer File**. Under **Counties**, select **Download the National Counties Gazetteer File** (national ZIP, no date filter). Verified direct ZIP: https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2025_Gazetteer/2025_Gaz_counties_national.zip.

Save to `data/raw/reference/2025_Gaz_counties_national.zip`, preserving the filename and original ZIP. Resume with `.venv/bin/python -m electricity run --config config.json --year 2025`. The included Census file has already been verified to contain exactly 254 Texas counties. Without this file, county outputs are blocked; existing 2025 results remain available, and price-source research can continue. For another geographic vintage, update both `county_vintage` and `county_gazetteer` in config before downloading.
