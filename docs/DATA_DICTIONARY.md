# Electricity CSV dictionary

CSV headers are always present, including empty audit and scenario tables. Missing values are empty cells. Read `county_fips` with string dtype: CSV cannot enforce a type. Booleans serialize as True/False. Timestamps use ISO representation with UTC offset; UTC columns serialize with `+00:00`. All numeric price statistics use $/MWh; costs use USD. Output directory is `data/processed/<year>/`.

## Shared county fields

| Field | Definition |
| --- | --- |
| county_fips | Five-digit Census county GEOID; `48` state prefix; join identifier |
| county_name | Census name including County suffix |
| representative_latitude / representative_longitude | Census internal point, decimal degrees; no electrical inference |
| county_reference_vintage | Configured Gazetteer geographic year |
| ercot_coverage_status | inside / outside / partial / unknown, from independent approved coverage evidence |
| mapping_status | single_zone / multiple_zones / unresolved / outside |
| mapping_notes | Coverage notes and unresolved-assignment limitations |
| coverage_source / coverage_vintage / coverage_method | Original independent footprint evidence; blank absent evidence; vintage stored as text |
| selected_load_zone | Only sufficiently supported single-zone assignment; otherwise blank |
| candidate_load_zones | Sorted distinct candidate codes separated by `\|`; blank means none supported |
| mapping_method | Evidence method, or sorted pipe-separated distinct methods at county grain |
| mapping_confidence | high / medium / low at association grain; distinct pipe-separated values at county grain |
| needs_manual_review | True if county baseline remains unresolved, partial, split, stale, or otherwise unsupported |

`county_reference.csv` includes all shared county fields except year; exactly one row for each of 254 counties. Extra candidate/provenance fields aid review. All counties are retained irrespective of ERCOT coverage.

## dam_prices_hourly.csv

Key: `load_zone, interval_start_utc`. Only records with resolvable timestamps enter this table.

| Field | Definition |
| --- | --- |
| operating_date | Source delivery date normalized to YYYY-MM-DD, Central operating day |
| source_hour_ending | Original source HE label as text, normally 01:00–24:00 |
| source_dst_indicator | Original Repeated Hour Flag or DSTFlag; blank if absent; Y is the second repeated hour |
| interval_start_utc / interval_end_utc | Actual elapsed interval endpoints in UTC; one elapsed hour apart |
| interval_start_local / interval_end_local | Endpoints in America/Chicago, including offset |
| load_zone | Discovered `LZ_` settlement point; hubs/nodes excluded |
| price_usd_per_mwh | Parsed finite settlement price; negatives/spikes retained; blank if invalid/conflicting |
| source_file | Relative original path; ZIP member appended after `!` |
| source_sheet | Excel monthly sheet; blank for CSV |
| source_row | Original worksheet/CSV record row including header as row 1 |
| quality_flag | `ok`, `invalid_price`, `conflicting_records`, or semicolon-separated issues |

Rejected rows use `invalid_operating_date`, `invalid_hour_ending`, `unresolved_repeated_hour_flag`, and/or `invalid_or_unresolved_timestamp` and retain this same schema in `unresolved_price_records.csv`. Original raw strings remain in the unmodified raw archive. Conflicting canonical rows identify one source; `conflicting_records.csv` contains all competitors and source locations.

## load_zone_annual_summary.csv

Key: `year, load_zone`. The source-year interval universe is the full Central calendar year, even if a discovered zone has limited observations.

| Field | Definition |
| --- | --- |
| year / load_zone | Delivery calendar year and discovered code |
| expected_interval_count | Count in full-year expected UTC grid (8760 or 8784) |
| observed_interval_count | Unique expected hours with finite price and quality_flag=ok |
| missing_interval_count | Expected count minus usable observed count; includes rejected/conflicting/invalid prices |
| coverage_fraction | Usable count / expected count |
| mean_price_usd_per_mwh / median_price_usd_per_mwh | Arithmetic hourly mean / median of usable observations |
| std_price_usd_per_mwh | Population standard deviation, ddof=0; one valid price gives 0 |
| p05_price_usd_per_mwh / p95_price_usd_per_mwh | Linear-interpolated 5th / 95th percentiles |
| min_price_usd_per_mwh / max_price_usd_per_mwh | Observed usable extremes, no clipping |
| negative_price_hours | Count strictly below zero |
| hours_above_100_usd_per_mwh / hours_above_500_usd_per_mwh | Counts strictly above thresholds; extra config thresholds add parallel fields |
| observed_energy_cost_100mw_usd | Sum of usable price × 100 MW × elapsed duration in hours; blank if no usable observations |
| annual_energy_cost_100mw_usd | Same cost only when every expected interval has a usable price; otherwise blank |
| annual_cost_status | complete / incomplete_no_estimate |

Missing prices never contribute zero to an annual result. These costs describe a wholesale DAM scenario for constant total facility demand. Incomplete-data descriptive statistics refer only to usable observed hours.

## county_load_zone_mapping.csv and evidence inputs

