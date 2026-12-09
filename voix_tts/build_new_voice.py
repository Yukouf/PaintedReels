"""Voix ElevenLabs -> voix propre + alignement mot à mot.

Entrée : <ep>/voix_new/seg01..seg09.mp3 (seg09 = la boucle) et <ep>/script_<ep>_eleven_v3.txt
Sortie : <ep>/timeline.json, <ep>/voix_complete.wav, <ep>/voix/seg09_boucle.mp3 + .json

  python voix_tts/build_new_voice.py --ep ep02 [--tempo 1.06]
"""
import os, sys, json, shutil, subprocess, re, unicodedata, difflib
try:   # Windows : rend visibles les DLL CUDA de torch pour faster-whisper
    import torch
    os.add_dll_directory(os.path.join(os.path.dirname(torch.__file__), "lib"))
except (ImportError, AttributeError):
    pass
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EPN = sys.argv[sys.argv.index("--ep") + 1] if "--ep" in sys.argv else "ep01"
EP = os.path.join(ROOT, EPN)
NEW = os.path.join(EP, "voix_new")
PROC = os.path.join(NEW, "traite")
SR = 48000
TEMPO = float(sys.argv[sys.argv.index("--tempo") + 1]) if "--tempo" in sys.argv else 1.06
START = 0.8      # début de la voix dans timeline.json (comme avant ; SHIFT=0.65 est retiré au rendu)
GAP = 0.3        # blanc entre deux segments (comme avant)
MAXPAUSE = 0.38  # les silences internes plus longs sont ramenés à cette durée

def run(cmd):
    subprocess.run(cmd, check=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)

def process(src, dst):
    edge = "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.03"
    af = ",".join([
        "aresample=48000", "aformat=sample_fmts=fltp:channel_layouts=mono",
        "highpass=f=70",
        edge, "areverse", edge, "areverse",
        f"silenceremove=stop_periods=-1:stop_threshold=-42dB:stop_duration={MAXPAUSE}:stop_silence={MAXPAUSE}",
        f"atempo={TEMPO}",
        "loudnorm=I=-16:TP=-1.5:LRA=9",
        "aresample=48000",
    ])
    run(["ffmpeg", "-y", "-nostdin", "-i", src, "-af", af, "-ar", str(SR), "-ac", "1", dst])

