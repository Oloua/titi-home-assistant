from pathlib import Path

p = Path("titi_conv_test.py")
s = p.read_text(encoding="utf-8-sig")

if "supertonic" in s:
    raise SystemExit("La voix Supertonic est déjà installée.")

ancien_test = "    if piper_voice is None:\n        return\n"
repere = "def synthesize(text: str):\n"
if s.count(ancien_test) != 1 or s.count(repere) != 1:
    raise SystemExit("Version du script inattendue : rien n'a été modifié.")

nouveau = '''from supertonic import TTS

supertonic = TTS(auto_download=True)
supertonic_style = supertonic.get_voice_style(voice_name=os.environ.get("TITI_VOICE", "F4"))


def synthesize(text: str):
    wav, _ = supertonic.synthesize(text, voice_style=supertonic_style, lang="fr")
    return np.asarray(wav, dtype=np.float32).squeeze(), supertonic.sample_rate


def synthesize_piper(text: str):
'''

Path("titi_conv_test.bak").write_text(s, encoding="utf-8")
s = s.replace(ancien_test, "").replace(repere, nouveau)
p.write_text(s, encoding="utf-8")
print("OK : Titi utilisera la voix F4.")
