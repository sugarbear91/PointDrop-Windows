import os, sys, ctypes, tempfile, traceback
from pathlib import Path
from tkinter import messagebox
from tkinterdnd2 import TkinterDnD
from pointdrop.app import App
from pointdrop.profile import DATA, ProfileLock
from pointdrop import windows


def main():
    if os.name == "nt":
        ctypes.windll.user32.SetProcessDPIAware()
    if sys.argv[1:] == ["--restore"]:
        windows.restore()
        return
    root = TkinterDnD.Tk()
    if sys.argv[1:] == ["--self-test"]:
        from pointdrop.selftest import exercise

        with tempfile.TemporaryDirectory() as tmp:
            exercise(root, Path(tmp))
        return
    with ProfileLock(DATA):
        app = App(root)
        try:
            if len(sys.argv) == 2 and Path(sys.argv[1]).is_file():
                app.open(sys.argv[1])
            root.mainloop()
        finally:
            app.session.detach()


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        if sys.argv[1:] == ["--self-test"]:
            Path(tempfile.gettempdir(), "PointDrop-test-error.txt").write_text(
                traceback.format_exc(), encoding="utf-8"
            )
        else:
            messagebox.showerror("Point Drop", str(exc))
        sys.exit(1)
