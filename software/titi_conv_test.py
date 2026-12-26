import json
import os
import queue
import re
import tempfile
import threading
import time
import wave
from datetime import datetime
from pathlib import Path

import numpy as np
import requests
import sounddevice as sd
from faster_whisper import WhisperModel
from openwakeword.model import Model as WakeWordModel
from piper_tts import PiperVoice

SAMPLE_RATE = 16000
BLOCK_SIZE = 1280
INPUT_DEVICE = None  # Mets par ex. 1 ou 12 si le micro par défaut pose souci
WAKE_WORD_MODEL = "hey_jarvis"
WAKE_THRESHOLD = 0.45

WHISPER_SIZE = "small"  # "base" si trop lent sur CPU
OLLAMA_URL = "http://localhost:11434/api/chat"
OLLAMA_MODEL = "qwen2.5:7b"

PIPER_VOICE_PATH = Path(__file__).parent / "voices" / "fr_FR-siwis-medium.onnx"

MAX_LISTEN_SECONDS = 8.0
SILENCE_DURATION = 1.0
SPEECH_RMS_THRESHOLD = 0.005
FOLLOWUP_TURNS = 3

HOME_STATE = {
    "resident": "Ange",
    "incidents_today": 0,
    "alerts": [],
    "doors": {"entree": "ouverte_a_l_instant", "fenetres": "fermees"},
    "lights": {"entree": "allumee", "salon": "eteinte"},
}

SYSTEM_PROMPT = (
    "Tu es Titi, l'assistant compagnon chaleureux, naturel et concis d'un appartement. "
    "Tu parles en français oral fluide, sans emojis, sans listes ni markdown. "
    "Tes réponses font en général 1 à 3 phrases courtes pour garder un vrai dialogue. "
    "Tu connais l'état de la maison fourni dans le contexte et tu peux rassurer sur la journée "
    "de l'appartement sans inventer d'événements."
)

print("1/3 Chargement openWakeWord...")
oww_model = WakeWordModel(wakeword_models=[WAKE_WORD_MODEL], inference_framework="onnx")

print(f"2/3 Chargement Whisper ({WHISPER_SIZE})...")
whisper_model = WhisperModel(WHISPER_SIZE, device="cpu", compute_type="int8")

piper_voice = None
if PIPER_VOICE_PATH.exists():
    print(f"3/3 Chargement Piper ({PIPER_VOICE_PATH.name})...")
    piper_voice = PiperVoice.load(str(PIPER_VOICE_PATH))
else:
    print("3/3 [INFO] Voix Piper absente (mode texte).")

audio_q: queue.Queue[np.ndarray] = queue.Queue()
listening_enabled = threading.Event()
listening_enabled.set()
stop_event = threading.Event()
event_q: queue.Queue[str] = queue.Queue()  # événements console, traités par le thread principal
history: list[dict] = []

HALLUCINATIONS = (
    "amara.org",
    "sous-titres",
    "merci d'avoir regardé",
    "sous-titrage",
)


def clear_queue():
    while not audio_q.empty():
        try:
            audio_q.get_nowait()
        except queue.Empty:
            break


def play_beep(freq: float = 740.0, duration: float = 0.09):
    t = np.linspace(0, duration, int(SAMPLE_RATE * duration), endpoint=False)
    tone = (0.15 * np.sin(2 * np.pi * freq * t)).astype(np.float32)
    sd.play(tone, SAMPLE_RATE)
    sd.wait()


def speak_sentence(text: str):
    text = text.strip()
    if not text:
        return
    print(f"[Titi] : {text}")
    if piper_voice is None:
        return
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        wav_path = tmp.name
    try:
        with wave.open(wav_path, "wb") as wf:
            piper_voice.synthesize_wav(text, wf)
        with wave.open(wav_path, "rb") as wf:
            sr = wf.getframerate()
            audio = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16)
        sd.play(audio, sr)
        sd.wait()
    finally:
        if os.path.exists(wav_path):
            os.remove(wav_path)


def record_until_silence() -> np.ndarray:
    print("   [Je t'écoute...]")
    chunks, speech_chunks = [], 0
    max_rms = 0.0
    started_speaking = False
    silence_start = None
    t_start = time.monotonic()

    time.sleep(0.3)  # laisse mourir la fin de la voix de Titi (latence Bluetooth)
    clear_queue()
    t_start = time.monotonic()
    while not stop_event.is_set() and (time.monotonic() - t_start < MAX_LISTEN_SECONDS):
        try:
            chunk_i16 = audio_q.get(timeout=0.25)
        except queue.Empty:
            continue
        chunk_f32 = chunk_i16.astype(np.float32) / 32767.0
        chunks.append(chunk_f32)
        rms = float(np.sqrt(np.mean(chunk_f32 ** 2)))

        max_rms = max(max_rms, rms)

        if rms >= SPEECH_RMS_THRESHOLD:
            started_speaking = True
            speech_chunks += 1
            silence_start = None
        elif speech_chunks >= 4:  # un simple clic ne doit pas couper l'écoute
            if silence_start is None:
                silence_start = time.monotonic()
            elif time.monotonic() - silence_start >= SILENCE_DURATION:
                break

    print(f"   [debug] durée={len(chunks) * BLOCK_SIZE / SAMPLE_RATE:.1f}s "
          f"blocs_parole={speech_chunks} rms_max={max_rms:.4f}")
    if speech_chunks < 4:
        return np.array([], dtype=np.float32)
    return np.concatenate(chunks)


