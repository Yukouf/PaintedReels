"""Style « splash art » (illustration de jeu peinte) : moteur + scènes de test de l'Ep.01.

Chaque scène = une peinture en calques (ciel, montagnes, décor, héros...) peinte UNE fois
(éclairage volumétrique + lumière de contour + filtre de Kuwahara « peinture à l'huile »),
puis animée : poussée de caméra, parallaxe, cape au vent, braises, rayons, titre doré.

  python splash.py --stills   -> test_A.png, test_B.png, test_C.png
  python splash.py --hook     -> hook_splash.mp4 (accroche ~4,5 s avec la voix)
"""
import math, os, subprocess, sys
from multiprocessing import Pool
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageChops

HERE = os.path.dirname(os.path.abspath(__file__))
EP = os.path.dirname(HERE)
CACHE = os.path.join(HERE, "cache")
W, H, FPS = 1080, 1920, 60
M = 120                       # marge pour la caméra
CW, CH = W + 2 * M, H + 2 * M
SS = 2                        # sur-échantillonnage des masques
F_TITLE = os.environ.get("FONT_TITLE", "C:/Windows/Fonts/palab.ttf")   # Palatino Linotype Bold
F_SUB = os.environ.get("FONT_SUB", "C:/Windows/Fonts/bahnschrift.ttf")   # Bahnschrift

# ================================================================ outils numpy
def box1(a, r, axis):
    if r < 1: return a
    pad = [(0, 0)] * a.ndim; pad[axis] = (r + 1, r)
    c = np.cumsum(np.pad(a, pad, mode="edge"), axis=axis, dtype=np.float64)
    n = a.shape[axis]
    hi = np.take(c, np.arange(2 * r + 1, 2 * r + 1 + n), axis=axis)
    lo = np.take(c, np.arange(0, n), axis=axis)
    return ((hi - lo) / (2 * r + 1)).astype(np.float32)

def blur(a, r, passes=3):
    r = max(1, int(r / math.sqrt(passes) + 0.5))
    for _ in range(passes):
        a = box1(box1(a, r, 0), r, 1)
    return a

def kuwahara(img, r):
    """Filtre de Kuwahara (rendu peinture) : img float32 HxWx3."""
    lum = img.mean(axis=2)
    def win_stats(a):
        P = np.pad(a, [(r, r), (r, r)] + [(0, 0)] * (a.ndim - 2), mode="edge")
        I = np.cumsum(np.cumsum(P, 0, dtype=np.float64), 1)
        I = np.pad(I, [(1, 0), (1, 0)] + [(0, 0)] * (a.ndim - 2))
        h, w = a.shape[:2]; k = r + 1; out = []
        for oy in (0, r):
            for ox in (0, r):
                y0, x0 = oy, ox
                S = I[y0 + k:y0 + k + h, x0 + k:x0 + k + w] - I[y0:y0 + h, x0 + k:x0 + k + w] \
                    - I[y0 + k:y0 + k + h, x0:x0 + w] + I[y0:y0 + h, x0:x0 + w]
                out.append((S / (k * k)).astype(np.float32))
        return out
    means = win_stats(img)
    m1 = win_stats(lum); m2 = win_stats(lum * lum)
    var = np.stack([b - a * a for a, b in zip(m1, m2)])
    idx = var.argmin(0)
    res = np.zeros_like(img)
    for q in range(4):
        res += means[q] * (idx == q)[..., None]
    return res

def fbm(w, h, seed, octaves=5, base=3, aspect=None):
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), np.float32); amp = 1.0; tot = 0
    for o in range(octaves):
        f = base * 2 ** o
        small = rng.random((max(2, int(f * (aspect or h / w)) + 2), f + 2)).astype(np.float32)
        im = Image.fromarray(small).resize((w, h), Image.BICUBIC)
        acc += amp * np.asarray(im, np.float32); tot += amp; amp *= 0.5
    return acc / tot

def ridge1d(w, seed, octaves=6, base=3):
    rng = np.random.default_rng(seed)
    acc = np.zeros(w, np.float32); amp = 1.0; tot = 0
    for o in range(octaves):
        f = base * 2 ** o
        v = np.interp(np.linspace(0, f, w), np.arange(f + 3), rng.random(f + 3))
        acc += amp * (1 - np.abs(2 * v - 1)); tot += amp; amp *= 0.5
    return acc / tot

def C(c): return np.array(c, np.float32)
def lerp(a, b, k): return a + (b - a) * k
def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def prog(x, a, b): return clamp((x - a) / (b - a)) if b != a else float(x >= a)
def out_cubic(p): return 1 - (1 - p) ** 3
def inout(p): return 4 * p ** 3 if p < 0.5 else 1 - (-2 * p + 2) ** 3 / 2

def mask_from(draw_fn, w=CW, h=CH):
    """Masque anti-aliasé : draw_fn(ImageDraw, s) dessine en blanc à l'échelle s."""
    im = Image.new("L", (w * SS, h * SS), 0)
    draw_fn(ImageDraw.Draw(im), SS)
    return np.asarray(im.resize((w, h), Image.LANCZOS), np.float32) / 255

def S(pts, s): return [(x * s, y * s) for x, y in pts]

def rrect_pts(x0, y0, x1, y1, r, n=10):
    pts = []
    for cx, cy, a0 in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts

def ell_pts(cx, cy, rx, ry, rot=0.0, n=48):
    c, s_ = math.cos(rot), math.sin(rot)
    return [(cx + c * rx * math.cos(a) - s_ * ry * math.sin(a), cy + s_ * rx * math.cos(a) + c * ry * math.sin(a))
            for a in (2 * math.pi * k / n for k in range(n))]

# ================================================================ éclairage « peint »
class Light:
    def __init__(self, key_dir, key_col, rim_dir, rim_col, amb_col):
        k = np.array(key_dir, np.float32); self.key = k / np.linalg.norm(k)
        r = np.array(rim_dir, np.float32); self.rim = r / np.linalg.norm(r)
        self.key_col, self.rim_col, self.amb = C(key_col), C(rim_col), C(amb_col)

def normals(mask, puff, bump=None, bump_k=0.0):
    hgt = np.sqrt(np.clip(blur(mask, puff), 0, 1)) * mask * puff
    if bump is not None: hgt = hgt + bump * bump_k * mask
    gy, gx = np.gradient(hgt)
    nz = np.ones_like(gx)
    n = np.sqrt(gx * gx + gy * gy + nz)
    return -gx / n, -gy / n, nz / n

INK = (30, 20, 34)

def _step(x, e, w=0.035): return np.clip((x - e) / w + 0.5, 0, 1)

def shade(mask, base, light, puff=40, rim_w=1.0, gloss=0.0, bump=None, bump_k=0.0, spec_col=(255, 245, 220)):
    """Ombrage PEINT (style « Arcane ») : 3 aplats (ombre / moyen / lumière) aux bords tracés au pinceau,
    hachures à l'encre dans l'ombre, liseré de lumière néon net, touches de reflet."""
    nx, ny, nz = normals(mask, puff, bump, bump_k * 0.3)
    L = light
    kd = np.clip(nx * L.key[0] + ny * L.key[1] + nz * L.key[2], 0, 1)
    v = kd + BIGBRUSH() * 0.03 + BRUSH() * 0.012
    lit, hi = _step(v, 0.5, 0.05), _step(v, 0.88, 0.05)
    base = np.broadcast_to(C(base), mask.shape + (3,)) if np.ndim(base) == 1 else base
    b = base / 255
    shadow = b * L.amb * 1.05
    mid = b * (L.amb + 0.62 * L.key_col)
    light_ = b * (L.amb + 1.0 * L.key_col)
    col = shadow + (mid - shadow) * lit[..., None] + (light_ - mid) * hi[..., None]
    # hachures dans l'ombre
    hz = HATCH() * (1 - lit) * _step(BIGBRUSH(), -0.3, 0.4)
    col = col * (1 - 0.38 * hz)[..., None] + C(INK) * (0.38 * hz)[..., None] * 0.3
    # liseré de lumière de dos : bande nette
    rim = np.clip(nx * L.rim[0] + ny * L.rim[1], 0, 1) * (1 - nz) ** 0.5
    rimb = _step(rim + BRUSH() * 0.05, 0.42, 0.06) * rim_w
    col = col * (1 - np.clip(rimb, 0, 1)[..., None] * 0.85) + np.clip(rimb, 0, 1)[..., None] * L.rim_col * 0.95
    if gloss:
        hx, hy, hz_ = L.key + np.array([0, 0, 1.0]); hn = math.sqrt(hx * hx + hy * hy + hz_ * hz_)
        sp = np.clip((nx * hx + ny * hy + nz * hz_) / hn, 0, 1) ** 30
        spb = _step(sp + BRUSH() * 0.06, 0.55, 0.08) * min(1.0, gloss)
        col = col * (1 - spb[..., None]) + spb[..., None] * C(spec_col)
    return col

def ink_edge(mask, w):
    """Contour à l'encre d'épaisseur variable (plus épais côté ombre / au hasard du pinceau)."""
    im = Image.fromarray((mask * 255).astype(np.uint8))
    k1 = 2 * max(1, int(w * 0.5)) + 1; k2 = 2 * max(1, int(w)) + 1
    e1 = np.asarray(im.filter(ImageFilter.MinFilter(k1)), np.float32) / 255
    e2 = np.asarray(im.filter(ImageFilter.MinFilter(k2)), np.float32) / 255
    mix = _step(BIGBRUSH(), 0.0, 0.8)
    inner = e1 * mix + e2 * (1 - mix)
    return np.clip(mask - inner, 0, 1)

