import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from pointdrop.core import Library
from pointdrop.reactive import ReactiveProject
from pointdrop.portable import export_animation, import_animation, with_suffix


class PortableTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.lib = Library(self.root / "source")
        self.project = ReactiveProject(self.lib.path)
        self.idle = Image.new("RGBA", (32, 32), "blue")
        self.master = Image.new("RGBA", (300, 300), "blue")
        self.key = self.lib.add("Rat", self.idle, (5, 7), self.master)
        self.project.set_idle(self.key)
        self.project.set_pressed(Image.new("RGBA", (96, 96), "red"), "Cat")
        self.project.add_image(Image.new("RGBA", (96, 96), "green"), "Extra", 180)
        self.project.set_roles(["Normal", "Link"])
        self.project.set_speed(150)
        self.file = self.root / "rat-cat.pdropanime"
        self.dest = Library(self.root / "dest")
        self.target = ReactiveProject(self.dest.path)

    def tearDown(self):
        self.temp.cleanup()

    def test_animation_round_trip_and_manual_activation(self):
        export_animation(self.project, self.lib, self.file)
        self.assertEqual(import_animation(self.target, self.dest, self.file), 2)
        key = self.target.data["idle"]
        self.assertEqual(self.dest.image(key).tobytes(), self.idle.tobytes())
        self.assertEqual(self.dest.master(key).size, (300, 300))
        self.assertEqual(self.dest.data["items"][key]["hotspot"], [5, 7])
        self.assertEqual(self.target.selected_roles(), ("Normal", "Link"))
        self.assertEqual(self.target.data["speed"], 150)
        self.assertEqual(self.target.data["frames"][1]["delay"], 180)
        self.assertEqual(
            self.target.frame_image(0).getpixel((48, 48)), (255, 0, 0, 255)
        )
        self.assertIsNone(self.dest.data["active"])
        self.assertEqual(self.dest.data["roles"], {})
        self.assertFalse((self.target.path / "process.json").exists())
        # Re-importing the same image must not duplicate the released library item.
        import_animation(self.target, self.dest, self.file)
        self.assertEqual(len(self.dest.data["items"]), 1)
        self.assertEqual(len(list(self.target.assets.glob("*.png"))), 2)

    def test_full_capacity_round_trip(self):
        from pointdrop.windows import ROLES
        from pointdrop.reactive import MAX_FRAMES
        self.project.set_roles(list(ROLES))
        self.project.add_images([(self.idle,str(i),100) for i in range(MAX_FRAMES-2)])
        export_animation(self.project,self.lib,self.file)
        import_animation(self.target,self.dest,self.file)
        self.assertEqual(len(self.target.data["frames"]),MAX_FRAMES)
        self.assertEqual(self.target.selected_roles(),tuple(ROLES))
        self.assertEqual(len(list(self.target.assets.glob("*.png"))),MAX_FRAMES)
        self.assertFalse(self.target.can_undo())

    def test_malformed_animation_does_not_replace_configuration(self):
        export_animation(self.project, self.lib, self.file)
        import_animation(self.target, self.dest, self.file)
        old = json.loads(self.target.manifest.read_text())
        with zipfile.ZipFile(self.file) as z:
            files = {name: z.read(name) for name in z.namelist()}
        manifest = json.loads(files["manifest.json"])
        manifest["roles"] = ["Bogus"]
        files["manifest.json"] = json.dumps(manifest)
        with zipfile.ZipFile(self.file, "w") as z:
            for name, data in files.items():
                z.writestr(name, data)
        with self.assertRaises(ValueError):
            import_animation(self.target, self.dest, self.file)
        self.assertEqual(json.loads(self.target.manifest.read_text()), old)
        self.assertEqual(len(self.dest.data["items"]), 1)

    def test_animation_import_rolls_back(self):
        export_animation(self.project, self.lib, self.file)
        self.target.set_pressed(Image.new("RGBA", (96, 96), "yellow"), "Old")
        old = json.loads(self.target.manifest.read_text())
        with patch.object(self.target, "save", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                import_animation(self.target, self.dest, self.file)
        self.assertEqual(self.target.data, old)
        self.assertEqual(len(self.dest.data["items"]), 0)
        self.assertEqual(len(list(self.target.assets.glob("*.png"))), 1)

    def test_distinct_cursor_and_set_formats_and_suffixes(self):
        single = self.root / "one.pdrop"
        collection = self.root / "all.pdropset"
        self.lib.export(single, [self.key])
        self.lib.export(collection)
        for path, kind in ((single, "cursor"), (collection, "set")):
            with zipfile.ZipFile(path) as z:
                m = json.loads(z.read("manifest.json"))
                self.assertEqual(m["kind"], kind)
                self.assertEqual(m["format"], "pointdrop-1")
            self.assertEqual(self.dest.import_pack(path), 1)
        self.assertEqual(with_suffix("test.pdrop", ".pdropset"), Path("test.pdropset"))
        self.assertEqual(with_suffix("test", ".pdropanime"), Path("test.pdropanime"))

    def test_legacy_package(self):
        file = self.root / "old.pdrop"
        self.lib.export(file)
        with zipfile.ZipFile(file) as z:
            files = {name: z.read(name) for name in z.namelist()}
        m = json.loads(files["manifest.json"])
        m.pop("kind")
        files["manifest.json"] = json.dumps(m)
        with zipfile.ZipFile(file, "w") as z:
            for name, data in files.items():
                z.writestr(name, data)
        self.assertEqual(self.dest.import_pack(file), 1)


if __name__ == "__main__":
    unittest.main()
