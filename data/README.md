# Data

All team CSVs share a **`county_fips`** column: a 5-digit, zero-padded string
(state `48` + 3-digit county code). Read it as a string so the merge key is kept,
e.g. `pd.read_csv(path, dtype={"county_fips": str})`.

## `county_geo_landcost_tx.csv`

One row per Texas county (254 rows). Built by
`python scripts/build_county_geo_landcost.py` (standard library only; set
`NASS_API_KEY` to use the faster Quick Stats API instead of the bulk file).

| column | meaning |
|---|---|
| `county_fips` | 5-digit county FIPS (merge key) |
| `county_name`, `state_abbr` | e.g. `Anderson County`, `TX` |
| `land_area_sqmi`, `water_area_sqmi` | land / water area, square miles |
| `latitude`, `longitude` | Census internal point of the county |
| `geography_year` | Gazetteer vintage (2024) |
| `ag_land_bldg_value_per_acre_usd` | estimated market value of agricultural land and buildings, average $/acre (use this one in models) |
| `land_value_year` | Census of Agriculture year (2022) |
| `land_value_raw` | value exactly as NASS publishes it, including codes such as `(D)` |
| `land_value_missing` | 1 if no usable numeric value |
| `land_value_suppressed` | 1 if NASS withheld the value (`(D)`/`(S)`) |
| `land_value_source` | source note |

In the 2022 data every Texas county has a value, so both flags are 0; the
columns are kept so the schema stays stable for other years or states.
Range: $950 to $15,245 per acre, median $2,789.

### Sources
- U.S. Census Bureau, 2024 Gazetteer Files, Counties:
  https://www.census.gov/geographies/reference-files/time-series/geo/gazetteer-files.html
- USDA NASS, 2022 Census of Agriculture, Quick Stats item
  `AG LAND, INCL BUILDINGS - ASSET VALUE, MEASURED IN $ / ACRE` (domain TOTAL, county level):
  https://quickstats.nass.usda.gov/ (bulk file
  https://www.nass.usda.gov/sites/default/files/datasets/qs.census2022.txt.gz)

