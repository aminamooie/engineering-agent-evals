"""Compare regenerated problem inputs with the recorded ones. No solver runs here."""

import unittest

from . import specialist as m

RECORDED = {"pulse_s": 0.000143283123992644, "cells": 20, "storage_m3_per_bar": [18.25, 21.5]}


class Inputs(unittest.TestCase):
    def test_the_last_digit_may_differ_between_operating_systems(self):
        on_linux = RECORDED | {"pulse_s": 0.00014328312399264405}
        self.assertNotEqual(on_linux, RECORDED)
        self.assertTrue(m.same_inputs(on_linux, RECORDED))

    def test_any_real_difference_is_refused(self):
        for change in (
            {"pulse_s": 0.000143283124},
            {"cells": 21},
            {"storage_m3_per_bar": [18.25, 21.5000001]},
            {"storage_m3_per_bar": [18.25]},
            {"end_s": 1.0},
        ):
            with self.subTest(change):
                self.assertFalse(m.same_inputs(RECORDED | change, RECORDED))
        self.assertFalse(m.same_inputs({"cells": 20}, RECORDED))


if __name__ == "__main__":
    unittest.main()
