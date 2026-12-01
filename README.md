# Cost model: cheapest Texas county for a 100 MW AI data center
*Arjun · branch `arjun-cost-model`*

## Answer
- **Glasscock County** is the cheapest ERCOT county.
  - **$85M/yr** in running costs.
  - **$87M/yr** after weather risk and tax breaks.
- **Why it wins:**
  - Lowest property tax rate in Texas (0.92%).
  - Cheap co-op power ($56/MWh).
  - Dry climate, so cooling is easy.
- **Next 4:** Fayette, Nolan, Gonzales, Washington ($94–98M/yr).
- **Holds up:** #1 under every combination of assumptions we tested.

![Annual cost map](cost_model/visualizations/1_map_total_cost.png)

---

## The idea
- Put **one 100 MW AI data center** (runs 24/7) in each of Texas's 254 counties.
- Add up its **yearly costs that differ by county**.
- Rank the counties, cheapest first.
- Costs that are the same everywhere (buying the building and computers) are left out. They don't change the ranking.

---

## The pipeline, step by step

### Step 1: Combine the team's data (`1_merge_team_data`)
- **In:** each teammate's county file in `data/`:
  - Electricity (Varun).
  - Land (Olivia).
  - Weather (Idil).
  - Water, tax breaks, grid queue (Arjun).
- **Does:** lines them up by county.
- **Out:** one table, one row per county.

### Step 2: Electricity bill (`2_cost_model`), ~50% of cost
- **Formula:** 100 MW × 8,760 hours × price per MWh.
- **Data:**
  - **EIA 2025** (federal energy agency): each utility's industrial revenue ÷ power sold = its average price. It also lists the utility's grid.
  - **Varun's file:** which utilities serve each county.
- **Does:**
  - Drops 16 tiny utilities (under 50,000 MWh sold). Their prices are nonsense, e.g. $542 and $43.69 per MWh.
  - Main-grid (ERCOT) counties use only main-grid utilities. No borrowing cheaper prices from other grids.
  - Takes the cheapest remaining utility.
- **Left out:** 32 ERCOT counties with no real price (e.g. Midland, Galveston, Fort Bend). No price is made up.

### Step 3: Cooling bill (`2_cost_model`), ~10% of cost
- **Why:** computers turn power into heat. Removing it costs extra power and water.
- **Two measures:**
  - **PUE:** total power ÷ computer power. 1.14 means 14% extra.
  - **WUE:** liters of water per kWh.
- **Two options:**
  - **Wet:** evaporates water. Less power, more water.
  - **Dry:** air-cooled, like a big AC unit. A bit more power, less water.
- **Data: published simulations**:
  - **Lei & Masanet (2022)**, *Resources, Conservation & Recycling* 182:
    - Simulated big data centers' cooling **hour by hour for a full year with real weather**.
    - Reported results **for each climate zone**.
  - **LBNL 2024** (national lab report for the Department of Energy):
    - The same simulation, run on 965 US weather stations.
    - Gives US-wide numbers for wet and dry (Fig. 4.4).
  - **DOE:** each county's climate zone.
  - **Arjun's water file:** water price and projected shortage.
- **Does:**
  1. **Starts from LBNL:**
     - Wet: PUE 1.14, 0.45 L/kWh.
     - Dry: PUE 1.17, 0.2 L/kWh.
  2. **Adjusts for climate** using how much worse or better each zone is in Lei & Masanet. Example: humid Houston gets wet PUE 1.21, the Panhandle 1.13.
  3. **Cost** = extra power × electricity price + water × water price.
  4. **Picks the cheaper option.**
  5. **Forces dry cooling** where the projected water shortage is over 10%.
- **Result:** wet in 185 counties, dry in 37.

### Step 4: Property tax (`2_cost_model`), ~40% of cost
- **Formula:** $3B × (county rate + school district rate + special district rate).
- **Data:** Texas Comptroller 2025 rates for every county, school district and special district.
- **Why $3B:** Texas taxes the building **and** the computers.
  - **Building + power + cooling:** about $15M/MW = $1.5B (Cushman & Wakefield 2026).
  - **AI computers:** about $30M/MW new. Their taxed value drops with age, so about half on average = $1.5B.
- **Does:**
  - School district: the median one in the county.
  - Special districts: hospital, college, emergency services and groundwater only.
  - City tax skipped: data centers are usually outside city limits.
  - 12 rates above the legal limit dropped as errors.
  - 2 counties missing a rate got the typical rate.

### Step 5: Land (`2_cost_model`), ~0% of cost
- **Formula:** 100 acres × farmland price (USDA, Olivia) × 0.102. That's the yearly payment on a 20-year loan at 8%.

