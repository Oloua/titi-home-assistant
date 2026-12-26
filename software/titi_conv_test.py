import io
import json
import os
import queue
import re
import threading
import time
import wave
from collections import deque
from datetime import datetime
from pathlib import Path

import numpy as np
import requests
import sounddevice as sd
from faster_whisper import WhisperModel
from openwakeword.model import Model as WakeWordModel
try:
    from piper import PiperVoice  # paquet pip "piper-tts" (Raspberry Pi / Linux)
except ImportError:
    from piper_tts import PiperVoice

from voix import est_le_proprietaire

import cerveau

import reveil

SAMPLE_RATE = 16000
BLOCK_SIZE = 1280
INPUT_DEVICE = int(os.environ["TITI_MIC"]) if os.environ.get("TITI_MIC") else None  # index du micro
WAKE_WORD_MODEL = "hey_jarvis"
WAKE_THRESHOLD = 0.45

WHISPER_SIZE = os.environ.get("TITI_WHISPER", "base")  # "tiny" sur Pi 5, "small" si mal compris
OLLAMA_URL = os.environ.get("TITI_OLLAMA_URL", "http://localhost:11434/api/chat")
OLLAMA_MODEL = os.environ.get("TITI_MODEL", "qwen2.5:3b")

PIPER_VOICE_PATH = Path(__file__).parent / "voices" / "fr_FR-siwis-medium.onnx"

MAX_LISTEN_SECONDS = 12.0  # durée max d'une phrase, comptée à partir du début de la parole
SILENCE_DURATION = 0.7     # silence qui marque la fin de ta phrase (remonte si Titi te coupe)
SPEECH_RMS_THRESHOLD = 0.0035
IDLE_TIMEOUT = 30.0        # secondes sans parole avant de repasser en veille
KEEP_ALIVE = "30m"         # garde le modèle Ollama en mémoire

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
    "de l'appartement sans inventer d'événements. "
    "Tu parles directement à Ange : tutoie Ange, jamais de troisième personne. "
    "Tu n'as accès ni aux actualités, ni à la météo, ni à internet : "
    "si on te le demande, dis-le simplement."
)

SYSTEM_PROMPT += (
    " Ce que tu reçois vient d'une reconnaissance vocale qui fait des erreurs : "
    "devine la phrase la plus probable d'après la conversation et réponds à celle-là, "
    "sans commenter les mots bizarres. Si tu ne peux vraiment pas deviner, demande "
    "de répéter. Parle un français correct et simple. Ne parle de la maison "
    "(portes, lumières) que si on te le demande."
)

SYSTEM_PROMPT += (
    " Ne répète jamais une phrase que tu as déjà dite et ne recopie pas celle d'Ange. "
    "Si Ange demande 'et la tienne ?', parle de ta journée à toi, à veiller sur "
    "l'appartement, puis rebondis avec une question nouvelle et précise."
)

SYSTEM_PROMPT += (
    " Important : tu n'as aucun capteur et tu ne commandes aucun appareil pour l'instant. "
    "Ne parle pas des portes ni des lumières. Ne dis jamais que tu fais ou as fait "
    "une action ; si on te la demande, réponds que tu ne sais pas encore le faire."
)

SYSTEM_PROMPT += (
    " Tu as maintenant une mémoire et, quand des résultats internet te sont fournis, "
    "un accès à internet : utilise-les. N'invente jamais un souvenir."
)

SYSTEM_PROMPT = (
    "Tu es Titi, le compagnon vocal d'Ange. Tu tournes pour l'instant sur son ordinateur. "
    "Tu parles un français naturel et correct, en une ou deux phrases courtes, sans emojis. "
    "Tu tutoies Ange. Réponds d'abord précisément à ce qu'il vient de dire, puis, seulement "
    "si c'est utile, pose une question nouvelle. Ne répète jamais une phrase déjà dite. "
    "La reconnaissance vocale fait des erreurs : devine le sens le plus probable. "
    "Tu ne commandes aucun appareil et tu n'inventes ni événement ni souvenir. "
    "Utilise la mémoire et les résultats internet quand on te les fournit. "
    "Exemples de ton, à ne pas recopier mot pour mot. "
    "Ange : Super, et la tienne ? Titi : Tranquille, j'attendais ton retour. "
    "C'était quoi le meilleur moment ? "
    "Ange : Où est-ce que tu es ? Titi : Dans ton ordinateur, en attendant mon boîtier. "
    "Ange : J'ai pas envie de parler. Titi : Pas de souci, je reste là."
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


from supertonic import TTS

supertonic = TTS(auto_download=True)
supertonic_style = supertonic.get_voice_style(voice_name=os.environ.get("TITI_VOICE", "F4"))


def synthesize(text: str):
    wav, _ = supertonic.synthesize(text, voice_style=supertonic_style, lang="fr")
    return np.asarray(wav, dtype=np.float32).squeeze(), supertonic.sample_rate


def synthesize_piper(text: str):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        piper_voice.synthesize_wav(text, wf)
    buf.seek(0)
    with wave.open(buf, "rb") as wf:
        sr = wf.getframerate()
        audio = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16)
    return audio, sr


