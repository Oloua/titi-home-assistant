from pathlib import Path

VOIX = '''"""Reconnaît la voix de son propriétaire. Lancer "python voix.py" pour l'enregistrer."""
import time
import urllib.request
from pathlib import Path

import numpy as np
import sherpa_onnx

ICI = Path(__file__).parent
MODELE = ICI / "voices" / "locuteur.onnx"
PROFIL = ICI / "profil_voix.npy"
URL = ("https://github.com/k2-fsa/sherpa-onnx/releases/download/"
       "speaker-recongition-models/wespeaker_en_voxceleb_resnet34_LM.onnx")
SEUIL = 0.40  # monter si d'autres passent, baisser si Titi t'ignore

if not MODELE.exists():
    print("Téléchargement du modèle de reconnaissance de voix (27 Mo)...")
    MODELE.parent.mkdir(exist_ok=True)
    urllib.request.urlretrieve(URL, MODELE)
_extracteur = sherpa_onnx.SpeakerEmbeddingExtractor(
    sherpa_onnx.SpeakerEmbeddingExtractorConfig(model=str(MODELE), num_threads=2))


def empreinte(audio):
    flux = _extracteur.create_stream()
    flux.accept_waveform(16000, audio)
    flux.input_finished()
    v = np.array(_extracteur.compute(flux))
    return v / np.linalg.norm(v)


def est_le_proprietaire(audio):
    if not PROFIL.exists():
        return True  # pas encore d'enregistrement : tout le monde est écouté
    score = float(np.max(np.load(PROFIL) @ empreinte(audio)))
    seuil = SEUIL - 0.08 if len(audio) < 2 * 16000 else SEUIL
    print(f"   [debug] ressemblance avec ta voix : {score:.2f} (seuil {seuil:.2f})")
    return score >= seuil


def enregistrer():
    import sounddevice as sd

    phrases = [
        "Salut Titi, ma journée s'est très bien passée, et la tienne ?",
        "Est-ce que tu peux allumer la lumière du salon s'il te plaît ?",
        "Dis-moi quelle heure il est et ce qui s'est passé aujourd'hui.",
        "Super bien et la tienne, on parle de quoi ce soir ?",
        "Non merci, je n'ai pas envie, au revoir et bonne nuit.",
        "Parle-moi un peu pendant que je prépare le repas.",
    ]
    empreintes = []
    print("Au calme. Lis chaque phrase ; alterne : près du micro, puis loin.")
    for i, phrase in enumerate(phrases, 1):
        input(f"\\n{i}/6  Appuie sur Entrée puis lis : {phrase}")
        time.sleep(0.2)
        audio = sd.rec(5 * 16000, samplerate=16000, channels=1, dtype="float32")
        sd.wait()
        audio = audio[:, 0]
        print(f"   volume max : {np.abs(audio).max():.3f}")
        empreintes.append(empreinte(audio))
    np.save(PROFIL, np.array(empreintes))
    print("\\nVoix enregistrée dans profil_voix.npy")


if __name__ == "__main__":
    enregistrer()
'''

p = Path("titi_conv_test.py")
s = p.read_text(encoding="utf-8-sig")
if "est_le_proprietaire" in s:
    raise SystemExit("Déjà installé.")

CONSIGNES = '''SYSTEM_PROMPT += (
    " Ce que tu reçois vient d'une reconnaissance vocale qui fait des erreurs : "
    "devine la phrase la plus probable d'après la conversation et réponds à celle-là, "
    "sans commenter les mots bizarres. Si tu ne peux vraiment pas deviner, demande "
    "de répéter. Parle un français correct et simple. Ne parle de la maison "
    "(portes, lumières) que si on te le demande."
)

print("1/3'''

changements = [
    ("def transcribe(audio: np.ndarray) -> str:\n",
     "def transcribe(audio: np.ndarray) -> str:\n"
     "    if audio.size and not est_le_proprietaire(audio):\n"
     "        print(\"   [voix inconnue : ignorée]\")\n"
     "        return \"\"\n"
     "    return transcribe_whisper(audio)\n\n\n"
     "def transcribe_whisper(audio: np.ndarray) -> str:\n"),
    ("beam_size=1,",
     "beam_size=5,\n        initial_prompt=history[-1][\"content\"] if history "
     "else \"Salut Ange, ta journée a été ?\","),
    ("SPEECH_RMS_THRESHOLD = 0.005", "SPEECH_RMS_THRESHOLD = 0.0035"),
    ('print("1/3', CONSIGNES),
    ("SAMPLE_RATE = 16000", "from voix import est_le_proprietaire\n\nSAMPLE_RATE = 16000"),
]
for ancien, nouveau in changements:
    if s.count(ancien) != 1:
        raise SystemExit(f"Version inattendue ({ancien!r}) : rien n'a été modifié.")
    s = s.replace(ancien, nouveau)

Path("titi_conv_test.avant_voix.bak").write_text(p.read_text(encoding="utf-8-sig"), encoding="utf-8")
Path("voix.py").write_text(VOIX, encoding="utf-8")
p.write_text(s, encoding="utf-8")
print("OK : installé.")
