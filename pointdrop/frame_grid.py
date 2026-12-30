"""Small scrollable frame grid with native Tk thumbnails and selection."""
import math
import tkinter as tk
from tkinter import ttk
from PIL import Image, ImageTk
from .editor import checker


class FrameGrid(ttk.Frame):
    """Select by click/modifiers or marquee; drag the corner grip to reorder."""

    def __init__(self, parent, on_selection, on_reorder, on_delete, on_timing):
        super().__init__(parent)
        self.canvas = tk.Canvas(self, height=180, highlightthickness=0, takefocus=True)
        scroll = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        scale = max(1, min(2, self.winfo_fpixels("1i") / 96))
        self.w, self.h, self.thumb = (round(n*scale) for n in (112, 108, 64))
        self.frames, self.selected, self.photos = [], set(), {}
        self.anchor = None
        self.columns = 1
        self.gesture = None
        self.autoscroll = None
        self.on_selection, self.on_reorder = on_selection, on_reorder
        self.on_delete, self.on_timing = on_delete, on_timing
        self.colors = ("#202329", "#2e333c", "#f5f7fb", "#414855", "#2264a1")
        for seq, fn in [
            ("<Configure>", self.resize), ("<Button-1>", self.press),
            ("<B1-Motion>", self.drag), ("<ButtonRelease-1>", self.release),
            ("<MouseWheel>", self.wheel), ("<Button-4>", self.wheel),
            ("<Button-5>", self.wheel), ("<Control-a>", self.select_all),
            ("<Delete>", self.delete_key), ("<Double-Button-1>", self.double_click),
        ]:
            self.canvas.bind(seq, fn)

    def theme(self, background, field, ink, edge, active):
        self.colors = background, field, ink, edge, active
        self.canvas.configure(bg=background)
        self.draw()

    def set_frames(self, frames, load_image, delay, selected=None, reveal=False):
        ids = {self.frames[i]["id"] for i in self.selected if i < len(self.frames)}
        self.frames = list(frames)
        self.delays = [delay(f) for f in self.frames]
        if selected is None:
            self.selected = {i for i,f in enumerate(frames) if f["id"] in ids}
        else:
            self.selected = {i for i in selected if 0 <= i < len(frames)}
        self.anchor = min(self.selected) if self.selected else None
        current = {f["id"] for f in frames}
        self.photos = {k:v for k,v in self.photos.items() if k in current}
        for i, frame in enumerate(frames):
            key = frame["id"]
            if key not in self.photos:
                bg = checker(self.thumb, self.thumb).convert("RGBA")
                try:
                    im = load_image(i).convert("RGBA")
                    im.thumbnail((self.thumb, self.thumb), Image.Resampling.LANCZOS)
                    bg.alpha_composite(im, ((self.thumb-im.width)//2, (self.thumb-im.height)//2))
                except (OSError, ValueError):
                    # Keep the frame selectable for removal even if its file is damaged.
                    self.photos[key] = None
                    continue
                self.photos[key] = ImageTk.PhotoImage(bg, master=self.canvas)
        self.draw()
        if reveal and self.selected:
            self.see(max(self.selected))
        self.on_selection()

    def resize(self, _=None):
        columns = max(1, self.canvas.winfo_width()//self.w)
        if columns != self.columns:
            self.columns = columns
            self.draw()
        else:
            self.region()

    def region(self):
        height = math.ceil(len(self.frames)/self.columns)*self.h
        self.canvas.configure(scrollregion=(0,0,self.canvas.winfo_width(),
                                             max(height,self.canvas.winfo_height())))

    def bounds(self, i):
        x, y = (i%self.columns)*self.w, (i//self.columns)*self.h
        return x+4,y+4,x+self.w-4,y+self.h-4

    def draw(self):
        c = self.canvas
        c.delete("all")
        bg, field, ink, edge, active = self.colors
        if not self.frames:
            c.create_text(12, 12, anchor="nw", text="Add images or a GIF to build your held sequence.",
                          fill=ink, font=("Segoe UI", 10))
        for i, f in enumerate(self.frames):
            x0,y0,x1,y1 = self.bounds(i)
            cx = (x0+x1)/2
            c.create_rectangle(x0,y0,x1,y1, fill=field, outline=edge, width=1,
                               tags=("tile",f"tile-{i}"))
            photo = self.photos.get(f["id"])
            if photo:
                c.create_image(cx, y0+9+self.thumb/2, image=photo)
            else:
                c.create_text(cx,y0+9+self.thumb/2,text="Missing",fill=ink)
            c.create_text(cx,y1-10,text=f"{i+1}  ·  {self.delays[i]} ms",
                          fill=ink,font=("Segoe UI",9))
            c.create_text(x1-11,y0+10,text="≡",fill=ink,font=("Segoe UI",10,"bold"))
        self.region()
        self.paint_selection()

    def paint_selection(self, changed=None):
        _, field, _, edge, active = self.colors
        for i in (range(len(self.frames)) if changed is None else changed):
            chosen = i in self.selected
            self.canvas.itemconfigure(f"tile-{i}", fill=field,
                                      outline=active if chosen else edge,
                                      width=3 if chosen else 1)

    def select(self, values):
        values = set(values)
        if values != self.selected:
            changed = self.selected ^ values
            self.selected = values
            self.paint_selection(changed)
            self.on_selection()

    def indices(self):
        return sorted(self.selected)

    def select_all(self, _=None):
        self.select(range(len(self.frames)))
        self.anchor = 0 if self.frames else None
        return "break"

    def delete_key(self, _):
        if self.selected:
            self.on_delete()
        return "break"

    def double_click(self, event):
        i = self.index_at(*self.position(event))
        if i is not None and not self.grip(i,*self.position(event)):
            if i not in self.selected:
                self.select([i])
            self.on_timing()
        return "break"

    def position(self, e):
        return self.canvas.canvasx(e.x), self.canvas.canvasy(e.y)

    def index_at(self, x, y):
        if x < 0 or y < 0:
            return None
        col, row = int(x//self.w), int(y//self.h)
        i = row*self.columns+col
        if col >= self.columns or i >= len(self.frames):
            return None
        x0,y0,x1,y1 = self.bounds(i)
        return i if x0 <= x <= x1 and y0 <= y <= y1 else None

    def grip(self, i, x, y):
        _,y0,x1,_ = self.bounds(i)
        return x >= x1-23 and y <= y0+22

    def press(self, e):
        self.canvas.focus_set()
        x,y = self.position(e)
        i = self.index_at(x,y)
        ctrl, shift = bool(e.state & 4), bool(e.state & 1)
        before = set(self.selected)
        reorder = i is not None and self.grip(i,x,y)
        if reorder:
            if i not in before: self.select([i])
        elif i is None:
            if not (ctrl or shift): self.select([])
        elif shift and self.anchor is not None:
            span = set(range(min(i,self.anchor),max(i,self.anchor)+1))
            self.select(before|span if ctrl else span)
        elif ctrl:
            self.select(before^{i})
            self.anchor = i
        else:
            self.select([i])
            self.anchor = i
        self.gesture = dict(x=x,y=y,before=before,ctrl=ctrl,shift=shift,
                            reorder=reorder,moved=False,last=(e.x,e.y))

    def insertion(self, x, y):
        col = max(0,min(self.columns-1,int(x//self.w)))
        row = max(0,int(y//self.h))
        i = row*self.columns+col
        return min(len(self.frames), i + int(x-col*self.w >= self.w/2))

    def track(self, ex, ey):
        g = self.gesture
        if not g:
            return
        x,y = self.canvas.canvasx(ex), self.canvas.canvasy(ey)
        if not g["moved"] and abs(x-g["x"])+abs(y-g["y"]) < 7:
            return
        g["moved"] = True
        c = self.canvas
        c.delete("drag-indicator")
        color = self.colors[4]
        if g["reorder"]:
            before = self.insertion(x,y)
            g["target"] = before
            if before == len(self.frames) and before and before%self.columns == 0:
                x0,y0,x1,y1 = self.bounds(before-1)
                c.create_line(x1+2,y0,x1+2,y1,width=3,fill=color,tags="drag-indicator")
            else:
                x0,y0,_,y1 = self.bounds(before)
                c.create_line(x0-2,y0,x0-2,y1,width=3,fill=color,tags="drag-indicator")
        else:
            left,right = sorted((g["x"],x)); top,bottom = sorted((g["y"],y))
            hits = set()
            for i in range(len(self.frames)):
                x0,y0,x1,y1 = self.bounds(i)
                if x0<=right and x1>=left and y0<=bottom and y1>=top:
                    hits.add(i)
            selected = g["before"]^hits if g["ctrl"] else (
                       g["before"]|hits if g["shift"] else hits)
            self.select(selected)
            c.create_rectangle(left,top,right,bottom,outline=color,dash=(4,3),
                               width=2,tags="drag-indicator")

    def drag(self, e):
        if not self.gesture:
            return
        self.gesture["last"] = (e.x,e.y)
        self.track(e.x,e.y)
        if self.autoscroll is None:
            self.autoscroll = self.after(60,self.scroll_drag)

    def scroll_drag(self):
        self.autoscroll = None
        if not self.gesture or not self.gesture["moved"]:
            return
        x,y = self.gesture["last"]
        direction = -1 if y < 15 else 1 if y > self.canvas.winfo_height()-15 else 0
        if direction:
            self.canvas.yview_scroll(direction,"units")
            self.track(x,y)
        self.autoscroll = self.after(60,self.scroll_drag)

    def release(self, e):
        if self.autoscroll is not None:
            self.after_cancel(self.autoscroll)
            self.autoscroll = None
        if not self.gesture:
            return
        self.track(e.x,e.y)
        g, self.gesture = self.gesture, None
        self.canvas.delete("drag-indicator")
        if g["moved"] and g["reorder"]:
            self.on_reorder(self.indices(),g.get("target",len(self.frames)))
        elif g["moved"] and self.selected:
            self.anchor = min(self.selected)

    def see(self, i):
        _,y0,_,y1 = self.bounds(i)
        height = max(self.canvas.winfo_height(), math.ceil(len(self.frames)/self.columns)*self.h)
        top = self.canvas.canvasy(0)
        if y0 < top:
            self.canvas.yview_moveto(y0/height)
        elif y1 > top + self.canvas.winfo_height():
            self.canvas.yview_moveto(max(0,y1-self.canvas.winfo_height())/height)

    def wheel(self, e):
        delta = getattr(e,"delta",0)
        direction = -1 if delta > 0 or getattr(e,"num",0)==4 else 1
        self.canvas.yview_scroll(direction,"units")
        return "break"
