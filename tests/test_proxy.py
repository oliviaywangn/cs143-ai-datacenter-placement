import math
import unittest
from pathlib import Path
import pandas as pd
from electricity.proxy import state_benchmark, utility_prices, affiliation_evidence, county_ranges
from electricity.geography import RTOS


def sales(rows):
    return pd.DataFrame(rows, columns=['utility_id', 'utility_name', 'year', 'ba_code', 'part',
        'service_type', 'revenue_thousand_usd', 'sales_mwh', 'observation_type', 'source_member', 'source_row'])


class ProxyTests(unittest.TestCase):
    def test_state_benchmark_year_units_and_wrong_year(self):
        html = Path('data/raw/geography/epa_02_10_2025.html').read_text()
        self.assertAlmostEqual(state_benchmark(html, 2025), 63.5)
        self.assertAlmostEqual(state_benchmark(html, 2024), 61.2)
        with self.assertRaises(ValueError):
            state_benchmark(html, 2023)
        with self.assertRaises(ValueError):
            state_benchmark(html.replace('Cents per Kilowatthour', 'Dollars'), 2025)

    def test_ratio_of_sums_not_mean_of_component_ratios(self):
        d = sales([
            ['1', 'Utility', '2025', 'ERCO', 'A', 'Bundled', '10', '100', 'O', 'source.xlsx', 4],
            ['1', 'Utility', '2025', 'SWPP', 'A', 'Bundled', '10', '300', 'I', 'source.xlsx', 5],
        ])
        p, _ = utility_prices(d)
        self.assertEqual(len(p), 1)
        self.assertEqual(p.iloc[0].industrial_price_proxy_usd_per_mwh, 50)
        self.assertEqual(p.iloc[0].industrial_revenue_usd, 20000)
        self.assertTrue(p.iloc[0].contains_imputed_data)
        self.assertEqual(p.iloc[0].source_balancing_authorities, 'ERCO|SWPP')

    def test_invalid_component_excludes_entire_utility_and_delivery_not_used(self):
        d = sales([
            ['1', 'Incomplete', '2025', 'ERCO', 'A', 'Bundled', '10', '100', 'O', 's', 4],
            ['1', 'Incomplete', '2025', 'SWPP', 'A', 'Bundled', '.', '300', 'O', 's', 5],
            ['2', 'Delivery', '2025', 'ERCO', 'C', 'Delivery', '10', '100', 'O', 's', 6],
            ['88888', 'Withheld', '2025', 'ERCO', 'A', 'Bundled', '10', '100', 'O', 's', 7],
            ['3', 'Zero', '2025', 'ERCO', 'A', 'Bundled', '0', '0', 'O', 's', 8],
        ])
        p, audit = utility_prices(d)
        self.assertTrue(p.empty)
        self.assertEqual(len(audit), 5)
        self.assertEqual(audit.price_eligibility.iloc[0], 'missing_or_invalid_industrial_component')
        self.assertIn('not_bundled_service', set(audit.price_eligibility))
        self.assertIn('anonymous_or_adjustment_identity', set(audit.price_eligibility))

    def test_affiliations_preserve_multi_grid_and_unknown_identities(self):
        service = pd.DataFrame({'county_fips': ['48001', '48003', '48005'], 'utility_id': ['1', '2', '88888']})
        utility = pd.DataFrame([{**{'Utility Number': '1'}, **{r: '' for r in RTOS}},
                                {**{'Utility Number': '2'}, **{r: '' for r in RTOS}}])
        ba = pd.DataFrame({'utility_id': ['1', '1', '88888'], 'ba_code': ['ERCO', 'SWPP', 'ERCO']})
        a = affiliation_evidence(service, utility, ba)
        self.assertTrue(a.iloc[0].utility_reports_ercot)
        self.assertTrue(a.iloc[0].utility_reports_other_grid)
        self.assertTrue(a.iloc[1].utility_affiliation_unknown)
        self.assertTrue(a.iloc[2].utility_affiliation_unknown)
        self.assertNotIn('ercot_coverage_status', a)
        self.assertNotIn('selected_load_zone', a)

    def test_county_range_known_cost_leap_year_and_state_fallback(self):
        # 254 distinct county keys; synthetic membership and price data only.
        ref = pd.DataFrame({'county_fips': [f'48{i:03d}' for i in range(254)],
                            'county_name': [f'County {i}' for i in range(254)]})
        members = pd.DataFrame({'county_fips': ['48000', '48000', '48001'],
            'county_name': ['County 0', 'County 0', 'County 1'], 'utility_id': ['1', '2', '9'],
            'utility_name': ['Low', 'High', 'Unpriced'], 'utility_reports_ercot': [True, True, False],
            'utility_reports_other_grid': [False, False, True], 'utility_affiliation_unknown': [False] * 3})
        prices, _ = utility_prices(sales([
            ['1', 'Low', '2024', 'ERCO', 'A', 'Bundled', '1', '100', 'O', 's', 4],
            ['2', 'High', '2024', 'ERCO', 'A', 'Bundled', '2', '100', 'O', 's', 5],
        ]))
        summary, scenarios = county_ranges(ref, members, prices, 2024, 100, 60)
        self.assertEqual(len(summary), 254)
        self.assertEqual(len(scenarios), 2)
        first, second = summary.iloc[0], summary.iloc[1]
        self.assertEqual(first.proxy_annual_energy_mwh_100mw, 878400)
        self.assertEqual(first.proxy_annual_expenditure_min_100mw_usd, 8784000)
        self.assertEqual(first.proxy_annual_expenditure_max_100mw_usd, 17568000)
        self.assertFalse(first.proxy_state_fallback_used)
        self.assertFalse(first.proxy_candidate_coverage_incomplete)
        self.assertFalse(first.proxy_single_priced_utility)
        self.assertTrue(first.proxy_facility_exceeds_all_candidate_industrial_sales)
        self.assertTrue(second.proxy_state_fallback_used)
        self.assertTrue(second.proxy_candidate_coverage_incomplete)
        self.assertFalse(second.proxy_single_priced_utility)
        self.assertFalse(second.proxy_facility_exceeds_all_candidate_industrial_sales)
        self.assertEqual(second.proxy_price_min_usd_per_mwh, 60)
        self.assertEqual(second.proxy_price_basis, 'texas_industrial_average_fallback')
        self.assertEqual(second.county_ercot_affiliation_proxy, 'other_grid_reported_only')
        self.assertTrue(summary.proxy_annual_expenditure_min_100mw_usd.map(math.isfinite).all())
        self.assertFalse(summary.proxy_hourly_volatility_available.any())
        self.assertNotIn('mean_price_usd_per_mwh', summary)
        self.assertNotIn('annual_energy_cost_100mw_usd', summary)
