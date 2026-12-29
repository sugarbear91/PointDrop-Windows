"""Actual offline SAM 2.1 and ViTMatte smoke test, invoked explicitly by the AI pack builder."""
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
    large = Image.new("RGB", (768, 512), "#d8dfe8")
    d = ImageDraw.Draw(large)
    d.ellipse((100, 64, 420, 424), fill="#263f77")
    d.rectangle((528, 120, 720, 360), fill="#b14b27")
    im = large.resize((192,128), Image.Resampling.LANCZOS)
    im.save(root / "image.png")
    prompts = [{"points": [[60,60,1]]}, {"points": [[60,60,1],[160,60,0]]}, {"refine": 0, "width": 24}]
    proc = subprocess.run([sys.executable, "-I", "-u", str(worker), str(model), str(root)],
                          input="".join(json.dumps(p)+"\n" for p in prompts),
                          text=True, capture_output=True, timeout=600,
                          env={**os.environ,"HF_HUB_OFFLINE":"1","TRANSFORMERS_OFFLINE":"1"})
    print(proc.stdout)
    if proc.returncode:
        raise RuntimeError(proc.stderr[-2000:])
    replies = [json.loads(line) for line in proc.stdout.splitlines()]
    assert replies[0] == {"ready": True}, replies
    assert len(replies) == 4 and all(1 <= r.get("count",0) <= 3 for r in replies[1:3]), replies
    assert replies[3] == {"refined": True}, replies
    masks = []
    for i in range(replies[2]["count"]):
        with Image.open(root/f"mask-{i}.png") as m:
            assert m.size == im.size and m.mode == "L"
            masks.append(m.copy())
    assert any(m.getpixel((60,60)) > 0 and m.getpixel((160,60)) == 0 for m in masks), "No candidate follows positive and negative clicks"
    with Image.open(root/"refined.png") as refined:
        assert refined.size == im.size and refined.mode == "L"
        assert refined.getbbox(), "Refinement returned an empty mask"
        assert any(refined.histogram()[1:255]), "Expected partial-alpha boundary pixels"
    print("PASS: local SAM 2.1 and ViTMatte inference, two prompt requests, valid partial alpha")
