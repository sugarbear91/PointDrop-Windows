"""Run the packaged UI on synthetic data without changing any system cursor."""

import os
from types import SimpleNamespace
from pathlib import Path
from PIL import Image, ImageDraw
from .app import App


def exercise(root, path):
    assert Path(__file__).with_name("smart_worker.py").is_file()
    if os.environ.get("POINTDROP_BUNDLE_SMOKE") == "1":
        from .smart import LocalSession, pack_paths, apply_mask
        python, model = pack_paths(path)
        # The installed app must discover the bundled pack, not a local override.
        assert model.parent == Path(__import__("sys").executable).parent / "SmartSelect"
        source = Image.new("RGBA",(192,128),"#d8dfe8")
        d=ImageDraw.Draw(source)
        d.ellipse((25,16,105,106),fill="#263f77")
        d.rectangle((132,30,180,90),fill="#b14b27")
        session=LocalSession(source,python,model)
        try:
            session.ready()
            masks=session.predict([[60,60,1],[160,60,0]])
            candidate=next(i for i,m in enumerate(masks) if m.getpixel((60,60))>0 and m.getpixel((160,60))==0)
            alpha,_=session.refine(candidate,24,"fast")
            assert apply_mask(source,alpha).size == source.size
            assert any(alpha.histogram()[1:255])
        finally:
            session.close()
    app = App(root, path)
    errors = []
    root.report_callback_exception = lambda t, v, tb: errors.append(str(v))
    root.geometry("960x625")
    root.update()
    editor = app.editor
    im = Image.new("RGBA", (420, 300), "#6fbcff")
    ImageDraw.Draw(im).ellipse((20, 20, 190, 190), fill="#5633ee")
    image = path / "test photo.png"
    im.save(image)
    app.open(image)
    root.update()
    editor.size.set(24)
    root.update()
    assert editor.image.size == (420, 300) and editor.render().size == (24, 24)
    event = SimpleNamespace(
        x=editor.c.winfo_width() // 2, y=editor.c.winfo_height() // 2, delta=120
    )
    editor.zoom(event)
    editor.mode.set("Erase")
    editor.press(event)
    editor.release(event)
    root.update()
    assert editor.image.getpixel((210, 150))[3] == 0
    editor.undo()
    assert editor.image.getpixel((210, 150))[3] == 255
    app.save()
    first = editor.key
    editor.rotate()
    app.save()
    assert app.lib.data["items"][first]["revision"] == 2
    app.save(True)
    assert editor.key != first
    app.lib.assign("Normal", first)
    app.project.set_idle(first)
    app.project.set_pressed(im, "Held")
    app.refresh()
    for name in app.pages:
        app.show(name)
        root.update()
    app.toggle()
    root.update()
    app.toggle()
    app.session.start(app.lib, app.project, check=True)
    assert not errors, errors
    app.show("Create")
    root.update()
    editor.mode.set("Outline")
    editor.points = [(5, 5), (100, 7), (100, 150), (7, 150)]
    editor.undo()
    assert len(editor.points) == 3
    editor.finish()
    editor.undo()
    assert editor.image.size == (300, 420)
    editor.trim()
    editor.undo()
    editor.mode.set("Crop")
    editor.press(event)
    editor.release(SimpleNamespace(x=event.x + 30, y=event.y + 30))
    assert editor.image.width < 300
    editor.undo()
    editor.dirty = False
    root.update()
    assert not errors, errors
    app.close()
