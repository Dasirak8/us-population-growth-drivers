import csv
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from tempfile import TemporaryDirectory

import analyze


class PopulationAnalysis(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.output = Path(cls.temp.name)
        analyze.build(cls.output)

    def read_csv(self, name):
        with (self.output / name).open(encoding='utf-8', newline='') as source:
            return list(csv.DictReader(source))

    def test_count_and_rate_rankings_have_different_leaders(self):
        rows = self.read_csv('state_rankings.csv')
        self.assertEqual(len(rows), 51)
        self.assertEqual(rows[0]['name'], 'Texas')
        self.assertEqual(next(r['name'] for r in rows if r['rate_rank'] == '1'), 'Idaho')
        self.assertEqual(sum(int(r['growth']) < 0 for r in rows), 18)

    def test_national_bridge_reconciles_annual_growth(self):
        rows = self.read_csv('national_bridge.csv')
        self.assertEqual(len(rows), 6)
        latest = rows[-1]
        self.assertEqual(int(latest['growth']), 507881)
        self.assertEqual(int(latest['delta_growth']), -1274997)
        self.assertEqual(int(latest['delta_international']), -1284729)
        parts = ('delta_natural', 'delta_domestic', 'delta_international', 'delta_residual')
        self.assertEqual(sum(int(latest[k]) for k in parts), int(latest['delta_growth']))

    def test_state_deltas_reconcile_to_national(self):
        rows = self.read_csv('state_rankings.csv')
        self.assertEqual(sum(int(r['delta_growth']) for r in rows), -1274997)
        self.assertEqual(sum(int(r['delta_international']) for r in rows), -1284729)

    def test_svg_is_accessible_xml_with_computed_values(self):
        chart = self.output / 'population-growth.svg'
        root = ET.parse(chart).getroot()
        self.assertEqual(root.get('role'), 'img')
        text = ' '.join(root.itertext())
        for expected in ('1,782,878', '507,881', '1,284,729', 'Texas', 'Idaho'):
            self.assertIn(expected, text)

    def test_offline_outputs_are_byte_reproducible(self):
        with TemporaryDirectory() as tmp:
            again = Path(tmp)
            analyze.build(again)
            for name in analyze.OUTPUTS:
                self.assertEqual((again / name).read_bytes(), (self.output / name).read_bytes(), name)


if __name__ == '__main__':
    unittest.main()
