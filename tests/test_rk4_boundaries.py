"""Direct RK4 boundary tests with independent analytic/scalar controls."""

import math
from dataclasses import asdict
import unittest

from pendulum_wave.physics import PendulumSpec, State, WaveConfig, make_specs, rk4_step, simulate


class Rk4BoundaryTests(unittest.TestCase):
    def test_invalid_initial_states_and_time_steps_are_rejected(self):
        config = WaveConfig(count=1)
        spec = make_specs(config)[0]
        invalid = (True, "1", None, float("nan"), float("inf"), 10**1000)
        for value in invalid:
            for state in (State(value, 0), State(0, value)):
                with self.subTest(state=str(state)[:70]), self.assertRaises(ValueError):
                    rk4_step(state, spec, config, .01)
            with self.subTest(dt=str(value)[:30]), self.assertRaises(ValueError):
                rk4_step(State(0, 0), spec, config, value)
        for dt in (0, -1):
            with self.assertRaises(ValueError):
                rk4_step(State(0, 0), spec, config, dt)

    def test_invalid_lengths_and_unrepresentable_coefficients_are_rejected(self):
        config = WaveConfig(count=1)
        for length in (0, -1, True, "1", None, float("nan"), float("inf"), 10**1000, 5e-324):
            spec = PendulumSpec(0, 1, 1., length)
            with self.subTest(length=str(length)[:30]), self.assertRaises(ValueError):
                rk4_step(State(.2, .1), spec, config, .01)
        # Finite positive length and gravity, but their quotient underflows.
        with self.assertRaises(ValueError):
            rk4_step(State(.2, .1), PendulumSpec(0, 1, 1., 1e308),
                     WaveConfig(count=1, gravity=5e-324), .01)

    def test_wrong_boundary_objects_are_rejected(self):
        config = WaveConfig(count=1)
        spec = make_specs(config)[0]
        for state, pendulum, model in ((None, spec, config), ((0., 0.), spec, config),
                                       (State(0, 0), None, config), (State(0, 0), spec, None)):
            with self.subTest(state=state, spec=pendulum, config=model), self.assertRaises(ValueError):
                rk4_step(state, pendulum, model, .01)

    def test_nonfinite_derivatives_intermediate_and_final_states_are_rejected(self):
        # Damping * omega overflows, followed by invalid RK stage arithmetic.
        with self.assertRaises(ValueError):
            rk4_step(State(.1, 2.), PendulumSpec(0, 1, 1., 1.),
                     WaveConfig(count=1, damping=1e308), .01)
        # Built-in integer operands can overflow when converted by mixed
        # float arithmetic; this must also become a domain-level ValueError.
        with self.assertRaises(ValueError):
            rk4_step(State(.1, 2), PendulumSpec(0, 1, 1., 1.),
                     WaveConfig(count=1, damping=10**308), .01)
        # Finite derivative but the first intermediate theta overflows.
        with self.assertRaises(ValueError):
            rk4_step(State(1e308, 1e308), PendulumSpec(0, 1, 1., 1.),
                     WaveConfig(count=1, damping=0), 4.)
        # Stage states/derivatives fit, but the final weighted stage sum overflows.
        with self.assertRaises(ValueError):
            rk4_step(State(0., 4e307), PendulumSpec(0, 1, 1., 1.),
                     WaveConfig(count=1, damping=0), 1e-308)

    def test_negligible_acceleration_linear_motion_control(self):
        # g/L is tiny but representable. Over this short step its contribution
        # rounds below the target tolerance; omega remains effectively constant.
        config = WaveConfig(count=1, gravity=1e-200, damping=0.)
        spec = PendulumSpec(0, 1, 1., 1.)
        observed = rk4_step(State(.25, -.5), spec, config, .125)
        self.assertAlmostEqual(observed.theta, .1875, places=15)
        self.assertAlmostEqual(observed.omega, -.5, places=15)

    def test_valid_steps_match_independent_scalar_rk4_and_do_not_mutate(self):
        def oracle(theta, omega, length, gravity, damping, dt):
            def f(t, w):
                return w, -(gravity / length) * math.sin(t) - damping * w
            a, b = f(theta, omega)
            c, d = f(theta + dt*a/2, omega + dt*b/2)
            e, f_value = f(theta + dt*c/2, omega + dt*d/2)
            g, h = f(theta + dt*e, omega + dt*f_value)
            return theta + dt*(a+2*c+2*e+g)/6, omega + dt*(b+2*d+2*f_value+h)/6

        for damping in (0., .0006, .5):
            config = WaveConfig(count=1, damping=damping)
            spec = make_specs(config)[0]
            for theta, omega in ((0., 0.), (.3, -.2), (-1., 2.)):
                for dt in (.001, .01, .1):
                    state = State(theta, omega)
                    before = tuple(asdict(value) for value in (state, spec, config))
                    result = rk4_step(state, spec, config, dt)
                    expected = oracle(theta, omega, spec.length, config.gravity, damping, dt)
                    self.assertAlmostEqual(result.theta, expected[0], places=14)
                    self.assertAlmostEqual(result.omega, expected[1], places=14)
                    self.assertEqual(tuple(asdict(value) for value in (state, spec, config)), before)
                    self.assertTrue(math.isfinite(result.theta) and math.isfinite(result.omega))
        # An invalid step must not be yielded by the simulation iterator.
        iterator = simulate(WaveConfig(count=1, damping=1e308), .01, .01, [State(.1, 2.)])
        self.assertEqual(next(iterator)[0], 0.)
        with self.assertRaises(ValueError):
            next(iterator)


if __name__ == "__main__":
    unittest.main()
