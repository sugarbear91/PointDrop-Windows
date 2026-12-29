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
    prompts = [{"points": [[60,60,1]]}, {"points": [[60,60,1],[160,60,0]]}, {"refine": 0, "width": 24, "quality": "fast"}, {"refine": 0, "width": 24, "quality": "native"}]
    proc = subprocess.run([sys.executable, "-I", "-u", str(worker), str(model), str(root)],
                          input="".join(json.dumps(p)+"\n" for p in prompts),
                          text=True, capture_output=True, timeout=600,
                          env={**os.environ,"HF_HUB_OFFLINE":"1","TRANSFORMERS_OFFLINE":"1","POINTDROP_AI_DEVICE":"auto"})
    print(proc.stdout)
    if proc.returncode:
        raise RuntimeError(proc.stderr[-2000:])
    events = [json.loads(line) for line in proc.stdout.splitlines()]
    assert any(e.get("progress", {}).get("stage") == "startup" for e in events), events
    assert any(e.get("progress", {}).get("stage") == "tiles" for e in events), events
    replies = [e for e in events if "progress" not in e]
    assert replies[0].get("ready") is True and replies[0].get("device") in ("cpu","cuda"), replies
    assert len(replies) == 5 and all(1 <= r.get("count",0) <= 3 for r in replies[1:3]), replies
    assert all(r.get("refined") is True and r.get("corrected") is True for r in replies[3:]), replies
    expected = os.environ.get("POINTDROP_EXPECT_DEVICE")
    if expected:
        assert all(r.get("device") == expected for r in replies), replies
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
    with Image.open(root/"corrected.png") as corrected:
        assert corrected.size == im.size and corrected.mode == "RGBA"
        assert corrected.getchannel("A").getextrema() == (255,255)
    print("PASS: local SAM 2.1, fast and native ViTMatte, partial alpha and color correction")

# Exercise actual model inference on more than one overlapping native tile.
with tempfile.TemporaryDirectory() as temp:
    root = Path(temp)
    large = Image.new("RGB",(2304,768),"#d8dfe8")
    d = ImageDraw.Draw(large)
    d.ellipse((100,100,1840,668),fill="#263f77")
    d.rectangle((1990,260,2220,500),fill="#b14b27")
    im = large.resize((1152,384),Image.Resampling.LANCZOS)
    im.save(root/"image.png")
    prompts = [{"points":[[450,190,1],[1050,190,0]]},
               {"refine":0,"width":24,"quality":"native"}]
    proc = subprocess.run([sys.executable,"-I","-u",str(worker),str(model),str(root)],
                          input="".join(json.dumps(p)+"\n" for p in prompts),
                          text=True,capture_output=True,timeout=900,
                          env={**os.environ,"HF_HUB_OFFLINE":"1","TRANSFORMERS_OFFLINE":"1","POINTDROP_AI_DEVICE":"cpu"})
    print(proc.stdout)
    if proc.returncode:
        raise RuntimeError(proc.stderr[-2000:])
    events = [json.loads(line) for line in proc.stdout.splitlines()]
    assert any(e.get("progress", {}).get("stage") == "startup" for e in events), events
    assert any(e.get("progress", {}).get("stage") == "tiles" for e in events), events
    replies = [e for e in events if "progress" not in e]
    assert len(replies)==3 and replies[0].get("ready") is True, replies
    assert all(r.get("device") == "cpu" and r.get("fallback") is False for r in replies), replies
    assert 1 <= replies[1].get("count",0) <= 3, replies
    assert replies[2].get("refined") is True and replies[2].get("corrected") is True, replies
    with Image.open(root/"mask-0.png") as original, Image.open(root/"refined.png") as alpha:
        assert original.getbbox()[2]-original.getbbox()[0] > 640, "Expected selection spanning multiple tiles"
        assert alpha.size == im.size and alpha.mode == "L"
        assert alpha.getpixel((450,190)) == 255 and alpha.getpixel((1050,190)) == 0
        assert any(alpha.histogram()[1:255]), "Expected partial-alpha boundary at native resolution"
    print("PASS: real multi-tile native ViTMatte and halo correction")
