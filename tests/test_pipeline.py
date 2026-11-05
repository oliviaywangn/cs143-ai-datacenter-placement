import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import pandas as pd
from electricity.prices import normalize, clean, summarize, expected_intervals
from electricity.counties import build_reference, county_outputs, COVERAGE_COLUMNS, MAPPING_COLUMNS
from electricity.acquire import download, register, fetch

CONFIG = json.loads(Path('config.json').read_text())


def source(rows):
    return pd.DataFrame(rows, columns=['Delivery Date', 'Hour Ending', 'Repeated Hour Flag',
                                       'Settlement Point', 'Settlement Point Price'])


def normalized(rows):
    return normalize(source(rows), 'synthetic.csv', '', 2025)[0]


class PriceTests(unittest.TestCase):
    def test_dst_and_midnight(self):
        d = normalized([
            ['03/09/2025', '02:00', 'N', 'LZ_TEST', '10'],
            ['03/09/2025', '04:00', 'N', 'LZ_TEST', '20'],
            ['11/02/2025', '02:00', 'N', 'LZ_TEST', '30'],
            ['11/02/2025', '02:00', 'Y', 'LZ_TEST', '40'],
            ['12/31/2025', '24:00', 'N', 'LZ_TEST', '50'],
        ])
        self.assertEqual(d.interval_start_utc.dt.strftime('%Y-%m-%dT%H:%MZ').tolist(),
                         ['2025-03-09T07:00Z', '2025-03-09T08:00Z', '2025-11-02T06:00Z',
                          '2025-11-02T07:00Z', '2026-01-01T05:00Z'])
        self.assertEqual(d.iloc[0].interval_end_local, '2025-03-09T03:00:00-05:00')
        self.assertEqual(d.iloc[2].interval_end_local, '2025-11-02T01:00:00-06:00')
        self.assertTrue(d.quality_flag.eq('ok').all())
        self.assertEqual(len(clean([d])[0]), 5)

    def test_unresolved_flags_nonexistent_hours_and_bad_price(self):
        d = normalized([
            ['11/02/2025', '02:00', '', 'LZ_TEST', '1'],
            ['03/09/2025', '03:00', 'N', 'LZ_TEST', '1'],
            ['01/01/2025', '01:00', 'Y', 'LZ_TEST', '1'],
            ['01/01/2025', '25:00', 'N', 'LZ_TEST', '1'],
            ['01/01/2025', '02:00', 'N', 'LZ_TEST', 'not-a-number'],
            ['01/01/2025', '03:00', 'N', 'LZ_TEST', 'inf'],
        ])
        hourly, _, _, rejected = clean([d])
        self.assertEqual(len(rejected), 4)
        self.assertEqual(len(hourly), 2)
        self.assertTrue(hourly.price_usd_per_mwh.isna().all())

    def test_duplicates_conflicts_and_point_separation(self):
        rows = [
            ['01/01/2025', '01:00', 'N', 'LZ_NEW', '-10'],
            ['01/01/2025', '01:00', 'N', 'LZ_NEW', '-10'],
            ['01/01/2025', '02:00', 'N', 'LZ_NEW', '1000'],
            ['01/01/2025', '02:00', 'N', 'LZ_NEW', '2000'],
            ['01/01/2025', '01:00', 'N', 'HB_TEST', '1'],
            ['01/01/2025', '01:00', 'N', 'RESOURCE_NODE', '2'],
        ]
        d, excluded = normalize(source(rows), 'fixture', '', 2025)
        h, duplicates, conflicts, rejected = clean([d])
        self.assertEqual(len(duplicates), 2)
        self.assertEqual(len(conflicts), 2)
        self.assertEqual(len(h), 2)
        self.assertEqual(h.iloc[0].price_usd_per_mwh, -10)
        self.assertTrue(pd.isna(h.iloc[1].price_usd_per_mwh))
        self.assertEqual(excluded, {'HB_TEST': 1, 'RESOURCE_NODE': 1})
        annual, _ = summarize(h, {'LZ_NEW'}, CONFIG)
        self.assertEqual(annual.iloc[0].observed_interval_count, 1)
        self.assertEqual(annual.iloc[0].observed_energy_cost_100mw_usd, -1000)

    def test_known_cost_and_no_annualization(self):
        h = normalized([['01/01/2025', '01:00', 'N', 'LZ_TEST', '10'],
                        ['01/01/2025', '02:00', 'N', 'LZ_TEST', '20']])
        a, missing = summarize(h, {'LZ_TEST'}, CONFIG)
        a = a.iloc[0]
        self.assertEqual(a.observed_energy_cost_100mw_usd, 3000)
        self.assertTrue(pd.isna(a.annual_energy_cost_100mw_usd))
        self.assertEqual(a.std_price_usd_per_mwh, 5)
        self.assertEqual(a.missing_interval_count, 8758)
        self.assertEqual(len(missing), 8758)

    def test_full_leap_year_and_missing_interval(self):
        intervals = expected_intervals(2024)
        self.assertEqual(len(intervals), 8784)
        self.assertEqual(len(expected_intervals(2025)), 8760)
        local = intervals.tz_convert('America/Chicago')
        rows = [[t.strftime('%m/%d/%Y'), f'{t.hour + 1:02d}:00',
                 'Y' if t.fold else 'N', 'LZ_TEST', '10'] for t in local]
        h = normalize(source(rows), 'synthetic leap', '', 2024)[0]
        self.assertTrue(h.quality_flag.eq('ok').all())
        self.assertFalse(h.interval_start_utc.duplicated().any())
        config = dict(CONFIG, year=2024)
        a, _ = summarize(h, {'LZ_TEST'}, config)
        self.assertEqual(a.iloc[0].annual_energy_cost_100mw_usd, 8784000)
        a, _ = summarize(h.iloc[:-1], {'LZ_TEST'}, config)
        self.assertEqual(a.iloc[0].missing_interval_count, 1)
        self.assertTrue(pd.isna(a.iloc[0].annual_energy_cost_100mw_usd))

    def test_reject_wrong_product(self):
        with self.assertRaises(ValueError):
            normalize(pd.DataFrame({'Load': [100]}), 'wrong.csv', '', 2025)


