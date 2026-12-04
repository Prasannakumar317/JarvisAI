from pathlib import Path
import os
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QUICK_BACKEND", "software")

from PySide6.QtCore import QUrl
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from shiboken6 import delete

from app.ui.bridge import Bridge


def pump_until(predicate, timeout=4):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        QTest.qWait(15)
        if predicate():
            return
    raise AssertionError("Desktop event did not complete")


def test_desktop_pages_commands_reminders_and_workflow(tmp_path):
    app = QApplication.instance() or QApplication([])
    backend = Bridge(tmp_path)
    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("backend", backend)
    engine.rootContext().setContextProperty("trayAvailable", False)
    engine.load(QUrl.fromLocalFile(str(Path(__file__).parents[1] / "app/ui/Main.qml")))
    assert engine.rootObjects()
    window = engine.rootObjects()[0]
    try:
        pump_until(lambda: "cpu" in backend.metrics)
        for page in range(13):
            assert window.setProperty("page", page)
            QTest.qWait(45)
        window.setProperty("page", 1)
        backend.send("Remind me to stretch in 1 minute")
        pump_until(lambda: not backend.active)
        assert any("Reminder stored" in row["text"] for row in backend.messages)
        backend.store.write("UPDATE tasks SET due=? WHERE title=?", (time.time() - 1, "stretch"))
        pump_until(lambda: any("Reminder: stretch" in row["text"] for row in backend.data["notifications"]))
        backend.permission("windows", True)
        backend.tool("lock", {})
        pump_until(lambda: bool(backend.approval))
        backend.answer(False)
        assert not backend.active and backend.data["activity"][0]["result"] == "cancelled"

        backend.saveWorkflow('{"name":"A","steps":[{"tool":"notification","arguments":{"text":"Ran successfully"}}]}')
        backend.runWorkflow("A", True)
        assert "Ran successfully" in backend.data["workflowPreview"]
        backend.runWorkflow("A", False)
        pump_until(lambda: not backend.active)
        assert backend.data["workflowRuns"][0]["result"] == "completed"
        assert backend.data["notifications"][0]["text"] == "Ran successfully"

        backend.saveWorkflow('{"name":"Wait","steps":[{"delay":30}]}')
        backend.runWorkflow("Wait", False)
        backend.stop()
        pump_until(lambda: not backend.active)
        assert backend.state == "Sleeping"
        assert backend.data["workflowRuns"][0]["result"] == "stopped"
    finally:
        backend.close()
        delete(engine)
        app.processEvents()


def test_voice_dispatch_changes_states_and_speaks(tmp_path):
    import threading

    class Voice:
        def __init__(self):
            self.spoken = threading.Event()

        def listen(self, config, cancel, level, transition, wake):
            assert not wake
            level(.35)
            transition("Processing")
            return "Show system status"

        def speak(self, text, config, cancel, level):
            assert "CPU" in text and "RAM" in text
            self.spoken.set()

    app = QApplication.instance() or QApplication([])
    backend = Bridge(tmp_path)
    backend.voice = Voice()
    states = []
    backend.statusChanged.connect(lambda: states.append(backend.state))
    try:
        pump_until(lambda: "cpu" in backend.metrics)
        backend.listen()
        assert backend.state == "Error"
        backend.permission("microphone", True)
        backend.listen()
        pump_until(lambda: backend.voice.spoken.is_set() and not backend.active)
        for state in ("Listening", "Processing", "Thinking", "Executing", "Speaking", "Idle"):
            assert state in states
        assert backend.messages[-1]["role"] == "J.A.R.V.I.S."
    finally:
        backend.close()
        app.processEvents()


def test_voice_model_setup_persists_download_path(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    backend = Bridge(tmp_path)
    destination = tmp_path / "models" / "whisper-base"

    def download(model, output_dir):
        assert model == "base"
        assert Path(output_dir) == destination
        return output_dir

    monkeypatch.setattr("faster_whisper.utils.download_model", download)
    try:
        backend.installVoiceModel()
        pump_until(lambda: not backend.active)
        assert backend.store.kv("settings")["whisperModel"] == str(destination.resolve())
        assert backend.settings["whisperModel"] == str(destination.resolve())
    finally:
        backend.close()
        app.processEvents()
