import ctypes
try:
    ctypes.windll.user32.SetProcessDpiAwarenessContext(
        ctypes.c_void_p(-4)  # PER_MONITOR_AWARE_V2
    )
except (AttributeError, OSError):
    pass

import customtkinter as ctk
import json
import queue
import threading
import keyboard
import sys
import shutil


from automation.scanner import VillagerScanner
from automation.mouse import move_to
from pathlib import Path
from gui.region_selector import RegionSelector
from automation.minecraft_window import (
    find_minecraft_window,
    activate_minecraft_window
)






if getattr(sys, "frozen", False):
    APP_DIR = Path(sys.executable).resolve().parent
    DEFAULT_SETTINGS = Path(sys._MEIPASS) / "config" / "settings.json"
    ASSET_DIR = Path(sys._MEIPASS) / "assets"
else:
    APP_DIR = Path(__file__).resolve().parent
    DEFAULT_SETTINGS = APP_DIR / "config" / "settings.json"
    ASSET_DIR = APP_DIR / "assets"

SETTINGS_PATH = APP_DIR / "config" / "settings.json"

if not SETTINGS_PATH.exists():
    SETTINGS_PATH.parent.mkdir(parents=True, exist_ok=True)

    if DEFAULT_SETTINGS.exists():
        shutil.copy2(DEFAULT_SETTINGS, SETTINGS_PATH)

