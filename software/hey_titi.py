from pathlib import Path

REVEIL = r'''"""Réveil par « Hé Titi » : repère une phrase courte, la transcrit, cherche « Titi »."""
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
'''

p = Path("titi_conv_test.py")
s = p.read_text(encoding="utf-8-sig")
if "import reveil" in s:
    raise SystemExit("Déjà installé.")

consignes = '''SYSTEM_PROMPT = (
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

print("1/3'''

ancien_reveil = """                score = oww_model.predict(chunk).get(WAKE_WORD_MODEL, 0.0)
                if score >= WAKE_THRESHOLD:
                    print(f"\\n>>> Réveil ({score:.2f})")
                    run_dialogue_loop(None)
"""
nouveau_reveil = """                phrase = reveil.ecouter(chunk)
                if phrase is None:
                    continue
                if reveil.contient_titi(phrase) and est_le_proprietaire(phrase):
                    print("\\n>>> Réveil : Titi")
                    run_dialogue_loop(None)
                    reveil.vider()
"""
changements = [
    (ancien_reveil, nouveau_reveil),
    ('print("1/3', consignes),
    ("SAMPLE_RATE = 16000", "import reveil\n\nSAMPLE_RATE = 16000"),
]
for ancien, nouveau in changements:
    if s.count(ancien) != 1:
        raise SystemExit(f"Version inattendue ({ancien!r}) : rien n'a été modifié.")
    s = s.replace(ancien, nouveau)
s = s.replace("'hey_jarvis'", "'Hé Titi'").replace("'hey Jarvis'", "'Hé Titi'")

Path("titi_conv_test.avant_reveil.bak").write_text(p.read_text(encoding="utf-8-sig"), encoding="utf-8")
Path("reveil.py").write_text(REVEIL, encoding="utf-8")
p.write_text(s, encoding="utf-8")
print("OK : réveil « Hé Titi » et nouvelles consignes installés.")