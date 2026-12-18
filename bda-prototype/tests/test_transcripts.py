import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from score_transcripts import distance, normalized, score


class Transcripts(unittest.TestCase):
    def test_distance(self):
        self.assertEqual(distance("kitten","sitting"),3)
        self.assertEqual(distance("","ಬಿಡಿಎ"),len("ಬಿಡಿಎ"))
        self.assertEqual(normalized("  ಕನ್ನಡ  ೧೨ "),"ಕನ್ನಡ ೧೨")

    def test_incomplete_and_errors(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            data = {"pages":{"test":{"raw":"ಕನ್ನಡ 9","suggested":"ಕನ್ನಡ 8"}}}
            ref = folder/"test.txt"
            ref.write_text("",encoding="utf8")
            with self.assertRaises(ValueError):
                score(folder,data)
            ref.write_text("ಕನ್ನಡ 8",encoding="utf8")
            result = score(folder,data)
            self.assertEqual(result["counts"]["raw_errors"],1)
            self.assertEqual(result["assisted_cer"],0)