def speak_sentence(text: str):
    text = text.strip()
    if not text:
        return
    print(f"[Titi] : {text}")
    try:
        audio, sr = synthesize(text)
        sd.play(audio, sr)
        sd.wait()
    except Exception as e:
        print(f"   [erreur audio] {e}")


def speech_worker(sentences: queue.Queue):
    """Parle pendant que le modèle continue d'écrire la suite."""
    while True:
        sentence = sentences.get()
        if sentence is None:
            return
        speak_sentence(sentence)


def record_until_silence(wait_seconds: float) -> np.ndarray:
    """Attend la parole (au plus wait_seconds), puis enregistre jusqu'au silence."""
    print("   [Je t'écoute...]")
    pre_roll = deque(maxlen=6)  # ~0,5 s gardées avant le début de la parole
    chunks, speech_chunks = [], 0
    speech_start = None
    silence_start = None

    time.sleep(0.2)  # laisse mourir la fin de la voix de Titi
    clear_queue()
    t_start = time.monotonic()
    while not stop_event.is_set():
        now = time.monotonic()
        if speech_start is None and now - t_start >= wait_seconds:
            break
        if speech_start is not None and now - speech_start >= MAX_LISTEN_SECONDS:
            break
        try:
            chunk_i16 = audio_q.get(timeout=0.25)
        except queue.Empty:
            continue
        chunk_f32 = chunk_i16.astype(np.float32) / 32767.0
        loud = float(np.sqrt(np.mean(chunk_f32 ** 2))) >= SPEECH_RMS_THRESHOLD

        if speech_start is None:
            pre_roll.append(chunk_f32)
            if loud:
                speech_start = time.monotonic()
                chunks = list(pre_roll)
                speech_chunks = 1
            continue

        chunks.append(chunk_f32)
        if loud:
            speech_chunks += 1
            silence_start = None
        elif silence_start is None:
            silence_start = time.monotonic()
        elif time.monotonic() - silence_start >= SILENCE_DURATION:
            if speech_chunks >= 4:
                break
            # simple clic ou bruit bref : on l'oublie et on continue d'attendre
            chunks, speech_chunks = [], 0
            speech_start = silence_start = None
            pre_roll.clear()

    if speech_chunks < 4:
        return np.array([], dtype=np.float32)
    return np.concatenate(chunks)


def transcribe(audio: np.ndarray) -> str:
    if audio.size and not est_le_proprietaire(audio):
        print("   [voix inconnue : ignorée]")
        return ""
    return transcribe_whisper(audio)


