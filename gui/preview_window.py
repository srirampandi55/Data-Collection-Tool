"""
Live RTSP preview window. Opens one cv2.VideoCapture and pumps frames
into a Tk Label at ~15 fps until the window closes.
"""
import threading
import tkinter as tk
from tkinter import ttk, messagebox

import cv2
from PIL import Image, ImageTk

from gui.theme import BG, BG_ALT, TEXT, TEXT_DIM, ACCENT, HEADER_BG


PREVIEW_MAX = 640  # max width/height for the preview canvas


class PreviewWindow:

    def __init__(self, parent, bay, camera, rtsp_url):
        self.bay = bay
        self.camera = camera
        self.url = rtsp_url
        self.cap = None
        self.running = False
        self.tk_img = None
        self._after_id = None

        self.top = tk.Toplevel(parent)
        self.top.title(f"Live - {bay} / {camera}")
        self.top.configure(bg=BG)
        self.top.geometry(f"{PREVIEW_MAX + 60}x{PREVIEW_MAX + 140}")
        self.top.protocol("WM_DELETE_WINDOW", self.close)

        # Header strip
        hdr = tk.Frame(self.top, bg=HEADER_BG, height=46)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)
        tk.Label(
            hdr, text=f"● Live  ·  {bay} / {camera}",
            font=("Segoe UI", 12, "bold"),
            bg=HEADER_BG, fg=ACCENT
        ).pack(side="left", padx=15)

        # Status
        self.status_label = tk.Label(
            self.top, text="Connecting...",
            bg=BG, fg=TEXT_DIM, font=("Segoe UI", 10)
        )
        self.status_label.pack(pady=8)

        # Image area
        self.image_label = tk.Label(
            self.top, bg=BG_ALT, width=PREVIEW_MAX, height=PREVIEW_MAX
        )
        self.image_label.pack(padx=20, pady=5)

        # Close button
        ttk.Button(
            self.top, text="Close", width=14,
            command=self.close
        ).pack(pady=12)

        # Kick off in a background thread so opening doesn't freeze UI
        threading.Thread(target=self._open, daemon=True).start()

    def _open(self):
        try:
            cap = cv2.VideoCapture(self.url, cv2.CAP_FFMPEG)
            if not cap.isOpened():
                self._set_status(
                    "Could not connect to stream.", color="#ff6b9d"
                )
                return
            self.cap = cap
            self.running = True
            self.top.after(0, lambda: self._set_status(
                "Connected", color=ACCENT
            ))
            self.top.after(0, self._render_loop)
        except Exception as exc:
            self._set_status(f"Error: {exc}", color="#ff6b9d")

    def _set_status(self, text, color=TEXT_DIM):
        def apply():
            try:
                self.status_label.configure(text=text, fg=color)
            except tk.TclError:
                pass
        self.top.after(0, apply)

def _render_loop(self):

    if not self.running:
        return

    if self.cap is None:
        if self._reconnect():
            self._set_status("Connected", color="#00cc66")
        else:
            self._set_status(
                "Camera Offline - retrying...",
                color="#ff6666"
            )
            self._after_id = self.top.after(
                5000,
                self._render_loop
            )
            return

    try:
        ret, frame = self.cap.read()
    except Exception:
        ret = False

    if not ret:

        self._set_status(
            "Stream dropped - reconnecting...",
            color="#ffcc66"
        )

        if self._reconnect():

            self._set_status(
                "Connected",
                color="#00cc66"
            )

            self._after_id = self.top.after(
                100,
                self._render_loop
            )

        else:

            self._set_status(
                "Camera Offline - retrying...",
                color="#ff6666"
            )

            self._after_id = self.top.after(
                5000,
                self._render_loop
            )

        return

    # Resize down to PREVIEW_MAX while keeping aspect ratio
    h, w = frame.shape[:2]

    scale = min(
        PREVIEW_MAX / w,
        PREVIEW_MAX / h,
        1.0
    )

    new_w = int(w * scale)
    new_h = int(h * scale)

    resized = cv2.resize(
        frame,
        (new_w, new_h)
    )

    rgb = cv2.cvtColor(
        resized,
        cv2.COLOR_BGR2RGB
    )

    try:
        pil_img = Image.fromarray(rgb)
        self.tk_img = ImageTk.PhotoImage(pil_img)
        self.image_label.configure(image=self.tk_img)

    except (tk.TclError, RuntimeError):
        return

    self._after_id = self.top.after(
        66,
        self._render_loop
    )
    def close(self):
        self.running = False
        if self._after_id is not None:
            try: self.top.after_cancel(self._after_id)
            except tk.TclError: pass
        if self.cap is not None:
            try: self.cap.release()
            except Exception: pass
            self.cap = None
        try: self.top.destroy()
        except tk.TclError: pass
