"""CSV publication must not destroy previous outputs or publish failed exports."""

import contextlib
import csv
import io
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from pendulum_wave.cli import main


class CsvSafetyTests(unittest.TestCase):
    def test_invalid_simulation_preserves_destination_and_stdout(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for option, value in (("--duration", "-1"), ("--duration", "nan"),
                                  ("--dt", "0"), ("--dt", "inf")):
                for existing in (False, True):
                    output = root / "states.csv"
                    if existing:
                        output.write_bytes(b"previous measurements\n")
                    with self.subTest(option=option, value=value, existing=existing):
                        with self.assertRaises(ValueError):
                            main([option, value, "--output", str(output)])
                        self.assertEqual(output.exists(), existing)
                        if existing:
                            self.assertEqual(output.read_bytes(), b"previous measurements\n")
                            output.unlink()
                        self.assertEqual(list(root.iterdir()), [])
                stream = io.StringIO()
                with contextlib.redirect_stdout(stream), self.assertRaises(ValueError):
                    main([option, value])
                self.assertEqual(stream.getvalue(), "")

    def test_existing_files_directories_and_symlinks_are_not_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "target.csv"
            target.write_bytes(b"valuable previous output\n")
            existing_directory = root / "folder"
            existing_directory.mkdir()
            link = root / "link.csv"
            link.symlink_to(target)
            dangling = root / "dangling.csv"
            dangling.symlink_to(root / "missing.csv")
            for output in (target, existing_directory, link, dangling):
                with self.subTest(output=output), self.assertRaises(FileExistsError):
                    main(["--count", "1", "--duration", "0", "--output", str(output)])
                self.assertEqual(target.read_bytes(), b"valuable previous output\n")
                self.assertTrue(existing_directory.is_dir())
                self.assertTrue(link.is_symlink())
                self.assertTrue(dangling.is_symlink())
                self.assertFalse((root / "missing.csv").exists())
            self.assertEqual({p.name for p in root.iterdir()},
                             {"target.csv", "folder", "link.csv", "dangling.csv"})

    def test_mid_generation_failure_does_not_publish_or_leave_temporary_files(self):
        def fail_after_first(*args, **kwargs):
            self.assertFalse(output.exists())
            yield 0.0, ()
            self.assertFalse(output.exists())
            raise RuntimeError("injected simulation failure")

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "states.csv"
            with patch("pendulum_wave.cli.simulate", side_effect=fail_after_first):
                with self.assertRaisesRegex(RuntimeError, "injected simulation failure"):
                    main(["--output", str(output)])
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_publication_race_preserves_the_competing_file(self):
        real_link = os.link

        def competing_link(source, destination):
            Path(destination).write_bytes(b"concurrent writer\n")
            return real_link(source, destination)

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "states.csv"
            with patch("pendulum_wave.cli.os.link", side_effect=competing_link):
                with self.assertRaises(FileExistsError):
                    main(["--duration", "0", "--output", str(output)])
            self.assertEqual(output.read_bytes(), b"concurrent writer\n")
            self.assertEqual(list(Path(directory).iterdir()), [output])

    def test_failed_link_leaves_no_output_or_temporary_file(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "states.csv"
            with patch("pendulum_wave.cli.os.link", side_effect=OSError("injected link failure")):
                with self.assertRaisesRegex(OSError, "injected link failure"):
                    main(["--duration", "0", "--output", str(output)])
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_new_file_matches_streaming_stdout_and_zero_duration_is_valid(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for duration in ("0", "0.02"):
                args = ["--count", "2", "--duration", duration, "--dt", "0.01"]
                stream = io.StringIO()
                with contextlib.redirect_stdout(stream):
                    self.assertEqual(main(args), 0)
                output = root / (duration + ".csv")
                self.assertEqual(main(args + ["--output", str(output)]), 0)
                self.assertEqual(output.read_text(), stream.getvalue())
                rows = list(csv.reader(io.StringIO(stream.getvalue())))
                self.assertEqual(len(rows), 2 if duration == "0" else 4)
                self.assertEqual(len(rows[0]), 5)
            self.assertEqual(len(list(root.iterdir())), 2)


if __name__ == "__main__":
    unittest.main()
