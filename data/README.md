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
