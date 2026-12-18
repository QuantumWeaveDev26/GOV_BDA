from pathlib import Path
import tempfile
import json
import unittest
from unittest.mock import patch

import public_orders as orders


class Sync(unittest.TestCase):
    def test_mirror_merge_and_retry(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            index = root / "orders.json"
            def item(n):
                return dict(cnr=f"KAHC01{n:010}", case_number=f"WP/{n}/2026", disposal_nature="DISPOSED", key=str(n))
            old = dict(item(1), portal="eCourts")
            index.write_text(json.dumps([old]))
            feed = {n:item(n) for n in range(1,5)}
            feed[4]["disposal_nature"] = "PENDING"
            with patch.multiple(orders, ROOT=root, INDEX=index), patch.object(orders, "bda_orders", return_value=feed), \
                    patch.object(orders, "download_pdf", side_effect=[ValueError("unavailable"), b"document", b"retry"]) as fetch, \
                    patch.object(orders, "summarize", side_effect=lambda row, data: row):
                first = orders.sync_latest(2026)
                self.assertEqual((first["added"], len(first["failures"])), (1, 1))
                self.assertEqual(orders.sync_latest(2026)["added"], 1)
                self.assertEqual(orders.sync_latest(2026)["added"], 0)
                self.assertEqual(fetch.call_count, 3)
                rows = json.loads(index.read_text())
                self.assertIn(old, rows)
                self.assertEqual(len(rows), 3)

    def test_limit(self):
        with self.assertRaises(ValueError):
            orders.sync_latest(2026, 100)
