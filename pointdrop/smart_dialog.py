"""Modal click-guided selection preview; only Apply edits the document."""
import queue
import threading
import tkinter as tk
from tkinter import ttk, messagebox
from PIL import Image, ImageTk
from .smart import LocalSession, apply_mask, pack_paths, MAX_POINTS, matting_available, EDGE_WIDTHS


class SmartDialog:
    def __init__(self, root, editor, profile):
        editor.require()
        if editor.points:
            raise ValueError("Finish or undo the outline before Smart Select.")
        python, model = pack_paths(profile)
        self.editor = editor
        self.original_ref = editor.image
        self.source = editor.image.copy()
        self.window = tk.Toplevel(root)
        self.window.title("Smart Select · Offline AI")
        self.window.transient(root)
        self.window.protocol("WM_DELETE_WINDOW", self.close)
        self.window.bind("<Escape>", lambda _: self.close())
        self.window.geometry(f"{min(920, root.winfo_screenwidth()-70)}x{min(700, root.winfo_screenheight()-90)}")
        self.window.grab_set()
        self.status = tk.StringVar(value="Starting local AI model…")
        self.backend = tk.StringVar(value="Detecting…")
        self.add = tk.BooleanVar(value=True)
        self.preview = tk.BooleanVar(value=False)
        self.points = []
        self.masks = []
        self.refined = {}
        self.corrected = {}
        self.halo = tk.BooleanVar(value=False)
        self.quality = tk.StringVar(value="Native")
        self.matting = matting_available(model)
        self.show_refined = tk.BooleanVar(value=True)
        self.edge_width = tk.StringVar(value="Normal")
        self.index = 0
        self.busy = True
        self.closed = False
        self.session = None
        self.commands = queue.Queue(maxsize=1)
        self.events = queue.Queue()
        self.cancelled = threading.Event()
        toolbar = ttk.Frame(self.window, padding=8)
        toolbar.pack(fill="x")
        ttk.Radiobutton(toolbar, text="Keep", variable=self.add, value=True).pack(side="left", padx=5)
        ttk.Radiobutton(toolbar, text="Remove", variable=self.add, value=False).pack(side="left", padx=5)
        ttk.Checkbutton(toolbar, text="Preview cutout", variable=self.preview, command=self.draw).pack(side="left")
        self.next = ttk.Button(toolbar, text="Next mask", command=self.cycle)
        self.next.pack(side="left", padx=5)
        self.reset = ttk.Button(toolbar, text="Reset", command=self.clear)
        self.reset.pack(side="left")
        edges = ttk.Frame(self.window, padding=(8, 0, 8, 8))
        edges.pack(fill="x")
        ttk.Label(edges, text="Edge refinement:").pack(side="left")
        self.width_menu = ttk.Combobox(edges, textvariable=self.edge_width,
                                      values=("Narrow", "Normal", "Wide"), width=9, state="readonly")
        self.width_menu.pack(side="left", padx=5)
        self.refine_button = ttk.Button(edges, text="Refine edges", command=self.refine)
        self.refine_button.pack(side="left")
        self.refined_toggle = ttk.Checkbutton(edges, text="Show refined edges",
                                             variable=self.show_refined, command=self.toggle_refined)
        self.refined_toggle.pack(side="left", padx=5)
        if not self.matting:
            ttk.Label(edges, text="Requires updated offline AI pack").pack(side="left")
        quality_row = ttk.Frame(self.window, padding=(8, 0, 8, 8))
        quality_row.pack(fill="x")
        ttk.Label(quality_row, text="Quality:").pack(side="left")
        self.quality_menu = ttk.Combobox(quality_row, textvariable=self.quality,
                                        values=("Native", "Fast"), width=9, state="readonly")
        self.quality_menu.pack(side="left", padx=5)
        self.halo_toggle = ttk.Checkbutton(quality_row, text="Reduce background color halos",
                                          variable=self.halo, command=self.draw)
        self.halo_toggle.pack(side="left", padx=5)
        ttk.Label(quality_row, textvariable=self.backend).pack(side="right", padx=5)
        self.canvas = tk.Canvas(self.window, bg="#26323d", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True, padx=8)
        self.canvas.bind("<Configure>", lambda _: self.draw())
        self.canvas.bind("<Button-1>", self.click)
        self.progress = ttk.Progressbar(self.window, mode="indeterminate")
        self.progress.pack(fill="x", padx=8, pady=(4,0))
        self.progress.start(12)
        footer = ttk.Frame(self.window, padding=8)
        footer.pack(fill="x")
        ttk.Label(footer, textvariable=self.status, wraplength=480).pack(side="left", fill="x", expand=True)
        self.apply = ttk.Button(footer, text="Apply cutout", command=self.confirm)
        self.apply.pack(side="right")
        ttk.Button(footer, text="Cancel", command=self.close).pack(side="right", padx=8)
        self.controls()
        self.thread = threading.Thread(target=self.worker, args=(python, model), daemon=True)
        self.thread.start()
        self.window.after(80, self.poll)

    def worker(self, python, model):
        try:
            with_session = LocalSession(self.source, python, model)
            self.session = with_session
            with_session.on_progress = lambda event: self.events.put(("progress", event))
            try:
                if self.cancelled.is_set():
                    return
                with_session.ready()
                self.events.put(("backend", getattr(with_session, "backend", "CPU")))
                self.events.put(("ready", None))
                while not self.cancelled.is_set():
                    request = self.commands.get()
                    if request is None or self.cancelled.is_set():
                        return
                    operation, payload = request
                    if operation == "refine":
                        try:
                            result = with_session.refine(*payload)
                            self.events.put(("backend", getattr(with_session, "backend", "CPU")))
                            self.events.put(("refined", (payload[0], result)))
                        except Exception as exc:
                            self.events.put(("backend", getattr(with_session, "backend", "CPU")))
                            self.events.put(("refine-error", str(exc)))
                    else:
                        masks = with_session.predict(payload)
                        self.events.put(("backend", getattr(with_session, "backend", "CPU")))
                        self.events.put(("mask", masks))
            finally:
                with_session.close()
        except Exception as exc:
            self.events.put(("error", str(exc)))

    def controls(self):
        self.apply.state(["!disabled"] if self.masks and not self.busy else ["disabled"])
        self.next.state(["!disabled"] if len(self.masks) > 1 and not self.busy else ["disabled"])
        self.reset.state(["disabled"] if self.busy else ["!disabled"])
        self.refine_button.state(["!disabled"] if self.matting and self.masks and not self.busy else ["disabled"])
        self.refined_toggle.state(["!disabled"] if self.index in self.refined and not self.busy else ["disabled"])
        self.width_menu.configure(state="readonly" if self.matting and not self.busy else "disabled")
        self.quality_menu.configure(state="readonly" if self.matting and not self.busy else "disabled")
        self.halo_toggle.state(["!disabled"] if self.show_refined.get() and self.index in self.corrected and not self.busy else ["disabled"])

    def toggle_refined(self):
        self.controls()
        self.draw()

    def current_source(self):
        if self.show_refined.get() and self.halo.get() and self.index in self.corrected:
            return self.corrected[self.index]
        return self.source

    def current_mask(self):
        if self.show_refined.get() and self.index in self.refined:
            return self.refined[self.index]
        return self.masks[self.index]

    def refine(self):
        if self.busy or not self.masks or not self.matting:
            return
        widths = dict(zip(("Narrow", "Normal", "Wide"), EDGE_WIDTHS))
        self.busy = True
        self.show_progress({"stage":"refine"})
        self.status.set("Refining fine edges locally… This may take a while.")
        self.commands.put_nowait(("refine", (self.index, widths[self.edge_width.get()], self.quality.get().lower())))
        self.controls()

    def draw(self):
        c = self.canvas
        c.delete("all")
        if c.winfo_width() < 5 or c.winfo_height() < 5:
            return
        scale = min((c.winfo_width()-4)/self.source.width, (c.winfo_height()-4)/self.source.height)
        w, h = max(1, round(self.source.width*scale)), max(1, round(self.source.height*scale))
        x, y = (c.winfo_width()-w)//2, (c.winfo_height()-h)//2
        self.geometry = x, y, w, h
        picture = self.source.copy()
        if self.masks:
            mask = self.current_mask()
            if self.preview.get():
                try:
                    picture = apply_mask(self.current_source(), mask)
                except ValueError:
                    pass
            else:
                tint = Image.new("RGBA", picture.size, (25, 224, 172, 110))
                tint.putalpha(mask.point(lambda a: a*110//255))
                picture = Image.alpha_composite(picture, tint)
        from .editor import checker
        bg = checker(w, h)
        layers = picture.resize((w,h), Image.Resampling.LANCZOS)
        bg.paste(layers, (0,0), layers)
        self.photo = ImageTk.PhotoImage(bg)
        c.create_image(x, y, anchor="nw", image=self.photo)
        for a,b,keep in self.points:
            px,py = x+(a+.5)*w/self.source.width, y+(b+.5)*h/self.source.height
            c.create_oval(px-5,py-5,px+5,py+5,fill="#34d399" if keep else "#f87171",outline="white",width=2)

    def click(self, event):
        if self.busy or self.closed or not hasattr(self, "geometry"):
            return
        x,y,w,h = self.geometry
        if not (x <= event.x < x+w and y <= event.y < y+h):
            return
        if len(self.points) >= MAX_POINTS or (not self.points and not self.add.get()):
            self.status.set("Start with a Keep click; reset after 64 points.")
            return
        self.points.append([int((event.x-x)*self.source.width/w),
                            int((event.y-y)*self.source.height/h), int(self.add.get())])
        self.masks = []
        self.refined.clear()
        self.corrected.clear()
        self.busy = True
        self.show_progress({"stage":"select"})
        self.status.set("Selecting locally…")
        self.commands.put_nowait(("select", [p[:] for p in self.points]))
        self.controls()
        self.draw()

    def show_progress(self, event):
        stage = event["stage"]
        messages = {
            "startup": "Loading local AI models…",
            "select": "Finding the selected object…",
            "refine": "Refining edges…",
            "colors": "Estimating background color halos…",
            "fallback": "GPU unavailable. Retrying on CPU…",
        }
        self.progress.stop()
        if stage == "tiles" and event.get("total"):
            done,total = event["done"],event["total"]
            self.progress.configure(mode="determinate", maximum=total, value=done)
            self.status.set(f"Native refinement: {done} of {total} tiles checked")
        else:
            self.progress.configure(mode="indeterminate", maximum=100, value=0)
            self.progress.start(12)
            self.status.set(messages.get(stage,"Processing locally…"))

    def poll(self):
        if self.closed:
            return
        try:
            kind, value = self.events.get_nowait()
            if kind == "progress":
                self.show_progress(value)
                self.window.after(20, self.poll)
                return
            if kind == "backend":
                self.backend.set(value)
                self.window.after(80, self.poll)
                return
            self.busy = False
            self.progress.stop()
            self.progress.configure(mode="determinate", maximum=100, value=100)
            if kind == "ready":
                self.status.set("Click the object to keep. Add or remove points to refine it.")
            elif kind == "mask":
                self.masks = value
                self.index = 0
                self.status.set("Review the mask or try another. Apply when ready.")
            elif kind == "refined":
                index, (alpha, corrected) = value
                if alpha.size == self.source.size and alpha.mode == "L" and alpha.getbbox():
                    self.refined[index] = alpha
                    self.corrected.pop(index, None)
                    if corrected is not None and corrected.size == self.source.size and corrected.mode == "RGBA" and corrected.getchannel("A").tobytes() == self.source.convert("RGBA").getchannel("A").tobytes():
                        self.corrected[index] = corrected
                    self.show_refined.set(True)
                    self.preview.set(True)
                    self.status.set("Refined edges ready. Toggle Show refined edges to compare.")
                else:
                    self.status.set("Invalid refined mask. Original mask retained.")
            elif kind == "refine-error":
                self.status.set("Edge refinement failed; original mask retained. " + value[:180])
            else:
                self.status.set("Smart Select failed.")
                messagebox.showerror("Smart Select", value, parent=self.window)
                self.close()
                return
            self.controls()
            self.draw()
        except queue.Empty:
            pass
        self.window.after(80, self.poll)

    def clear(self):
        self.points.clear()
        self.masks = []
        self.refined.clear()
        self.corrected.clear()
        self.index = 0
        self.controls()
        self.draw()

    def cycle(self):
        self.index = (self.index+1) % len(self.masks)
        self.controls()
        self.draw()

    def confirm(self):
        if self.busy or not self.masks:
            return
        if self.editor.image is not self.original_ref or self.editor.image.tobytes() != self.source.tobytes():
            messagebox.showwarning("Smart Select", "The source image changed. Reopen Smart Select to edit the new image.", parent=self.window)
            self.close()
            return
        try:
            result = apply_mask(self.current_source(), self.current_mask())
        except ValueError as exc:
            messagebox.showerror("Smart Select", str(exc), parent=self.window)
            return
        self.editor.remember()
        self.editor.image = result
        self.editor.schedule()
        self.editor.status.set("Applied offline cutout. Undo restores the original.")
        self.close()

    def close(self):
        if self.closed:
            return
        self.closed = True
        self.cancelled.set()
        if self.session is not None:
            self.session.stop()
        try:
            self.commands.put_nowait(None)
        except queue.Full:
            pass
        self.window.grab_release()
        self.window.destroy()
