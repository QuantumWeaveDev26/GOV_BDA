import unittest
from kannada_model import model, preview, suggest
from train_kannada import fit


class KannadaHints(unittest.TestCase):
    def test_reproducible(self):
        self.assertEqual(fit(), model())

    def test_keep_numbers_and_original(self):
        raw = "ಸ೦ಖ್ಯೆ ೨೦/೩ ಬೆ೦ಗಳೂರು 109/7"
        self.assertEqual(preview(raw, suggest(raw)), "ಸಂಖ್ಯೆ ೨೦/೩ ಬೆಂಗಳೂರು 109/7")
        self.assertTrue(raw.startswith("ಸ೦ಖ್ಯೆ"))
        self.assertFalse(suggest("ಸಂಖ್ಯೆ ೯೦ ಬೆಂಗಳೂರು ೨೦೨೬ 123/1 ೦೦೦೦೦ ೫೦೦೦೦"))

    def test_non_kannada(self):
        self.assertEqual(suggest("BDA shall verify survey 90/1"), [])
