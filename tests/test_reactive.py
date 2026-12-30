import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from pointdrop.reactive import ReactiveProject, read_gif, GifImport, MAX_FRAMES, MAX_UNDO
from pointdrop import windows


class ReactiveTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.project = ReactiveProject(self.root)
        self.image = Image.new("RGBA", (16,16), "red")

    def add(self, n):
        self.project.add_images([(self.image, str(i), 100+i) for i in range(n)])

    def names(self):
        return [f["name"] for f in self.project.data["frames"]]

    def test_bulk_edits_and_undo(self):
        self.add(5)
        p = self.project
        p.set_idle("released")
        p.set_roles(list(windows.ROLES))
        self.assertEqual(p.move_many([1,2],-1),[0,1])
        self.assertEqual(self.names(),["1","2","0","3","4"])
        self.assertEqual(p.reorder([0,2],5),[3,4])
        self.assertEqual(self.names(),["2","3","4","1","0"])
        p.set_delays([0,3],250)
        p.set_speed(200)
        self.assertEqual(p.effective_delay(p.data["frames"][0]),125)
        p.remove_many([0,3])
        self.assertEqual(self.names(),["3","4","0"])
        p.clear()
        self.assertEqual(p.data["idle"],"released")
        self.assertEqual(len(p.selected_roles()),13)
        self.assertTrue(p.undo_frames())
        self.assertEqual(self.names(),["3","4","0"])
        self.assertTrue(p.undo_frames())
        self.assertEqual(self.names(),["2","3","4","1","0"])
        self.assertEqual(p.data["frames"][3]["delay"],250)
        for i in range(5):
            self.assertEqual(p.frame_image(i).size,(96,96))

    def test_cap_rollback_and_cleanup(self):
        self.add(MAX_FRAMES)
        p = self.project
        with self.assertRaises(ValueError):
            p.add_image(self.image,"extra")
        self.assertEqual(len(p.data["frames"]),MAX_FRAMES)
        with patch.object(p,"save",side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                p.clear()
        self.assertEqual(len(p.data["frames"]),MAX_FRAMES)
        p.clear()
        self.assertEqual(len(list(p.assets.glob("*.png"))),MAX_FRAMES)
        p.discard_history()
        self.assertEqual(len(list(p.assets.glob("*.png"))),0)
        self.assertFalse(p.can_undo())
        for i in range(MAX_UNDO+3):
            p.set_pressed(self.image,str(i))
        self.assertLessEqual(len(list(p.assets.glob("*.png"))),MAX_UNDO+1)

    def test_large_gif_fit_and_first(self):
        path = self.root / "large.gif"
        images = []
        for i in range(150):
            im = Image.new("RGBA",(16,16))
            im.paste((i,255-i,50,255),(3,3,13,13))
            images.append(im)
        images[0].save(path,save_all=True,append_images=images[1:],
                       duration=[50+(i%3)*10 for i in range(150)],loop=0,disposal=2)
        decoded = read_gif(path)
        self.assertTrue(decoded.complete)
        self.assertEqual(len(decoded.frames),150)
        self.assertEqual(decoded.frames[0][0].getpixel((0,0))[3],0)
        fit = decoded.choose(128,"fit")
        self.assertEqual(len(fit),128)
        self.assertEqual(sum(f[2] for f in fit),sum(f[2] for f in decoded.frames))
        self.assertEqual(decoded.choose(128,"first")[-1][1],"large 128")
        self.assertGreater(int(fit[-1][1].split()[-1]),140)
        with self.assertRaises(ValueError):
            self.project.add_gif(path)
        self.assertFalse(self.project.data["frames"])
        self.assertEqual(self.project.add_gif(path,"fit"),128)
        with self.assertRaises(ValueError):
            decoded.choose(0,"first")
        with self.assertRaises(ValueError):
            GifImport(decoded.frames,False).choose(128,"fit")
        self.assertEqual(len(GifImport(decoded.frames,False).choose(128,"first")),128)

    def test_invalid_edits(self):
        self.add(2)
        p = self.project
        for action in (lambda:p.remove_many([2]),lambda:p.set_delays([0],24),
                       lambda:p.reorder([0],3),lambda:p.set_roles(["Bogus"])):
            with self.assertRaises(ValueError):
                action()
        self.assertEqual(self.names(),["0","1"])
