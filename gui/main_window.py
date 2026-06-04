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
            bar, text="● LONI",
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
        # Stop any running animations from prior screens
        if hasattr(self, "_stop_animations"):
            self._stop_animations()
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
            ("◫  Configure ROI",
             "Define a region of interest",
             "#7df09a",  # lime
             self.open_roi_picker_chooser),
            ("⚙  Settings",
             "Defaults and recorder options",
             "#ffcc66",  # amber
             self.open_settings),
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

    def open_settings(self):
        from gui.settings import SettingsWindow
        SettingsWindow(self.root)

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

        body = tk.Frame(self.root, bg=BG)
        body.pack(pady=20)

        tk.Label(
            body, text="Which bays do you want to collect from?",
            font=("Segoe UI", 14, "bold"), bg=BG, fg=TEXT
        ).pack(pady=(0, 20))

        # 2-column grid for 8 bays
        grid = tk.Frame(body, bg=BG)
        grid.pack()
        self.bay_vars = []
        for i in range(1, 9):
            var = tk.BooleanVar()
            cb = tk.Checkbutton(
                grid, text=f"Bay {i}", variable=var,
                font=("Segoe UI", 12),
                bg=BG, fg=TEXT, activebackground=BG,
                activeforeground=ACCENT, selectcolor=BG_ALT,
                highlightthickness=0, bd=0
            )
            r, c = divmod(i - 1, 2)
            cb.grid(row=r, column=c, sticky="w", padx=40, pady=6)
            self.bay_vars.append(var)

        btn_row = tk.Frame(self.root, bg=BG)
        btn_row.pack(pady=30)
        ttk.Button(
            btn_row, text="Next →", width=18,
            style="Accent.TButton",
            command=self.open_camera_selection
        ).pack(side="left", padx=8)
        ttk.Button(
            btn_row, text="Back", width=14,
            command=self.show_home_page
        ).pack(side="left", padx=8)

    # -------- CAMERAS --------

    def open_camera_selection(self):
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
        ttk.Button(
            btn_row, text="Back", width=14,
            command=self.open_collection_settings
        ).pack(side="left", padx=8)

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
            # One video completed in image mode
            try:
                self.progress_bar.step(1)
            except tk.TclError:
                pass
            self.status_label.config(
                text=f"Detections so far: {info['running_total']}"
            )
        elif stage == "chunks_saved":
            # One video completed in video mode
            try:
                self.progress_bar.step(1)
            except tk.TclError:
                pass
            self.detail_label.config(
                text=f"Saved {info['chunks']} chunks from "
                     f"{info['video']}"
            )

    def _stop_animations(self):
        """Stop any running animations (spinner, dots, pulse)."""
        for attr in ("_spinner_stop", "_dots_stop", "_pulse_stop"):
            stopper = getattr(self, attr, None)
            if stopper is not None:
                try:
                    stopper()
                except Exception:
                    pass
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
