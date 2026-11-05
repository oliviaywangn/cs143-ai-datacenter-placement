# One manual request to close the historical mapping gap

Status: ERCOT has responded, as reported by the user. It does not maintain the requested county-to-load-zone crosswalk; load-zone assignments follow electrical service/substation relationships. See [the response and decision](ERCOT_RESPONSE.md). This document retains the original request for reference; do not resubmit it expecting an existing crosswalk. Historical public report retrieval is optional further analysis. The EIA fallback already supports the current county comparison. No submission was made by Codex.

Verified starting page: https://www.ercot.com/about/contact/inforequest

The page has two distinct links:

- **Information Request** — best first choice for existing county/load-zone records and coverage documentation: https://www.publicportal.ercot.com/csp?catalog_id=0f910a2ac3112200b12d9f2974d3ae3c&id=sc_cat_item&sys_id=c8cb73901be86d10a55a10ad9c4bcbba&sysparm_category=9aa10a2ac3112200b12d9f2974d3aefd
- **Historical Public Report Request** — fallback if ERCOT directs you to request archived public files: https://www.publicportal.ercot.com/csp?id=sc_cat_item&sys_id=8490f7d01ba86d10a55a10ad9c4bcba3&sysparm_category=9aa10a2ac3112200b12d9f2974d3aefd

Use the link on the starting page if a direct form URL changes. The starting-page links were inspected; the portal uses JavaScript and its form fields/sign-in requirements were not verified here. Complete any official sign-in/contact details yourself. No credentials need to be shared with this project.

## Original submitted request (historical record)

**Subject:** Academic research: 2025 Texas county–ERCOT load-zone mapping and coverage evidence

We are students comparing Texas counties as possible locations for a constant 100 MW data center. We have already downloaded the complete 2025 Historical DAM Load Zone and Hub Prices (NP4-180-ER, report type 13060). We need existing records that establish the appropriate geographic interpretation of those prices.

Please provide, or direct us to, any existing county-to-settlement-load-zone crosswalk or documented geographic boundaries applicable during January 1–December 31, 2025. We need all eight price codes: LZ_NORTH, LZ_SOUTH, LZ_WEST, LZ_HOUSTON, LZ_AEN, LZ_CPS, LZ_LCRA, and LZ_RAYBN. Multiple zones per county must be retained. Please include the source, effective dates, known 2025 changes, and limitations. Five-digit county FIPS are preferred; county names are also usable.

Separately, do you maintain existing records classifying Texas counties as wholly within, partly within, or outside ERCOT's electrical service/market footprint? We do not want to assume that a whole-county color fill on a media map proves complete electrical coverage. Please identify how your coverage definition treats counties with both ERCOT and non-ERCOT service.

If no existing county crosswalk is available, could you provide or identify the following existing records as an alternative:

1. Archived FULL TDSP ESI ID Extracts (ZP15-612, report type 203), ideally the last full 2025 snapshot, with its reporting cut-off and any material county/substation changes during 2025. A county–TDSP–power-region–station-code membership list or existing aggregate would suffice in place of individual service-point records.
2. The corresponding 2025 Settlement Points List and Electrical Buses Mapping (NP4-160-SG, report type 10008), including Settlement_Points and NOIE_Mapping, with model effective dates. We have verified that current public versions contain SUBSTATION/SETTLEMENT_LOAD_ZONE and separate NOIE mappings, but cannot assume a 2026 model applied in 2025.
3. Existing county/utility or county/load-zone membership evidence for the municipal/cooperative NOIE zones that the competitive-retail TDSP extract does not cover completely, particularly AEN, CPS, LCRA and RAYBN. Current wholesale cooperative membership is not sufficient: the December 2025 Lamar board memo illustrates that affiliation and settlement-zone assignment can differ.

CSV or XLSX is preferred for tables; original ZIP, GeoJSON, shapefile ZIP or geodatabase is acceptable for existing geographic data. We are not requesting customer identities, service addresses, account identifiers, individual usage, or protected network/security information. We do not need a new custom analysis if an existing report or crosswalk is available. Please tell us about any charge before proceeding with work that incurs a fee.

## When you receive a response

1. Save every original attachment, preserving its filename, under `data/raw/geography/received_2025/`. Save the accompanying source/effective-date explanation as a text or PDF file in that folder as well.
2. Tell Codex which files arrived. Uninspected crosswalks cannot safely be imported with a universal one-line command: field layouts, dates, coverage and completeness must first be checked. That inspection is work Codex can do; you do not need to classify counties yourself.
3. Once the response has been converted into the two existing mapping inputs, resume with:

   ```sh
   .venv/bin/python -m electricity run --year 2025
   .venv/bin/python -m unittest discover -s tests -v
   ```

The public price outputs and 14 supported candidate-zone scenarios already work. Baseline county metrics remain blocked until independent coverage and sufficiently complete zone evidence exist. A response can resolve counties incrementally; split/outside counties will retain appropriate missing baseline metrics.

ERCOT's information-request page states that it endeavors to respond within ten business days; that is not a guarantee that the requested dataset exists, will be released, or will be delivered in ten days. The page also describes possible charges and exceptions. Use the official portal rather than assuming this is a Texas Public Information Act request.
