import threading
import time

import pytest

from app.ai.brain import Brain
from app.automation.workflows import Triggers, Workflow
from app.config.defaults import DEFAULTS
from app.database.store import Store
from app.monitoring.sampler import Health, Sampler
from app.security.tools import Registry, Risk, Tool
from app.services.files import Files
from app.tools.catalog import App, register
from app.voice.engine import Voice


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path / "jarvis.sqlite3")


def test_database_backup_and_retention(store, tmp_path):
    store.set("memory", "language", "Telugu")
    store.log("open_app", "completed")
    store.write("INSERT INTO activity(ts,name,result) VALUES (0,'expired','completed')")
    store.prune(1)
    backup = tmp_path / "backup.sqlite3"
    store.backup(backup)
    restored = Store(backup)
    assert restored.kv("memory") == {"language": "Telugu"}
    assert [row["name"] for row in restored.rows("SELECT name FROM activity")] == ["open_app"]
    with pytest.raises(FileExistsError):
        store.backup(backup)


def test_permission_validation_confirmation_cancel_and_redaction(store):
    actions = []
    registry = Registry(store)
    registry.add(Tool("window", "Close application", App, lambda x, *_: actions.append(x.name) or "Closed.",
                      Risk.MEDIUM, "windows"))
    with pytest.raises(ValueError, match="Invalid tool"):
        registry.propose("window", {"name": "Notepad", "command": "other"})
    proposal = registry.propose("window", {"name": "Notepad"})
    stop = threading.Event()
    assert registry.execute(proposal, stop, True).status == "denied"
    store.set("permission", "windows", True)
    assert registry.execute(proposal, stop).status == "confirmation"
    assert actions == []
    assert registry.execute(proposal, stop, True).status == "completed"
    stop.set()
    assert registry.execute(proposal, stop, True).status == "cancelled"
    assert actions == ["Notepad"]
    assert "Notepad" not in str(store.rows("SELECT * FROM activity"))


def test_deterministic_commands_use_registered_tools(store):
    class Platform:
        def launch(self, name):
            assert name == "Notepad"
            return "Verified launch"

    registry = Registry(store)
    register(registry, store, Platform(), Files(store), lambda: {})
    brain = Brain(registry)
    reply = brain.choose("Please open Notepad.", DEFAULTS, {}, {})
    proposal = registry.propose(reply.tool, reply.arguments)
    assert registry.execute(proposal, threading.Event()).message == "Verified launch"
    reply = brain.choose("Remind me to stretch in 20 minutes", DEFAULTS, {}, {})
    result = registry.execute(registry.propose(reply.tool, reply.arguments), threading.Event())
    assert result.status == "completed"
    task = store.rows("SELECT * FROM tasks")[0]
    assert task["title"] == "stretch"
    assert time.time() + 1195 < task["due"] <= time.time() + 1200


