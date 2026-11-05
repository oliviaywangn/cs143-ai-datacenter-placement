import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import pandas as pd
from electricity.geography import join_counties, propose_candidates
from electricity.station_pilot import station_candidates
from electricity.acquire import register


class GeographyTests(unittest.TestCase):
    def test_county_matching_is_exact_after_normalization(self):
        ref = pd.DataFrame({'county_fips': ['48123'], 'county_name': ['DeWitt County']})
        service = pd.DataFrame({'County': ['De Witt'], 'utility_id': ['1']})
        self.assertEqual(join_counties(service, ref).iloc[0].county_fips, '48123')
        with self.assertRaises(ValueError):
            join_counties(pd.DataFrame({'County': ['DEW']}), ref)

    def test_candidates_do_not_approve_baseline_or_exhaustiveness(self):
        evidence = pd.DataFrame({'county_fips': ['48001'], 'utility_id': ['1015'], 'utility_name': ['Austin Energy']})
        rules = pd.DataFrame({'utility_id': ['1015'], 'load_zone': ['LZ_AEN'],
                              'zone_source': ['official evidence'], 'rule_notes': ['selected year']})
        row = propose_candidates(evidence, rules).iloc[0]
        self.assertFalse(row.approved)
        self.assertTrue(row.needs_manual_review)
        self.assertIn('NOT exhaustive', row.notes)
        self.assertEqual(row.mapping_vintage, '2025')

    def test_electrical_join_keeps_ambiguity_and_unknown_counties(self):
        points = pd.DataFrame({'county': ['Anderson', 'AND', 'Anderson'],
                               'status': ['Active', 'Active', 'Inactive'],
                               'region': ['ERCOT'] * 3, 'stationcode': ['S1'] * 3})
        buses = pd.DataFrame({'SUBSTATION': ['S1', 'S1'], 'SETTLEMENT_LOAD_ZONE': ['LZ_NORTH', 'LZ_SOUTH']})
        noies = pd.DataFrame({'SUBSTATION': ['S1'], 'NOIE': ['LZ_LCRA']})
        ref = pd.DataFrame({'county_fips': ['48001'], 'county_name': ['Anderson County']})
        out, rejected, stats = station_candidates(points, buses, noies, ref)
        self.assertEqual(len(out), 1)
        self.assertEqual(out.iloc[0].competitive_zone_candidates, 'LZ_NORTH|LZ_SOUTH')
        self.assertEqual(out.iloc[0].possible_noie_zones, 'LZ_LCRA')
        self.assertFalse(out.iloc[0].candidate_set_complete)
        self.assertEqual(stats['active_ercot_service_rows'], 2)
        self.assertEqual(stats['unmatched_county_rows'], 1)
        self.assertEqual(rejected.iloc[0]['county'], 'AND')

    def test_later_provenance_preserves_original_registration(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / 'raw.csv'
            p.write_text('original')
            manifest = Path(folder) / 'manifest.jsonl'
            with patch('electricity.acquire.MANIFEST', manifest):
                before = register(p)
                after = register(p, 'https://example.org/source.csv', '2025')
                self.assertEqual(before['sha256'], after['sha256'])
                self.assertIsNone(before['source_url'])
                self.assertEqual(after['source_url'], 'https://example.org/source.csv')
                self.assertEqual(len(manifest.read_text().splitlines()), 2)
                self.assertIsNone(after['downloaded_at_utc'])
