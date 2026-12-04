import os
from pathlib import Path
import subprocess
import sys


class Platform:
    windows = sys.platform == "win32"

    def applications(self):
        if self.windows:
            roots = [Path(os.environ[name]) / "Microsoft/Windows/Start Menu/Programs"
                     for name in ("APPDATA", "PROGRAMDATA") if name in os.environ]
            apps = {p.stem: p for root in roots for p in root.rglob("*.lnk") if p.is_file()}
            for name in ("notepad", "calc", "mspaint", "explorer"):
                path = Path(os.environ["SystemRoot"]) / "System32" / f"{name}.exe"
                if path.is_file():
                    apps[name] = path
            return apps
        return {}

    def launch(self, name):
        apps = self.applications()
        target_name = name.strip().casefold()
        aliases = {"chrome": "google chrome", "edge": "microsoft edge", "vs code": "visual studio code",
                   "calculator": "calc", "file explorer": "explorer", "paint": "mspaint"}
        matches = [path for title, path in apps.items() if title.casefold() == target_name]
        if not matches and target_name in aliases:
            matches = [path for title, path in apps.items() if title.casefold() == aliases[target_name]]
        if not matches:
            raise ValueError("Choose an installed application from the application list.")
        path = matches[0]
        if path.suffix.lower() == ".lnk":
            import pythoncom
            import win32com.client
            pythoncom.CoInitialize()
            try:
                shortcut = win32com.client.Dispatch("WScript.Shell").CreateShortcut(str(path))
                target = Path(shortcut.TargetPath)
                if shortcut.Arguments or target.suffix.lower() != ".exe" or not target.is_file():
                    raise ValueError("This shortcut requires unsupported arguments or has no executable target.")
                path = target
            finally:
                pythoncom.CoUninitialize()
        path = path.resolve(strict=True)
        if not path.is_file() or (self.windows and (str(path).startswith("\\") or path.suffix.casefold() != ".exe")):
            raise ValueError("Choose a locally installed executable.")
        process = subprocess.Popen([str(path)], shell=False)
        return f"Windows accepted the launch of {name} (PID {process.pid})."

    def require_windows(self):
        if not self.windows:
            raise RuntimeError("This operation requires Windows.")

    def windows_list(self):
        self.require_windows()
        import win32gui
        import win32process
        windows = []

        def collect(hwnd, _):
            title = win32gui.GetWindowText(hwnd)
            if title and win32gui.IsWindowVisible(hwnd):
                _, pid = win32process.GetWindowThreadProcessId(hwnd)
                windows.append((hwnd, pid, title))
            return True

        win32gui.EnumWindows(collect, None)
        return windows

    def active_apps(self):
        import ctypes
        from ctypes import wintypes
        import psutil
        check = ctypes.windll.user32.IsHungAppWindow
        check.argtypes = [wintypes.HWND]
        check.restype = wintypes.BOOL
        apps = []
        for handle, pid, _ in self.windows_list():
            try:
                name = psutil.Process(pid).name()
            except psutil.Error:
                continue
            apps.append({"hwnd": str(handle), "name": name, "hung": bool(check(handle))})
        return apps

    def window_action(self, pid, created, operation, cancel, deadline):
        self.require_windows()
        import time
        import psutil
        import win32con
        import win32gui
        import win32process

        protected = {"system", "registry", "smss.exe", "csrss.exe", "wininit.exe", "services.exe",
                     "lsass.exe", "winlogon.exe", "svchost.exe", "explorer.exe", "dwm.exe"}
        process = psutil.Process(pid)
        if (pid <= 4 or pid == os.getpid() or abs(process.create_time() - created) > .01
                or process.name().casefold() in protected or not process.exe()):
            raise ValueError("The process is protected or its identity could not be verified.")
        windows = [hwnd for hwnd, owner, _ in self.windows_list() if owner == pid]
        if len(windows) != 1:
            raise ValueError("The process must have exactly one visible top-level window.")
        hwnd = windows[0]
        if cancel.is_set() or time.monotonic() >= deadline:
            raise RuntimeError("Operation was stopped.")
        if not process.is_running() or win32process.GetWindowThreadProcessId(hwnd)[1] != pid:
            raise ValueError("The window target has changed.")
        if operation == "close":
            win32gui.PostMessage(hwnd, win32con.WM_CLOSE, 0, 0)
            while time.monotonic() < deadline - .1 and not cancel.wait(.1):
                if not win32gui.IsWindow(hwnd) or not process.is_running():
                    return "Verified the application window closed."
            raise RuntimeError("Window remains open. It may be waiting for a save prompt.")
        if operation == "focus":
            win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
            win32gui.SetForegroundWindow(hwnd)
            verified = win32gui.GetForegroundWindow() == hwnd
        elif operation == "minimize":
            win32gui.ShowWindow(hwnd, win32con.SW_MINIMIZE)
            verified = win32gui.IsIconic(hwnd)
        else:
            win32gui.ShowWindow(hwnd, win32con.SW_MAXIMIZE)
            verified = win32gui.GetWindowPlacement(hwnd)[1] == win32con.SW_SHOWMAXIMIZED
        if not verified:
            raise RuntimeError("Windows did not report the requested window state.")
        return f"Verified window action: {operation}."

    def endpoint(self, percent=None, muted=None):
        self.require_windows()
        import pythoncom
        from pycaw.pycaw import AudioUtilities
        pythoncom.CoInitialize()
        try:
            endpoint = AudioUtilities.GetSpeakers().EndpointVolume
            if percent is not None:
                endpoint.SetMasterVolumeLevelScalar(percent / 100, None)
                value = round(endpoint.GetMasterVolumeLevelScalar() * 100)
                if abs(value - percent) > 2:
                    raise RuntimeError("The audio endpoint did not reach the requested volume.")
                return f"Volume verified at {value}%."
            endpoint.SetMute(int(muted), None)
            if bool(endpoint.GetMute()) != muted:
                raise RuntimeError("The audio endpoint did not reach the requested mute state.")
            return "Audio muted." if muted else "Audio unmuted."
        finally:
            pythoncom.CoUninitialize()

    def brightness(self, percent):
        self.require_windows()
        import pythoncom
        import wmi
        pythoncom.CoInitialize()
        try:
            service = wmi.WMI(namespace="wmi")
            controls = service.WmiMonitorBrightnessMethods()
            if len(controls) != 1:
                raise RuntimeError("A single WMI-controlled display is required.")
            controls[0].WmiSetBrightness(Brightness=percent, Timeout=1)
            values = service.WmiMonitorBrightness()
            if not values or abs(values[0].CurrentBrightness - percent) > 5:
                raise RuntimeError("The display did not report the requested brightness.")
            return f"Brightness verified at {values[0].CurrentBrightness}%."
        finally:
            pythoncom.CoUninitialize()

    def shutdown(self, operation, seconds=60):
        self.require_windows()
        program = Path(os.environ["SystemRoot"]) / "System32" / "shutdown.exe"
        args = ["/a"] if operation == "cancel" else [
            "/s" if operation == "shutdown" else "/r", "/t", str(seconds),
            "/c", "Scheduled explicitly through Jarvis. Save your work.",
        ]
        # Windows implies forced app closure for /t greater than zero.
        result = subprocess.run([str(program), *args], capture_output=True, timeout=5,
                                creationflags=subprocess.CREATE_NO_WINDOW)
        if result.returncode != 0:
            raise RuntimeError(f"Windows rejected the power request (code {result.returncode}).")
        return f"Windows accepted the {operation} request."

    def lock(self):
        self.require_windows()
        import ctypes
        if not ctypes.windll.user32.LockWorkStation():
            raise RuntimeError("Windows did not accept the lock request.")
        return "Windows accepted the workstation lock request."

    def settings(self, section):
        self.require_windows()
        os.startfile({"display": "ms-settings:display", "sound": "ms-settings:sound",
                      "power": "ms-settings:powersleep", "network": "ms-settings:network"}[section])
        return f"Windows accepted the request to open {section} settings."

    def startup(self, enabled):
        self.require_windows()
        import winreg
        executable = [sys.executable]
        if not getattr(sys, "frozen", False):
            executable.append(str(Path(__file__).resolve().parents[2] / "main.py"))
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run") as key:
            if enabled:
                winreg.SetValueEx(key, "JarvisAI", 0, winreg.REG_SZ, subprocess.list2cmdline(executable))
            else:
                try:
                    winreg.DeleteValue(key, "JarvisAI")
                except FileNotFoundError:
                    pass

    def type_note(self, pid, created, text, cancel):
        self.require_windows()
        import psutil
        import pythoncom
        import win32gui
        import win32process
        from pywinauto import Desktop

        process = psutil.Process(pid)
        target_path = Path(process.exe()).resolve()
        trusted = [Path(os.environ["SystemRoot"]) / "System32",
                   Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "WindowsApps"]
        if (process.name().casefold() != "notepad.exe" or abs(process.create_time() - created) > .01
                or target_path.name.casefold() != "notepad.exe"
                or not any(target_path.is_relative_to(folder.resolve()) for folder in trusted)):
            raise ValueError("Select a verified Notepad process.")
        windows = [hwnd for hwnd, owner, _ in self.windows_list() if owner == pid]
        if len(windows) != 1:
            raise ValueError("Select a Notepad process with one visible window.")
        hwnd = windows[0]
        pythoncom.CoInitialize()
        try:
            target = Desktop(backend="uia").window(handle=hwnd)
            controls = [item for item in target.descendants(control_type="Edit")
                        if item.is_visible() and item.is_enabled()]
            if len(controls) != 1:
                raise ValueError("The Notepad window must have one accessible edit control.")
            edit = controls[0]
            if cancel.is_set() or not process.is_running() or not win32gui.IsWindow(hwnd):
                raise ValueError("The target application is unavailable.")
            if win32process.GetWindowThreadProcessId(hwnd)[1] != pid or edit.element_info.process_id != pid:
                raise ValueError("The target control's process identity has changed.")
            if not edit.is_editable() or edit.get_value():
                raise ValueError("Use an empty, editable Notepad document.")
            edit.set_edit_text(text)
            if edit.get_value().replace("\r\n", "\n") != text.replace("\r\n", "\n"):
                raise RuntimeError("Notepad's content could not be verified.")
            return "Verified the text in Notepad."
        finally:
            pythoncom.CoUninitialize()