def test_offline_fallback_does_not_contact_cloud(store, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Offline mode tried to open an HTTP client")

    monkeypatch.setattr("app.ai.brain.httpx.Client", forbidden)
    response = Brain(Registry(store)).choose("Tell me about my day", DEFAULTS | {"provider": "openai"}, {}, {})
    assert not response.tool
    assert "unavailable" in response.text


def test_recoverable_tool_failure(store):
    def failure(*_):
        raise OSError("Target is unavailable.")

    registry = Registry(store)
    registry.add(Tool("open_app", "Open", App, failure))
    result = registry.execute(registry.propose("open_app", {"name": "example"}), threading.Event())
    assert result.status == "failed"
    assert result.message == "Target is unavailable."


def test_actual_metrics():
    sampler = Sampler()
    try:
        snapshot = sampler.sample()
        assert snapshot["processes"]
        assert snapshot["cores"]
        for metric in ("cpu", "ram", "disk"):
            assert 0 <= snapshot[metric] <= 100
        assert snapshot["battery"] is None or 0 <= snapshot["battery"] <= 100
        time.sleep(.1)
        updated = sampler.sample()
        assert updated["upload"] is None or updated["upload"] >= 0
    finally:
        sampler.close()


def test_sustained_alert_requires_contiguous_samples():
    health = Health()
    sample = dict(cpu=97, ram=50, disk=40, battery=None, temperature=None, charging=None)
    config = DEFAULTS | {"alertMinutes": 1}
    for stamp in (0, 2, 4, 100, 102):
        _, _, alerts = health.evaluate(sample, config, stamp)
        assert not alerts
    for stamp in range(104, 160, 2):
        _, _, alerts = health.evaluate(sample, config, stamp)
        assert not alerts
    _, _, alerts = health.evaluate(sample, config, 160)
    assert len(alerts) == 1
    assert "CPU" in alerts[0]
    assert not health.evaluate(sample, config, 162)[2]


def test_workflow_validation_dry_run_and_edge_triggers(store):
    registry = Registry(store)
    registry.add(Tool("example", "Open app", App, lambda *_: "Opened.", Risk.MEDIUM))
    workflow = Workflow.model_validate({"name": "Work", "trigger": {"metric": "cpu", "comparison": "above",
                                      "value": 88}, "steps": [{"tool": "example", "arguments": {"name": "Notepad"}}]})
    workflow.validate_tools(registry)
    assert "confirmation required" in workflow.preview(registry)
    assert not store.rows("SELECT * FROM activity")
    triggers = Triggers()
    saved = {"Work": workflow.model_dump()}
    assert not list(triggers.due(saved, {"cpu": 87}, 0))
    assert list(triggers.due(saved, {"cpu": 88}, 1)) == [workflow]
    assert not list(triggers.due(saved, {"cpu": 95}, 2))


def test_file_search_permissions_and_no_overwrite(store, tmp_path):
    root = tmp_path / "approved"
    root.mkdir()
    outside = tmp_path / "outside.txt"
    outside.write_text("external")
    allowed = root / "a.txt"
    allowed.write_text("same")
    duplicate = root / "b.txt"
    duplicate.write_text("same")
    files = Files(store)
    store.set("permission", "folders", [str(root)])
    with pytest.raises(ValueError):
        files.check(str(outside))
    result = files.search(str(root), "", "duplicates", threading.Event(), time.monotonic() + 3)
    assert "1 matches" in result and "a.txt" in result and "b.txt" in result
    with pytest.raises(FileExistsError):
        files.mutate(str(allowed), str(duplicate), "copy")
    assert duplicate.read_text() == "same"


def test_pre_cancelled_voice_does_not_transcribe(monkeypatch):
    import numpy as np

    class Mic:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            pass
        def read(self, count):
            pytest.fail("Cancelled voice session tried to capture audio")

    monkeypatch.setattr("app.voice.engine.microphone", lambda _: Mic())
    cancel = threading.Event()
    cancel.set()
    assert Voice().listen(DEFAULTS, cancel, lambda level: None, lambda state: None) == ""


def test_image_redaction_retains_other_pixels():
    import io
    from PIL import Image
    from app.vision.capture import png

    source = Image.new("RGB", (8, 8), (255, 255, 255))
    decoded = Image.open(io.BytesIO(png(source, "2,2,3,2")))
    assert decoded.getpixel((2, 2)) == (0, 0, 0)
    assert decoded.getpixel((4, 3)) == (0, 0, 0)
    assert decoded.getpixel((5, 3)) == (255, 255, 255)
    assert source.getpixel((2, 2)) == (255, 255, 255)
    with pytest.raises(ValueError, match="outside"):
        png(source, "7,7,2,2")


def test_launcher_only_passes_catalog_executable(monkeypatch, tmp_path):
    from types import SimpleNamespace
    from app.tools.platform import Platform

    target = tmp_path / "notepad.exe"
    target.touch()
    launches = []

    def popen(command, *, shell):
        launches.append((command, shell))
        return SimpleNamespace(pid=123)

    platform = Platform()
    monkeypatch.setattr(platform, "applications", lambda: {"notepad": target})
    monkeypatch.setattr("app.tools.platform.subprocess.Popen", popen)
    with pytest.raises(ValueError):
        platform.launch("notepad & whoami")
    assert "PID 123" in platform.launch("Notepad")
    assert launches == [([str(target)], False)]


def test_metrics_without_temperature_api(monkeypatch):
    import psutil

    monkeypatch.delattr(psutil, "sensors_temperatures", raising=False)
    sampler = Sampler()
    try:
        metrics = sampler.sample()
        assert metrics["temperature"] is None
        assert all(0 <= metrics[key] <= 100 for key in ("cpu", "ram", "disk"))
    finally:
        sampler.close()


@pytest.mark.parametrize(("prompt", "tool", "args"), [
    ("Hey Jarvis, show system status.", "system_status", {}),
    ("Please open Notepad.", "open_app", {"name": "Notepad"}),
    ("Daily briefing.", "daily_briefing", {}),
    ("Set volume to 40 percent.", "volume", {"percent": 40}),
    ("Set brightness to 60%.", "brightness", {"percent": 60}),
    ("Unmute audio.", "mute", {"muted": False}),
    ("Open display settings.", "windows_settings", {"section": "display"}),
    ("Set a timer for 10 minutes.", "focus_timer", {"title": "Focus timer", "minutes": 10}),
])
def test_spoken_commands_route_offline(prompt, tool, args):
    reply = Brain(None).choose(prompt, DEFAULTS, {}, {})
    assert (reply.tool, reply.arguments) == (tool, args)


@pytest.mark.parametrize(("provider_reply", "tool", "text", "failed"), [
    ({"kind": "tool", "tool": "open_app", "arguments": {"name": "Notepad"}}, "open_app", "", False),
    ({"kind": "tool", "tool": "open_app", "arguments": {}}, "", "more detail", False),
    ({"kind": "tool", "tool": "invented", "arguments": {}}, "", "available Jarvis action", True),
    ({"kind": "clarify", "text": "Which app should I close?"}, "", "Which app", False),
    ({"kind": "unsupported", "text": "Jarvis cannot control that device."}, "", "control that device", True),
    ({"kind": "answer", "text": "Open the Display page in Windows Settings."}, "", "Display page", False),
])
def test_model_command_interpretation(store, monkeypatch, provider_reply, tool, text, failed):
    import json

    registry = Registry(store)
    registry.add(Tool("open_app", "Open an installed application", App,
                      lambda *_: pytest.fail("Interpretation must not execute the tool")))

    def fake_provider(config, system, prompt, **options):
        assert "open_app" in system
        assert options["json_mode"]["properties"]["tool"]["enum"] == ["", "open_app"]
        return json.dumps(provider_reply)

    monkeypatch.setattr("app.ai.brain.complete", fake_provider)
    reply = Brain(registry).choose("Could you deal with that for me?", DEFAULTS, {}, {})
    assert reply.tool == tool
    assert text in reply.text
    assert reply.failed is failed


def test_contextual_open_request_goes_to_model():
    brain = Brain(None)
    assert brain.local("Open the first result.") is None
    assert brain.local("Open Notepad and then start a timer.") is None
    assert brain.local(r"Open C:\Users\Example\note.txt").tool == "open_path"


def test_openai_routes_tool_via_chat_api(store, monkeypatch):
    import json

    import httpx

    client = httpx.Client
    registry = Registry(store)
    registry.add(Tool("open_app", "Open application", App,
                      lambda *_: pytest.fail("Provider request must not execute tool")))
    config = DEFAULTS | {"offline": False, "provider": "openai", "model": "gpt-4.1-mini"}

    def handle(request):
        assert str(request.url) == "https://api.openai.com/v1/chat/completions"
        assert request.headers["Authorization"] == "Bearer test-key"
        body = json.loads(request.content)
        assert body["model"] == "gpt-4.1-mini"
        assert body["response_format"]["type"] == "json_object"
        assert body["messages"][-1]["content"] == "Could you bring up my text editor?"
        answer = {"kind": "tool", "tool": "open_app", "arguments": {"name": "Notepad"}, "text": ""}
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(answer)}}]})

    monkeypatch.setattr("app.security.credentials.read_credential", lambda provider: "test-key")
    monkeypatch.setattr("app.ai.brain.httpx.Client",
                        lambda **options: client(transport=httpx.MockTransport(handle), **options))
    reply = Brain(registry).choose("Could you bring up my text editor?", config, {}, {})
    assert (reply.tool, reply.arguments) == ("open_app", {"name": "Notepad"})


