"""Reconnaît la voix de son propriétaire. Lancer "python voix.py" pour l'enregistrer."""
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
        input(f"\n{i}/6  Appuie sur Entrée puis lis : {phrase}")
        time.sleep(0.2)
        audio = sd.rec(5 * 16000, samplerate=16000, channels=1, dtype="float32")
        sd.wait()
        audio = audio[:, 0]
        print(f"   volume max : {np.abs(audio).max():.3f}")
        empreintes.append(empreinte(audio))
    np.save(PROFIL, np.array(empreintes))
    print("\nVoix enregistrée dans profil_voix.npy")


if __name__ == "__main__":
    enregistrer()
