# CSV export safety

## Observed defect and compatibility change

The previous task-owned CSV exporter opened its destination in truncating mode
before advancing the lazy simulation iterator. For example, `--duration -1` raised
`ValueError` only after destroying an existing CSV and writing a header. A failed
new export also left a header-only file. Regression tests reproduced both cases
against the previous implementation before the fix.

`python -m pendulum_wave.cli --output states.csv` now requires a **new** path.
There is deliberately no overwrite flag. Choose a new filename to preserve earlier
results. Existing files, directories, live symlinks and dangling symlinks are
refused. Output content, row order and numerical calculations are unchanged.

The exporter advances the iterator to its initial sample before touching stdout
or a file. File exports then generate into a securely created temporary file in
the destination directory, close it, and publish it with `os.link`. That operation
fails rather than replacing a path created concurrently. The temporary name is
removed on successful publication and on ordinary exceptions. The output retains
the temporary file's restrictive permissions.

## Validation and scope, December 8, 2026

Six new warning-strict test groups cover invalid duration/step values with both
existing and absent destinations; unchanged stdout on preflight rejection;
existing regular files, directories and both symlink cases; injected failure
after an initial simulation sample; a competing destination created at link time;
injected publication failure; and exact file/stdout byte parity for zero-duration
and multi-row valid exports. These are filesystem and export tests, not new
physical-accuracy measurements.

The complete 24-test suite passed locally on Python 3.12.16 with the already
installed Pillow 13.0.0. This is not a fresh dependency installation or validation
of every supported Pillow release; CI separately installs the documented
`Pillow>=10,<13` range. Clean committed-archive verification also passed: all 24
tests, bytecode compilation, duplicate CSV exports, both numerical studies and
their validators/manifest, and duplicate three-frame GIFs with parsed metadata.
Remote CI and publication status are reported separately after they are observed.
The physics core, renderer, original `main.py`, pre-existing GIF, both numerical
artifacts and their evidence manifest are unchanged.

## Limits

- Publication requires a filesystem that supports same-directory hard links. If
  linking is unavailable, the export fails without an overwrite fallback.
- This is atomic visibility with no replacement, not an `fsync`-backed durability
  guarantee against power loss. Abrupt process termination can leave a temporary
  file. No recursive cleanup or deletion of user files is attempted.
- Stdout remains a stream. Invalid simulation parameters are rejected before its
  header, but a later integration or pipe failure can leave partial streamed data.
- This does not add numerical-stability or runtime bounds to the RK4 integrator.
- GIF and other report writers are separate interfaces; this change does not
  claim to make their publication atomic or no-replace.

Next concrete maintenance milestone: inspect the task-owned renderer's input and
output failure behavior, preserving the original renderer and GIF. Do not repeat
the completed numerical studies or change their evidence for activity counts.
