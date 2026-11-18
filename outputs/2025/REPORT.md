# Texas county data-center screening

## Executive findings

Baseline selects **Carson County**, with partial modeled annual cost **$57,612,609/year**. Electricity $57,391,431, water-bill proxy $190,686, annualized land $30,492. 254/254 counties have comparable baseline totals. Water prices remain in mixed source-year dollars; this is not a uniformly 2025-dollar ranking. There are 92 unique cost cases, including the 81-member default price/PUE/WUE/acreage grid. Rankings do not verify site feasibility.

Configuration: {"year": 2025, "it_mw": 100, "utilization": 1.0, "pue": 1.3, "wue": 0.5, "acres": 200, "rate": 0.05, "horizon": 20, "water_mode": "source_year_proxy", "land_mode": "purchase"}.

IT energy 876,000 MWh/year; facility electricity 1,138,800 MWh/year; site water proxy 438,000,000 L/year.

## Twenty lowest modeled costs

| county_name       |   annual_cost_usd_year |   electricity_cost_usd_year |   water_cost_usd_year |   land_cost_usd_year |   premium_usd_year | proxy_state_fallback_used   | proxy_candidate_coverage_incomplete   | price_imputed   |
|:------------------|-----------------------:|----------------------------:|----------------------:|---------------------:|-------------------:|:----------------------------|:--------------------------------------|:----------------|
| Carson County     |         57,612,609.371 |              57,391,431.460 |           190,685.728 |           30,492.183 |              0.000 | False                       | False                                 | False           |
| Midland County    |         58,263,992.076 |              57,391,431.460 |           840,961.085 |           31,599.531 |        651,382.705 | False                       | True                                  | True            |
| Ector County      |         58,897,931.116 |              57,391,431.460 |         1,470,871.947 |           35,627.709 |      1,285,321.745 | False                       | True                                  | False           |
| Sherman County    |         59,809,669.349 |              59,225,625.654 |           549,170.267 |           34,873.428 |      2,197,059.978 | False                       | False                                 | True            |
| Potter County     |         63,615,733.140 |              63,042,795.018 |           549,170.267 |           23,767.854 |      6,003,123.768 | False                       | False                                 | False           |
| Moore County      |         63,627,833.722 |              63,042,795.018 |           549,170.267 |           35,868.436 |      6,015,224.351 | False                       | False                                 | True            |
| Chambers County   |         64,573,680.592 |              64,101,241.516 |           407,683.308 |           64,755.768 |      6,961,071.221 | False                       | True                                  | False           |
| Jefferson County  |         64,629,502.468 |              64,101,241.516 |           480,532.662 |           47,728.291 |      7,016,893.097 | False                       | False                                 | False           |
| Milam County      |         64,858,961.286 |              64,059,864.154 |           711,391.984 |           87,705.148 |      7,246,351.915 | False                       | True                                  | False           |
| Sterling County   |         64,889,377.986 |              64,025,242.842 |           840,961.085 |           23,174.059 |      7,276,768.615 | False                       | True                                  | True            |
| Glasscock County  |         64,893,935.765 |              64,025,242.842 |           840,961.085 |           27,731.838 |      7,281,326.394 | False                       | True                                  | True            |
| Galveston County  |         66,448,261.415 |              64,101,241.516 |         2,049,223.610 |          297,796.290 |      8,835,652.044 | False                       | True                                  | False           |
| Coke County       |         67,045,431.746 |              66,367,694.591 |           647,614.088 |           30,123.067 |      9,432,822.375 | False                       | True                                  | False           |
| Runnels County    |         67,422,111.184 |              66,367,694.591 |         1,015,771.763 |           38,644.830 |      9,809,501.813 | False                       | True                                  | False           |
| Oldham County     |         68,981,442.588 |              68,536,800.918 |           424,067.470 |           20,574.199 |     11,368,833.216 | False                       | True                                  | False           |
| Deaf Smith County |         69,016,670.587 |              68,536,800.918 |           443,969.136 |           35,900.534 |     11,404,061.216 | False                       | True                                  | True            |
| Coleman County    |         69,593,571.802 |              68,710,146.340 |           840,961.085 |           42,464.377 |     11,980,962.431 | False                       | True                                  | True            |
| Taylor County     |         70,303,673.095 |              68,710,146.340 |         1,531,386.895 |           62,139.860 |     12,691,063.724 | False                       | True                                  | False           |
| Mills County      |         70,891,161.240 |              70,449,178.447 |           369,106.475 |           72,876.318 |     13,278,551.869 | False                       | True                                  | False           |
| Callahan County   |         71,278,306.856 |              69,579,662.393 |         1,648,829.865 |           49,814.598 |     13,665,697.485 | False                       | True                                  | False           |