class ScannerApp(ctk.CTk):

    def __init__(self):
        super().__init__()
        self.iconbitmap(str(ASSET_DIR / "icon.ico"))

        self.title("Villager Enchantment Scanner")
        self.geometry("700x800")
        self.minsize(600, 700)

        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        with open(SETTINGS_PATH, "r") as file:
            self.config_data = json.load(file)

        self.scanner = None
        self.scanner_thread = None

        self.message_queue = queue.Queue()
        self.hotkeys = []


        self.create_ui()

        self.register_region_hotkeys()
        self.register_hotkeys()

        self.protocol(
            "WM_DELETE_WINDOW",
            self.on_close
        )
        self.process_queue()

    def register_hotkeys(self):

        # F8 - Start
        self.hotkeys.append(
            keyboard.add_hotkey(
                "f8",
                lambda: self.message_queue.put(("command", "start"))
            )
        )

        # F9 - Pause / Resume
        self.hotkeys.append(
            keyboard.add_hotkey(
                "f9",
                lambda: self.message_queue.put(("command", "toggle_pause"))
            )
        )

        # F10 - Stop
        self.hotkeys.append(
            keyboard.add_hotkey(
                "f10",
                self.request_stop_from_hotkey
            )
        )



    def register_region_hotkeys(self):
        shortcuts = {
            "ctrl+shift+1": "first.text",
            "ctrl+shift+2": "first.pixel",
            "ctrl+shift+3": "second.text",
            "ctrl+shift+4": "second.pixel"
        }

        for shortcut, region_key in shortcuts.items():
            hotkey = keyboard.add_hotkey(
                shortcut,
                lambda key=region_key: self.message_queue.put(
                    ("command", f"select_region:{key}")
                )
            )

            self.hotkeys.append(hotkey)

    def request_stop_from_hotkey(self):
        # Signal the scanner immediately from the keyboard callback.
        if self.scanner:
            self.scanner.stop()

        # Update GUI controls on the GUI thread.
        self.message_queue.put(("command", "stop_ui"))


    def on_close(self):

        if self.scanner:
            self.scanner.stop()

        for hotkey in self.hotkeys:
            keyboard.remove_hotkey(hotkey)

        self.destroy()

    def restore_main_window(self):
        self.deiconify()

        if getattr(self, "was_maximized", False):
            self.state("zoomed")
        else:
            self.state("normal")

        self.lift()

    def create_ui(self):

        # Header
        title = ctk.CTkLabel(
            self,
            text="Enchantment Finder",
            font=("Segoe UI", 25, "bold")
        )
        title.pack(pady=(25, 5))

        subtitle = ctk.CTkLabel(
            self,
            text="Minecraft Easy Villagers automation",
            text_color="gray"
        )
        subtitle.pack(pady=(0, 20))

        # Target enchantments
        targets_frame = ctk.CTkFrame(self)
        targets_frame.pack(fill="x", padx=25, pady=10)

        ctk.CTkLabel(
            targets_frame,
            text="Target enchantments",
            font=("Segoe UI", 16, "bold")
        ).pack(anchor="w", padx=15, pady=(12, 5))

        self.targets_entry = ctk.CTkEntry(
            targets_frame,
            placeholder_text="Sharpness V, Mending, Efficiency V",
            height=38
        )
        self.targets_entry.pack(fill="x", padx=15, pady=(5, 15))



        # Starting mouse positions
        position_frame = ctk.CTkFrame(self)
        position_frame.pack(fill="x", padx=25, pady=10)

        ctk.CTkLabel(
            position_frame,
            text="Starting mouse positions",
            font=("Segoe UI", 16, "bold")
        ).pack(anchor="w", padx=15, pady=(12, 8))

        self.position_labels = {}

        for row_key, display_name in [
            ("first", "First enchantment"),
            ("second", "Second enchantment")
        ]:
            row = ctk.CTkFrame(
                position_frame,
                fg_color="transparent"
            )
            row.pack(fill="x", padx=15, pady=5)

            ctk.CTkLabel(
                row,
                text=display_name,
                anchor="w"
            ).pack(side="left", fill="x", expand=True)

            position_label = ctk.CTkLabel(
                row,
                text=self.get_position_text(row_key),
                text_color="gray",
                width=150
            )
            position_label.pack(side="left", padx=8)

            self.position_labels[row_key] = position_label

            ctk.CTkButton(
                row,
                text="Select position",
                width=130,
                command=lambda key=row_key: self.select_start_position(key)
            ).pack(side="right")



        # Detection areas
        detection_frame = ctk.CTkFrame(self)
        detection_frame.pack(fill="x", padx=25, pady=10)

        ctk.CTkLabel(
            detection_frame,
            text="Detection areas",
            font=("Segoe UI", 16, "bold")
        ).pack(anchor="w", padx=15, pady=(12, 8))

        self.region_labels = {}

        region_names = {
            "first.text": "First enchantment - Text",
            "first.pixel": "First enchantment - Pixel",
            "second.text": "Second enchantment - Text",
            "second.pixel": "Second enchantment - Pixel"
        }

        region_shortcuts = {
            "first.text": "Ctrl+Shift+1",
            "first.pixel": "Ctrl+Shift+2",
            "second.text": "Ctrl+Shift+3",
            "second.pixel": "Ctrl+Shift+4"
        }

        for region_key, display_name in region_names.items():
            row = ctk.CTkFrame(
                detection_frame,
                fg_color="transparent"
            )
            row.pack(fill="x", padx=15, pady=5)

            label = ctk.CTkLabel(
                row,
                text=display_name,
                anchor="w"
            )
            label.pack(side="left", fill="x", expand=True)

            coordinates_label = ctk.CTkLabel(
                row,
                text="",
                text_color="gray",
                width=150
            )
            coordinates_label.pack(side="left", padx=8)

            self.region_labels[region_key] = coordinates_label

            select_button = ctk.CTkButton(
                row,
                text=f"Select ({region_shortcuts[region_key]})",
                width=160,
                command=lambda key=region_key: self.select_region(key)
            )
            select_button.pack(side="right")

            preview_button = ctk.CTkButton(
                row,
                text="Preview",
                width=90,
                fg_color="transparent",
                border_width=1,
                command=lambda key=region_key: self.preview_region(key)
            )
            preview_button.pack(side="right", padx=(5, 12))

        self.refresh_region_labels()


        # Status
        self.status_label = ctk.CTkLabel(
            self,
            text="Status: Idle",
            font=("Segoe UI", 16, "bold")
        )
        self.status_label.pack(pady=15)

        # Controls
        controls = ctk.CTkFrame(self, fg_color="transparent")
        controls.pack(fill="x", padx=25)

        self.start_button = ctk.CTkButton(
            controls,
            text="Start (F8)",
            command=self.start_scanning
        )
        self.start_button.pack(
            side="left", expand=True, fill="x", padx=4
        )

        self.pause_button = ctk.CTkButton(
            controls,
            text="Pause  (F9)",
            command=self.pause_scanning,
            state="disabled"
        )
        self.pause_button.pack(
            side="left", expand=True, fill="x", padx=4
        )

        self.resume_button = ctk.CTkButton(
            controls,
            text="Resume  (F9)",
            command=self.resume_scanning,
            state="disabled"
        )
        self.resume_button.pack(
            side="left", expand=True, fill="x", padx=4
        )

        self.stop_button = ctk.CTkButton(
            controls,
            text="Stop  (F10)",
            command=self.stop_scanning,
            fg_color="#B83232",
            hover_color="#8F2525",
            state="disabled"
        )
        self.stop_button.pack(
            side="left", expand=True, fill="x", padx=4
        )

        # Activity log
        ctk.CTkLabel(
            self,
            text="Activity log",
            font=("Segoe UI", 16, "bold")
        ).pack(anchor="w", padx=30, pady=(25, 5))

        self.log_box = ctk.CTkTextbox(
            self,
            height=200,
            font=("Consolas", 12)
        )
        self.log_box.pack(
            fill="both", expand=True, padx=25, pady=(0, 20)
        )

    # Thread-safe communication with GUI

    def log(self, message):
        self.message_queue.put(("log", message))

    def set_status(self, status):
        self.message_queue.put(("status", status))

    def process_queue(self):

        try:
            while True:
                message_type, message = self.message_queue.get_nowait()

                if message_type == "log":

                    self.log_box.insert("end", message + "\n")
                    self.log_box.see("end")

                elif message_type == "status":

                    self.status_label.configure(
                        text=f"Status: {message}"
                    )

                    if message in (
                        "Stopped",
                        "Target found",
                        "Error",
                        "Finished"
                    ):
                        self.start_button.configure(state="normal")
                        self.pause_button.configure(state="disabled")
                        self.resume_button.configure(state="disabled")
                        self.stop_button.configure(state="disabled")

                elif message_type == "command":

                    if message == "start":
                        self.start_scanning()

                    elif message == "toggle_pause":

                        if (
                            self.scanner
                            and self.scanner_thread
                            and self.scanner_thread.is_alive()
                        ):
                            if self.scanner.pause_event.is_set():
                                self.resume_scanning()
                            else:
                                self.pause_scanning()

                    elif message == "stop":
                        self.stop_scanning()

                    elif message.startswith("select_region:"):
                        region_key = message.split(":", 1)[1]
                        self.select_region(region_key)
                    elif message == "stop_ui":
                        self.stop_scanning()

        except queue.Empty:
            pass

        self.after(100, self.process_queue)





    def preview_region(self, region_key):
        from PIL import Image, ImageTk

        section, region_type = region_key.split(".")

        preview_path = (
            APP_DIR
            / "previews"
            / f"{section}_{region_type}.png"
        )

        if not preview_path.exists():
            self.log(
                f"No preview available for {section} {region_type}. "
                "Select the region first."
            )
            return

        try:
            image = Image.open(preview_path)

            original_width, original_height = image.size

            # Enlarge small pixel regions for easier inspection.
            scale = min(
                1000 / original_width,
                600 / original_height
            )

            if original_width < 100 or original_height < 100:
                scale = min(scale, 15)

            new_size = (
                max(1, int(original_width * scale)),
                max(1, int(original_height * scale))
            )

            image = image.resize(
                new_size,
                Image.Resampling.NEAREST
            )

            preview = ctk.CTkToplevel(self)
            preview.title(f"Preview - {section} {region_type}")
            preview.geometry(
                f"{new_size[0] + 30}x{new_size[1] + 90}"
            )
            preview.attributes("-topmost", True)

            ctk.CTkLabel(
                preview,
                text=(
                    f"{section.title()} {region_type.title()} "
                    f"({original_width} × {original_height})"
                ),
                font=("Segoe UI", 15, "bold")
            ).pack(pady=10)

            photo = ImageTk.PhotoImage(image)

            image_label = ctk.CTkLabel(
                preview,
                text="",
                image=photo
            )
            image_label.pack(padx=10, pady=5)
            image_label.image = photo

        except Exception as e:
            self.log(f"Preview error: {e}")



    def refresh_region_labels(self):
        for key, label in self.region_labels.items():
            section, region_type = key.split(".")

            region = self.config_data["regions"][section][region_type]

            label.configure(
                text=(
                    f"{region['width']} × {region['height']} "
                    f"({region['left']}, {region['top']})"
                )
            )

    def save_settings(self):
        with open(SETTINGS_PATH, "w") as file:
            json.dump(self.config_data, file, indent=4)



    def open_minecraft_selector(self, mode, callback, position_key=None, preview_name=None):
        if self.scanner_thread and self.scanner_thread.is_alive():
            self.log("Stop scanning before selecting.")
            return

        try:
            minecraft = find_minecraft_window()


            capture_rect = minecraft["rect"]
            hwnd = minecraft["hwnd"]

            self.log(
                f"Found Minecraft: {minecraft['title']} "
                f"({capture_rect['width']} × {capture_rect['height']})"
            )

        except Exception as e:
            self.log(f"Selection error: {e}")
            return


        self.was_maximized = self.state() == "zoomed"
        self.withdraw()

        def activate_minecraft():
            try:
               user32 = ctypes.windll.user32

               # Restore Minecraft only if it is minimized.
               if user32.IsIconic(hwnd):
                   user32.ShowWindow(hwnd, 9)  # SW_RESTORE

               # Bring Minecraft to the foreground without changing its size.
               user32.SetForegroundWindow(hwnd)

               # Move to the appropriate trade position.
               if position_key is not None:
                   pos = self.config_data["start_positions"][position_key]
                   move_to(pos["x"], pos["y"])

               # Give Minecraft time to display the enchantment tooltip.
               self.after(50, show_selector)

            except Exception as e:
               self.restore_main_window()
               self.log(f"Selection error: {e}")

        def show_selector():
            try:
                RegionSelector(
                    self,
                    callback,
                    capture_rect=capture_rect,
                    mode=mode,
                    cancel_callback=self.restore_main_window,
                    preview_path=(APP_DIR / "previews" / f"{preview_name}.png" if preview_name else None)
                )
            except Exception as e:
                self.restore_main_window()
                self.log(f"Selection error: {e}")

        self.after(200, activate_minecraft)


    def select_region(self, region_key):
        section, region_type = region_key.split(".")

        self.open_minecraft_selector(
            "region",
            lambda region: self.on_region_selected(region_key, region),
            position_key=section,
            preview_name=f"{section}_{region_type}"
        )


    def on_region_selected(self, region_key, region):
        section, region_type = region_key.split(".")

        self.config_data["regions"][section][region_type] = region

        self.save_settings()
        self.refresh_region_labels()

        self.restore_main_window()
        self.lift()

        self.log(
            f"Updated {section} {region_type} region: "
            f"{region['width']} × {region['height']} "
            f"at ({region['left']}, {region['top']})"
        )

    def save_settings(self):
        with open(SETTINGS_PATH, "w") as file:
            json.dump(self.config_data, file, indent=4)

    # Scanner controls

    def start_scanning(self):

        if self.scanner_thread and self.scanner_thread.is_alive():
            return

        targets = self.targets_entry.get().split(",")

        targets = [t.strip() for t in targets if t.strip()]

        if not targets:
            self.log("Please enter at least one target.")
            return


        self.scanner = VillagerScanner(
            self.config_data,
            targets,
            self.log,
            self.set_status
        )

        self.scanner_thread = threading.Thread(
            target=self.scanner.run,
            daemon=True
        )

        self.scanner_thread.start()

        self.start_button.configure(state="disabled")
        self.pause_button.configure(state="normal")
        self.resume_button.configure(state="disabled")
        self.stop_button.configure(state="normal")

    def pause_scanning(self):

        if self.scanner:
            self.scanner.pause()

            self.pause_button.configure(state="disabled")
            self.resume_button.configure(state="normal")

    def resume_scanning(self):

        if self.scanner:
            self.scanner.resume()

            self.pause_button.configure(state="normal")
            self.resume_button.configure(state="disabled")

    def stop_scanning(self):

        if self.scanner:
            self.scanner.stop()

            self.stop_button.configure(state="disabled")
            self.pause_button.configure(state="disabled")
            self.resume_button.configure(state="disabled")


    def get_position_text(self, row_key):
        position = self.config_data["start_positions"][row_key]
        return f"X: {position['x']}    Y: {position['y']}"


    def select_start_position(self, row_key):
        self.open_minecraft_selector(
            "point",
            lambda position: self.on_start_position_selected(
                row_key, position
            )
        )


    def on_start_position_selected(self, row_key, position):
        self.config_data["start_positions"][row_key] = position

        self.save_settings()

        self.position_labels[row_key].configure(
            text=self.get_position_text(row_key)
        )

        self.restore_main_window()

        self.log(
            f"{row_key.title()} starting position updated: "
            f"({position['x']}, {position['y']})"
        )




if __name__ == "__main__":
    app = ScannerApp()
    app.mainloop()