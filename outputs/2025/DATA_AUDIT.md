# Input audit

Canonical counties: 254. Original electricity totals reconciled.

- Water prices are effective 50,000-gallon commercial bills divided by 50, including base charge; not pure volumetric tariffs. WUE billing compatibility is unverified; all water bills are proxies.
- Water price years include 2026/mixed/imputed; no completed 2026 annual CPI. Baseline retains source-year water prices and is NOT harmonized 2025 dollars.
- short_med_2030 is an unweighted median of 2027 State Water Plan WUG shortage percentages; multi-county groups copied to counties; not a volume-weighted county water balance.
- Land 2025 values are extrapolated agricultural land-and-building proxies; no residual value is assumed in annualization.
- ec facility inventory definition/vintage unresolved in available documentation; metrics labeled unaudited inventory, never verified data-center labels.
- Water region E imputations use one observed county; water source contains suspicious low bills retained by original collector.
- README references obsolete land filenames. Weather hazard vintages and large-load inventory vintage are unresolved; generator queue is 2026-10 context only.

Source coverage and hashes:

- electricity: 254 rows; SHA-256 `add9fe673d6bd6be585a4bc4ccc83797b32a381787c5ba127f0decd0c9c7f8ff`; missing keys []
- land: 6096 rows; SHA-256 `a679154a6f8f6fd8623fb916bfe011c895b394cc7de659c99c1d78f6797f00b8`; missing keys []
- rent: 254 rows; SHA-256 `3d0a4cc81e9707744428d54f3a8f4e1815eac06a73c99cd6e346cf2ec1e24f73`; missing keys []
- weather: 254 rows; SHA-256 `63041b0f1c43a90d0a7aa992aa24edb41a520470e83dd254d4f6f9ac722b41ab`; missing keys []
- loads: 254 rows; SHA-256 `6d3bef1458dab18fbbb717df2627fd746f0a049399c732886219dbd30f781d4c`; missing keys []
- water: 254 rows; SHA-256 `a6c5c36d6725ecf1bb690c1e0040bcd52d6a0b19ecb3bd265fe3e0bdddcb8e04`; missing keys []
- tax: 254 rows; SHA-256 `cbaba1eb9b4a7ca4ef79c8684acf3691e467a9287f05aa5df31260103442d87d`; missing keys []
- queue: 254 rows; SHA-256 `bd11b1f3c6fdecc4407b49b2e338e7e254b6bce9feb426f96133d8635594447e`; missing keys []

Missing optional sources: []
