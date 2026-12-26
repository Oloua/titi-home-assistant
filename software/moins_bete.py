from pathlib import Path

p = Path("titi_conv_test.py")
s = p.read_text(encoding="utf-8-sig")
if '"think": False' in s:
    raise SystemExit("Déjà installé.")

consignes = '''SYSTEM_PROMPT += (
    " Ne répète jamais une phrase que tu as déjà dite et ne recopie pas celle d'Ange. "
    "Si Ange demande 'et la tienne ?', parle de ta journée à toi, à veiller sur "
    "l'appartement, puis rebondis avec une question nouvelle et précise."
)

print("1/3'''

changements = [
    ("speak_sentence(opening_line)\n",
     'speak_sentence(opening_line)\n        history.append({"role": "assistant", "content": opening_line})\n'),
    ('"stream": True,', '"stream": True,\n                "think": False,'),
    ('print("1/3', consignes),
]
for ancien, nouveau in changements:
    if s.count(ancien) != 1:
        raise SystemExit(f"Version inattendue ({ancien!r}) : rien n'a été modifié.")
    s = s.replace(ancien, nouveau)
p.write_text(s, encoding="utf-8")
print("OK : installé.")
