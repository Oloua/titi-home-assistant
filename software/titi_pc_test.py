import os
import queue
import tempfile
import wave
from pathlib import Path

import numpy as np
import sounddevice as sd
from faster_whisper import WhisperModel
from openwakeword.model import Model as WakeWordModel
from piper_tts import PiperVoice

SAMPLE_RATE = 16000
BLOCK_SIZE = 1280
WAKE_WORD_MODEL = "hey_jarvis"
WAKE_THRESHOLD = 0.5
WHISPER_SIZE = "base"
PIPER_VOICE_PATH = Path(__file__).parent / "voices" / "fr_FR-siwis-medium.onnx"
RECORD_SECONDS = 4.5

print("1/3 Chargement d'openWakeWord...")
oww_model = WakeWordModel(wakeword_models=[WAKE_WORD_MODEL], inference_framework="onnx")
wake_key = WAKE_WORD_MODEL

print(f"2/3 Chargement de Whisper ({WHISPER_SIZE})...")
whisper_model = WhisperModel(WHISPER_SIZE, device="cpu", compute_type="int8")

piper_voice = None
if PIPER_VOICE_PATH.exists():
    print(f"3/3 Chargement de Piper ({PIPER_VOICE_PATH.name})...")
    piper_voice = PiperVoice.load(str(PIPER_VOICE_PATH))
else:
    print(f"3/3 [INFO] Voix Piper absente : {PIPER_VOICE_PATH} (mode texte)")

def speak(text: str):
    print(f"\n[Titi] : {text}")
    if piper_voice is None:
        return
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        wav_path = tmp.name
    try:
        with wave.open(wav_path, "wb") as wav_file:
            piper_voice.synthesize_wav(text, wav_file)
        with wave.open(wav_path, "rb") as wf:
            sr = wf.getframerate()
            audio = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16)
        sd.play(audio, sr)
        sd.wait()
    finally:
        if os.path.exists(wav_path):
            os.remove(wav_path)

def record_command(duration: float = RECORD_SECONDS) -> np.ndarray:
    print(f"   [Écoute {duration:.1f}s...]")
    audio = sd.rec(int(duration * SAMPLE_RATE), samplerate=SAMPLE_RATE, channels=1, dtype="float32")
    sd.wait()
    return audio.flatten()

def transcribe(audio_float32: np.ndarray) -> str:
    segments, _ = whisper_model.transcribe(audio_float32, language="fr", beam_size=1, vad_filter=True)
    return " ".join(seg.text.strip() for seg in segments).strip()

def handle_command(text: str) -> str:
    low = text.lower()
    if not low:
        return "Je n'ai rien entendu."
    if "heure" in low:
        from datetime import datetime
        return f"Il est {datetime.now().strftime('%H heures %M')}."
    if "lumière" in low or "allume" in low:
        return "D'accord, je simule l'allumage de la lumière."
    return f"J'ai compris : {text}"

def main():
    audio_q = queue.Queue()

    def audio_callback(indata, frames, time_info, status):
        if status:
            print(status)
        audio_q.put((indata[:, 0] * 32767).astype(np.int16))

    print(f"\nTiti prêt. Dis '{wake_key}' (Ctrl+C pour quitter).\n")
    with sd.InputStream(
        samplerate=SAMPLE_RATE,
        channels=1,
        dtype="float32",
        blocksize=BLOCK_SIZE,
        callback=audio_callback,
    ):
        while True:
            chunk = audio_q.get()
            score = oww_model.predict(chunk).get(wake_key, 0.0)
            if score >= WAKE_THRESHOLD:
                print(f"\n>>> Réveil ({score:.2f})")
                speak("Oui ?")
                while not audio_q.empty():
                    audio_q.get_nowait()
                text = transcribe(record_command())
                print(f"   [Toi]  : {text}")
                speak(handle_command(text))
                oww_model.reset()
                while not audio_q.empty():
                    audio_q.get_nowait()

if __name__ == "__main__":
    main()

