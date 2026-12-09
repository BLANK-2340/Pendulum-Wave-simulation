# Direct RK4 boundary checks, December 9, 2026

## Reproduced problem and bounded fix

Direct `rk4_step` previously accepted NaN state fields or nonpositive/nonfinite
lengths and could return NaN or infinity. Finite input states and derivatives
could also overflow at an intermediate state or the final weighted stage sum.
Regression tests failed against the previous implementation before the fix.

The public step now requires State, PendulumSpec and WaveConfig objects. Theta,
omega and dt must be finite built-in Python int/float values, excluding booleans;
dt and length must be positive. The physical coefficient gravity/length must
also be finite and positive. Each stage state, each derivative and the returned
state is checked for finite numeric values. Mixed integer/float arithmetic
overflow is normalized to ValueError. Inputs are immutable and are not changed
when a step fails. The original RK4 arithmetic and operation order are retained
for valid steps.

Only the spec's length is used by the differential equation and checked here.
Its index, oscillation count and period remain metadata, not a requirement that
custom lengths match the generated small-angle schedule. WaveConfig's existing
construction checks still apply. These checks do not validate arbitrary objects
forged by bypassing frozen dataclass construction.

## Verification

Six new test groups cover invalid states/dt/types, invalid lengths and overflow
or underflow of gravity/length, wrong boundary objects, damping overflow,
intermediate-state overflow, final weighted-sum overflow and mixed integer/float
conversion overflow. A short negligible-acceleration control agrees with linear
motion to the stated rounding tolerance; it is not an exact zero-gravity test.
An independent scalar RK4 implementation checks 27 combinations of damping,
initial state and dt. Full input-field snapshots verify no mutation. A simulation
iterator is also checked not to yield a failed step.

Run `python -W error -m unittest discover -s tests -v` for all 42 tests, then
`./scripts/verify_showcase.sh` for clean committed-archive verification, duplicate
CSV/GIF bytes, numerical-study recomputation and manifest checks. Local testing
uses Python 3.12.16 and installed Pillow 13.0.0; remote CI installs the documented
Pillow range on Python 3.10/3.12. Publication and CI outcomes are reported only
after they are observed.

The numerical artifacts, evidence manifest, schedule construction, energy
function, output writers, original root renderer, main.py and existing GIF are
unchanged. No new performance, accuracy or physical-validation result is claimed.

## Limits and next milestone

Rejecting nonfinite arithmetic is not a stability estimate, error bound, adaptive
step-size method or complete simulation-input audit. A large dt can still return
finite but inaccurate states. Simulation may already have yielded valid earlier
samples before a later step fails; stdout remains streaming. Dataclass creation
itself is not changed for State/PendulumSpec. Energy evaluation is a separate
interface and is not newly validated by this work.

This closes the planned bounded RK4 audit. Next rotate to the existing December
conformal demo: read current continuity and recheck keyboard input, invalid-input
recovery and saved-versus-live labels. Fix only an observed useful issue; do not
keep expanding pendulum guards or regenerate completed studies for commit counts.
