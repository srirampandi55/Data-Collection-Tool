"""
Settings window. Lets user edit defaults that affect collection
and the recorder service.
"""
import tkinter as tk
from tkinter import ttk, messagebox

from services.settings_service import load_settings, save_settings


class SettingsWindow:

    def __init__(self, parent):
        self.parent = parent
        self.top = tk.Toplevel(parent)
        self.top.title("Settings")
        self.top.geometry("420x320")

        s = load_settings()

        ttk.Label(
            self.top, text="Settings", font=("Arial", 16, "bold")
        ).pack(pady=15)

        # Recorder chunk
        ttk.Label(
            self.top, text="Recorder chunk length (minutes):"
        ).pack(anchor="w", padx=30, pady=(10, 2))
        self.rec_chunk = ttk.Entry(self.top, width=10)
        self.rec_chunk.insert(0, str(s["recorder_chunk_minutes"]))
        self.rec_chunk.pack(anchor="w", padx=30)
        ttk.Label(
            self.top,
            text="How long each recorded file should be. "
                 "60 = hourly files.",
            font=("Arial", 9), foreground="gray"
        ).pack(anchor="w", padx=30)

        # Default FPM
        ttk.Label(
            self.top, text="Default Frames Per Minute (image mode):"
        ).pack(anchor="w", padx=30, pady=(15, 2))
        self.fpm = ttk.Entry(self.top, width=10)
        self.fpm.insert(0, str(s["default_fpm"]))
        self.fpm.pack(anchor="w", padx=30)

        # Default chunk size
        ttk.Label(
            self.top, text="Default video chunk size (minutes):"
        ).pack(anchor="w", padx=30, pady=(15, 2))
        self.chunk = ttk.Entry(self.top, width=10)
        self.chunk.insert(0, str(s["default_chunk_size"]))
        self.chunk.pack(anchor="w", padx=30)

        btns = ttk.Frame(self.top)
        btns.pack(pady=20)
        ttk.Button(btns, text="Save", width=12, command=self._save).pack(
            side="left", padx=5
        )
        ttk.Button(btns, text="Cancel", width=12,
                   command=self.top.destroy).pack(side="left", padx=5)

    def _save(self):
        try:
            rec = int(self.rec_chunk.get())
            fpm = int(self.fpm.get())
            chk = int(self.chunk.get())
        except ValueError:
            messagebox.showerror(
                "Settings", "All values must be whole numbers."
            )
            return

        if rec <= 0 or fpm <= 0 or chk <= 0:
            messagebox.showerror(
                "Settings", "Values must be greater than zero."
            )
            return

        save_settings({
            "recorder_chunk_minutes": rec,
            "default_fpm": fpm,
            "default_chunk_size": chk,
        })
        messagebox.showinfo("Settings", "Saved.")
        self.top.destroy()
