"""Point Drop's Windows desktop UI."""

import os, sys, tkinter as tk
from pathlib import Path
from tkinter import ttk, filedialog as fd, messagebox as msg, simpledialog
from tkinterdnd2 import DND_FILES
from PIL import Image, ImageTk, ImageGrab
from . import core, windows, portable, __version__
from .reactive import ReactiveProject
from .editor import Editor, CUTOUT_MODES
from .profile import DATA


def button(parent, text, command, primary=False):
    return ttk.Button(
        parent,
        text=text,
        command=command,
        style="Accent.TButton" if primary else "TButton",
    )


def row(parent, *items):
    box = ttk.Frame(parent)
    box.pack(fill="x", pady=4)
    for name, action in items:
        button(box, name, action).pack(side="left", padx=(0, 5))
    return box


def label(parent, text, style="TLabel"):
    l = ttk.Label(parent, text=text, style=style)
    l.pack(anchor="w", pady=(5, 4))
    return l


class App:
    def __init__(self, root, path=DATA):
        self.root = root
        self.lib = core.Library(path)
        self.project = ReactiveProject(path)
        self.session = windows.Session()
        root.title("Point Drop   •   Windows beta")
        # Keep controls within the work area on scaled laptop displays.
        scale = min(
            root.winfo_fpixels("1i") / 96,
            root.winfo_screenwidth() / 1000,
            root.winfo_screenheight() / 750,
        )
        scale = max(1.0, scale)
        root.tk.call("tk", "scaling", scale * 96 / 72)
        root.geometry(
            f"{min(int(1040 * scale), root.winfo_screenwidth() - 32)}x{min(int(670 * scale), root.winfo_screenheight() - 90)}"
        )
        root.minsize(int(890 * scale), int(575 * scale))
        self.logo = ImageTk.PhotoImage(
            core.load_image(Path(__file__).with_name("pointdrop.png")).resize((36, 36))
        )
        root.iconphoto(True, self.logo)
        root.report_callback_exception = lambda t, v, tb: msg.showerror(
            "Point Drop", str(v) or t.__name__, parent=root
        )
        self.status = tk.StringVar(value="Ready")
        self.active = tk.StringVar(value="Windows scheme")
        self.dark = not (path / "light").exists()
        self.style = ttk.Style(root)
        self.style.theme_use("clam")
        self.style.configure(".", font=("Segoe UI", 10))
        self.style.configure("Title.TLabel", font=("Segoe UI", 18, "bold"))
        self.style.configure("Bold.TLabel", font=("Segoe UI", 11, "bold"))
        self.style.configure(
            "TButton", padding=(10, 6), width=0, anchor="center", borderwidth=1
        )
        self.style.configure("Nav.TButton", anchor="w", padding=(14, 10))
        self.style.configure("Selected.TButton", anchor="w", padding=(14, 10))
        self.style.configure("TEntry", padding=5)
        self.style.configure("TCombobox", padding=4)
        self.sidebar = ttk.Frame(root, style="Side.TFrame", padding=12)
        self.sidebar.pack(side="left", fill="y")
        ttk.Label(
            self.sidebar,
            text="  Point Drop",
            image=self.logo,
            compound="left",
            style="Brand.TLabel",
        ).pack(pady=(8, 26), anchor="w")
        self.content = ttk.Frame(root, padding=(18, 10, 18, 8))
        self.content.pack(fill="both", expand=True)
        ttk.Label(
            self.content, textvariable=self.status, style="Info.TLabel", anchor="w"
        ).pack(side="bottom", fill="x", pady=(8, 0))
        self.pages = {}
        self.nav = {}
        for name, method in [
            ("Create", self.create),
            ("My cursors", self.library),
            ("Cursor roles", self.roles),
            ("Reactive", self.reactive),
            ("Settings", self.settings),
        ]:
            b = ttk.Button(
                self.sidebar,
                text=name,
                command=lambda n=name: self.show(n),
                style="Nav.TButton",
            )
            b.pack(fill="x", pady=2)
            self.nav[name] = b
            page = self.pages[name] = ttk.Frame(self.content)
            method(page)
        button(self.sidebar, "Restore Windows", self.stop).pack(
            side="bottom", fill="x", pady=5
        )
        ttk.Label(self.sidebar, textvariable=self.active, style="Side.TLabel").pack(
            side="bottom", anchor="w", pady=6
        )
        root.drop_target_register(DND_FILES)
        root.dnd_bind("<<Drop>>", self.drop)
        root.bind("<Control-v>", self.paste)
        root.bind(
            "<Control-z>",
            lambda e: self.editor.undo() if self.current == "Create" else None,
        )
        root.bind(
            "<Control-s>", lambda e: self.save() if self.current == "Create" else None
        )
        root.bind("<Control-o>", lambda e: self.open())
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.theme()
        self.refresh()
        self.show("Create")
        self.poll()

    def theme(self):
        bg, side, field, ink, muted, edge, hover, accent = (
            (
                "#202329",
                "#181b20",
                "#2e333c",
                "#f5f7fb",
                "#b5bfce",
                "#414855",
                "#394456",
                "#83c9ff",
            )
            if self.dark
            else (
                "#f4f6fa",
                "#e7edf5",
                "#ffffff",
                "#192335",
                "#475873",
                "#cbd4e1",
                "#dce9fa",
                "#99d4ff",
            )
        )
        s = self.style
        s.configure(
            ".",
            background=bg,
            foreground=ink,
            fieldbackground=field,
            bordercolor=edge,
            lightcolor=edge,
            darkcolor=edge,
            arrowcolor=ink,
            insertcolor=ink,
        )
        s.configure("TButton", background=field, lightcolor=field, darkcolor=field)
        s.map("TButton", background=[("active", hover)], foreground=[("active", ink)])
        for style in ("Side.TFrame", "Side.TLabel", "Brand.TLabel", "Nav.TButton"):
            s.configure(
                style,
                background=side,
                bordercolor=side,
                lightcolor=side,
                darkcolor=side,
            )
        s.configure("Brand.TLabel", font=("Segoe UI", 13, "bold"))
        s.configure("Info.TLabel", foreground=muted)
        for style in ("Accent.TButton", "Selected.TButton"):
            s.configure(
                style,
                background=accent,
                foreground="#092942",
                bordercolor=accent,
                lightcolor=accent,
                darkcolor=accent,
            )
            s.map(
                style,
                background=[("active", "#b1ddff")],
                foreground=[("active", "#092942")],
            )
        s.map("TCheckbutton", background=[("active", bg)], foreground=[("active", ink)])
        s.configure("TCheckbutton", indicatorbackground=field, indicatorforeground=ink)
        s.map(
            "TCheckbutton",
            indicatorbackground=[("selected", "#2385ce")],
            indicatorforeground=[("selected", "white")],
        )
        s.map(
            "TCombobox",
            fieldbackground=[("readonly", field)],
            foreground=[("readonly", ink)],
            selectbackground=[("readonly", field)],
            selectforeground=[("readonly", ink)],
        )
        s.configure("Treeview", background=field, fieldbackground=field, rowheight=50)
        s.configure("Treeview.Heading", background=side)
        s.map(
            "Treeview",
            background=[("selected", "#2264a1")],
            foreground=[("selected", "white")],
        )
        self.frames.config(
            bg=field, fg=ink, selectbackground="#2264a1", selectforeground="white"
        )
        self.root.option_add("*TCombobox*Listbox.background", field)
        self.root.option_add("*TCombobox*Listbox.foreground", ink)

    def toggle(self):
        self.dark = not self.dark
        p = self.lib.path / "light"
        if self.dark:
            p.unlink(missing_ok=True)
        else:
            p.touch()
        self.theme()

    def show(self, name):
        self.current = name
        for n, page in self.pages.items():
            page.pack_forget()
            self.nav[n].config(style="Selected.TButton" if n == name else "Nav.TButton")
        self.pages[name].pack(fill="both", expand=True)
        self.status.set(
            {
                "Create": "Ctrl + scroll to zoom   •   Middle drag to pan   •   Right-click to undo",
                "My cursors": "Double-click a cursor to edit the saved master.",
                "Cursor roles": "Assignments are saved locally. Apply again after changes.",
                "Reactive": "Hold the left mouse button to play. Release to return to the idle image.",
                "Settings": "Windows 11 x64   •   Offline",
            }[name]
        )

    def create(self, p):
        bar = ttk.Frame(p)
        bar.pack(fill="x", pady=(3, 10))
        ttk.Label(bar, text="Create a cursor", style="Title.TLabel").pack(side="left")
        for title, fn in [
            ("Undo", lambda: self.editor.undo()),
            ("Fit", lambda: self.editor.fit()),
            ("Paste", self.paste),
            ("Open…", self.open),
        ]:
            button(bar, title, fn).pack(side="right", padx=3)
        split = tk.PanedWindow(
            p,
            orient="vertical",
            sashwidth=8,
            bg="#627b94",
            borderwidth=0,
            showhandle=True,
            opaqueresize=False,
        )
        split.pack(fill="both", expand=True)
        self.create_split = split
        canvas = tk.Canvas(
            split, width=300, height=270, bg="#151b25", highlightthickness=0
        )
        lower = ttk.Frame(split, padding=(0, 5))
        split.add(canvas, stretch="always", minsize=115)
        split.add(
            lower,
            stretch="never",
            minsize=int(225 * self.root.winfo_fpixels("1i") / 96),
        )
        info = ttk.Frame(lower)
        info.pack(side="right", padx=(6, 0))
        label(info, "Preview", "Info.TLabel")
        preview = tk.Label(info, bg="#535e6e", bd=0, highlightthickness=0)
        preview.pack()
        preview.bind("<Button-1>", lambda e: self.actual())
        e = self.editor = Editor(canvas, preview, self.lib.path / "undo", self.status)
        panel = ttk.Frame(lower)
        panel.pack(fill="both", expand=True)
        tools = ttk.Frame(panel)
        tools.pack(fill="x", pady=4)
        for name in ["Click point", "Crop", "Erase"]:
            ttk.Radiobutton(tools, text=name, variable=e.mode, value=name).pack(
                side="left", padx=(0, 10)
            )
        cutouts = ttk.Frame(panel)
        cutouts.pack(fill="x", pady=(0, 4))
        for name in CUTOUT_MODES:
            ttk.Radiobutton(cutouts, text=name, variable=e.mode, value=name).pack(
                side="left", padx=(0, 8)
            )
        apply = button(cutouts, "Apply", e.finish)
        apply.pack(side="left", padx=(0, 4))
        clear = button(cutouts, "Clear", e.clear_outline)
        clear.pack(side="left")
        def update_cutout_buttons(*_):
            state = "normal" if e.mode.get() in CUTOUT_MODES else "disabled"
            apply.configure(state=state)
            clear.configure(state=state)
        e.mode.trace_add("write", update_cutout_buttons)
        update_cutout_buttons()
        r = row(panel, ("Rotate", e.rotate), ("Trim", e.trim), ("Auto point", e.auto))
        ttk.Label(r, text="Brush").pack(side="left", padx=5)
        tk.Scale(
            r,
            variable=e.radius,
            from_=2,
            to=150,
            orient="horizontal",
            length=130,
            showvalue=False,
            bg="#53657a",
            troughcolor="#29394b",
            highlightthickness=0,
            bd=0,
            command=lambda _: e.schedule(),
        ).pack(side="left", fill="x", expand=True)
        ttk.Label(r, textvariable=e.radius, width=4).pack(side="left", padx=5)
        r = row(panel)
        ttk.Combobox(
            r,
            textvariable=e.size,
            values=(16, 24, 32, 40, 48, 64, 72, 96, 128, 192, 256),
            width=5,
            state="readonly",
        ).pack(side="left")
        ttk.Checkbutton(r, text="Small detail", variable=e.detail).pack(
            side="left", padx=8
        )
        ttk.Label(r, textvariable=e.info, style="Info.TLabel").pack(side="left")
        r = row(panel)
        ttk.Entry(r, textvariable=e.name, width=15).pack(
            side="left", fill="x", expand=True, padx=(0, 4)
        )
        for title, fn in [
            ("Save", self.save),
            ("Save copy", lambda: self.save(True)),
            ("Export .cur", self.export_cur),
        ]:
            button(r, title, fn, title == "Save").pack(side="left", padx=2)

    def actual(self):
        im = self.editor.render()
        pop = tk.Toplevel(self.root)
        pop.title("Actual pixels")
        pop.photo = ImageTk.PhotoImage(im)
        for color in ("#202329", "#f5f6fa"):
            tk.Label(pop, image=pop.photo, bg=color, padx=15, pady=15).pack(side="left")

    def discard(self):
        return not (self.editor.dirty or self.editor.points) or msg.askyesno(
            "Unsaved cursor", "Discard the unsaved changes in Create?"
        )

    def open(self, path=None):
        path = path or fd.askopenfilename(
            filetypes=[
                (
                    "Images and Point Drop",
                    "*.png *.jpg *.jpeg *.bmp *.gif *.webp *.ico *.tif *.tiff *.pdrop *.pdropset *.pdropanime",
                ),
                ("All files", "*.*"),
            ]
        )
        if not path:
            return
        path = Path(path)
        if path.suffix.lower() in portable.PACKAGE_SUFFIXES:
            if path.suffix.lower() == ".pdropanime":
                if self.project.data["frames"] and not msg.askyesno(
                    "Replace animation",
                    "Replace the current animation? Export it first to keep a copy.",
                ):
                    return
                n = portable.import_animation(self.project, self.lib, path)
                self.show("Reactive")
                self.status.set(
                    f"Imported {n} frames. Check Windows roles before starting."
                )
            else:
                n = self.lib.import_pack(path)
                self.show("My cursors")
                self.status.set(f"Imported {n} cursors.")
            self.refresh()
        elif self.discard():
            self.editor.load(core.load_image(path), path.stem)
            self.show("Create")

    def drop(self, event):
        files = self.root.tk.splitlist(event.data)
        if len(files) != 1:
            raise ValueError("Drop one image or package at a time.")
        self.open(files[0])

    def paste(self, event=None):
        if event and isinstance(event.widget, (ttk.Entry, tk.Entry)):
            return
        image = ImageGrab.grabclipboard()
        if isinstance(image, list) and image:
            return self.open(image[0])
        if not isinstance(image, Image.Image):
            raise ValueError("Copy an image first.")
        if image.width * image.height > core.MAX_IMAGE_PIXELS:
            raise ValueError("Image exceeds 20 megapixels.")
        if self.discard():
            self.editor.load(image, "Clipboard image")
            self.show("Create")

    def save(self, copy=False):
        e = self.editor
        if e.points:
            raise ValueError("Apply or clear your outline first.")
        im = e.render()
        windows.cursor_bytes(im, e.spot)
        args = (e.name.get(), im, e.spot, e.image, e.detail.get())
        e.key = (
            self.lib.update(e.key, *args) if e.key and not copy else self.lib.add(*args)
        )
        meta = self.lib.data["items"][e.key]
        e.name.set(meta["name"])
        e.dirty = False
        self.refresh()
        self.tree.selection_set(e.key)
        self.status.set(f"Saved {meta['name']}  ·  revision {meta['revision']}")

    def export_cur(self):
        e = self.editor
        data = windows.cursor_bytes(e.render(), e.spot)
        path = fd.asksaveasfilename(
            defaultextension=".cur", filetypes=[("Windows cursor", "*.cur")]
        )
        if path:
            Path(path).write_bytes(data)
            self.status.set("Windows cursor exported.")

    def library(self, p):
        label(p, "My cursors", "Title.TLabel")
        row(
            p,
            ("Import…", self.open),
            ("Export cursor", lambda: self.export(".pdrop")),
            ("Export collection", lambda: self.export(".pdropset")),
        )
        bottom = ttk.Frame(p)
        bottom.pack(side="bottom", fill="x")
        row(
            bottom,
            ("Edit", self.edit),
            ("Rename", self.rename),
            ("Duplicate", self.duplicate),
            ("Favorite", self.favorite),
            ("Delete", self.delete),
        )
        self.tree = ttk.Treeview(
            p, columns=("size", "revision", "point"), selectmode="browse"
        )
        for key, title, width in [
            ("#0", "Name", 255),
            ("size", "Size", 85),
            ("revision", "Revision", 90),
            ("point", "Click point", 95),
        ]:
            self.tree.heading(key, text=title)
            self.tree.column(key, width=width)
        scroll = ttk.Scrollbar(p, command=self.tree.yview)
        scroll.pack(side="right", fill="y")
        self.tree.config(yscrollcommand=scroll.set)
        self.tree.pack(fill="both", expand=True)
        self.tree.bind("<Double-1>", lambda _: self.edit())

    def selected(self):
        if not self.tree.selection():
            raise ValueError("Select a saved cursor first.")
        return self.tree.selection()[0]

    def edit(self):
        k = self.selected()
        m = self.lib.data["items"][k]
        if self.discard():
            self.editor.load(self.lib.master(k), m["name"], k, m)
            self.show("Create")

    def rename(self):
        k = self.selected()
        m = self.lib.data["items"][k]
        name = simpledialog.askstring("Rename", "Cursor name", initialvalue=m["name"])
        if name:
            m["name"] = self.lib.unique_name(name, k)
            self.lib.save()
            if self.editor.key == k:
                self.editor.name.set(m["name"])
            self.refresh()

    def duplicate(self):
        k = self.selected()
        m = self.lib.data["items"][k]
        self.lib.add(
            m["name"],
            self.lib.image(k),
            m["hotspot"],
            self.lib.master(k),
            m.get("detail", True),
        )
        self.refresh()

    def favorite(self):
        m = self.lib.data["items"][self.selected()]
        m["favorite"] = not m["favorite"]
        self.lib.save()
        self.refresh()

    def delete(self):
        k = self.selected()
        if msg.askyesno(
            "Delete cursor", "Remove this saved cursor and its role assignments?"
        ):
            if self.session.active():
                self.stop()
            self.lib.delete(k)
            if self.editor.key == k:
                self.editor.key = None
            if self.project.data.get("idle") == k:
                self.project.set_idle(None)
            self.refresh()

    def export(self, ext):
        keys = [self.selected()] if ext == ".pdrop" else None
        name = fd.asksaveasfilename(
            defaultextension=ext, filetypes=[("Point Drop", "*" + ext)]
        )
        if not name:
            return
        path = portable.with_suffix(name, ext)
        if (
            path != Path(name)
            and path.exists()
            and not msg.askyesno("Replace", f"Replace {path.name}?")
        ):
            return
        if ext == ".pdropanime":
            portable.export_animation(self.project, self.lib, path)
        else:
            self.lib.export(path, keys)
        self.status.set("Exported " + path.name)

    def refresh(self):
        items = self.lib.data["items"]
        self.keys = [None] + sorted(
            items, key=lambda k: (not items[k]["favorite"], items[k]["name"].casefold())
        )
        names = ["Windows default"] + [
            items[k]["name"] + "   ·   " + str(items[k]["size"]) + " px"
            for k in self.keys[1:]
        ]
        sel = self.tree.selection()
        self.tree.delete(*self.tree.get_children())
        self.photos = {}
        for k in self.keys[1:]:
            m = items[k]
            try:
                self.photos[k] = ImageTk.PhotoImage(
                    core.canvas_image(self.lib.image(k), 36)
                )
            except (OSError, ValueError):
                pass
            self.tree.insert(
                "",
                "end",
                iid=k,
                text=("★  " if m["favorite"] else "") + m["name"],
                image=self.photos.get(k, ""),
                values=(
                    str(m["size"]) + " px",
                    m["revision"],
                    ",".join(map(str, m["hotspot"])),
                ),
            )
        if sel and sel[0] in items:
            self.tree.selection_set(sel[0])
        for role, combo in self.pickers.items():
            combo.config(values=names)
            k = self.lib.data["roles"].get(role)
            combo.current(self.keys.index(k) if k in items else 0)
        self.idle.config(values=["Choose released cursor"] + names[1:])
        k = self.project.data.get("idle")
        self.idle.current(self.keys.index(k) if k in items else 0)
        self.pressed.config(values=["Choose held image"] + names[1:])
        self.pressed.current(0)
        for name, v in self.checks.items():
            v.set(name in self.project.selected_roles())
        self.speed.set(self.project.data["speed"])
        self.frame_list()

    def roles(self, p):
        label(p, "Cursor roles", "Title.TLabel")
        label(
            p,
            "Choose an image for each role. Select Windows default to clear an assignment.",
            "Info.TLabel",
        )
        grid = ttk.Frame(p)
        grid.pack(fill="x", pady=12)
        self.pickers = {}
        for i, name in enumerate(windows.ROLES):
            col = (i // 7) * 2
            ttk.Label(grid, text=name).grid(
                row=i % 7, column=col, sticky="w", padx=(4, 6)
            )
            box = ttk.Combobox(grid, state="readonly", width=14)
            grid.columnconfigure(col + 1, weight=1)
            box.grid(row=i % 7, column=col + 1, padx=(0, 12), pady=6, sticky="ew")
            box.bind(
                "<<ComboboxSelected>>",
                lambda e, n=name: self.lib.assign(n, self.keys[e.widget.current()]),
            )
            self.pickers[name] = box
        button(p, "Apply roles", self.apply, True).pack(anchor="w")
        label(
            p,
            "Close Point Drop freely. Use Restore Windows to turn your cursors off.",
            "Info.TLabel",
        )

    def reactive(self, p):
        label(p, "Reactive cursor", "Title.TLabel")
        label(
            p, "Released   •   Idle cursor and click point, up to 96 px", "Bold.TLabel"
        )
        self.idle = ttk.Combobox(p, state="readonly")
        self.idle.pack(fill="x")
        self.idle.bind(
            "<<ComboboxSelected>>",
            lambda e: self.project.set_idle(self.keys[self.idle.current()]),
        )
        label(p, "Held   •   One image or a sequence of up to 32 frames", "Bold.TLabel")
        bar = ttk.Frame(p)
        bar.pack(fill="x")
        self.pressed = ttk.Combobox(bar, state="readonly", width=20)
        self.pressed.pack(side="left", fill="x", expand=True)
        for t, f in [
            ("Use only this", lambda: self.add(True)),
            ("Append", self.add),
            ("Add GIF…", self.gif),
        ]:
            button(bar, t, f).pack(side="left", padx=(4, 0))
        self.frames = tk.Listbox(
            p,
            height=3,
            font=("Segoe UI", 10),
            exportselection=False,
            bd=0,
            highlightthickness=0,
        )
        self.frames.pack(fill="both", expand=True, pady=4)
        self.frames.bind("<Double-1>", lambda e: self.delay())
        r = row(
            p,
            ("Up", lambda: self.move(-1)),
            ("Down", lambda: self.move(1)),
            ("Delay…", self.delay),
            ("Remove", self.remove),
        )
        self.speed = tk.StringVar()
        ttk.Label(r, text="Speed %").pack(side="left", padx=5)
        speed = ttk.Combobox(
            r,
            state="readonly",
            values=(25, 50, 75, 100, 125, 150, 175, 200),
            width=5,
            textvariable=self.speed,
        )
        speed.pack(side="left")
        speed.bind(
            "<<ComboboxSelected>>", lambda e: self.project.set_speed(self.speed.get())
        )
        label(p, "React on these roles  ·  Select up to four", "Bold.TLabel")
        area = ttk.Frame(p)
        area.pack(fill="x")
        self.checks = {}
        for i, name in enumerate(windows.ROLES):
            v = self.checks[name] = tk.BooleanVar()
            ttk.Checkbutton(area, text=name, variable=v, command=self.set_roles).grid(
                row=i // 4, column=i % 4, sticky="w", pady=1
            )
            area.columnconfigure(i % 4, weight=1)
        bar = row(p)
        button(bar, "Start reactive", lambda: self.apply(True), True).pack(side="left")
        button(bar, "Stop", self.stop).pack(side="left", padx=5)
        button(bar, "Import…", self.open).pack(side="right")
        button(bar, "Export animation", lambda: self.export(".pdropanime")).pack(
            side="right", padx=5
        )

    def set_roles(self):
        try:
            self.project.set_roles([n for n, v in self.checks.items() if v.get()])
        finally:
            for n, v in self.checks.items():
                v.set(n in self.project.selected_roles())

    def frame_list(self, idx=0):
        self.frames.delete(0, "end")
        for i, f in enumerate(self.project.data["frames"]):
            self.frames.insert(
                "end", f"  {i + 1}     {f['name']}    ·    {f['delay']} ms"
            )
        if self.frames.size():
            idx = min(idx, self.frames.size() - 1)
            self.frames.selection_set(idx)
            self.frames.see(idx)

    def index(self):
        if not self.frames.curselection():
            raise ValueError("Choose a frame first.")
        return self.frames.curselection()[0]

    def move(self, delta):
        self.frame_list(self.project.move(self.index(), delta))

    def remove(self):
        i = self.index()
        self.project.remove(i)
        self.frame_list(i)

    def delay(self):
        i = self.index()
        f = self.project.data["frames"][i]
        n = simpledialog.askinteger(
            "Frame delay",
            "Milliseconds",
            initialvalue=f["delay"],
            minvalue=25,
            maxvalue=2000,
        )
        if n:
            self.project._replace_frames(
                [
                    dict(x, delay=n) if j == i else x
                    for j, x in enumerate(self.project.data["frames"])
                ]
            )
            self.frame_list(i)

    def gif(self):
        path = fd.askopenfilename(filetypes=[("GIF animation", "*.gif")])
        if path:
            self.project.add_gif(path)
            self.frame_list()

    def add(self, replace=False):
        k = self.keys[self.pressed.current()]
        if not k:
            raise ValueError("Select the held image first.")
        if (
            replace
            and self.frames.size() > 1
            and not msg.askyesno(
                "Replace sequence", "Replace all frames with this image?"
            )
        ):
            return
        fn = self.project.set_pressed if replace else self.project.add_image
        fn(self.lib.master(k), self.lib.data["items"][k]["name"])
        self.frame_list(len(self.project.data["frames"]) - 1)

    def settings(self, p):
        label(p, "Settings", "Title.TLabel")
        label(p, "Appearance", "Bold.TLabel")
        button(p, "Switch light / dark", self.toggle).pack(anchor="w")
        label(p, "Library", "Bold.TLabel")
        label(
            p, "Your images stay on this computer. Use My cursors to export a backup."
        )
        button(p, "Open library folder", lambda: os.startfile(self.lib.path)).pack(
            anchor="w"
        )
        label(p, "Help", "Bold.TLabel")
        button(
            p,
            "Read offline guide",
            lambda: os.startfile(
                (
                    Path(sys.executable).parent
                    if getattr(sys, "frozen", False)
                    else Path(__file__).resolve().parents[1] / "docs"
                )
                / "Guide.txt"
            ),
        ).pack(anchor="w")
        label(
            p,
            "Point Drop  " + __version__ + "   ·   Windows 11 x64   ·   MIT license",
            "Info.TLabel",
        )

    def apply(self, animated=False):
        if not animated and not any(
            self.lib.data["roles"].get(n) for n in windows.ROLES
        ):
            self.stop()
            return
        self.session.start(self.lib, self.project if animated else None)
        self.active.set("Reactive active" if animated else "Roles active")
        self.status.set("Active even after closing Point Drop. Use Restore Windows to turn off.")

    def stop(self):
        self.session.stop()
        self.active.set("Windows scheme")
        self.status.set("Saved Windows pointer scheme restored.")

    def poll(self):
        try:
            mode = self.session.active()
            label = {"reactive": "Reactive active", "static": "Roles active"}.get(mode, "Windows scheme")
            if self.active.get() != label:
                self.active.set(label)
        except OSError:
            self.active.set("Cursor status unavailable")
        self.root.after(750, self.poll)

    def close(self):
        if not self.discard():
            return
        self.session.detach()
        self.editor.history.close()
        self.root.destroy()
