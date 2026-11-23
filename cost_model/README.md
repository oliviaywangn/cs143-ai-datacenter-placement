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
- **Next 4:** Fayette, Nolan, Gonzales, Washington (all $94–98M/yr).
- **Holds up:** #1 under every combination of assumptions we tested.

![Annual cost map](visualizations/1_map_total_cost.png)

---

## What we did
- Imagined **one 100 MW AI data center** and put it in each of Texas's 254 counties.
- Added up its **yearly costs that change from county to county**.
- Ranked the counties, cheapest first.
- Left out costs that are the same everywhere (buying the building and computers). They don't change the ranking.

---

## The pipeline, step by step

**Step 1: Combine the team's data** (`1_merge_team_data`)
- **In:** each teammate's county file (electricity, land, weather, water, tax breaks, grid queue).
- **Does:** lines them up by county into one big table.
- **Out:** one row per county, all data side by side.

**Step 2: Electricity bill** (`2_cost_model`)
- **In:** the price each utility charges (EIA) and which utilities serve each county.
- **Does:**
  - Throws out tiny utilities with nonsense prices.
  - Keeps only main-grid (ERCOT) utilities for main-grid counties.
  - Takes the cheapest utility.
  - Multiplies by the power used: 100 MW × 8,760 hours.
- **Out:** $/yr for electricity. Counties with no real price are dropped.

**Step 3: Cooling bill** (`2_cost_model`)
- **In:**
  - Published simulations of how much extra power and water cooling takes (LBNL, Lei & Masanet).
  - Each county's climate zone.
  - Water price and water shortage.
- **Does:**
  - Works out the wet and dry cooling cost for each county, adjusted for its climate.
  - Picks the cheaper one.
  - Forces dry cooling where water is short.
- **Out:** $/yr for cooling power + water.

**Step 4: Property tax** (`2_cost_model`)
- **In:** every county, school district and special district tax rate (Texas Comptroller).
- **Does:** adds up the rates in each county and multiplies by the $3B value of the data center.
- **Out:** $/yr in property tax.

**Step 5: Land** (`2_cost_model`)
- **In:** farmland price per acre.
- **Does:** 100 acres × price, spread over 20 years.
- **Out:** $/yr for land (tiny).

**Step 6: Add up and rank** (`2_cost_model`)
- **Does:** electricity + cooling + tax + land = yearly cost, then sorts the counties.
- **Out:** `outputs/county_cost_ranking.csv`. **Glasscock is #1 at $85M/yr.**

**Step 7: Test the answer** (`3_robustness`)
- **Does:** re-runs Steps 2–6 hundreds of times with different assumptions (building value, prices, cooling, ...).
- **Out:** Glasscock stays #1 in every combination.

**Step 8: Add weather damage and tax breaks** (`5_risk_and_score`)
- **In:**
  - FEMA's storm frequency and damage data.
  - Each county's tax-break history.
- **Does:**
  - **Adds** the expected yearly storm damage.
  - **Subtracts** the expected yearly tax-break savings.
- **Out:** risk-adjusted $/yr. **Glasscock is still #1 at $87M/yr.**

**Step 9: Add grid wait as a score** (`5_risk_and_score`)
- **In:** years power plants wait to connect in each county (ERCOT).
- **Does:** mixes cost and grid wait with a weight, and tries every weight from 0% to 100%.
- **Out:** Glasscock stays #1 until grid wait counts for 33% or more.

**Step 10: Charts** (`4_figures`, `6_figures_score`)
- **Out:** 9 charts in `visualizations/`.

---

## How to run
```bash
cd cost_model
pip install pandas numpy matplotlib pyshp openpyxl jupyter
```
Run the notebooks in order:
1. `1_merge_team_data.ipynb`: joins all team data into one table.
2. `2_cost_model.ipynb`: **Section 1**, the yearly cost of each county.
3. `3_robustness.ipynb`: tests whether the answer changes when our assumptions change.
4. `4_figures.ipynb`: Section 1 charts.
5. `5_risk_and_score.ipynb`: **Section 2**, adds weather risk, tax breaks and grid wait.
6. `6_figures_score.ipynb`: Section 2 map.

- `cost_model.py`: the same model as a function, so notebooks 3–6 can re-run it with different assumptions. It's checked to give exactly the same numbers as notebook 2.

---

## Section 1: yearly cost
**Yearly cost = electricity + cooling + property tax + land**

| Part | Share of cost | Range across counties |
|---|---|---|
| Electricity for computers | ~50% | $44–135M |
| Property tax | ~40% | $28–80M |
| Cooling | ~10% | $6–22M |
| Land | ~0% | under $0.2M |

