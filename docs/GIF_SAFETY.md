# GIF output safety, December 8, 2026

## Defect and fix

The task-owned renderer previously wrote Pillow output directly to the requested
path. An injected encoder that wrote a partial `GIF89a` prefix and then raised
`OSError` left a broken final file. The regression test failed against that
implementation before the fix. Existing destination paths were not protected.

The renderer now refuses existing regular files, directories, live symlinks and
dangling symlinks before simulation. It encodes into a securely created temporary
file in the destination directory, closes it, then uses `os.link` to publish
completed bytes without replacement. A destination created by a competing writer
causes failure, not an overwrite. Ordinary encoding/publication exceptions remove
the temporary file. GIF encoding is explicitly selected for the temporary stream.

The Python API now rejects booleans, floats, strings and null values for the
integer-only `fps`, `substeps`, `width` and `height` parameters. Existing numeric
bounds remain unchanged. The CLI already parses these options as integers.

This is a compatibility change: select a **new** output filename for each render.
There is no overwrite flag. Parent directories are still created for new outputs.

## Checks and preservation

Six regression groups cover refusal before simulation; preservation of regular,
directory and symlink destinations; partial encoder failure; an injected competing
writer at the actual hard-link boundary; publication failure cleanup; invalid
integer option types; zero-duration output; nested output directories; and byte
repeatability. The same rendered frames are independently encoded through the
prior Pillow save call and compared byte for byte. The valid three-frame output
is parsed for GIF format, 320x240 size and frame count.

The full 30-test warning-strict suite passed locally with Python 3.12.16 and the
already installed Pillow 13.0.0. This is not a fresh dependency installation.
CI separately installs the documented `Pillow>=10,<13` range on Python 3.10/3.12;
its observed outcome is reported after publication. Clean committed-archive
verification is required before publication.

No physics algorithm, CSV exporter, numerical artifact or evidence manifest was
changed. The original root `main.py`, `pendulum_wave_render.py` and committed GIF
remain byte-for-byte preserved. No new accuracy or performance result is claimed.

## Limits and next work

Same-directory hard links must be supported; there is no overwrite fallback.
Publication is atomic visibility, not an fsync-backed power-loss guarantee.
Abrupt termination can leave a temporary file, and newly created parent
directories are not rolled back on failure. Output retains restrictive temporary
file permissions. Existing frame-memory and physical-model limitations still
apply. This is not a complete validation audit of WaveConfig, State or all Pillow
releases.

Next concrete investigation: review derived pendulum lengths under extreme finite
configuration inputs, with independent boundary tests before any proposed fix.
Do not repeat completed studies or regenerate their evidence for activity counts.