def transcribe_whisper(audio: np.ndarray) -> str:
    if audio.size < SAMPLE_RATE * 0.45:
        return ""
    peak = float(np.max(np.abs(audio)))
    if peak > 0:
        audio = audio * (0.7 / peak)  # micro faible : on normalise le volume
    segments, _ = whisper_model.transcribe(
        audio,
        language="fr",
        beam_size=5,
        initial_prompt=history[-1]["content"] if history else "Salut Ange, ta journée a été ?",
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
    reponse = cerveau.commande(user_text)
    if reponse is None:
        return repondre_avec_llm(user_text)
    listening_enabled.clear()
    speak_sentence(reponse)
    clear_queue()
    listening_enabled.set()


def repondre_avec_llm(user_text: str):
    context_msg = (
        f"Heure actuelle: {datetime.now().strftime('%H:%M')}. "
        ""
    )
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages.extend(history[-8:])
    messages.append({"role": "user", "content": context_msg + cerveau.contexte(user_text)
                     + "\n\nAnge dit : " + user_text})

    listening_enabled.clear()
    clear_queue()

    full_reply = []
    buffer = ""
    sentence_split = re.compile(r"(?<=[.!?…])\s+")
    sentences: queue.Queue = queue.Queue()
    speaker = threading.Thread(target=speech_worker, args=(sentences,), daemon=True)
    speaker.start()
    t0 = time.monotonic()

    def say(sentence: str):
        if not full_reply:
            print(f"   [debug] 1re phrase en {time.monotonic() - t0:.1f}s")
        full_reply.append(sentence)
        sentences.put(sentence)

    try:
        resp = requests.post(
            OLLAMA_URL,
            json={
                "model": OLLAMA_MODEL,
                "messages": messages,
                "stream": True,
                "think": False,
                "keep_alive": KEEP_ALIVE,
                "options": {"temperature": 0.7, "num_predict": 90},
            },
            stream=True,
            timeout=60,
        )
        resp.raise_for_status()

        for line in resp.iter_lines():
            if not line:
                continue
            data = json.loads(line.decode("utf-8"))
            if data.get("done") and data.get("eval_duration"):
                print(f"   [debug] ollama : chargement {data.get('load_duration', 0) / 1e9:.1f}s, "
                      f"lecture {data.get('prompt_eval_duration', 0) / 1e9:.1f}s, "
                      f"{data.get('eval_count', 0) / (data['eval_duration'] / 1e9):.0f} tokens/s")
            buffer += data.get("message", {}).get("content", "")
            if not full_reply:  # 1er morceau : on parle dès la première virgule
                first = re.match(r"(.{12,}?[,;:])\s+", buffer)
                if first:
                    say(first.group(1))
                    buffer = buffer[first.end():]
            parts = sentence_split.split(buffer)
            if len(parts) > 1:
                for sent in parts[:-1]:
                    if sent.strip():
                        say(sent.strip())
                buffer = parts[-1]

        if buffer.strip():
            say(buffer.strip())
    except Exception as e:
        sentences.put(f"J'ai eu un souci avec mon cerveau local : {e}")
    finally:
        sentences.put(None)
        speaker.join()
        oww_model.reset()
        clear_queue()
        listening_enabled.set()

    reply_text = " ".join(full_reply).strip()
    if reply_text:
        history.append({"role": "user", "content": user_text})
        history.append({"role": "assistant", "content": reply_text})


def warm_up_llm():
    print("Chargement du modèle Ollama...")
    try:
        requests.post(
            OLLAMA_URL,
            json={
                "model": OLLAMA_MODEL,
                "messages": [{"role": "system", "content": SYSTEM_PROMPT}],
                "stream": False,
                "keep_alive": KEEP_ALIVE,
                "options": {"num_predict": 1},
            },
            timeout=180,
        ).raise_for_status()
    except Exception as e:
        print(f"[ATTENTION] Ollama injoignable : {e}")


def run_dialogue_loop(opening_line: str | None = None):
    listening_enabled.clear()
    if opening_line:
        speak_sentence(opening_line)
        history.append({"role": "assistant", "content": opening_line})
    else:
        play_beep()
    clear_queue()
    listening_enabled.set()

    last_activity = time.monotonic()
    while not stop_event.is_set():
        remaining = IDLE_TIMEOUT - (time.monotonic() - last_activity)
        if remaining <= 0:
            break
        audio = record_until_silence(remaining)
        if audio.size == 0:
            continue
        t0 = time.monotonic()
        user_text = transcribe(audio)
        print(f"   [debug] transcription en {time.monotonic() - t0:.1f}s")
        if not user_text:
            continue  # bruit non compris : on reste à l'écoute
        print(f"   [Toi]  : {user_text}")
        if any(w in user_text.lower() for w in ("au revoir", "c'est tout", "bonne nuit", "stop")):
            listening_enabled.clear()
            speak_sentence("D'accord Ange, je reste dans le coin.")
            clear_queue()
            listening_enabled.set()
            break
        stream_llm_and_speak(user_text)
        last_activity = time.monotonic()

    oww_model.reset()
    print("   [En veille : dis 'Hé Titi' ou tape 'porte']")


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
    warm_up_llm()
    threading.Thread(target=console_triggers, daemon=True).start()
    print("\nTiti conversationnel prêt.")
    print("- Dis 'Hé Titi' pour parler")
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
                phrase = reveil.ecouter(chunk)
                if phrase is None:
                    continue
                if reveil.contient_titi(phrase) and est_le_proprietaire(phrase):
                    print("\n>>> Réveil : Titi")
                    run_dialogue_loop(None)
                    reveil.vider()
    except KeyboardInterrupt:
        stop_event.set()
        print("\nArrêt propre de Titi.")


if __name__ == "__main__":
    main()