### 1. Electricity for computers
- **Formula:** 100 MW × 8,760 hours × price per MWh.
- **Data:**
  - **EIA 2025** (federal energy agency): each utility's yearly industrial revenue ÷ power sold = its average industrial price. It also says which grid the utility is on.
  - **Varun's file:** which utilities serve which county.
- **What we did:**
  - Used the **cheapest** utility serving each county.
  - **Dropped 16 tiny utilities** (under 50,000 MWh sold). Their prices are nonsense, e.g. $542 or $43.69 per MWh.
  - **Main-grid (ERCOT) counties use only main-grid utilities.** Otherwise some counties borrowed cheaper prices from other grids.
  - **No made-up prices.** 32 ERCOT counties have no real price (e.g. Midland, Galveston, Fort Bend), so they're left out.
- **Result:** 222 of 254 counties ranked.

### 2. Cooling
- **Why it costs money:** the computers turn power into heat, and removing it takes extra electricity and often water.
- **Two numbers describe a cooling system:**
  - **PUE:** total power ÷ computer power. 1.14 means 14% extra power for cooling.
  - **WUE:** liters of water per kWh of computing.
- **Two options, and each county gets the cheaper one:**
  - **Wet:** evaporates water. Less power, more water.
  - **Dry:** air-cooled, like a big AC unit. A bit more power, less water.
- **Data: published simulations.**
  - **Lei & Masanet (2022)**, *Resources, Conservation & Recycling* vol. 182:
    - Built a physics model of a data center's cooling equipment.
    - **Simulated big data centers hour by hour for a full year, using real hourly weather**, in every US climate zone.
    - Reported yearly PUE and WUE **for each climate zone**.
    - Data: github.com/nuoaleon/Data-Center-Water-footprint
  - **LBNL 2024 U.S. Data Center Energy Usage Report** (national lab, for the Department of Energy):
    - Ran the same simulation on 965 US weather stations.
    - Gives **US-wide PUE/WUE for wet and dry** big sites (Fig. 4.4).
    - Link: escholarship.org/uc/item/32d6m0d1
  - **DOE climate zone list:** which climate zone each Texas county is in.
  - **Arjun's water file:** water price per county (Texas Municipal League survey).
