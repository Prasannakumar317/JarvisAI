from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import time

from PySide6.QtCore import QObject, Property, QTimer, Signal, Slot

from app.config.defaults import DEFAULTS
from app.database.store import Store
from app.monitoring.sampler import Health, Sampler
from app.tools.platform import Platform
from app.ui.actions import Actions


class Bridge(QObject, Actions):
    metricsChanged = Signal()
    settingsChanged = Signal()
    dataChanged = Signal()
    statusChanged = Signal()
    completed = Signal(object, object, object)
    showWindow = Signal()
    showWidget = Signal()
    audioLevel = Signal(float)
    voiceState = Signal(str)
    levelChanged = Signal()
    previewChanged = Signal()
    confirmationChanged = Signal()
    navigate = Signal(int)
    toast = Signal(str, str)
    hotkeyChanged = Signal(str)

    def __init__(self, data_path: Path, platform=None):
        super().__init__()
        self.store = Store(data_path / "jarvis.sqlite3")
        self.platform = platform or Platform()
        self.pool = ThreadPoolExecutor(4, thread_name_prefix="jarvis")
        self.monitor_pool = ThreadPoolExecutor(1, thread_name_prefix="telemetry")
        self.sampler = Sampler(self.platform)
        self.health = Health()
        self._settings = DEFAULTS | self.store.kv("settings")
        self._metrics = {}
        self._data = {}
        self._status = "Initializing"
        self._message = ""
        self._sampling = False
        self._last_record = 0
        self.completed.connect(self._deliver)
        self.initialize_actions()
        self.clock_timer = QTimer(self)
        self.clock_timer.timeout.connect(self.tick)
        self.clock_timer.start(1000)
        from apscheduler.schedulers.background import BackgroundScheduler
        self.scheduler = BackgroundScheduler(daemon=True)
        self.scheduler.add_job(lambda: self.store.prune(self._settings["retentionDays"]),
                               "interval", hours=12, max_instances=1, coalesce=True)
        self.scheduler.start()
        self.probeMicrophones()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.sample)
        self.timer.start(self.monitor_interval() * 1000)
        self.store.prune(self._settings["retentionDays"])
        self.refresh()
        self.sample()
        self.set_status("Idle", "Assistant ready")

    def submit(self, callback, work, *args, executor=None):
        future = (executor or self.pool).submit(work, *args)

        def finished(result):
            try:
                value = result.result()
            except Exception as exc:
                self.completed.emit(callback, None, exc)
            else:
                self.completed.emit(callback, value, None)

        future.add_done_callback(finished)

    @Slot(object, object, object)
    def _deliver(self, callback, value, error):
        callback(value, error)

    def set_status(self, status, message=""):
        self._status, self._message = status, message
        self.statusChanged.emit()

    @Property("QVariantMap", notify=metricsChanged)
    def metrics(self):
        return self._metrics

    @Property("QVariantMap", notify=settingsChanged)
    def settings(self):
        return self._settings

    @Property("QVariantMap", notify=dataChanged)
    def data(self):
        return self._data

    @Property(str, notify=statusChanged)
    def state(self):
        return self._status

    @Property(str, notify=statusChanged)
    def message(self):
        return self._message

    @Property(float, notify=levelChanged)
    def level(self):
        return self._level

    @Property("QVariantList", notify=levelChanged)
    def wave(self):
        return self._wave

    @Property(str, notify=previewChanged)
    def preview(self):
        return self._preview

    @Property(str, notify=confirmationChanged)
    def approval(self):
        return self._confirmation

    def monitor_interval(self):
        minimum = 5 if self._settings["lowResource"] else 1
        return max(minimum, self._settings["monitorSeconds"])

    def sample(self):
        if not self._sampling:
            self._sampling = True
            self.submit(self._on_sample, self.sampler.sample, executor=self.monitor_pool)

    def _on_sample(self, snapshot, error):
        self._sampling = False
        if error:
            self._metrics = {"error": f"Telemetry unavailable ({type(error).__name__})."}
            self.metricsChanged.emit()
            return
        now = time.time()
        score, factors, alerts = self.health.evaluate(snapshot, self._settings | {"monitorSeconds": self.monitor_interval()}, now)
        self._metrics = snapshot | {"health": score, "factors": factors}
        self.metricsChanged.emit()
        if now - self._last_record >= 60:
            self._last_record = now
            self.store.write("INSERT INTO metrics VALUES (?,?,?,?,?)",
                             (now, snapshot["cpu"], snapshot["ram"], snapshot["disk"], snapshot["battery"]))
        for alert in alerts:
            self.store.notify(alert)
        if alerts:
            self.refresh()

    @Slot()
    def refresh(self):
        self._data.update(
            activity=self.store.rows("SELECT * FROM activity ORDER BY id DESC LIMIT 100"),
            notifications=self.store.rows("SELECT * FROM notifications ORDER BY id DESC LIMIT 100"),
            tasks=self.store.rows("SELECT * FROM tasks ORDER BY done, due IS NULL, due, id DESC LIMIT 150"),
            workflowRuns=self.store.rows("SELECT * FROM workflow_runs ORDER BY id DESC LIMIT 25"),
            permissions=self.store.kv("permission"),
            memories=self.store.kv("memory"),
            workflows=self.store.kv("workflows"),
            messages=self.messages.copy(),
            toolNames=list(self.registry.tools),
        )
        self.dataChanged.emit()

    @Slot()
    def loadApps(self):
        def loaded(apps, error):
            self._data["apps"] = sorted(apps, key=str.casefold) if not error else []
            self.dataChanged.emit()
        self.submit(loaded, self.platform.applications)

    @Slot(str, "QVariant")
    def updateSetting(self, name, value):
        if name not in DEFAULTS:
            return
        expected = type(DEFAULTS[name])
        if type(value) is not expected:
            self.set_status("Error", "The setting has an invalid value type.")
            return
        bounds = {"monitorSeconds": (1, 60), "retentionDays": (1, 3650),
                  "cpuThreshold": (10, 100), "ramThreshold": (10, 100), "diskThreshold": (10, 100),
                  "alertMinutes": (1, 60), "volume": (0, 100), "voiceSpeed": (-10, 10),
                  "micDevice": (-1, 1024)}
        options = {"provider": {"ollama", "openai", "gemini"}, "voiceProvider": {"sapi", "elevenlabs"},
                   "language": {"auto", "en", "te", "hi"}}
        if name in bounds and not bounds[name][0] <= value <= bounds[name][1]:
            self.set_status("Error", f"Enter a value between {bounds[name][0]} and {bounds[name][1]}.")
            return
        if name in options and value not in options[name]:
            self.set_status("Error", "Choose a supported option.")
            return
        if isinstance(value, str) and (len(value) > 1024 or (not value.strip() and name in
                                     {"displayName", "assistantName", "wakePhrase", "model", "whisperModel", "hotkey"})):
            self.set_status("Error", "Enter a valid setting value.")
            return
        if name == "startup":
            try:
                self.platform.startup(value)
            except (RuntimeError, OSError) as error:
                self.set_status("Error", str(error))
                return
        self.store.set("settings", name, value)
        self._settings = self._settings | {name: value}
        if name in {"monitorSeconds", "lowResource"}:
            self.timer.setInterval(self.monitor_interval() * 1000)
        if name == "wakeEnabled" and not value and self.wake_cancel:
            self.wake_cancel.set()
        if name in {"wakeEnabled", "wakeModel", "micDevice", "whisperModel"}:
            self.wake_failed = False
        if name == "hotkey":
            self.hotkeyChanged.emit(value)
        self.settingsChanged.emit()

    @Slot(str, str)
    def saveKey(self, provider, key):
        if provider not in {"openai", "gemini", "elevenlabs"} or not 1 <= len(key) <= 1024:
            return
        def write():
            from app.security.credentials import store_credential
            store_credential(provider, key)
        self.submit(lambda _, error: self.set_status("Error" if error else "Idle",
                    "Credential store unavailable." if error else "Credential saved."), write)

    @Slot()
    def listGeminiModels(self):
        from app.ai.brain import gemini_models

        if self._settings["provider"] != "gemini" or not self.begin("Thinking", "Looking up Gemini models"):
            return
        config = self._settings.copy()

        def loaded(models):
            self._data["geminiModels"] = models
            self.dataChanged.emit()
            return "Choose a Gemini model from the list, then click Test provider."

        self._analysis(config, "Send a model-list request to Gemini using your saved API key?",
                       lambda: gemini_models(config), on_success=loaded)

    @Slot()
    def testProvider(self):
        from app.ai.brain import complete
        if not self.begin("Thinking", "Testing the configured provider"):
            return
        config = self._settings.copy()
        def check():
            complete(config, "Reply with a JSON object containing an acknowledgement.", "Connection test", json_mode=True)
            return f"Connected to {config['provider']} using {config['model']}."

        self._analysis(config, "Send a connection test to " + config["provider"] + "?", check)

    @Slot()
    def backup(self):
        from PySide6.QtWidgets import QFileDialog
        target, _ = QFileDialog.getSaveFileName(None, "Save database backup", "jarvis-backup.sqlite3", "SQLite (*.sqlite3)")
        if target:
            self.submit(lambda _, error: self.set_status("Error" if error else "Idle",
                        str(error) if error else "Backup saved."), self.store.backup, Path(target))

    @Slot(int)
    def showGraph(self, hours):
        import pyqtgraph as pg
        import numpy as np
        from PySide6.QtWidgets import QVBoxLayout, QWidget
        start = time.time() - hours * 3600
        rows = self.store.rows("SELECT * FROM metrics WHERE ts>=? ORDER BY ts", (start,))
        if not rows:
            self.set_status("Error", "No recorded metrics for this time range.")
            return
        if not getattr(self, "graph", None):
            self.graph = QWidget()
            self.graph.setWindowTitle("J.A.R.V.I.S. · Performance history")
            self.graph.resize(900, 480)
            layout = QVBoxLayout(self.graph)
            self.plot = pg.PlotWidget(axisItems={"bottom": pg.DateAxisItem()})
            layout.addWidget(self.plot)
            self.plot.setBackground("#0b1625")
            self.plot.addLegend()
            self.plot.setLabel("left", "Utilization", units="%")
            self.plot.showGrid(x=True, y=True, alpha=.25)
        self.plot.clear()
        timestamps = [row["ts"] for row in rows]
        for key, color in (("cpu", "#00d9ff"), ("ram", "#2979ff"), ("disk", "#ffb547"), ("battery", "#00e5a0")):
            values = np.array([row[key] if row[key] is not None else np.nan for row in rows])
            if np.isfinite(values).any():
                self.plot.plot(timestamps, values, name=key.upper(), pen=pg.mkPen(color, width=2),
                               symbol="o", symbolSize=4, symbolBrush=color)
        self.graph.show()
        self.graph.raise_()

    def close(self):
        self.timer.stop()
        self.clock_timer.stop()
        self.cancel.set()
        if self.wake_cancel:
            self.wake_cancel.set()
        self.scheduler.shutdown(wait=True)
        self.monitor_pool.shutdown(wait=True, cancel_futures=True)
        self.sampler.close()
        self.voice_pool.shutdown(wait=True, cancel_futures=True)
        self.pool.shutdown(wait=True, cancel_futures=True)
