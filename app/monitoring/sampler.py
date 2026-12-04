from collections import deque
from pathlib import Path
import os
import statistics
import time

import psutil


def optional(function):
    try:
        return function()
    except (OSError, RuntimeError, psutil.Error, NotImplementedError, AttributeError):
        return None


class Sampler:
    def __init__(self, platform=None):
        self.platform = platform
        self.previous = None
        self.processes = {}
        self.agent = psutil.Process()
        self.nvml = None
        try:
            import pynvml
            pynvml.nvmlInit()
            self.nvml = pynvml
        except Exception:
            pass

    def close(self):
        if self.nvml:
            optional(self.nvml.nvmlShutdown)

    def gpu(self):
        if not self.nvml:
            return None, None
        try:
            devices = [self.nvml.nvmlDeviceGetHandleByIndex(index)
                       for index in range(self.nvml.nvmlDeviceGetCount())]
            utilization = [self.nvml.nvmlDeviceGetUtilizationRates(device).gpu for device in devices]
            memory = [self.nvml.nvmlDeviceGetMemoryInfo(device).used for device in devices]
            return (max(utilization), sum(memory)) if devices else (None, None)
        except self.nvml.NVMLError:
            return None, None

    def sample(self):
        now = time.monotonic()
        first = self.previous is None
        network = optional(psutil.net_io_counters)
        disk_io = optional(psutil.disk_io_counters)
        rates = dict(upload=None, download=None, diskRead=None, diskWrite=None)
        if self.previous:
            before, previous_network, previous_disk = self.previous
            elapsed = max(now - before, 0.001)
            for name, current, previous, field in (
                ("upload", network, previous_network, "bytes_sent"),
                ("download", network, previous_network, "bytes_recv"),
                ("diskRead", disk_io, previous_disk, "read_bytes"),
                ("diskWrite", disk_io, previous_disk, "write_bytes"),
            ):
                if current and previous:
                    rates[name] = max(0, (getattr(current, field) - getattr(previous, field)) / elapsed)
        self.previous = now, network, disk_io
        memory = psutil.virtual_memory()
        disk = psutil.disk_usage(Path.home().anchor or os.sep)
        battery = optional(psutil.sensors_battery)
        frequency = optional(psutil.cpu_freq)
        temperatures = optional(lambda: psutil.sensors_temperatures()) or {}
        readings = [entry.current for entries in temperatures.values() for entry in entries
                    if entry.current is not None]
        cores = psutil.cpu_percent(interval=.1 if first else None, percpu=True)
        gpu, vram = self.gpu()
        rows = []
        active = {}
        fields = ["pid", "name", "status", "exe", "memory_info", "create_time"]
        for proc in psutil.process_iter():
            try:
                item = proc.as_dict(attrs=fields)
                identity = (proc.pid, item["create_time"])
                cached = self.processes.get(identity, proc)
                active[identity] = cached
                item["cpu"] = cached.cpu_percent()
                info = item.pop("memory_info")
                item["ram"] = info.rss if info else None
                rows.append(item)
            except (psutil.Error, OSError):
                continue
        self.processes = active
        rows.sort(key=lambda row: (row["cpu"], row["ram"] or 0), reverse=True)
        windows = optional(self.platform.active_apps) if self.platform and self.platform.windows else None
        return dict(cpu=round(sum(cores) / max(len(cores), 1), 1), cores=cores,
                    frequency=frequency.current if frequency else None, ram=memory.percent,
                    ramUsed=memory.used, ramTotal=memory.total, swap=psutil.swap_memory().percent,
                    disk=disk.percent, diskFree=disk.free, diskTotal=disk.total,
                    battery=battery.percent if battery else None,
                    charging=battery.power_plugged if battery else None,
                    gpu=gpu, vram=vram, temperature=max(readings) if readings else None,
                    uptime=max(0, time.time() - psutil.boot_time()), processes=rows, windows=windows,
                    agentRam=self.agent.memory_info().rss, agentCpu=self.agent.cpu_percent(), **rates)


class Health:
    def __init__(self):
        self.samples = deque(maxlen=5400)
        self.last_alert = {}
        self.hung_since = {}

    def evaluate(self, sample, config, now):
        if self.samples and now - self.samples[-1][0] > config["monitorSeconds"] * 3:
            self.samples.clear()
        self.samples.append((now, {k: sample[k] for k in ("cpu", "ram", "disk", "battery", "temperature")}))
        duration = config["alertMinutes"] * 60
        recent = [(ts, values) for ts, values in self.samples if now - ts <= duration + config["monitorSeconds"] * 2]
        factors, alerts = [], []
        penalties = 0
        for key in ("cpu", "ram", "disk"):
            threshold = config[f"{key}Threshold"]
            mean = sum(values[key] for _, values in recent) / len(recent)
            penalty = min(25, max(0, round((mean - threshold + 10) * 1.25)))
            penalties += penalty
            factors.append(f"{key.upper()} {mean:.0f}% average · −{penalty} points")
            if recent[-1][0] - recent[0][0] >= duration and mean >= threshold:
                recommendation = {"cpu": "Review CPU usage in Processes.",
                                  "ram": "Review the largest memory consumers in Processes.",
                                  "disk": "Review large files in approved folders."}[key]
                self._alert(alerts, key, now, f"{key.upper()} averaged {mean:.0f}%. {recommendation}")
        baseline = [values for ts, values in self.samples if duration * 2 <= now - ts <= duration * 8]
        if len(baseline) >= 30 and recent[-1][0] - recent[0][0] >= duration:
            for key in ("cpu", "ram"):
                baseline_values = [sample[key] for sample in baseline]
                center, spread = statistics.mean(baseline_values), statistics.pstdev(baseline_values)
                current = statistics.mean(values[key] for _, values in recent)
                if current - center >= max(15, 3 * spread):
                    self._alert(alerts, f"baseline-{key}", now,
                                f"{key.upper()} averaged {current:.0f}%, above the recent {center:.0f}% baseline.")
        first_battery = recent[0][1]["battery"]
        battery = sample["battery"]
        if first_battery is not None and battery is not None and sample["charging"] is False:
            if recent[-1][0] - recent[0][0] >= duration and first_battery - battery >= 8:
                self._alert(alerts, "battery", now, "Battery fell at least 8 percentage points in the monitoring window.")
        if sample["temperature"] is not None and sample["temperature"] >= 90:
            if recent[-1][0] - recent[0][0] >= duration and all(
                values["temperature"] is not None and values["temperature"] >= 90 for _, values in recent
            ):
                self._alert(alerts, "temperature", now, "An available temperature sensor stayed above 90 °C.")
        hung = [window for window in sample.get("windows") or [] if window["hung"]]
        self.hung_since = {window["hwnd"]: self.hung_since.get(window["hwnd"], now) for window in hung}
        sustained_hung = sum(now - since >= duration for since in self.hung_since.values())
        if sustained_hung:
            penalties += 10
            factors.append(f"{sustained_hung} unresponsive windows · −10 points")
            self._alert(alerts, "hung", now, "Review unresponsive application windows before attempting closure.")
        return max(0, 100 - penalties), factors, alerts

    def _alert(self, alerts, key, now, message):
        if now - self.last_alert.get(key, float("-inf")) >= 900:
            alerts.append(message)
            self.last_alert[key] = now
