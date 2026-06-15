"""
Settings screen - rendered IN the main window (not a popup).

Public entry:
    render_settings_screen(main_window)
        Wipes the root, draws a header + scrollable settings page
        with three sections: General / Recorder / ROI.

All inputs scroll together (the whole page is on a Canvas). Save
writes app_settings.json AND mirrors recorder fields into cameras.ini.
"""
import os
import threading
import configparser
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

from gui.theme import (
    BG, BG_ALT, BORDER, TEXT, TEXT_DIM,
    ACCENT, SUCCESS, DANGER, HEADER_BG,
)
from services.settings_service import (
    load_settings, save_settings, CAMERAS_INI,
)


def render_settings_screen(main_window):
    """Entry point. main_window is the MainWindow instance."""
    SettingsScreen(main_window)


class SettingsScreen:

    def __init__(self, main_window):
        self.mw = main_window
        self.root = main_window.root

        # Clear screen + draw header (the main window has _clear + _header)
        main_window._clear()
        main_window._header("Settings")

        self.s = load_settings()

        # ---- whole-page vertical scroll ----
        outer = tk.Frame(self.root, bg=BG)
        outer.pack(fill="both", expand=True)

        self.canvas = tk.Canvas(outer, bg=BG, highlightthickness=0)
        sbar = ttk.Scrollbar(
            outer, orient="vertical", command=self.canvas.yview
        )
        self.canvas.configure(yscrollcommand=sbar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        sbar.pack(side="right", fill="y")

        # The body sits inside the canvas
        self.body = tk.Frame(self.canvas, bg=BG)
        self._body_id = self.canvas.create_window(
            (0, 0), window=self.body, anchor="nw"
        )

        def _on_body_configure(_e):
            self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        self.body.bind("<Configure>", _on_body_configure)

        def _on_canvas_configure(e):
            self.canvas.itemconfigure(self._body_id, width=e.width)
        self.canvas.bind("<Configure>", _on_canvas_configure)

        # Mouse-wheel scrolling
        self.canvas.bind_all("<MouseWheel>", self._on_mousewheel)
        # Linux
        self.canvas.bind_all("<Button-4>",
                             lambda e: self.canvas.yview_scroll(-1, "units"))
        self.canvas.bind_all("<Button-5>",
                             lambda e: self.canvas.yview_scroll(1, "units"))

        self._build_general()
        self._build_recorder()
        self._build_roi()

        # Bottom save / cancel
        btn_row = tk.Frame(self.body, bg=BG)
        btn_row.pack(pady=24)
        ttk.Button(
            btn_row, text="Save All", width=14,
            style="Accent.TButton",
            command=self._save_all
        ).pack(side="left", padx=8)
        ttk.Button(
            btn_row, text="Cancel", width=12,
            command=self._close
        ).pack(side="left", padx=8)

    def _close(self):
        # Unbind global mouse wheel before leaving the screen
        try:
            self.canvas.unbind_all("<MouseWheel>")
            self.canvas.unbind_all("<Button-4>")
            self.canvas.unbind_all("<Button-5>")
        except tk.TclError:
            pass
        self.mw.show_home_page()

    def _on_mousewheel(self, e):
        try:
            self.canvas.yview_scroll(int(-1 * (e.delta / 120)), "units")
        except tk.TclError:
            pass

    # ---------- helpers ----------

    def _section_header(self, text):
        tk.Label(
            self.body, text=text,
            font=("Segoe UI", 15, "bold"),
            bg=BG, fg=ACCENT
        ).pack(anchor="w", padx=30, pady=(20, 6))

        sep = tk.Frame(self.body, bg=BORDER, height=1)
        sep.pack(fill="x", padx=30, pady=(0, 12))

    def _path_row(self, label, var):
        tk.Label(
            self.body, text=label,
            font=("Segoe UI", 11), bg=BG, fg=TEXT_DIM
        ).pack(anchor="w", padx=40, pady=(10, 2))
        row = tk.Frame(self.body, bg=BG)
        row.pack(anchor="w", padx=60, fill="x")
        ttk.Entry(row, textvariable=var, width=55).pack(side="left", padx=4)

        def _browse():
            chosen = filedialog.askdirectory(initialdir=var.get() or ".")
            if chosen:
                var.set(chosen)

        ttk.Button(
            row, text="Browse...", width=10, command=_browse
        ).pack(side="left", padx=6)

    def _int_row(self, label, var, hint=None):
        tk.Label(
            self.body, text=label,
            font=("Segoe UI", 11), bg=BG, fg=TEXT_DIM
        ).pack(anchor="w", padx=40, pady=(10, 2))
        ttk.Entry(
            self.body, textvariable=var, width=10
        ).pack(anchor="w", padx=60)
        if hint:
            tk.Label(
                self.body, text=hint,
                font=("Segoe UI", 9), bg=BG, fg=TEXT_MUTE_OR_DIM()
            ).pack(anchor="w", padx=60)

    # ---------- GENERAL ----------

    def _build_general(self):
        self._section_header("General")

        # Theme
        tk.Label(
            self.body, text="Theme",
            font=("Segoe UI", 11), bg=BG, fg=TEXT_DIM
        ).pack(anchor="w", padx=40, pady=(10, 2))

        self.theme_var = tk.StringVar(value=self.s.get("theme_mode", "dark"))
        row = tk.Frame(self.body, bg=BG)
        row.pack(anchor="w", padx=60)
        for label, value in (("🌙 Dark", "dark"), ("☀ Light", "light")):
            tk.Radiobutton(
                row, text=label, variable=self.theme_var, value=value,
                font=("Segoe UI", 11), bg=BG, fg=TEXT,
                activebackground=BG, activeforeground=ACCENT,
                selectcolor=BG_ALT, highlightthickness=0, bd=0
            ).pack(side="left", padx=10)
        tk.Label(
            self.body, text="Takes effect after restart.",
            font=("Segoe UI", 9), bg=BG, fg=TEXT_DIM
        ).pack(anchor="w", padx=60)

        # Paths
        self.recordings_path = tk.StringVar(
            value=self.s.get("recordings_path", "recordings")
        )
        self._path_row("Recordings folder", self.recordings_path)

        self.outputs_path = tk.StringVar(
            value=self.s.get("outputs_path", "outputs/collections")
        )
        self._path_row("Outputs folder", self.outputs_path)

        # Defaults
        self.fpm_var = tk.StringVar(value=str(self.s.get("default_fpm", 5)))
        self._int_row("Default Frames Per Minute (image mode)", self.fpm_var)

        self.chunk_var = tk.StringVar(
            value=str(self.s.get("default_chunk_size", 5))
        )
        self._int_row("Default video chunk size (minutes)", self.chunk_var)

    # ---------- RECORDER ----------

    def _build_recorder(self):
        self._section_header("Recorder")

        self.rec_chunk_var = tk.StringVar(
            value=str(self.s.get("recorder_chunk_minutes", 60))
        )
        self._int_row("Recorder chunk length (minutes)", self.rec_chunk_var)

        self.retention_var = tk.StringVar(
            value=str(self.s.get("retention_days", 7))
        )
        self._int_row(
            "Retention (days, 0 = never delete)", self.retention_var
        )

        self.timeout_var = tk.StringVar(
            value=str(self.s.get("connection_timeout_sec", 5))
        )
        self._int_row("Connection timeout (seconds)", self.timeout_var)

        # Schedule
        tk.Label(
            self.body, text="Daily schedule (leave blank for 24/7)",
            font=("Segoe UI", 11), bg=BG, fg=TEXT_DIM
        ).pack(anchor="w", padx=40, pady=(15, 4))

        sched_row = tk.Frame(self.body, bg=BG)
        sched_row.pack(anchor="w", padx=60)
        tk.Label(
            sched_row, text="From:", bg=BG, fg=TEXT,
            font=("Segoe UI", 10)
        ).pack(side="left", padx=(0, 4))
        self.sched_start_var = tk.StringVar(
            value=self.s.get("schedule_start", "")
        )
        ttk.Entry(
            sched_row, textvariable=self.sched_start_var, width=8
        ).pack(side="left", padx=4)
        tk.Label(
            sched_row, text="  To:", bg=BG, fg=TEXT,
            font=("Segoe UI", 10)
        ).pack(side="left", padx=(8, 4))
        self.sched_end_var = tk.StringVar(
            value=self.s.get("schedule_end", "")
        )
        ttk.Entry(
            sched_row, textvariable=self.sched_end_var, width=8
        ).pack(side="left", padx=4)
        tk.Label(
            self.body, text="Format: HH:MM (e.g. 06:00 to 22:00)",
            font=("Segoe UI", 9), bg=BG, fg=TEXT_DIM
        ).pack(anchor="w", padx=60)

        # Camera RTSP URLs section
        tk.Label(
            self.body, text="Camera RTSP URLs",
            font=("Segoe UI", 13, "bold"), bg=BG, fg=TEXT
        ).pack(anchor="w", padx=30, pady=(20, 8))

        self.rtsp_entries = {}
        cfg = configparser.ConfigParser()
        if os.path.exists(CAMERAS_INI):
            cfg.read(CAMERAS_INI)
        bays = [s for s in cfg.sections() if s != "recording"]
        if not bays:
            bays = [f"Bay{i}" for i in range(1, 9)]

        for bay in bays:
            tk.Label(
                self.body, text=bay,
                font=("Segoe UI", 11, "bold"),
                bg=BG, fg=ACCENT
            ).pack(anchor="w", padx=40, pady=(10, 2))

            for cam in ("truck", "conveyor"):
                cam_row = tk.Frame(self.body, bg=BG)
                cam_row.pack(fill="x", padx=60, pady=2)
                tk.Label(
                    cam_row, text=f"{cam}:",
                    font=("Segoe UI", 10), bg=BG, fg=TEXT_DIM,
                    width=10, anchor="w"
                ).pack(side="left")

                current = ""
                if cfg.has_section(bay) and cfg.has_option(bay, cam):
                    current = cfg.get(bay, cam, fallback="").strip()
                var = tk.StringVar(value=current)
                ttk.Entry(
                    cam_row, textvariable=var, width=56
                ).pack(side="left", padx=4)

                status_lbl = tk.Label(
                    cam_row, text=" ", width=2,
                    font=("Segoe UI", 12, "bold"),
                    bg=BG, fg=TEXT_DIM
                )
                status_lbl.pack(side="left", padx=4)

                ttk.Button(
                    cam_row, text="Test", width=6,
                    command=lambda v=var, s=status_lbl:
                        self._test_rtsp(v, s)
                ).pack(side="left", padx=4)

                self.rtsp_entries[(bay, cam)] = (var, status_lbl)

    def _test_rtsp(self, var, status_label):
        url = var.get().strip()
        if not url:
            status_label.configure(text="✗", fg=DANGER)
            return
        status_label.configure(text="…", fg=TEXT_DIM)

        def _probe():
            try:
                from services.camera_probe import probe_rtsp
                ok = probe_rtsp(url, timeout_sec=5.0)
            except Exception:
                ok = False
            self.root.after(0, lambda: status_label.configure(
                text="✓" if ok else "✗",
                fg=SUCCESS if ok else DANGER
            ))

        threading.Thread(target=_probe, daemon=True).start()

    # ---------- ROI ----------

    def _build_roi(self):
        self._section_header("Region of Interest (ROI)")

        # Action buttons row
        action_row = tk.Frame(self.body, bg=BG)
        action_row.pack(anchor="w", padx=40, pady=(0, 10))

        ttk.Button(
            action_row, text="📦  Open ROI Picker", width=22,
            style="Accent.TButton",
            command=self._launch_picker
        ).pack(side="left", padx=4)

        ttk.Button(
            action_row, text="🗑  Clear All ROIs", width=18,
            command=self._clear_all_rois
        ).pack(side="left", padx=4)

        # Saved ROIs list with thumbnails
        from services.roi_service import _load_all
        data = _load_all()

        if not data:
            tk.Label(
                self.body,
                text="No ROIs saved yet. Click 'Open ROI Picker' to set one.",
                font=("Segoe UI", 11), bg=BG, fg=TEXT_DIM
            ).pack(padx=40, pady=20)
            return

        # Header row
        hdr = tk.Frame(self.body, bg=BG_ALT)
        hdr.pack(fill="x", padx=40, pady=(10, 0))
        for col, w in (("Preview", 12), ("Bay / Camera", 22),
                       ("Coordinates", 26), ("", 10)):
            tk.Label(
                hdr, text=col, width=w, anchor="w",
                font=("Segoe UI", 10, "bold"),
                bg=BG_ALT, fg=TEXT_DIM, padx=6, pady=6
            ).pack(side="left")

        # Keep PhotoImage refs alive
        self._roi_thumbs = []

        for key in sorted(data.keys()):
            coords = data[key]
            self._roi_row(key, coords)

    def _roi_row(self, key, coords):
        from services.roi_service import clear_roi
        row = tk.Frame(self.body, bg=BG)
        row.pack(fill="x", padx=40)

        # Thumbnail (or placeholder)
        thumb_label = tk.Label(
            row, width=11, height=3,
            bg=BG_ALT, fg=TEXT_DIM,
            font=("Segoe UI", 9), text="…"
        )
        thumb_label.pack(side="left", padx=6, pady=4)
        self._load_thumb_async(key, coords, thumb_label)

        tk.Label(
            row, text=key, width=22, anchor="w",
            font=("Segoe UI", 10), bg=BG, fg=TEXT, padx=6
        ).pack(side="left")

        coord_str = (f"({coords[0]},{coords[1]}) → "
                     f"({coords[2]},{coords[3]})")
        tk.Label(
            row, text=coord_str, width=26, anchor="w",
            font=("Segoe UI", 10), bg=BG, fg=TEXT_DIM, padx=6
        ).pack(side="left")

        def _do_clear():
            bay, cam = key.split("/", 1)
            clear_roi(bay, cam)
            row.destroy()

        ttk.Button(
            row, text="Clear", width=8, command=_do_clear
        ).pack(side="left", padx=6, pady=2)

    def _load_thumb_async(self, key, coords, label):
        """
        Try to extract a thumbnail of the ROI region from the latest
        recording for this bay/camera. Fails silently if no recording
        is available.
        """
        def _work():
            try:
                bay, cam = key.split("/", 1)
                recordings_root = self.s.get("recordings_path", "recordings")
                # Try both bay-name forms
                folder = None
                for variant in (bay, bay.replace(" ", "")):
                    candidate = os.path.join(recordings_root, variant, cam)
                    if os.path.isdir(candidate):
                        folder = candidate
                        break
                if folder is None:
                    return
                mp4s = sorted(
                    f for f in os.listdir(folder)
                    if f.lower().endswith((".mp4", ".avi"))
                )
                if not mp4s:
                    return
                latest = os.path.join(folder, mp4s[-1])

                import cv2
                from PIL import Image, ImageTk
                cap = cv2.VideoCapture(latest)
                ret, frame = cap.read()
                cap.release()
                if not ret:
                    return
                x1, y1, x2, y2 = [int(v) for v in coords]
                h, w = frame.shape[:2]
                x1 = max(0, min(x1, w)); x2 = max(0, min(x2, w))
                y1 = max(0, min(y1, h)); y2 = max(0, min(y2, h))
                if x2 <= x1 or y2 <= y1:
                    return
                crop = frame[y1:y2, x1:x2]
                # Scale to ~80x45 thumb
                crop = cv2.resize(crop, (80, 45))
                rgb = cv2.cvtColor(crop, cv2.COLOR_BGR2RGB)
                pil = Image.fromarray(rgb)
                img = ImageTk.PhotoImage(pil)
                self._roi_thumbs.append(img)

                def apply():
                    try:
                        label.configure(image=img, text="", width=80, height=45)
                    except tk.TclError:
                        pass

                self.root.after(0, apply)
            except Exception:
                pass

        threading.Thread(target=_work, daemon=True).start()

    def _launch_picker(self):
        """Save first if there are unsaved changes? Just route to picker."""
        # User explicitly wants to set an ROI - go to the dedicated screen
        try:
            self._close()  # unbind wheel + back to home
            self.mw.open_roi_screen()
        except Exception as exc:
            messagebox.showerror("ROI", f"Could not open picker: {exc}")

    def _clear_all_rois(self):
        if not messagebox.askyesno(
            "Clear All ROIs",
            "Remove every saved ROI? This cannot be undone."
        ):
            return
        try:
            from services.roi_service import ROI_FILE
            if os.path.exists(ROI_FILE):
                os.remove(ROI_FILE)
        except Exception as exc:
            messagebox.showerror("ROI", f"Could not clear: {exc}")
            return
        messagebox.showinfo("ROI", "All ROIs cleared.")
        # Re-render the page so the list updates
        render_settings_screen(self.mw)

    # ---------- SAVE ----------

    def _save_all(self):
        try:
            fpm = int(self.fpm_var.get())
            chk = int(self.chunk_var.get())
            rec = int(self.rec_chunk_var.get())
            ret = int(self.retention_var.get())
            tmo = int(self.timeout_var.get())
        except ValueError:
            messagebox.showerror(
                "Settings",
                "FPM, chunk sizes, retention and timeout "
                "must be whole numbers."
            )
            return

        if fpm <= 0 or chk <= 0 or rec <= 0 or tmo <= 0:
            messagebox.showerror(
                "Settings",
                "FPM, chunk sizes and timeout must be greater than zero."
            )
            return
        if ret < 0:
            messagebox.showerror(
                "Settings", "Retention days cannot be negative."
            )
            return

        sched_start = self.sched_start_var.get().strip()
        sched_end = self.sched_end_var.get().strip()
        for s in (sched_start, sched_end):
            if s and not self._is_valid_hhmm(s):
                messagebox.showerror(
                    "Settings",
                    f"Invalid time '{s}'. Use HH:MM (e.g. 06:00)."
                )
                return

        save_settings({
            "theme_mode": self.theme_var.get(),
            "default_fpm": fpm,
            "default_chunk_size": chk,
            "recorder_chunk_minutes": rec,
            "retention_days": ret,
            "connection_timeout_sec": tmo,
            "recordings_path": self.recordings_path.get().strip()
                or "recordings",
            "outputs_path": self.outputs_path.get().strip()
                or "outputs/collections",
            "schedule_start": sched_start,
            "schedule_end": sched_end,
        })

        # Save RTSP URLs
        cfg = configparser.ConfigParser()
        if os.path.exists(CAMERAS_INI):
            cfg.read(CAMERAS_INI)
        for (bay, cam), (var, _status) in self.rtsp_entries.items():
            if not cfg.has_section(bay):
                cfg.add_section(bay)
            cfg.set(bay, cam, var.get().strip())
        with open(CAMERAS_INI, "w") as f:
            cfg.write(f)

        messagebox.showinfo(
            "Settings",
            "Saved.\n\nNote: theme and folder paths take effect after "
            "restarting the app."
        )
        self._close()

    @staticmethod
    def _is_valid_hhmm(s):
        parts = s.split(":")
        if len(parts) != 2:
            return False
        try:
            h, m = int(parts[0]), int(parts[1])
            return 0 <= h <= 23 and 0 <= m <= 59
        except ValueError:
            return False


def TEXT_MUTE_OR_DIM():
    """Tiny helper: theme.TEXT_DIM exists, TEXT_MUTE may or may not."""
    return TEXT_DIM


# Backwards compatibility: old code might still call SettingsWindow(parent)
class SettingsWindow:
    def __init__(self, parent):
        # parent is expected to be a Tk root; we need the MainWindow
        # to call render_settings_screen. Walk up if needed.
        mw = getattr(parent, "_mainwindow", None)
        if mw is None:
            # Fallback: show a small popup explaining how to open it
            top = tk.Toplevel(parent)
            top.title("Settings")
            tk.Label(
                top,
                text="Settings opens in the main window now.\n"
                     "Click the Settings card on the home screen.",
                padx=30, pady=30
            ).pack()
            return
        render_settings_screen(mw)