Key: `county_fips, load_zone`. County names are joined from Census with many-to-one validation. Contains `mapping_method`, `mapping_source` (URL/path), `mapping_vintage` (text), `mapping_confidence`, `land_area_share` (blank), `needs_manual_review`, `approved`, `notes`. Candidates are evidence-supported associations, not necessarily approved baseline assignments. `approved` is an explicit human assessment; all other baseline gates must also pass. A pipe-separated county candidate list is not used as a join key.

Editable input: `data/mappings/county_zone_evidence.csv`, same fields minus county_name. `land_area_share` must be empty in this reviewed-crosswalk implementation. No consumption or procurement weights exist. Nonempty area shares require a separate validated polygon workflow and are rejected here.

Independent footprint input: `data/mappings/county_coverage.csv`: county_fips, ercot_coverage_status, coverage_source, coverage_vintage, coverage_method, approved, notes. A zone association cannot establish ERCOT coverage by itself. Evidence fields are required for supplied rows. Approval/review flags in inputs must explicitly be true or false.

## county_electricity_summary.csv

Key: `county_fips, year`, exactly 254 rows per year. All shared county fields plus year and all annual metrics except the redundant load_zone (the selected_load_zone field supplies it). Annual metrics populate only for `single_zone` counties qualifying under the documented gates. Outside, partial, unresolved and multiple-zone counties retain blank baseline metrics. No average is computed across candidates.

## county_zone_scenarios.csv

Key: `county_fips, load_zone, year`. All association fields, coverage and mapping statuses, and annual zone metrics, for candidates of counties without a qualifying baseline. Includes multiple-zone counties and unresolved counties with a supported candidate. It can legitimately have no rows when evidence has not yet established any candidates. Scenarios are conditional alternatives, not a resolved location ranking.

## Review, audit and metadata

- `mapping_review.csv`: reference fields plus zone_evidence and decision_needed. Coverage evidence is in coverage_source; zone evidence is in zone_evidence. One row per county requiring a decision.
- `exact_duplicate_records.csv`: hourly-schema source copies whose operating date, HE, repeat flag, zone and parsed price match; includes every copy before one is retained. Its row count is duplicate-group members, not just excess copies.
- `conflicting_records.csv`: hourly-schema source competitors sharing a UTC key after exact-copy removal. No price averaging or revision precedence.
- `unresolved_price_records.csv`: hourly-schema rows lacking a resolvable UTC start; no fabricated keys.
- `missing_intervals.csv`: load_zone and expected interval_start_utc with no usable price.
- `daily_interval_counts.csv`: load_zone, operating_date, observed_intervals (quality=ok), expected_intervals. Includes all days, even days with zero usable observations.
- `source_inventory.csv`: source_file, sheet, source_rows (including excluded points and other years), selected_year_zone_rows.
- `quality_report.json` / `QUALITY_REPORT.md`: validation results, issue counts, excluded settlement points, mapping counts, uncertainties and interpretation.
- `run_metadata.json`: configuration, Python/pandas/platform versions, mapping input hashes; `input_county_*.csv` preserves editable evidence as used in that run.
- `data/raw/manifest.jsonl`: path, SHA-256, bytes, source_url, reporting_period, file_version, downloaded_at_utc, registered_at_utc and acquisition method. Null metadata mean unknown, not verified. Initial curl entries add download_time_basis. Raw-byte changes after registration fail ingestion.

## Supplemental geography research outputs

`data/processed/geography/2025/county_utility_evidence.csv` has one reported county/utility association (978 rows): Census string FIPS/name, year, utility_id/name, original state/county/short-form label, reported utility/state RTO flags, rto_characteristics_source_rows, rto_characteristics_join, withheld_utility_identity, source and limitations. These RTO flags do not describe county-specific electrical coverage. Repeated NERC-region records use a union of reported RTO flags; anonymous withheld identities cannot establish a cross-table identity match. Missing flags remain unknown.

`county_service_evidence.csv` has 254 county/year rows: reported utility counts/names, utilities_reporting_ercot, utilities_reporting_other_rtos, utilities_without_rto_flags and an explicitly unknown ercot_coverage_status. A utility can participate in multiple RTOs; these counts do not classify a county's full coverage. `proposed_county_zone_evidence.csv` uses the standard mapping-input schema, with medium confidence, needs_manual_review=true, approved=false, and explicit non-exhaustive-candidate notes. `evidence_report.json` records totals and the outstanding action. The three reviewed utility-to-zone identity rules are in `data/mappings/utility_zone_rules.csv`.

`data/processed/geography/pilot_2026/county_station_zone_pilot.csv` is an aggregate current-data pilot, not 2025 county assignments. Fields: county_fips/name, competitive_zone_candidates (pipe-separated alternatives from the bus mapping), possible_noie_zones (station-level alternatives requiring further disambiguation), active_service_rows (count, never an energy or area weight), candidate_set_complete=false, needs_manual_review=true, notes, mapping_snapshot_date and both input source paths. `unmatched_county_labels.csv` retains unmatched county labels and counts; no abbreviation is guessed. `pilot_report.json` records station/county matching coverage and the evidence date mismatch. No service addresses or identifiers are exported.