_HT = None
def HATCH():
    global _HT
    if _HT is None:
        Y, X = np.mgrid[0:CH, 0:CW].astype(np.float32)
        ph = (X + Y * 1.15 + BRUSH() * 1.5) % 13
        _HT = blur(np.clip(1 - np.abs(ph - 2) / 1.4, 0, 1), 1, 1)
    return _HT

_BL = None
def BLOTCH():
    global _BL
    if _BL is None:
        b = fbm(CW, CH, 123, 4, 6); _BL = ((b - b.mean()) / (b.std() + 1e-6)).astype(np.float32)
    return _BL

_BB = None
def BIGBRUSH():
    global _BB
    if _BB is None:
        p = os.path.join(CACHE, "bigbrush.npy")
        if os.path.exists(p): _BB = np.load(p).astype(np.float32)
        else:
            _BB = brush_texture(CW, CH, 91, -35, down=14, streak=60)
            np.save(p, _BB.astype(np.float16))
    return _BB

class Canvas:
    """Calque RGBA flottant (prémultiplié) à la taille du canevas."""
    def __init__(self, w=CW, h=CH):
        self.rgb = np.zeros((h, w, 3), np.float32); self.a = np.zeros((h, w), np.float32)
    def over(self, col, mask, ao=0.0, ao_r=24, ao_dy=10, ink=0):
        if ink:
            e = ink_edge(mask, ink)
            col = col * (1 - e[..., None]) + C(INK) * e[..., None]
        if ao:
            sh = np.roll(blur(mask, ao_r), int(ao_dy), 0) * (1 - mask) * self.a
            self.rgb *= (1 - ao * sh)[..., None]
        m = mask[..., None]
        self.rgb = self.rgb * (1 - m) + col * m
        self.a = self.a + mask * (1 - self.a)
    def add(self, col, mask):
        self.rgb += col * mask[..., None]
    def paint(self, r, fine=0.02, big=0.05, hue=1.0):
        """Passage « peinture » : Kuwahara + coups de pinceau (valeur) + variations de teinte chaud/froid."""
        a = np.maximum(self.a, 1e-4)[..., None]
        straight = kuwahara(self.rgb / a, r) if r else self.rgb / a
        straight = straight * (1 + (fine * BRUSH() + big * BIGBRUSH())[..., None])
        if hue:
            hb = BLOTCH()
            straight = straight + hue * hb[..., None] * C((10, -2, -10)) + hue * np.roll(hb, 400, 0)[..., None] * C((-5, 3, 9))
        self.rgb = straight * self.a[..., None]
        return self
    def to_rgba(self):
        a = np.maximum(self.a, 1e-4)[..., None]
        out = np.dstack([np.clip(self.rgb / a, 0, 255), np.clip(self.a * 255, 0, 255)])
        return Image.fromarray(out.astype(np.uint8), "RGBA")

_BR = None
def BRUSH():
    global _BR
    if _BR is None:
        p = os.path.join(CACHE, "brush.npy")
        if os.path.exists(p): _BR = np.load(p).astype(np.float32)
        else:
            _BR = brush_texture(CW, CH, 77) * 0.6 + brush_texture(CW, CH, 78, 50) * 0.4
            np.save(p, _BR.astype(np.float16))
    return _BR

