"""Réveil par « Hé Titi » : repère une phrase courte, la transcrit, cherche « Titi »."""
import re
from collections import deque

import numpy as np
from faster_whisper import WhisperModel

SEUIL_SON = 0.0035
TITI = re.compile(r"\b(t[iy][\s'-]?t+[iy]e?s?|petit t[iy])\b", re.I)

_modele = WhisperModel("base", device="cpu", compute_type="int8")
_avant = deque(maxlen=6)
_blocs, _forts, _calmes = [], 0, 0


def vider():
    global _blocs, _forts, _calmes
    _blocs, _forts, _calmes = [], 0, 0
    _avant.clear()


def ecouter(bloc_int16):
    """Reçoit un bloc de 80 ms. Renvoie la phrase quand elle est terminée, sinon None."""
    global _blocs, _forts, _calmes
    bloc = bloc_int16.astype(np.float32) / 32767.0
    fort = float(np.sqrt(np.mean(bloc ** 2))) >= SEUIL_SON
    if not _blocs:
        _avant.append(bloc)
        if fort:
            _blocs, _forts, _calmes = list(_avant), 1, 0
        return None
    _blocs.append(bloc)
    _forts += fort
    _calmes = 0 if fort else _calmes + 1
    if _calmes < 6 and len(_blocs) < 40:
        return None
    phrase = np.concatenate(_blocs) if _forts >= 3 else None
    vider()
    return phrase


def contient_titi(phrase):
    son = phrase * (0.7 / max(float(np.max(np.abs(phrase))), 1e-6))
    segments, _ = _modele.transcribe(son, language="fr", beam_size=1, hotwords="Hé Titi",
                                     condition_on_previous_text=False)
    texte = " ".join(s.text for s in segments).strip()
    if texte:
        print(f"   [veille] entendu : {texte!r}")
    return bool(TITI.search(texte))
