# Geography research and selected approach

Research date: November 3, 2026. Update November 4, 2026: the user has since supplied ERCOT's response confirming no maintained county/load-zone crosswalk; [response record](ERCOT_RESPONSE.md). The [EIA proxy fallback](EIA_PROXY_METHOD.md) now completes the county cost comparison without waiting.

## Decision

Use **official 2025 EIA-861 county/utility membership plus dated ERCOT utility-to-zone evidence** for supported candidates now. Use ERCOT's **Information Request** portal to obtain an existing complete 2025 crosswalk or the archived electrical mappings needed to finish it. This route provides documented membership evidence without inventing precise GIS boundaries.

A GIS polygon is not required to establish every useful county-zone association. County-wide geographic coverage and the completeness of candidate zones still need independent evidence. The earlier conclusion that no county associations could be populated was too restrictive: the EIA/dated-ERCOT route now supports 14 candidates. It does not justify single-zone baselines.

## Sources evaluated

| Source | What was actually verified | Decision |
| --- | --- | --- |
| [EIA-861 2025 final files](https://www.eia.gov/electricity/data/eia861/) | Downloaded official ZIP; inspected Service_Territory_2025.xlsx/Counties_States and Utility_Data_2025.xlsx/States. 978 Texas county/utility rows, 150 identified utilities, all 254 counties. | Selected as county/utility evidence. Utility/state RTO flags are not county-specific boundaries. |
| [ERCOT 2025 commercial markets presentation](https://www.ercot.com/files/docs/2025/01/27/9-3-commercial-markets-update.pdf) | Downloaded PDF; page 14 identifies Austin Energy/AEN and CPS Energy/CPS in its load-zone legend. The document is for the February 3, 2025 meeting; the URL has a January posting date. | Establishes utility/zone identities for candidate associations, without tracing geometry. |
| [ERCOT December 2025 Lamar memo](https://www.ercot.com/files/docs/2025/12/04/13.2-Non-Opt-In-Entity-NOIE-Load-Zone-Changes-Request-of-Lamar-Electric-Cooperative-REVISED.pdf) | Downloaded and read: Lamar's load is in Rayburn in 2025; proposed transfer to North effective January 1, 2030. Memo says Lamar left the Rayburn G&T group in 2018. | Selected for dated LZ_RAYBN candidate evidence. Current G&T membership is insufficient. |
| [Public TDSP ESI ID Extract, ZP15-612](https://www.ercot.com/mp/data-products/data-product-details?id=ZP15-612) | Official guide and current catalog downloaded. County, power region, status and station code exist; no direct load-zone column. Actual Nueces full snapshot contains 42,421 rows, of which 26,053 are active/ERCOT. | Promising electrical bridge, but public catalog retains only recent snapshots and competitive-retail coverage is incomplete for NOIEs. Need archived 2025 data. |
| [Settlement Points List and Electrical Buses Mapping, NP4-160-SG](https://www.ercot.com/mp/data-products/data-product-details?id=NP4-160-SG) | Actual ZIP contains Settlement_Points and NOIE_Mapping CSVs. 19,517 bus rows; Settlement_Points has the four competitive zones, and separate NOIE_Mapping has entity/bus relationships. | Selected electrical link for historical-data request. Competitive-zone column alone cannot recover all eight zones. |
| [PUCT cooperative GIS layer](https://services6.arcgis.com/N6Lzvtb46cpxThhu/arcgis/rest/services/COOP_DIST/FeatureServer/310) | Actual metadata describes approximate, unofficial boundaries, mixed utility submissions and original Platts source. Fields include RTO, G&T, DATA_SOURCE and DATA_SOURCE_DATE. | Useful corroboration or future geographic screening. No 2025 completeness established; G&T is not settlement zone. No bulk geometry used. |
| [PUCT project 55225](https://interchange.puc.texas.gov/Documents/55225_2_1310788.PDF) | Official July 2023 memo requests utility boundary shapefiles/geodatabases and explicitly calls submitted maps approximations. | Secondary route to footprint evidence. Service territories still need separate zone mapping and dates. |
| [ICF-hosted ERCOT_Load_Zones](https://services3.arcgis.com/fwwoCWVtaahwlvxO/ArcGIS/rest/services/ERCOT_Load_Zones/FeatureServer/7) | Actual attributes contain only Houston/North/South/West. No municipal/cooperative zones; ZONE_NAME is blank. Layer data dates June 2022. A Columbia ArcGIS item created in March 2025 references the same 2022 service. | Rejected as a complete eight-zone crosswalk. A republished item date does not establish a newer boundary vintage. |
| [Official ERCOT image maps](https://www.ercot.com/news/mediakit/maps) | County and zone images inspected. | Corroborating illustrations; no precise boundary shares extracted. |
| Historical ERCOT KML links referenced by older mapping articles | Requests for the documented /content/cdr/static/ercot_boundary.kml and texas_counties.kml returned 404. Current contour page uses rendered images. | Not an available verified download. |
| Third-party county utility directories | A directory's own methods disclose 2018 county/service data under a 2025 utility list and an even-customer allocation method. | Not used; official 2025 EIA files are better. |

## Completed candidate associations

2025 EIA county membership joined to dated ERCOT entity/zone evidence yields:

- **LZ_AEN:** Travis, Williamson (Austin Energy, EIA ID 1015).
- **LZ_CPS:** Atascosa, Bandera, Bexar, Comal, Guadalupe, Kendall, Medina, Wilson (City of San Antonio/CPS Energy, EIA ID 16604).
- **LZ_RAYBN:** Delta, Fannin, Lamar, Red River (Lamar County Electric Cooperative, EIA ID 10649).

These are **14 candidate associations across 14 counties**, not exhaustive county assignments. In particular, the candidate LZ_AEN for Travis does not mean all Travis County is in AEN. Every row is marked medium confidence, unapproved for baseline, and needs manual review. County coverage remains unknown. The main pipeline now emits the corresponding conditional 2025 zone-price scenarios without selecting a baseline.

2025 utility/state RTO participation is kept in a separate evidence table and never promoted to inside/outside/partial county coverage. Repeated utility/state characteristic records are reduced to a union of reported RTO flags, retaining the source-row count. Withheld placeholder identities are excluded from cross-table identity joins. Blank flags remain unknown; they do not imply non-ERCOT service.

## Electrical bridge pilot: verified but dated 2026

The actual November 3, 2026 Nueces full service-point file joins to the current public ERCOT mapping by station code for **all 26,053 active/ERCOT service rows**. Of these, **3,724 have abbreviated, blank or invalid county labels**, which are left for review. Exact full county names support 22,329 service rows in seven counties. They all map to the competitive South zone in this pilot; none intersects a NOIE substation in the supplied map.

This confirms that the two official products can be joined in practice. It does not validate the method for every TDSP or every NOIE. Station-level matching may be ambiguous when multiple zones or NOIE loads share a station; the pilot code preserves these alternatives. Counts measure sampled service rows, not land shares, energy weights or procurement access.

The mapping archive was posted October 28, 2026 with a filename indicating a November 3 model; inner CSV names are dated October 15. These are preserved as separate dates, not treated as a proven 2025 effective vintage. The pilot outputs are under `data/processed/geography/pilot_2026/` and are not imported into 2025 county assignments.

## Reproduce

```sh
.venv/bin/python -m electricity.geography download
.venv/bin/python -m electricity.geography build --apply-candidates
.venv/bin/python -m electricity run --year 2025
.venv/bin/python -m unittest discover -s tests -v
```

`build` uses the included official 2025 ZIP and `data/mappings/utility_zone_rules.csv`. It creates `data/processed/geography/2025/county_utility_evidence.csv` (978 rows), `county_service_evidence.csv` (254 rows), `proposed_county_zone_evidence.csv`, and `evidence_report.json`. `--apply-candidates` adds only absent county/zone pairs and preserves every existing mapping decision. Without that flag it only creates proposals. It does not update independent county coverage evidence.

The pilot can also be reproduced from its included raw inputs:

```sh
.venv/bin/python -m electricity.station_pilot \
  --esiid data/raw/geography/ext.00000203.0000000000000000.20261103.030302607.NUECES_ELEC__FUL.zip \
  --bus-mapping data/raw/geography/RPT.00010008.0000000000000000.20261028.000157588.CIM_Oct_ML4_1_11032026_SP_List_and_EB_Mapping.zip \
  --snapshot-date 2026-11-03 \
  --output-dir data/processed/geography/pilot_2026
```

Only aggregate geographic evidence is exported by the pilot. Original public source files remain unmodified locally with source URLs and checksums in `data/raw/manifest.jsonl`. The saved acquisition catalog records the filename/document-ID pairs. Shell-download times use the file mtime captured during this verified research session.

## Required manual action

ERCOT has responded to the original [data request](ERCOT_DATA_REQUEST.md) that it maintains no county-to-zone crosswalk. Historical public reports are an optional separate request for further electrical-assignment analysis. This replaces asking you to locate or classify 254 counties yourself. The main remaining gap is a **complete, applicable-to-2025 association set plus independent coverage evidence**. Data collection and processing can continue once ERCOT returns files or a verified existing source. No assumption is made that ERCOT maintains or will release the requested exact crosswalk.