- **What we did:**
  - **Starting numbers from LBNL:**
    - Wet: PUE 1.14, water 0.45 L/kWh.
    - Dry: PUE 1.17, water 0.2 L/kWh.
  - **Adjusted for climate with Lei & Masanet:**
    - A zone that's worse than average in the paper gets proportionally worse numbers.
    - Example: humid Houston gets wet PUE 1.21. The Panhandle gets 1.13.
  - **Cooling cost** = extra power × electricity price + water used × water price.
  - **Picked the cheaper option** for each county.
  - **Counties with a projected water shortage over 10%** (Texas State Water Plan, Arjun's file) must use dry.
- **Result:** wet in 185 counties, dry in 37.
- **Assumption:** dry cooling changes with climate the same way wet does. The paper only has wet by zone.

### 3. Property tax
- **Formula:** $3B × (county rate + school district rate + special district rate).
- **Data:**
  - **Texas Comptroller 2025:** the tax rate set by every county, school district and special district (3 files in `inputs/`).
- **Why $3B:**
  - Texas taxes the building **and** the computers.
  - **Building, power and cooling:** about $15M per MW = $1.5B (Cushman & Wakefield 2026: $8.9–23.3M per MW).
  - **AI computers:** about $30M per MW new. Their taxable value drops as they age, so about half on average = $1.5B.
- **What we did:**
  - **School district:** the middle (median) one in each county. A county can have several.
  - **Special districts:** hospital, college, emergency services and groundwater only. Neighborhood districts are skipped.
  - **City tax skipped:** data centers are usually built outside city limits.
  - **12 rates above the legal limit** were treated as data errors and dropped.
  - **2 counties missing a county rate** (Culberson, Reagan) got the typical rate.
  - **No tax breaks** in this section. That's Section 2.

### 4. Land
- **Formula:** 100 acres × land price × 0.102. The 0.102 is the yearly payment on a 20-year loan at 8%.
- **Data:** Olivia's file, USDA farmland value per acre, 2025.
- **Note:** it's tiny, so it doesn't affect the ranking.

---

## Section 2: adding risk and tax breaks
**Risk-adjusted cost = Section 1 cost + expected weather damage − expected tax-break savings**

### 5. Weather damage
- **Formula:** $3B × Σ over hazards (events per year × % of building value lost per event).
- **Data: FEMA National Risk Index** (Dec 2025). For each county and hazard:
  - **Events per year,** from the historical record. Same numbers as Idil's file; we checked.
  - **% of building value lost per event,** from historical damage records.
- **Hazards:** tornado, ice storm, hail, wind, hurricane, winter weather, lightning, wildfire, heat wave, cold wave.
- **Floods left out:** a data center would be built outside the floodplain. Tested with floods included in robustness.
- **Result:** about $2M/yr in a typical county.

### 6. Tax-break savings
- **Why:** under Texas Chapter 312, a county can cut **its own** tax (not school tax) for up to 10 years.
- **Data:** Arjun's file, the Texas Comptroller list of every Chapter 312 tax-break deal. It shows **who** gave breaks, not how much.
- **Formula:** chance of a break × 75% cut × county tax × (10 of 20 years).
- **Chance depends on the county's track record (our assumption):**
  - Gave a data center a break before (10 counties): 90%.
  - Has an active break of any kind (87 counties): 60%.
  - Only old breaks (30 counties): 40%.
  - Never (127 counties): 10%.
- **Result:** about $1M/yr in a typical county.

### 7. Grid wait (score, not $)
- **Data:** Arjun's file, from ERCOT's list of power plants waiting to connect to the grid.
- **Measure:** median years waiting in the county. A long wait suggests a slow grid.
- **Score** = (1 − w) × cost + w × grid wait. Both are scaled 0 (best) to 1 (worst).
- **w = how much you care about grid wait.** It's an opinion, so we tried every value:
  - **Glasscock stays #1 until grid wait counts for 33% or more.**
  - Above that, Burleson wins: it has a shorter wait.
- **Counties with no waiting projects:** given the state median wait.

### Section 2 result
| Rank | County | Section 1 | + weather | − tax break | Total |
|---|---|---|---|---|---|
| 1 | Glasscock | $85.2M | $2.1M | $0.2M | **$87.1M** |
| 2 | Fayette | $94.3M | $1.2M | $0.5M | $95.0M |
| 3 | Washington | $97.6M | $1.3M | $3.1M | $95.8M |
| 4 | Nolan | $95.1M | $2.7M | $1.8M | $96.0M |
| 5 | Gonzales | $96.9M | $1.4M | $0.3M | $98.0M |

---

## Is the answer solid?
- **Changed each assumption to a low and a high value.** Glasscock stays #1 every time:

| Assumption | Range tested | Change in Glasscock's cost |
|---|---|---|
| Building value | $1.5B – $4.5B | ±$14M |
| Tax breaks | tax cut in half | −$14M |
| Electricity price | ±15% | ±$8.5M |
| Cooling efficiency | ±30% | ±$2M |
| Water, water-shortage cutoff, utility-size cutoff, land, floods, tax-break chances | various | under $2M |

- **All 486 combinations** of the main assumptions: Glasscock is #1 in 100%.
- **Random errors** added to every county's price and tax, 2,000 times: Glasscock is #1 in 69% and top 10 in 98%.

---

## Decisions and why
- **Rank ERCOT counties only:** the project is about the main Texas grid.
- **Drop tiny utilities:** their prices are nonsense.
- **Main-grid prices only for main-grid counties:** no borrowing from other grids.
- **No made-up prices:** 32 counties left out instead.
- **$3B building value:** Texas taxes the computers too.
- **Floods left out:** sites avoid floodplains.
- **Grid wait as a score:** no honest way to put it in dollars.
- **Nearby data centers not used:** unclear whether they help or hurt.

**How #1 changed as we fixed things:** Lamb → Hudspeth → Midland → **Glasscock** (see `visualizations/6_ranking_story.png`).

---

## Limitations
- **Electricity prices are averages,** not real quotes for a 100 MW buyer.
- **Tax is before negotiated breaks,** and the $3B is an estimate.
- **Cooling numbers were read off a chart** (about ±0.02).
- **Tax-break chances are our assumptions.**
- **101 counties' water prices** are filled in from nearby counties.
- **Grid wait uses the power-plant queue.** No public data center queue exists.
- **Ranks counties, not exact sites.**

---

## Files
- **Notebooks:** `1_` to `6_` (run in order).
- **`cost_model.py`:** the model as a function.
- **`inputs/`:** new data sources:
  - EIA utility prices.
  - DOE climate zones.
  - Lei & Masanet data.
  - 3 Comptroller tax files.
  - FEMA risk data.
- **`outputs/`:**
  - `county_cost_ranking.csv`: Section 1.
  - `risk_adjusted_ranking.csv`: Section 2.
  - Robustness results.
  - The merged team table.
- **`visualizations/`:**
  1. Cost map.
  2. Where Glasscock's money goes.
  3. Top-10 cost breakdown.
  4. Maps of each cost.
  5. Electricity vs tax.
  6. How #1 changed.
  7. Which assumption matters most.
  8. How often each county stays top 10.
  9. Risk-adjusted map.
- **Team data used** (`../data/`):
  - Electricity (Varun).
  - Land (Olivia).
  - Weather (Idil).
  - Water, tax breaks, grid queue (Arjun).
  - Zeynep's large-loads file is merged but not used.