## Active EIA proxy columns in the main county summary

The active fallback is documented in [EIA_PROXY_METHOD.md](EIA_PROXY_METHOD.md). The main county summary now adds the fields below, with exactly one row per county/year. Its original DAM metrics and mapping statuses retain their original meaning.

| Fields | Definition |
| --- | --- |
| county_ercot_affiliation_proxy | ercot_reported_only / ercot_and_other_reported / other_grid_reported_only / unknown; utility/state evidence, never county boundaries |
| utility_membership_vintage | Selected EIA year |
| reported_utility_count / reported_utility_ids / reported_utility_names | All county-listed utilities; lists sorted and pipe-separated |
| utilities_reporting_ercot / utilities_reporting_other_grid / utilities_without_grid_evidence | Utility affiliation evidence counts; mixed-operator utilities can appear in both positive counts |
| affiliation_evidence_scope | utility_state_affiliations_not_county_electrical_coverage |
| priced_utility_count / priced_utility_ids / priced_utility_fraction | Eligible price candidates and fraction of all listed utilities with usable prices |
| proxy_price_basis | county_reported_utility_industrial_range / texas_industrial_average_fallback |
| proxy_price_min_usd_per_mwh / proxy_price_max_usd_per_mwh | Candidate utility price extrema; both equal the state benchmark when no priced candidates exist |
| proxy_annual_expenditure_min_100mw_usd / proxy_annual_expenditure_max_100mw_usd | Each proxy price endpoint × constant 100 MW × calendar-year hours |
| proxy_annual_energy_mwh_100mw | 876000 in 2025; 878400 in leap years |
| proxy_state_benchmark_usd_per_mwh | Official Texas industrial price from saved EIA Table 2.10, converted cents/kWh × 10 |
| proxy_state_fallback_used | Explicit true only where no eligible utility-price association exists |
| proxy_has_imputed_utility_prices | At least one candidate utility price includes an EIA-imputed component |
| proxy_range_scope | available_utility_candidates_not_exhaustive / statewide_benchmark_single_value |
| proxy_hourly_volatility_available | False; annual retail averages cannot supply hourly volatility |
| proxy_notes / proxy_source_file / proxy_state_benchmark_source_file | Interpretation, original EIA ZIP and saved official benchmark HTML |

`county_electricity_proxy_summary.csv` contains these same keys, names and proxy fields alone. `county_ercot_affiliation_proxy.csv` contains the county keys, affiliation classification, utility counts/IDs, evidence counts and scope.

`county_utility_membership.csv` contains every county/utility source record plus reported RTO/BA lists and boolean utility_reports_ercot, utility_reports_other_grid and utility_affiliation_unknown. Its source fields include year, state, source_county, short_form and source_url.

`utility_industrial_price_proxy.csv` has one eligible utility/state/year price: utility_id/name, industrial_revenue_usd, industrial_sales_mwh, industrial_price_proxy_usd_per_mwh, service_type, source_component_count, source_balancing_authorities, contains_imputed_data, observation_types, source_members/source_rows, source_file, price_basis and limitations. Denominator/revenue cover all reported Texas BA components of that utility. Anonymous or adjustment identities cannot qualify.

`county_utility_price_scenarios.csv` joins each eligible price to reported county membership and adds year, annual_energy_mwh_100mw and annual_expenditure_proxy_100mw_usd. Key: county_fips, utility_id, year. These scenarios do not select suppliers or assign load zones.

`utility_price_eligibility_audit.csv` preserves each Texas sales component's utility_id, source_member/row, BA, part, service type, raw revenue in thousands USD, raw sales MWh, observation_type, and price_eligibility reason. Delivery-only/energy-only records cannot qualify as bundled cost proxies. The current inspected sales file contains Bundled types; separate delivery-company prices are not included.

`PROXY_QUALITY_REPORT.md` and `proxy_quality_report.json` describe completion of the fallback, source hashes, affiliation counts, eligibility/scenario counts, all six state fallbacks and limitations. Completion here means a labeled proxy comparison is available, not that ERCOT footprint/zone mapping has been verified.

## Handoff representativeness flags

`proxy_candidate_coverage_incomplete` is true when prices are unavailable for some county-listed utilities. `proxy_single_priced_utility` is true when exactly one candidate supplies the range endpoints. `proxy_facility_exceeds_all_candidate_industrial_sales` is true when annual facility energy exceeds every priced candidate's reported annual industrial sales; it is false when no candidate exists. This is a source-sample comparison, not a utility capacity assessment. The flags are included in both the main and proxy-only county summaries. They do not remove source values or resolve electrical geography.

`handoff_validation.json` records validation of the actual share file, its SHA-256, row/key coverage, fallbacks, representation counts, arithmetic/source checks and join checks. `SHARE_WITH_TEAMMATES.md` is the accompanying usage guide.
