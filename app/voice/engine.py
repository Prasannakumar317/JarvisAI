import importlib.util
from pathlib import Path
import sys
import time

import numpy as np

RATE = 16000


def microphone(device):
    import sounddevice as sd
    return sd.InputStream(device=None if device < 0 else device, samplerate=RATE,
                          channels=1, dtype="float32", blocksize=1280)


def devices():
    import sounddevice as sd
    return [{"id": i, "name": item["name"]} for i, item in enumerate(sd.query_devices())
            if item["max_input_channels"] > 0]


class Voice:
    def __init__(self):
        self.model = None
        self.model_name = None
        self.wake_model = None
        self.wake_path = None

    def listen(self, config, cancel, level, transition, wake=False):
        if cancel.is_set():
            return ""
        chunks = []
        wake_model = None
        if wake:
            from openwakeword.model import Model
            path = Path(config["wakeModel"]).expanduser()
            if not path.is_file() or path.suffix.lower() != ".onnx":
                raise ValueError("Select a local openWakeWord ONNX wake model in Settings.")
            if self.wake_model is None or self.wake_path != path:
                features = {key: str(path.with_name(filename)) for key, filename in
                            (("melspec_model_path", "melspectrogram.onnx"),
                             ("embedding_model_path", "embedding_model.onnx"))
                            if path.with_name(filename).is_file()}
                self.wake_model = Model(wakeword_models=[str(path)], inference_framework="onnx", **features)
                self.wake_path = path
            wake_model = self.wake_model
            wake_model.reset()
        peak = 0.0
        last_voice = None
        noise = .008
        deadline = time.monotonic() + (30 if wake else 12)
        with microphone(config["micDevice"]) as stream:
            while not cancel.is_set() and time.monotonic() < deadline:
                audio, overflow = stream.read(1280)
                if overflow:
                    continue
                signal = audio[:, 0].copy()
                rms = float(np.sqrt(np.mean(signal * signal)))
                level(min(1, rms * 12))
                now = time.monotonic()
                if wake_model is not None:
                    scores = wake_model.predict(np.int16(np.clip(signal, -1, 1) * 32767))
                    if scores and max(scores.values()) >= .55:
                        wake_model = None
                        deadline = now + 12
                        transition("Listening")
                    continue
                peak = max(peak, rms)
                chunks.append(signal)
                if rms > max(.012, noise * 2.7):
                    last_voice = now
                elif last_voice is None:
                    noise = .95 * noise + .05 * rms
                elif now - last_voice > .85:
                    break
        level(0.0)
        if cancel.is_set() or not chunks or peak < .012:
            return ""
        transition("Processing")
        return self.transcribe(np.concatenate(chunks), config, cancel)

    def transcribe(self, audio, config, cancel):
        model_name = config["whisperModel"]
        if self.model is None or self.model_name != model_name:
            from faster_whisper import WhisperModel
            self.model = WhisperModel(model_name, device="cpu", compute_type="int8",
                                      local_files_only=True, cpu_threads=4)
            self.model_name = model_name
        language = config["language"]
        segments, _ = self.model.transcribe(audio, language=None if language == "auto" else language,
                                            vad_filter=True, beam_size=2)
        parts = []
        for segment in segments:
            if cancel.is_set():
                return ""
            parts.append(segment.text.strip())
        return " ".join(parts)

    def speak(self, text, config, cancel, level):
        if config["silent"] or cancel.is_set():
            return
        if config["voiceProvider"] == "elevenlabs" and not config["offline"]:
            return self.elevenlabs(text, config, cancel, level)
        if sys.platform != "win32":
            raise RuntimeError("Windows SAPI is unavailable on this host.")
        import pythoncom
        import win32com.client
        pythoncom.CoInitialize()
        try:
            voice = win32com.client.Dispatch("SAPI.SpVoice")
            voice.Rate = config["voiceSpeed"]
            voice.Volume = config["volume"]
            selected = config["voice"].casefold()
            if selected and config["voiceProvider"] == "sapi":
                for token in voice.GetVoices():
                    if selected == token.GetDescription().casefold():
                        voice.Voice = token
                        break
            voice.Speak(text[:2400], 1)
            while not (cancel.is_set() or voice.WaitUntilDone(50)):
                pass
            if cancel.is_set():
                voice.Speak("", 3)
        finally:
            pythoncom.CoUninitialize()

    def elevenlabs(self, text, config, cancel, level):
        import re
        import httpx
        from app.security.credentials import read_credential
        import sounddevice as sd
        voice = config["voice"]
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", voice):
            raise ValueError("Configure an ElevenLabs voice ID.")
        key = read_credential("elevenlabs")
        if not key:
            raise ValueError("Set the ElevenLabs API key in Settings.")
        with httpx.stream("POST", f"https://api.elevenlabs.io/v1/text-to-speech/{voice}",
                          params={"output_format": "pcm_16000"}, headers={"xi-api-key": key},
                          json={"text": text[:2400], "model_id": "eleven_multilingual_v2"},
                          timeout=12) as response:
            response.raise_for_status()
            with sd.OutputStream(samplerate=RATE, channels=1, dtype="float32") as output:
                for chunk in response.iter_bytes(chunk_size=2560):
                    if cancel.is_set():
                        break
                    samples = np.frombuffer(chunk[:len(chunk) // 2 * 2], dtype="<i2").astype("float32") / 32768
                    samples *= config["volume"] / 100
                    level(min(1, float(np.sqrt(np.mean(samples * samples))) * 6))
                    output.write(samples.reshape(-1, 1))
        level(0.0)


def local_voice_available():
    return sys.platform == "win32" and importlib.util.find_spec("win32com") is not None
