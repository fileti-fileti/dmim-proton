"""Tests for src/prep_seed_runs.py (composition table; the swap itself: test_swap_na_h)."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import prep_seed_runs as p  # noqa: E402

LEGACY = " ".join((ROOT / "docs" / "legacy-data.md").read_text().split())


class CompsTest(unittest.TestCase):
    def test_dmim_seeds_unchanged(self):
        self.assertEqual(p.COMPS["1-1"], (19.46, "n10", 64, 2))
        self.assertEqual(p.COMPS["1-4"], (18.20, "n09", 64, 2))
        self.assertEqual(p.COMPS["1-8"], (17.53, "n11", 48, 2))
        self.assertEqual(p.run_name("1-4"), "hfsi-dmim-1-4")
        self.assertEqual(p.base_of("1-8"), "DMIm")

    def test_im_seed(self):
        self.assertIn("| `imidazol/` | NaFSI:Im 1:4 (9 Na, 36 Im) | 414 | {:.2f} |".format(
            p.COMPS["im-1-4"][0]), LEGACY)
        self.assertEqual(p.run_name("im-1-4"), "hfsi-im-1-4")
        self.assertEqual((p.base_of("im-1-4"), p.ratio_of("im-1-4")), ("Im", "1-4"))
        self.assertEqual(p.COMPS["im-1-4"][1:], (p.COMPS["1-1"][1:]))   # n10, 64 x 2 as 4618


if __name__ == "__main__":
    unittest.main()
