import os
from pathlib import Path

DATA = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "PointDrop" / "Library"


def ensure_private_profile(path):
    path = Path(path)
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    if path.is_symlink() or getattr(path, "is_junction", lambda: False)():
        raise ValueError("Choose a local Point Drop folder.")
    return path


class ProfileLock:
    def __init__(self, path):
        self.path = ensure_private_profile(path)

    def __enter__(self):
        self.file = (self.path / "editor.lock").open("a+b")
        try:
            self.file.seek(0)
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(self.file.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(self.file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            self.file.close()
            raise RuntimeError(
                "Point Drop is already open or the library is locked."
            ) from exc
        return self

    def __exit__(self, *args):
        self.file.close()
