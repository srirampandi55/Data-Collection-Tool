"""
ROI picker window. Usage:
    RoiWindow(parent_root, bay="Bay 1", camera="truck", sample_image_path="...")
"""
import os
import tkinter as tk
from tkinter import ttk, messagebox
from PIL import Image, ImageTk

from services.roi_service import set_roi, get_roi, clear_roi


CANVAS_MAX = 720  # max width or height of the canvas preview


class RoiWindow:

    def __init__(self, parent, bay, camera, sample_image_path,
                 on_close=None):
        self.parent = parent
        self.bay = bay
        self.camera = camera
        self.sample_path = sample_image_path
        self.on_close = on_close

        if not os.path.exists(sample_image_path):
            messagebox.showerror(
                "ROI", f"Sample image not found: {sample_image_path}"
            )
            return

        self.top = tk.Toplevel(parent)
        self.top.title(f"Select ROI - {bay} / {camera}")

        # Load image, scale to canvas
        pil_img = Image.open(sample_image_path)
        self.orig_w, self.orig_h = pil_img.size
        scale = min(CANVAS_MAX / self.orig_w, CANVAS_MAX / self.orig_h, 1.0)
        self.scale = scale
        disp_w = int(self.orig_w * scale)
        disp_h = int(self.orig_h * scale)
        self.tk_img = ImageTk.PhotoImage(
            pil_img.resize((disp_w, disp_h), Image.LANCZOS)
        )

        ttk.Label(
            self.top,
            text=f"Drag a box on the image. {bay} / {camera}",
            font=("Arial", 11, "bold")
        ).pack(pady=5)

        self.canvas = tk.Canvas(
            self.top, width=disp_w, height=disp_h, cursor="cross"
        )
        self.canvas.pack(padx=10, pady=5)
        self.canvas.create_image(0, 0, anchor="nw", image=self.tk_img)

        # Pre-draw any existing ROI
        existing = get_roi(bay, camera)
        if existing:
            x1, y1, x2, y2 = existing
            self.rect = self.canvas.create_rectangle(
                x1 * scale, y1 * scale, x2 * scale, y2 * scale,
                outline="lime", width=2
            )
            self.start = None
        else:
            self.rect = None
            self.start = None

        self.canvas.bind("<ButtonPress-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)

        # Buttons
        btns = ttk.Frame(self.top)
        btns.pack(pady=10)
        ttk.Button(btns, text="Save ROI", width=14,
                  command=self._save).pack(side="left", padx=5)
        ttk.Button(btns, text="Clear ROI", width=14,
                  command=self._clear).pack(side="left", padx=5)
        ttk.Button(btns, text="Cancel", width=14,
                  command=self._cancel).pack(side="left", padx=5)

    def _on_press(self, evt):
        self.start = (evt.x, evt.y)
        if self.rect is not None:
            self.canvas.delete(self.rect)
        self.rect = self.canvas.create_rectangle(
            evt.x, evt.y, evt.x, evt.y, outline="lime", width=2
        )

    def _on_drag(self, evt):
        if self.start is None or self.rect is None:
            return
        x0, y0 = self.start
        self.canvas.coords(self.rect, x0, y0, evt.x, evt.y)

    def _on_release(self, evt):
        pass  # rect is already updated by drag

    def _save(self):
        if self.rect is None:
            messagebox.showwarning("ROI", "Draw a box first.")
            return
        x1, y1, x2, y2 = self.canvas.coords(self.rect)
        # Normalize and unscale to original pixel space
        x1, x2 = sorted([x1, x2])
        y1, y2 = sorted([y1, y2])
        x1 = int(x1 / self.scale)
        x2 = int(x2 / self.scale)
        y1 = int(y1 / self.scale)
        y2 = int(y2 / self.scale)
        if x2 - x1 < 5 or y2 - y1 < 5:
            messagebox.showwarning("ROI", "Box too small.")
            return
        set_roi(self.bay, self.camera, x1, y1, x2, y2)
        messagebox.showinfo(
            "ROI", f"Saved ROI for {self.bay}/{self.camera}: "
                   f"({x1},{y1}) -> ({x2},{y2})"
        )
        self._finish()

    def _clear(self):
        clear_roi(self.bay, self.camera)
        if self.rect is not None:
            self.canvas.delete(self.rect)
            self.rect = None
        messagebox.showinfo("ROI", "Cleared.")

    def _cancel(self):
        self._finish()

    def _finish(self):
        self.top.destroy()
        if self.on_close:
            self.on_close()
