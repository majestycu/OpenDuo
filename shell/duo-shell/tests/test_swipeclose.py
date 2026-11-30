import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from duoshell import swipeclose as sc  # noqa: E402


class Decide(unittest.TestCase):
    def test_waits_until_the_finger_has_moved(self):
        self.assertIsNone(sc.decide(0, -5, sc.UP, True))

    def test_claims_a_closing_swipe_at_the_list_end(self):
        self.assertEqual(sc.decide(2, -20, sc.UP, True), "claim")
        self.assertEqual(sc.decide(2, 20, sc.DOWN, True), "claim")

    def test_leaves_scrolling_sideways_and_the_wrong_way(self):
        self.assertEqual(sc.decide(2, -20, sc.UP, False), "deny")
        self.assertEqual(sc.decide(20, -5, sc.UP, True), "deny")
        self.assertEqual(sc.decide(0, 20, sc.UP, True), "deny")


class Release(unittest.TestCase):
    def test_closes_far_enough_or_on_a_flick(self):
        self.assertTrue(sc.closes(-sc.CLOSE_TRAVEL_PX, sc.UP))
        self.assertFalse(sc.closes(-40, sc.UP, 0.1))
        self.assertTrue(sc.closes(-40, sc.UP, sc.FLICK_PX_PER_MS))
        self.assertFalse(sc.closes(-10, sc.UP, 5.0))  # a flick needs FLICK_MIN_PX

    def test_fade_and_settle(self):
        self.assertEqual(sc.fade(0, sc.DOWN), 1.0)
        self.assertAlmostEqual(sc.fade(10_000, sc.DOWN), sc.FADE_FLOOR)
        self.assertEqual(sc.settle_offset(100.0, 0), 100.0)
        self.assertEqual(sc.settle_offset(100.0, sc.SETTLE_MS), 0.0)
        self.assertLess(sc.settle_offset(100.0, sc.SETTLE_MS / 2), 50.0)


if __name__ == "__main__":
    unittest.main()
