# J.A.R.V.I.S.

J.A.R.V.I.S. is a local-first Windows 10/11 desktop assistant built with Python 3.11,
PySide6 and QML. It reads real system telemetry, accepts typed and spoken requests,
and routes computer actions through a typed tool registry with desktop approval
for sensitive operations.

## Install on Windows

1. Install 64-bit [Python 3.11](https://www.python.org/downloads/windows/) and enable the
   Python launcher. Open PowerShell in the repository root.
2. Create the virtual environment and install dependencies.

   ```powershell
   py -3.11 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

3. Launch the native application.

   ```powershell
   .\.venv\Scripts\python.exe main.py
   ```

4. To use the microphone, enable desktop app microphone access in Windows Settings,
   then enable **Local microphone** in Jarvis **Permissions**. In **Settings → Voice**,
   select **Download voice model** to install the base model and configure its folder.
   For manual installation, use the following command.

   ```powershell
   .\.venv\Scripts\python.exe scripts\download-voice-model.py --model base --output "$HOME\JarvisModels\whisper-base"
   ```

   Set **Local Whisper model path** to that directory. Choose the microphone, then
   select **Speak** in Conversation or the compact assistant. Capture starts with
   the button and ends after a pause or the capture limit. Choose `en`, `te`, `hi` or
   automatic detection. Windows SAPI voice availability depends on installed language
   packs and the voices exposed to SAPI.
5. Optionally enable continuous wake detection using a trusted custom `hey_jarvis.onnx`
   [openWakeWord](https://github.com/dscripka/openWakeWord) model. The model defines the
   actual phrase. The wake-phrase setting is a label. openWakeWord also needs its
   feature-extraction models. Download them into the environment before enabling wake
   mode, or supply them with the distribution.

   ```powershell
   .\.venv\Scripts\python.exe -c "from openwakeword.utils import download_models; import sys; download_models(['hey_jarvis'], sys.argv[1])" "$HOME\JarvisModels\wake"
   ```

   Set the wake model path to `$HOME\JarvisModels\wake\hey_jarvis_v0.1.onnx`. Keep
   `melspectrogram.onnx` and `embedding_model.onnx` in that same folder.

The dashboard and local typed commands work without voice weights, a cloud account,
or Ollama. A supported notification area makes minimizing and closing hide Jarvis
to the tray. Choose **Quit** from that menu to exit. Press **Ctrl+Alt+J** for the compact
assistant. **Ctrl+Alt+Esc** stops automation and suspends wake listening. Windows
startup is off by default.

## Use the assistant

| Goal | Where to start |
| --- | --- |
| Check PC health | Overview, System Monitor or “Show system status” |
| Open a Windows application | Processes → Windows Applications or “Open Notepad” |
| Schedule a reminder | “Remind me to stretch in 20 minutes” or Productivity |
| Change Windows volume | “Set volume to 40%”, enable Windows controls and approve |
| Close an application | Select its process, choose **Close**, then approve the window request |
| Review a screen error | Vision → Capture window, review and optionally redact, then Analyze capture |
| Search documents and duplicates | Files → Approve folder, select a search mode and scan |
| Automate a focus session | Automation → Add launch and reminder steps, save, preview and run |
| Review actions | Activity shows tool names and outcomes. Automation shows workflow run outcomes |

Process closure uses a normal window close request and verifies that the window
closed. Save prompts can keep the application open. Typing uses a verified, empty
Notepad edit control. Start-menu shortcuts requiring arguments and unsupported app
types are excluded at launch. Windows may restrict foreground activation.

Workflow arguments are JSON objects. For example, choose `open_app` with
`{"name":"notepad"}`, then `reminder` with `{"title":"Take a break","minutes":50}`.
Steps may include delays and CPU, RAM, disk or battery conditions. Optional recurring,
threshold and process triggers run while Jarvis is open and permission is enabled.
Scheduled workflows use the same approval checks as manual workflows. Due reminders
are picked up on the next launch if Jarvis was closed. Workflow intervals restart
when Jarvis restarts.

## AI providers

- **Ollama** uses the loopback API on port 11434. Install Ollama separately, run
  `ollama pull llama3.2`, then select provider `ollama` and model `llama3.2`.
  Use **Test provider** in Settings, then try a differently worded command such as
  “Could you lower the audio to forty percent?” The model proposes an existing
  tool or asks for missing details. The tool's permissions and approvals still
  apply. Requests that need a new capability require a new registered tool.
  Choose a compatible multimodal model for Vision.
- **OpenAI or Gemini** requires a compatible model name and a key saved in
  Windows Credential Manager from Settings. Select **Use suggested model** for
  OpenAI's `gpt-4.1-mini`, or enter a compatible model your API project can access.
  For Gemini, save a Google AI Studio key under `gemini`, then use **List Gemini
  models** in Settings to select an available model. Cloud providers have rate and usage limits. OpenAI API billing is separate from ChatGPT. Enable online mode and **Cloud AI
  requests**, then use **Test provider**. Jarvis asks before sending prompts and
  recent context, document excerpts, or image data to the selected provider.
- **ElevenLabs** requires a voice ID, API key, online mode, and **Send spoken
  replies to ElevenLabs** permission. Otherwise the voice path uses local SAPI.
  ElevenLabs receives the text of replies selected for speech.

## Storage and security

By default the database lives under the Windows local application-data directory for
JarvisAI/Jarvis. Use `--data-dir` to select another directory. Settings → **Back up local
database** makes an SQLite backup. To restore into an isolated copy, create a fresh
directory, place the backup there as `jarvis.sqlite3`, and start Jarvis with that
`--data-dir`. Verify the restored copy before replacing any active data. Keep Jarvis
closed if you manually replace database files. Backups contain private local records
and should be stored in a protected location.

Audio is held in memory. Vision captures visible pixels on demand and clears them
after five minutes, on discard or on emergency stop. Window title checks cover
common sensitive windows. Review all captures since visible pixels can include
overlays and title checks cannot identify every sensitive document. Redaction uses
pixel coordinates relative to the capture. File scans stay in approved directories
and skip recognized credential paths. Conversation context stays in memory for the
current session. Stored preferences are explicit and can be edited, exported or deleted.

The tool registry has no shell or script tool. Emergency stop cancels pending
operations and interrupts cooperative workers. A Windows shutdown timer already
accepted by the OS must be cancelled with **Cancel Windows power timer**.
Windows can force applications closed when a timed shutdown or restart expires.

GPU monitoring uses NVIDIA NVML where available. Battery and temperature depend on
the hardware and OS sensor APIs. Temperature can be unavailable on Windows. The
health score reports utilization against configured thresholds. Sustained threshold
checks and rolling baselines provide notifications using measured data.

## Test and build

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
.\scripts\build-windows.ps1
```

The build produces `dist\Jarvis\Jarvis.exe`. Distribute the entire `dist\Jarvis`
directory with the executable. The GitHub Actions **Windows desktop build** workflow
provides the same build and uploads the folder as an artifact. Speech and Ollama
model weights are provisioned separately. Release signing and distribution are
separate steps.

For Linux development, create a Python 3.11 virtual environment and install
`requirements-dev.txt`. Run the tests and an offscreen smoke test.

```sh
python -m pytest -q
QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software python main.py --smoke
```

The tests cover actual host metrics, page loading, SQLite persistence and backup,
deterministic intent routing, tools and confirmation, workflows, reminders, and
offline behavior. Test tray behavior, hotkeys, physical audio, vendor APIs, real
Windows process actions and the frozen executable on Windows before redistribution.

## Troubleshooting

- **No microphone** — Check Windows privacy settings, device selection, Jarvis
  permissions, and whether the selected device accepts 16 kHz input. On Linux,
  PortAudio and an input device are required.
- **Voice processing fails** — Use the directory of predownloaded Whisper weights,
  and verify the selected model files are readable.
- **Provider unavailable** — Start Ollama or verify cloud mode, model, key and
  connectivity. Local typed commands continue working.
- **Capture failed** — Choose one visible window, give it foreground focus and
  refresh the window list. Region capture accepts absolute screen pixel coordinates.
- **Shortcut conflict** — Choose a different compact-assistant shortcut in Settings.
- **GPU or battery unavailable** — Check NVML support and whether the operating
  system exposes the device. Jarvis displays missing values as unavailable.

See [architecture](docs/architecture.md) for component boundaries and data flow.
