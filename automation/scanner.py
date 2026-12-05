
import time
import threading

import mss
import numpy as np
import keyboard

from recognition.ocr import read_text
from automation.mouse import move_to

class VillagerScanner:
    def __init__(self, config, targets, log_callback, status_callback):
        self.config = config
        self.targets = [t.strip().lower() for t in targets if t.strip()]

        self.log = log_callback
        self.set_status = status_callback

        self.stop_event = threading.Event()
        self.pause_event = threading.Event()

    def stop(self):
        self.stop_event.set()
        self.pause_event.clear()

    def pause(self):
        self.pause_event.set()
        self.set_status("Paused")

    def resume(self):
        self.pause_event.clear()
        self.set_status("Scanning")

    def wait_if_paused(self):
        while self.pause_event.is_set():
            if self.stop_event.is_set():
                return False
            self.stop_event.wait(0.05)

        return not self.stop_event.is_set()

    def move_to_position(self, row):
        pos = self.config["start_positions"][row]
        move_to(pos["x"], pos["y"])

    def pixel_matches(self, image):
        # MSS returns BGRA.
        if image.shape[2] == 4:
            image = image[:, :, :3]

        target_rgb = self.config["pixel_color"]
        target_bgr = np.array(target_rgb[::-1], dtype=int)

        diff = np.abs(image.astype(int) - target_bgr)
        tolerance = self.config["pixel_tolerance"]

        return np.any(np.all(diff <= tolerance, axis=2))



    def check_region(self, sct, region):
        if self.stop_event.is_set():
            return False

        pixel_region = region["pixel"]
        text_region = region["text"]

        screenshot_pixel = np.array(sct.grab(pixel_region))

        # Keep the pixel-color optimization.
        if not self.pixel_matches(screenshot_pixel):
            return False

        if self.stop_event.is_set():
            return False

        screenshot_text = np.array(sct.grab(text_region))

        detected_text = read_text(
            screenshot_text,
            preprocess=True,
            language="mc"
        )

        self.log(f"Detected: {detected_text}")

        detected_lower = detected_text.strip().lower()

        for target in self.targets:
            if (
                detected_lower == target
                or detected_lower.startswith(target + " ")
            ):
                self.log(f"TARGET FOUND: {target}")
                return True

        return False


    def run(self):
        self.set_status("Scanning")
        self.log("Scanning started")

        regions = self.config["regions"]
        roll_key = self.config["roll_key"]
        roll_delay = self.config["roll_delay"]

        target_found = False

        try:
            with mss.mss() as sct:
                while not self.stop_event.is_set():

                    if not self.wait_if_paused():
                        break

                    # First trade

                    self.move_to_position("first")

                    if self.stop_event.wait(roll_delay):
                        break

                    if self.check_region(sct, regions["first"]):
                        target_found = True
                        break

                    if self.stop_event.is_set():
                        break

                    if not self.wait_if_paused():
                        break

                    # Second trade

                    self.move_to_position("second")

                    if self.stop_event.wait(roll_delay):
                        break

                    if self.check_region(sct, regions["second"]):
                        target_found = True
                        break

                    if self.stop_event.is_set():
                                        break

                    if not self.wait_if_paused():
                        break

                    keyboard.press_and_release(roll_key)

            if self.stop_event.is_set():
                self.log("Scanning stopped")
                self.set_status("Stopped")

            elif target_found:
                self.log("Target found. Scanning finished.")
                self.set_status("Target found")

        except Exception as e:
            self.log(f"ERROR: {e}")
            self.set_status("Error")
