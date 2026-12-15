"""Tests for src/dimer_census.py (rules of docs/phase1-dataset.md, dimer census)."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import dimer_census as dc  # noqa: E402

CELL = 20.0


class CensusFrameTest(unittest.TestCase):
    """Atoms: 0 N3 host, 1 H+, 2 N3 ahead of the H, 3 N3 behind the host, 4 O far away."""

    def pos(self):
        return [[5.0, 5.0, 5.0], [6.05, 5.0, 5.0], [7.7, 5.0, 5.0], [2.5, 5.0, 5.0],
                [15.0, 15.0, 15.0]]

    def test_partner_is_the_free_n3_nearest_the_h(self):
        out = dc.census_frame(self.pos(), [1], [0, 2, 3], [0, 2, 3, 4], CELL)
        (h, r, dl), = out
        self.assertEqual(h, 1)
        self.assertAlmostEqual(r, 2.7)          # host-partner, not host-N3 behind (2.5)
        self.assertAlmostEqual(dl, 1.65 - 1.05)

    def test_n3_hosting_another_acidic_h_is_not_a_partner(self):
        pos = self.pos() + [[8.7, 5.0, 5.0]]     # 5: second H+ on atom 2
        out = dict((h, (r, dl)) for h, r, dl in
                   dc.census_frame(pos, [1, 5], [0, 2, 3], [0, 2, 3, 4], CELL))
        self.assertAlmostEqual(out[1][0], 2.5)   # partner is atom 3 now
        self.assertAlmostEqual(out[1][1], 3.55 - 1.05)

    def test_h_off_n3_is_set_apart(self):
        pos = self.pos()
        pos[4] = [6.05, 6.0, 5.0]                # O at 1.0 A from the H
        self.assertEqual(dc.census_frame(pos, [1], [0, 2, 3], [0, 2, 3, 4], CELL),
                         [(1, None, None)])

    def test_minimum_image(self):
        pos = [[0.5, 5.0, 5.0], [19.45, 5.0, 5.0], [17.8, 5.0, 5.0], [10.0, 10.0, 10.0]]
        (h, r, dl), = dc.census_frame(pos, [1], [0, 2], [0, 2, 3], CELL)
        self.assertAlmostEqual(r, 2.7)
        self.assertAlmostEqual(dl, 1.65 - 1.05)


class RulesTest(unittest.TestCase):
    def test_window_needs_400_frames_from_two_h(self):
        recs = [(1, 2.6, 0.6)] * 300 + [(2, 2.75, 0.6)] * 100
        res, _ = dc.window_rule(recs, [2.6])
        self.assertEqual(res[2.6][0], 400)
        self.assertTrue(res[2.6][2])
        res, _ = dc.window_rule(recs[:-1], [2.6])
        self.assertFalse(res[2.6][2])            # 399 frames
        res, _ = dc.window_rule([(1, 2.6, 0.6)] * 500, [2.6])
        self.assertFalse(res[2.6][2])            # one H only

    def test_bin_edges_and_off_frames(self):
        recs = [(1, 2.8, 0.6)] * 200 + [(2, 2.4, 0.6)] * 200 + [(3, None, None)] * 50
        res, _ = dc.window_rule(recs, [2.6])
        self.assertEqual(res[2.6][0], 200)       # [2.4, 2.8): 2.4 in, 2.8 out

    def test_run_dropped_only_if_every_window_is_covered(self):
        recs = [(h, t, 0.6) for t in (2.6, 2.8) for h in (1, 2) for _ in range(200)]
        self.assertTrue(dc.window_rule(recs, [2.6, 2.8])[1])
        self.assertFalse(dc.window_rule(recs, [2.6, 2.8, 3.8])[1])

    def test_delta_rule(self):
        recs = [(1, 2.7, k * 0.1 + 0.05) for k in range(5) for _ in range(20)]
        self.assertEqual(dc.delta_rule(recs), ([20] * 5, True))
        self.assertFalse(dc.delta_rule(recs[1:])[1])
        extra = [(1, 2.9, 0.05)] * 100 + [(1, 2.7, 0.55)] * 100 + [(1, None, None)]
        self.assertEqual(dc.delta_rule(recs[1:] + extra)[0], [19, 20, 20, 20, 20])

    def test_scan_finds_the_first_uncovered_target(self):
        recs = [(h, r, 0.6) for r in (2.9, 3.0, 3.1) for h in (1, 2) for _ in range(200)]
        res, first = dc.scan(recs, [2.9, 3.0, 3.1, 3.2, 3.3, 3.4])
        self.assertEqual([res[t][2] for t in (2.9, 3.0, 3.1, 3.2, 3.3, 3.4)],
                         [True, True, True, True, True, False])  # 3.3: [3.1, 3.5)
        self.assertEqual(first, 3.4)
        self.assertIsNone(dc.scan(recs, [3.0])[1])
        self.assertEqual(dc.SCAN[0], 2.9)
        self.assertEqual(dc.SCAN[-1], 4.6)


class PoolTest(unittest.TestCase):
    def test_stride_and_stop(self):
        text = ""
        for step in range(0, 31, 5):
            text += " 1\n i = {:8d}, time = {:.3f}, E = -1.0\nH 0 0 0\n".format(step, step / 2)
        got = [s for s, _ in dc.pool(text.split("\n"), stride=10, last_step=20)]
        self.assertEqual(got, [10, 20])


if __name__ == "__main__":
    unittest.main()