Savings and premiums use the same scenario population. Electricity dominates baseline totals; do not inflate land's contribution by independently normalizing it. Equal utility candidates can have identical electricity estimates across counties, so small water/land differences may decide ranks. Source precision does not imply tariff certainty.

## Broader preferences and annual premiums

| scenario_name                | county_name      |   annual_cost_usd_year |   premium_usd_year | objective_scope   |
|:-----------------------------|:-----------------|-----------------------:|-------------------:|:------------------|
| cost_only                    | Carson County    |         57,612,609.371 |              0.000 | full              |
| equal_nonproximity           | Parmer County    |         78,978,474.568 |     21,365,865.197 | full              |
| cost_priority                | Sherman County   |         59,809,669.349 |      2,197,059.978 | full              |
| hazard_priority              | Hudspeth County  |         87,194,331.421 |     29,581,722.050 | full              |
| climate_priority             | Galveston County |         66,448,261.415 |      8,835,652.044 | full              |
| water_priority               | Sherman County   |         59,809,669.349 |      2,197,059.978 | full              |
| proximity_emphasis           | Angelina County  |         98,604,939.944 |     40,992,330.573 | full              |
| proximity_avoidance          | Cameron County   |        100,249,069.884 |     42,636,460.513 | full              |
| humidity_0.25                | Hudspeth County  |         87,194,331.421 |     29,581,722.050 | full              |
| humidity_0.5                 | Hudspeth County  |         87,194,331.421 |     29,581,722.050 | full              |
| expanded_hazards_missing_0   | Parmer County    |         78,978,474.568 |     21,365,865.197 | full              |
| expanded_hazards_missing_0.5 | Parmer County    |         78,978,474.568 |     21,365,865.197 | full              |
| expanded_hazards_missing_1   | Newton County    |         84,090,963.314 |     26,478,353.943 | full              |
| percentile                   | Moore County     |         63,627,833.722 |      6,015,224.351 | full              |
| without_water_shortage       | Parmer County    |         78,978,474.568 |     21,365,865.197 | full              |

## Cost robustness over comparable joint cases

| county_name   |    worst_value |   worst_regret | worst_case_selected   | minimax_regret_selected   |
|:--------------|---------------:|---------------:|:----------------------|:--------------------------|
| Carson County | 62,553,609.943 |  7,961,734.187 | True                  | True                      |

## Preference stability (non-proximity simplex)

| county_name       |   top10_share |   win_share |   median_rank |   rank_p05 |   rank_p95 |
|:------------------|--------------:|------------:|--------------:|-----------:|-----------:|
| Parmer County     |         0.706 |       0.013 |         7.000 |      2.000 |     37.000 |
| Sherman County    |         0.638 |       0.172 |         8.000 |      1.000 |     40.000 |
| Orange County     |         0.572 |       0.030 |         7.000 |      2.000 |     94.000 |
| Carson County     |         0.572 |       0.027 |         8.000 |      2.000 |    120.000 |
| Chambers County   |         0.569 |       0.048 |         6.000 |      2.000 |    169.000 |
| Hartley County    |         0.552 |       0.154 |         8.000 |      1.000 |    127.000 |
| Galveston County  |         0.517 |       0.291 |         9.000 |      1.000 |    194.000 |
| Dallam County     |         0.511 |       0.000 |        10.000 |      2.000 |    118.000 |
| Real County       |         0.456 |       0.042 |        13.000 |      2.000 |     90.000 |
| Deaf Smith County |         0.445 |       0.000 |        14.000 |      6.000 |    141.000 |

