# ERCOT response and project decision

Source: ERCOT correspondence pasted by the user in this conversation. The original email date, sender metadata and attachments were not supplied; this is a record of the text provided, not an independently retrieved ERCOT publication.

> ERCOT does not maintain a county-to-Load Zone crosswalk. Load Zones are not geographic areas that align to county, city, zip code or other geographic boundaries. While loads in most counties fall fully within one Load Zone, zone boundaries follow the areas served by the substations assigned to each Load Zone rather than county lines. An approximate map of the areas served is available here: https://www.ercot.com/news/mediakit/maps
>
> The historical data for the two reports (ZP15-612, NP4-160-SG) can be requested via the Historical Public Report Request form found here: https://www.ercot.com/about/contact/inforequest

The EIA fallback remains the selected method for the team's current county-level industrial cost screening. It is practical and available across all counties, but is not more accurate than electrical service-point/substation evidence for identifying settlement-zone assignments. These are different questions and different price bases: EIA industrial retail revenue/sales averages versus ERCOT wholesale DAM settlement prices.

There is no remaining expectation that ERCOT will supply an existing county-to-zone crosswalk. Historical report retrieval is an optional further analysis to reconstruct supported service/substation-to-zone associations, preserving split counties, unmatched records, incomplete NOIE coverage and time-vintage limits. The approximate map does not resolve those limitations. No historical-report request has been submitted by Codex, and none is required to share the current proxy comparison.

The CSV can be shared with its included handoff guide and source/methodology notes. It must be described as a county-level utility-price proxy dataset, not verified county electricity tariffs or a county-to-load-zone map. Missing original DAM/coverage fields are intentional. Use the explicit proxy_* columns and retain fallback, candidate-coverage and representativeness flags.
