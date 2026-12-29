import tempfile
import unittest
from pathlib import Path
from PIL import Image, ImageDraw, ImageChops
from pointdrop.smart_worker import edge_trimap, refine_edges
from pointdrop.smart import matting_available, apply_mask


class MattingTests(unittest.TestCase):
    def setUp(self):
        self.mask = Image.new("L", (200, 150))
        ImageDraw.Draw(self.mask).ellipse((40, 30, 130, 120), fill=255)
        self.image = Image.new("RGBA", self.mask.size, (25, 40, 80, 128))

    def test_trimap_three_regions(self):
        trimap = edge_trimap(self.mask, 5)
        self.assertEqual(set(trimap.histogram()[i] > 0 for i in (0, 128, 255)), {True})
        self.assertEqual(trimap.getpixel((85, 75)), 255)
        self.assertEqual(trimap.getpixel((0, 0)), 0)
        self.assertEqual(trimap.getpixel((85, 30)), 128)

    def test_partial_alpha_and_raw_comparison(self):
        raw = self.mask.copy()
        result = refine_edges(self.image, self.mask, 24,
                              lambda rgb, trimap: Image.new("L", rgb.size, 120))
        self.assertEqual(result.size, raw.size)
        self.assertEqual(result.getpixel((85, 75)), 255)
        self.assertEqual(result.getpixel((0, 0)), 0)
        self.assertEqual(result.getpixel((85, 30)), 120)
        self.assertFalse(ImageChops.difference(raw, self.mask).getbbox())
        self.assertEqual(apply_mask(self.image, result).getpixel((85,30)), (25,40,80,60))

    def test_bounded_input_full_size_output(self):
        mask = Image.new("L", (2300, 1300))
        ImageDraw.Draw(mask).rectangle((10,20,2250,1200), fill=255)
        seen = []
        def infer(rgb, trimap):
            seen.append(rgb.size)
            self.assertEqual(rgb.size, trimap.size)
            return Image.new("L", rgb.size, 128)
        result = refine_edges(Image.new("RGB", mask.size), mask, 4, infer)
        self.assertLessEqual(max(seen[0]), 1024)
        self.assertEqual(result.size, mask.size)
        self.assertEqual(result.getpixel((1100,600)), 255)

    def test_reject_invalid_or_empty_input(self):
        with self.assertRaises(ValueError):
            edge_trimap(Image.new("L", (20, 20)), 2)
        with self.assertRaises(ValueError):
            refine_edges(self.image, self.mask, 999, lambda *a: None)
        with self.assertRaises(ValueError):
            refine_edges(self.image, self.mask, 12, lambda *a: Image.new("L",(1,1)))

    def test_old_pack_remains_supported(self):
        with tempfile.TemporaryDirectory() as tmp:
            sam = Path(tmp)/"model"
            self.assertFalse(matting_available(sam))
            matte = sam.parent/"matting"
            matte.mkdir()
            for name in ("model.safetensors", "preprocessor_config.json", "config.json"):
                (matte/name).touch()
            self.assertTrue(matting_available(sam))
