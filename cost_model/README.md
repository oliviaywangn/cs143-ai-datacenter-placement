# Cost model: cheapest Texas county for a 100 MW AI data center (Arjun)

Every Texas county is priced for **the same 100 MW AI data center**, in **$ per year**, using only costs
that differ from county to county. Lower is better.

**Answer (ERCOT counties):** **Glasscock County**, about **$85M/yr**, ahead of Fayette ($94M), Nolan ($95M),
Gonzales ($97M) and Washington ($98M). Glasscock is #1 in all 486 combinations of the model's assumptions
and in 69% of 2,000 runs with random errors added to each county's price and tax (top 10 in 98%).

![Annual cost map](visualizations/1_map_total_cost.png)

## How to run

Run the notebooks in order (Python 3, pandas, numpy, matplotlib, pyshp, openpyxl):

| Notebook | What it does | Writes |
|---|---|---|
| `1_merge_team_data.ipynb` | Joins every team CSV in `../data/` on `county_fips` (one row per county) | `outputs/merged_by_county.csv` |
| `2_cost_model.ipynb` | The cost model, step by step, with explanations | `outputs/county_cost_ranking.csv` |
| `3_robustness.ipynb` | Moves every assumption to a low/high value and re-ranks | `outputs/robustness_*.csv` |
| `4_figures.ipynb` | All charts (downloads Census county boundaries on first run) | `visualizations/*.png` |

`cost_model.py` is the same model as a function (`run(**assumptions)`), used by notebooks 3 and 4.
It is checked to reproduce notebook 2 exactly.

## The model

**Total $/yr = electricity for computers + cooling (power + water) + property tax + land**

| Part | How | Data | Share of cost* |
|---|---|---|---|
| **Electricity for computers** | 100 MW × 8,760 h × price | EIA 2025 utility industrial prices (Varun) | ~50% |
| **Property tax** | $3B taxable value × (county + school district + special district rate) | Texas Comptroller 2025 rates | ~40% |
| **Cooling** | Each county priced with **wet** and **dry** cooling; the cheaper one is used | LBNL 2024 report + Lei & Masanet 2022, by climate zone | ~10% |
| **Land** | 100 acres × farmland $/acre, as a 20-year loan at 8% | USDA (Olivia) | <0.1% |

\*Share of the costs that differ by county. The cost of buying the building and computers (~$4.5B) is the same
everywhere, so it is left out; it does not change the ranking.

### Electricity
- Price = cheapest utility serving the county (EIA: industrial revenue ÷ industrial MWh sold).
- Utilities selling < 50,000 MWh/yr to industry are dropped: their averages are meaningless
  (e.g. Fannin Co-op: 363 MWh → $542/MWh; Tri-County Co-op OK: 1,197 MWh → $43.69/MWh).
- **Grid:** ERCOT counties are priced only from ERCOT utilities. Counties whose ERCOT service is only a
  wires company (Oncor, CenterPoint, ...) have no ERCOT price and are **left out** (32 counties, e.g. Midland,
  Galveston, Fort Bend). No price is made up. 222 of 254 counties are ranked.

### Cooling
- Two options, each defined by **PUE** (total power ÷ computer power) and **WUE** (litres of water per kWh):
  - **Wet** (outside air + evaporation, water-cooled chiller): PUE 1.14, WUE 0.45
  - **Dry** (outside air + evaporation, air-cooled chiller): PUE 1.17, WUE 0.2
  - Source: LBNL *2024 United States Data Center Energy Usage Report*, Fig. 4.4 (large sites, US-wide medians,
    read off the chart). https://escholarship.org/uc/item/32d6m0d1
- **Climate:** adjusted by each county's ASHRAE climate zone using Lei & Masanet (2022), *Resources, Conservation
  and Recycling* 182 (data: github.com/nuoaleon/Data-Center-Water-footprint). Humid zones (Houston) cost the most
  to cool; the dry west and Panhandle the least. Assumption: dry cooling follows the same climate pattern as wet.
- Climate zones by county: DOE Scout (`scout_geography.csv`).
- Each county uses the cheaper option. Counties whose projected 2030 industrial water shortage is above 10%
  (2027 State Water Plan) must use dry. Result: wet in ~200 counties, dry in ~40.

### Property tax
- Taxable value **$3B**: building + power/cooling ≈ $15M/MW (Cushman & Wakefield 2026: $8.9–23.3M/MW, excl. chips)
  plus AI computers ≈ $30M/MW new, taxed as business personal property and depreciating (~half on average).
- Rate = county + median school district in the county + area-wide special districts (hospital, college,
  emergency services, groundwater). Neighborhood districts (MUDs etc.) and city taxes are left out. Rates above
  the legal cap are treated as data errors.
- **"Sticker price":** negotiated tax breaks (Ch. 312 abatements, JETI school-value caps) are not applied;
  the robustness check tests tax × 0.5.

## Robustness

| Assumption | Range tested | Effect on Glasscock's cost | Still #1? |
|---|---|---|---|
| Taxable value | $1.5B – $4.5B | ±$13.9M | yes |
| Tax breaks | tax × 0.5 | −$13.9M | yes |
| Electricity price | ±15% | ±$8.5M | yes |
| Cooling overhead | ×0.7 – ×1.3 | ±$2.2M | yes |
| Cooling water, shortage cutoff, utility size, land | various | < $0.5M | yes |

## How the answer changed as the model improved

Lamb (made-up cooling) → Hudspeth (climate-based cooling) → Midland (+ property tax) → **Glasscock**
(after removing other-grid prices). See `visualizations/6_ranking_story.png`.

## Limitations
- Electricity prices are utility averages, not quotes for a 100 MW buyer.
- Property tax is before negotiated tax breaks; $3B taxable value is an industry estimate.
- Cooling numbers are read off a chart (±0.02) and assume equipment runs as designed.
- 101 county water prices are imputed (from Arjun's water data).
- Not yet included: outage/weather risk, grid connection wait, construction cost differences, fiber.

## Figures (`visualizations/`)
1. Annual cost map · 2. Sankey for the winner · 3. Cost breakdown of the top 10 · 4. Maps of each cost driver ·
5. Electricity price vs tax rate · 6. How the ranking changed · 7. Which assumption matters most · 8. Top-10 frequency
