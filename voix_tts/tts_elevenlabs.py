"""Génère les segments de voix avec l'API ElevenLabs (modèle eleven_v3, balises de ton [entre crochets]).

  set ELEVENLABS_API_KEY=...            (PowerShell : $env:ELEVENLABS_API_KEY="...")
  python voix_tts/tts_elevenlabs.py --ep ep02 [--voice 3Tp5mYhT9wrfnry9pzvV] [--only 3,7]

Lit <ep>/script_<ep>_eleven_v3.txt (blocs « segXX : » suivis d'une ligne de texte) et écrit <ep>/voix_new/segXX.mp3.
Les fichiers déjà présents sont gardés (supprime-les ou utilise --only pour refaire une prise).
"""
import json, os, re, sys, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
arg = lambda k, d=None: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else d
EPN = arg("--ep", "ep02")
VOICE = arg("--voice", "3Tp5mYhT9wrfnry9pzvV")   # « Hugo - Punchy French Creator » (bibliothèque ElevenLabs)
ONLY = {int(x) for x in arg("--only", "").split(",") if x}
EP = os.path.join(ROOT, EPN)
KEY = os.environ.get("ELEVENLABS_API_KEY")
if not KEY: sys.exit("Définis la variable d'environnement ELEVENLABS_API_KEY")

segs, cur = {}, None
for line in open(os.path.join(EP, f"script_{EPN}_eleven_v3.txt"), encoding="utf-8"):
    m = re.match(r"seg(\d\d)", line.strip())
    if m: cur = int(m.group(1)); continue
    if cur and line.strip(): segs[cur] = line.strip(); cur = None

os.makedirs(os.path.join(EP, "voix_new"), exist_ok=True)
for i, text in sorted(segs.items()):
    out = os.path.join(EP, "voix_new", f"seg{i:02d}.mp3")
    if (ONLY and i not in ONLY) or (not ONLY and os.path.exists(out)): continue
    req = urllib.request.Request(
        f"https://api.elevenlabs.io/v1/text-to-speech/{VOICE}?output_format=mp3_44100_128",
        data=json.dumps({"text": text, "model_id": "eleven_v3"}).encode("utf-8"),
        headers={"xi-api-key": KEY, "Content-Type": "application/json", "Accept": "audio/mpeg"})
    with urllib.request.urlopen(req, timeout=120) as r, open(out, "wb") as f: f.write(r.read())
    print(f"seg{i:02d}", os.path.getsize(out), "octets")
