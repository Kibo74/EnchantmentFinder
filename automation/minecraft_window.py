
import ctypes
from ctypes import wintypes
from pathlib import Path


user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

PROCESS_QUERY_LIMITED_INFORMATION = 0x1000

# Windows API declarations
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.OpenProcess.argtypes = [
    wintypes.DWORD,
    wintypes.BOOL,
    wintypes.DWORD
]

kernel32.CloseHandle.argtypes = [wintypes.HANDLE]

kernel32.QueryFullProcessImageNameW.argtypes = [
    wintypes.HANDLE,
    wintypes.DWORD,
    wintypes.LPWSTR,
    ctypes.POINTER(wintypes.DWORD)
]

user32.GetWindowThreadProcessId.argtypes = [
    wintypes.HWND,
    ctypes.POINTER(wintypes.DWORD)
]

user32.GetClientRect.argtypes = [
    wintypes.HWND,
    ctypes.POINTER(wintypes.RECT)
]

user32.ClientToScreen.argtypes = [
    wintypes.HWND,
    ctypes.POINTER(wintypes.POINT)
]


def get_process_name(hwnd):
    process_id = wintypes.DWORD()

    user32.GetWindowThreadProcessId(
        hwnd,
        ctypes.byref(process_id)
    )

    if not process_id.value:
        return None

    process = kernel32.OpenProcess(
        PROCESS_QUERY_LIMITED_INFORMATION,
        False,
        process_id.value
    )

    if not process:
        return None

    try:
        buffer = ctypes.create_unicode_buffer(1024)
        size = wintypes.DWORD(len(buffer))

        success = kernel32.QueryFullProcessImageNameW(
            process,
            0,
            buffer,
            ctypes.byref(size)
        )

        if success:
            return Path(buffer.value).name.lower()

        return None

    finally:
        kernel32.CloseHandle(process)

dwmapi = ctypes.windll.dwmapi

DWMWA_EXTENDED_FRAME_BOUNDS = 9

dwmapi.DwmGetWindowAttribute.argtypes = [
    wintypes.HWND,
    wintypes.DWORD,
    ctypes.c_void_p,
    wintypes.DWORD
]

dwmapi.DwmGetWindowAttribute.restype = ctypes.c_long

def get_window_rect(hwnd):
    rect = wintypes.RECT()

    result = dwmapi.DwmGetWindowAttribute(
        hwnd,
        DWMWA_EXTENDED_FRAME_BOUNDS,
        ctypes.byref(rect),
        ctypes.sizeof(rect)
    )

    if result != 0:
        raise ctypes.WinError()

    return {
        "left": rect.left,
        "top": rect.top,
        "width": rect.right - rect.left,
        "height": rect.bottom - rect.top
    }
def activate_minecraft_window(hwnd):
    SW_RESTORE = 9

    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, SW_RESTORE)

    user32.SetForegroundWindow(hwnd)

    return user32.GetForegroundWindow() == hwnd

def find_minecraft_window():
    windows = []

    @ctypes.WINFUNCTYPE(
        wintypes.BOOL,
        wintypes.HWND,
        wintypes.LPARAM
    )
    def enum_callback(hwnd, _):

        if not user32.IsWindowVisible(hwnd):
            return True

        process_name = get_process_name(hwnd)

        if process_name != "javaw.exe":
            return True

        title_length = user32.GetWindowTextLengthW(hwnd)

        title_buffer = ctypes.create_unicode_buffer(
            title_length + 1
        )

        user32.GetWindowTextW(
            hwnd,
            title_buffer,
            title_length + 1
        )

        title = title_buffer.value

        rect = get_window_rect(hwnd)

        if rect is None:
            return True

        windows.append({
            "hwnd": hwnd,
            "title": title,
            "rect": rect,
            "area": rect["width"] * rect["height"],
            "is_minecraft": "minecraft" in title.lower()
        })

        return True

    user32.EnumWindows(enum_callback, 0)

    if not windows:
        raise RuntimeError(
            "No visible Java window was found. "
            "Make sure Minecraft Java Edition is running."
        )

    # Prefer a Java window with Minecraft in its title.
    minecraft_windows = [
        window for window in windows
        if window["is_minecraft"]
    ]

    candidates = minecraft_windows if minecraft_windows else windows

    return max(candidates, key=lambda window: window["area"])