### Step 6: Add up and rank (`2_cost_model`)
- **Yearly cost = electricity + cooling + tax + land.**
- 222 of 254 counties are ranked.
- **Out:** `cost_model/outputs/county_cost_ranking.csv`. Glasscock is #1 at $85M/yr.

### Step 7: Test the answer (`3_robustness`)
- Re-runs Steps 2–6 with each assumption pushed low and high, plus 486 combinations and 2,000 runs with random errors.

| Assumption | Range tested | Change in Glasscock's cost |
|---|---|---|
| Building value | $1.5B – $4.5B | ±$14M |
| Tax cut in half | | −$14M |
| Electricity price | ±15% | ±$8.5M |
| Cooling efficiency | ±30% | ±$2M |
| Everything else | | under $2M |

- **Result:**
  - #1 in **all** 486 combinations.
  - #1 in 69% of random-error runs, and top 10 in 98%.

### Step 8: Add weather damage, subtract tax breaks (`5_risk_and_score`)
- **Weather damage** = $3B × Σ (events per year × % of value lost per event).
  - **Data:** FEMA National Risk Index (Dec 2025). Historical event counts and damage. The event counts match Idil's file.
  - **Hazards:** tornado, ice, hail, wind, hurricane, winter, lightning, wildfire, heat, cold.
  - **Floods skipped:** sites avoid floodplains. Tested with floods in.
  - **Typical:** about $2M/yr.
- **Tax-break savings** = chance × 75% cut × county tax × (10 of 20 years).
  - **Data:** Arjun's file, the Comptroller's list of every county tax-break deal. It shows who gives them, not how much.
  - **Chance depends on track record (our assumption):**
    - 90% if the county gave a data center a break before.
    - 60% if it has an active break.
    - 40% if it only has old ones.
    - 10% if it never has.
  - **Typical:** about $1M/yr.
- **Result:** Glasscock is still #1 at $87M/yr, $7.8M ahead. #1 in all 10 tests of these assumptions.

### Step 9: Add grid wait as a score (`5_risk_and_score`)
- **Data:** Arjun's file, from ERCOT's list of power plants waiting to connect. Measure: median years waiting.
- **Score** = (1 − w) × cost + w × wait. Both are scaled 0 (best) to 1 (worst).
- **w is an opinion,** so we tried 0% to 100%:
  - Glasscock stays #1 until grid wait counts for **33%** or more.
  - Above that, Burleson wins (shorter wait).

### Step 10: Charts (`4_figures`, `6_figures_score`)
- 9 charts in `cost_model/visualizations/`:
  1. Cost map.
  2. Where Glasscock's money goes.
  3. Top-10 breakdown.
  4. Maps of each cost.
  5. Electricity vs tax.
  6. How #1 changed.
  7. Which assumption matters most.
  8. How often each county stays top 10.
  9. Risk-adjusted map.

---

## Key decisions
- **ERCOT counties only:** the project is about the main Texas grid.
- **No made-up numbers:** missing prices mean the county is left out.
- **Tiny utilities and over-the-limit tax rates dropped:** they're data errors.
- **$3B value:** Texas taxes AI computers too.
- **Grid wait kept as a score:** there's no honest dollar value for it.
- **Nearby data centers not used:** unclear whether they help or hurt.
- **How #1 changed as we fixed things:** Lamb → Hudspeth → Midland → **Glasscock**.

## Limitations
- **Electricity prices are averages,** not quotes for a 100 MW buyer.
- **Tax is before negotiated breaks.** The $3B is an estimate.
- **Cooling numbers were read off a chart** (about ±0.02).
- **Tax-break chances are assumptions.**
- **101 water prices are filled in** from nearby counties.
- **Grid wait uses the power-plant queue.** There's no public data center queue.
- **Ranks counties, not exact sites.**

---

## How to run
```bash
cd cost_model
pip install pandas numpy matplotlib pyshp openpyxl jupyter
```
- Run notebooks `cost_model/1_` → `cost_model/6_` in order.
- **`cost_model.py`** is the model as a function, used by notebooks 3–6. It matches notebook 2 exactly.
- **Try other assumptions:** `cost_model.run(taxable_value=1.5e9)` or `cost_model.run_risk(include_floods=True)`.

## Files
- **`cost_model/inputs/`:**
  - EIA utility prices.
  - DOE climate zones.
  - Lei & Masanet data.
  - 3 Comptroller tax files.
  - FEMA risk data.
- **`cost_model/outputs/`:**
  - `county_cost_ranking.csv` (Steps 2–6).
  - `risk_adjusted_ranking.csv` (Steps 8–9).
  - Robustness results.
  - The merged team table.
- **`cost_model/visualizations/`:** the 9 charts.
- **Sources:**
  - LBNL 2024 report: escholarship.org/uc/item/32d6m0d1
  - Lei & Masanet data: github.com/nuoaleon/Data-Center-Water-footprint
