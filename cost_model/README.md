# Cost model: the cheapest Texas county for a 100 MW AI data center

*Arjun's analysis, on branch `arjun-cost-model`. It builds on everyone's datasets in `../data/`.*

## The answer

**Glasscock County** (west-central Texas, near Midland) is the cheapest ERCOT county to run a 100 MW AI data center:
about **$85M per year** in running costs (**$87M** after weather risk and tax breaks). It stays #1 in every test we ran:
- **486 combinations** of the model's assumptions,
- **2,000 runs** with random errors in each county's electricity price and tax rate (it's in the top 10 in 98%),
- **10 tests** of the weather and tax-break assumptions.

| Rank | County | Section 1: running cost | Section 2: risk-adjusted |
|---|---|---|---|
| 1 | **Glasscock** | **$85.2M** | **$87.1M** |
| 2 | Fayette | $94.3M | $95.0M |
| 3 | Nolan | $95.1M | $96.0M |
| 4 | Gonzales | $96.9M | $98.0M |
| 5 | Washington | $97.6M | $95.8M |

**Why Glasscock wins:**
- **Lowest property tax rate in Texas** (0.92% of value): an oil-rich county with a big tax base.
- **Cheap co-op electricity** (Concho Valley Electric Co-op, $56/MWh).
- **Dry climate**, so cooling is easy.

![Annual cost map](visualizations/1_map_total_cost.png)

---

