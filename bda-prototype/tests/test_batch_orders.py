import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from batch_orders import run
from integrations import nic_preview


class BatchTests(unittest.TestCase):
    def test_duplicate_and_revised_order(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            src = root / "pdfs"
            src.mkdir()
            for name, data in zip(("a", "b", "c"), (b"first", b"first", b"revised")):
                (src / (name + ".pdf")).write_bytes(data)
            with patch("batch_orders.extract_order", return_value={"structured_order": {"case_number": "WP/42/2026"}}):
                rows = run(root / "intake", src)
                self.assertEqual([r["status"] for r in rows], ["new","duplicate","revised_order_candidate"])
                self.assertEqual(rows[2]["prior_sha256"], rows[0]["sha256"])

    def test_preview_fields(self):
        row = dict(id=1, reviewer="legal", case_reference="WP/42/2026", direction="Consider representation",
                   due_date="2026-12-30", officer="wing", case_links=[{"kind":"appeal"},{"withdrawn_at":"2026-12-10"}])
        preview = nic_preview(row)
        self.assertIsNone(preview["payload"]["FileNo"])
        self.assertEqual(preview["payload"]["OperativeDirection"], row["direction"])
        self.assertEqual(preview["caseLinks"], [{"kind":"appeal"}])
