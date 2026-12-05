
import ctypes
import tkinter as tk

import mss
from PIL import Image, ImageEnhance, ImageTk


user32 = ctypes.windll.user32

HWND_TOPMOST = -1
SWP_SHOWWINDOW = 0x0040
GA_ROOT = 2


class RegionSelector:

    def __init__(
        self,
        parent,
        callback,
        capture_rect,
        mode="region",
        cancel_callback=None,
        preview_path=None
    ):
        self.parent = parent
        self.callback = callback
        self.cancel_callback = cancel_callback
        self.mode = mode
        self.capture_rect = capture_rect

        # Capture only the Minecraft client area, before showing the overlay.
        with mss.mss() as sct:
            screenshot = sct.grab(capture_rect)

            self.original_image = Image.frombytes(
                "RGB",
                screenshot.size,
                screenshot.rgb
            )

        display_image = ImageEnhance.Brightness(
            self.original_image
        ).enhance(0.65)

        self.preview_path = preview_path

        self.width, self.height = display_image.size
        self.image = ImageTk.PhotoImage(display_image)

        self.start_x = None
        self.start_y = None
        self.rectangle = None

        self.window = tk.Toplevel(parent)
        self.window.overrideredirect(True)
        self.window.attributes("-topmost", True)

        self.canvas = tk.Canvas(
            self.window,
            width=self.width,
            height=self.height,
            highlightthickness=0,
            cursor="crosshair"
        )

        self.canvas.pack(fill="both", expand=True)

        self.canvas.create_image(
            0, 0,
            image=self.image,
            anchor="nw"
        )

        instruction = (
            "Click to select position  |  ESC to cancel"
            if mode == "point"
            else "Drag to select area  |  ESC to cancel"
        )

        self.canvas.create_rectangle(
            self.width // 2 - 300,
            10,
            self.width // 2 + 300,
            60,
            fill="#202020",
            outline=""
        )

        self.canvas.create_text(
            self.width // 2,
            35,
            text=instruction,
            fill="white",
            font=("Segoe UI", 18, "bold")
        )

        if mode == "point":
            self.canvas.bind(
                "<ButtonPress-1>",
                self.select_point
            )
        else:
            self.canvas.bind(
                "<ButtonPress-1>",
                self.start_selection
            )

            self.canvas.bind(
                "<B1-Motion>",
                self.update_selection
            )

            self.canvas.bind(
                "<ButtonRelease-1>",
                self.finish_selection
            )

        self.window.bind("<Escape>", self.cancel)
        self.window.bind("<Button-3>", self.cancel)

        self.window.update_idletasks()

        # Get the actual top-level HWND, not Tkinter's child HWND.
        child_hwnd = self.window.winfo_id()

        self.window_hwnd = user32.GetAncestor(
            child_hwnd,
            GA_ROOT
        )

        if not self.window_hwnd:
            raise RuntimeError("Could not retrieve selector window handle.")

        # Position the actual top-level overlay.
        success = user32.SetWindowPos(
            self.window_hwnd,
            HWND_TOPMOST,
            capture_rect["left"],
            capture_rect["top"],
            self.width,
            self.height,
            SWP_SHOWWINDOW
        )

        if not success:
            raise ctypes.WinError()

        self.window.focus_force()
        self.window.grab_set()

    def close(self):
        try:
            self.window.grab_release()
        except tk.TclError:
            pass

        self.window.destroy()

    def select_point(self, event):
        position = {
            "x": self.capture_rect["left"] + event.x,
            "y": self.capture_rect["top"] + event.y
        }

        self.close()
        self.callback(position)

    def start_selection(self, event):
        self.start_x = event.x
        self.start_y = event.y

        if self.rectangle:
            self.canvas.delete(self.rectangle)

        self.rectangle = self.canvas.create_rectangle(
            self.start_x,
            self.start_y,
            self.start_x,
            self.start_y,
            outline="#00A8FF",
            width=3
        )

    def update_selection(self, event):
        if self.rectangle is None:
            return

        self.canvas.coords(
            self.rectangle,
            self.start_x,
            self.start_y,
            event.x,
            event.y
        )

    def finish_selection(self, event):
        if self.start_x is None:
            return

        x1 = min(self.start_x, event.x)
        y1 = min(self.start_y, event.y)
        x2 = max(self.start_x, event.x)
        y2 = max(self.start_y, event.y)

        width = x2 - x1
        height = y2 - y1

        if width < 2 or height < 2:
            return

        region = {
            "left": self.capture_rect["left"] + x1,
            "top": self.capture_rect["top"] + y1,
            "width": width,
            "height": height
        }

        # Save the selected area from the original screenshot.
        if self.preview_path:
            try:
                self.preview_path.parent.mkdir(
                    parents=True,
                    exist_ok=True
                )

                cropped_image = self.original_image.crop(
                    (x1, y1, x2, y2)
                )

                cropped_image.save(self.preview_path)

            except Exception as e:
                print(f"Preview save error: {e}")

        self.close()
        self.callback(region)

    def cancel(self, event=None):
        self.close()

        if self.cancel_callback:
            self.cancel_callback()
