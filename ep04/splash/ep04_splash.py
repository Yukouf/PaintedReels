"""Ep.04 « Le problème avec Minecraft » : version PEINTE (style splash art / façon Arcane), 100 % procédurale.
Moteur : splash.py (peinture en aplats, encre, hachures, Kuwahara, lumière néon, titres sur coup de pinceau).

  python ep04_splash.py --sheet          -> planche d'aperçus
  python ep04_splash.py --frame 14.2     -> une image
  python ep04_splash.py --cover          -> couverture_ep04_splash.png
  python ep04_splash.py                  -> ep04_splash_tiktok.mp4
"""
import json, math, os, subprocess, sys
from multiprocessing import Pool
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import splash as SP
from splash import (W, H, FPS, M, CW, CH, CACHE, HERE, EP, C, lerp, clamp, prog, out_cubic, inout, mask_from, S,
                    rrect_pts, ell_pts, Light, normals, shade, Canvas, fbm, blur, box1, sky, city, graffiti_wall, railing,
                    hero, golem, trophy, mountains, title_img, sub_img, put_title, embers, finish, init_fx, cam_layer, cape_wave,
                    smoke, tr_splat, L_, N_, emis_layer, em_layer, save_canvas, BIGBRUSH, BLOTCH, INK, T, SHIFT, TL)
from splash import _step, _flat_layer

def segstart(i): return TL["segments"][i - 1]["start"] - SHIFT
_w8 = TL["segments"][7]["words"][-1]
LOOP_START = round(_w8["t"] + _w8["d"] - SHIFT + 0.45, 3)
LOOP_MP3 = os.path.join(EP, "voix", "seg09_boucle.mp3")
_wl = json.load(open(os.path.join(EP, "voix", "seg09_boucle.json"), encoding="utf-8"))[-1]
DUR = round(LOOP_START + _wl["t"] + _wl["d"] + 0.08, 2)
CREAMT = (246, 238, 222)
F_TITLE = SP.F_TITLE

def cpath(n): return os.path.join(CACHE, n)
def have(n): return os.path.exists(cpath(n + ".png"))

def crop_save(cv, name, box, paint_r, **kw):
    if paint_r: cv.paint(paint_r, **kw)
    cv.to_rgba().crop(tuple(int(v) for v in box)).save(cpath(name + ".png"))

def sprite_layer(sp, cx, cy, rot=0.0, sc=1.0, alpha=1.0):
    """Calque canevas transparent avec un sprite centré en (cx, cy) (coordonnées canevas)."""
    im = sp
    if sc != 1.0: im = im.resize((max(2, int(im.width * sc)), max(2, int(im.height * sc))), Image.BILINEAR)
    if rot: im = im.rotate(rot, resample=Image.BICUBIC, expand=True)
    if alpha < 0.999: im = im.copy(); im.putalpha(im.getchannel("A").point(lambda v: int(v * alpha)))
    L = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    L.paste(im, (int(cx - im.width / 2), int(cy - im.height / 2)), im)
    return L

def to_frame(x, y, z, px=0.0, py=0.0):
    """Point du canevas -> point de l'image (même transformation que cam_layer)."""
    return (x - CW / 2 - px) * z + W / 2, (y - CH / 2 - py) * z + H / 2

def text_mask(txt, size, cx, cy, font=F_TITLE, w=CW, h=CH):
    def draw(d, s):
        f = ImageFont.truetype(font, int(size * s))
        bb = d.textbbox((0, 0), txt, font=f)
        d.text((cx * s - (bb[2] + bb[0]) / 2, cy * s - (bb[3] + bb[1]) / 2), txt, font=f, fill=255)
    return mask_from(draw, w, h)

