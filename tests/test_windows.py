import os, struct, tempfile, unittest, sys, zipfile, subprocess
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from pointdrop import core as c, windows as w
from pointdrop.reactive import ReactiveProject
from pointdrop.profile import ProfileLock
from pointdrop.viewport import Viewport, image_point


class WindowsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.lib = c.Library(self.root / "café library")
        self.im = Image.new("RGBA", (32, 32), "red")
        self.key = self.lib.add("First", self.im, (5, 7), self.im)
        self.lib.assign("Normal", self.key)
        self.project = ReactiveProject(self.lib.path)
        self.project.set_idle(self.key)
        self.project.set_pressed(Image.new("RGBA", (32, 32), "blue"), "Second")

    def test_cur(self):
        for size in (1, 16, 24, 32, 48, 64, 96, 128, 256):
            im = c.canvas_image(self.im, size)
            b = w.cursor_bytes(im, (size - 1, 0))
            self.assertEqual(
                struct.unpack_from("<HHHBBBBHHII", b),
                (0, 2, 1, size % 256, size % 256, 0, 0, size - 1, 0, len(b) - 22, 22),
            )
            self.assertEqual(
                len(b), 62 + 4 * size * size + 4 * ((size + 31) // 32) * size
            )

    def test_alpha_and_order(self):
        self.im.putpixel((0, 31), (0, 0, 0, 0))
        data = w.cursor_bytes(self.im, (0, 0))
        self.assertEqual(data[62:70], bytes([0, 0, 0, 0, 0, 0, 255, 255]))
        self.assertEqual(data[62 + 4096], 128)

    def test_cannot_hide_cursor(self):
        with self.assertRaises(ValueError):
            w.cursor_bytes(Image.new("RGBA", (32, 32)), (0, 0))

    def test_invalid_point(self):
        for hot in [(32, 1), (1, -1), (None, 0)]:
            with self.assertRaises(ValueError):
                w.cursor_bytes(self.im, hot)

    def test_plan(self):
        self.lib.assign("Move", self.key)
        w.plan(self.root, self.lib, self.project)
        self.assertEqual(
            (self.root / "plan.txt").read_text().splitlines(),
            ["32512 1 32 5 7", "32646 0 32 5 7", "0 100 32 5 7"],
        )

    def test_no_assignments(self):
        self.lib.assign("Normal", None)
        with self.assertRaises(ValueError):
            w.plan(self.root, self.lib)

    def test_revision(self):
        self.lib.update(self.key, "Edited", self.im, (1, 1), self.im)
        lib = c.Library(self.lib.path)
        self.assertEqual(lib.data["roles"]["Normal"], self.key)
        self.assertEqual(lib.data["items"][self.key]["revision"], 2)

    def test_failure_rollback(self):
        with patch.object(self.lib, "save", side_effect=OSError):
            with self.assertRaises(OSError):
                self.lib.update(
                    self.key, "Edited", Image.new("RGBA", (32, 32)), (0, 0), self.im
                )
        self.assertEqual(self.lib.image(self.key).tobytes(), self.im.tobytes())

    def test_lock(self):
        with ProfileLock(self.lib.path):
            with self.assertRaises(RuntimeError):
                with ProfileLock(self.lib.path):
                    self.fail()
        with ProfileLock(self.lib.path):
            pass

    def test_reject_extra_archive_member(self):
        f = self.root / "test.pdrop"
        self.lib.export(f)
        with zipfile.ZipFile(f, "a") as z:
            z.writestr("../outside", "bad")
        with self.assertRaises(ValueError):
            self.lib.import_pack(f)
        self.assertFalse((self.root / "outside").exists())
        self.assertEqual(len(self.lib.data["items"]), 1)

    def test_undo(self):
        h = c.EditHistory(self.root)
        self.addCleanup(h.close)
        for i in range(40):
            h.push(self.im, (i, 0), 48)
        for i in reversed(range(40)):
            self.assertEqual(h.pop()[1], (i, 0))

    def test_polygon(self):
        points = [(4,4),(24,4),(24,24),(4,24)]
        self.im.putpixel((10,10), (200,50,20,127))
        original = self.im.tobytes()
        result = c.polygon_cutout(self.im, points)
        self.assertEqual(result.size, (21,21))
        self.assertEqual(result.getpixel((6,6)), (200,50,20,127))
        self.assertEqual(result.getpixel((0,0))[3],255)
        removed = c.polygon_cutout(self.im, points, keep=False)
        self.assertEqual(removed.size, self.im.size)
        self.assertEqual(removed.getpixel((10,10)), (200,50,20,0))
        self.assertEqual(removed.getpixel((3,4))[3],255)
        self.assertEqual(removed.getpixel((4,4))[3],0)
        self.assertEqual(self.im.tobytes(), original)
        for points, keep in [([],True), ([(0,0),(0,0),(1,1)],True),
                             ([(0,0),(31,0),(31,31),(0,31)],False)]:
            with self.assertRaises(ValueError):
                c.polygon_cutout(self.im, points, keep=keep)

    def test_eraser(self):
        c.erase_stroke(self.im, (26, 12), 2, (3, 12))
        self.assertEqual(self.im.getpixel((14, 12))[3], 0)
        self.assertEqual(self.im.getpixel((14, 18))[3], 255)

    def test_zoom(self):
        v = Viewport()
        g = v.geometry(500, 500, 400, 400)
        p = image_point(g, 160, 185)
        self.assertEqual(
            p, image_point(v.zoom_at(2, 160, 185, 500, 500, 400, 400), 160, 185)
        )

    @unittest.skipUnless(sys.platform == "win32", "Win32")
    def test_native_loader(self):
        for n in (16, 24, 32, 48, 64, 96, 128, 256):
            self.lib.update(
                self.key, "x", c.canvas_image(self.im, n), (n - 1, n - 1), self.im
            )
            w.Session().start(self.lib, check=True)

    @unittest.skipUnless(
        os.environ.get("POINTDROP_CI_DESKTOP") == "1" and sys.platform == "win32",
        "Disposable Windows runner only",
    )
    def test_activate_and_restore(self):
        s = w.Session()
        try:
            s.start(self.lib, self.project)
            self.assertEqual(s.active(), "reactive")
            self.assertIsNone(s.proc.poll())
            p = s.proc
            s.detach()
            self.assertIsNone(p.poll())
            reopened = w.Session()
            self.assertEqual(reopened.active(), "reactive")
            reopened.stop()
            self.assertEqual(p.wait(timeout=5), 0)
            self.assertIsNone(reopened.active())
            s.start(self.lib)
            self.assertEqual(s.active(), "static")
            s.stop()
            self.assertIsNone(s.active())
        finally:
            w.restore()

    @unittest.skipUnless(
        os.environ.get("POINTDROP_CI_DESKTOP") == "1" and sys.platform == "win32",
        "Disposable Windows runner only",
    )
    def test_cursor_survives_owner_process_exit(self):
        # A separate Python process starts the real helper and exits. A new
        # Session sees it and can explicitly turn it off. Test both modes.
        code = ("from pathlib import Path; import sys; "
                "from pointdrop import core, windows; "
                "from pointdrop.reactive import ReactiveProject; "
                "lib=core.Library(Path(sys.argv[1])); "
                "s=windows.Session(); "
                "s.start(lib, ReactiveProject(lib.path) if sys.argv[2]=='reactive' else None); "
                "s.detach()")
        try:
            for mode in ("static", "reactive"):
                subprocess.run([sys.executable, "-c", code, str(self.lib.path), mode],
                               check=True, timeout=30)
                self.assertEqual(w.Session().active(), mode)
                # Same entry point as the Start-menu Restore shortcut.
                w.restore()
                self.assertIsNone(w.Session().active())
        finally:
            w.restore()

    def test_animation_gif(self):
        path = self.root / "held.gif"
        self.im.save(
            path,
            save_all=True,
            append_images=[Image.new("RGBA", (24, 24), "white")],
            duration=150,
        )
        self.project.clear()
        self.assertEqual(self.project.add_gif(path), 2)
        self.project.set_speed(150)
        self.assertEqual(self.project.render(self.lib)[1][1][2], 100)
        self.assertEqual(self.project.move(0, 1), 1)
        self.project.remove(1)
        self.assertEqual(len(self.project.data["frames"]), 1)

    def test_unknown_profile_id(self):
        self.lib.data["roles"]["Text"] = "../missing"
        self.lib.save()
        with self.assertRaises(ValueError):
            c.Library(self.lib.path)

    def test_image_metadata(self):
        self.im.info["comment"] = "private"
        self.assertNotIn(b"private", c.png_bytes(self.im))

    def test_keep_existing_assignments(self):
        pack = self.root / "set.pdropset"
        self.lib.export(pack)
        self.lib.import_pack(pack)
        self.assertEqual(self.lib.data["roles"]["Normal"], self.key)

    def test_role_limit(self):
        with self.assertRaises(ValueError):
            self.project.set_roles(["Bogus"])
        self.project.set_roles(list(w.ROLES))
        self.assertEqual(self.project.selected_roles(), tuple(w.ROLES))

    def test_render_limit(self):
        self.lib.update(self.key, "big", c.canvas_image(self.im, 128), (0, 0), self.im)
        with self.assertRaises(ValueError):
            self.project.render(self.lib)

    @unittest.skipUnless(
        os.environ.get("POINTDROP_CI_DESKTOP") == "1" and sys.platform == "win32",
        "Disposable Windows runner only",
    )
    def test_all_roles(self):
        s = w.Session()
        try:
            for role in w.ROLES:
                self.lib.assign(role, self.key)
            self.project.set_roles(list(w.ROLES))
            s.start(self.lib, self.project)
            self.assertIsNone(s.proc.poll())
        finally:
            s.stop()
            w.restore()


    @unittest.skipUnless(
        os.environ.get("POINTDROP_CI_DESKTOP") == "1" and sys.platform == "win32",
        "Disposable Windows runner only",
    )
    def test_frame_capacity_benchmark(self):
        # Measure actual Win32 cursor loads and updates in a fresh process for
        # each queue size. The shipped helper remains capped at 128 frames.
        bench = Path(__file__).resolve().parents[1] / "test_frames.exe"
        folder = self.root / "benchmark"
        folder.mkdir()
        roles = list(w.ROLES.values())
        for i in range(len(roles)+512):
            im = Image.new("RGBA",(96,96),(i%256,(i//256)*90,120,255))
            (folder / f"{i}.cur").write_bytes(w.cursor_bytes(im,(0,0)))
        try:
            for n in (32,64,128,256,512):
                rows = [f"{r} 1 96 0 0" for r in roles]+["0 100 96 0 0"]*n
                (folder / "plan.txt").write_text("\n".join(rows)+"\n",encoding="ascii")
                result = subprocess.run([str(bench),"--bench"],cwd=folder,
                                        capture_output=True,text=True,timeout=60,check=True)
                print(result.stdout.strip(),flush=True)
                self.assertIn(f"frames={n} roles=13",result.stdout)
        finally:
            w.restore()
