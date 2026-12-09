"""Independent configuration and derived-schedule boundary regressions."""

import contextlib
from decimal import Decimal, localcontext
import io
import math
from pathlib import Path
import tempfile
import unittest

from pendulum_wave.cli import main
from pendulum_wave.physics import WaveConfig, make_specs, simulate
from pendulum_wave.render import render_gif


class ConfigBoundaryTests(unittest.TestCase):
    def test_finite_inputs_cannot_produce_degenerate_specs(self):
        cases = [dict(sync_time=1e-200), dict(sync_time=1e200),
                 dict(gravity=1e308, sync_time=1000., base_oscillations=1),
                 dict(sync_time=1e-154, base_oscillations=1, count=1),
                 dict(sync_time=1e-160),
                 dict(base_oscillations=10**1000)]
        for kwargs in cases:
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                make_specs(WaveConfig(**kwargs))

    def test_count_and_oscillation_types_are_actual_integers(self):
        for key in ("count", "base_oscillations"):
            for value in (True, False, 2.0, 2.5, "2", None, float("nan"), float("inf")):
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    WaveConfig(**{key: value})

    def test_numeric_configuration_rejects_invalid_types_and_overflow(self):
        for key in ("gravity", "sync_time", "initial_angle", "damping"):
            for value in (True, False, "1", None, float("nan"), float("inf"), 10**1000):
                with self.subTest(key=key, value=str(value)[:20]), self.assertRaises(ValueError):
                    WaveConfig(**{key: value})

    def test_valid_lengths_match_decimal_schedule_oracle(self):
        # Decimal rearranges the arithmetic independently and does not square
        # the implementation's intermediate float period.
        for gravity, sync_time, base in ((9.81, 32., 25), (1e308, 1e-150, 1),
                                          (1e-308, 1e150, 1), (1., 8., 2), (1e308, 32., 25)):
            config = WaveConfig(count=3, gravity=gravity, sync_time=sync_time,
                                base_oscillations=base)
            for index, spec in enumerate(make_specs(config)):
                with localcontext() as context:
                    context.prec = 80
                    cycles = Decimal(base + index)
                    pi = Decimal.from_float(math.pi)
                    expected = (Decimal.from_float(gravity) * Decimal.from_float(sync_time)**2
                                / (4 * pi**2 * cycles**2))
                    self.assertTrue(math.isclose(spec.length, float(expected), rel_tol=1e-13))
                    self.assertTrue(math.isclose(spec.period, sync_time / (base + index), rel_tol=1e-15))
                self.assertGreater(spec.length, 0)
                self.assertTrue(math.isfinite(spec.length))
                self.assertGreater(gravity / spec.length, 0)
                self.assertTrue(math.isfinite(gravity / spec.length))

    def test_default_schedule_bytes_and_count_boundaries_are_preserved(self):
        config = WaveConfig()
        specs = make_specs(config)
        expected = tuple((config.sync_time / (25 + i),
                          config.gravity * (config.sync_time / (25 + i) / (2 * math.pi))**2)
                         for i in range(27))
        self.assertEqual(tuple((s.period, s.length) for s in specs), expected)
        for count in (1, 10000):
            self.assertEqual(len(make_specs(WaveConfig(count=count))), count)
        for count in (0, 10001):
            with self.assertRaises(ValueError):
                WaveConfig(count=count)

    def test_bad_schedule_is_rejected_before_state_or_output(self):
        # First four frequencies fit in binary64; the fifth overflows. A
        # partially valid schedule must not yield even its initial state.
        self.assertEqual(len(make_specs(WaveConfig(count=4, sync_time=2e-153,
                                                   base_oscillations=1))), 4)
        with self.assertRaises(ValueError):
            next(simulate(WaveConfig(count=5, sync_time=2e-153, base_oscillations=1), 0, .01))
        config = WaveConfig(sync_time=1e-200)
        with self.assertRaises(ValueError):
            next(simulate(config, 0, .01))
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream), self.assertRaises(ValueError):
            main(["--sync-time", "1e-200", "--duration", "0"])
        self.assertEqual(stream.getvalue(), "")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaises(ValueError):
                main(["--sync-time", "1e-200", "--duration", "0", "--output", str(root / "bad.csv")])
            with self.assertRaises(ValueError):
                render_gif(root / "nested" / "bad.gif", config, duration=0, width=200, height=200)
            self.assertEqual(list(root.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