## Coverage and dollar-year findings

Known-year harmonized subset: 64 counties. Observed pasture-rent subset: 212. Water source-year counts: {'imputed': 101, '2024': 64, '2026': 46, 'mixed': 43}.

- Water prices are effective 50,000-gallon commercial bills divided by 50, including base charge; not pure volumetric tariffs. WUE billing compatibility is unverified; all water bills are proxies.
- Water price years include 2026/mixed/imputed; no completed 2026 annual CPI. Baseline retains source-year water prices and is NOT harmonized 2025 dollars.
- short_med_2030 is an unweighted median of 2027 State Water Plan WUG shortage percentages; multi-county groups copied to counties; not a volume-weighted county water balance.
- Land 2025 values are extrapolated agricultural land-and-building proxies; no residual value is assumed in annualization.
- ec facility inventory definition/vintage unresolved in available documentation; metrics labeled unaudited inventory, never verified data-center labels.
- Water region E imputations use one observed county; water source contains suspicious low bills retained by original collector.
- README references obsolete land filenames. Weather hazard vintages and large-load inventory vintage are unresolved; generator queue is 2026-10 context only.

### Quality tiers (overlapping groups, not objective terms)

| flag                                | flag_value   |   counties |   minimum_cost |    median_cost |    maximum_cost |   baseline_top10_count |
|:------------------------------------|:-------------|-----------:|---------------:|---------------:|----------------:|-----------------------:|
| proxy_state_fallback_used           | False        |        248 | 57,612,609.371 | 89,462,162.499 | 618,933,935.338 |                     10 |
| proxy_state_fallback_used           | True         |          6 | 72,760,036.249 | 73,185,189.074 |  73,874,608.946 |                      0 |
| proxy_candidate_coverage_incomplete | False        |         44 | 57,612,609.371 | 86,651,698.308 | 126,336,665.950 |                      5 |
| proxy_candidate_coverage_incomplete | True         |        210 | 58,263,992.076 | 90,104,843.803 | 618,933,935.338 |                      5 |
| proxy_single_priced_utility         | False        |        206 | 59,809,669.349 | 88,850,533.467 | 355,769,602.323 |                      4 |
| proxy_single_priced_utility         | True         |         48 | 57,612,609.371 | 94,814,384.136 | 618,933,935.338 |                      6 |
| price_imputed                       | False        |        153 | 57,612,609.371 | 88,644,432.010 | 618,933,935.338 |                      6 |
| price_imputed                       | True         |        101 | 58,263,992.076 | 90,570,520.214 | 394,167,289.988 |                      4 |


## Model and accounting

Select one county: minimize sum(x_i C_i), subject to sum(x_i)=1, x_i in {0,1}, and inclusion constraints. Enumeration gives the exact minimum. The broader model replaces C_i with J_i = wC N(C_i) + wH H_i + wT T_i + wW W_i + wD D_i. Weights are nonnegative preference inputs summing to one, not measured importance or budget shares.

IT energy = IT_MW × utilization × calendar hours. Facility electricity = IT energy × PUE. Water liters = IT energy × 1000 × WUE; kgal = liters / 3785.411784. PUE is applied once, and is not applied to IT-based WUE. A PUE/WUE cross-product is an assumption stress test, not proof of achievable cooling designs.

Electricity price = (1-lambda) min_candidate + lambda max_candidate. Endpoints are historical utility candidate extrema, not guaranteed tariffs, probability bounds, or an exhaustive set. Midpoint is an assumption, not an expected value. Retail proxy expenditure is never added to wholesale DAM expenditure. Original input expenditure columns reconcile on their original 100 MW total-facility basis before IT/PUE adjustment.

