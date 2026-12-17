import hashlib
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import census_input as ci


class Ingestion(unittest.TestCase):
    def test_snapshot_has_full_scope(self):
        rows = ci.load_snapshot(ci.SNAPSHOT)
        self.assertEqual(len(rows), 312)
        self.assertEqual(len({r['fips'] for r in rows}), 52)
        self.assertNotIn('72', {r['fips'] for r in rows})
        self.assertEqual({r['year'] for r in rows}, set(range(2021, 2027)))

    def test_snapshot_hash_fails_closed(self):
        with TemporaryDirectory() as tmp:
            broken = Path(tmp) / 'broken.csv'
            broken.write_bytes(ci.SNAPSHOT.read_bytes() + b'\n')
            with self.assertRaisesRegex(ValueError, 'snapshot.*does not match'):
                ci.load_snapshot(broken)

    def test_bad_raw_cache_is_not_replaced(self):
        with TemporaryDirectory() as tmp:
            raw = Path(tmp) / ci.LOCK['filename']
            raw.write_bytes(b'incorrect')
            with self.assertRaisesRegex(ValueError, 'source.*does not match'):
                ci.acquire(Path(tmp))
            self.assertEqual(raw.read_bytes(), b'incorrect')

    def test_row_identity_failure_rejected(self):
        rows = ci.load_snapshot(ci.SNAPSHOT)
        rows[0]['natural'] += 1
        with self.assertRaisesRegex(ValueError, 'accounting identity'):
            ci.validate(rows)

    def test_incomplete_panel_rejected(self):
        rows = ci.load_snapshot(ci.SNAPSHOT)
        with self.assertRaisesRegex(ValueError, 'coverage'):
            ci.validate(rows[:-1])

    def test_duplicate_key_rejected(self):
        rows = ci.load_snapshot(ci.SNAPSHOT)
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            ci.validate(rows + [dict(rows[0])])

    def test_national_crosscheck_not_just_row_identities(self):
        rows = ci.load_snapshot(ci.SNAPSHOT)
        state = next(r for r in rows if r['fips'] == '48' and r['year'] == 2026)
        state['domestic'] += 1
        state['residual'] -= 1
        state['net_mig'] += 1
        with self.assertRaisesRegex(ValueError, 'state sum'):
            ci.validate(rows)

    def test_locked_snapshot_bytes(self):
        lock = json.loads((ci.ROOT / 'data/source-lock.json').read_text(encoding='utf-8'))
        self.assertEqual(hashlib.sha256(ci.SNAPSHOT.read_bytes()).hexdigest(), lock['snapshot_sha256'])


if __name__ == '__main__':
    unittest.main()
