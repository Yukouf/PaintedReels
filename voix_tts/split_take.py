"""Découpe UNE prise de voix (tout le script lu d'une traite) en seg01..seg09.mp3 pour build_new_voice.py.

  .tts/Scripts/python.exe voix_tts/split_take.py --ep ep04 prise.mp3

Whisper donne le temps de chaque mot ; on aligne avec le texte du script, et on coupe au milieu
du silence entre le dernier mot d'un segment et le premier du suivant. Ton et débit restent constants.
"""
import os, sys, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_new_voice as B   # lit --ep dans la ligne de commande

def main():
    src = os.path.abspath(sys.argv[-1])
    from faster_whisper import WhisperModel
    try:
        model = WhisperModel("small", device="cuda", compute_type="float16")
    except Exception:   # pas de carte NVIDIA : CPU (plus lent)
        model = WhisperModel("small", device="cpu", compute_type="int8")
    segs, _ = model.transcribe(src, language="fr", word_timestamps=True, beam_size=5, condition_on_previous_text=False)
    wh = [{"w": w.word.strip(), "t": w.start, "d": w.end - w.start} for s in segs for w in s.words]
    TX = B.script_texts()
    words, owner = [], []
    for i in sorted(TX):
        for w in B.tokens(TX[i]): words.append(w); owner.append(i)
    al, ratio = B.align(words, wh)
    print(f"alignement global : {ratio:.2f}")
    dur = len(B.load(src)) / B.SR
    cuts = [0.0]
    for i in sorted(TX)[1:]:
        k = owner.index(i)
        end_prev = al[k - 1]["t"] + al[k - 1]["d"]
        cuts.append((end_prev + al[k]["t"]) / 2)
    cuts.append(dur)
    os.makedirs(B.NEW, exist_ok=True)
    for n, i in enumerate(sorted(TX)):
        a, b = cuts[n], cuts[n + 1]
        dst = os.path.join(B.NEW, f"seg{i:02d}.mp3")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-nostdin", "-ss", f"{a:.3f}", "-to", f"{b:.3f}", "-i", src,
                        "-c:a", "libmp3lame", "-b:a", "192k", dst], check=True)
        print(f"seg{i:02d} {a:6.2f} -> {b:6.2f}  {TX[i]}")

if __name__ == "__main__":
    main()
