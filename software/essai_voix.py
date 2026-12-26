import time

import numpy as np
import sounddevice as sd
from supertonic import TTS

PHRASE = "Salut Ange ! Alors, cette journée, ça s'est bien passé ?"

tts = TTS(auto_download=True)
for nom in ["F1", "F2", "F3", "F4", "F5", "M1", "M2", "M3", "M4", "M5"]:
    style = tts.get_voice_style(voice_name=nom)
    t0 = time.monotonic()
    wav, _ = tts.synthesize(PHRASE, voice_style=style, lang="fr")
    print(f"Voix {nom} (générée en {time.monotonic() - t0:.1f}s)")
    sd.play(np.asarray(wav, dtype=np.float32).squeeze(), tts.sample_rate)
    sd.wait()
    time.sleep(0.6)
