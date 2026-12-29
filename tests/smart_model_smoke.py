"""Actual offline SAM 2.1 smoke test, invoked explicitly by the AI pack builder."""
import os
import subprocess
import sys
import tempfile
import json
from pathlib import Path
from PIL import Image, ImageDraw

worker = Path(__file__).resolve().parents[1] / "pointdrop" / "smart_worker.py"
model = Path(sys.argv[1]).resolve()
with tempfile.TemporaryDirectory() as temp:
    root = Path(temp)
    im = Image.new("RGB", (192, 128), "#d8dfe8")
    d = ImageDraw.Draw(im)
    d.ellipse((25, 16, 105, 106), fill="#263f77")
    d.rectangle((132, 30, 180, 90), fill="#b14b27")
    im.save(root / "image.png")
    prompts = [{"points": [[60,60,1]]}, {"points": [[60,60,1],[160,60,0]]}]
    proc = subprocess.run([sys.executable, "-I", "-u", str(worker), str(model), str(root)],
                          input="".join(json.dumps(p)+"\n" for p in prompts),
                          text=True, capture_output=True, timeout=360,
                          env={**os.environ,"HF_HUB_OFFLINE":"1","TRANSFORMERS_OFFLINE":"1"})
    print(proc.stdout)
    if proc.returncode:
        raise RuntimeError(proc.stderr[-2000:])
    replies = [json.loads(line) for line in proc.stdout.splitlines()]
    assert replies[0] == {"ready": True}, replies
    assert len(replies) == 3 and all(1 <= r.get("count",0) <= 3 for r in replies[1:]), replies
    masks = []
    for i in range(replies[-1]["count"]):
        with Image.open(root/f"mask-{i}.png") as m:
            assert m.size == im.size and m.mode == "L"
            masks.append(m.copy())
    assert any(m.getpixel((60,60)) > 0 and m.getpixel((160,60)) == 0 for m in masks), "No candidate follows positive and negative clicks"
    print("PASS: real local SAM 2.1, two prompt requests, valid output masks")
