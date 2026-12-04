# Release validation

## Checks run in the Linux cloud workspace

- Python 3.11 dependency installation and Windows x64 dependency resolution.
- Automated tests covering real host CPU, RAM and disk sampling, missing battery
  handling, SQLite backup and retention, tool validation and redaction, confirmation
  rejection, workflow execution and cancellation, reminder delivery, screen
  redaction, offline fallback and voice state transitions with a test adapter.
- Offscreen startup of the native Qt application and loading of all 13 pages.
- PyInstaller Linux packaging and offscreen startup of the packaged application.
- openWakeWord ONNX inference with the upstream Hey Jarvis model and a generated
  utterance. This exercised the model without microphone input.

The cloud workspace had no usable microphone, physical battery or system tray.
The network proxy blocked the Hugging Face model endpoint, so Faster Whisper
transcription with downloaded weights remains unverified here. No Ollama process,
multimodal model, or paid provider credential was used for these checks.

## Windows acceptance pass

Run these checks on Windows 10 and Windows 11 before releasing a Windows build.

| Area | Test |
| --- | --- |
| Install and startup | Install from the README, then start both the Python app and the Windows build from a clean user profile. |
| System monitoring | Compare CPU, RAM, storage, and battery with Windows Task Manager and Power & Battery. Confirm unsupported sensors show unavailable. |
| Desktop and tray | Resize and test Windows DPI scaling. Minimize and restore from the tray, open the compact assistant with Ctrl+Alt+J, then quit from the tray. |
| Speech | Select an actual microphone and prepared Whisper weights. Say “show system status” and confirm transcription, response and SAPI audio. Repeat with an installed non-English SAPI voice where available. |
| Wake detection | Use a local Hey Jarvis model and enable continuous listening. Confirm Jarvis speaks without recognizing its own reply as a new command. |
| Windows operations | Open Notepad, enter text into an empty document, and verify the text. Exercise focus, minimize, maximize, and normal closure. Test volume and brightness on compatible hardware. |
| Permissions and history | Reject a confirmed Windows action and verify no change. Approve a reversible action and verify its result in Activity. |
| Reminders and workflows | Schedule a short reminder, verify its tray notification, then run and stop a workflow during a delay. |
| Screen and document AI | Test with a configured provider. Confirm the redacted preview and that declining cloud approval prevents submission. |
| Windows power | Test confirmation and cancellation only on a disposable machine or VM. |

## Scope of this release

The implementation supports bounded, single-item file changes and verified Notepad
typing. Batch file plans, arbitrary desktop text entry, opening a selected search
result through conversation, an application-level lock, per-process historical charts
and a full calendar view remain outside this build. Productivity sessions use the
local agenda, reminders, and editable workflow templates. Predictive alerts use
sustained thresholds and statistical baselines. The Windows build workflow produces
an unsigned executable directory. Windows-specific runtime checks and Windows
packaging still require a Windows host.
