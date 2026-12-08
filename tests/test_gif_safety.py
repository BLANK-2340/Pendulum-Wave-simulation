"""Rendering must not overwrite user files or publish an encoder's partial output."""

import io
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image
from pendulum_wave.physics import WaveConfig
from pendulum_wave.render import render_gif


class GifSafetyTests(unittest.TestCase):
    def render(self, path, **kwargs):
        options = dict(duration=0.2, fps=10, substeps=2, width=320, height=240)
        options.update(kwargs)
        return render_gif(path, WaveConfig(count=3), **options)

    def test_existing_paths_are_preserved_before_rendering(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "previous.gif"
            target.write_bytes(b"previous output")
            folder = root / "folder"
            folder.mkdir()
            link = root / "link.gif"
            link.symlink_to(target)
            dangling = root / "dangling.gif"
            dangling.symlink_to(root / "missing.gif")
            for output in (target, folder, link, dangling):
                with self.subTest(output=output), patch("pendulum_wave.render.simulate") as simulation:
                    with self.assertRaises(FileExistsError):
                        self.render(output)
                    simulation.assert_not_called()
                self.assertEqual(target.read_bytes(), b"previous output")
                self.assertTrue(folder.is_dir())
                self.assertTrue(link.is_symlink())
                self.assertTrue(dangling.is_symlink())
                self.assertFalse((root / "missing.gif").exists())
            self.assertEqual(len(list(root.iterdir())), 4)

    def test_partial_encoder_failure_does_not_publish(self):
        def broken_save(image, destination, **kwargs):
            if hasattr(destination, "write"):
                destination.write(b"GIF89a partial")
            else:
                Path(destination).write_bytes(b"GIF89a partial")
            raise OSError("injected encoding failure")

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "wave.gif"
            with patch.object(Image.Image, "save", new=broken_save):
                with self.assertRaisesRegex(OSError, "injected encoding failure"):
                    self.render(output)
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_publication_race_does_not_replace_competing_file(self):
        real_link = os.link

        def race(source, destination):
            Path(destination).write_bytes(b"competing result")
            return real_link(source, destination)

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "wave.gif"
            with patch("os.link", side_effect=race), self.assertRaises(FileExistsError):
                self.render(output)
            self.assertEqual(output.read_bytes(), b"competing result")
            self.assertEqual(list(Path(directory).iterdir()), [output])

    def test_publication_failure_cleans_temporary_file(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "wave.gif"
            with patch("os.link", side_effect=OSError("injected link failure")):
                with self.assertRaisesRegex(OSError, "injected link failure"):
                    self.render(output)
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_integer_options_reject_booleans_floats_and_strings_before_output(self):
        with tempfile.TemporaryDirectory() as directory:
            for key, valid in (("fps", 10), ("substeps", 2), ("width", 320), ("height", 240)):
                for value in (True, False, float(valid), str(valid), None):
                    with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                        self.render(Path(directory) / "wave.gif", **{key: value})
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_new_gif_is_repeatable_and_matches_legacy_encoding(self):
        original_save = Image.Image.save
        legacy = io.BytesIO()

        def capture(image, destination, **kwargs):
            kwargs["format"] = "GIF"
            original_save(image, legacy, **kwargs)
            return original_save(image, destination, **kwargs)

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / "nested" / "wave.gif"
            with patch.object(Image.Image, "save", new=capture):
                self.assertEqual(self.render(output), 3)
            duplicate = root / "duplicate.gif"
            self.assertEqual(self.render(duplicate), 3)
            self.assertEqual(output.read_bytes(), legacy.getvalue())
            self.assertEqual(output.read_bytes(), duplicate.read_bytes())
            with Image.open(output) as image:
                self.assertEqual((image.format, image.size, image.n_frames), ("GIF", (320, 240), 3))
            self.assertEqual(self.render(root / "zero.gif", duration=0), 1)
            self.assertEqual({p.name for p in output.parent.iterdir()}, {"wave.gif"})


if __name__ == "__main__":
    unittest.main()
