import importlib.metadata as md
from pathlib import Path
import shutil, sys
from PIL import Image

out = Path("build/notices")
out.mkdir(parents=True, exist_ok=True)
Image.open("pointdrop/pointdrop.png").save(
    "build/pointdrop.ico", sizes=[(x, x) for x in (16, 24, 32, 48, 64, 128, 256)]
)
python = Path(sys.base_prefix)
shutil.copyfile(python / "LICENSE.txt", out / "Python.txt")
for lib in ["pillow", "tkinterdnd2", "pyinstaller"]:
    dist = md.distribution(lib)
    for i, entry in enumerate(dist.files):
        if entry.name.lower().startswith(
            ("license", "copying", "notice")
        ) and ".dist-info" in str(entry):
            shutil.copyfile(dist.locate_file(entry), out / f"{lib}-{i}.txt")
for directory in (python / "tcl").glob("*"):
    if (directory / "license.terms").exists():
        shutil.copyfile(directory / "license.terms", out / (directory.name + ".txt"))