def brush_texture(w, h, seed, ang=-30, down=2, streak=14):
    """Texture de coups de pinceau (bruit étiré dans une direction)."""
    rng = np.random.default_rng(seed)
    n = Image.fromarray((rng.random((h // down, w // down)) * 255).astype(np.uint8)).resize((w, h), Image.BILINEAR)
    big = n.rotate(ang, resample=Image.BILINEAR, expand=True)
    a = np.asarray(big, np.float32)
    a = box1(a, streak, 1)
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).rotate(-ang, resample=Image.BILINEAR)
    bw, bh = im.size
    im = im.crop(((bw - w) // 2, (bh - h) // 2, (bw - w) // 2 + w, (bh - h) // 2 + h))
    a = np.asarray(im, np.float32) / 255
    return (a - a.mean()) / (a.std() + 1e-6)

# ================================================================ décors
def sky(top, mid, hor, sun, sun_col, hor_y, seed=1, clouds=0.6, rays=0.5):
    Y = np.linspace(0, 1, CH)[:, None] * np.ones((1, CW), np.float32)
    X = np.ones((CH, 1), np.float32) * np.linspace(0, 1, CW)[None, :]
    hy = hor_y / CH
    k1 = np.clip(Y / hy, 0, 1)
    col = np.where((k1 < 0.55)[..., None], lerp(C(top), C(mid), np.clip(k1 / 0.55, 0, 1)[..., None] ** 1.2),
                   lerp(C(mid), C(hor), np.clip((k1 - 0.55) / 0.45, 0, 1)[..., None] ** 1.4))
    sx, sy = sun[0] / CW, sun[1] / CH
    d = np.sqrt(((X - sx) * CW / CH) ** 2 + (Y - sy) ** 2)
    glow = np.exp(-(d / 0.09) ** 2) * 0.9 + np.exp(-(d / 0.35) ** 2) * 0.45
    col = col + glow[..., None] * C(sun_col)
    if clouds:
        n = fbm(CW, CH, seed, 6, 3, aspect=0.45)
        n2 = fbm(CW, CH, seed, 6, 3, aspect=0.45)
        shift = np.roll(np.roll(n, 18, 0), int(-18 * (sx - 0.5) * 2), 1)
        band = np.exp(-((Y - hy * 0.55) / 0.22) ** 2)
        dens = np.clip((n - 0.5) * 4 * band, 0, 1) * clouds
        lit = np.clip((n - shift) * 9 + 0.4, 0, 1)
        ccol = lerp(C(top) * 0.8 + C(mid) * 0.2, C(sun_col) * 0.9 + 40, lit[..., None]) * (1 + glow[..., None] * 0.6)
        col = col * (1 - dens[..., None]) + ccol * dens[..., None]
        col += ((n2 - 0.5) * 18)[..., None]
    if rays:
        ang = np.arctan2(Y * CH - sun[1], X * CW - sun[0])
        rng = np.random.default_rng(seed + 9)
        nr = np.interp((ang + math.pi) / (2 * math.pi) * 90, np.arange(91), rng.random(91))
        rr = np.clip((nr - 0.45) * 2.4, 0, 1) * np.exp(-d / 0.55) * rays
        col = col + rr[..., None] * C(sun_col) * 0.55
    return np.clip(col, 0, 400)

def mountains(img, y0, amp, seed, col_dark, col_lit, haze, haze_k, light_x=1.0, snow=0.0):
    Y = np.arange(CH)[:, None] * np.ones((1, CW))
    r = ridge1d(CW, seed, 6, 2) ** 1.5
    h = (y0 - amp * r)
    mask = np.clip(Y - h[None, :] + 0.5, 0, 1).astype(np.float32)
    hf = fbm(CW, CH, seed + 50, 6, 5) * 90 + (1 - np.abs(2 * fbm(CW, CH, seed + 51, 5, 9) - 1)) * 40
    gy, gx = np.gradient(hf.astype(np.float32))
    shade_ = np.clip(-gx * light_x * 0.6 - gy * 0.25 + 0.35, 0, 1)
    depth = np.clip((Y - h[None, :]) / (amp * 1.6), 0, 1)
    col = lerp(C(col_dark), C(col_lit), shade_[..., None])
    if snow:
        sa = np.clip((shade_ - 0.55) * 3, 0, 1) * np.clip(1 - depth * 2, 0, 1) * snow
        col = lerp(col, C((230, 225, 235)), sa[..., None])
    col = col * (1 - 0.35 * depth[..., None])
    col = lerp(col, C(haze), haze_k)
    # liseré de lumière sur les crêtes
    edge = np.clip(1 - (Y - h[None, :]) / 6, 0, 1) * mask
    col = col + edge[..., None] * C(col_lit) * 0.5
    return img * (1 - mask[..., None]) + col * mask[..., None], mask

def rock_mass(poly, light, base=(70, 64, 72), seed=3, puff=60):
    """Masse rocheuse peinte (falaise, plateforme)."""
    m = mask_from(lambda d, s: d.polygon(S(poly, s), fill=255))
    bump = fbm(CW, CH, seed, 6, 6) * 30 + (1 - np.abs(2 * fbm(CW, CH, seed + 1, 5, 14) - 1)) * 18
    col = shade(m, base, light, puff=puff, bump=bump, bump_k=1.0, rim_w=1.2)
    return col, m

# ================================================================ personnages
CREAM = (238, 226, 204); RED = (205, 40, 44)
def hero(light, x, gy, s, expr="determined", cape=True, glow=1.0, cape_dir=-1, gear=True):
    """La mascotte de la série en version héroïque : manette crème, cape rouge, boutons lumineux.
    Renvoie dict de calques : cape (Canvas), body (Canvas), emis (Canvas additif), bbox de la cape."""
    bw, bh = 300 * s, 180 * s
    bot = gy - 48 * s + 8 * s; top = bot - bh; cy = (top + bot) / 2
    out = {}
    if cape:
        cv = Canvas()
        sgn = cape_dir
        poly = [(x - sgn * bw * 0.3, top + 25 * s), (x + sgn * bw * 0.5, top + 8 * s), (x + sgn * bw * 1.0, top + 30 * s),
                (x + sgn * bw * 1.45, top + 120 * s), (x + sgn * bw * 1.6, gy - 70 * s), (x + sgn * bw * 1.25, gy - 20 * s),
                (x + sgn * bw * 1.0, gy - 80 * s), (x + sgn * bw * 0.7, gy - 10 * s), (x + sgn * bw * 0.2, bot)]
        m = mask_from(lambda d, ss: d.polygon(S(poly, ss), fill=255))
        folds = np.sin(np.arange(CW)[None, :] / (22 * s) + np.arange(CH)[:, None] / (90 * s)) * 6
        col = shade(m, (176, 26, 36), light, puff=30 * s, bump=folds.astype(np.float32), bump_k=1.0, rim_w=1.3)
        cv.over(col, m, ink=4 * s + 2); out["cape"] = cv
        out["cape_box"] = (int(min(p[0] for p in poly)) - 40, int(top - 40 * s), int(max(p[0] for p in poly)) + 40, int(gy + 10))
    cv = Canvas()
    def part(pts, base, puff, gloss=0.3, rim=1.0):
        m = mask_from(lambda d, ss: d.polygon(S(pts, ss), fill=255))
        cv.over(shade(m, base, light, puff=puff, gloss=gloss, rim_w=rim), m, ao=0.5, ao_r=14 * s, ao_dy=6 * s, ink=4 * s + 2)
        return m
    for lx in (-70 * s, 70 * s):
        part(rrect_pts(x + lx - 22 * s, bot - 20 * s, x + lx + 22 * s, gy, 16 * s), CREAM, 10 * s)
    for side in (-1, 1):
        part(ell_pts(x + side * (bw / 2 + 4 * s), cy + 34 * s, 36 * s, 54 * s, side * -0.35), CREAM, 22 * s)
    body = part(rrect_pts(x - bw / 2, top, x + bw / 2, bot, 60 * s), CREAM, 45 * s, gloss=0.5)
    # ombre portée de la cape / occlusion légère sur le haut du corps
    # croix + boutons (rouge brillant) + yeux
    px, py = x - 102 * s, cy + 22 * s
    cross = [(px - 9 * s, py - 26 * s), (px + 9 * s, py - 26 * s), (px + 9 * s, py - 9 * s), (px + 26 * s, py - 9 * s),
             (px + 26 * s, py + 9 * s), (px + 9 * s, py + 9 * s), (px + 9 * s, py + 26 * s), (px - 9 * s, py + 26 * s),
             (px - 9 * s, py + 9 * s), (px - 26 * s, py + 9 * s), (px - 26 * s, py - 9 * s), (px - 9 * s, py - 9 * s)]
    part(cross, (225, 40, 40), 6 * s, gloss=0.8)
    for bx, by in ((x + 92 * s, cy + 6 * s), (x + 122 * s, cy + 36 * s)):
        part(ell_pts(bx, by, 14 * s, 14 * s), (230, 44, 44), 8 * s, gloss=1.0)
    ex, ey = 46 * s, cy - 18 * s
    eyes = []
    for side in (-1, 1):
        cx_ = x + side * ex
        if expr == "shock":
            eyes.append(ell_pts(cx_, ey, 16 * s, 18 * s))
        else:
            eyes.append(ell_pts(cx_, ey, 10 * s, 19 * s))
    for e in eyes:
        m = mask_from(lambda d, ss: d.polygon(S(e, ss), fill=255)); cv.over(np.full(m.shape + (3,), 22, np.float32), m)
    for side in (-1, 1):
        cx_ = x + side * ex
        m = mask_from(lambda d, ss: d.ellipse(((cx_ + 3 * s - 4 * s) * ss, (ey - 9 * s - 4 * s) * ss, (cx_ + 3 * s + 4 * s) * ss, (ey - 9 * s + 4 * s) * ss), fill=255))
        cv.over(np.full(m.shape + (3,), 250, np.float32), m)
        br = None
        if expr in ("determined", "strain"):
            br = [(cx_ - side * 22 * s, ey - 26 * s), (cx_ + side * 16 * s, ey - 40 * s), (cx_ + side * 16 * s, ey - 31 * s), (cx_ - side * 22 * s, ey - 18 * s)]
        elif expr == "sad":
            br = [(cx_ - side * 22 * s, ey - 46 * s), (cx_ + side * 16 * s, ey - 32 * s), (cx_ + side * 16 * s, ey - 24 * s), (cx_ - side * 22 * s, ey - 38 * s)]
        if br:
            m = mask_from(lambda d, ss: d.polygon(S(br, ss), fill=255)); cv.over(np.full(m.shape + (3,), 30, np.float32), m)
    my = cy + 32 * s
    if expr == "shock": mouth = ell_pts(x, my + 4 * s, 11 * s, 13 * s)
    elif expr == "sad": mouth = [(x - 16 * s, my + 10 * s), (x, my), (x + 16 * s, my + 10 * s), (x + 14 * s, my + 13 * s), (x, my + 5 * s), (x - 14 * s, my + 13 * s)]
    elif expr == "strain": mouth = [(x - 18 * s, my), (x + 18 * s, my), (x + 18 * s, my + 12 * s), (x - 18 * s, my + 12 * s)]
    elif expr == "happy": mouth = [(x - 18 * s, my - 2 * s), (x + 18 * s, my - 2 * s), (x, my + 18 * s)]
    else: mouth = [(x - 13 * s, my), (x + 13 * s, my), (x + 9 * s, my + 5 * s), (x - 9 * s, my + 5 * s)]
    m = mask_from(lambda d, ss: d.polygon(S(mouth, ss), fill=255)); cv.over(np.full(m.shape + (3,), 30, np.float32), m)
    lens = np.zeros((CH, CW), np.float32)
    if gear:
        # sangle des lunettes sur le haut du corps
        part([(x - bw / 2 + 14 * s, top + 2 * s), (x + bw / 2 - 14 * s, top - 2 * s), (x + bw / 2 - 10 * s, top + 16 * s), (x - bw / 2 + 10 * s, top + 20 * s)],
             (86, 52, 44), 6 * s, gloss=0.2)
        for gx_ in (x - 52 * s, x + 30 * s):
            ring = mask_from(lambda d, ss: d.ellipse(((gx_ - 30 * s) * ss, (top - 42 * s) * ss, (gx_ + 30 * s) * ss, (top + 16 * s) * ss), fill=255))
            cv.over(shade(ring, (214, 162, 70), light, puff=10 * s, gloss=1.0, rim_w=1.2), ring, ink=3 * s + 1)
            ln = mask_from(lambda d, ss: d.ellipse(((gx_ - 19 * s) * ss, (top - 31 * s) * ss, (gx_ + 19 * s) * ss, (top + 5 * s) * ss), fill=255))
            lc = np.broadcast_to(C((120, 50, 190)), ln.shape + (3,)) * (0.8 + 0.5 * np.clip(1 - normals(ln, 10 * s)[2], 0, 1))[..., None]
            cv.over(lc, ln)
            hl = mask_from(lambda d, ss: d.ellipse(((gx_ - 10 * s) * ss, (top - 25 * s) * ss, (gx_ - 2 * s) * ss, (top - 15 * s) * ss), fill=255))
            cv.over(np.broadcast_to(C((240, 220, 255)), hl.shape + (3,)), hl)
            lens += ln
        # ceinture + boucle dorée
        part([(x - bw / 2 + 2 * s, bot - 36 * s), (x + bw / 2 - 2 * s, bot - 42 * s), (x + bw / 2 - 4 * s, bot - 18 * s), (x - bw / 2 + 4 * s, bot - 12 * s)],
             (70, 44, 36), 6 * s, gloss=0.2)
        bk = rrect_pts(x + 40 * s, bot - 48 * s, x + 82 * s, bot - 8 * s, 6 * s)
        part(bk, (220, 170, 70), 5 * s, gloss=1.0)
        hole = mask_from(lambda d, ss: d.rectangle(((x + 50 * s) * ss, (bot - 38 * s) * ss, (x + 72 * s) * ss, (bot - 18 * s) * ss), fill=255))
        cv.over(np.broadcast_to(C((60, 38, 30)), hole.shape + (3,)), hole)
    out["lens"] = blur(lens, 20 * s) * 1.6
    out["body"] = cv
    # lueurs (additif) : boutons + croix
    em = np.zeros((CH, CW), np.float32)
    for bx, by in ((x + 92 * s, cy + 6 * s), (x + 122 * s, cy + 36 * s), (px, py)):
        em += mask_from(lambda d, ss: d.ellipse(((bx - 16 * s) * ss, (by - 16 * s) * ss, (bx + 16 * s) * ss, (by + 16 * s) * ss), fill=255))
    out["emis"] = blur(em, 26 * s) * 2.2 * glow
    out["top"] = top
    return out

def golem(light, x, gy, s, seed=40):
    """Colosse de pierre générique (original) : rochers empilés, yeux et failles de magma."""
    rng = np.random.default_rng(seed)
    cv = Canvas()
    parts = [  # (dx, dy, rx, ry) en unités
        (-180, -210, 135, 190), (180, -210, 135, 190),            # jambes
        (0, -430, 240, 130),                                        # bassin
        (-420, -590, 115, 170), (420, -590, 115, 170),              # bras
        (0, -700, 330, 250),                                        # torse
        (-340, -830, 160, 135), (340, -830, 160, 135),              # épaules
        (-450, -350, 150, 130), (450, -350, 150, 130),              # poings
        (0, -1010, 165, 135),                                       # tête
    ]
    bump = fbm(CW, CH, seed, 6, 8) * 40 + (1 - np.abs(2 * fbm(CW, CH, seed + 1, 5, 20) - 1)) * 25
    cracks = np.zeros((CH, CW), np.float32)
    for i, (dx, dy, rx, ry) in enumerate(parts):
        n = 11
        pts = [(x + dx * s + math.cos(a) * rx * s * rng.uniform(0.82, 1.08), gy + dy * s + math.sin(a) * ry * s * rng.uniform(0.82, 1.08))
               for a in (2 * math.pi * k / n + rng.uniform(-0.1, 0.1) for k in range(n))]
        m = mask_from(lambda d, ss: d.polygon(S(pts, ss), fill=255))
        tint = rng.uniform(0.85, 1.1)
        cv.over(shade(m, (130 * tint, 128 * tint, 136 * tint), light, puff=70 * s, bump=bump, bump_k=1.0, rim_w=1.4), m,
                ao=0.75, ao_r=30 * s, ao_dy=14 * s, ink=6 * s + 2)
        # failles lumineuses
        if i in (5, 10, 6, 7):
            for _ in range(3):
                cx0, cy0 = x + dx * s + rng.uniform(-0.5, 0.5) * rx * s, gy + dy * s + rng.uniform(-0.5, 0.5) * ry * s
                pts2 = [(cx0, cy0)]
                for _k in range(5):
                    cx0 += rng.uniform(-30, 30) * s; cy0 += rng.uniform(20, 45) * s; pts2.append((cx0, cy0))
                cm = mask_from(lambda d, ss: d.line(S(pts2, ss), fill=255, width=int(9 * s * ss)))
                cracks += cm * m
    cracks = np.clip(cracks, 0, 1)
    cv.over(np.broadcast_to(C((255, 150, 50)), cracks.shape + (3,)) * 1.0, cracks)
    hx, hy = x, gy - 1010 * s
    eyes = np.zeros((CH, CW), np.float32)
    for k in (-1, 1):
        ep = [(hx + k * 30 * s, hy - 6 * s), (hx + k * 96 * s, hy - 30 * s), (hx + k * 90 * s, hy + 6 * s), (hx + k * 34 * s, hy + 14 * s)]
        eyes += mask_from(lambda d, ss: d.polygon(S(ep, ss), fill=255))
    cv.over(np.broadcast_to(C((255, 230, 140)), eyes.shape + (3,)), np.clip(eyes, 0, 1))
    emis = blur(np.clip(eyes, 0, 1), 30 * s) * 3 + blur(cracks, 18 * s) * 1.6
    return {"body": cv, "emis": emis}

def trophy(light, x, gy, s):
    cv = Canvas()
    gold = (230, 170, 60)
    def part(pts, base, puff, gloss=1.0):
        m = mask_from(lambda d, ss: d.polygon(S(pts, ss), fill=255))
        nx, ny, nz = normals(m, puff)
        # métal : bandes de reflet d'environnement selon la normale
        env = _step(nx + BIGBRUSH() * 0.04, -0.25, 0.06) - 0.5 * _step(nx, 0.35, 0.06)
        col = shade(m, base, light, puff=puff, gloss=gloss, rim_w=1.5) * (0.8 + 0.35 * env[..., None])
        cv.over(col, m, ink=5 * s + 2); return m
    part(rrect_pts(x - 190 * s, gy - 110 * s, x + 190 * s, gy, 14 * s), (70, 50, 40), 30 * s, 0.3)
    part(rrect_pts(x - 150 * s, gy - 150 * s, x + 150 * s, gy - 100 * s, 10 * s), gold, 20 * s)
    part([(x - 30 * s, gy - 150 * s), (x + 30 * s, gy - 150 * s), (x + 18 * s, gy - 280 * s), (x - 18 * s, gy - 280 * s)], gold, 18 * s)
    for k in (-1, 1):
        ring = mask_from(lambda d, ss: d.ellipse(((x + k * 190 * s - 75 * s) * ss, (gy - 600 * s) * ss, (x + k * 190 * s + 75 * s) * ss, (gy - 420 * s) * ss), outline=255, width=int(26 * s * ss)))
        nx, ny, nz = normals(ring, 12 * s)
        cv.over(shade(ring, gold, light, puff=12 * s, gloss=1.0, rim_w=1.5), ring, ink=4 * s + 2)
    cup = [(x - 230 * s, gy - 680 * s), (x + 230 * s, gy - 680 * s), (x + 200 * s, gy - 450 * s), (x + 70 * s, gy - 290 * s),
           (x - 70 * s, gy - 290 * s), (x - 200 * s, gy - 450 * s)]
    part(cup, gold, 70 * s)
    rim_ = ell_pts(x, gy - 680 * s, 230 * s, 34 * s)
    part(rim_, (255, 214, 120), 14 * s)
    inner = ell_pts(x, gy - 676 * s, 200 * s, 22 * s)
    m = mask_from(lambda d, ss: d.polygon(S(inner, ss), fill=255)); cv.over(np.broadcast_to(C((70, 40, 16)), m.shape + (3,)), m)
    return {"body": cv, "emis": None}

# ================================================================ texte doré
SWASH = {"gold": (226, 52, 120), "teal": (40, 190, 190), "orange": (240, 120, 40)}
def title_img(txt, size, track=0.03, style="gold"):
    """Titre façon affiche peinte : lettres crème à l'encre, coup de pinceau néon derrière, léger décalage d'impression."""
    f = ImageFont.truetype(F_TITLE, size)
    widths = [f.getlength(ch) for ch in txt]
    pad = int(size * 0.45)
    tw = int(sum(widths) + track * size * (len(txt) - 1)) + 2 * pad
    th = int(size * 1.35) + 2 * pad
    m = Image.new("L", (tw, th), 0); d = ImageDraw.Draw(m)
    xx = pad
    for ch, w_ in zip(txt, widths):
        d.text((xx, pad), ch, font=f, fill=255); xx += w_ + track * size
    ma = np.asarray(m, np.float32) / 255
    sw_ = max(2, size // 16)
    stroke = np.asarray(m.filter(ImageFilter.MaxFilter(2 * sw_ + 1)), np.float32) / 255
    # coup de pinceau (brosse sèche) derrière le texte
    rng = np.random.default_rng(len(txt) * 7 + size)
    yy, xs = np.mgrid[0:th, 0:tw].astype(np.float32)
    top = th * 0.36 + np.interp(xs[0], np.linspace(0, tw, 9), rng.uniform(-1, 1, 9)) * size * 0.07
    bot = th * 0.86 + np.interp(xs[0], np.linspace(0, tw, 9), rng.uniform(-1, 1, 9)) * size * 0.07
    sw = ((yy > top[None, :]) & (yy < bot[None, :])).astype(np.float32)
    rows = np.interp(yy[:, 0], np.arange(0, th, 3), rng.random(len(range(0, th, 3))))[:, None]
    dry = np.clip(0.75 + rows * 0.5 - (np.abs(xs - tw / 2) / (tw / 2)) ** 6 * rng.uniform(0.5, 1.2, (th, 1)), 0, 1)
    l0 = pad * 0.3 + rng.uniform(0, pad * 0.4, (th, 1)); r0 = tw - pad * 0.3 - rng.uniform(0, pad * 0.6, (th, 1))
    sw = sw * dry * ((xs > l0) & (xs < r0))
    sw = blur(sw, 1, 1)
    scol = C(SWASH.get(style, SWASH["gold"])) if isinstance(style, str) else C(style)
    fill = C((246, 238, 222)) * (1 - 0.12 * np.clip(yy / th, 0, 1))[..., None]
    rgb = np.zeros((th, tw, 3), np.float32); A = np.zeros((th, tw), np.float32)
    # ombre portée décalée (impression)
    off = np.roll(np.roll(stroke, int(size * 0.05), 0), int(size * 0.04), 1)
    for col, msk in ((scol, sw * 0.92), (C(INK), off * 0.7), (C(INK), stroke), (fill, ma)):
        rgb = rgb * (1 - msk[..., None]) + col * msk[..., None]
        A = A + msk * (1 - A)
    RGB = rgb / np.maximum(A, 1e-4)[..., None]
    return Image.fromarray(np.dstack([np.clip(RGB, 0, 255), np.clip(A * 255, 0, 255)]).astype(np.uint8), "RGBA")

def sub_img(txt, size, color=(245, 238, 225), track=0.18):
    f = ImageFont.truetype(F_SUB, size)
    widths = [f.getlength(ch) for ch in txt]
    tw = int(sum(widths) + track * size * (len(txt) - 1)) + 60
    th = int(size * 1.5) + 40
    m = Image.new("L", (tw, th), 0); d = ImageDraw.Draw(m); xx = 30
    for ch, w_ in zip(txt, widths):
        d.text((xx, 20), ch, font=f, fill=255); xx += w_ + track * size
    sh = m.filter(ImageFilter.MaxFilter(2 * max(2, size // 14) + 1))
    im = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    im.paste(Image.new("RGBA", (tw, th), INK + (255,)), (0, 0), sh)
    im.paste(Image.new("RGBA", (tw, th), color + (255,)), (0, 0), m)
    return im

_TCACHE = {}
def put_title(frame, txt, size, y, tin, tout, t, style="gold", kind="title", x=None):
    if t < tin or t > tout + 0.4: return
    key = (txt, size, style, kind)
    if key not in _TCACHE:
        _TCACHE[key] = title_img(txt, size, style=style) if kind == "title" else sub_img(txt, size, style if isinstance(style, tuple) else (245, 238, 225))
    im = _TCACHE[key]
    if im.width > 1010:
        k = 1010 / im.width; im = im.resize((1010, int(im.height * k)), Image.LANCZOS); _TCACHE[key] = im
    p = out_cubic(prog(t, tin, tin + 0.45))
    q = 1 - prog(t, tout, tout + 0.14)
    a = p * q
    if a <= 0.01: return
    sc = 1.18 - 0.18 * p
    w2, h2 = int(im.width * sc), int(im.height * sc)
    im2 = im.resize((w2, h2), Image.BICUBIC)
    if a < 1:
        al = im2.getchannel("A").point(lambda v: int(v * a)); im2.putalpha(al)
    # reflet qui balaie le titre
    if kind == "title":
        sp = prog(t, tin + 0.25, tin + 1.0)
        if 0 < sp < 1:
            X = np.arange(w2)[None, :] - (sp * (w2 + 400) - 200) - np.arange(h2)[:, None] * 0.4
            band = np.exp(-(X / 40) ** 2) * 0.8
            arr = np.asarray(im2, np.float32).copy()
            arr[..., :3] = np.clip(arr[..., :3] + band[..., None] * 255, 0, 255)
            im2 = Image.fromarray(arr.astype(np.uint8), "RGBA")
    cx = W / 2 if x is None else x
    frame.alpha_composite(im2, (int(cx - w2 / 2), int(y - h2 / 2)))

# ================================================================ particules, finitions
def embers(frame_arr, t, seed, n, col, area=(0, 0, W, H), up=60, size=(2, 6), drift=30):
    rng = np.random.default_rng(seed)
    x0, y0, x1, y1 = area
    glow = np.zeros((H // 2, W // 2), np.float32)
    for i in range(n):
        bx, by = rng.uniform(x0, x1), rng.uniform(y0, y1)
        sp, ph, r = rng.uniform(0.5, 1.5), rng.uniform(0, 6.28), rng.uniform(*size)
        y = (by - t * up * sp - y0) % (y1 - y0) + y0
        x = bx + math.sin(t * 1.3 * sp + ph) * drift
        fl = 0.6 + 0.4 * math.sin(t * 6 * sp + ph)
        xi, yi = int(x / 2), int(y / 2)
        rr = max(1, int(r))
        if 0 <= xi < W // 2 and 0 <= yi < H // 2:
            glow[max(0, yi - rr):yi + rr + 1, max(0, xi - rr):xi + rr + 1] += fl
    g = blur(glow, 3, 2) * 3 + glow * 0.8
    g = np.asarray(Image.fromarray(np.clip(g * 255, 0, 255).astype(np.uint8)).resize((W, H), Image.BILINEAR), np.float32) / 255
    frame_arr += g[..., None] * C(col)

def finish(arr, t, vign=0.6, bloom=0.18, grain=5.0, grade=None):
    small = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).resize((W // 4, H // 4), Image.BILINEAR)
    s_arr = np.asarray(small, np.float32)
    hi = np.clip(s_arr - 170, 0, 255) * 1.6
    hb = blur(hi, 10, 2)
    hb = np.asarray(Image.fromarray(np.clip(hb, 0, 255).astype(np.uint8)).resize((W, H), Image.BILINEAR), np.float32)
    arr = arr + hb * bloom
    if grade is not None: arr = arr * C(grade[0]) + C(grade[1])
    # courbe de contraste douce
    x = np.clip(arr / 255, 0, 1.4)
    arr = (x - 0.5) * 1.08 + 0.5
    arr = np.clip(arr, 0, 1) * 255
    arr *= VIG[..., None] ** vign
    arr[..., 0] = np.roll(arr[..., 0], 2, 1); arr[..., 2] = np.roll(arr[..., 2], -2, 1)
    rng = np.random.default_rng(int(t * FPS) % 7)
    arr += (GRAIN[rng.integers(0, 3)] - 0.5)[..., None] * grain
    return np.clip(arr, 0, 255).astype(np.uint8)

VIG = GRAIN = None
def init_fx():
    global VIG, GRAIN
    if VIG is None:
        Y, X = np.mgrid[0:H, 0:W].astype(np.float32)
        d = np.sqrt(((X - W / 2) / (W * 0.62)) ** 2 + ((Y - H * 0.48) / (H * 0.62)) ** 2)
        VIG = np.clip(1.15 - d ** 2 * 0.75, 0.25, 1).astype(np.float32)
        rng = np.random.default_rng(3)
        GRAIN = [rng.random((H, W)).astype(np.float32) for _ in range(3)]

# ================================================================ caméra / composition
def cam_layer(img, zoom, px, py, rot=0.0):
    """Recadre un calque du canevas (CW×CH) vers l'image (W×H) : zoom autour du centre + décalage."""
    cx, cy = CW / 2 + px, CH / 2 + py
    iz = 1 / zoom
    if rot:
        c, s_ = math.cos(math.radians(rot)) * iz, math.sin(math.radians(rot)) * iz
        a, b, d_, e = c, -s_, s_, c
    else:
        a, b, d_, e = iz, 0, 0, iz
    data = (a, b, cx - a * W / 2 - b * H / 2, d_, e, cy - d_ * W / 2 - e * H / 2)
    return img.transform((W, H), Image.AFFINE, data, resample=Image.BILINEAR)

def cape_wave(img, box, t, amp=10, cape_dir=-1):
    x0, y0, x1, y1 = [int(v) for v in box]
    x0, y0 = max(0, x0), max(0, y0); x1, y1 = min(CW, x1), min(CH, y1)
    reg = np.asarray(img.crop((x0, y0, x1, y1)))
    h, w = reg.shape[:2]
    out = np.empty_like(reg)
    for yy in range(h):
        k = yy / h
        sh = int(math.sin(t * 5 - yy / 38) * amp * k)
        out[yy] = np.roll(reg[yy], sh, axis=0)
    # vagues horizontales (bout de la cape)
    xs = np.arange(w)
    far = (xs / w) if cape_dir > 0 else (1 - xs / w)
    dy = (np.sin(t * 6 - xs / 50) * amp * 0.8 * far).astype(int)
    rows = (np.arange(h)[:, None] - dy[None, :]).clip(0, h - 1)
    out = out[rows, xs[None, :]]
    im = img.copy(); im.paste(Image.fromarray(out, "RGBA"), (x0, y0))
    return im


# ================================================================ ville peinte (3 plans) + accessoires de décor
def _flat_layer(draw_fn):
    """Dessine des aplats colorés (RGBA, 2x) -> (rgb float, alpha float) à la taille du canevas."""
    im = Image.new("RGBA", (CW * SS, CH * SS), (0, 0, 0, 0))
    draw_fn(ImageDraw.Draw(im), SS)
    im = im.resize((CW, CH), Image.LANCZOS)
    a = np.asarray(im, np.float32)
    al = a[..., 3] / 255
    return a[..., :3] / np.maximum(al, 1e-4)[..., None] * (al > 0)[..., None], al

def city(seed, x0, x1, base_y, hmin, hmax, wmin, wmax, body, side, lit_edge, win_cols, win_p, fog, fog_k,
         roofs=("flat", "pitch", "spire", "dome", "tower"), banners=0.3, chim=0.3, sun_side=1):
    rng = np.random.default_rng(seed)
    bldg = []; x = x0
    while x < x1:
        w = rng.uniform(wmin, wmax); h = rng.uniform(hmin, hmax)
        bldg.append((x, w, h, rng.choice(roofs), rng.uniform(0.85, 1.12)))
        x += w * rng.uniform(0.75, 1.0)
    chimneys = []; ban = []
    win_rects = []  # (rect, couleur ou None)
    def draw(d, k):
        for (bx, w, h, roof, tint) in bldg:
            top = base_y - h
            bc = tuple(int(min(255, c * tint)) for c in body); sc = tuple(int(c * tint) for c in side)
            sw = w * 0.22
            # face latérale (vue 3/4)
            sx0, sx1 = (bx + w, bx + w + sw) if sun_side < 0 else (bx - sw, bx)
            d.polygon(S([(sx0, top + 10), (sx1, top), (sx1, CH), (sx0, CH)], k), fill=sc + (255,))
            d.rectangle((bx * k, top * k, (bx + w) * k, CH * k), fill=bc + (255,))
            # liseré éclairé
            ex = bx + w - 5 if sun_side > 0 else bx
            d.rectangle((ex * k, top * k, (ex + 5) * k, CH * k), fill=lit_edge + (255,))
            if roof == "pitch":
                d.polygon(S([(bx - 6, top), (bx + w / 2, top - w * 0.45), (bx + w + 6, top)], k), fill=bc + (255,))
            elif roof == "spire":
                d.polygon(S([(bx + w * 0.2, top), (bx + w / 2, top - w * 1.4), (bx + w * 0.8, top)], k), fill=bc + (255,))
                d.line(S([(bx + w / 2, top - w * 1.4), (bx + w / 2, top - w * 1.4 - 60)], k), fill=bc + (255,), width=4 * k)
            elif roof == "dome":
                d.ellipse(((bx + w * 0.1) * k, (top - w * 0.4) * k, (bx + w * 0.9) * k, (top + w * 0.4) * k), fill=bc + (255,))
                d.line(S([(bx + w / 2, top - w * 0.4), (bx + w / 2, top - w * 0.4 - 40)], k), fill=bc + (255,), width=4 * k)
            elif roof == "tower":
                tw = w * 0.45; th = w * 0.9
                d.rectangle(((bx + w / 2 - tw / 2) * k, (top - th) * k, (bx + w / 2 + tw / 2) * k, top * k), fill=bc + (255,))
                d.polygon(S([(bx + w / 2 - tw / 2 - 6, top - th), (bx + w / 2, top - th - tw * 1.3), (bx + w / 2 + tw / 2 + 6, top - th)], k), fill=bc + (255,))
            else:
                d.rectangle(((bx - 4) * k, (top - 12) * k, (bx + w + 4) * k, top * k), fill=bc + (255,))
            # fenêtres (arcs)
            ww, wh = max(6, w * 0.06), max(12, w * 0.11)
            cols = max(1, int(w / (ww * 3.2))); rows = int((CH - top - 40) / (wh * 2.6))
            for r_ in range(rows):
                for c_ in range(cols):
                    wx = bx + w * 0.12 + c_ * (w * 0.76 / max(1, cols - 1) if cols > 1 else 0) - ww / 2 + (w * 0.38 if cols == 1 else 0)
                    wy = top + 40 + r_ * wh * 2.6
                    lit = rng.random() < win_p * (1.2 - 0.6 * (r_ / max(1, rows)))
                    col = tuple(win_cols[rng.integers(len(win_cols))]) if lit else tuple(int(c * 0.55) for c in bc)
                    d.rectangle((wx * k, (wy + ww / 2) * k, (wx + ww) * k, (wy + wh) * k), fill=col + (255,))
                    d.ellipse((wx * k, wy * k, (wx + ww) * k, (wy + ww) * k), fill=col + (255,))
                    if lit: win_rects.append((wx, wy, wx + ww, wy + wh, col))
            if rng.random() < banners and w > 60:
                bw_ = w * 0.28; by0 = top + 30; bh_ = min(260, h * 0.35)
                bxx = bx + w * 0.5 - bw_ / 2
                d.polygon(S([(bxx, by0), (bxx + bw_, by0), (bxx + bw_, by0 + bh_), (bxx + bw_ / 2, by0 + bh_ - bw_ * 0.35), (bxx, by0 + bh_)], k), fill=(150, 30, 80, 255))
                d.ellipse(((bxx + bw_ * 0.25) * k, (by0 + bh_ * 0.3) * k, (bxx + bw_ * 0.75) * k, (by0 + bh_ * 0.3 + bw_ * 0.5) * k), outline=(220, 170, 80, 255), width=max(1, int(bw_ * 0.08)) * k)
            if rng.random() < chim:
                cx_ = bx + w * rng.uniform(0.2, 0.8)
                d.rectangle(((cx_ - 9) * k, (top - 70) * k, (cx_ + 9) * k, top * k), fill=bc + (255,))
                chimneys.append((cx_, top - 70))
    rgb, al = _flat_layer(draw)
    # brume de profondeur (plus dense en bas) + variation de valeur
    Y = np.arange(CH, dtype=np.float32)[:, None] * np.ones((1, CW), np.float32)
    fk = np.clip(fog_k + 0.35 * (Y - (base_y - hmax)) / (CH - (base_y - hmax)), 0, 0.95)
    rgb = lerp(rgb, C(fog), fk[..., None])
    rgb = rgb * (1 + 0.06 * BLOTCH()[..., None])
    # lueur des fenêtres (émission colorée)
    em = np.zeros((CH, CW, 3), np.float32)
    if win_rects:
        im = Image.new("RGB", (CW, CH)); d = ImageDraw.Draw(im)
        for (a_, b_, c_, d_, col) in win_rects: d.rectangle((a_, b_, c_, d_), fill=col)
        e = np.asarray(im, np.float32)
        em = blur(e, 10, 2) * 0.9
        rgb = rgb + em * 0.25
    cv = Canvas(); cv.rgb = rgb * al[..., None]; cv.a = al
    return cv, em, chimneys

def graffiti_wall(seed=4):
    """Pilier sombre au premier plan avec des tags néon (gribouillis originaux)."""
    rng = np.random.default_rng(seed)
    light = Light((0.6, -0.4, 0.7), (110, 90, 120), (1, -0.2, 0), (255, 120, 190), (40, 34, 52))
    poly = [(-40, -40), (250, -40), (270, 300), (240, 900), (275, 1500), (250, CH + 40), (-40, CH + 40)]
    m = mask_from(lambda d, s: d.polygon(S(poly, s), fill=255))
    bump = fbm(CW, CH, seed, 5, 10) * 20
    cv = Canvas(); cv.over(shade(m, (78, 64, 84), light, puff=60, bump=bump, bump_k=1, rim_w=1.3), m, ink=6)
    # poutres / rivets
    for yb in (420, 1180):
        bm = mask_from(lambda d, s: d.rectangle((0, yb * s, 300 * s, (yb + 46) * s), fill=255))
        cv.over(shade(bm, (60, 48, 56), light, puff=12, gloss=0.3), bm, ink=4)
    tags = np.zeros((CH, CW), np.float32)
    for k in range(5):
        cx_, cy_ = rng.uniform(40, 210), rng.uniform(560, 1500)
        pts = []
        for i in range(7):
            pts.append((cx_ + rng.uniform(-80, 80), cy_ + rng.uniform(-70, 70)))
        tags += mask_from(lambda d, s: d.line(S(pts, s), fill=255, width=int(9 * s), joint="curve"))
    # une croix et une flèche taguées
    tags += mask_from(lambda d, s: (d.line(S([(60, 700), (200, 860)], s), fill=255, width=12 * s), d.line(S([(200, 700), (60, 860)], s), fill=255, width=12 * s)))
    tags = np.clip(tags, 0, 1) * m
    cv.over(np.broadcast_to(C((255, 70, 170)), tags.shape + (3,)), tags * 0.9)
    return cv, blur(tags, 12) * 1.2

def railing(light, y, seed=9):
    cv = Canvas()
    parts = [rrect_pts(-60, y, CW + 60, y + 54, 16), rrect_pts(-60, y + 230, CW + 60, y + 270, 12)]
    for px_ in range(40, CW, 300):
        parts.append(rrect_pts(px_, y + 20, px_ + 52, CH + 40, 10))
    for pts in parts:
        m = mask_from(lambda d, s: d.polygon(S(pts, s), fill=255))
        cv.over(shade(m, (58, 50, 62), light, puff=18, gloss=0.6, rim_w=1.4, bump=fbm(CW, CH, seed, 4, 30) * 6, bump_k=1), m, ink=5)
    for px_ in range(40, CW, 300):
        for yy in (y + 26, y + 240):
            rv = mask_from(lambda d, s: d.ellipse(((px_ + 14) * s, (yy - 8) * s, (px_ + 38) * s, (yy + 16) * s), fill=255))
            cv.over(shade(rv, (200, 160, 80), light, puff=6, gloss=1.0), rv, ink=2)
    return cv

def puff_sprite(seed, col=(70, 60, 84)):
    n = 300
    rng = np.random.default_rng(seed)
    light = Light((0.5, -0.6, 0.6), (160, 140, 170), (-0.8, 0.3, 0), (160, 255, 170), (60, 50, 70))
    def draw(d, s):
        for _ in range(9):
            cx_, cy_ = rng.uniform(90, 210), rng.uniform(100, 200); r = rng.uniform(40, 80)
            d.ellipse(((cx_ - r) * s, (cy_ - r) * s, (cx_ + r) * s, (cy_ + r) * s), fill=255)
    m = mask_from(draw, n, n)
    nx, ny, nz = normals(m, 40)
    kd = np.clip(nx * 0.5 - ny * 0.6 + nz * 0.6, 0, 1)
    tone = _step(kd + 0.05 * np.asarray(Image.fromarray(((np.random.default_rng(seed).random((n // 6, n // 6))) * 255).astype(np.uint8)).resize((n, n), Image.BICUBIC), np.float32) / 255, 0.6, 0.08)
    rgb = lerp(C(col) * 0.7, C(col) * 1.5 + 20, tone[..., None])
    a = blur(m, 3, 1) * 0.92
    return Image.fromarray(np.dstack([np.clip(rgb, 0, 255), np.clip(a * 255, 0, 255)]).astype(np.uint8), "RGBA")

_PUFF = {}
def smoke(img, chimneys, tq, seed, scale=1.0, speed=0.18, n=7, col=(70, 60, 84), drift=110):
    """Panaches de fumée peints qui montent (animés en 12 i/s)."""
    if seed not in _PUFF: _PUFF[seed] = puff_sprite(seed, col)
    sp = _PUFF[seed]
    for ci, (cx_, cy_) in enumerate(chimneys):
        for k in range(n):
            age = (tq * speed + k / n + ci * 0.37) % 1
            sc = (0.25 + 1.3 * age) * scale
            a = math.sin(math.pi * age) * 0.5
            w_ = max(4, int(sp.width * sc))
            im = sp.resize((w_, w_), Image.BILINEAR).rotate(k * 47 + age * 60, resample=Image.BILINEAR)
            if a < 1:
                im.putalpha(im.getchannel("A").point(lambda v: int(v * a)))
            x = cx_ + drift * age ** 1.4 - w_ / 2
            y = cy_ - 520 * scale * age - w_ * 0.6
            img.alpha_composite(im, (int(x), int(y)))

def splat_mask(seed, w=W, h=H):
    """Grande tache de peinture (forme de base unitaire, rayon 1 = 300 px)."""
    rng = np.random.default_rng(seed)
    def draw(d, s):
        cx_, cy_ = w / 2, h / 2
        pts = []
        for i in range(64):
            a = 2 * math.pi * i / 64
            r = 300 * (0.75 + 0.25 * rng.random()) * (1.6 if rng.random() < 0.12 else 1)
            pts.append((cx_ + math.cos(a) * r, cy_ + math.sin(a) * r))
        d.polygon(S(pts, s), fill=255)
        for _ in range(26):
            a = rng.uniform(0, 6.28); r = rng.uniform(330, 520); rr = rng.uniform(8, 34)
            d.ellipse(((cx_ + math.cos(a) * r - rr) * s, (cy_ + math.sin(a) * r - rr) * s, (cx_ + math.cos(a) * r + rr) * s, (cy_ + math.sin(a) * r + rr) * s), fill=255)
        for _ in range(6):  # coulures
            x_ = cx_ + rng.uniform(-200, 200); L_ = rng.uniform(120, 300)
            d.rounded_rectangle(((x_ - 14) * s, cy_ * s, (x_ + 14) * s, (cy_ + 280 + L_) * s), 14 * s, fill=255)
    return mask_from(draw, w, h)

_SPL = {}
def tr_splat(A, N, p, col=(226, 52, 120), seed=3):
    """Transition : une tache de peinture néon gicle, couvre l'écran, puis une 2e tache révèle la scène suivante."""
    if seed not in _SPL: _SPL[seed] = (Image.fromarray((splat_mask(seed) * 255).astype(np.uint8)), Image.fromarray((splat_mask(seed + 1) * 255).astype(np.uint8)))
    m1, m2 = _SPL[seed]
    def scaled(m, k, cx_=W / 2, cy_=H / 2):
        k = max(0.01, k)
        return m.transform((W, H), Image.AFFINE, (1 / k, 0, W / 2 - cx_ / k, 0, 1 / k, H / 2 - cy_ / k), resample=Image.BILINEAR)
    paint_ = Image.new("RGB", (W, H), col)
    pa = np.asarray(paint_, np.float32) * (1 + 0.12 * BIGBRUSH()[M:M + H, M:M + W, None])
    paint_ = Image.fromarray(np.clip(pa, 0, 255).astype(np.uint8))
    if p < 0.5:
        k = out_cubic(p / 0.5) * 4.2
        return Image.composite(paint_, A, scaled(m1, k, W * 0.55, H * 0.45))
    k = out_cubic((p - 0.5) / 0.5) * 4.2
    return Image.composite(N, paint_, scaled(m2, k, W * 0.45, H * 0.55))

# ================================================================ scènes (peintes une fois, en cache)
def save_canvas(cv, name, paint_r, **kw):
    if paint_r: cv.paint(paint_r, **kw)
    cv.to_rgba().save(os.path.join(CACHE, name + ".png"))

def build_A():
    """Accroche : le héros en contre-plongée sur une passerelle, la ville peinte derrière (lumière dorée, néons violets/verts)."""
    sun = (1250, 160)
    light = Light((0.45, -0.55, 0.7), (235, 200, 160), (-0.95, -0.2, 0.0), (190, 120, 255), (78, 70, 112))
    img = sky((44, 50, 110), (124, 112, 176), (206, 176, 196), sun, (255, 222, 170), 1300, seed=12, clouds=1.0, rays=0.2)
    bg = Canvas(); bg.rgb = img.astype(np.float32); bg.a[:] = 1
    save_canvas(bg, "A_bg", 12, fine=0.005, big=0.02, hue=1.5)
    # plan lointain : la ville haute, dorée, avec ses flèches
    far, far_em, _ = city(31, 420, CW + 60, 1050, 300, 760, 50, 110, (214, 176, 130), (130, 104, 136), (255, 236, 190),
                          [(255, 210, 130)], 0.12, (150, 140, 190), 0.08, roofs=("spire", "tower", "dome", "pitch"), banners=0.5, chim=0.0)
    save_canvas(far, "A_far", 6, fine=0.005, big=0.02, hue=1.2)
    # plan moyen : quartiers industriels violets, fenêtres vertes et violettes, cheminées
    mid, mid_em, chim = city(32, 820, CW + 80, 1560, 260, 620, 90, 170, (76, 62, 98), (52, 42, 72), (150, 120, 200),
                             [(120, 255, 170), (200, 110, 255), (120, 255, 170)], 0.22, (110, 90, 150), 0.12,
                             roofs=("flat", "pitch", "tower"), banners=0.25, chim=0.6)
    save_canvas(mid, "A_mid", 5, fine=0.005, big=0.02, hue=1.2)
    np.save(os.path.join(CACHE, "A_mid_em.npy"), mid_em.astype(np.float16))
    np.save(os.path.join(CACHE, "A_chim.npy"), np.array(chim, np.float32).reshape(-1, 2))
    wall, wall_em = graffiti_wall()
    save_canvas(wall, "A_wall", 4, fine=0.01, big=0.04, hue=1.0)
    np.save(os.path.join(CACHE, "A_wall_em.npy"), wall_em.astype(np.float16))
    ledge = Canvas()
    lm = mask_from(lambda d, s_: d.polygon(S([(-60, 1556), (CW + 60, 1540), (CW + 60, CH + 40), (-60, CH + 40)], s_), fill=255))
    ledge.over(shade(lm, (70, 58, 76), light, puff=20, bump=fbm(CW, CH, 66, 5, 20) * 8, bump_k=1, rim_w=1.0), lm, ink=5)
    save_canvas(ledge, "A_ledge", 4, fine=0.01, big=0.03, hue=0.8)
    hz = hero(light, 640, 1560, 1.9, "determined", cape_dir=-1)
    save_canvas(hz["cape"], "A_cape", 3, fine=0.0, big=0.02, hue=0.3)
    save_canvas(hz["body"], "A_hero", 2, fine=0.0, big=0.015, hue=0.3)
    np.save(os.path.join(CACHE, "A_emis.npy"), hz["emis"].astype(np.float16))
    np.save(os.path.join(CACHE, "A_lens.npy"), hz["lens"].astype(np.float16))
    np.save(os.path.join(CACHE, "A_meta.npy"), np.array(hz["cape_box"] + (hz["top"],), np.float32))
    rail = railing(light, 1640)
    save_canvas(rail, "A_rail", 3, fine=0.01, big=0.04)

def build_B():
    """Avant : le colosse de pierre domine le petit héros (contre-plongée, orage)."""
    sun = (660, 600)
    light = Light((0.35, -0.55, 0.75), (120, 140, 150), (-0.2, -1.0, 0.0), (190, 230, 255), (36, 44, 56))
    img = sky((10, 16, 26), (40, 62, 78), (120, 150, 156), sun, (170, 210, 230), 1500, seed=8, clouds=0.9, rays=0.8)
    img, _ = mountains(img, 1650, 200, 31, (24, 32, 40), (70, 92, 100), (90, 118, 126), 0.45)
    bg = Canvas(); bg.rgb = img.astype(np.float32); bg.a[:] = 1
    save_canvas(bg, "B_bg", 9)
    g = golem(light, 660, 1860, 0.95)
    save_canvas(g["body"], "B_golem", 3)
    np.save(os.path.join(CACHE, "B_emis.npy"), g["emis"].astype(np.float16))
    fg = Canvas()
    poly = [(-50, 1900), (300, 1840), (560, 1880), (760, 1990), (900, 2200), (-50, 2200)]
    col, m = rock_mass(poly, light, (44, 48, 54), seed=7, puff=40)
    fg.over(col, m, ink=6)
    hz = hero(Light((0.4, -0.5, 0.75), (150, 170, 180), (-0.3, -1, 0), (190, 230, 255), (50, 56, 68)), 330, 1865, 0.8, "shock", cape_dir=-1)
    save_canvas(fg, "B_fg", 4)
    save_canvas(hz["cape"], "B_cape", 3)
    save_canvas(hz["body"], "B_hero", 2)
    np.save(os.path.join(CACHE, "B_meta.npy"), np.array(hz["cape_box"] + (hz["top"],), np.float32))

def build_C():
    """La victoire vide : trophée doré dans un hall sombre, sous un projecteur."""
    light = Light((-0.3, -0.85, 0.5), (255, 220, 170), (0.9, -0.2, 0), (90, 235, 225), (60, 40, 70))
    Y, X = np.mgrid[0:CH, 0:CW].astype(np.float32)
    base = lerp(C((14, 10, 14)), C((44, 30, 30)), (Y / CH)[..., None])
    # colonnes du hall
    for cx in (160, 1160):
        colm = np.clip(1 - np.abs(X - cx) / 110, 0, 1) ** 0.4 * (Y > 300)
        base = lerp(base, C((60, 44, 40)) * (0.6 + 0.6 * (1 - np.abs(X - cx) / 110).clip(0, 1))[..., None], colm[..., None] * 0.9)
    floor = Y > 1640
    base = np.where(floor[..., None], lerp(C((50, 36, 32)), C((22, 16, 16)), ((Y - 1640) / 600)[..., None]), base)
    # cône du projecteur
    cone = np.clip(1 - np.abs(X - CW / 2) / (120 + (Y / CH) * 520), 0, 1) ** 1.5
    base = base + cone[..., None] * C((120, 96, 66)) * (0.4 + 0.6 * Y / CH)[..., None]
    pool = np.exp(-(((X - CW / 2) / 420) ** 2 + ((Y - 1700) / 90) ** 2))
    base = base + pool[..., None] * C((180, 140, 90))
    bg = Canvas(); bg.rgb = base.astype(np.float32); bg.a[:] = 1
    save_canvas(bg, "C_bg", 9)
    tr = trophy(light, CW / 2, 1700, 1.25)
    save_canvas(tr["body"], "C_trophy", 3)

def build_all(force=False):
    os.makedirs(CACHE, exist_ok=True)
    for name, fn in (("A", build_A), ("B", build_B), ("C", build_C)):
        if force or not os.path.exists(os.path.join(CACHE, f"{name}_bg.png")):
            print("peinture de la scène", name, flush=True); fn()

_IMG = {}
def L_(name):
    if name not in _IMG:
        p = os.path.join(CACHE, name + ".png")
        _IMG[name] = Image.open(p).convert("RGBA") if os.path.exists(p) else None
    return _IMG[name]
_NPY = {}
def N_(name):
    if name not in _NPY: _NPY[name] = np.load(os.path.join(CACHE, name + ".npy")).astype(np.float32)
    return _NPY[name]

def emis_layer(name, zoom, px, py, col, k):
    e = N_(name)
    im = Image.fromarray(np.clip(e * 120, 0, 255).astype(np.uint8))
    im = im.resize((CW, CH)) if im.size != (CW, CH) else im
    e2 = np.asarray(cam_layer(im.convert("RGBA"), zoom, px, py).getchannel("R"), np.float32) / 120
    return e2[..., None] * C(col) * k

def em_layer(name, zoom, px, py):
    e = N_(name)
    im = Image.fromarray(np.clip(e / 2, 0, 255).astype(np.uint8), "RGB")
    return np.asarray(cam_layer(im.convert("RGBA"), zoom, px, py).convert("RGB"), np.float32) * 2

def scene_A(t, t0=0.0, t1=4.5):
    tq = math.floor(t * 12) / 12  # personnages et effets « en deux » (12 i/s)
    p = (t - t0) / (t1 - t0)
    z = 1.0 + 0.07 * inout(clamp(p))
    dy = -40 + 70 * p           # légère montée de caméra (contre-plongée)
    f = cam_layer(L_("A_bg"), z * 0.97, 0, dy * 0.1)
    f.alpha_composite(cam_layer(L_("A_far"), z * 0.98, 0, dy * 0.25))
    mid = L_("A_mid").copy()
    smoke(mid, N_("A_chim"), tq, 7, scale=0.7, col=(90, 80, 110))
    f.alpha_composite(cam_layer(mid, z * 0.99, 0, dy * 0.45))
    arr = np.asarray(f.convert("RGB"), np.float32)
    arr += em_layer("A_mid_em", z * 0.99, 0, dy * 0.45) * (0.45 + 0.1 * math.sin(tq * 3))
    f = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).convert("RGBA")
    f.alpha_composite(cam_layer(L_("A_ledge"), z * 1.01, 0, dy * 1.05))
    f.alpha_composite(cam_layer(cape_wave(L_("A_cape"), N_("A_meta")[:4], tq, 14, -1), z, 0, dy))
    f.alpha_composite(cam_layer(L_("A_hero"), z, 0, dy + math.sin(tq * 2.2) * 2))
    f.alpha_composite(cam_layer(L_("A_rail"), z * 1.03, 0, dy * 1.3))
    f.alpha_composite(cam_layer(L_("A_wall"), z * 1.05, -20 * p, dy * 1.5))
    arr = np.asarray(f.convert("RGB"), np.float32)
    arr += emis_layer("A_emis", z, 0, dy, (255, 70, 50), 0.5 + 0.2 * math.sin(tq * 4))
    arr += emis_layer("A_lens", z, 0, dy, (170, 80, 255), 0.7 + 0.3 * math.sin(tq * 2.5))
    arr += emis_layer("A_wall_em", z * 1.05, -20 * p, dy * 1.5, (255, 60, 170), 0.55 + 0.25 * (math.sin(tq * 9) > -0.7))
    embers(arr, tq, 11, 45, (210, 150, 255), (0, 400, W, H), up=50, size=(1, 3), drift=30)
    return arr

def scene_B(t, t0=0.0, t1=4.0):
    tq = math.floor(t * 12) / 12  # personnages et effets « en deux » (12 i/s)
    p = (t - t0) / (t1 - t0)
    z = 1.0 + 0.06 * p
    dy = 30 - 60 * p
    f = cam_layer(L_("B_bg"), z * 0.98, 0, dy * 0.3)
    shake = math.sin(tq * 37) * 3 * (math.sin(tq * 1.7) > 0.6)
    f.alpha_composite(cam_layer(L_("B_golem"), z, shake, dy * 0.7 + math.sin(tq * 1.4) * 4))
    f.alpha_composite(cam_layer(cape_wave(L_("B_cape"), N_("B_meta")[:4], tq, 6, -1), z * 1.02, 0, dy))
    f.alpha_composite(cam_layer(L_("B_hero"), z * 1.02, 0, dy))
    f.alpha_composite(cam_layer(L_("B_fg"), z * 1.02, 0, dy))
    arr = np.asarray(f.convert("RGB"), np.float32)
    arr += emis_layer("B_emis", z, shake, dy * 0.7, (255, 150, 60), 0.7 + 0.3 * math.sin(tq * 3))
    # pluie fine
    rng = np.random.default_rng(int(t * 30))
    rain = Image.new("L", (W, H), 0); d = ImageDraw.Draw(rain)
    for _ in range(160):
        x, y = rng.uniform(0, W), rng.uniform(0, H)
        d.line((x, y, x - 10, y + 46), fill=int(rng.uniform(40, 110)), width=2)
    arr += (np.asarray(rain, np.float32) / 255)[..., None] * C((150, 180, 200))
    embers(arr, tq, 5, 40, (255, 140, 60), (300, 500, 900, 1700), up=40, size=(1, 3), drift=20)
    return arr

def scene_C(t, t0=0.0, t1=4.0):
    tq = math.floor(t * 12) / 12  # personnages et effets « en deux » (12 i/s)
    p = (t - t0) / (t1 - t0)
    z = 1.02 + 0.06 * p
    f = cam_layer(L_("C_bg"), z * 0.99, 0, 0)
    f.alpha_composite(cam_layer(L_("C_trophy"), z, 0, math.sin(tq * 1.2) * 3))
    arr = np.asarray(f.convert("RGB"), np.float32)
    embers(arr, tq, 21, 110, (255, 220, 160), (300, 200, 780, 1700), up=-12, size=(1, 3), drift=25)
    return arr

# ================================================================ test : images fixes et accroche animée
def still(name):
    init_fx()
    if name == "A":
        t = 2.6; arr = scene_A(t)
        f = Image.fromarray(finish(arr, t)).convert("RGBA")
        put_title(f, "POKÉMON", 190, 400, 0, 99, 5.0)
        put_title(f, "A UN PROBLÈME", 96, 570, 0, 99, 5.0)
    elif name == "B":
        t = 2.0; arr = scene_B(t)
        f = Image.fromarray(finish(arr, t, grade=((0.95, 1.0, 1.05), (0, 2, 6)))).convert("RGBA")
        put_title(f, "AVANT,", 110, 300, 0, 99, 5.0, style=(240, 236, 226), kind="sub")
        put_title(f, "IL FALLAIT RÉFLÉCHIR", 92, 420, 0, 99, 5.0, style="orange")
    else:
        t = 2.0; arr = scene_C(t)
        f = Image.fromarray(finish(arr, t, vign=0.8)).convert("RGBA")
        put_title(f, "GAGNER", 170, 330, 0, 99, 5.0, style="teal")
        put_title(f, "NE VEUT PLUS RIEN DIRE", 64, 480, 0, 99, 5.0, style=(240, 236, 226), kind="sub")
    p = os.path.join(HERE, f"test_{name}.png"); f.convert("RGB").save(p); print(p)

SHIFT = 0.65
import json
TL = json.load(open(os.path.join(EP, "timeline.json"), encoding="utf-8"))
def T(seg, word, n=1):
    k = 0
    for w in TL["segments"][seg - 1]["words"]:
        if w["w"].lower().startswith(word.lower()):
            k += 1
            if k == n: return w["t"] - SHIFT
    raise KeyError(word)
HOOK_DUR = round(TL["segments"][1]["start"] - SHIFT - 0.05, 2)

DEMO_B = 2.4
TR_H = 0.28
def hook_frame(t):
    init_fx()
    if t >= HOOK_DUR - TR_H:
        tb = t - HOOK_DUR + 1.0
        fb = Image.fromarray(finish(scene_B(tb, 0, DEMO_B + 1), tb, grade=((0.95, 1.0, 1.05), (0, 2, 6)))).convert("RGB")
        if t >= HOOK_DUR + TR_H: return fb
        fa = hook_frame_A(min(t, HOOK_DUR))
        return tr_splat(fa, fb, prog(t, HOOK_DUR - TR_H, HOOK_DUR + TR_H))
    return hook_frame_A(t)

def hook_frame_A(t):
    # ouverture : le titre est déjà là (accroche visible dès l'image 1)
    arr = scene_A(t, 0, HOOK_DUR)
    f = Image.fromarray(finish(arr, t, grade=((1.02, 0.98, 1.0), (4, 0, 6)))).convert("RGBA")
    put_title(f, "POKÉMON", 190, 400, -1, T(1, "et") - 0.1, t)
    put_title(f, "A UN PROBLÈME", 96, 570, T(1, "a") - 0.05, T(1, "et") - 0.1, t)
    put_title(f, "ET CE N'EST PAS", 70, 400, T(1, "et"), 99, t, style=(240, 236, 226), kind="sub")
    put_title(f, "LES GRAPHISMES", 120, 530, T(1, "graphismes") - 0.1, 99, t)
    return f.convert("RGB")

def hook_part(args):
    k, a, b = args
    path = os.path.join(HERE, f"hook_part{k:02d}.mp4")
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                          "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", path], stdin=subprocess.PIPE)
    for i in range(a, b): p.stdin.write(hook_frame(i / FPS).tobytes())
    p.stdin.close(); p.wait(); return path

def hook():
    n = int((HOOK_DUR + DEMO_B) * FPS); wk = 16; ch = math.ceil(n / wk)
    jobs = [(k, k * ch, min(n, (k + 1) * ch)) for k in range(wk) if k * ch < n]
    with Pool(len(jobs)) as pool: parts = pool.map(hook_part, jobs)
    lst = os.path.join(HERE, "hook_list.txt")
    with open(lst, "w") as fh:
        for p in parts: fh.write(f"file '{p}'\n")
    out = os.path.join(HERE, "hook_splash.mp4")
    voice = os.path.join(EP, "voix_complete.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-i", voice,
                    "-filter_complex", f"[1:a]atrim=start={SHIFT},asetpts=PTS-STARTPTS,atrim=0:{HOOK_DUR + DEMO_B},loudnorm=I=-14:TP=-1.5[a]",
                    "-map", "0:v", "-map", "[a]", "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
                    "-movflags", "+faststart", out], check=True)
    for p in parts: os.remove(p)
    print(out)

if __name__ == "__main__":
    build_all("--rebuild" in sys.argv)
    if "--stills" in sys.argv:
        for nm in sys.argv[sys.argv.index("--stills") + 1:] or ["A", "B", "C"]:
            if nm.startswith("--"): continue
            still(nm)
    if "--hook" in sys.argv: hook()