The ERCOT prices page (https://www.ercot.com/mktinfo/prices) is electricity
price data and is not used for this table.

## `county_landcost_panel_tx.csv`

One row per Texas county per year, 2002–2025 (254 × 24 = 6,096 rows). Merge on
`county_fips` **and** `year`. Built by `python scripts/run_land_panel.py`, which
asks for a free USDA Quick Stats API key (https://quickstats.nass.usda.gov/api)
and then runs `scripts/build_county_landcost_panel.py`.

| column | meaning |
|---|---|
| `county_fips`, `county_name`, `year` | keys |
| `ag_land_bldg_value_per_acre_usd` | county value of ag land and buildings, $/acre |
| `tx_state_value_per_acre_usd` | Texas statewide value that year (USDA annual Land Values survey) |
| `county_to_state_ratio` | county value ÷ state value |
| `method` | `census` (direct county number), `interpolated`, or `extrapolated` |
| `is_interpolated` | 1 for every value that is not a direct census number |
| `prev_census_year`, `next_census_year` | census years used as anchors |
| `census_value_raw` | NASS value as published, census years only |

How values are made:
- **Census years** (2002, 2007, 2012, 2017, 2022): the county's own Census of
  Agriculture value. All 254 counties have a value in every census year.
- **Years in between:** the county/state ratio is interpolated linearly between
  the two census years and multiplied by that year's statewide value.
- **2023–2025:** the 2022 ratio is held fixed and multiplied by the statewide
  value, so these years can't show county-specific changes.

Only 1,270 rows (21%) are direct observations; filter on `is_interpolated == 0`
when you need only measured values.

Sources: USDA NASS Quick Stats, item
`AG LAND, INCL BUILDINGS - ASSET VALUE, MEASURED IN $ / ACRE`
(CENSUS at county level; SURVEY, annual, at state level).

## `water_by_county.csv`

One row per Texas county (254 rows). Built by `scripts/water_by_county.ipynb`
(put the three source files below next to the notebook; it downloads the Census
reference files itself into `census_ref/`).

| column | meaning |
|---|---|
| `county_fips`, `county_name` | keys |
| `planning_region` | TWDB regional water planning area (A–P) |
| `short_mfg_2030`, `short_mfg_2050` | projected **manufacturing** water shortage, % of demand (NaN for the 72 counties with no manufacturing user group) |
| `short_med_2030`, `short_med_2050` | median projected shortage % across all water user groups in the county |
| `unmet_flag` | True if any user group's shortage is not fully met by the State Water Plan's strategies (140 counties) |
| `price_per_kgal` | commercial water price, $ per 1,000 gal (= 50,000-gal monthly bill ÷ 50) |
| `price_year` | `2026`, `2024`, `mixed` (cities from both surveys), or `imputed` |
| `price_imputed` | True if no surveyed city in the county; filled with its planning region's median (statewide median for region P) |
| `n_price_cities` | number of surveyed cities behind the county price |

How values are made:
- **Shortage:** water user groups serving several counties are copied to each
  county (the plan gives only percentages, no volumes).
- **Price:** median of the county's surveyed cities; 2026 bills preferred over
  2024. Cities are mapped to counties with the Census 2020 place file; cities
  spanning several counties go to the county containing their Gazetteer
  internal point.
- 101 of 254 county prices are imputed. Observed range $0.72–$32.26/kgal,
  median $6.37.

Caveats: region E (Far West Texas, incl. El Paso) prices are imputed from a
single city (Dell City, ~$32/kgal). These are retail bills, so use them to
compare counties; a 100 MW site would negotiate a bulk rate.

Sources:
- Texas Water Development Board, 2027 State Water Plan, WUG needs as a share of
  demand (`2027SWP_WUGNeedShareDemand.xlsx`)
- Texas Municipal League, 2026 Water & Wastewater Survey and 2024 water survey
  details (commercial 50,000-gal bill)
- U.S. Census Bureau: 2020 county and place FIPS code files, 2024 Gazetteer
  places, 2023 cartographic boundary counties

## `tax_abatement_by_county.csv`

One row per Texas county (254 rows). Built by `scripts/tax_abatement_by_county.ipynb`
from the Texas Comptroller's **Chapter 312 tax abatement registry**
(`ch312-abatement.csv`, https://comptroller.texas.gov/economy/development/search-tools/ch312/;
put it next to the notebook). Under Tax Code Ch. 312 a city or county can exempt
part of a property's value from its property tax for up to 10 years.

| column | meaning |
|---|---|
| `county_fips`, `county_name` | keys |
| `n_active_abatements` | active Ch. 312 agreements in the county |
| `n_total_abatements` | active + expired + pending agreements |
| `has_any_abatement`, `has_active_abatement` | county appears in the registry at all / has an active agreement |
| `has_datacenter_abatement` | county has abated a data center or large crypto/HPC compute campus (active or expired) |
| `n_active_datacenter_abatements` | of those, how many are active |
| `datacenter_abatement_owners` | who (e.g. `Compass Datacenters`, `Lancium (Abilene campus)`); blank if none |

127 counties have at least one agreement, 97 an active one, 10 a data-center /
compute one (Bexar, Collin, Dallas, Dickens, Fort Bend, Mitchell, Navarro,
Tarrant, Taylor, Wilbarger).

How values are made: agreements are assigned to the county of the reporting
appraisal district (Potter-Randall CAD counts in both counties); 2 cancelled
agreements and 1 superseded duplicate are dropped. Data-center / compute
agreements were identified by hand (list in the notebook); Amazon
logistics sites are not counted.

Caveat: the registry has no abatement %, term, or dollar value, so this is a
signal of a county's willingness and precedent, not a $ cost. School-district
incentives (Ch. 313 / Ch. 403 JETI) and the statewide data-center sales-tax
exemption are not included.

## `ercot_gen_queue_by_county.csv`

One row per Texas county (254 rows). Built by `scripts/ercot_gen_queue_by_county.ipynb`
from ERCOT's **Generator Interconnection Status (GIS) Report**, October 2026
(`ERCOTGIS.xlsx`, sheet *Project Details - Large Gen*; monthly at
https://www.ercot.com/gridinfo/resource; put it next to the notebook). It lists
power plants (≥10 MW) waiting to connect to the ERCOT grid.

| column | meaning |
|---|---|
| `county_fips`, `county_name` | keys |
| `cdr_zone` | ERCOT CDR reporting zone (WEST, NORTH, SOUTH, COASTAL, HOUSTON, PANHANDLE); blank for the 61 counties with no listed project |
| `gen_queue_n_projects`, `gen_queue_mw` | projects still waiting (not yet energized) and their total MW |
| `gen_queue_n_ia_signed`, `gen_queue_mw_ia_signed` | the firmer subset with a signed interconnection agreement |
| `gen_queue_mw_solar` / `_wind` / `_battery` / `_gas` / `_other` | queued MW by fuel |
| `gen_energized_mw` | MW energized but not yet in commercial operation |
| `gen_queue_median_yrs_waiting` | median years since the county's queued projects entered the queue |
| `gen_queue_median_yrs_request_to_cod` | median years from queue entry to the developer's projected online date |
| `report_month` | `2026-10` |

425 GW is queued in 192 counties (117 GW with a signed agreement); the largest
are Pecos (21 GW), Brazoria, Wilbarger, Cameron and Reeves. Statewide, queued
projects have waited a median 2.6 years.

Caveats: this is the queue for **generators** (supply), not for loads, so it
does not say how long a data center would wait to connect. Many queued projects
are never built. `cdr_zone` is close to, but not the same as, the settlement
load zones used for ERCOT prices.
