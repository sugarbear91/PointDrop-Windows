"""Run the packaged UI on synthetic data without changing any system cursor."""

import os
import sys
import importlib.util
from types import SimpleNamespace
from PIL import Image, ImageDraw
from .app import App


def exercise(root, path):
    if getattr(sys, "frozen", False):
        # Required release mitigation for GHSA-rr9w-vmjp-9cg9. Check both
        # the Python wrapper and the native arithmetic extension.
        for module in ("PIL.ImageMath", "PIL._imagingmath"):
            assert importlib.util.find_spec(module) is None, f"Excluded module is present: {module}"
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
    app.show("Reactive")
    root.geometry("960x625")
    root.update()
    grid = app.frames
    assert grid.canvas.winfo_height() >= 90, "Frame grid is too small"
    app.project.add_images([(Image.new("RGBA",(24,24),color), color, timing)
                            for color,timing in (("red",150),("green",200),("blue",300),("white",400))])
    app.frame_list([])
    root.update()
    assert len(grid.photos)==5 and all(grid.photos.values())
    assert grid.columns>=3
    def grid_event(i,state=0,grip=False):
        x0,y0,x1,y1=grid.bounds(i)
        return SimpleNamespace(x=x1-10 if grip else (x0+x1)//2,
                               y=y0+10 if grip else (y0+y1)//2,state=state)
    def grid_click(i,state=0):
        e=grid_event(i,state)
        grid.press(e)
        grid.release(e)
    grid_click(0)
    grid_click(2,4)
    assert grid.indices()==[0,2]
    grid_click(1,1)
    assert grid.indices()==[1,2]
    grid.select([])
    start=SimpleNamespace(x=1,y=1,state=0)
    x0,y0,x1,y1=grid.bounds(2)
    end=SimpleNamespace(x=x1-3,y=y1-3,state=0)
    grid.press(start)
    grid.drag(end)
    grid.release(end)
    assert grid.indices()==[0,1,2]
    original=[f["id"] for f in app.project.data["frames"]]
    grid.select([0])
    start=grid_event(0,grip=True)
    end=grid_event(2)
    end.x=grid.bounds(2)[2]-5
    grid.press(start)
    grid.drag(end)
    grid.release(end)
    assert [f["id"] for f in app.project.data["frames"]][:3]==original[1:3]+original[:1]
    app.undo_frames()
    assert [f["id"] for f in app.project.data["frames"]]==original
    grid.select_all()
    assert grid.indices()==list(range(5))
    app.project.set_delays(grid.indices(),125)
    app.frame_list()
    assert grid.delays==[125]*5
    released=app.project.data["idle"]
    app.project.clear()
    app.frame_list([])
    app.undo_frames()
    assert len(app.project.data["frames"])==5 and app.project.data["idle"]==released
    app.choose_roles(True)
    assert len(app.project.selected_roles())==13
    app.choose_roles(False)
    assert not app.project.selected_roles()
    app.choose_roles(True)
    app.toggle()
    root.update()
    app.toggle()
    app.session.start(app.lib, app.project, check=True)
    assert not errors, errors
    app.show("Create")
    root.update()
    # Exercise the actual outline UI: clicking, rubber-band motion, undoing
    # a point, applying both operations and preserving the source until Apply.
    assert not app.create_split.tk.getboolean(app.create_split.cget("opaqueresize"))
    editor.mode.set("Cut out to remove")
    root.update()
    editor.fit()
    root.update()
    x, y, w, h, iw, ih = editor.geometry()
    def click_at(a, b):
        return SimpleNamespace(x=x+(a+.5)*w/iw,y=y+(b+.5)*h/ih)
    original = editor.image.tobytes()
    hotspot = editor.spot
    editor.press(click_at(10,10))
    editor.motion(click_at(90,10))
    assert editor.c.find_withtag("outline-guide"), "Missing live connecting line"
    editor.press(click_at(90,10))
    editor.press(click_at(90,90))
    editor.press(click_at(10,90))
    assert editor.image.tobytes() == original
    assert editor.c.find_withtag("outline")
    editor.undo()
    assert len(editor.points) == 3
    editor.press(click_at(10,90))
    editor.finish()
    assert editor.image.getpixel((50,50))[3] == 0
    assert editor.image.getpixel((150,150))[3] == 255
    assert editor.image.size == (300,420) and editor.spot == hotspot
    editor.undo()
    assert editor.image.tobytes() == original
    editor.mode.set("Cut out to keep")
    editor.points = [(10,10),(90,10),(90,90),(10,90)]
    editor.finish()
    assert editor.image.size == (81,81)
    editor.undo()
    assert editor.image.tobytes() == original
    root.update()
    # Resize the sash: cursor preview must not be regenerated for geometry only.
    old_preview = editor.small
    sx, sy = app.create_split.sash_coord(0)
    app.create_split.sash_place(0,sx,max(120,sy-40))
    root.update()
    assert editor.small is old_preview
    editor.trim()
    editor.undo()
    editor.mode.set("Crop")
    root.update()
    gx,gy,gw,gh,*_ = editor.geometry()
    event = SimpleNamespace(x=gx+gw*.3,y=gy+gh*.3)
    editor.press(event)
    editor.release(SimpleNamespace(x=gx+gw*.7,y=gy+gh*.7))
    assert editor.image.width < 300
    editor.undo()
    editor.dirty = False
    root.update()
    assert not errors, errors
    # Only the disposable installer test enables a real persistent session.
    if os.environ.get("POINTDROP_TEST_PERSIST") == "1":
        app.session.start(app.lib)
        assert app.session.active() == "static"
    app.close()