## Contents
1. [The question and the approach](#1-the-question-and-the-approach)
2. [How to run it](#2-how-to-run-it)
3. [Pipeline at a glance](#3-pipeline-at-a-glance)
4. [Inputs: every data source](#4-inputs-every-data-source)
5. [Section 1: annual running cost ($/yr)](#5-section-1-annual-running-cost-yr)
6. [Section 2: risk-adjusted cost and grid-wait score](#6-section-2-risk-adjusted-cost-and-grid-wait-score)
7. [Robustness: is the answer solid?](#7-robustness-is-the-answer-solid)
8. [Decisions we made (and why)](#8-decisions-we-made-and-why)
9. [Outputs and key columns](#9-outputs-and-key-columns)
10. [How to change an assumption](#10-how-to-change-an-assumption)
11. [Limitations](#11-limitations)
12. [Figures](#12-figures)

---

## 1. The question and the approach

**Question:** where in Texas is it cheapest to run one 100 MW AI data center?

**Approach:**
- Put the **same imaginary data center** in all 254 counties.
- Add up the **yearly costs that differ by county**.
- Rank the counties. Lower is better.

**The imaginary data center:**
- 100 MW of computing, running 24/7. That's 876,000 MWh a year.
- Cooled by either "wet" or "dry" cooling, whichever is cheaper in that county.
- Sits on 100 acres.
- Taxable value **$3B** (building plus AI computers).

**What we leave out:** costs that are the same everywhere, such as buying the building and the GPUs (about $4.5B). They don't change *which* county is cheapest. So the shares quoted below are "% of the costs that differ by county", not % of total cost of ownership.

**The two sections:**

| Section | What it ranks | Notebook |
|---|---|---|
| **1. Running cost** | electricity + cooling + property tax + land, in $/yr | `2_cost_model.ipynb` |
| **2. Risk-adjusted** | Section 1 + expected weather damage − expected tax-break savings (in $/yr), then a score that adds grid wait | `5_risk_and_score.ipynb` |

---

## 2. How to run it

```bash
# from the repo root
git checkout arjun-cost-model && git pull
cd cost_model
pip install pandas numpy matplotlib pyshp openpyxl jupyter
```

Run the notebooks **in order** (each one reads the previous one's outputs):

| # | Notebook | What it does | Reads | Writes |
|---|---|---|---|---|
| 1 | `1_merge_team_data.ipynb` | Joins every team CSV in `../data/` into one table (one row per county) | `../data/*.csv` | `outputs/merged_by_county.csv` |
| 2 | `2_cost_model.ipynb` | **Section 1**: the cost model, step by step, with explanations | merged table + `inputs/` | `outputs/county_cost_ranking.csv` |
| 3 | `3_robustness.ipynb` | Re-runs Section 1 under 486 assumption combinations + 2,000 random-error runs | `cost_model.py` | `outputs/robustness_*.csv` |
| 4 | `4_figures.ipynb` | Section 1 charts (downloads Census county boundaries on first run) | outputs | `visualizations/1–8` |
| 5 | `5_risk_and_score.ipynb` | **Section 2**: weather, tax breaks, grid wait, and their robustness | `cost_model.py` | `outputs/risk_adjusted_ranking.csv`, `risk_robustness.csv`, `grid_weight_sweep.csv` |
| 6 | `6_figures_score.ipynb` | Section 2 map | outputs | `visualizations/9` |

- **`cost_model.py`** is the same model written as a function. Notebooks 3–6 use it to re-run the model under different assumptions.
- `cost_model.check_matches_notebook()` confirms the function gives **exactly** the same numbers as notebook 2.

**If a teammate updates their CSV in `../data/`:** `git pull`, then re-run notebooks 1 → 6.

---

## 3. Pipeline at a glance

```
 ../data/ (team CSVs)                       inputs/ (new sources)
 ├ county_electricity_summary  (Varun)      ├ utility_industrial_price_2025   EIA prices + grid per utility
 ├ county_landcost_panel       (Olivia)     ├ climate_zone_by_county          DOE climate zone per county
 ├ texas_county_weather_2025   (Idil)       ├ lei_masanet_2022_UE.xlsx        cooling PUE/WUE by climate zone
 ├ large_loads_by_county       (Zeynep)     ├ 2025-*-rates-levies.xlsx (x3)   Comptroller tax rates
 ├ water_by_county             (Arjun)      └ fema_nri_texas_counties         FEMA hazard frequency & loss
 ├ tax_abatement_by_county     (Arjun)
 └ ercot_gen_queue_by_county   (Arjun)
            │
            ▼
 1_merge_team_data ──► outputs/merged_by_county.csv (254 counties × ~150 columns)
            │
            ▼
 2_cost_model  (Section 1)
   electricity  = 100 MW × 8,760 h × price
   cooling      = cheaper of wet / dry  (extra power + water)
   property tax = $3B × (county + school + special-district rate)
   land         = 100 acres × $/acre × 0.102
            │──► outputs/county_cost_ranking.csv ──► 3_robustness, 4_figures
            ▼
 5_risk_and_score  (Section 2)
   + expected weather damage   (FEMA)
   − expected tax-break savings (county track record)
   = risk-adjusted cost  ──► score with grid wait (weight w)
            │──► outputs/risk_adjusted_ranking.csv ──► 6_figures_score
```

---

## 4. Inputs: every data source

### Team data (`../data/`), used through `1_merge_team_data`
| File | Owner | Used for |
|---|---|---|
| `county_electricity_summary.csv` | Varun | which utilities serve each county; ERCOT membership |
| `county_landcost_panel_tx_2002_2025.csv` | Olivia | farmland value $/acre (2025) |
| `water_by_county.csv` | Arjun | commercial water price; projected water shortage |
| `tax_abatement_by_county.csv` | Arjun | Ch. 312 tax-break track record (Section 2) |
| `ercot_gen_queue_by_county.csv` | Arjun | years power plants wait to connect (Section 2) |
| `texas_county_weather_2025.csv` | Idil | same hazard frequencies as FEMA's (checked: identical) |
| `county_cash_rent_tx_2025.csv`, `large_loads_by_county.csv` | Olivia, Zeynep | merged, but not used in the cost |

Each team CSV in `merged_by_county.csv` gets a prefix (`elec_`, `land_`, `water_`, `tax_`, `genq_`, ...), so you can see where each column came from.

### New sources (`inputs/`)
| File | What | Source |
|---|---|---|
| `utility_industrial_price_2025.csv` | each utility's average industrial price, MWh sold and grid | EIA 2025 (copied from Varun's `data/processed/2025/utility_industrial_price_proxy.csv`) |
| `climate_zone_by_county.csv` | ASHRAE climate zone of each county | DOE Building Technologies Office, *Scout* (`scout_geography.csv`) |
| `lei_masanet_2022_UE.xlsx` | simulated PUE and WUE by climate zone and cooling type | Lei & Masanet (2022), *Resources, Conservation & Recycling* 182, [github.com/nuoaleon/Data-Center-Water-footprint](https://github.com/nuoaleon/Data-Center-Water-footprint) |
| `2025-county-rates-levies.xlsx`, `2025-school-district-...`, `2025-special-district-...` | 2025 property tax rates of every county, school district and special district | Texas Comptroller, [Tax Rates and Levies](https://comptroller.texas.gov/taxes/property-tax/rates/) |
| `fema_nri_texas_counties.csv` | events per year and building loss per event, for each of 12 hazards | FEMA National Risk Index, Dec 2025 (ArcGIS layer *National_Risk_Index_Counties*) |

Also used, but not stored:
- **LBNL 2024 United States Data Center Energy Usage Report** (Shehabi et al.), Fig. 4.4: base PUE/WUE for large sites. https://escholarship.org/uc/item/32d6m0d1
- **Census 2023 county boundaries**: downloaded by the figure notebooks.

---

## 5. Section 1: annual running cost ($/yr)

**Total = electricity for computers + cooling (power + water) + property tax + land**

| Part | Share of cost* | Range across counties |
|---|---|---|
| Electricity for computers | ~50% | $44–135M |
| Property tax | ~40% | $28–80M |
| Cooling (power + water) | ~10% | $6–22M |
| Land | <0.1% | $0.01–0.2M |

\*Share of the county-dependent costs, among ranked counties.

### 5.1 Electricity for computers
- **Formula:** `876,000 MWh × price ($/MWh)`
- **Price data:** each utility's 2025 average industrial price from EIA = industrial revenue ÷ industrial MWh sold.
- **County price** = the **cheapest** utility serving the county, after two clean-ups:
  1. **Drop tiny utilities.** Utilities selling under **50,000 MWh/yr** to industry are ignored, because their averages are meaningless. 16 are dropped. Examples:
     - Fannin Co-op sold 363 MWh and shows **$542/MWh**.
     - Tri-County Co-op (OK) sold 1,197 MWh and shows **$43.69/MWh**.
     - For scale, our data center alone uses 876,000 MWh.
  2. **Same grid only.** Texas has several grids: ERCOT, SPP (Panhandle), El Paso Electric's grid (far west) and MISO (part of East Texas).
     - ERCOT counties are priced **only from ERCOT utilities**.
     - Without this, counties like Midland and El Paso borrowed cheap prices from other grids and looked artificially cheap.
- **Counties left out:** 32 ERCOT counties have no priced ERCOT utility (e.g. **Midland, Galveston, Fort Bend**). Their ERCOT service is a wires-only company like Oncor or CenterPoint, which sells no electricity. **We don't make up a price; they are left out.**
- **222 of 254 counties are ranked** (192 ERCOT + 30 on other grids).

### 5.2 Cooling (wet vs dry)
Cooling costs **extra electricity** and **water**. Each county is priced with two designs and gets the **cheaper** one:

| Design | PUE (total ÷ computer power) | WUE (litres water per kWh) |
|---|---|---|
| **Wet**: outside air + evaporation, water-cooled chiller | 1.14 | 0.45 |
| **Dry**: outside air + evaporation, air-cooled chiller | 1.17 | 0.20 |

- **Base numbers:** LBNL 2024 report, Fig. 4.4, large-site medians, read off the chart (±0.02).
  - These come from hour-by-hour physics simulations of cooling systems run on weather from 965 US weather stations.
  - The dry WUE is 0.2, not the chart's ~0, because the report says real sites report 0.1–0.3.
- **Climate adjustment:**
  - Lei & Masanet (2022) give PUE/WUE by climate zone for the same kind of wet system.
  - Each Texas zone's value ÷ the US middle value = an adjustment factor, applied to the cooling overhead (PUE − 1) and to WUE.
  - Example: humid Houston (zone 2A) gets wet PUE 1.21; the Panhandle (zone 4B) gets 1.13.
  - **Assumption:** dry cooling follows the same climate pattern as wet. The paper has no large-site dry design by zone.
- **Formulas:**
  - cooling power = `876,000 MWh × (PUE − 1) × price`
  - cooling water = `876,000,000 kWh × WUE ÷ 3.785 L/gal ÷ 1,000 × water price ($/1,000 gal)`
- **Water-shortage rule:** counties whose projected 2030 industrial water shortage is **above 10%** (2027 State Water Plan) must use **dry**.
- **Result:** among the 222 ranked counties, wet in 185 and dry in 37. Wet usually wins because water is cheap.

### 5.3 Property tax
- **Formula:** `$3B × (county rate + school district rate + special district rate) ÷ 100`. Rates are $ per $100 of value.
- **Why $3B:**
  - Building + power + cooling ≈ $15M/MW → **$1.5B** ([Cushman & Wakefield 2026](https://irei.com/news/cushman-wakefield-releases-2026-data-center-development-cost-guide-citing-21-rise-in-per-mw-construction-costs/): $8.9–23.3M/MW, excluding chips).
  - AI computers ≈ $30M/MW new. Texas taxes them as business equipment, and their taxable value falls as they age, so about half on average → **$1.5B**.
- **Which rates:**
  - **County:** the county's total rate.
  - **School district:** the **median** of the districts in the county. A real site sits in one district.
  - **Special districts:** only area-wide types (hospital, college, emergency services, groundwater), using the median per type, then summed.
  - Neighborhood districts (MUDs etc.) are left out. Rates above the legal cap are treated as data errors (12 rows).
  - **City tax is left out:** big data centers are usually built outside city limits.
- **Missing data:** two counties have no usable county rate (Culberson, Reagan) and get the median county rate.
- **Sticker price:** no negotiated tax breaks in Section 1. Section 2 and the robustness check handle those.

### 5.4 Land
- **Formula:** `100 acres × farmland $/acre × 0.102`
- **0.102** = the yearly payment on a 20-year loan at 8%.
- Farmland is cheaper than industrial land, but land is under 0.1% of cost, so it doesn't matter.

---

## 6. Section 2: risk-adjusted cost and grid-wait score

**Risk-adjusted cost = Section 1 cost + expected weather damage − expected tax-break savings**

### 6.1 Expected weather damage ($/yr)
- **Formula:** `$3B × Σ over hazards (events per year × share of building value lost per event)`
- **Data:** FEMA National Risk Index. For each county and hazard it gives the **annualized frequency** and the **historic loss ratio for buildings**. FEMA's own expected annual loss is exposure × frequency × loss ratio.
- **Hazards:** tornado, ice storm, hail, strong wind, hurricane, winter weather, lightning, wildfire, heat wave, cold wave.
- **Floods are left out by default:** FEMA's flood losses apply to buildings in the floodplain, and a data center would be sited outside it. The robustness check tests including them.
- **Typical county:** about $2M/yr. Coastal counties are much higher.
- **Physical damage only:** grid outages are mostly covered by on-site backup generators.

### 6.2 Expected tax-break savings ($/yr)
- **What's possible:** under Ch. 312, a county can cut **its own** property tax (not school tax) for up to 10 years.
- **Formula:** `chance of a break × 75% abated × county tax × 10/20 years`
- **The chance comes from the county's track record** (your `tax_abatement_by_county.csv`):

| Track record | Counties | Chance (assumption) |
|---|---|---|
| Has abated a data center / compute campus | 10 | 0.9 |
| Has an active abatement of any kind | 87 | 0.6 |
| Only expired / pending abatements | 30 | 0.4 |
| Never used Ch. 312 | 127 | 0.1 |

- The chances and the 75% are **assumptions**, because the registry has no % or $. They're tested in §7.
- **Typical saving:** about $1M/yr. It's small, because county tax is only part of the property tax.

### 6.3 Grid wait (score)
- **Measure:** `gen_queue_median_yrs_waiting` = the median years the county's queued power plants have waited to connect. A long wait suggests a slow, busy grid.
- **Missing data:** counties with no queued projects get the statewide median (flagged `grid_wait_missing`).
- **Score** = `(1 − w) × cost + w × grid wait`, with both scaled from 0 (best ERCOT county) to 1 (worst).
- **The weight `w` is a preference, so it's swept from 0 to 1:**
  - **Glasscock stays #1 until grid wait gets about 33% of the weight.**
  - Above that, **Burleson**, then **Irion**, then **Llano** lead. They have short grid waits.

### 6.4 Result
| Rank | County | Section 1 | + weather | − tax break | Risk-adjusted |
|---|---|---|---|---|---|
| 1 | Glasscock | $85.2M | $2.1M (wildfire) | $0.2M | **$87.1M** |
| 2 | Fayette | $94.3M | $1.2M (hurricane) | $0.5M | $95.0M |
| 3 | Washington | $97.6M | $1.3M (hurricane) | $3.1M | $95.8M |
| 4 | Nolan | $95.1M | $2.7M (wildfire) | $1.8M | $96.0M |
| 5 | Gonzales | $96.9M | $1.4M (hurricane) | $0.3M | $98.0M |

Glasscock leads #2 by **$7.8M/yr**.

---

## 7. Robustness: is the answer solid?

**Section 1** (`3_robustness.ipynb`):

| Assumption | Range tested | Change in Glasscock's cost | Still #1? |
|---|---|---|---|
| Taxable value | $1.5B – $4.5B | ±$13.9M | yes |
| Tax breaks | tax × 0.5 | −$13.9M | yes |
| Electricity price | ±15% | ±$8.5M | yes |
| Cooling overhead (PUE − 1) | ×0.7 – ×1.3 (≈ paper's 5th–95th %) | ±$2.2M | yes |
| Cooling water, shortage cutoff (5–20%), utility-size cutoff (10k–100k MWh), land (400 acres), special districts | | < $0.5M | yes |

- **All combinations (486):** Glasscock is #1 in **100%**. Fayette, Nolan and Gonzales are in the top 10 in 100%.
- **Random county errors (2,000 runs, price ±10%, tax ±5%):** Glasscock is #1 in **69%** and top 10 in **98%**.

**Section 2** (`5_risk_and_score.ipynb`):
- Glasscock is #1 in **all 10 tests**: floods in, weather value $1.5–4.5B, no tax breaks anywhere, tax break certain everywhere, abatement 50–100%, and others.
- Its smallest lead is **$3.3M/yr**, if every county's tax is halved.

---

## 8. Decisions we made (and why)

| Decision | Why | Effect |
|---|---|---|
| Rank **ERCOT counties** (other-grid counties appear in `rank_all` only) | the project is about the ERCOT grid; other grids have different markets | 30 counties not in the ERCOT ranking |
| Drop utilities selling < 50,000 MWh to industry | their average prices are nonsense ($43–$542/MWh) | removed fake-cheap Panhandle and fake-expensive North Texas prices |
| ERCOT counties priced from ERCOT utilities only | stop borrowing cheaper prices from another grid | Midland, El Paso and the Panhandle fell out of the top; Glasscock became #1 |
| Leave out counties with no price (no made-up price) | no defensible number | 32 ERCOT counties unranked |
| Replace the made-up cooling formula with LBNL + Lei & Masanet | it needed a source | cooling now depends on climate |
| $3B taxable value (building + AI computers) | Texas taxes the computers too | property tax ≈ 40% of county-dependent cost |
| Floods excluded from weather damage | a data center is sited outside the floodplain | tested: Glasscock still #1 |
| Grid wait as a weighted score, not $ | there's no honest way to put it in dollars | answer shown for every weight |
| Nearby data centers / large loads not used | unclear whether being near them is good or bad | — |

**How #1 changed as the model improved:**
Lamb (made-up cooling) → Hudspeth (climate-based cooling) → Midland (+ property tax) → **Glasscock** (after the grid fix). See `visualizations/6_ranking_story.png`.

---

## 9. Outputs and key columns

**`outputs/county_cost_ranking.csv`** (Section 1, one row per county):

| Column | Meaning |
|---|---|
| `county_fips`, `county_name`, `climate_zone` | keys |
| `ercot` | county is on the ERCOT grid |
| `no_elec_price` | no reliable price, so not ranked |
| `elec_price_usd_per_mwh`, `elec_price_utility` | price used and the utility it came from |
| `cooling_choice`, `pue`, `wue` | wet/dry choice and its PUE/WUE |
| `property_tax_rate` | combined rate, $ per $100 of value |
| `compute_cost`, `cooling_power_cost`, `cooling_water_cost`, `property_tax`, `land_cost` | the parts, $/yr |
| `total_cost` | sum of the parts, $/yr |
| `rank_ercot`, `rank_all` | rank among ERCOT counties / all counties |

**`outputs/risk_adjusted_ranking.csv`** (Section 2) adds:

| Column | Meaning |
|---|---|
| `weather_damage`, `weather_top_hazard` | expected damage $/yr and the costliest hazard |
| `tax_break_record`, `p_tax_break`, `expected_tax_savings` | track-record tier, chance of a break, expected savings $/yr |
| `risk_adjusted_cost`, `rank_risk_ercot` | risk-adjusted cost and its ERCOT rank |
| `grid_wait_yrs`, `grid_wait_missing` | median queue wait and whether it was filled with the median |

Also in `outputs/`:
- `merged_by_county.csv`: all team data in one table.
- `robustness_*.csv`, `risk_robustness.csv`, `grid_weight_sweep.csv`: robustness results.
- `v1_made_up_cooling_ranking.csv`: the first version's ranking, kept for the "how the answer changed" chart.

---

## 10. How to change an assumption

Every assumption is a named setting in `cost_model.py` (`BASE` for Section 1, `RISK_BASE` for Section 2):

```python
import cost_model as m
r = m.run(taxable_value=1.5e9, elec_price_multiplier=1.1)       # Section 1 with different assumptions
r = m.run_risk(include_floods=True, p_break_none=0.3)           # Section 2
s = m.score(m.run_risk(), w_grid=0.25)                          # score with 25% weight on grid wait
s[["county_name", "risk_adjusted_cost", "grid_wait_yrs", "score"]].head(10)
```

| Setting | Default | Meaning |
|---|---|---|
| `taxable_value` | 3e9 | $ value the property tax is charged on |
| `tax_multiplier` | 1.0 | 0.5 = half the sticker tax (negotiated breaks) |
| `elec_price_multiplier` | 1.0 | scale every electricity price |
| `cooling_overhead_scale`, `cooling_water_scale` | 1.0 | scale (PUE − 1) and WUE |
| `shortage_cutoff_pct` | 10 | water shortage % that forces dry cooling |
| `min_utility_mwh` | 50,000 | utilities smaller than this are ignored |
| `grid_fix` | True | ERCOT counties priced from ERCOT utilities only |
| `special_districts` | True | include hospital/college/ESD/groundwater district tax |
| `weather_value`, `include_floods` | 3e9, False | value at risk; include floods |
| `p_break_*`, `abatement_share` | 0.9/0.6/0.4/0.1, 0.75 | tax-break chances by track record; share abated |

To change the official numbers, edit the setting in `2_cost_model.ipynb` (Section 1) or `RISK_BASE` (Section 2) and re-run notebooks 2 → 6.

---

## 11. Limitations
- **Electricity prices are utility averages**, not quotes for a 100 MW buyer, who would negotiate a custom contract. 32 ERCOT counties have no usable price at all.
- **Property tax is a "sticker price"** before negotiated breaks. The $3B value is an industry estimate.
- **Cooling numbers** are read off a chart (±0.02) and assume equipment runs as designed. Dry cooling's climate pattern is assumed to match wet's.
- **Water prices:** 101 counties are imputed from their planning region (see `../data/README.md`).
- **Tax-break chances** are assumptions based on track record. The registry has no % or $ values.
- **Weather** is expected physical damage. It doesn't count downtime or lost revenue.
- **Grid wait** uses the queue for *power plants*, not data centers (no public data center queue exists).
- **County-level only:** this ranks counties, not specific parcels, substations or fiber routes.

---

## 12. Figures

All in `visualizations/`:

| # | Figure | Shows |
|---|---|---|
| 1 | `1_map_total_cost.png` | Section 1 cost by county, top 10 numbered |
| 2 | `2_sankey_winner.png` | where Glasscock's $85M goes |
| 3 | `3_top10_breakdown.png` | electricity / tax / cooling for the 10 cheapest |
| 4 | `4_factor_maps.png` | where power, tax and cooling are each cheap |
| 5 | `5_price_vs_tax.png` | electricity price vs tax rate, with equal-cost lines |
| 6 | `6_ranking_story.png` | how #1 changed as the model improved |
| 7 | `7_robustness_tornado.png` | which assumption moves the cost most |
| 8 | `8_robustness_top10.png` | how often each county stays in the top 10 |
| 9 | `9_map_risk_adjusted.png` | Section 2 risk-adjusted cost by county |
