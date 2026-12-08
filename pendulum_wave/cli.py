"""Command-line CSV exporter for headless pendulum-wave simulations."""

from __future__ import annotations
import argparse
import csv
import itertools
import math
import os
from pathlib import Path
import sys
import tempfile
from typing import TextIO
from .physics import WaveConfig, make_specs, simulate


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--duration", type=float, default=4.0)
    parser.add_argument("--dt", type=float, default=1.0 / 120.0)
    parser.add_argument("--count", type=int, default=27)
    parser.add_argument("--sync-time", type=float, default=32.0)
    parser.add_argument("--base-oscillations", type=int, default=25)
    parser.add_argument("--angle-deg", type=float, default=24.0)
    parser.add_argument("--damping", type=float, default=0.0006)
    parser.add_argument("--output", type=Path,
                        help="new CSV path (existing paths are refused); stdout when omitted")
    return parser


def write_csv(args: argparse.Namespace) -> int:
    config = WaveConfig(count=args.count, sync_time=args.sync_time,
                        base_oscillations=args.base_oscillations,
                        initial_angle=math.radians(args.angle_deg), damping=args.damping)
    specs = make_specs(config)
    samples = simulate(config, args.duration, args.dt)
    # The iterator validates lazily. Consume its initial state before touching
    # either an output file or stdout, then put that sample back into the stream.
    samples = itertools.chain((next(samples),), samples)

    def emit(handle: TextIO) -> int:
        writer = csv.writer(handle, lineterminator="\n")
        header = ["time_s"]
        for spec in specs:
            header.extend((f"p{spec.index}_theta_rad", f"p{spec.index}_omega_rad_s"))
        writer.writerow(header)
        rows = 0
        for time_s, states in samples:
            row: list[float] = [time_s]
            for state in states:
                row.extend((state.theta, state.omega))
            writer.writerow(row)
            rows += 1
        return rows

    if args.output is None:
        emit(sys.stdout)
        return 0
    # lexists also rejects dangling symlinks. The later hard-link operation is
    # the authoritative no-clobber check if a competing writer creates a path.
    if os.path.lexists(args.output):
        raise FileExistsError(f"output path already exists: {args.output}")
    handle = tempfile.NamedTemporaryFile(mode="w", newline="", encoding="utf-8",
                                         dir=args.output.parent, prefix=".pendulum-csv-",
                                         delete=False)
    temporary = Path(handle.name)
    try:
        with handle:
            rows = emit(handle)
        # Same-directory hard linking publishes a completed file atomically
        # without replacing any destination, including a symlink.
        os.link(temporary, args.output)
    finally:
        temporary.unlink()
    print(f"wrote {rows} rows for {config.count} pendulums to {args.output}", file=sys.stderr)
    return 0


def main(argv: list[str] | None = None) -> int:
    return write_csv(build_parser().parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
