import os
import threading
import traceback
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime

from tkcalendar import DateEntry


from gui import theme
from gui.theme import (
    apply_dark_styles, bind_hover,
    spinner, dots_animation, pulse_ttk,
    BG, BG_ALT, BG_HOVER, BORDER,
    TEXT, TEXT_DIM, ACCENT, HEADER_BG,
    SUCCESS, DANGER,
)
from services.config_service import load_camera_config
from services.request_builder import build_request
from services.collection_engine import run_collection
from services.settings_service import load_settings
from services.scheduler.job_store import add_job


def _bay_with_space(name):
    """Normalize 'Bay1' -> 'Bay 1' (handles either form)."""
    if name.startswith("Bay ") or not name.startswith("Bay"):
        return name
    rest = name[3:]
    if rest.isdigit():
        return f"Bay {rest}"
    return name


def _bay_without_space(name):
    """Normalize 'Bay 1' -> 'Bay1'."""
    return name.replace(" ", "")


class MainWindow:

    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Loni Data Collection Tool")
        self.root.geometry("900x620")
        self.root.configure(bg=BG)
        apply_dark_styles(self.root)
        self.show_home_page()

    # -------- Shared header bar --------

    def _header(self, title, show_back=True):
        """Render a colored header bar at the top of every screen."""
        bar = tk.Frame(self.root, bg=HEADER_BG, height=60)
        bar.pack(fill="x", side="top")
        bar.pack_propagate(False)

        tk.Label(
            bar, text="Location📍 LONI, UP",
            font=("Segoe UI", 14, "bold"),
            bg=HEADER_BG, fg=ACCENT
        ).pack(side="left", padx=20)

        tk.Label(
            bar, text=title,
            font=("Segoe UI", 13),
            bg=HEADER_BG, fg=TEXT
        ).pack(side="left", padx=10)

        if show_back:
            back_btn = tk.Label(
                bar, text="←  Back",
                font=("Segoe UI", 11),
                bg=HEADER_BG, fg=TEXT_DIM,
                cursor="hand2", padx=20
            )
            back_btn.pack(side="right")
            back_btn.bind("<Button-1>",
                          lambda _e: self.show_home_page())
            bind_hover(back_btn, ACCENT, TEXT_DIM, attr="fg")

    # -------- HOME --------

    def show_home_page(self):
        # Stop any running animations / inline preview from prior screens
        if hasattr(self, "_stop_animations"):
            self._stop_animations()
        if hasattr(self, "_inline_stop_preview"):
            self._inline_stop_preview()
        self._clear()
        self._header("Home", show_back=False)

        # Hero block
        hero = tk.Frame(self.root, bg=BG)
        hero.pack(pady=(30, 10))
        tk.Label(
            hero, text="Data Collection Tool",
            font=("Segoe UI", 24, "bold"),
            bg=BG, fg=TEXT
        ).pack()
        tk.Label(
            hero, text="Capture, filter, and analyze recorded footage",
            font=("Segoe UI", 11),
            bg=BG, fg=TEXT_DIM
        ).pack(pady=(4, 0))

        # 2x2 card grid
        grid = tk.Frame(self.root, bg=BG)
        grid.pack(pady=20)

        cards = [
            ("📷  Collect Images",
             "Extract frames from recordings",
             ACCENT,
             lambda: self.open_image_collection("image")),
            ("🎬  Collect Videos",
             "Save video chunks from recordings",
             "#a78bfa",  # soft purple
             lambda: self.open_image_collection("video")),
            ("⚙  Settings",
             "Cameras, ROI, paths, schedule",
             "#ffcc66",  # amber
             self.open_settings_screen),
        ]
        

        for i, (title, subtitle, color, cmd) in enumerate(cards):
            r, c = divmod(i, 2)
            self._make_card(grid, title, subtitle, color, cmd) \
                .grid(row=r, column=c, padx=12, pady=12)

    def _make_card(self, parent, title, subtitle, accent_color, command):
        """Build one clickable colored card."""
        card = tk.Frame(
            parent, bg=BG_ALT, highlightthickness=1,
            highlightbackground=BORDER, highlightcolor=BORDER,
            width=320, height=140, cursor="hand2"
        )
        card.pack_propagate(False)

        # Color stripe down the left side
        stripe = tk.Frame(card, bg=accent_color, width=4)
        stripe.pack(side="left", fill="y")

        inner = tk.Frame(card, bg=BG_ALT)
        inner.pack(side="left", fill="both", expand=True, padx=18, pady=18)

        title_lbl = tk.Label(
            inner, text=title,
            font=("Segoe UI", 14, "bold"),
            bg=BG_ALT, fg=TEXT, anchor="w"
        )
        title_lbl.pack(anchor="w")

        sub_lbl = tk.Label(
            inner, text=subtitle,
            font=("Segoe UI", 10),
            bg=BG_ALT, fg=TEXT_DIM, anchor="w"
        )
        sub_lbl.pack(anchor="w", pady=(4, 0))

        # Click on any descendant fires the command
        for w in (card, stripe, inner, title_lbl, sub_lbl):
            w.bind("<Button-1>", lambda _e: command())

        # Hover effect on all of them
        def on_enter(_e):
            card.configure(bg=BG_HOVER, highlightbackground=accent_color)
            inner.configure(bg=BG_HOVER)
            title_lbl.configure(bg=BG_HOVER, fg=accent_color)
            sub_lbl.configure(bg=BG_HOVER)

        def on_leave(_e):
            card.configure(bg=BG_ALT, highlightbackground=BORDER)
            inner.configure(bg=BG_ALT)
            title_lbl.configure(bg=BG_ALT, fg=TEXT)
            sub_lbl.configure(bg=BG_ALT)

        for w in (card, stripe, inner, title_lbl, sub_lbl):
            w.bind("<Enter>", on_enter, add="+")
            w.bind("<Leave>", on_leave, add="+")

        return card

    def _clear(self):
        for widget in self.root.winfo_children():
            widget.destroy()

    def open_settings_screen(self):
        """Render Settings inside the main window (no popup)."""
        # Stop any leftover animations / inline preview from prior screens
        if hasattr(self, "_stop_animations"):
            self._stop_animations()
        if hasattr(self, "_inline_stop_preview"):
            self._inline_stop_preview()
        from gui.settings import render_settings_screen
        render_settings_screen(self)

    # Old alias - some code may still call open_settings()
    def open_settings(self):
        self.open_settings_screen()

    # -------- FULL ROI SCREEN (in main window, no popup) --------

    def open_roi_screen(self):
        """
        Standalone Configure ROI screen rendered inside the main window.
        User picks Bay + Camera, hits Open, live preview + interactive
        ROI box appear in the same window.
        """
        # Stop any leftover animations / inline preview
        if hasattr(self, "_stop_animations"):
            self._stop_animations()
        if hasattr(self, "_inline_stop_preview"):
            self._inline_stop_preview()

        self._clear()
        self._header("Configure ROI")

        cfg = load_camera_config()
        bays = [s for s in cfg.sections() if s != "recording"]
        if not bays:
            tk.Label(
                self.root,
                text="No bays configured in cameras.ini.",
                font=("Segoe UI", 12), bg=BG, fg=DANGER
            ).pack(pady=40)
            ttk.Button(
                self.root, text="Back to Home", width=20,
                command=self.show_home_page
            ).pack(pady=10)
            return

        # Top selector bar (Bay + Camera dropdowns + Open button)
        selector = tk.Frame(self.root, bg=BG)
        selector.pack(pady=15)

        tk.Label(
            selector, text="Bay:", bg=BG, fg=TEXT,
            font=("Segoe UI", 11)
        ).pack(side="left", padx=(20, 6))

        sel_bay = tk.StringVar(value=bays[0])
        ttk.OptionMenu(
            selector, sel_bay, bays[0], *bays
        ).pack(side="left", padx=4)

        tk.Label(
            selector, text="  Camera:", bg=BG, fg=TEXT,
            font=("Segoe UI", 11)
        ).pack(side="left", padx=(15, 6))

        sel_cam = tk.StringVar(value="truck")
        ttk.OptionMenu(
            selector, sel_cam, "truck", "truck", "conveyor"
        ).pack(side="left", padx=4)

        ttk.Button(
            selector, text="Open Live Preview", width=20,
            style="Accent.TButton",
            command=lambda: self._roi_screen_open(
                sel_bay.get(), sel_cam.get(), cfg
            )
        ).pack(side="left", padx=15)

        # Body container where preview goes once user clicks Open
        self._roi_screen_body = tk.Frame(self.root, bg=BG)
        self._roi_screen_body.pack(fill="both", expand=True)

        tk.Label(
            self._roi_screen_body,
            text="Pick a bay and camera, then click Open Live Preview.",
            font=("Segoe UI", 11), bg=BG, fg=TEXT_DIM
        ).pack(pady=80)

    def _roi_screen_open(self, bay_raw, camera, cfg):
        """User picked bay/cam. Verify reachable, then render preview."""
        # Look up the URL
        if not cfg.has_section(bay_raw):
            messagebox.showerror(
                "ROI", f"Bay '{bay_raw}' missing from cameras.ini."
            )
            return
        rtsp_url = cfg.get(bay_raw, camera, fallback="").strip()
        if not rtsp_url:
            messagebox.showerror(
                "ROI",
                f"No RTSP URL for {bay_raw} / {camera} in cameras.ini."
            )
            return

        # Normalize bay name to match recordings folder convention
        bay_name = _bay_with_space(bay_raw)

        # Verify reachable
        for w in self._roi_screen_body.winfo_children():
            w.destroy()
        verifying = tk.Label(
            self._roi_screen_body,
            text=f"Verifying {bay_name} / {camera}…",
            font=("Segoe UI", 12, "bold"), bg=BG, fg=ACCENT
        )
        verifying.pack(pady=40)
        self.root.update_idletasks()

        def _check_then_render():
            from services.camera_probe import probe_rtsp
            ok = probe_rtsp(rtsp_url, timeout_sec=3.0)
            self.root.after(
                0, lambda: self._roi_screen_after_check(
                    ok, bay_name, camera, rtsp_url
                )
            )

        threading.Thread(target=_check_then_render, daemon=True).start()

    def _roi_screen_after_check(self, ok, bay_name, camera, rtsp_url):
        for w in self._roi_screen_body.winfo_children():
            w.destroy()

        if not ok:
            tk.Label(
                self._roi_screen_body,
                text=f"✗  Camera {bay_name} / {camera} is not reachable.",
                font=("Segoe UI", 13, "bold"), bg=BG, fg=DANGER
            ).pack(pady=40)
            tk.Label(
                self._roi_screen_body,
                text="Check the camera power, IP, and credentials.",
                font=("Segoe UI", 10), bg=BG, fg=TEXT_DIM
            ).pack()
            return

        # Set up the inline preview INSIDE the roi screen body
        # (not _bay_container — that's the bay screen's container).
        self._bay_container = self._roi_screen_body
        self._render_inline_preview(bay_name, camera, rtsp_url)

    # -------- ROI picker chooser --------

    def open_roi_picker_chooser(self):
        try:
            cfg = load_camera_config()
        except Exception as exc:
            messagebox.showerror("ROI", f"Could not read config: {exc}")
            return

        bays = [s for s in cfg.sections() if s != "recording"]
        if not bays:
            messagebox.showerror("ROI", "No bays configured in cameras.ini.")
            return

        chooser = tk.Toplevel(self.root)
        chooser.title("Configure ROI")

        ttk.Label(
            chooser, text="Select bay/camera", font=("Arial", 12, "bold")
        ).pack(pady=10)

        sel_bay = tk.StringVar(value=bays[0])
        sel_cam = tk.StringVar(value="truck")

        ttk.Label(chooser, text="Bay").pack()
        ttk.OptionMenu(chooser, sel_bay, *bays).pack()
        ttk.Label(chooser, text="Camera").pack()
        ttk.OptionMenu(chooser, sel_cam, "truck", "conveyor").pack()

        def launch():
            bay_raw = sel_bay.get()
            cam = sel_cam.get()
            bay = _bay_with_space(bay_raw)

            # Try both naming conventions to find recordings
            candidates = [
                os.path.join("recordings", bay, cam),
                os.path.join("recordings", bay_raw, cam),
            ]
            folder = next((c for c in candidates if os.path.isdir(c)), None)

            if folder is None:
                messagebox.showerror(
                    "ROI",
                    f"No recordings folder for {bay}/{cam} yet."
                )
                return

            videos = sorted(
                f for f in os.listdir(folder) if f.endswith(".mp4")
            )
            if not videos:
                messagebox.showerror(
                    "ROI", f"No recordings in {folder} yet."
                )
                return

            from services.roi_service import sample_frame_from_video
            sample_path = os.path.join(
                "outputs", "_roi_samples",
                f"{_bay_without_space(bay)}_{cam}.jpg"
            )
            os.makedirs(os.path.dirname(sample_path), exist_ok=True)

            if not sample_frame_from_video(
                os.path.join(folder, videos[0]), sample_path
            ):
                messagebox.showerror(
                    "ROI",
                    f"Could not read a frame from {videos[0]}."
                )
                return

            chooser.destroy()
            from gui.roi_window import RoiWindow
            RoiWindow(self.root, bay, cam, sample_path)

        ttk.Button(chooser, text="Open Picker", command=launch).pack(pady=10)
        ttk.Button(chooser, text="Cancel", command=chooser.destroy).pack(pady=5)

    # -------- BAYS --------

    def open_image_collection(self, collection_type):
        self.collection_type = collection_type
        self._clear()
        self._header(f"Select Bays  ·  {collection_type.title()} mode")

        # Stop any inline preview from a prior visit
        self._inline_stop_preview()

        # Outer container holds the bay grid AND (when previewing) the
        # inline preview pane. We swap which one is visible by packing
        # / forgetting them.
        self._bay_container = tk.Frame(self.root, bg=BG)
        self._bay_container.pack(pady=15, fill="both", expand=True)

        # Initial render of the grid
        self.bay_vars = []
        self._status_dots = {}
        self._bay_urls = {}
        self._build_bay_grid()

        # Bottom button row stays on root (not inside the container)
        btn_row = tk.Frame(self.root, bg=BG)
        btn_row.pack(pady=20)
        self._bay_next_btn = ttk.Button(
            btn_row, text="Next →", width=18,
            style="Accent.TButton",
            command=self.open_camera_selection
        )
        self._bay_next_btn.pack(side="left", padx=8)
        self._bay_back_btn = ttk.Button(
            btn_row, text="Back", width=14,
            command=self.show_home_page
        )
        self._bay_back_btn.pack(side="left", padx=8)

        # Probe statuses in the background
        threading.Thread(
            target=self._probe_all_bays, daemon=True
        ).start()

    def _build_bay_grid(self):
        """Build (or rebuild) the bay grid inside self._bay_container."""
        cfg = load_camera_config()

        self._bay_grid_frame = tk.Frame(self._bay_container, bg=BG)
        self._bay_grid_frame.pack(fill="both", expand=True)

        # Top row: title + select-all toggle
        top_row = tk.Frame(self._bay_grid_frame, bg=BG)
        top_row.pack(fill="x", padx=40, pady=(0, 10))
        tk.Label(
            top_row, text="Which bays do you want to collect from?",
            font=("Segoe UI", 13, "bold"), bg=BG, fg=TEXT
        ).pack(side="left")

        self._all_selected = tk.BooleanVar(value=False)

        def toggle_all():
            new_val = not self._all_selected.get()
            for v in self.bay_vars:
                v.set(new_val)
            self._all_selected.set(new_val)
            sel_btn.configure(text="Clear All" if new_val else "Select All")

        sel_btn = ttk.Button(
            top_row, text="Select All", width=12, command=toggle_all
        )
        sel_btn.pack(side="right")

        grid = tk.Frame(self._bay_grid_frame, bg=BG)
        grid.pack(pady=5)

        # Preserve selections across rebuilds
        existing_selected = [v.get() for v in self.bay_vars] \
            if self.bay_vars else [False] * 8

        self.bay_vars = []
        self._status_dots = {}

        for i in range(1, 9):
            bay_name = f"Bay {i}"
            ini_section = f"Bay{i}"
            truck_url = ""
            conveyor_url = ""
            if cfg.has_section(ini_section):
                truck_url = cfg.get(ini_section, "truck",
                                    fallback="").strip()
                conveyor_url = cfg.get(ini_section, "conveyor",
                                       fallback="").strip()
            self._bay_urls[bay_name] = {
                "truck": truck_url, "conveyor": conveyor_url
            }

            row = tk.Frame(grid, bg=BG)
            r, c = divmod(i - 1, 2)
            row.grid(row=r, column=c, sticky="w", padx=20, pady=4)

            dot = tk.Label(
                row, text="●", font=("Segoe UI", 14),
                bg=BG, fg=TEXT_DIM
            )
            dot.pack(side="left", padx=(0, 6))
            self._status_dots[bay_name] = dot

            var = tk.BooleanVar(value=existing_selected[i - 1])
            tk.Checkbutton(
                row, text=bay_name, variable=var,
                font=("Segoe UI", 12),
                bg=BG, fg=TEXT, activebackground=BG,
                activeforeground=ACCENT, selectcolor=BG_ALT,
                highlightthickness=0, bd=0, width=8, anchor="w"
            ).pack(side="left")
            self.bay_vars.append(var)

            ttk.Button(
                row, text="📺 Preview", width=11,
                command=lambda b=bay_name: self._open_preview(b)
            ).pack(side="left", padx=8)

    def _probe_all_bays(self):
        """Background-probe each bay and update its status dot."""
        from services.camera_probe import bay_status
        for bay, urls in self._bay_urls.items():
            status = bay_status(
                urls["truck"], urls["conveyor"], timeout_sec=3.0
            )
            color = {
                "ok": SUCCESS,
                "down": DANGER,
                "unknown": TEXT_DIM,
            }.get(status, TEXT_DIM)
            self.root.after(
                0, lambda b=bay, c=color: self._update_dot(b, c)
            )

    def _update_dot(self, bay_name, color):
        dot = self._status_dots.get(bay_name)
        if dot is None:
            return
        try:
            dot.configure(fg=color)
        except tk.TclError:
            pass

    def _open_preview(self, bay_name):
        """
        Open the preview INLINE - swaps the bay grid out for a preview
        pane in the same window. Asks which camera first if both are
        configured.
        """
        urls = self._bay_urls.get(bay_name, {})
        truck_url = urls.get("truck", "")
        conveyor_url = urls.get("conveyor", "")

        if not truck_url and not conveyor_url:
            messagebox.showerror(
                "Preview",
                f"No RTSP URL configured for {bay_name} in cameras.ini."
            )
            return

        # Hide the grid + bottom buttons
        self._bay_grid_frame.pack_forget()
        self._bay_next_btn.master.pack_forget()

        # Single-camera shortcut
        if truck_url and not conveyor_url:
            self._render_inline_preview(bay_name, "truck", truck_url)
            return
        if conveyor_url and not truck_url:
            self._render_inline_preview(bay_name, "conveyor", conveyor_url)
            return

        # Both configured - render an inline chooser
        self._render_inline_chooser(bay_name, truck_url, conveyor_url)

    def _render_inline_chooser(self, bay_name, truck_url, conveyor_url):
        """Inline 'Which camera?' picker inside the bay container."""
        self._inline_preview_frame = tk.Frame(self._bay_container, bg=BG)
        self._inline_preview_frame.pack(fill="both", expand=True,
                                        pady=20)

        tk.Label(
            self._inline_preview_frame,
            text=f"Preview — {bay_name}",
            font=("Segoe UI", 14, "bold"),
            bg=BG, fg=ACCENT
        ).pack(pady=(10, 5))

        tk.Label(
            self._inline_preview_frame,
            text="Which camera?",
            font=("Segoe UI", 12),
            bg=BG, fg=TEXT_DIM
        ).pack(pady=(5, 25))

        btn_row = tk.Frame(self._inline_preview_frame, bg=BG)
        btn_row.pack()

        def pick(camera, url):
            # Tear down chooser, render preview
            self._inline_preview_frame.destroy()
            self._inline_preview_frame = None
            self._render_inline_preview(bay_name, camera, url)

        ttk.Button(
            btn_row, text="🚚  Truck", width=16,
            style="Accent.TButton",
            command=lambda: pick("truck", truck_url)
        ).pack(side="left", padx=10)

        ttk.Button(
            btn_row, text="🛢  Conveyor", width=16,
            style="Accent.TButton",
            command=lambda: pick("conveyor", conveyor_url)
        ).pack(side="left", padx=10)

        ttk.Button(
            self._inline_preview_frame, text="Cancel", width=12,
            command=self._close_inline_preview
        ).pack(pady=30)

    def _render_inline_preview(self, bay_name, camera, rtsp_url):
        """
        Render the live RTSP stream inline on a Canvas (so we can draw
        an ROI box on top of the moving video).
        """
        import cv2
        from PIL import Image, ImageTk
        from services.roi_service import get_roi

        self._inline_preview_frame = tk.Frame(self._bay_container, bg=BG)
        self._inline_preview_frame.pack(fill="both", expand=True, pady=8)

        # Header
        tk.Label(
            self._inline_preview_frame,
            text=f"●  Live — {bay_name} / {camera}",
            font=("Segoe UI", 13, "bold"),
            bg=BG, fg=ACCENT
        ).pack(pady=(5, 3))

        self._inline_status = tk.Label(
            self._inline_preview_frame,
            text="Connecting...",
            font=("Segoe UI", 10),
            bg=BG, fg=TEXT_DIM
        )
        self._inline_status.pack(pady=(0, 6))

        # The live video Canvas - sized for typical RTSP frame
        CANVAS_W, CANVAS_H = 720, 405
        self._inline_canvas = tk.Canvas(
            self._inline_preview_frame,
            width=CANVAS_W, height=CANVAS_H,
            bg=BG_ALT, highlightthickness=0, cursor="cross"
        )
        self._inline_canvas.pack(padx=20, pady=4)
        # Canvas item id for the video image (replaced each frame)
        self._inline_canvas_img_id = None
        self._inline_canvas_size = (CANVAS_W, CANVAS_H)

        # Bay/camera/ROI state for save
        self._roi_bay = bay_name
        self._roi_camera = camera

        # Existing ROI (in ORIGINAL pixel coords) - draw it
        # immediately as a starting suggestion
        self._roi_original_box = get_roi(bay_name, camera)
        self._roi_canvas_box = None  # canvas-space rectangle id
        self._roi_drag_start = None
        self._video_disp_size = None  # set as frames arrive
        self._video_orig_size = None

        # Bind ROI interactions (draw new / move / resize)
        self._inline_canvas.bind("<ButtonPress-1>",
                                 self._on_roi_press)
        self._inline_canvas.bind("<B1-Motion>", self._on_roi_drag)
        self._inline_canvas.bind("<ButtonRelease-1>",
                                 self._on_roi_release)
        # Drag state
        self._roi_action = None  # "draw" | "move" | "resize"
        self._roi_handle_idx = None
        self._roi_handle_ids = []  # canvas item ids for 8 handles
        self._roi_press_xy = None
        self._roi_start_coords = None  # box coords at drag start

        # Button row
        btn_row = tk.Frame(self._inline_preview_frame, bg=BG)
        btn_row.pack(pady=10)

        ttk.Button(
            btn_row, text="💾 Save ROI", width=14,
            style="Accent.TButton",
            command=self._save_roi_from_canvas
        ).pack(side="left", padx=6)

        ttk.Button(
            btn_row, text="✕ Clear ROI", width=14,
            command=self._clear_roi_from_canvas
        ).pack(side="left", padx=6)

        ttk.Button(
            btn_row, text="Close Preview", width=16,
            command=self._close_inline_preview
        ).pack(side="left", padx=6)

        tk.Label(
            self._inline_preview_frame,
            text="Tip: drag a box on the video to set a region of interest.",
            font=("Segoe UI", 9), bg=BG, fg=TEXT_DIM
        ).pack(pady=(0, 5))

        # Live-stream state
        self._inline_running = True
        self._inline_cap = None
        self._inline_tk_img = None
        self._inline_after_id = None

        # Worker: open the stream
        def _open():
            try:
                cap = cv2.VideoCapture(rtsp_url, cv2.CAP_FFMPEG)
                if not cap.isOpened():
                    self.root.after(0, lambda: self._inline_status.configure(
                        text="Could not connect to stream.",
                        fg=DANGER))
                    return
                self._inline_cap = cap
                self.root.after(0, lambda: self._inline_status.configure(
                    text="Connected", fg=ACCENT))
                self.root.after(0, self._inline_render_tick)
            except Exception as exc:
                self.root.after(0, lambda: self._inline_status.configure(
                    text=f"Error: {exc}", fg=DANGER))

        threading.Thread(target=_open, daemon=True).start()

    def _inline_render_tick(self):
        if not self._inline_running or self._inline_cap is None:
            return
        try:
            ret, frame = self._inline_cap.read()
        except Exception:
            ret = False

        if not ret:
            try:
                self._inline_status.configure(
                    text="Stream dropped — retrying…",
                    fg="#ffcc66"
                )
            except tk.TclError:
                return
            self._inline_after_id = self.root.after(
                500, self._inline_render_tick
            )
            return

        import cv2
        from PIL import Image, ImageTk

        canvas_w, canvas_h = self._inline_canvas_size
        orig_h, orig_w = frame.shape[:2]
        scale = min(canvas_w / orig_w, canvas_h / orig_h, 1.0)
        disp_w, disp_h = int(orig_w * scale), int(orig_h * scale)

        # Remember sizes so the ROI math knows how to scale
        self._video_disp_size = (disp_w, disp_h)
        self._video_orig_size = (orig_w, orig_h)
        self._video_scale = scale

        resized = cv2.resize(frame, (disp_w, disp_h))
        rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
        try:
            pil_img = Image.fromarray(rgb)
            self._inline_tk_img = ImageTk.PhotoImage(pil_img)

            # Center the image in the canvas
            x_offset = (canvas_w - disp_w) // 2
            y_offset = (canvas_h - disp_h) // 2
            self._video_offset = (x_offset, y_offset)

            if self._inline_canvas_img_id is None:
                self._inline_canvas_img_id = (
                    self._inline_canvas.create_image(
                        x_offset, y_offset, anchor="nw",
                        image=self._inline_tk_img
                    )
                )
            else:
                self._inline_canvas.itemconfigure(
                    self._inline_canvas_img_id,
                    image=self._inline_tk_img
                )

            # If an ROI is saved but we haven't drawn it yet, draw it now
            # in canvas-space (scaled from original pixel coords).
            if (self._roi_canvas_box is None
                    and self._roi_original_box is not None):
                self._draw_existing_roi_on_canvas()

            # Keep ROI rectangle (and handles) on top of the new frame
            if self._roi_canvas_box is not None:
                try:
                    self._inline_canvas.tag_raise(self._roi_canvas_box)
                    for h in self._roi_handle_ids:
                        self._inline_canvas.tag_raise(h)
                except tk.TclError:
                    pass
        except (tk.TclError, RuntimeError):
            return

        self._inline_after_id = self.root.after(
            66, self._inline_render_tick
        )

    def _draw_existing_roi_on_canvas(self):
        """Draw a previously-saved ROI on the live canvas."""
        if self._video_disp_size is None or self._video_offset is None:
            return
        x1o, y1o, x2o, y2o = self._roi_original_box
        s = self._video_scale
        ox, oy = self._video_offset
        x1 = ox + x1o * s
        y1 = oy + y1o * s
        x2 = ox + x2o * s
        y2 = oy + y2o * s
        self._roi_canvas_box = self._inline_canvas.create_rectangle(
            x1, y1, x2, y2, outline=ACCENT, width=2, tags="roi"
        )
        self._redraw_handles()

    # Indices for the 8 handles:
    #   0  1  2
    #   3     4
    #   5  6  7
    _HANDLE_SIZE = 8  # pixels

    def _handle_centers(self, x1, y1, x2, y2):
        """Return list of 8 (cx, cy) handle centers given a box."""
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        return [
            (x1, y1), (mx, y1), (x2, y1),
            (x1, my),           (x2, my),
            (x1, y2), (mx, y2), (x2, y2),
        ]

    def _redraw_handles(self):
        """Recreate the 8 handle squares around the current ROI box."""
        for h in self._roi_handle_ids:
            try: self._inline_canvas.delete(h)
            except tk.TclError: pass
        self._roi_handle_ids = []

        if self._roi_canvas_box is None:
            return
        x1, y1, x2, y2 = self._inline_canvas.coords(self._roi_canvas_box)
        s = self._HANDLE_SIZE
        for cx, cy in self._handle_centers(x1, y1, x2, y2):
            hid = self._inline_canvas.create_rectangle(
                cx - s // 2, cy - s // 2,
                cx + s // 2, cy + s // 2,
                outline=ACCENT, fill=BG_ALT, width=1, tags="roi_handle"
            )
            self._roi_handle_ids.append(hid)

    def _hit_test(self, x, y):
        """
        Decide what the press at (x,y) means:
          ("resize", handle_idx)  - on one of the 8 handles
          ("move", None)          - inside the existing box
          ("draw", None)          - outside any box / no box
        """
        if self._roi_canvas_box is None:
            return ("draw", None)
        x1, y1, x2, y2 = self._inline_canvas.coords(self._roi_canvas_box)
        # Check handles first (give them generous touch area)
        s = self._HANDLE_SIZE
        for i, (cx, cy) in enumerate(
                self._handle_centers(x1, y1, x2, y2)):
            if abs(x - cx) <= s and abs(y - cy) <= s:
                return ("resize", i)
        # Inside the box?
        if (min(x1, x2) <= x <= max(x1, x2)
                and min(y1, y2) <= y <= max(y1, y2)):
            return ("move", None)
        return ("draw", None)

    def _on_roi_press(self, evt):
        action, handle_idx = self._hit_test(evt.x, evt.y)
        self._roi_action = action
        self._roi_handle_idx = handle_idx
        self._roi_press_xy = (evt.x, evt.y)

        if action == "draw":
            # Start fresh box
            if self._roi_canvas_box is not None:
                try:
                    self._inline_canvas.delete(self._roi_canvas_box)
                except tk.TclError: pass
            self._roi_canvas_box = self._inline_canvas.create_rectangle(
                evt.x, evt.y, evt.x, evt.y,
                outline=ACCENT, width=2, tags="roi"
            )
            self._roi_start_coords = (evt.x, evt.y, evt.x, evt.y)
        else:
            # Remember the box's coords at the start of move/resize
            self._roi_start_coords = self._inline_canvas.coords(
                self._roi_canvas_box
            )

        self._redraw_handles()

    def _on_roi_drag(self, evt):
        if self._roi_action is None or self._roi_canvas_box is None:
            return
        px, py = self._roi_press_xy
        dx, dy = evt.x - px, evt.y - py
        sx1, sy1, sx2, sy2 = self._roi_start_coords

        if self._roi_action == "draw":
            self._inline_canvas.coords(
                self._roi_canvas_box, sx1, sy1, evt.x, evt.y
            )
        elif self._roi_action == "move":
            self._inline_canvas.coords(
                self._roi_canvas_box,
                sx1 + dx, sy1 + dy, sx2 + dx, sy2 + dy
            )
        elif self._roi_action == "resize":
            i = self._roi_handle_idx
            nx1, ny1, nx2, ny2 = sx1, sy1, sx2, sy2
            # 0..7 correspond to TL, T, TR, L, R, BL, B, BR
            if i in (0, 3, 5):   # left edge moves
                nx1 = sx1 + dx
            if i in (2, 4, 7):   # right edge moves
                nx2 = sx2 + dx
            if i in (0, 1, 2):   # top edge moves
                ny1 = sy1 + dy
            if i in (5, 6, 7):   # bottom edge moves
                ny2 = sy2 + dy
            self._inline_canvas.coords(
                self._roi_canvas_box, nx1, ny1, nx2, ny2
            )

        self._redraw_handles()

    def _on_roi_release(self, _evt):
        # Normalize so x1<x2, y1<y2 (so resizing through a side flips
        # cleanly without flipped coords).
        if self._roi_canvas_box is not None:
            x1, y1, x2, y2 = self._inline_canvas.coords(
                self._roi_canvas_box
            )
            x1, x2 = sorted([x1, x2])
            y1, y2 = sorted([y1, y2])
            self._inline_canvas.coords(
                self._roi_canvas_box, x1, y1, x2, y2
            )
            self._redraw_handles()
        self._roi_action = None
        self._roi_handle_idx = None
        self._roi_press_xy = None
        self._roi_start_coords = None

    def _save_roi_from_canvas(self):
        """Convert the canvas rectangle to original pixel space and save."""
        if self._roi_canvas_box is None:
            messagebox.showwarning(
                "ROI", "Draw a box on the live video first."
            )
            return
        if self._video_disp_size is None or self._video_offset is None:
            messagebox.showerror("ROI", "Video not ready yet.")
            return

        x1, y1, x2, y2 = self._inline_canvas.coords(self._roi_canvas_box)
        x1, x2 = sorted([x1, x2])
        y1, y2 = sorted([y1, y2])

        # Strip the offset, then unscale
        ox, oy = self._video_offset
        s = self._video_scale
        ox1 = int(max(0, (x1 - ox) / s))
        oy1 = int(max(0, (y1 - oy) / s))
        ox2 = int(max(0, (x2 - ox) / s))
        oy2 = int(max(0, (y2 - oy) / s))

        if ox2 - ox1 < 5 or oy2 - oy1 < 5:
            messagebox.showwarning("ROI", "Box too small.")
            return

        from services.roi_service import set_roi
        set_roi(self._roi_bay, self._roi_camera, ox1, oy1, ox2, oy2)
        self._roi_original_box = (ox1, oy1, ox2, oy2)
        messagebox.showinfo(
            "ROI",
            f"Saved ROI for {self._roi_bay}/{self._roi_camera}\n"
            f"({ox1},{oy1}) → ({ox2},{oy2})"
        )

    def _clear_roi_from_canvas(self):
        from services.roi_service import clear_roi
        clear_roi(self._roi_bay, self._roi_camera)
        self._roi_original_box = None
        if self._roi_canvas_box is not None:
            try:
                self._inline_canvas.delete(self._roi_canvas_box)
            except tk.TclError:
                pass
            self._roi_canvas_box = None
        # Remove handles too
        for h in self._roi_handle_ids:
            try: self._inline_canvas.delete(h)
            except tk.TclError: pass
        self._roi_handle_ids = []
        messagebox.showinfo("ROI", "Cleared.")

    def _inline_stop_preview(self):
        """Tear down inline preview state without restoring grid."""
        self._inline_running = getattr(self, "_inline_running", False)
        self._inline_running = False
        aid = getattr(self, "_inline_after_id", None)
        if aid is not None:
            try: self.root.after_cancel(aid)
            except tk.TclError: pass
            self._inline_after_id = None
        cap = getattr(self, "_inline_cap", None)
        if cap is not None:
            try: cap.release()
            except Exception: pass
            self._inline_cap = None
        frame = getattr(self, "_inline_preview_frame", None)
        if frame is not None:
            try: frame.destroy()
            except tk.TclError: pass
            self._inline_preview_frame = None

    def _close_inline_preview(self):
        """
        Stop the preview. If we're on the bay screen, restore the
        grid + bottom buttons; if we're on the standalone ROI screen,
        go home.
        """
        self._inline_stop_preview()

        # Try to restore the bay grid (only exists on the bay screen)
        grid = getattr(self, "_bay_grid_frame", None)
        next_btn = getattr(self, "_bay_next_btn", None)
        on_bay_screen = False
        if grid is not None and next_btn is not None:
            try:
                if grid.winfo_exists():
                    grid.pack(fill="both", expand=True)
                    next_btn.master.pack(pady=20)
                    on_bay_screen = True
            except tk.TclError:
                pass

        if not on_bay_screen:
            # Came from the ROI screen — just return home
            self.show_home_page()

    # -------- CAMERAS --------

    def open_camera_selection(self):
        # If user clicked Next while inline preview is open, stop it
        if hasattr(self, "_inline_stop_preview"):
            self._inline_stop_preview()
        selected_bays = [
            f"Bay {i+1}" for i, v in enumerate(self.bay_vars) if v.get()
        ]
        if not selected_bays:
            messagebox.showerror(
                "Selection Required",
                "Please select at least one bay."
            )
            return
        self.selected_bays = selected_bays

        self._clear()
        self._header("Select Cameras")

        body = tk.Frame(self.root, bg=BG)
        body.pack(pady=20, fill="both", expand=True)

        tk.Label(
            body, text="Which cameras do you want from each bay?",
            font=("Segoe UI", 14, "bold"), bg=BG, fg=TEXT
        ).pack(pady=(0, 15))

        self.camera_vars = {}
        for bay in selected_bays:
            card = tk.Frame(body, bg=BG_ALT, padx=18, pady=12)
            card.pack(fill="x", padx=80, pady=6)

            tk.Label(
                card, text=bay, font=("Segoe UI", 12, "bold"),
                bg=BG_ALT, fg=ACCENT
            ).pack(anchor="w")

            truck_var = tk.BooleanVar()
            conveyor_var = tk.BooleanVar()
            for label, var in [("Truck Camera", truck_var),
                               ("Conveyor Camera", conveyor_var)]:
                tk.Checkbutton(
                    card, text=label, variable=var,
                    font=("Segoe UI", 11),
                    bg=BG_ALT, fg=TEXT, activebackground=BG_ALT,
                    activeforeground=ACCENT, selectcolor=BG,
                    highlightthickness=0, bd=0
                ).pack(anchor="w", padx=20)

            self.camera_vars[bay] = {
                "truck": truck_var, "conveyor": conveyor_var
            }

        btn_row = tk.Frame(self.root, bg=BG)
        btn_row.pack(pady=20)
        ttk.Button(
            btn_row, text="Next →", width=18, style="Accent.TButton",
            command=self.open_model_selection
        ).pack(side="left", padx=8)
        ttk.Button(
            btn_row, text="Back", width=14,
            command=lambda: self.open_image_collection(self.collection_type)
        ).pack(side="left", padx=8)

    # -------- MODELS --------

    def open_model_selection(self):
        show_truck = any(c["truck"].get() for c in self.camera_vars.values())
        show_cylinder = any(
            c["conveyor"].get() for c in self.camera_vars.values()
        )

        if not show_truck and not show_cylinder:
            messagebox.showerror(
                "Selection Required",
                "Please select at least one camera."
            )
            return

        # Save which cameras are selected per bay
        self.selected_cameras = {}
        for bay, cams in self.camera_vars.items():
            selected = []
            if cams["truck"].get():
                selected.append("truck")
            if cams["conveyor"].get():
                selected.append("conveyor")
            if selected:
                self.selected_cameras[bay] = selected

        self._clear()
        self._header("Select Model")

        body = tk.Frame(self.root, bg=BG)
        body.pack(pady=20)

        tk.Label(
            body, text="Select AI model (optional)",
            font=("Segoe UI", 14, "bold"), bg=BG, fg=TEXT
        ).pack(pady=(0, 5))
        tk.Label(
            body, text="Leave unchecked to collect raw data without detection",
            font=("Segoe UI", 10), bg=BG, fg=TEXT_DIM
        ).pack(pady=(0, 20))

        self.truck_model_var = tk.BooleanVar()
        self.cylinder_model_var = tk.BooleanVar()

        if show_truck:
            tk.Checkbutton(
                body, text="🚚  Truck Detection",
                variable=self.truck_model_var,
                font=("Segoe UI", 12),
                bg=BG, fg=TEXT, activebackground=BG,
                activeforeground=ACCENT, selectcolor=BG_ALT,
                highlightthickness=0, bd=0
            ).pack(anchor="w", padx=120, pady=5)

        if show_cylinder:
            tk.Checkbutton(
                body, text="🛢  Cylinder Detection",
                variable=self.cylinder_model_var,
                font=("Segoe UI", 12),
                bg=BG, fg=TEXT, activebackground=BG,
                activeforeground=ACCENT, selectcolor=BG_ALT,
                highlightthickness=0, bd=0
            ).pack(anchor="w", padx=120, pady=5)

        btn_row = tk.Frame(self.root, bg=BG)
        btn_row.pack(pady=30)
        ttk.Button(
            btn_row, text="Next →", width=18, style="Accent.TButton",
            command=self.open_datetime_selection
        ).pack(side="left", padx=8)
        ttk.Button(
            btn_row, text="Back", width=14,
            command=self.open_camera_selection
        ).pack(side="left", padx=8)

    # -------- DATE / TIME --------

    def open_datetime_selection(self):
        self._clear()
        self._header("Date & Time")

        body = tk.Frame(self.root, bg=BG)
        body.pack(pady=30)

        tk.Label(
            body, text="When was the footage recorded?",
            font=("Segoe UI", 14, "bold"), bg=BG, fg=TEXT
        ).pack(pady=(0, 25))

        # Date row
        date_row = tk.Frame(body, bg=BG)
        date_row.pack(pady=10)
        tk.Label(date_row, text="Date", width=12, anchor="w",
                 font=("Segoe UI", 11), bg=BG, fg=TEXT_DIM
                 ).pack(side="left", padx=10)
        self.date_picker = DateEntry(
            date_row, width=18, date_pattern="yyyy-mm-dd"
        )
        self.date_picker.pack(side="left")

        # Start time row
        start_row = tk.Frame(body, bg=BG)
        start_row.pack(pady=10)
        tk.Label(start_row, text="Start Time", width=12, anchor="w",
                 font=("Segoe UI", 11), bg=BG, fg=TEXT_DIM
                 ).pack(side="left", padx=10)
        self.start_hour = tk.Spinbox(
            start_row, from_=0, to=23, width=4, format="%02.0f"
        )
        self.start_hour.pack(side="left", padx=2)
        tk.Label(start_row, text=":", bg=BG, fg=TEXT).pack(side="left")
        self.start_minute = tk.Spinbox(
            start_row, from_=0, to=59, width=4, format="%02.0f"
        )
        self.start_minute.pack(side="left", padx=2)

        # End time row
        end_row = tk.Frame(body, bg=BG)
        end_row.pack(pady=10)
        tk.Label(end_row, text="End Time", width=12, anchor="w",
                 font=("Segoe UI", 11), bg=BG, fg=TEXT_DIM
                 ).pack(side="left", padx=10)
        self.end_hour = tk.Spinbox(
            end_row, from_=0, to=23, width=4, format="%02.0f"
        )
        self.end_hour.pack(side="left", padx=2)
        tk.Label(end_row, text=":", bg=BG, fg=TEXT).pack(side="left")
        self.end_minute = tk.Spinbox(
            end_row, from_=0, to=59, width=4, format="%02.0f"
        )
        self.end_minute.pack(side="left", padx=2)

        btn_row = tk.Frame(self.root, bg=BG)
        btn_row.pack(pady=30)
        ttk.Button(
            btn_row, text="Next →", width=18, style="Accent.TButton",
            command=self.validate_datetime_and_continue
        ).pack(side="left", padx=8)
        ttk.Button(
            btn_row, text="Back", width=14,
            command=self.open_model_selection
        ).pack(side="left", padx=8)

    def validate_datetime_and_continue(self):
        date = self.date_picker.get().strip()
        start_time = f"{int(self.start_hour.get()):02d}:" \
                     f"{int(self.start_minute.get()):02d}"
        end_time = f"{int(self.end_hour.get()):02d}:" \
                   f"{int(self.end_minute.get()):02d}"

        if not date:
            messagebox.showerror("Missing Date", "Please select a date.")
            return

        try:
            start_dt = datetime.strptime(
                f"{date} {start_time}", "%Y-%m-%d %H:%M"
            )
            end_dt = datetime.strptime(
                f"{date} {end_time}", "%Y-%m-%d %H:%M"
            )
        except ValueError as exc:
            messagebox.showerror("Invalid Date/Time", str(exc))
            return

        if end_dt <= start_dt:
            messagebox.showerror(
                "Invalid Time Range",
                "End Time must be after Start Time."
            )
            return

        self.selected_date = date
        self.selected_start_time = start_time
        self.selected_end_time = end_time

        self.open_collection_settings()

    # -------- COLLECTION SETTINGS --------

    def open_collection_settings(self):
        self._clear()
        self._header("Collection Settings")

        body = tk.Frame(self.root, bg=BG)
        body.pack(pady=40)

        s = load_settings()

        if self.collection_type == "image":
            tk.Label(
                body, text="Frames Per Minute",
                font=("Segoe UI", 14, "bold"), bg=BG, fg=TEXT
            ).pack()
            tk.Label(
                body,
                text="How many frames to extract from each minute of video",
                font=("Segoe UI", 10), bg=BG, fg=TEXT_DIM
            ).pack(pady=(2, 15))
            self.fpm_entry = ttk.Entry(
                body, width=12, font=("Segoe UI", 14), justify="center"
            )
            self.fpm_entry.insert(0, str(s["default_fpm"]))
            self.fpm_entry.pack()
        else:
            tk.Label(
                body, text="Video Chunk Size (Minutes)",
                font=("Segoe UI", 14, "bold"), bg=BG, fg=TEXT
            ).pack()
            tk.Label(
                body,
                text="How long each saved video chunk should be",
                font=("Segoe UI", 10), bg=BG, fg=TEXT_DIM
            ).pack(pady=(2, 15))
            self.chunk_entry = ttk.Entry(
                body, width=12, font=("Segoe UI", 14), justify="center"
            )
            self.chunk_entry.insert(0, str(s["default_chunk_size"]))
            self.chunk_entry.pack()

        btn_row = tk.Frame(self.root, bg=BG)
        btn_row.pack(pady=30)
        ttk.Button(
            btn_row, text="Next →", width=18, style="Accent.TButton",
            command=self.save_collection_settings
        ).pack(side="left", padx=8)
        ttk.Button(
            btn_row, text="Back", width=14,
            command=self.open_datetime_selection
        ).pack(side="left", padx=8)

    def save_collection_settings(self):
        if self.collection_type == "image":
            raw = self.fpm_entry.get().strip()
            label = "Frames Per Minute"
        else:
            raw = self.chunk_entry.get().strip()
            label = "Chunk Size (Minutes)"

        if not raw:
            messagebox.showerror("Missing Value", f"Please enter {label}.")
            return

        try:
            value = int(raw)
        except ValueError:
            messagebox.showerror(
                "Invalid Value",
                f"{label} must be a whole number."
            )
            return

        if value <= 0:
            messagebox.showerror(
                "Invalid Value",
                f"{label} must be greater than zero."
            )
            return

        if self.collection_type == "image":
            self.selected_fpm = value
        else:
            self.selected_chunk = value

        self.open_summary_page()

    # -------- SUMMARY --------

    def open_summary_page(self):
        self._clear()
        self._header("Review & Confirm")

        body = tk.Frame(self.root, bg=BG)
        body.pack(pady=20, fill="both", expand=True)

        tk.Label(
            body, text="Ready to start?",
            font=("Segoe UI", 14, "bold"), bg=BG, fg=TEXT
        ).pack(pady=(0, 15))

        models = []
        if self.truck_model_var.get():
            models.append("Truck Detection")
        if self.cylinder_model_var.get():
            models.append("Cylinder Detection")

        rows = [
            ("Mode", self.collection_type.title()),
            ("Bays", ", ".join(self.selected_bays)),
            ("Cameras", self._format_cameras()),
            ("Date", self.selected_date),
            ("Time", f"{self.selected_start_time} - {self.selected_end_time}"),
            ("Models", ", ".join(models) if models else "None (raw data only)"),
        ]
        if self.collection_type == "image":
            rows.append(("Frames Per Minute", str(self.selected_fpm)))
        else:
            rows.append(("Chunk Size", f"{self.selected_chunk} min"))

        card = tk.Frame(body, bg=BG_ALT, padx=24, pady=18)
        card.pack(padx=80, pady=10)
        for label, value in rows:
            row = tk.Frame(card, bg=BG_ALT)
            row.pack(fill="x", pady=4)
            tk.Label(row, text=label, width=18, anchor="w",
                     font=("Segoe UI", 11), bg=BG_ALT,
                     fg=TEXT_DIM).pack(side="left")
            tk.Label(row, text=value, anchor="w",
                     font=("Segoe UI", 11, "bold"), bg=BG_ALT,
                     fg=TEXT).pack(side="left")

        # Primary action — pulsing accent button
        btn_row = tk.Frame(self.root, bg=BG)
        btn_row.pack(pady=20)
        start_btn = ttk.Button(
            btn_row, text="▶  Start Collection", width=24,
            style="Accent.TButton",
            command=self.start_collection
        )
        start_btn.pack(side="left", padx=8)
        # Pulse it to draw the eye
        self._pulse_stop = pulse_ttk(
            start_btn,
            "Accent.TButton", "AccentPulse.TButton",
            interval_ms=700
        )
        # ttk.Button(
        #     btn_row, text="Back", width=14,
        #     command=self.open_collection_settings
        # ).pack(side="left", padx=8)

    def _format_cameras(self):
        parts = []
        for bay, cams in self.selected_cameras.items():
            parts.append(f"{bay}: {', '.join(cams)}")
        return " | ".join(parts)

    # -------- RUN COLLECTION --------

    def start_collection(self):
        # Stop the pulse on the Start button before navigating away
        self._stop_animations()
        try:
            load_camera_config()
        except Exception as exc:
            print("Config load warning:", exc)

        request_data = build_request(self)
        print("\n===== REQUEST =====")
        for k, v in request_data.items():
            print(f"  {k}: {v}")

        self._clear()
        self._header("Collection Running", show_back=False)

        body = tk.Frame(self.root, bg=BG)
        body.pack(pady=20, fill="both", expand=True)

        # Rotating spinner on a small canvas
        spin_canvas = tk.Canvas(
            body, width=60, height=60,
            bg=BG, highlightthickness=0
        )
        spin_canvas.pack(pady=(10, 5))
        self._spinner_stop = spinner(
            spin_canvas, size=60, color=ACCENT, bg=BG
        )

        # Title with animated trailing dots
        self.working_label = tk.Label(
            body, text="Working",
            font=("Segoe UI", 18, "bold"), bg=BG, fg=ACCENT
        )
        self.working_label.pack(pady=(5, 20))
        self._dots_stop = dots_animation(
            self.working_label, base_text="Working", interval_ms=400
        )

        # Progress bar
        self.progress_bar = ttk.Progressbar(
            body, mode="determinate", length=560,
            style="Accent.Horizontal.TProgressbar",
            maximum=100, value=0
        )
        self.progress_bar.pack(pady=10)
        self._progress_max = 0  # set on videos_found

        self.status_label = tk.Label(
            body, text="Starting...",
            font=("Segoe UI", 12), bg=BG, fg=TEXT
        )
        self.status_label.pack(pady=8)

        self.detail_label = tk.Label(
            body, text="", font=("Segoe UI", 10),
            bg=BG, fg=TEXT_DIM, wraplength=720
        )
        self.detail_label.pack(pady=4)

        def progress_callback(stage, info):
            self.root.after(0, lambda: self._on_progress(stage, info))

        def worker():
            try:
                results = run_collection(
                    request_data, progress_callback=progress_callback
                )
                self.root.after(0, lambda: self._show_results(results))
            except FileNotFoundError as exc:
                self.root.after(
                    0, lambda: self._show_error(
                        f"Required file missing:\n{exc}"
                    )
                )
            except Exception as exc:
                tb = traceback.format_exc()
                print(tb)
                msg = str(exc)
                self.root.after(0, lambda: self._show_error(msg))

        threading.Thread(target=worker, daemon=True).start()

    def _on_progress(self, stage, info):
        if stage == "videos_found":
            total = info.get("after_filter", 0)
            self._progress_max = max(total, 1)
            try:
                self.progress_bar.configure(maximum=self._progress_max)
                self.progress_bar.configure(value=0)
            except tk.TclError:
                pass
            self.status_label.config(
                text=f"Found {info['total_found']} videos · "
                     f"{total} match window"
            )
            if info.get("run_folder"):
                self.detail_label.config(
                    text=f"Saving to: {info['run_folder']}"
                )
        elif stage == "video_start":
            self.status_label.config(
                text=f"Processing {info['index']} of {info['total']}"
            )
            self.detail_label.config(text=info["video"])
        elif stage == "frames_extracted":
            self.detail_label.config(
                text=f"Extracted {info['frames']} frames from "
                     f"{info['video']}"
            )
        elif stage == "detection_done":
            try:
                self.progress_bar.step(1)
            except tk.TclError:
                pass
            self.status_label.config(
                text=f"Detections so far: {info['running_total']}"
            )
        elif stage == "chunks_saved":
            try:
                self.progress_bar.step(1)
            except tk.TclError:
                pass
            self.detail_label.config(
                text=f"Saved {info['chunks']} chunks from "
                     f"{info['video']}"
            )

    def _stop_animations(self):
        for attr in ("_spinner_stop", "_dots_stop", "_pulse_stop"):
            stopper = getattr(self, attr, None)
            if stopper is not None:
                try: stopper()
                except Exception: pass
                setattr(self, attr, None)

    def _show_results(self, payload):
        self._stop_animations()
        results = payload.get("results", [])
        run_folder = payload.get("run_folder", "")
        mode = payload.get("mode", "image")

        self._clear()
        self._header("Collection Complete")

        body = tk.Frame(self.root, bg=BG)
        body.pack(pady=20, fill="both", expand=True)

        tk.Label(
            body, text="✓  Done!",
            font=("Segoe UI", 22, "bold"), bg=BG, fg=SUCCESS
        ).pack(pady=(0, 20))

        total_dets = sum(len(r.get("detections", [])) for r in results)
        rows = [
            ("Mode", mode),
            ("Videos processed", str(payload.get("videos_processed", 0))),
        ]
        if mode == "video":
            rows.append(("Chunks saved", str(payload.get("chunks_saved", 0))))
        else:
            rows.append(("Frames saved", str(payload.get("frames_extracted", 0))))
            rows.append(("Annotated saved", str(payload.get("annotated_saved", 0))))
            rows.append(("Total detections", str(total_dets)))

        card = tk.Frame(body, bg=BG_ALT, padx=24, pady=18)
        card.pack(padx=80)
        for label, value in rows:
            row = tk.Frame(card, bg=BG_ALT)
            row.pack(fill="x", pady=3)
            tk.Label(row, text=label, width=20, anchor="w",
                     font=("Segoe UI", 11), bg=BG_ALT,
                     fg=TEXT_DIM).pack(side="left")
            tk.Label(row, text=value, anchor="w",
                     font=("Segoe UI", 11, "bold"), bg=BG_ALT,
                     fg=ACCENT).pack(side="left")

        tk.Label(
            body, text="Saved to:",
            font=("Segoe UI", 10), bg=BG, fg=TEXT_DIM
        ).pack(anchor="w", padx=80, pady=(15, 2))
        tk.Label(
            body, text=run_folder,
            font=("Segoe UI", 10, "bold"), bg=BG, fg=ACCENT
        ).pack(anchor="w", padx=80)

        ttk.Button(
            self.root, text="Back to Home", width=20,
            style="Accent.TButton",
            command=self.show_home_page
        ).pack(pady=20)

    def _show_error(self, message):
        self._stop_animations()
        self._clear()
        self._header("Collection Failed")

        body = tk.Frame(self.root, bg=BG)
        body.pack(pady=40, fill="both", expand=True)

        tk.Label(
            body, text="✗  Something went wrong",
            font=("Segoe UI", 18, "bold"), bg=BG, fg=DANGER
        ).pack(pady=(0, 15))

        msg_box = tk.Frame(body, bg=BG_ALT, padx=20, pady=15)
        msg_box.pack(padx=60)
        tk.Label(
            msg_box, text=message,
            font=("Segoe UI", 11), bg=BG_ALT, fg=TEXT,
            wraplength=680, justify="left"
        ).pack()

        ttk.Button(
            self.root, text="Back to Home", width=20,
            command=self.show_home_page
        ).pack(pady=20)

    def run(self):
        self.root.mainloop()
