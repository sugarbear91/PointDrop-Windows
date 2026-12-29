"""Run the packaged UI on synthetic data without changing any system cursor."""

from types import SimpleNamespace
from PIL import Image, ImageDraw
from .app import App


def exercise(root, path):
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
    app.close()