Acquisition = acres × agricultural land-and-building value. Annual equivalent land expense = acquisition × r/[1-(1+r)^(-n)], or acquisition/n at r=0. Land may retain value in reality; no terminal residual is assumed here. Lease uses acres × observed pasture rent instead of acquisition annualization, on the observed-rent subset only. Construction, taxes, connection, labor, IT equipment, maintenance, insurance, and outage losses are excluded.

Operating subtotal = electricity + water-bill proxy. Annual cost = operating subtotal + annualized land (or rent). The effective commercial water price includes base charges from a 50,000-gallon bill; scaling it to this facility is a relative bill proxy, not a verified marginal tariff. No additional base/sewer charge is invented. WUE=delivered site water is illustrative and compatibility with the survey's billed volume is unverified. Indirect power-generation water is excluded.

## Dollar years and source coverage

Baseline retains water source prices because 2026, mixed, and imputed price years cannot all be harmonized. It must not be described as uniformly 2025 dollars. A separate known-year subset uses verified CPI-U annual averages: 2024=313.689 and 2025=321.943; target price = source price × CPI_target/CPI_source. General CPI purchasing-power conversion does not reconstruct a local tariff history. No full-year 2026 CPI is inferred. Electricity-plus-land-only results are a separate expense definition; incomplete full totals remain unranked.

Water shortage is the median percentage of demand unmet across water user groups in a county in the 2027 State Water Plan projection for 2030. It is not volume-weighted, multi-county groups are repeated, and it does not establish a site's water allocation. Region E water prices rely on one observed county. Land 2025 values are extrapolated; price-imputed water is a source imputation, not a new observation.

## Objectives and normalization

Fixed-reference min-max: N(q)=(q-lower)/(upper-lower). Save a reference version spanning the declared purchase and lease cost envelopes, hold it fixed across scenarios/filters, and reject out-of-envelope values rather than clipping. Constant factors receive 0.5. Percentile sensitivity uses [count(reference<q)+0.5 count(reference=q)]/N against a fixed distribution; it discards gap magnitudes. Different normalization methods are separate experiments.

Hazard H = average of separately normalized inland flood, tornado, ice-storm, wildfire frequencies. Expanded cases add hurricane/coastal flooding with fixed 1/6 subweights and explicit missing penalties 0, 0.5, or 1. Missing is not assumed zero in the primary analysis. Hazard units/vintages are not interchangeable; H is not outage probability or expected damage. Omitting coastal flooding/hurricanes is a material baseline limitation.

Climate T = (1-eta) normalized hot days above 35°C + eta normalized days with county mean daily maximum RH above 80%. Baseline eta=0; 0.25/0.5 are preferences, not cooling physics. Daily maximum humidity does not establish concurrent heat/humidity. PUE/WUE are not inferred from annual summaries, and T does not add another electricity charge.

Water W = normalized short_med_2030. Proximity D = normalized dist_nearest_mapped_km for benefit, or 1-N(distance) for avoidance. Method of that input distance is not verified in available code. Proximity is zero-weight in the principal scenario and does not establish fiber, congestion, customers, or connection access. Population, facility inventory, abatement counts, and generation queues are context, not hidden objectives. No count-based tax savings or generator-to-load capacity inference is made.

If an optional objective is entirely absent, a reduced model removes it and proportionally rescales remaining weights. Partial missing active objectives exclude affected scores rather than filling them with zero. Every reduction is labeled.

## Scenario and robustness definitions

Main sensitivities vary one assumption: price endpoints; PUE 1.15/1.3/1.4; WUE 0.36/0.5/1.8; acres 80/200/400; rate 0/5/10%; horizon 10/20/30; utilization 75/100%. Joint cost grid crosses price/PUE/WUE/acres. These are design assumptions, not statistical confidence intervals. Filters and lease comparisons use common county sets for rank comparisons.

