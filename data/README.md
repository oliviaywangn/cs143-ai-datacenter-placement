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

## `county_cash_rent_tx_2025.csv`

One row per Texas county (254), year 2025, from the USDA NASS county Cash Rents
survey. Built by `python scripts/build_county_cash_rent.py` from the Quick Stats
export saved unmodified in `data/source/nass_quickstats_cash_rent_tx_county_2025.csv`.

For each rent type (`rent_pasture`, `rent_cropland_nonirrigated`,
`rent_cropland_irrigated`) there are four columns:
- `*_usd_per_acre`: average cash rent paid per acre in 2025
- `*_cv_pct`: NASS coefficient of variation (higher = less precise)
- `*_missing`: 1 if NASS did not publish the county (too few survey responses)
- `*_other_counties_usd`: NASS's single combined value for all unpublished counties

Coverage: pasture 212, non-irrigated cropland 177, irrigated cropland 36 counties;
19 counties have no published rent of any type. `ag_district` is the NASS
agricultural statistics district (blank for counties with no rows).

Rent reflects farm income, not development value: Travis County's pasture rent
($10/acre) is near the median even though its land value is among the highest.
Use it alongside, not instead of, `ag_land_bldg_value_per_acre_usd`.