def flat(col, m): return np.broadcast_to(C(col), m.shape + (3,))
# ======================================================================= v2 : peinture vivante, personnages articulés
LABEL = None
_BOIL = None
def boil(arr, t):
    """Peinture « vivante » : les contours ondulent de ~2 px, 8 fois par seconde (3 états en boucle)."""
    global _BOIL
    if _BOIL is None:
        yy, xx = np.mgrid[0:H, 0:W]
        _BOIL = []
        for k in range(3):
            fx = np.asarray(Image.fromarray(fbm(W // 8, H // 8, 300 + k, 3, 5)).resize((W, H), Image.BICUBIC), np.float32)
            fy = np.asarray(Image.fromarray(fbm(W // 8, H // 8, 400 + k, 3, 5)).resize((W, H), Image.BICUBIC), np.float32)
            dx = (fx - 0.5) * 7.0; dy = (fy - 0.5) * 7.0
            sx = np.clip(np.rint(xx + dx), 0, W - 1).astype(np.int32)
            sy = np.clip(np.rint(yy + dy), 0, H - 1).astype(np.int32)
            _BOIL.append((sy * W + sx).ravel())
    k = int(t * 8) % 3
    a = np.ascontiguousarray(arr, np.float32)
    return a.reshape(-1, 3)[_BOIL[k]].reshape(H, W, 3)

def finish_frame(arr, t, grade=None, vign=0.6, label=True):
    global LABEL
    init_fx()
    f = Image.fromarray(finish(boil(arr, t), t, vign=vign, grade=grade)).convert("RGBA")
    if label:
        if LABEL is None: LABEL = sub_img("LE PROBLÈME AVEC... #04", 34, (236, 226, 210), track=0.22)
        f.alpha_composite(LABEL, (int(W / 2 - LABEL.width / 2), 150))
    return f

def spring(t, t0, amp, freq=20.0, damp=7.0):
    if t < t0: return 0.0
    q = t - t0
    return amp * math.exp(-q * damp) * math.cos(q * freq)

def bump(t, t0, dur):
    """0 -> 1 -> 0 (demi-sinus) entre t0 et t0 + dur."""
    return math.sin(math.pi * prog(t, t0, t0 + dur)) if t0 < t < t0 + dur else 0.0

# ---- enveloppe de la voix (lèvres)
ENV_PATH = cpath("voice_env.npy")
def _decode(path):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-ac", "1", "-ar", "16000", "-"], capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.float32)

def build_env():
    if os.path.exists(ENV_PATH): return
    v = _decode(os.path.join(EP, "voix_complete.wav"))[int(SHIFT * 16000):]
    lp = _decode(LOOP_MP3)
    n = int(DUR * 16000) + 16000
    y = np.zeros(n, np.float32); y[:min(n, len(v))] = v[:n]
    i0 = int(LOOP_START * 16000); y[i0:i0 + len(lp)] += lp[:max(0, n - i0)]
    hop = 16000 // 12
    rms = np.array([np.sqrt(np.mean(y[k * hop:(k + 1) * hop] ** 2)) for k in range(n // hop)])
    ref = np.percentile(rms[rms > 1e-4], 90)
    np.save(ENV_PATH, np.digitize(rms / ref, [0.15, 0.42, 0.78]).astype(np.int8))

ENV = None
def mouth_level(t):
    global ENV
    if ENV is None: ENV = np.load(ENV_PATH)
    i = int(t * 12)
    return int(ENV[i]) if 0 <= i < len(ENV) else 0

# ---- la mascotte : clignements, respiration, lèvres, écrasement / étirement
HEROES = {"A": (640, 1560, 1.9), "R": (930, 1620, 1.0), "I": (660, 1620, 1.15), "V": (300, 1770, 0.8), "H": (330, 1585, 1.0)}
def hero_geom(pre):
    x, gy, s = HEROES[pre]
    bot = gy - 40 * s; top = bot - 180 * s
    return x, gy, s, top, (top + bot) / 2

_BBOX = {}
def _bbox(name):
    if name not in _BBOX: _BBOX[name] = L_(name).getbbox()
    return _BBOX[name]

_SKIN = {}
def _skin(name, pts):
    key = (name, tuple(pts))
    if key not in _SKIN:
        a = np.asarray(L_(name), np.float32)
        _SKIN[key] = [tuple(int(v) for v in a[int(y) - 3:int(y) + 4, int(x) - 3:int(x) + 4, :3].reshape(-1, 3).mean(0)) for x, y in pts]
    return _SKIN[key]

def blinking(t, seed):
    return (t + seed * 1.37) % 3.4 < 0.13

def rig(f, pre, ex, z, dx, dy, t, ox=0.0, oy=0.0, sx=1.0, sy=1.0, rot=0.0, talk=False, blink=True, cape=True, amp=12, breathe=1.0):
    """Dessine la mascotte (cape + corps) avec ses animations, déplacée de (ox, oy), écrasée (sx, sy) autour des pieds."""
    x, gy, s, top, cy = hero_geom(pre)
    tq = math.floor(t * 12) / 12
    bname = f"{pre}_hero" + (f"_{ex}" if pre == "D" else "")
    body = L_(bname)
    box = list(_bbox(bname))
    if cape:
        meta = N_(f"{pre}_meta")
        cb = [int(v) for v in meta[:4]]
        box = [min(box[0], cb[0]), min(box[1], cb[1]), max(box[2], cb[2]), max(box[3], cb[3])]
    box = [max(0, box[0] - 20), max(0, box[1] - 20), min(CW, box[2] + 20), min(CH, box[3] + 20)]
    crop = Image.new("RGBA", (box[2] - box[0], box[3] - box[1]), (0, 0, 0, 0))
    if cape: crop.alpha_composite(cape_wave(L_(f"{pre}_cape"), meta[:4], tq, amp, -1).crop(box))
    crop.alpha_composite(body.crop(box))
    d = ImageDraw.Draw(crop)
    X0, Y0 = box[0], box[1]
    ey, my = cy - 18 * s, cy + 32 * s
    if blink and blinking(t, ord(pre)):
        for side, col in zip((-1, 1), _skin(bname, ((x - 46 * s, ey + 30 * s), (x + 46 * s, ey + 30 * s)))):
            ex_, ey_ = x + side * 46 * s - X0, ey - Y0
            d.ellipse((ex_ - 18 * s, ey_ - 21 * s, ex_ + 18 * s, ey_ + 21 * s), fill=col + (255,))
            d.line((ex_ - 13 * s, ey_ + 3 * s, ex_ + 13 * s, ey_ + 3 * s), fill=INK + (255,), width=max(2, int(5 * s)))
    lvl = mouth_level(t) if (talk and ex != "shock") else 0
    if lvl:
        col = _skin(bname, ((x, cy + 12 * s),))[0]
        mx, my_ = x - X0, my - Y0
        d.ellipse((mx - 22 * s, my_ - 7 * s, mx + 22 * s, my_ + 12 * s), fill=col + (255,))
        rx, ry = ((11, 6), (14, 10), (16, 12))[lvl - 1]
        d.ellipse((mx - rx * s, my_ - 2 * s, mx + rx * s, my_ - 2 * s + ry * 1.4 * s), fill=INK + (255,))
        if lvl >= 2:
            d.ellipse((mx - rx * 0.55 * s, my_ - 2 * s + ry * 0.75 * s, mx + rx * 0.55 * s, my_ - 2 * s + ry * 1.35 * s), fill=(196, 64, 78, 255))
    br = math.sin(tq * 2.6) * 0.012 * breathe
    sx2, sy2 = sx * (1 - br * 0.6), sy * (1 + br)
    fx, fy = x - X0, gy - Y0
    w2, h2 = max(2, int(crop.width * sx2)), max(2, int(crop.height * sy2))
    im = crop.resize((w2, h2), Image.BILINEAR) if (w2, h2) != crop.size else crop
    fx2, fy2 = fx * w2 / crop.width, fy * h2 / crop.height
    if abs(rot) > 0.05:
        im2 = im.rotate(rot, resample=Image.BICUBIC, expand=True)
        a = math.radians(rot); vx, vy = fx2 - im.width / 2, fy2 - im.height / 2
        fx2 = im2.width / 2 + vx * math.cos(a) + vy * math.sin(a)
        fy2 = im2.height / 2 - vx * math.sin(a) + vy * math.cos(a)
        im = im2
    L = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    L.paste(im, (int(round(x + ox - fx2)), int(round(gy + oy - fy2))), im)
    f.alpha_composite(cam_layer(L, z, dx, dy))

def hero_glow(arr, pre, z, dx, dy, tq):
    arr += emis_layer(f"{pre}_emis", z, dx, dy, (255, 70, 50), 0.5 + 0.2 * math.sin(tq * 4))
    arr += emis_layer(f"{pre}_lens", z, dx, dy, (90, 240, 240), 0.7 + 0.3 * math.sin(tq * 2.5))

def sprite_sq(sp, cx, cy, sx=1.0, sy=1.0, rot=0.0, alpha=1.0):
    """Sprite centré en (cx, cy), écrasé (sx, sy) en gardant le bas en place."""
    w2, h2 = max(2, int(sp.width * sx)), max(2, int(sp.height * sy))
    im = sp.resize((w2, h2), Image.BILINEAR) if (w2, h2) != sp.size else sp
    cy = cy + sp.height / 2 - h2 / 2
    if rot: im = im.rotate(rot, resample=Image.BICUBIC, expand=True)
    if alpha < 0.999: im = im.copy(); im.putalpha(im.getchannel("A").point(lambda v: int(v * alpha)))
    L = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    L.paste(im, (int(cx - im.width / 2), int(cy - im.height / 2)), im)
    return L

def additive(arr, mask_canvas, col, k, z, dx=0, dy=0):
    im = Image.fromarray(np.clip(mask_canvas * 200, 0, 255).astype(np.uint8)).convert("RGBA")
    e = np.asarray(cam_layer(im, z, dx, dy).getchannel("R"), np.float32) / 200
    arr += e[..., None] * C(col) * k

def glow_draw(arr, draw_fn, col, k=1.0, r=14, core=1.0):
    """Dessin lumineux en coordonnées image (trait net + halo flouté), ajouté à arr."""
    g = Image.new("L", (W // 2, H // 2), 0); draw_fn(ImageDraw.Draw(g), 0.5)
    gg = np.asarray(g, np.float32) / 255
    big = blur(gg, r // 2) * 2.2 + gg * core
    arr += np.asarray(Image.fromarray(np.clip(big * 120, 0, 255).astype(np.uint8)).resize((W, H), Image.BILINEAR), np.float32)[..., None] / 120 * C(col) * k

# ---- mots clés
STRIKE = (226, 40, 52)
def KW(f, txt, size, y, tin, tout, t, style="gold", strike=None, x=None):
    put_title(f, txt, size, y, tin, tout, t, style=style, x=x)
    if strike is None or t < strike or t < tin or t > tout + 0.14: return
    im = SP._TCACHE.get((txt, size, style, "title"))
    if im is None: return
    a = 1 - prog(t, tout, tout + 0.14)
    q = out_cubic(prog(t, strike, strike + 0.16))
    cx = W / 2 if x is None else x
    x0, x1 = cx - im.width * 0.42, cx + im.width * 0.42
    y0, y1 = y + size * 0.16, y - size * 0.02
    g = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(g)
    xe, ye = lerp(x0, x1, q), lerp(y0, y1, q)
    d.line((x0, y0, xe, ye), fill=INK + (int(255 * a),), width=int(size * 0.2))
    d.line((x0, y0, xe, ye), fill=STRIKE + (int(255 * a),), width=int(size * 0.12))
    f.alpha_composite(g)

def SB(f, txt, size, y, tin, tout, t, col=CREAMT):
    put_title(f, txt, size, y, tin, tout, t, style=col, kind="sub")

def stamp(f, txt, size, x, y, tin, t, style="orange", rot=-8, tout=99):
    """Mot « tamponné » qui claque (scale 1.6 -> 1)."""
    if t < tin or t > tout + 0.14: return
    key = ("stamp", txt, size, style, rot)
    if key not in SP._TCACHE:
        im0 = title_img(txt, size, style=style)
        if im0.width > 980: im0 = im0.resize((980, int(im0.height * 980 / im0.width)), Image.LANCZOS)
        SP._TCACHE[key] = im0.rotate(rot, resample=Image.BICUBIC, expand=True)
    im = SP._TCACHE[key]
    p = prog(t, tin, tin + 0.18)
    sc = 1.6 - 0.6 * out_cubic(p)
    a = min(1, p * 2.5) * (1 - prog(t, tout, tout + 0.14))
    im2 = im.resize((max(2, int(im.width * sc)), max(2, int(im.height * sc))), Image.BILINEAR)
    if a < 1: im2.putalpha(im2.getchannel("A").point(lambda v: int(v * a)))
    f.alpha_composite(im2, (int(x - im2.width / 2), int(y - im2.height / 2)))

# ----------------------------------------------------------------------- 1 · accroche : le héros tombe du ciel
def hero_save(pre, light, expr):
    x, gy, s = HEROES[pre]
    hz = hero(light, x, gy, s, expr, cape_dir=-1)
    save_canvas(hz["body"], f"{pre}_hero", 2, fine=0.0, big=0.015, hue=0.3)
    save_canvas(hz["cape"], f"{pre}_cape", 3, fine=0.0, big=0.02, hue=0.3)
    np.save(cpath(f"{pre}_meta.npy"), np.array(hz["cape_box"], np.float32))
    np.save(cpath(f"{pre}_emis.npy"), hz["emis"].astype(np.float16))
    np.save(cpath(f"{pre}_lens.npy"), hz["lens"].astype(np.float16))

# ======================================================================= Ep.04 : Minecraft (fan art pixel, peint)
from captions import Captions
HEROES = {"A": (440, 1590, 1.1), "R": (420, 1590, 1.1)}
BS = 96            # taille d'un bloc à l'écran (16 pixels de texture x 6)
TP = BS // 16
GROUND = 1560      # haut du sol (canevas)

def noise_tex(rng, cols, n=16, p=None):
    idx = rng.choice(len(cols), size=(n, n), p=p)
    return np.array(cols, np.float32)[idx]

def tex(kind, seed):
    rng = np.random.default_rng(seed)
    G = [(96, 160, 56), (112, 178, 64), (84, 142, 48), (124, 189, 76)]
    D = [(134, 96, 67), (121, 85, 58), (150, 108, 76), (104, 74, 50)]
    if kind == "grass":
        t = noise_tex(rng, D)
        top = noise_tex(rng, G)
        t[:3] = top[:3]
        for x in range(16):
            if rng.random() < 0.45: t[3:3 + rng.integers(1, 3), x] = top[3, x]
        return t
    if kind == "dirt": return noise_tex(rng, D)
    if kind == "stone": return noise_tex(rng, [(125, 125, 125), (112, 112, 112), (138, 138, 138), (100, 100, 100)], p=[0.4, 0.3, 0.2, 0.1])
    if kind == "log":
        t = noise_tex(rng, [(104, 82, 50), (88, 68, 40), (118, 92, 58)])
        t[:, ::4] *= 0.8
        return t
    if kind == "leaf":
        t = noise_tex(rng, [(58, 120, 36), (48, 104, 30), (70, 138, 44), (36, 84, 24)])
        return t
    if kind == "plank":
        t = noise_tex(rng, [(162, 130, 78), (150, 120, 70), (172, 138, 84)])
        t[3::4] *= 0.72
        for r in range(4): t[r * 4:(r + 1) * 4, (r * 7) % 16] *= 0.72
        return t
    if kind == "cobble":
        t = noise_tex(rng, [(122, 122, 122), (96, 96, 96), (140, 140, 140), (78, 78, 78)], p=[0.35, 0.3, 0.2, 0.15])
        return t
    if kind == "ore":
        t = tex("stone", seed)
        for _ in range(5):
            y, x = rng.integers(2, 13, 2); t[y:y + 2, x:x + 2] = (60, 220, 220) if seed % 2 else (230, 200, 60)
        return t
    if kind == "glass":
        t = np.zeros((16, 16, 3), np.float32) + (190, 225, 235)
        t[0] = t[-1] = t[:, 0] = t[:, -1] = (240, 250, 250)
        return t
    raise KeyError(kind)

def block_img(kind, seed, bs=BS, shade_k=1.0):
    t = np.clip(tex(kind, seed) * shade_k, 0, 255).astype(np.uint8)
    im = Image.fromarray(t, "RGB").resize((bs, bs), Image.NEAREST).convert("RGBA")
    if kind == "leaf":   # trous dans le feuillage
        a = np.full((16, 16), 255, np.uint8); rng = np.random.default_rng(seed + 9)
        a[rng.random((16, 16)) < 0.12] = 0
        im.putalpha(Image.fromarray(a).resize((bs, bs), Image.NEAREST))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, bs - 1, bs - 1), outline=(20, 16, 24, 90), width=max(1, bs // 48))
    return im

def mc_sky(top=(112, 158, 255), hor=(196, 220, 255), sun=True, night=False, seed=1):
    Y = np.mgrid[0:CH, 0:CW][0].astype(np.float32)
    img = lerp(C(top), C(hor), np.clip(Y / 1500, 0, 1)[..., None])
    im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).convert("RGBA")
    d = ImageDraw.Draw(im)
    if sun:
        col = (236, 240, 248) if night else (255, 246, 170)
        x, y, r = (960, 360, 55) if night else (940, 380, 62)
        for k, a in ((2.2, 25), (1.5, 45)):
            d.rectangle((x - r * k, y - r * k, x + r * k, y + r * k), fill=col + (a,))
        d.rectangle((x - r, y - r, x + r, y + r), fill=col + (255,))
        if night:
            for (px, py) in ((-40, -30), (30, 20), (-10, 40)): d.rectangle((x + px - 14, y + py - 14, x + px + 14, y + py + 14), fill=(200, 204, 214, 255))
    rng = np.random.default_rng(seed)
    if night:
        for _ in range(160):
            x, y = rng.integers(0, CW), rng.integers(0, 1200); s = int(rng.integers(3, 7))
            d.rectangle((x, y, x + s, y + s), fill=(255, 255, 255, int(rng.integers(120, 255))))
    for _ in range(7):   # nuages plats et carrés
        cx, cy = rng.integers(-100, CW), rng.integers(180, 820)
        for _ in range(int(rng.integers(3, 6))):
            w, h = rng.integers(3, 8) * 40, rng.integers(1, 3) * 40
            ox, oy = rng.integers(-160, 160) // 40 * 40, rng.integers(-40, 40) // 40 * 40
            d.rectangle((cx + ox, cy + oy, cx + ox + w, cy + oy + h), fill=(255, 255, 255, 120 if night else 230))
    return im

def terrain(seed, base, bs, amp, haze=0.0, haze_col=(196, 220, 255), trees=0.0, x0=None, x1=None, deep=6, flatten=None):
    x0 = -bs if x0 is None else x0; x1 = CW + bs if x1 is None else x1
    """Colline en blocs : herbe au-dessus, terre, pierre. Renvoie une image RGBA du canevas."""
    rng = np.random.default_rng(seed)
    im = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    n = int((x1 - x0) / bs) + 2
    h = np.cumsum(rng.integers(-1, 2, n) * (rng.random(n) < 0.45))
    h = np.clip(h - h.min(), 0, amp)
    if flatten: h[:] = 0
    cache = {}
    def B(kind, s):
        k = (kind, s % 6)
        if k not in cache: cache[k] = block_img(kind, 100 + s % 6, bs)
        return cache[k]
    tops = []
    for i in range(n):
        x = x0 + i * bs
        ytop = base - h[i] * bs
        tops.append((x, ytop))
        rows = int((CH - ytop) / bs) + 1
        for r in range(rows):
            kind = "grass" if r == 0 else ("dirt" if r < 3 else ("stone" if rng.random() > 0.05 else "ore"))
            im.alpha_composite(B(kind, i * 7 + r), (int(x), int(ytop + r * bs)))
            if r > deep: break
    if trees:
        for i in range(2, n - 2, 1):
            if rng.random() < trees:
                x, ytop = tops[i]
                th = int(rng.integers(3, 6))
                for k in range(th): im.alpha_composite(B("log", k), (int(x), int(ytop - (k + 1) * bs)))
                cy = ytop - th * bs
                for (dx, dy) in [(-2, 0), (-1, 0), (0, 0), (1, 0), (2, 0), (-2, -1), (-1, -1), (0, -1), (1, -1), (2, -1),
                                 (-1, -2), (0, -2), (1, -2), (0, -3)]:
                    im.alpha_composite(B("leaf", dx * 3 + dy), (int(x + dx * bs), int(cy + dy * bs)))
    if haze:
        a = np.asarray(im, np.float32)
        a[..., :3] = lerp(a[..., :3], C(haze_col), haze)
        im = Image.fromarray(a.astype(np.uint8), "RGBA")
    return im, tops

# ---- personnages en pixels (fan art)
PAL = {"H": (66, 42, 24), "S": (198, 146, 112), "s": (176, 124, 92), "W": (250, 250, 250), "B": (74, 64, 170), "N": (150, 98, 72),
       "D": (100, 60, 36), "C": (0, 172, 172), "c": (0, 140, 140), "P": (58, 58, 156), "p": (44, 44, 128), "G": (110, 110, 110),
       "K": (14, 14, 14), ".": None}
STEVE = ["....HHHHHHHH....", "....HHHHHHHH....", "....HSSSSSSH....", "....SSSSSSSS....", "....SWBSSBWS....", "....SSSNNSSS....",
         "....SSDDDDSS....", "....SSSSSSSS...."] + \
        ["CCCCCCCCCCCCCCCC"] * 2 + ["cCCCCCCCCCCCCCCc"] * 2 + ["SSSSCCCCCCCCSSSS"] * 3 + ["ssssCCCCCCCCssss"] * 5 + \
        ["....PPPPPPPP...."] * 3 + ["....PPPPpPPP...."] * 7 + ["....GGGGGGGG...."] * 2

def pix_img(rows, pal, px, noise_cols=None, seed=0):
    rng = np.random.default_rng(seed)
    h, w = len(rows), len(rows[0])
    a = np.zeros((h, w, 4), np.uint8)
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch == ".": continue
            col = pal[ch] if not (noise_cols and ch == "g") else noise_cols[rng.integers(0, len(noise_cols))]
            a[y, x, :3] = col; a[y, x, 3] = 255
    im = Image.fromarray(a, "RGBA").resize((w * px, h * px), Image.NEAREST)
    # contour d'encre (style de la série)
    al = im.getchannel("A")
    ink = Image.new("RGBA", im.size, INK + (255,)); ink.putalpha(al.filter(ImageFilter.MaxFilter(7)))
    out = Image.new("RGBA", (im.width + 10, im.height + 10), (0, 0, 0, 0))
    out.alpha_composite(ink, (5, 5)); out.alpha_composite(im, (5, 5))
    return out

CREEPER_G = [(80, 170, 70), (110, 200, 90), (62, 140, 58), (140, 212, 120), (96, 186, 80)]
CREEPER = ["gggggggg", "gggggggg", "gKKggKKg", "gKKggKKg", "gggKKggg", "ggKKKKgg", "ggKKKKgg", "ggKggKgg"] + \
          ["..gggg.."] * 12 + ["gggggggg"] * 3 + ["ggg..ggg"] * 3

def steve(): return pix_img(STEVE, PAL, 15)
def creeper(): return pix_img(CREEPER, PAL, 26, CREEPER_G, seed=5)

def pickaxe(px=11):
    rows = ["..WWWWWWW.......", ".WCCCCCCCW......", "WCC....WCCW.....", "WC.....WDCW.....", "W.....WD.WC.....", "......WD..W.....",
            ".....WD.........", "....WD..........", "...WD...........", "..WD............", ".WD.............", "WD.............."]
    pal = dict(PAL); pal.update({"W": (40, 40, 40), "C": (90, 220, 220), "D": (130, 90, 50)})
    return pix_img(rows, pal, px)

# ---- calques
def build_all():
    os.makedirs(CACHE, exist_ok=True)
    if have("P_bg"):
        light = Light((0.4, -0.6, 0.7), (255, 236, 200), (-0.9, -0.2, 0), (255, 200, 140), (60, 70, 100))
        if not have("A_hero"): hero_save("A", light, "determined")
        if not have("R_hero"): hero_save("R", Light((0.4, -0.6, 0.7), (255, 190, 140), (-0.9, -0.2, 0), (255, 140, 90), (60, 50, 90)), "happy")
        return
    print("peinture Ep.04", flush=True)
    light = Light((0.4, -0.6, 0.7), (255, 236, 200), (-0.9, -0.2, 0), (255, 200, 140), (60, 70, 100))
    # 1 · plaine au lever du jour
    sky_ = mc_sky((96, 140, 240), (255, 200, 150), seed=3)
    sky_.save(cpath("P_bg.png"))
    far, _ = terrain(11, 1180, 48, 6, haze=0.45, haze_col=(236, 190, 170), trees=0.08)
    far.save(cpath("P_far.png"))
    mid, _ = terrain(12, 1380, 72, 4, haze=0.18, haze_col=(236, 190, 170), trees=0.12)
    mid.save(cpath("P_mid.png"))
    near, tops = terrain(13, GROUND, BS, 1, trees=0.0, flatten=True)
    near.save(cpath("P_near.png"))
    steve().save(cpath("P_steve.png")); creeper().save(cpath("P_creeper.png")); pickaxe().save(cpath("P_pick.png"))
    # 3 · la grotte (torches, minerais)
    cave = Image.new("RGBA", (CW, CH), (24, 22, 26, 255))
    for y in range(0, CH, BS):
        for x in range(0, CW, BS):
            k = "ore" if (x * 7 + y * 3) % 23 == 0 else ("cobble" if (x // BS + y // BS) % 5 == 0 else "stone")
            cave.alpha_composite(block_img(k, x // BS * 3 + y // BS, BS, 0.55), (x, y))
    floor, _ = terrain(31, GROUND, BS, 0, flatten=True)
    a = np.asarray(floor, np.float32); a[..., :3] *= 0.75; cave.alpha_composite(Image.fromarray(a.astype(np.uint8), "RGBA"))
    cave.save(cpath("G_bg.png"))
    # 4 · la nuit, le « ? » en blocs
    mc_sky((8, 10, 30), (40, 40, 90), night=True, seed=8).save(cpath("Q_bg.png"))
    qn, _ = terrain(41, 1560, BS, 2, haze=0.35, haze_col=(20, 24, 60), trees=0.15)
    qn.save(cpath("Q_near.png"))
    # 5 · le monde plat et vide (superflat)
    mc_sky(seed=21).save(cpath("F_bg.png"))
    fl, _ = terrain(51, GROUND, BS, 0, flatten=True)
    fl.save(cpath("F_near.png"))
    for i, k in enumerate(("plank", "log", "cobble", "glass", "leaf")):
        block_img(k, 60 + i).save(cpath(f"F_blk_{k}.png"))
    # 6 · coucher de soleil (fin)
    mc_sky((70, 60, 150), (255, 150, 90), seed=61).save(cpath("R_bg.png"))
    rf, _ = terrain(62, 1300, 64, 5, haze=0.35, haze_col=(255, 150, 110), trees=0.15)
    rf.save(cpath("R_far.png"))
    hero_save("A", light, "determined")
    hero_save("R", Light((0.4, -0.6, 0.7), (255, 190, 140), (-0.9, -0.2, 0), (255, 140, 90), (60, 50, 90)), "happy")

def paste_at(f, im, cx, by, z, dx=0.0, dy=0.0, sx=1.0, sy=1.0, alpha=1.0, rot=0.0):
    """Colle un sprite (coordonnées canevas : centre x, bas y) sur l'image, à travers la caméra."""
    w2, h2 = max(2, int(im.width * sx * z)), max(2, int(im.height * sy * z))
    sp = im.resize((w2, h2), Image.NEAREST)
    if rot: sp = sp.rotate(rot, resample=Image.BICUBIC, expand=True)
    if alpha < 0.999: sp = sp.copy(); sp.putalpha(sp.getchannel("A").point(lambda v: int(v * alpha)))
    fx, fy = to_frame(cx, by, z, dx, dy)
    f.alpha_composite(sp, (int(fx - sp.width / 2), int(fy - sp.height)))

# ---- caméras et scènes
def seg_end(i): return segstart(i + 1) if i < 8 else LOOP_START

def scP(t, end=False):
    """1 · la plaine : Steve, un Creeper qui approche, la mascotte."""
    tq = math.floor(t * 12) / 12
    lt = t - DUR if end else t
    z = 1.04 + 0.06 * inout(clamp(lt / seg_end(1)))
    f = cam_layer(L_("P_bg"), z * 0.96, 0, 0)
    f.alpha_composite(cam_layer(L_("P_far"), z * 0.98, -lt * 6, 0))
    f.alpha_composite(cam_layer(L_("P_mid"), z * 0.99, -lt * 12, 0))
    f.alpha_composite(cam_layer(L_("P_near"), z, 0, 0))
    t_n = T(1, "nous") if not end else 99
    hop = abs(math.sin(tq * 6)) * 10
    k = spring(lt, t_n, 0.25, 20, 7)
    paste_at(f, L_("P_steve"), 760, GROUND - hop * 0.2, z, sx=1 + 0.6 * k, sy=1 - k)
    cx = 1180 - 120 * clamp(lt / 2.2)
    paste_at(f, L_("P_creeper"), cx, GROUND, z, sx=1 + 0.04 * math.sin(tq * 20) * (lt > 1.6))
    rig(f, "A", "", z, 0, 0, t, talk=not end, amp=10, oy=-abs(math.sin(tq * 3)) * 6)
    arr = np.asarray(f.convert("RGB"), np.float32)
    hero_glow(arr, "A", z, 0, 0, tq)
    if lt > 1.6 and not end:   # le Creeper clignote avant d'exploser
        if int(tq * 8) % 2: arr = lerp(arr, np.full_like(arr, 255), 0.12)
    embers(arr, tq, 4, 30, (255, 230, 180), (0, 300, W, 1500), up=20, size=(2, 5), drift=15)
    f = finish_frame(arr, t)
    if not end:
        stamp(f, "MINECRAFT", 170, W / 2, 430, 0.05, t, style="gold", rot=-4, tout=T(1, "et") - 0.1)
        KW(f, "UN PROBLÈME", 120, 620, T(1, "problème") - 0.05, T(1, "et") - 0.1, t, style="orange")
        KW(f, "C'EST NOUS", 170, 500, T(1, "nous") - 0.05, 99, t, style="teal")
    return f

def scS(t):
    """2 · les ventes : une tour de blocs qui monte, le compteur qui défile."""
    tq = math.floor(t * 12) / 12
    s0, s1 = segstart(2), seg_end(2)
    p = clamp((t - s0) / (s1 - s0))
    z = 1.0 + 0.05 * p
    f = cam_layer(L_("P_bg"), z * 0.96, 0, 0)
    f.alpha_composite(cam_layer(L_("P_far"), z * 0.98, 0, 0))
    f.alpha_composite(cam_layer(L_("P_near"), z, 0, 0))
    t_hi = T(2, "l'histoire")
    n = int(clamp((t - s0) / (t_hi - s0 - 0.2)) * 9)
    kinds = ["grass", "dirt", "stone", "plank", "log", "cobble", "ore", "glass", "plank"]
    for i in range(n + 1):
        if i >= 9: break
        q = prog(t, s0 + i * (t_hi - s0 - 0.2) / 9, s0 + i * (t_hi - s0 - 0.2) / 9 + 0.18)
        if q <= 0: continue
        yb = GROUND - i * BS - (1 - out_cubic(q)) * 400
        paste_at(f, block_img(kinds[i], 70 + i), CW / 2, yb, z)
    paste_at(f, L_("P_steve"), 400, GROUND, z)
    paste_at(f, L_("P_pick"), 470, GROUND - 330, z, rot=20 * math.sin(tq * 9))
    arr = np.asarray(f.convert("RGB"), np.float32)
    if t > t_hi - 0.1:
        q = bump(t, t_hi - 0.1, 0.8)
        fx, fy = to_frame(CW / 2, GROUND - 9 * BS, z, 0, 0)
        glow_draw(arr, lambda d, k_: d.rectangle(((fx - 70) * k_, (fy - 70) * k_, (fx + 70) * k_, (fy + 70) * k_), outline=255, width=max(1, int(12 * k_))),
                  (255, 220, 120), 1.4 * q, r=24)
    f = finish_frame(arr, t)
    cnt = int(300_000_000 * out_cubic(prog(t, T(2, "trois") - 0.1, T(2, "millions") + 0.3)))
    if t > T(2, "Plus") - 0.1:
        big = f"{cnt:,}".replace(",", " ")
        key = ("cnt", big)
        if key not in SP._TCACHE: SP._TCACHE[key] = title_img(big, 110, style="gold")
        im = SP._TCACHE[key]; f.alpha_composite(im, (int(W / 2 - im.width / 2), 330))
    SB(f, "EXEMPLAIRES VENDUS", 54, 500, T(2, "d'exemplaires") - 0.1, t_hi - 0.15, t)
    stamp(f, "N°1 DE L'HISTOIRE", 110, W / 2, 560, t_hi - 0.05, t, style="orange", rot=-5)
    return f

def scG(t):
    """3-4 · la grotte : Steve s'ennuie... puis repart miner."""
    tq = math.floor(t * 12) / 12
    s0, s1 = segstart(3), seg_end(4)
    z = 1.0 + 0.08 * inout(clamp((t - s0) / (s1 - s0)))
    f = cam_layer(L_("G_bg"), z, 0, 0)
    t_m = T(4, "Mais")
    bored = t < t_m
    if bored:
        paste_at(f, L_("P_steve"), 640, GROUND, z, sx=1.06, sy=0.92 + 0.02 * math.sin(tq * 2))
    else:
        k = spring(t, t_m, 0.3, 20, 6)
        swing = 35 * math.sin((t - t_m) * 14)
        paste_at(f, L_("P_steve"), 600, GROUND - 120 * bump(t, t_m, 0.35), z, sx=1 + 0.6 * k, sy=1 - k)
        paste_at(f, L_("P_pick"), 760, GROUND - 300, z, rot=swing)
    arr = np.asarray(f.convert("RGB"), np.float32)
    Y, X = np.ogrid[0:H, 0:W]
    fl = 0.85 + 0.15 * math.sin(tq * 11)
    for (tx, ty) in ((230, 900), (1050, 820)):   # torches
        fx, fy = to_frame(tx, ty, z, 0, 0)
        arr += (np.exp(-(((X - fx) / 260) ** 2 + ((Y - fy) / 260) ** 2)) * fl)[..., None] * C((255, 150, 60)) * 0.9
        glow_draw(arr, lambda d, k_: d.rectangle(((fx - 9) * k_, (fy - 10) * k_, (fx + 9) * k_, (fy + 60) * k_), fill=255), (255, 200, 120), 1.2, r=14)
    if bored:   # « zzz » au-dessus de la tête
        fx, fy = to_frame(700, GROUND - 560, z, 0, 0)
        for j in range(3):
            q = ((t * 0.8 + j / 3) % 1)
            s = 24 + 18 * j
            x, y = fx + 40 * j + 30 * q, fy - 90 * j - 120 * q
            glow_draw(arr, lambda d, k_, x=x, y=y, s=s: d.line([((x - s) * k_, (y - s) * k_), ((x + s) * k_, (y - s) * k_), ((x - s) * k_, (y + s) * k_), ((x + s) * k_, (y + s) * k_)],
                                                            fill=255, width=max(1, int(8 * k_))), (200, 220, 255), 0.9 * (1 - q), r=6)
    f = finish_frame(arr, t, vign=0.8)
    KW(f, "ON S'ENNUIE", 140, 420, T(3, "s'ennuie") - 0.25, t_m - 0.1, t, style="teal")
    SB(f, "QU'ON DIT TOUS...", 56, 580, T(3, "pourtant") - 0.1, t_m - 0.1, t)
    KW(f, "ON Y RETOURNE", 130, 420, t_m - 0.05, 99, t, style="gold")
    SB(f, "TOUJOURS", 60, 580, T(4, "toujours") - 0.1, 99, t, col=(255, 220, 150))
    return f

QMARK = ["..XXXX..", ".XX..XX.", ".....XX.", "....XX..", "...XX...", "...XX...", "........", "...XX..."]
def scQ(t):
    """5 · pourquoi ? un « ? » en blocs dans la nuit."""
    tq = math.floor(t * 12) / 12
    s0 = segstart(5)
    z = 1.02 + 0.05 * clamp((t - s0) / 1.2)
    f = cam_layer(L_("Q_bg"), z * 0.97, 0, 0)
    f.alpha_composite(cam_layer(L_("Q_near"), z, 0, 0))
    b = 92
    for y, row in enumerate(QMARK):
        for x, ch in enumerate(row):
            if ch != "X": continue
            i = y * 8 + x
            q = out_cubic(prog(t, s0 - 0.1 + i * 0.006, s0 + 0.12 + i * 0.006))
            if q <= 0: continue
            paste_at(f, block_img("ore", 3 + i % 2, b), CW / 2 + (x - 3.5) * b, 560 + y * b + (1 - q) * -300 + b, z, alpha=q)
    arr = np.asarray(f.convert("RGB"), np.float32)
    Y, X = np.ogrid[0:H, 0:W]
    arr += (np.exp(-(((X - W / 2) / 420) ** 2 + ((Y - 700) / 480) ** 2)))[..., None] * C((60, 160, 170)) * 0.6
    f = finish_frame(arr, t, vign=0.8)
    return f

def scF(t):
    """6-7 · un monde vide... que l'on remplit bloc par bloc."""
    tq = math.floor(t * 12) / 12
    s0, s1 = segstart(6), seg_end(7)
    z = 1.0 + 0.06 * inout(clamp((t - s0) / (s1 - s0)))
    f = cam_layer(L_("F_bg"), z * 0.97, 0, 0)
    f.alpha_composite(cam_layer(L_("F_near"), z, 0, 0))
    t_v, t_r = T(7, "vide"), T(7, "remplir")
    # la maison : (colonne, rangée, bloc) posés dans l'ordre entre « vide » et la fin du segment
    house = []
    for r in range(4):
        for c in range(5):
            kind = "log" if c in (0, 4) else ("glass" if (r in (1, 2) and c in (1, 3)) else ("plank" if c != 2 or r > 1 else "plank"))
            if c == 2 and r < 2: kind = None
            if kind: house.append((c, r, kind))
    for c in range(-1, 6): house.append((c, 4, "cobble"))
    for c in range(0, 5): house.append((c, 5, "cobble"))
    for c in range(1, 4): house.append((c, 6, "cobble"))
    house.append((-3, 0, "log")); house.append((-3, 1, "log")); house.append((-3, 2, "log"))
    for (dx, dy) in ((-4, 3), (-3, 3), (-2, 3), (-4, 4), (-3, 4), (-2, 4), (-3, 5)): house.append((dx, dy, "leaf"))
    nb = len(house)
    tb0, tb1 = t_v + 0.25, s1 - 0.3
    x0 = 560
    for i, (c, r, kind) in enumerate(house):
        ti = tb0 + (tb1 - tb0) * i / nb
        q = prog(t, ti, ti + 0.12)
        if q <= 0: continue
        sc = 1.3 - 0.3 * out_cubic(q)
        paste_at(f, L_(f"F_blk_{kind}"), x0 + c * BS + BS / 2, GROUND - r * BS + (sc - 1) * BS / 2, z, sx=sc, sy=sc)
    paste_at(f, L_("P_steve"), 300, GROUND - 40 * bump(t, t_r, 0.3), z)
    if t > t_v: paste_at(f, L_("P_pick"), 370, GROUND - 330, z, rot=30 * math.sin(tq * 12))
    arr = np.asarray(f.convert("RGB"), np.float32)
    f = finish_frame(arr, t)
    KW(f, "PAS D'OBJECTIF", 120, 420, T(6, "pas") - 0.1, T(7, "Il") - 0.1, t, style="orange")
    KW(f, "UN MONDE VIDE", 130, 420, T(7, "monde") - 0.1, T(7, "toi") - 0.1, t, style="teal")
    KW(f, "À TOI DE LE REMPLIR", 100, 420, T(7, "toi") - 0.1, 99, t, style="gold")
    return f

def scR(t):
    """8 · la question, au coucher du soleil, devant la maison finie."""
    tq = math.floor(t * 12) / 12
    s0 = segstart(8)
    z = 1.0 + 0.08 * inout(clamp((t - s0) / (LOOP_START - s0)))
    f = cam_layer(L_("R_bg"), z * 0.97, 0, 0)
    f.alpha_composite(cam_layer(L_("R_far"), z * 0.985, 0, 0))
    f.alpha_composite(cam_layer(L_("F_near"), z, 0, 0))
    for c in range(5):
        for r in range(4):
            kind = "log" if c in (0, 4) else ("glass" if r in (1, 2) and c in (1, 3) else "plank")
            if c == 2 and r < 2: continue
            paste_at(f, L_(f"F_blk_{kind}"), 680 + c * BS + BS / 2, GROUND - r * BS, z)
    for c in range(-1, 6): paste_at(f, L_("F_blk_cobble"), 680 + c * BS + BS / 2, GROUND - 4 * BS, z)
    for c in range(0, 5): paste_at(f, L_("F_blk_cobble"), 680 + c * BS + BS / 2, GROUND - 5 * BS, z)
    paste_at(f, L_("P_steve"), 590, GROUND, z)
    k = spring(t, T(8, "vous"), 0.25, 20, 7)
    rig(f, "R", "", z, 0, 0, t, talk=True, amp=10, sx=1 + 0.6 * k, sy=1 - k)
    arr = np.asarray(f.convert("RGB"), np.float32)
    hero_glow(arr, "R", z, 0, 0, tq)
    embers(arr, tq, 7, 40, (255, 200, 150), (0, 300, W, 1500), up=25, size=(2, 5), drift=20)
    f = finish_frame(arr, t)
    end = LOOP_START - 0.1
    KW(f, "ET VOUS ?", 170, 420, T(8, "vous") - 0.05, end, t, style="gold")
    SB(f, "VOTRE DERNIÈRE CONSTRUCTION ?", 50, 580, T(8, "dernière") - 0.2, end, t, col=(150, 245, 245))
    return f

SCENES = [(0.0, scP), (segstart(2) - 0.1, scS), (segstart(3) - 0.1, scG), (segstart(5) - 0.1, scQ),
          (segstart(6) - 0.1, scF), (segstart(8) - 0.1, scR), (LOOP_START - 0.05, lambda t: scP(t, end=True))]
FADE = 0.12   # fondu enchaîné court (de part et d'autre de la coupe)
_LW = json.load(open(os.path.join(EP, "voix", "seg09_boucle.json"), encoding="utf-8"))
CAP = Captions(TL, SHIFT, LOOP_START, _LW, y=1520, fix={"trois": "3", "cents": "CENTS"})

def render(tt):
    tt = float(tt)
    idx = max(i for i, (s0, _) in enumerate(SCENES) if tt >= s0)
    f = SCENES[idx][1](tt)
    if idx + 1 < len(SCENES) and tt > SCENES[idx + 1][0] - FADE:
        b = SCENES[idx + 1][0]
        g = SCENES[idx + 1][1](max(tt, b))
        f = Image.blend(f.convert("RGB"), g.convert("RGB"), 0.5 * prog(tt, b - FADE, b)).convert("RGBA")
    elif idx > 0 and tt < SCENES[idx][0] + FADE:
        b = SCENES[idx][0]
        g = SCENES[idx - 1][1](min(tt, b))
        f = Image.blend(g.convert("RGB"), f.convert("RGB"), 0.5 + 0.5 * prog(tt, b, b + FADE)).convert("RGBA")
    CAP.draw(f, tt)
    return f.convert("RGB")

SFX = {
    "whoosh": "anoisesrc=d=0.4:c=pink:a=0.5,highpass=f=600,lowpass=f=4000,afade=t=in:d=0.15,afade=t=out:st=0.15:d=0.25,volume=0.25",
    "pop": "aevalsrc='0.5*sin(2*PI*(420+1600*exp(-t*28))*t)*exp(-t*22)':d=0.2",
    "place": "anoisesrc=d=0.12:c=brown:a=0.8,lowpass=f=1400,afade=t=out:st=0.02:d=0.1,volume=0.7",
    "ding": "aevalsrc='0.3*sin(2*PI*1320*t)*exp(-t*5)+0.2*sin(2*PI*1980*t)*exp(-t*6)':d=0.7",
    "fuse": "anoisesrc=d=0.9:c=white:a=0.25,highpass=f=3000,afade=t=in:d=0.3,afade=t=out:st=0.7:d=0.2",
    "thud": "aevalsrc='0.8*sin(2*PI*(55+140*exp(-t*18))*t)*exp(-t*8)':d=0.5",
}
def sfx_events():
    ev = [("whoosh", s0 - 0.15) for s0, _ in SCENES[1:]]
    ev += [("thud", T(1, "nous")), ("fuse", 1.2)]
    s0 = segstart(2); t_hi = T(2, "l'histoire")
    ev += [("place", s0 + i * (t_hi - s0 - 0.2) / 9 + 0.15) for i in range(9)] + [("ding", t_hi)]
    ev += [("pop", T(4, "Mais")), ("thud", T(4, "retourner"))]
    ev += [("place", segstart(5) + k * 0.06) for k in range(0, 5)]
    t_v = T(7, "vide"); tb1 = seg_end(7) - 0.3
    ev += [("place", t_v + 0.25 + (tb1 - t_v - 0.25) * i / 40) for i in range(0, 40, 2)]
    ev += [("pop", T(8, "vous")), ("ding", T(8, "construite"))]
    return [(k, x) for k, x in ev if 0 <= x < DUR - 0.2]

def build_audio():
    """Voix + boucle + bruitages, SANS musique."""
    sd = os.path.join(HERE, "sfx"); os.makedirs(sd, exist_ok=True)
    for k, expr in SFX.items():
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", expr, "-ar", "48000", "-ac", "1", os.path.join(sd, k + ".wav")], check=True)
    ev = sfx_events()
    lm = int(LOOP_START * 1000)
    inputs = ["-i", os.path.join(EP, "voix_complete.wav"), "-i", LOOP_MP3]
    fc = [f"[0:a]atrim=start={SHIFT},asetpts=PTS-STARTPTS,aresample=48000,aformat=sample_fmts=fltp:channel_layouts=mono[v]",
          f"[1:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=mono,adelay={lm}|{lm}[lp]",
          f"[v][lp]amix=inputs=2:normalize=0:duration=longest,apad=whole_dur={DUR},atrim=0:{DUR}[vo]"]
    labels = ["[vo]"]
    for i, (k, x) in enumerate(ev):
        inputs += ["-i", os.path.join(sd, k + ".wav")]
        ms = max(0, int(x * 1000))
        fc.append(f"[{i + 2}:a]adelay={ms}|{ms},volume=0.45[s{i}]"); labels.append(f"[s{i}]")
    graph = ";".join(fc) + ";" + "".join(labels) + \
        f"amix=inputs={len(labels)}:normalize=0:duration=first,atrim=0:{DUR},afade=t=out:st={DUR - 0.03}:d=0.03,loudnorm=I=-14:TP=-1.5:LRA=11[out]"
    out = os.path.join(HERE, "audio_splash.wav")
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", *inputs, "-filter_complex", graph, "-map", "[out]", "-ar", "48000", "-ac", "2", out], check=True)
    return out

def render_part(args):
    k, a, b = args
    path = os.path.join(HERE, "parts", f"part{k:03d}.mp4")
    if os.path.exists(path + ".ok"): return path  # déjà fait (reprise après plantage)
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                          "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", path], stdin=subprocess.PIPE)
    for i in range(a, b): p.stdin.write(render(i / FPS).tobytes())
    p.stdin.close(); p.wait()
    open(path + ".ok", "w").close(); return path
def cover():
    t = 2.0
    f = scP(DUR - 0.3)
    SB(f, "LE PROBLÈME AVEC... #04", 64, 380, -1, 99, 9)
    put_title(f, "MINECRAFT", 170, 540, -1, 99, 9)
    p = os.path.join(HERE, "couverture_ep04_splash.png"); f.convert("RGB").save(p); print(p)

def sheet(times, name):
    with Pool(min(19, len(times))) as pool: frames = pool.map(render, times)
    thumbs = [fr.resize((270, 480)) for fr in frames]
    cols = 8; rows = math.ceil(len(thumbs) / cols)
    sh = Image.new("RGB", (cols * 270, rows * 500), (255, 255, 255))
    for i, (im, x) in enumerate(zip(thumbs, times)):
        sh.paste(im, ((i % cols) * 270, (i // cols) * 500))
        ImageDraw.Draw(sh).text(((i % cols) * 270 + 4, (i // cols) * 500 + 484), f"{x:.2f}s", fill=(0, 0, 0))
    p = os.path.join(HERE, name); sh.save(p); print(p)
def main():
    build_all(); build_env()
    if "--build" in sys.argv: return
    if "--cover" in sys.argv: return cover()
    if "--frame" in sys.argv:
        x = float(sys.argv[sys.argv.index("--frame") + 1])
        p = os.path.join(HERE, "apercu_%.2f.png" % x); render(x).save(p); print(p); return
    if "--times" in sys.argv:
        return sheet([float(v) for v in sys.argv[sys.argv.index("--times") + 1].split(",")], sys.argv[sys.argv.index("--times") + 2])
    if "--sheet" in sys.argv:
        return sheet([round(0.5 + i * 2.0, 2) for i in range(int(DUR / 2.0))] + [DUR - 1 / FPS], "planche_ep04.png")
    if "--audio" in sys.argv: print(build_audio()); return
    os.makedirs(os.path.join(HERE, "parts"), exist_ok=True)
    n = int(DUR * FPS); wk = int(os.environ.get("EP_WORKERS", 7)); ch = 60  # petits morceaux d'1 s : reprise possible
    jobs = [(k, k * ch, min(n, (k + 1) * ch)) for k in range(math.ceil(n / ch))]
    print(f"{n} images, {len(jobs)} morceaux, {wk} processus", flush=True)
    with Pool(wk, maxtasksperchild=8) as pool:
        parts = []
        for i, pth in enumerate(pool.imap(render_part, jobs)):
            parts.append(pth); print(f"{i + 1}/{len(jobs)}", flush=True)
    lst = os.path.join(HERE, "parts", "list.txt")
    with open(lst, "w") as fh:
        for p in parts: fh.write(f"file '{p}'\n")
    audio = build_audio()
    final = os.path.join(HERE, "ep04_splash_tiktok.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-i", audio, "-map", "0:v", "-map", "1:a",
                    "-c:v", "libx264", "-preset", "slow", "-crf", "21", "-maxrate", "16M", "-bufsize", "32M", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", final], check=True)
    print("OK", final)

if __name__ == "__main__":
    main()