Worst case minimizes max_s C_is (or J_is); minimax regret minimizes max_s [C_is-min_j C_js]. Only the common complete candidate intersection and comparable scenario basis are used. Governing scenario IDs are retained. Pareto dominance requires no worse on every included objective and strictly better on at least one. Equal vectors do not dominate.

Preference simulations use seed 143 and Dirichlet(1,1,1,1) with proximity zero, separately Dirichlet(1,1,1,1,1) for proximity cases. Reuse the configured seed and sample count. Report midranks, split tied winner credit, and fractional remaining slots for top-ten cutoff ties. Rank interval is the 5th–95th percentile of hypothetical preference ranks, not confidence bounds. Absolute tie tolerance is recorded in configuration. FIPS only orders display. No pooled probability of true optimality is claimed.

## Validation, literature, and evidence limits

Implementation correctness, descriptive association, and robustness answer different questions. Existing facilities are not ground-truth optima. Descriptive comparisons use cost/hazard/climate/water only, never facility-derived predictors or proximity. Compare cost-only and equal non-proximity scores with population-only on common counties. Facility capture = credited inventory count selected / total inventory count; county-presence capture uses county inventory>0. Inventories are evaluated separately and not summed. The ec inventory definition remains unverified; label its results accordingly.

There is no independent historical prediction experiment here. Facility dates and aligned historical prices/weather are unavailable. Learning weights would require audited labels, training-only preprocessing, and spatial/time holdouts, including protection against neighboring-label leakage. Feature importance would describe historical prediction rather than appropriate stakeholder preferences.

Literature: Arzumanyan et al. (2025), Geospatial suitability analysis for data center placement, https://doi.org/10.1016/j.scs.2025.106687 ; Vabson et al. (2026), Optimal County-Level Siting, https://arxiv.org/abs/2601.16315. This project adopts transparent weighted criteria and consistent cost accounting, not their fitted weights or a capacity-expansion simulation.

Independent tariffs, serviced industrial property prices, parcel due diligence, available electrical capacity, calibrated cooling designs, long-term climate, water allocations, and fiber access would improve this screening. These are evidence gaps, not invented inputs.

## Completion status

| deliverable                                                                     | status                                | limitation                                                                                                    |
|:--------------------------------------------------------------------------------|:--------------------------------------|:--------------------------------------------------------------------------------------------------------------|
| Input audit, cost pipeline, cost scenarios, joint robust selection              | complete                              | partial costs/proxies; see audit                                                                              |
| Statewide water-inclusive ranking                                               | complete                              | 254 comparable rows; expense basis mixed_source_year_water_bill_proxy; water not uniformly harmonized dollars |
| Uniform 2025-dollar water-inclusive statewide ranking                           | reduced-scope due to missing evidence | 64 known-year county prices can be harmonized; 2026 incomplete, mixed/imputed years unresolved                |
| County choropleth                                                               | complete                              | official Census polygons; fallback points do not satisfy choropleth                                           |
| Preference scenarios, simulations, Pareto, constraints, descriptive comparisons | complete                              | illustrative preferences, not accuracy/causal inference                                                       |
| Report and local dashboard                                                      | complete                              | test/interaction results recorded in verification handoff                                                     |

## Scenario weights and best counties

