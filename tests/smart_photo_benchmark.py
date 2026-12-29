"""Offline smoke/latency test on two known public-domain/CC0 photographs.
No pixel-level ground truth is implied. Reports and cutouts are for human review.
"""
import json
import sys
import time
from pathlib import Path
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pointdrop.smart import LocalSession, apply_mask

pack = Path(sys.argv[1]).resolve()
fixtures = Path(sys.argv[2]).resolve()
out = Path(sys.argv[3]).resolve()
out.mkdir(parents=True, exist_ok=True)

cases = [
    ("astronaut", (512,512), (220,115), (20,20)),
    ("chelsea", (451,300), (240,150), (12,12)),
]
metrics = []
for name,size,keep,remove in cases:
    with Image.open(fixtures/f"{name}.png") as file:
        source=file.convert("RGBA")
    assert source.size == size, (name, source.size)
    tick=time.perf_counter()
    session=LocalSession(source,sys.executable,pack/"model")
    try:
        session.ready()
        ready=time.perf_counter()
        masks=session.predict([[*keep,1],[*remove,0]])
        selected=time.perf_counter()
        record={"fixture":name,"size":size,"startup_s":round(ready-tick,3),
                "selection_s":round(selected-ready,3),"backend":session.backend}
        candidates=[(i,m) for i,m in enumerate(masks)
                    if m.getpixel(keep)>0 and m.getpixel(remove)==0
                    and 0.02 < sum(m.histogram()[1:])/(size[0]*size[1]) < 0.98]
        if not candidates:
            raise RuntimeError(f"No usable subject mask in photo {name}")
        i,raw=candidates[0]
        apply_mask(source,raw).save(out/f"{name}-raw.png")
        alpha,corrected=session.refine(i,24,"native")
        end=time.perf_counter()
        assert alpha.size == size and alpha.getbbox()
        assert any(alpha.histogram()[1:255]), "Expected partial-alpha boundary"
        apply_mask(source,alpha).save(out/f"{name}-refined.png")
        if corrected is not None:
            apply_mask(corrected,alpha).save(out/f"{name}-halo-corrected.png")
        record.update(refinement_s=round(end-selected,3),
                      final_backend=session.backend,
                      partial_alpha_pixels=sum(alpha.histogram()[1:255]),
                      coverage=round(sum(alpha.histogram()[1:])/(size[0]*size[1]),4))
        metrics.append(record)
        print(json.dumps(record))
    finally:
        session.close()
(out/"metrics.json").write_text(json.dumps(metrics,indent=2),encoding="utf-8")
