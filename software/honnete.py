from pathlib import Path

p = Path("titi_conv_test.py")
s = p.read_text(encoding="utf-8-sig")
if "aucun capteur" in s:
    raise SystemExit("Déjà installé.")

consignes = '''SYSTEM_PROMPT += (
    " Important : tu n'as aucun capteur et tu ne commandes aucun appareil pour l'instant. "
    "Ne parle pas des portes ni des lumières. Ne dis jamais que tu fais ou as fait "
    "une action ; si on te la demande, réponds que tu ne sais pas encore le faire."
)

print("1/3'''

changements = [
    ('f"État maison: {json.dumps(HOME_STATE, ensure_ascii=False)}."', '""'),
    ('print("1/3', consignes),
]
for ancien, nouveau in changements:
    if s.count(ancien) != 1:
        raise SystemExit(f"Version inattendue ({ancien!r}) : rien n'a été modifié.")
    s = s.replace(ancien, nouveau)
p.write_text(s, encoding="utf-8")
print("OK : installé.")