"""Sous-titres animés mot par mot (style TikTok), calés sur timeline.json.

Usage dans un épisode :
    from captions import Captions
    CAP = Captions(TL, SHIFT, LOOP_START, loop_json, fix={"six": "VI"})
    ...
    f = finish_frame(arr, t)
    CAP.draw(f, t)

- 1 à 3 mots à l'écran, regroupés selon les pauses de la voix.
- Le mot prononcé passe en doré avec un petit rebond, les autres restent crème.
- Position par défaut : bas-centre, au-dessus des boutons TikTok et sous les titres.
"""
import math, os, re
from PIL import Image, ImageDraw, ImageFont

F_CAP = os.environ.get("FONT_TITLE", "C:/Windows/Fonts/palab.ttf")   # même police que les titres
CREAM, GOLD, INK = (250, 242, 226), (255, 206, 84), (30, 20, 34)


class Captions:
    def __init__(self, TL, shift, loop_start=None, loop_words=None, fix=None,
                 y=1330, size=84, max_words=3, max_chars=18, gap=0.32, max_w=860):
        fix = {k.lower(): v for k, v in (fix or {}).items()}
        words = []
        for seg in TL["segments"]:
            first = True
            toks = re.sub(r"\[[^\]]*\]", " ", seg.get("text", "")).split()
            toks = [x for x in toks if re.search(r"\w", x)]
            ends = [bool(re.search(r"[.,?!:;…]$", x)) for x in toks] if len(toks) == len(seg["words"]) else [False] * len(seg["words"])
            for w, e in zip(seg["words"], ends):
                words.append((w["t"] - shift, w["t"] + w["d"] - shift, w["w"], first, e)); first = False
        if loop_start is not None and loop_words:
            for i, w in enumerate(loop_words):
                words.append((loop_start + w["t"], loop_start + w["t"] + w["d"], w["w"], i == 0, False))
        words = [(a, b, fix.get(x.lower(), x).upper(), nseg, e) for a, b, x, nseg, e in words]
        # regroupement : nouveau groupe à chaque segment, pause, ou groupe plein
        self.groups, cur, brk = [], [], False
        for i, (a, b, x, nseg, e) in enumerate(words):
            if cur and (nseg or brk or len(cur) >= max_words or a - cur[-1][1] > gap
                        or len(" ".join(c[2] for c in cur) + " " + x) > max_chars):
                self.groups.append(cur); cur = []
            cur.append((a, b, x)); brk = e
        if cur: self.groups.append(cur)
        self.y, self.size, self.max_w = y, size, max_w
        self._fonts = {}

    def font(self, s):
        if s not in self._fonts: self._fonts[s] = ImageFont.truetype(F_CAP, s)
        return self._fonts[s]

    def current(self, t):
        for gi, g in enumerate(self.groups):
            t0 = g[0][0] - 0.06
            nxt = self.groups[gi + 1][0][0] - 0.06 if gi + 1 < len(self.groups) else 1e9
            t1 = min(nxt, g[-1][1] + 0.35)
            if t0 <= t < t1: return g
        return None

    def draw(self, f, t, y=None):
        g = self.current(t)
        if not g: return f
        y = self.y if y is None else y
        size = self.size
        d = ImageDraw.Draw(f)
        sp = int(size * 0.28)
        while True:   # rétrécit si la ligne dépasse la zone sûre
            fn = self.font(size)
            ws = [d.textlength(x, font=fn) for _, _, x in g]
            tot = sum(ws) + sp * (len(g) - 1)
            if tot <= self.max_w or size < 40: break
            size -= 4; sp = int(size * 0.28)
        g0 = g[0][0] - 0.06
        pop_in = min(1.0, max(0.0, (t - g0) / 0.12))   # le groupe entre en grossissant légèrement
        items = []
        for a, b, word in g:
            active = a - 0.04 <= t < b + 0.06
            col = GOLD if active else (CREAM if t >= a - 0.04 else (210, 200, 190))
            k = (1.0 + (0.16 * math.exp(-max(0.0, t - a) * 9) if active else 0.0)) * (0.9 + 0.1 * pop_in)
            fk = self.font(max(10, int(size * k)))
            items.append((word, col, fk, d.textlength(word, font=fk)))
        tot = sum(it[3] for it in items) + sp * (len(items) - 1)
        x = f.width / 2 - tot / 2
        for word, col, fk, w in items:
            st = max(4, int(fk.size * 0.1))
            d.text((x + w / 2, y), word, font=fk, fill=col, anchor="mm", stroke_width=st, stroke_fill=INK)
            x += w + sp
        return f
