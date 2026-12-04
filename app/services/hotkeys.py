import ctypes
from ctypes import wintypes
import sys

from PySide6.QtCore import QAbstractNativeEventFilter


class Hotkeys(QAbstractNativeEventFilter):
    def __init__(self, show, stop):
        super().__init__()
        self.show, self.stop = show, stop
        self.ids = set()

    def register(self, shortcut):
        if sys.platform != "win32":
            return False
        parts = shortcut.upper().split("+")
        modifiers = {"ALT": 1, "CTRL": 2, "SHIFT": 4, "WIN": 8}
        flag = 0x4000
        if len(parts) < 2 or len(parts[-1]) != 1 or not parts[-1].isascii() or not parts[-1].isalnum():
            raise ValueError("Use a shortcut such as Ctrl+Alt+J.")
        for modifier in parts[:-1]:
            if modifier not in modifiers:
                raise ValueError("Use Ctrl, Alt, Shift or Win modifiers.")
            flag |= modifiers[modifier]
        user = ctypes.windll.user32
        if 2 not in self.ids and user.RegisterHotKey(None, 2, 0x4003, 0x1B):
            self.ids.add(2)
        if 1 in self.ids:
            user.UnregisterHotKey(None, 1)
            self.ids.remove(1)
        if user.RegisterHotKey(None, 1, flag, ord(parts[-1])):
            self.ids.add(1)
        return self.ids == {1, 2}

    def nativeEventFilter(self, event_type, message):
        if sys.platform == "win32" and event_type in (b"windows_generic_MSG", b"windows_dispatcher_MSG"):
            event = wintypes.MSG.from_address(int(message))
            if event.message == 0x0312:
                if event.wParam == 1:
                    self.show()
                    return True, 0
                if event.wParam == 2:
                    self.stop()
                    return True, 0
        return False, 0

    def close(self):
        if sys.platform == "win32":
            for ident in self.ids:
                ctypes.windll.user32.UnregisterHotKey(None, ident)
            self.ids.clear()