@pytest.mark.parametrize(("code", "expected"), [
    (401, "Check the API key"),
    (404, "selected model"),
    (429, "rate limit or exhausted API quota"),
])
def test_cloud_failures_have_actionable_messages(code, expected):
    import httpx

    from app.ai.brain import provider_error

    request = httpx.Request("POST", "https://api.openai.com/v1/chat/completions")
    response = httpx.Response(code, request=request, text="Sensitive provider diagnostic")
    result = provider_error({"provider": "openai"}, httpx.HTTPStatusError("API failed", request=request, response=response))
    assert expected in result
    assert "Sensitive provider diagnostic" not in result


def test_gemini_model_discovery_and_native_request(monkeypatch):
    import json

    import httpx

    from app.ai.brain import complete, gemini_models

    config = DEFAULTS | {"provider": "gemini", "offline": False, "model": "models/gemini-example"}
    client = httpx.Client

    def handle(request):
        assert request.headers["x-goog-api-key"] == "test-key"
        assert "test-key" not in str(request.url)
        if request.method == "GET":
            assert request.url.path == "/v1beta/models"
            if "pageToken" in request.url.params:
                assert request.url.params["pageToken"] == "next"
                return httpx.Response(200, json={"models": [{
                    "name": "models/gemini-example", "supportedGenerationMethods": ["generateContent"],
                }]})
            return httpx.Response(200, json={
                "models": [{"name": "models/embedding", "supportedGenerationMethods": ["embedContent"]}],
                "nextPageToken": "next",
            })
        assert request.url.path == "/v1beta/models/gemini-example:generateContent"
        body = json.loads(request.content)
        assert body["systemInstruction"]["parts"] == [{"text": "Reply in JSON."}]
        assert body["generationConfig"] == {"responseMimeType": "application/json"}
        assert body["contents"][-1] == {"role": "user", "parts": [{"text": "Connection test"}]}
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [
            {"thought": True, "text": "private reasoning"}, {"text": '{"ok":true}'},
        ]}}]})

    monkeypatch.setattr("app.security.credentials.read_credential", lambda _: "test-key")
    monkeypatch.setattr("app.ai.brain.httpx.Client",
                        lambda **opts: client(transport=httpx.MockTransport(handle), **opts))
    assert gemini_models(config) == ["gemini-example"]
    assert complete(config, "Reply in JSON.", "Connection test", json_mode=True) == '{"ok":true}'


def test_gemini_invalid_key_error():
    import httpx

    from app.ai.brain import provider_error

    request = httpx.Request("GET", "https://generativelanguage.googleapis.com/v1beta/models")
    response = httpx.Response(400, request=request, json={"error": {"details": [{"reason": "API_KEY_INVALID"}]}})
    error = httpx.HTTPStatusError("Bad request", request=request, response=response)
    assert "Google AI Studio key" in provider_error({"provider": "gemini"}, error)
