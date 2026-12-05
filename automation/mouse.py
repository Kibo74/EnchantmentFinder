
import ctypes
from ctypes import wintypes


user32 = ctypes.windll.user32


def move_to(x, y):
    success = user32.SetCursorPos(int(x), int(y))

    if not success:
        raise ctypes.WinError()


def position():
    point = wintypes.POINT()

    success = user32.GetCursorPos(ctypes.byref(point))

    if not success:
        raise ctypes.WinError()

    return point.x, point.y
