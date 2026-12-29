import os
import sys
import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from PIL import Image, ImageDraw

@unittest.skipUnless(sys.platform == "win32" and os.environ.get("POINTDROP_CI_DESKTOP") == "1",
                     "Disposable Windows desktop runner")
class SmartGuiTests(unittest.TestCase):
    def test_modal_preview_cancel_apply(self):
        import tkinter as tk
        from pointdrop.smart_dialog import SmartDialog
        class FakeSession:
            def __init__(self, source, *args):
                self.size = source.size
            def ready(self):
                pass
            def predict(self, points):
                im = Image.new("L", self.size)
                ImageDraw.Draw(im).rectangle((0,0,9,19), fill=255)
                return [im]
            def stop(self):
                pass
            def close(self):
                pass
        root = tk.Tk()
        self.addCleanup(root.destroy)
        source = Image.new("RGBA", (20,20), "red")
        commits = []
        editor = SimpleNamespace(image=source,points=[],require=lambda:None,
                                 remember=lambda: commits.append(editor.image.copy()),
                                 schedule=lambda:None,status=tk.StringVar(root))
        def wait(predicate):
            deadline = time.monotonic() + 8
            while not predicate() and time.monotonic() < deadline:
                root.update()
                time.sleep(.025)
            self.assertTrue(predicate())
        with patch("pointdrop.smart_dialog.pack_paths", return_value=(None,None)), \
             patch("pointdrop.smart_dialog.LocalSession", FakeSession):
            dlg = SmartDialog(root, editor, None)
            wait(lambda: not dlg.busy and hasattr(dlg,"geometry"))
            x,y,w,h = dlg.geometry
            dlg.click(SimpleNamespace(x=x+w//4,y=y+h//2))
            wait(lambda: bool(dlg.masks))
            self.assertIs(editor.image,source)
            dlg.close()
            self.assertEqual(commits,[])
            dlg = SmartDialog(root,editor,None)
            wait(lambda: not dlg.busy and hasattr(dlg,"geometry"))
            x,y,w,h = dlg.geometry
            dlg.click(SimpleNamespace(x=x+w//4,y=y+h//2))
            wait(lambda: bool(dlg.masks))
            dlg.confirm()
            self.assertEqual(len(commits),1)
            self.assertEqual(editor.image.getpixel((4,4))[3],255)
            self.assertEqual(editor.image.getpixel((15,4))[3],0)
            self.assertEqual(commits[0].getpixel((15,4))[3],255)
