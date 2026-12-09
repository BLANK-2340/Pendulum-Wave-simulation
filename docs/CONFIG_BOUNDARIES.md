# Configuration and derived-schedule boundaries

## Observed failures and fix, December 9, 2026

Finite input fields alone did not ensure a usable schedule. For example,
`WaveConfig(sync_time=1e-200)` produced zero lengths; `simulate(..., duration=0,
dt=.01)` yielded an initial state for that invalid geometry. Larger durations
would then divide by zero. `sync_time=1e200` raised an unclassified arithmetic
overflow, while large gravity combined with a large period could produce infinite
lengths. A positive subnormal length could also produce infinite `gravity/length`.
New regressions failed against the previous implementation before the fix.

WaveConfig now requires actual Python integers for count and base oscillations.
Its real-valued fields accept finite built-in Python int/float numbers, excluding
booleans; unsupported types and oversized integers raise ValueError. Existing
count, sign and damping constraints are retained. No arbitrary upper bound on
gravity, synchronization time or oscillation count was added.

`make_specs` retains the existing period/length calculation and checks every
derived period, length and `gravity/length` coefficient for finite positivity.
Arithmetic overflow is normalized to ValueError. If any member is invalid, no
schedule tuple is returned. Simulation validates the entire schedule before
yielding its time-zero state, and CSV/GIF entry points therefore reject bad
geometry before producing output. Derived validation occurs at schedule
construction, not at WaveConfig construction.

## Tests and preservation

Six test groups cover underflow, overflow and invalid numeric types; both count
boundaries; a schedule whose first four coefficients fit but fifth overflows;
rejection before initial state/stdout/CSV/GIF or parent-directory creation;
unchanged default float results; and five valid parameter regimes against an
80-digit Decimal oracle with rearranged arithmetic. The oracle uses the same
binary64 pi constant deliberately, isolating schedule arithmetic rather than
claiming an exact physical period. Valid extreme-scale cases remain accepted.

The existing numerical artifacts and manifest are preserved byte for byte. The
convergence and energy-drift validators must pass without rewriting their
measurements. RK4, energy evaluation, output writers, original main.py, root
renderer and existing GIF are unchanged. No new accuracy, speed or physical
validation result is claimed.

Run `python -W error -m unittest discover -s tests -v` and
`./scripts/verify_showcase.sh` for the complete 36-test and clean-archive checks.
Local checks use Python 3.12.16 and the already installed Pillow 13.0.0; CI installs
the documented Pillow range on Python 3.10/3.12. Actual publication/CI outcomes
are reported separately after observation.

## Limits and next step

The current binary64 operation order is retained, so some mathematically
representable results with overflowing/underflowing intermediate operations are
rejected rather than recovered through rescaling. Finite positive coefficients
do not establish RK4 stability for a chosen dt or finite states for arbitrary
initial conditions. Directly constructed PendulumSpec/State objects remain
separate interfaces. This is not an exhaustive integrator-input audit.

Next concrete check: test direct RK4 calls for invalid spec/state inputs and
nonfinite intermediate or returned states. Keep any fix bounded and preserve the
existing studies; do not regenerate evidence merely for activity counts.