| Scenario                     |   Cost (%) |   Hazard (%) |   Climate (%) |   Water shortage (%) |   Proximity (%) | Best county      |   Annual cost ($/year) |
|:-----------------------------|-----------:|-------------:|--------------:|---------------------:|----------------:|:-----------------|-----------------------:|
| cost_only                    |    100.000 |        0.000 |         0.000 |                0.000 |           0.000 | Carson County    |         57,612,609.371 |
| equal_nonproximity           |     25.000 |       25.000 |        25.000 |               25.000 |           0.000 | Parmer County    |         78,978,474.568 |
| cost_priority                |     60.000 |       15.000 |        10.000 |               15.000 |           0.000 | Sherman County   |         59,809,669.349 |
| hazard_priority              |     20.000 |       55.000 |        10.000 |               15.000 |           0.000 | Hudspeth County  |         87,194,331.421 |
| climate_priority             |     20.000 |       15.000 |        50.000 |               15.000 |           0.000 | Galveston County |         66,448,261.415 |
| water_priority               |     20.000 |       15.000 |        10.000 |               55.000 |           0.000 | Sherman County   |         59,809,669.349 |
| proximity_emphasis           |     30.000 |       15.000 |        10.000 |               15.000 |          30.000 | Angelina County  |         98,604,939.944 |
| proximity_avoidance          |     30.000 |       15.000 |        10.000 |               15.000 |          30.000 | Cameron County   |        100,249,069.884 |
| humidity_0.25                |     25.000 |       25.000 |        25.000 |               25.000 |           0.000 | Hudspeth County  |         87,194,331.421 |
| humidity_0.5                 |     25.000 |       25.000 |        25.000 |               25.000 |           0.000 | Hudspeth County  |         87,194,331.421 |
| expanded_hazards_missing_0   |     25.000 |       25.000 |        25.000 |               25.000 |           0.000 | Parmer County    |         78,978,474.568 |
| expanded_hazards_missing_0.5 |     25.000 |       25.000 |        25.000 |               25.000 |           0.000 | Parmer County    |         78,978,474.568 |
| expanded_hazards_missing_1   |     25.000 |       25.000 |        25.000 |               25.000 |           0.000 | Newton County    |         84,090,963.314 |
| percentile                   |     25.000 |       25.000 |        25.000 |               25.000 |           0.000 | Moore County     |         63,627,833.722 |
| without_water_shortage       |     33.333 |       33.333 |        33.333 |                0.000 |           0.000 | Parmer County    |         78,978,474.568 |

Weights are percentages and illustrative preferences. Cost combines electricity, water-bill proxy, and annualized land. Water shortage is a separate nonmonetary penalty. Humidity scenarios change the climate mixture; expanded-hazard scenarios change missing-value penalties; percentile changes normalization. The dollar map below shows baseline annual cost, not every preference scenario simultaneously.

![Baseline annual cost map](figures/annual_cost_map.png)

## Figure gallery

### Annual Cost Map

![annual_cost_map](figures/annual_cost_map.png)

### Cost Components

![cost_components](figures/cost_components.png)

### Cost Constraint Curve

![cost_constraint_curve](figures/cost_constraint_curve.png)

### Cost Rank Map

![cost_rank_map](figures/cost_rank_map.png)

### Cost Sensitivities

![cost_sensitivities](figures/cost_sensitivities.png)

### Cost Weight Sweep

![cost_weight_sweep](figures/cost_weight_sweep.png)

### Data Quality

![data_quality](figures/data_quality.png)

### Descriptive Validation

![descriptive_validation](figures/descriptive_validation.png)

### Ercot Affiliation Cost Map

![ercot_affiliation_cost_map](figures/ercot_affiliation_cost_map.png)

### Pareto Projection

![pareto_projection](figures/pareto_projection.png)

### Preference Contributions

![preference_contributions](figures/preference_contributions.png)

### Preference Equal Nonproximity

![preference_equal_nonproximity](figures/preference_equal_nonproximity.png)

### Preference Hazard Priority

![preference_hazard_priority](figures/preference_hazard_priority.png)

### Preference Water Priority

![preference_water_priority](figures/preference_water_priority.png)

### Ranking Stability

![ranking_stability](figures/ranking_stability.png)

### Sensitivity Rank Heatmap

![sensitivity_rank_heatmap](figures/sensitivity_rank_heatmap.png)

### Top10 Cost

![top10_cost](figures/top10_cost.png)

### Top10 Flags

![top10_flags](figures/top10_flags.png)

