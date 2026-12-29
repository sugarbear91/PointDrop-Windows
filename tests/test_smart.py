import os
import tempfile
import unittest
from pathlib import Path
from PIL import Image
from pointdrop.smart import apply_mask, pack_paths

class SmartTests(unittest.TestCase):
    def test_mask_preserves_color_and_existing_alpha(self):
        im = Image.new("RGBA", (2,1), (10,20,30,128))
        m = Image.new("L", im.size, 255)
        m.putpixel((1,0), 0)
        out = apply_mask(im, m)
        self.assertEqual(list(out.getdata()), [(10,20,30,128),(10,20,30,0)])
        self.assertEqual(im.getpixel((1,0)), (10,20,30,128))

    def test_partial_alpha(self):
        im = Image.new("RGBA", (1,1), (9,10,11,128))
        self.assertIn(apply_mask(im, Image.new("L", (1,1), 128)).getpixel((0,0))[3], (64,65))

    def test_reject_invalid_mask(self):
        im = Image.new("RGBA", (10,10), "red")
        for m in [Image.new("L", (1,1)), Image.new("RGB", im.size), Image.new("L", im.size)]:
            with self.assertRaises(ValueError):
                apply_mask(im, m)

    def test_missing_pack_offline(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "missing"):
                pack_paths(Path(tmp)/"Library")

    def test_pack_resolution(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)/"SmartSelect"
            (root/"runtime").mkdir(parents=True)
            (root/"model").mkdir()
            (root/"runtime"/"python.exe").touch()
            for f in ("model.safetensors", "config.json", "preprocessor_config.json"):
                (root/"model"/f).touch()
            python, model = pack_paths(Path(tmp)/"Library")
            self.assertEqual(python, root/"runtime"/"python.exe")
            self.assertEqual(model, root/"model")
