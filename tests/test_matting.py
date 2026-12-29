import importlib.util
import tempfile
import unittest
from pathlib import Path
from PIL import Image, ImageDraw, ImageChops
from pointdrop.smart_worker import edge_trimap, refine_edges, native_refine, remove_halos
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


@unittest.skipUnless(importlib.util.find_spec("numpy"), "NumPy is included in the offline AI pack")
class NativeMattingTests(unittest.TestCase):
    def test_native_tiles_overlap_without_resizing(self):
        image = Image.new("RGB",(1500,240))
        mask = Image.new("L",image.size)
        ImageDraw.Draw(mask).rectangle((35,60,1460,180),fill=255)
        seen = []
        def infer(rgb, trimap):
            seen.append(rgb.size)
            self.assertEqual(rgb.size,trimap.size)
            self.assertLessEqual(max(rgb.size),896)
            return Image.new("L",rgb.size,60 if len(seen)==1 else 180)
        alpha = native_refine(image,mask,12,infer)
        self.assertGreaterEqual(len(seen),3)
        self.assertEqual(alpha.size,mask.size)
        self.assertEqual(alpha.getpixel((700,120)),255)
        self.assertEqual(alpha.getpixel((700,10)),0)
        values = [alpha.getpixel((x,60)) for x in range(500,660)]
        self.assertTrue(any(60 < v < 180 for v in values))
        self.assertLessEqual(max(abs(a-b) for a,b in zip(values,values[1:])),4)

    def test_vertical_tile_overlap_retains_blend(self):
        image = Image.new("RGB",(240,1500))
        mask = Image.new("L",image.size)
        ImageDraw.Draw(mask).rectangle((60,30,180,1460), fill=255)
        seen = []
        def infer(rgb, trimap):
            seen.append(rgb.size)
            return Image.new("L",rgb.size,60 if len(seen)==1 else 180)
        alpha = native_refine(image,mask,12,infer)
        self.assertGreaterEqual(len(seen),3)
        self.assertEqual(alpha.getpixel((120,700)),255)
        self.assertEqual(alpha.getpixel((10,700)),0)
        values = [alpha.getpixel((60,y)) for y in range(500,660)]
        self.assertTrue(any(60 < v < 180 for v in values))
        self.assertLessEqual(max(abs(a-b) for a,b in zip(values,values[1:])),4)

    def test_halo_removal_preserves_opaque_and_original_alpha(self):
        # Known compositing equation: red subject against blue background, 50% coverage.
        source = Image.new("RGBA",(64,64),(0,0,200,255))
        mask = Image.new("L",source.size)
        ImageDraw.Draw(source).rectangle((20,0,63,63),fill=(200,0,0,255))
        ImageDraw.Draw(mask).rectangle((20,0,63,63),fill=255)
        ImageDraw.Draw(source).line((19,0,19,63),fill=(100,0,100,255))
        ImageDraw.Draw(mask).line((19,0,19,63),fill=128)
        source.putpixel((19,32),(80,40,120,128))
        out = remove_halos(source,mask)
        self.assertEqual(out.size,source.size)
        self.assertEqual(out.getchannel("A").tobytes(),source.getchannel("A").tobytes())
        self.assertEqual(out.getpixel((30,30)),source.getpixel((30,30)))
        self.assertEqual(out.getpixel((19,32)),source.getpixel((19,32)))
        self.assertGreater(out.getpixel((19,20))[0],185)
        self.assertLess(out.getpixel((19,20))[2],15)
        self.assertEqual(source.getpixel((19,20)),(100,0,100,255))

    def test_no_background_estimate_is_safe(self):
        source=Image.new("RGBA",(30,30),(50,90,120,255))
        alpha=Image.new("L",source.size,128)
        self.assertEqual(remove_halos(source,alpha).tobytes(),source.tobytes())
