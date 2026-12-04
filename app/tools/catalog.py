from typing import Annotated, Literal
from urllib.parse import urlencode, urlsplit
import time
import webbrowser

from pydantic import Field

from app.security.tools import Inputs, Risk, Tool

Short = Annotated[str, Field(min_length=1, max_length=150)]
PathText = Annotated[str, Field(max_length=1024)]


class App(Inputs):
    name: Short


class Website(Inputs):
    url: Annotated[str, Field(min_length=8, max_length=2000)]


class Query(Inputs):
    query: Short


class Reminder(Inputs):
    title: Short
    minutes: Annotated[int, Field(ge=1, le=525600)]


class Percentage(Inputs):
    percent: Annotated[int, Field(ge=0, le=100)]


class Mute(Inputs):
    muted: bool


class WindowAction(Inputs):
    pid: Annotated[int, Field(gt=4)]
    created: Annotated[float, Field(gt=0)]
    operation: Literal["close", "minimize", "maximize", "focus"]


class Settings(Inputs):
    section: Literal["display", "sound", "power", "network"]


class Power(Inputs):
    operation: Literal["shutdown", "restart", "cancel"]
    seconds: Annotated[int, Field(ge=30, le=86400)] = 60


class Item(Inputs):
    source: PathText = ""
    destination: PathText = ""
    operation: Literal["mkdir", "copy", "move", "rename", "recycle"]


class FileOpen(Inputs):
    path: PathText


class TypeNote(Inputs):
    pid: Annotated[int, Field(gt=4)]
    created: Annotated[float, Field(gt=0)]
    text: Annotated[str, Field(min_length=1, max_length=4000)]


class Notice(Inputs):
    text: Short


def register(registry, store, platform, files, get_metrics):
    def telemetry(_, cancel, deadline):
        snapshot = get_metrics()
        if "cpu" not in snapshot:
            raise ValueError("System telemetry has not been collected yet.")
        battery = snapshot["battery"]
        power = f"{battery:.0f}%" if battery is not None else "unavailable"
        return (f"CPU {snapshot['cpu']:.0f}%, RAM {snapshot['ram']:.0f}%, "
                f"storage {snapshot['disk']:.0f}%, battery {power}. "
                f"Health score: {snapshot['health']}/100. "
                + " ".join(snapshot["factors"]))

    def open_approved_url(url):
        parsed = urlsplit(url)
        approved = store.kv("permission").get("websites", ["duckduckgo.com"])
        if (parsed.scheme != "https" or parsed.hostname not in approved or parsed.username is not None
                or parsed.password is not None or parsed.port not in (None, 443)
                or any(char.isspace() or ord(char) < 32 for char in url) or "\\" in url):
            raise ValueError("Use HTTPS with a hostname listed in Permissions.")
        if not webbrowser.open(url):
            raise RuntimeError("The operating system did not accept the browser request.")
        return f"The browser accepted the request for {parsed.hostname}."

    def reminder(item, cancel, deadline):
        store.write("INSERT INTO tasks(kind,title,due) VALUES ('Reminder',?,?)",
                    (item.title, time.time() + item.minutes * 60))
        return f"Reminder stored for {item.minutes} minutes from now."

    def briefing(_, cancel, deadline):
        status = telemetry(_, cancel, deadline)
        tasks = store.rows("SELECT title,due FROM tasks WHERE done=0 AND due IS NOT NULL ORDER BY due LIMIT 5")
        from datetime import datetime
        return status + (" Upcoming: " + "; ".join(
            datetime.fromtimestamp(item["due"]).strftime("%b %d %H:%M") + " " + item["title"]
            for item in tasks) if tasks else " No upcoming reminders.")

    def focus_timer(item, cancel, deadline):
        store.write("INSERT INTO tasks(kind,title,due) VALUES ('Pomodoro',?,?)",
                    (item.title, time.time() + item.minutes * 60))
        return f"Focus timer stored for {item.minutes} minutes."

    def open_path(item, cancel, deadline):
        import os
        platform.require_windows()
        path = files.check(item.path)
        if not path.is_dir() and path.suffix.casefold() not in {".pdf", ".txt", ".md", ".png", ".jpg", ".csv"}:
            raise ValueError("Use an approved folder or a supported document.")
        os.startfile(str(path))
        return "Windows accepted the request to open the selected path."

    registrations = (
        Tool("system_status", "Read current hardware telemetry", Inputs, telemetry),
        Tool("daily_briefing", "Review system status and upcoming reminders", Inputs, briefing),
        Tool("focus_timer", "Start a local focus timer", Reminder, focus_timer),
        Tool("open_app", "Launch an installed Windows application", App,
             lambda p, c, d: platform.launch(p.name)),
        Tool("open_website", "Open an approved HTTPS website", Website,
             lambda p, c, d: open_approved_url(p.url), Risk.MEDIUM, "web"),
        Tool("web_search", "Send a search query to DuckDuckGo", Query,
             lambda p, c, d: open_approved_url("https://duckduckgo.com/?" + urlencode({"q": p.query})), Risk.HIGH, "web"),
        Tool("reminder", "Store a local reminder", Reminder, reminder),
        Tool("notification", "Display a local notification", Notice,
             lambda p, c, d: store.notify(p.text) and "Notification stored."),
        Tool("open_path", "Open an approved file or folder", FileOpen, open_path),
        Tool("file_change", "Modify a file or folder in approved locations", Item,
             lambda p, c, d: files.mutate(p.source, p.destination, p.operation, c, d), Risk.MEDIUM, "files"),
        Tool("window", "Change a verified application window", WindowAction,
             lambda p, c, d: platform.window_action(p.pid, p.created, p.operation, c, d),
             Risk.MEDIUM, "windows"),
        Tool("type_note", "Enter the specified text into an empty verified Notepad document", TypeNote,
             lambda p, c, d: platform.type_note(p.pid, p.created, p.text, c), Risk.MEDIUM, "windows"),
        Tool("volume", "Set Windows system volume", Percentage,
             lambda p, c, d: platform.endpoint(percent=p.percent), Risk.MEDIUM, "windows"),
        Tool("mute", "Change Windows mute state", Mute,
             lambda p, c, d: platform.endpoint(muted=p.muted), Risk.MEDIUM, "windows"),
        Tool("brightness", "Change WMI-supported display brightness", Percentage,
             lambda p, c, d: platform.brightness(p.percent), Risk.MEDIUM, "windows"),
        Tool("windows_settings", "Open a Windows Settings page", Settings,
             lambda p, c, d: platform.settings(p.section)),
        Tool("lock", "Lock the workstation", Inputs, lambda p, c, d: platform.lock(), Risk.MEDIUM, "windows"),
        Tool("power", "Schedule or abort Windows power actions. Scheduled actions can force applications closed.",
             Power, lambda p, c, d: platform.shutdown(p.operation, p.seconds), Risk.HIGH, "windows"),
    )
    for item in registrations:
        registry.add(item)