def load(p):
    r = subprocess.run(["ffmpeg", "-nostdin", "-i", p, "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                       capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.float32).copy()

def norm(w):
    w = unicodedata.normalize("NFD", w.lower())
    w = "".join(c for c in w if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]", "", w).replace("pokemonne", "pokemon")

def tokens(text):
    return [t for t in re.findall(r"[\wÀ-ÿ'’-]+", text) if norm(t)]

def align(orig_words, wh):
    """Donne à chaque mot du texte d'origine (orthographe conservée pour T()) les temps Whisper."""
    a = [norm(w) for w in orig_words]
    b = [norm(x["w"]) for x in wh]
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    res = [None] * len(a)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                res[i1 + k] = (wh[j1 + k]["t"], wh[j1 + k]["d"])
        elif tag == "replace" and j2 > j1:
            t0, t1 = wh[j1]["t"], wh[j2 - 1]["t"] + wh[j2 - 1]["d"]
            n = i2 - i1
            for k in range(n):
                res[i1 + k] = (t0 + (t1 - t0) * k / n, (t1 - t0) / n)
    # trous : interpolation entre voisins connus
    for i in range(len(res)):
        if res[i] is None:
            prev = next((res[j] for j in range(i - 1, -1, -1) if res[j]), None)
            nxt = next((res[j] for j in range(i + 1, len(res)) if res[j]), None)
            t = (prev[0] + prev[1]) if prev else (nxt[0] - 0.1 if nxt else 0.0)
            res[i] = (t, 0.08)
    return [{"w": w, "t": round(t, 3), "d": round(d, 3)} for w, (t, d) in zip(orig_words, res)], sm.ratio()

def script_texts():
    """Textes des segments lus dans <ep>/script_<ep>_eleven_v3.txt (balises [ton] retirées)."""
    p = os.path.join(EP, f"script_{EPN}_eleven_v3.txt")
    out, cur = {}, None
    for line in open(p, encoding="utf-8"):
        m = re.match(r"seg(\d\d)", line.strip())
        if m: cur = int(m.group(1)); continue
        if cur and line.strip():
            out[cur] = re.sub(r"\s+", " ", re.sub(r"\[[^\]]*\]", "", line)).strip(); cur = None
    return out

def main():
    from faster_whisper import WhisperModel
    os.makedirs(PROC, exist_ok=True)
    if os.path.exists(os.path.join(EP, "timeline_v1.json")) or not os.path.exists(os.path.join(EP, "timeline.json")):
        old = None
    else:
        old = json.load(open(os.path.join(EP, "timeline.json"), encoding="utf-8"))
    TX = script_texts()
    bk = os.path.join(EP, "timeline_v1.json")
    if old is not None and not os.path.exists(bk):
        shutil.copy(os.path.join(EP, "timeline.json"), bk)
        shutil.copy(os.path.join(EP, "voix_complete.wav"), os.path.join(EP, "voix_complete_v1.wav"))
        for e in ("mp3", "json"):
            shutil.copy(os.path.join(EP, "voix", f"seg09_boucle.{e}"), os.path.join(EP, "voix", f"seg09_boucle_v1.{e}"))
    try:
        model = WhisperModel("small", device="cuda", compute_type="float16")
    except Exception:   # pas de carte NVIDIA : CPU (plus lent mais ça marche)
        model = WhisperModel("small", device="cpu", compute_type="int8")

    def whisper(p, off=0.0, depth=0):
        segs, _ = model.transcribe(p, language="fr", word_timestamps=True, beam_size=5,
                                   condition_on_previous_text=False, vad_filter=False)
        out = []
        allw = [w for s in segs for w in s.words]
        dur = len(load(p)) / SR
        if allw and depth < 4 and dur - allw[-1].end > 1.0:   # Whisper s'arrête parfois trop tôt : on relance sur la suite
            cut = allw[-1].end
            tail = p + f".suite{depth}.wav"
            run(["ffmpeg", "-y", "-nostdin", "-ss", f"{cut:.3f}", "-i", p, tail])
            rest = whisper(tail, off + cut, depth + 1); os.remove(tail)
        else:
            rest = []
        for s in [type("S", (), {"words": allw})]:
            for w in s.words:
                txt = w.word.strip()
                if out and txt[:1] in "'’-":  # « c 'est », « eux -mêmes » : on recolle au mot précédent
                    p = out[-1]; p["w"] += txt; p["d"] = max(0.02, w.end - p["t"]); continue
                out.append({"w": txt, "t": w.start + off, "d": max(0.02, w.end - w.start)})
        return out + rest

    segs_out, audio, t = [], [], START
    for i in range(1, 9):
        src, dst = os.path.join(NEW, f"seg{i:02d}.mp3"), os.path.join(PROC, f"seg{i:02d}.wav")
        process(src, dst)
        y = load(dst)
        dur = len(y) / SR
        wh = whisper(dst)
        if old is not None:
            o = old["segments"][i - 1]
        else:
            o = {"text": TX[i], "words": [{"w": w} for w in tokens(TX[i])]}
        words, ratio = align([w["w"] for w in o["words"]], wh)
        heard = " ".join(x["w"] for x in wh)
        print(f"seg{i:02d}  {dur:5.2f}s  match={ratio:.2f}  | {heard}")
        if ratio < 0.8: print("   texte :", [norm(w["w"]) for w in o["words"]], "/ whisper:", [norm(x["w"]) for x in wh])
        segs_out.append({"seg": i, "start": round(t, 3), "dur": round(dur, 3), "text": o["text"],
                         "words": [{"w": w["w"], "t": round(w["t"] + t, 3), "d": w["d"]} for w in words]})
        audio.append((t, y))
        t += dur + GAP
    total = round(t - GAP, 3)
    full = np.zeros(int((total + 0.2) * SR), np.float32)
    for t0, y in audio:
        i0 = int(round(t0 * SR)); full[i0:i0 + len(y)] += y
    raw = os.path.join(PROC, "voix_complete.f32")
    full.tofile(raw)
    run(["ffmpeg", "-y", "-nostdin", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", raw,
         "-c:a", "pcm_s16le", os.path.join(EP, "voix_complete.wav")])
    os.remove(raw)
    json.dump({"total": total, "segments": segs_out}, open(os.path.join(EP, "timeline.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    # boucle seg09
    dst = os.path.join(PROC, "seg09.wav")
    process(os.path.join(NEW, "seg09.mp3"), dst)
    if old is not None:
        oldl = [w["w"] for w in json.load(open(os.path.join(EP, "voix", "seg09_boucle_v1.json"), encoding="utf-8"))]
    else:
        oldl = tokens(TX[9])
    os.makedirs(os.path.join(EP, "voix"), exist_ok=True)
    wl, ratio = align(oldl, whisper(dst))
    run(["ffmpeg", "-y", "-nostdin", "-i", dst, "-c:a", "libmp3lame", "-b:a", "192k",
         os.path.join(EP, "voix", "seg09_boucle.mp3")])
    json.dump(wl, open(os.path.join(EP, "voix", "seg09_boucle.json"), "w", encoding="utf-8"), ensure_ascii=False)
    print(f"seg09  match={ratio:.2f}  {wl}")
    print("total voix", total, "s")

if __name__ == "__main__":
    main()