class CountyTests(unittest.TestCase):
    def fixture(self, folder):
        config = dict(CONFIG, coverage_file=str(Path(folder) / 'coverage.csv'),
                      associations_file=str(Path(folder) / 'associations.csv'))
        coverage = pd.DataFrame([
            ['48001', 'inside', 'test evidence', '2025', 'reviewed_crosswalk', True, 'synthetic'],
            ['48003', 'partial', 'test evidence', '2025', 'reviewed_crosswalk', True, 'synthetic'],
            ['48005', 'outside', 'test evidence', '2025', 'reviewed_crosswalk', True, 'synthetic'],
        ], columns=COVERAGE_COLUMNS)
        mappings = pd.DataFrame([
            ['48001', 'LZ_TEST', 'reviewed_crosswalk', 'test evidence', '2025', 'high', '', False, True, 'synthetic'],
            ['48003', 'LZ_TEST', 'reviewed_crosswalk', 'test evidence', '2025', 'high', '', False, True, 'synthetic'],
            ['48003', 'LZ_OTHER', 'reviewed_crosswalk', 'test evidence', '2025', 'high', '', False, True, 'synthetic'],
        ], columns=MAPPING_COLUMNS)
        coverage.to_csv(config['coverage_file'], index=False)
        mappings.to_csv(config['associations_file'], index=False)
        return config, coverage, mappings

    def test_supported_single_split_outside_and_unknown(self):
        with tempfile.TemporaryDirectory() as folder:
            config, _, _ = self.fixture(folder)
            r, mapping = build_reference(config, {'LZ_TEST', 'LZ_OTHER'})
            h = normalized([['01/01/2025', '01:00', 'N', 'LZ_TEST', '10'],
                            ['01/01/2025', '01:00', 'N', 'LZ_OTHER', '20']])
            a, _ = summarize(h, {'LZ_TEST', 'LZ_OTHER'}, config)
            county, scenarios, review = county_outputs(r, mapping, a, 2025)
            c = county.set_index('county_fips')
            self.assertEqual(len(county), 254)
            self.assertEqual(c.loc['48001', 'mean_price_usd_per_mwh'], 10)
            self.assertEqual(c.loc['48003', 'mapping_status'], 'multiple_zones')
            self.assertTrue(pd.isna(c.loc['48003', 'mean_price_usd_per_mwh']))
            self.assertEqual(c.loc['48005', 'mapping_status'], 'outside')
            self.assertTrue(pd.isna(c.loc['48005', 'mean_price_usd_per_mwh']))
            self.assertEqual(len(scenarios), 2)
            self.assertEqual(len(review), 252)

    def test_stale_mapping_unknown_zone_duplicate_and_outside_association(self):
        with tempfile.TemporaryDirectory() as folder:
            config, coverage, mappings = self.fixture(folder)
            mappings.loc[0, 'mapping_vintage'] = '2023'
            mappings.to_csv(config['associations_file'], index=False)
            r, _ = build_reference(config, {'LZ_TEST', 'LZ_OTHER'})
            self.assertEqual(r.set_index('county_fips').loc['48001', 'mapping_status'], 'unresolved')
            with self.assertRaises(ValueError):
                build_reference(config, {'LZ_TEST'})
            pd.concat([mappings, mappings.iloc[:1]]).to_csv(config['associations_file'], index=False)
            with self.assertRaises(ValueError):
                build_reference(config, {'LZ_TEST', 'LZ_OTHER'})
            mappings.to_csv(config['associations_file'], index=False)
            coverage.loc[0, 'ercot_coverage_status'] = 'outside'
            coverage.to_csv(config['coverage_file'], index=False)
            with self.assertRaises(ValueError):
                build_reference(config, {'LZ_TEST', 'LZ_OTHER'})


class AcquisitionTests(unittest.TestCase):
    def test_discovery_uses_delivery_year_not_posting_year(self):
        listing = Path('data/raw/evidence/ercot_13060_listing.html')
        calls = []
        def cached_download(url, path, *args, **kwargs):
            calls.append((url, str(path)))
            return listing if str(path).endswith('.html') else Path(path)
        with patch('electricity.acquire.download', side_effect=cached_download):
            fetch(CONFIG)
        self.assertEqual(len(calls), 3)
        self.assertIn('doclookupId=1177667469', calls[1][0])
        self.assertIn('DAMLZHBSPP_2025.zip', calls[1][1])

    def test_bounded_retries_and_immutable_raw(self):
        with tempfile.TemporaryDirectory() as folder:
            with patch('electricity.acquire.urlopen', side_effect=OSError('offline')) as request, patch('electricity.acquire.time.sleep'):
                with self.assertRaises(RuntimeError):
                    download('https://example.invalid', Path(folder) / 'test.zip', attempts=2)
                self.assertEqual(request.call_count, 2)
            path = Path(folder) / 'source.csv'
            path.write_text('original')
            with patch('electricity.acquire.MANIFEST', Path(folder) / 'manifest.jsonl'):
                register(path)
                path.write_text('changed')
                with self.assertRaises(ValueError):
                    register(path)


if __name__ == '__main__':
    unittest.main()