def transcribe(audio: np.ndarray) -> str:
    if audio.size < SAMPLE_RATE * 0.45:
        return ""
    peak = float(np.max(np.abs(audio)))
    if peak > 0:
        audio = audio * (0.7 / peak)  # micro faible : on normalise le volume
    segments, _ = whisper_model.transcribe(
        audio,
        language="fr",
        beam_size=3,
        vad_filter=True,
        condition_on_previous_text=False,
        no_speech_threshold=0.6,
    )
    texts = []
    for s in segments:
        print(f"   [debug] whisper={s.text!r} no_speech={s.no_speech_prob:.2f}")
        if s.no_speech_prob > 0.6:
            continue
        t = s.text.strip()
        if t and not any(h in t.lower() for h in HALLUCINATIONS):
            texts.append(t)
    return " ".join(texts).strip()


def stream_llm_and_speak(user_text: str):
    context_msg = (
        f"Heure actuelle: {datetime.now().strftime('%H:%M')}. "
        f"État maison: {json.dumps(HOME_STATE, ensure_ascii=False)}."
    )
    messages = [{"role": "system", "content": SYSTEM_PROMPT + " " + context_msg}]
    messages.extend(history[-8:])
    messages.append({"role": "user", "content": user_text})

    listening_enabled.clear()
    clear_queue()

    full_reply = []
    buffer = ""
    sentence_split = re.compile(r"(?<=[.!?…])\s+")

    try:
        resp = requests.post(
            OLLAMA_URL,
            json={
                "model": OLLAMA_MODEL,
                "messages": messages,
                "stream": True,
                "options": {"temperature": 0.7, "num_predict": 70},
            },
            stream=True,
            timeout=60,
        )
        resp.raise_for_status()

        for line in resp.iter_lines():
            if not line:
                continue
            data = json.loads(line.decode("utf-8"))
            delta = data.get("message", {}).get("content", "")
            if not delta:
                continue
            buffer += delta
            parts = sentence_split.split(buffer)
            if len(parts) > 1:
                for sent in parts[:-1]:
                    clean = sent.strip()
                    if clean:
                        full_reply.append(clean)
                        speak_sentence(clean)
                buffer = parts[-1]

        if buffer.strip():
            clean = buffer.strip()
            full_reply.append(clean)
            speak_sentence(clean)
    except Exception as e:
        speak_sentence(f"J'ai eu un souci avec mon cerveau local : {e}")
    finally:
        oww_model.reset()
        clear_queue()
        listening_enabled.set()

    reply_text = " ".join(full_reply).strip()
    if reply_text:
        history.append({"role": "user", "content": user_text})
        history.append({"role": "assistant", "content": reply_text})


def run_dialogue_loop(opening_line: str | None = None):
    listening_enabled.clear()
    if opening_line:
        speak_sentence(opening_line)
    else:
        play_beep()
    clear_queue()
    listening_enabled.set()

    for _ in range(FOLLOWUP_TURNS):
        if stop_event.is_set():
            break
        audio = record_until_silence()
        user_text = transcribe(audio)
        print(f"   [Toi]  : {user_text or '(silence)'}")
        if not user_text:
            break
        if any(w in user_text.lower() for w in ("au revoir", "c'est tout", "bonne nuit", "stop")):
            listening_enabled.clear()
            speak_sentence("D'accord Ange, je reste dans le coin.")
            clear_queue()
            listening_enabled.set()
            break
        stream_llm_and_speak(user_text)


def console_triggers():
    while not stop_event.is_set():
        try:
            cmd = input().strip().lower()
        except (EOFError, OSError):
            return
        if cmd in ("porte", "entree", "arrivee"):
            event_q.put("porte")
        elif cmd == "reset":
            history.clear()
            print("[Mémoire de conversation effacée]")


def audio_callback(indata, frames, time_info, status):
    if not listening_enabled.is_set():
        return
    audio_q.put((indata[:, 0] * 32767).astype(np.int16))


def main():
    threading.Thread(target=console_triggers, daemon=True).start()
    print("\nTiti conversationnel prêt.")
    print("- Dis 'hey_jarvis' pour parler")
    print("- Ou tape 'porte' + Entrée pour simuler ton arrivée à l'appartement\n")

    try:
        with sd.InputStream(
            device=INPUT_DEVICE,
            samplerate=SAMPLE_RATE,
            channels=1,
            dtype="float32",
            blocksize=BLOCK_SIZE,
            callback=audio_callback,
        ):
            while not stop_event.is_set():
                if not event_q.empty():
                    event_q.get()
                    print("\n>>> Événement : porte ouverte / présence détectée")
                    run_dialogue_loop("Salut Ange, ta journée a été ?")
                    continue
                if not listening_enabled.is_set():
                    time.sleep(0.05)
                    continue
                try:
                    chunk = audio_q.get(timeout=0.2)
                except queue.Empty:
                    continue
                score = oww_model.predict(chunk).get(WAKE_WORD_MODEL, 0.0)
                if score >= WAKE_THRESHOLD:
                    print(f"\n>>> Réveil ({score:.2f})")
                    run_dialogue_loop(None)
    except KeyboardInterrupt:
        stop_event.set()
        print("\nArrêt propre de Titi.")


if __name__ == "__main__":
    main()