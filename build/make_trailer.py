#!/usr/bin/env python3
"""Montage du trailer SCP (intro raccourcie + présentation des classes).

Usage: python3 make_trailer.py <preview.mp4> <out.mp4> [--preview-frames]
Tout est calé sur la grille de la musique : 70 BPM, 1 mesure = 3.4275 s.
"""
import math, os, subprocess, sys, glob, functools
import numpy as np
import yaml
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ASSETS = os.path.join(ROOT, "SCP trailer", "dfg")
FONTS = os.path.join(HERE, "fonts")
WORK = os.environ.get("TRAILER_WORK", "/tmp/w")

W, H, FPS = 1920, 1080, 30
BAR = 3.4275
BEAT = BAR / 4
GRID0 = 0.02  # début de la mesure 0 dans l'audio de l'aperçu

# ---------------------------------------------------------------- timeline
# mesures de l'aperçu réutilisées, dans l'ordre (1 entrée = 1 mesure)
INTRO = [1, 2, 3]
IMAGES = [4, 6, 8, 10, 12, 14, 16]          # 1 mesure sur 2 => pauses divisées par 2
TEXT = [18, 21]
CLASSES = [22, 23, 24, 25, 26, 23, 24, 25, 26, 23, 24, 25, 26, 27]
LINEUP = [28]
OUTRO = [29, 30, 31, 32, 33]
BARS = INTRO + IMAGES + TEXT + CLASSES + LINEUP + OUTRO
TOTAL = len(BARS) * BAR

COL = {
    "ClassD": (238, 118, 0), "Scientist": (242, 227, 90), "Guard": (127, 160, 196),
    "NTF": (30, 144, 255), "Chaos": (70, 170, 80), "red": (200, 30, 30),
}
ROLE_TAG = {"ClassD": "CLASSE-D", "Scientist": "SCIENTIFIQUE", "Guard": "GARDE",
            "NTF": "NINE-TAILED FOX", "Chaos": "INSURRECTION DU CHAOS"}

ITEM = {  # clé yml -> (fichier icône ou None si dessiné, libellé)
    "GunFSP9": (None, "FSP-9"), "Medkit": ("MedkitIcon.png", "Medkit"),
    "ArmorCombat": ("CombatArmorIcon.png", "Armure de combat"),
    "ArmorHeavy": ("HeavyArmorIcon.png", "Armure lourde"),
    "Radio": ("RadioIcon.png", "Radio"),
    "ParticleDisruptor": ("IconDisruptorNew.png", "Particle Disruptor"),
    "GrenadeFlash": ("FlashbangIcon.png", "Flashbang"),
    "GrenadeHE": ("GrenadeIcon.png", "Grenade"),
    "GunCOM15": ("COM-15Icon.webp", "COM-15"), "GunCom45": ("IconCom45.png", "COM-45"),
    "GunFRMG0": ("FRMG0Icon.png", "FR-MG-0"), "Jailbird": ("JailbirdIcon.png", "Jailbird"),
    "SCP207": ("UpdatedSCP207Icon.png", "SCP-207"), "AntiSCP207": ("AntiSCP207Icon.webp", "Anti-Cola"),
    "SCP1509": ("1509Icon.webp", "SCP-1509"), "SCP2176": ("Updated2176Icon.webp", "SCP-2176"),
    "SCP268": ("UpdatedSCP268Icon.webp", "SCP-268"), "SCP1344": ("Scp1344Icon.png", "SCP-1344"),
    "SCP018": ("SCP018Icon.webp", "SCP-018"), "SCP1576": ("SCP1576Icon.png", "SCP-1576"),
    "SCP244b": ("SCP244AIcon.png", "SCP-244-B"),
    "Flashlight": ("FlashlightIcon.png", "Lampe torche"), "Coin": ("CoinIcon.png", "Pièce"),
    "Adrenaline": (None, "Adrénaline"), "Painkillers": (None, "Antidouleurs"),
    "KeycardJanitor": (None, "Carte Concierge"), "KeycardScientist": (None, "Carte Scientifique"),
    "KeycardResearchCoordinator": (None, "Carte Coord. Recherche"), "KeycardO5": (None, "Carte O5"),
    "KeycardGuard": (None, "Carte Garde"), "KeycardMTFPrivate": (None, "Carte Soldat NTF"),
    "KeycardMTFOperative": (None, "Carte Opérateur NTF"),
    "KeycardChaosInsurgency": (None, "Carte Chaos"),
}
KEYCARD = {  # couleur, texte
    "KeycardJanitor": ((150, 150, 150), "JANITOR"), "KeycardScientist": ((232, 197, 71), "SCIENTIST"),
    "KeycardResearchCoordinator": ((232, 140, 40), "RESEARCH\nCOORD."),
    "KeycardO5": ((25, 25, 28), "O5"), "KeycardGuard": ((80, 96, 112), "GUARD"),
    "KeycardMTFPrivate": ((110, 190, 230), "MTF\nPRIVATE"),
    "KeycardMTFOperative": ((40, 110, 200), "MTF\nOPERATIVE"),
    "KeycardChaosInsurgency": ((40, 110, 50), "CHAOS"),
}
MODEL = {
    ("Scientist", None): "600px-ScientistNoArmor.png", ("Scientist", "heavy"): "600px-ScientistHeavyArmor.png",
    ("ClassD", None): "674px-ClassDNoArmor.png", ("Guard", None): "674px-GuardNoArmor.png",
    ("Guard", "combat"): "674px-GuardCombatArmor.png", ("NTF", "combat"): "674px-NTFCombatArmor.png",
    ("NTF", "heavy"): "674px-NTFHeavyArmor.png", ("NTF", None): "600px-Newntfmodel_NoArmor.webp",
    ("Chaos", "combat"): "600px-ChaosCombatArmor.webp", ("Chaos", None): "674px-ChaosNoArmor.png",
}
ROLE_FACTION = {"ClassD": "ClassD", "Scientist": "Scientist", "FacilityGuard": "Guard",
                "NtfPrivate": "NTF", "NtfSergeant": "NTF", "NtfCaptain": "NTF",
                "ChaosRifleman": "Chaos", "ChaosMarauder": "Chaos", "ChaosRepressor": "Chaos"}


def load_class(fname):
    with open(os.path.join(ASSETS, "classes", fname), encoding="utf-8") as f:
        d = yaml.safe_load(f)
    fac = ROLE_FACTION[d["role"]]
    inv = d["inventory"]
    armor = "heavy" if "ArmorHeavy" in inv else "combat" if "ArmorCombat" in inv else \
        "light" if "ArmorLight" in inv else None
    model = MODEL.get((fac, armor)) or MODEL.get((fac, "combat")) or MODEL[(fac, None)]
    items = []
    for it in inv:
        for e in items:
            if e[0] == it:
                e[1] += 1
                break
        else:
            items.append([it, 1])
    return dict(name=d["name"], faction=fac, model=model, items=items)


# ---------------------------------------------------------------- helpers
def font(name, size, weight=None):
    return _font(name, size, weight)


@functools.lru_cache(None)
def _font(name, size, weight):
    f = ImageFont.truetype(os.path.join(FONTS, name), size)
    if weight:
        try:
            f.set_variation_by_axes([weight])
        except Exception:
            pass
    return f


def ease_out(x):
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


def ease_back(x):
    x = min(max(x, 0.0), 1.0)
    c1 = 1.9
    return 1 + (c1 + 1) * (x - 1) ** 3 + c1 * (x - 1) ** 2


def clamp01(x):
    return min(max(x, 0.0), 1.0)


def text_layer(txt, fnt, fill=(240, 235, 230), glow=(200, 30, 30), glow_r=14, spacing=6, track=0,
               stroke=0):
    """Texte (multi-ligne, centré) avec halo. Retourne RGBA serré."""
    lines = txt.split("\n")
    d0 = ImageDraw.Draw(Image.new("L", (1, 1)))
    sizes = []
    for ln in lines:
        w = sum(d0.textlength(c, font=fnt) + track for c in ln) - track if track else d0.textlength(ln, font=fnt)
        asc, desc = fnt.getmetrics()
        sizes.append((int(w), asc + desc))
    tw = max(s[0] for s in sizes)
    th = sum(s[1] for s in sizes) + spacing * (len(lines) - 1)
    pad = glow_r * 3 + 10
    img = Image.new("RGBA", (tw + 2 * pad, th + 2 * pad), (0, 0, 0, 0))
    mask = Image.new("L", img.size, 0)
    dm = ImageDraw.Draw(mask)
    y = pad
    for ln, (w, h) in zip(lines, sizes):
        x = pad + (tw - w) / 2
        if track:
            for c in ln:
                dm.text((x, y), c, font=fnt, fill=255, stroke_width=stroke, stroke_fill=255)
                x += dm.textlength(c, font=fnt) + track
        else:
            dm.text((x, y), ln, font=fnt, fill=255, stroke_width=stroke, stroke_fill=255)
        y += h + spacing
    if glow:
        g = mask.filter(ImageFilter.GaussianBlur(glow_r))
        g = g.point(lambda v: min(255, int(v * 1.8)))
        gl = Image.new("RGBA", img.size, glow + (0,))
        gl.putalpha(g)
        img = Image.alpha_composite(img, gl)
        g2 = mask.filter(ImageFilter.GaussianBlur(3))
        gl2 = Image.new("RGBA", img.size, tuple(min(255, c + 60) for c in glow) + (0,))
        gl2.putalpha(g2)
        img = Image.alpha_composite(img, gl2)
    solid = Image.new("RGBA", img.size, fill + (0,))
    solid.putalpha(mask)
    img = Image.alpha_composite(img, solid)
    return img


def fit_font(txt, name, size, maxw, weight=None, track=0):
    while size > 20:
        f = font(name, size, weight)
        d0 = ImageDraw.Draw(Image.new("L", (1, 1)))
        w = max(sum(d0.textlength(c, font=f) + track for c in ln) for ln in txt.split("\n"))
        if w <= maxw:
            return f
        size -= 4
    return font(name, size, weight)


def paste_center(base, layer, cx, cy, alpha=1.0, scale=1.0):
    if alpha <= 0.003 or scale <= 0.01:
        return
    if abs(scale - 1) > 1e-3:
        layer = layer.resize((max(1, int(layer.width * scale)), max(1, int(layer.height * scale))),
                             Image.BILINEAR)
    if alpha < 0.999:
        a = layer.getchannel("A").point(lambda v: int(v * alpha))
        layer = layer.copy()
        layer.putalpha(a)
    base.alpha_composite(layer, (int(cx - layer.width / 2), int(cy - layer.height / 2))) \
        if _inside(base, layer, cx, cy) else _safe_paste(base, layer, cx, cy)


def _inside(base, layer, cx, cy):
    x, y = int(cx - layer.width / 2), int(cy - layer.height / 2)
    return x >= 0 and y >= 0 and x + layer.width <= base.width and y + layer.height <= base.height


def _safe_paste(base, layer, cx, cy):
    x, y = int(cx - layer.width / 2), int(cy - layer.height / 2)
    tmp = Image.new("RGBA", base.size, (0, 0, 0, 0))
    tmp.paste(layer, (x, y))
    base.alpha_composite(tmp)


# ---------------------------------------------------------------- dessins d'icônes manquantes
def draw_keycard(key, S=512):
    col, label = KEYCARD[key]
    big = Image.new("RGBA", (S * 2, S * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    cw, ch = int(S * 1.55), int(S * 0.98)
    x0, y0 = (S * 2 - cw) // 2, (S * 2 - ch) // 2
    d.rounded_rectangle((x0, y0, x0 + cw, y0 + ch), radius=60, fill=col + (255,),
                        outline=(20, 20, 20, 255), width=10)
    # bande et puce
    stripe = (235, 235, 235) if key != "KeycardO5" else (200, 170, 60)
    d.rectangle((x0 + 10, y0 + 120, x0 + cw - 10, y0 + 210), fill=stripe + (255,))
    d.rounded_rectangle((x0 + 90, y0 + 330, x0 + 300, y0 + 500), radius=24, fill=(210, 180, 70, 255),
                        outline=(120, 95, 30, 255), width=8)
    for k in range(1, 3):
        d.line((x0 + 90, y0 + 330 + k * 57, x0 + 300, y0 + 330 + k * 57), fill=(120, 95, 30, 255), width=6)
    txtc = (255, 255, 255) if sum(col) < 450 or key == "KeycardO5" else (25, 25, 25)
    if key == "KeycardO5":
        txtc = (220, 185, 70)
    f = font("BebasNeue-Regular.ttf", 210 if "\n" not in label else 150)
    d.multiline_text((x0 + cw - 70, y0 + ch / 2 + 120), label, font=f, fill=txtc + (255,), anchor="rm",
                     align="right", spacing=0)
    f2 = font("Oswald.ttf", 64, 600)
    d.text((x0 + 90, y0 + 165), "SCP FOUNDATION" if "Chaos" not in key else "CHAOS INSURGENCY",
           font=f2, fill=(30, 30, 30, 255), anchor="lm")
    # léger reflet
    hl = Image.new("L", big.size, 0)
    ImageDraw.Draw(hl).polygon([(x0, y0), (x0 + cw * 0.55, y0), (x0 + cw * 0.25, y0 + ch), (x0, y0 + ch)],
                               fill=40)
    white = Image.new("RGBA", big.size, (255, 255, 255, 0))
    white.putalpha(Image.composite(hl, Image.new("L", big.size, 0), big.getchannel("A")))
    big = Image.alpha_composite(big, white)
    big = big.rotate(14, resample=Image.BICUBIC)
    return big.resize((S, S), Image.LANCZOS)


def draw_painkillers(S=512):
    im = Image.new("RGBA", (S * 2, S * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((330, 330, 700, 880), radius=60, fill=(235, 130, 40, 235), outline=(120, 60, 10, 255),
                        width=10)
    d.rounded_rectangle((310, 220, 720, 340), radius=30, fill=(245, 245, 245, 255), outline=(150, 150, 150, 255),
                        width=8)
    for y in range(240, 330, 22):
        d.line((320, y, 710, y), fill=(190, 190, 190, 255), width=5)
    d.rectangle((345, 470, 685, 720), fill=(250, 250, 250, 255))
    f = font("BebasNeue-Regular.ttf", 92)
    d.text((515, 560), "PAIN", font=f, fill=(200, 40, 40, 255), anchor="mm")
    d.text((515, 650), "KILLERS", font=f, fill=(40, 40, 40, 255), anchor="mm")
    for (x, y) in [(770, 820), (840, 860), (780, 900)]:
        d.ellipse((x - 40, y - 22, x + 40, y + 22), fill=(245, 245, 245, 255), outline=(160, 160, 160, 255), width=5)
    return im.rotate(-8, resample=Image.BICUBIC).resize((S, S), Image.LANCZOS)


def draw_adrenaline(S=512):
    im = Image.new("RGBA", (S * 2, S * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((180, 440, 820, 580), radius=60, fill=(240, 200, 40, 255), outline=(120, 90, 10, 255),
                        width=10)
    d.rounded_rectangle((120, 460, 220, 560), radius=30, fill=(40, 120, 220, 255), outline=(20, 50, 100, 255),
                        width=8)
    d.rounded_rectangle((820, 470, 900, 550), radius=20, fill=(230, 60, 60, 255), outline=(110, 20, 20, 255),
                        width=8)
    d.rectangle((330, 470, 680, 550), fill=(250, 250, 250, 255))
    f = font("BebasNeue-Regular.ttf", 80)
    d.text((505, 512), "ADRENALINE", font=f, fill=(30, 30, 30, 255), anchor="mm")
    return im.rotate(32, resample=Image.BICUBIC).resize((S, S), Image.LANCZOS)


def draw_fsp9(S=512):
    im = Image.new("RGBA", (S * 2, S * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    body = (125, 128, 135, 255)
    edge = (30, 30, 34, 255)
    d.polygon([(170, 430), (760, 430), (800, 460), (800, 540), (520, 540), (500, 600), (430, 600), (420, 540),
               (170, 540)], fill=body, outline=edge)
    d.rectangle((800, 470, 930, 505), fill=body, outline=edge)              # canon
    d.polygon([(520, 540), (600, 540), (585, 760), (520, 760)], fill=body, outline=edge)  # chargeur
    d.polygon([(400, 540), (470, 540), (450, 700), (370, 690)], fill=body, outline=edge)  # poignée
    d.polygon([(170, 440), (60, 470), (60, 560), (90, 560), (110, 520), (170, 520)], fill=body, outline=edge)  # crosse
    d.rectangle((300, 395, 560, 430), fill=(90, 92, 98, 255), outline=edge)  # rail
    d.rounded_rectangle((340, 350, 520, 400), radius=12, fill=(70, 72, 78, 255), outline=edge)  # viseur
    for x in range(620, 780, 30):
        d.line((x, 445, x, 525), fill=(70, 72, 78, 255), width=8)
    return im.rotate(10, resample=Image.BICUBIC).resize((S, S), Image.LANCZOS)


@functools.lru_cache(None)
def item_icon(key):
    fn, _ = ITEM[key]
    if fn:
        im = Image.open(os.path.join(ASSETS, fn)).convert("RGBA")
    elif key.startswith("Keycard"):
        im = draw_keycard(key)
    elif key == "Painkillers":
        im = draw_painkillers()
    elif key == "Adrenaline":
        im = draw_adrenaline()
    else:
        im = draw_fsp9()
    bb = im.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox()
    if bb:
        im = im.crop(bb)
    return im


@functools.lru_cache(None)
def item_tile(key, count, size, col, big=False, label=True):
    """Tuile carrée sombre + bord coloré + icône + libellé dessous."""
    pad = 34
    lab_h = int(size * 0.24) if label else 0
    Wt, Ht = size + 2 * pad, size + 2 * pad + lab_h
    im = Image.new("RGBA", (Wt, Ht), (0, 0, 0, 0))
    # halo
    m = Image.new("L", (Wt, Ht), 0)
    ImageDraw.Draw(m).rounded_rectangle((pad, pad, pad + size, pad + size), radius=size // 9, fill=255)
    g = m.filter(ImageFilter.GaussianBlur(16 if big else 10)).point(lambda v: int(v * (0.9 if big else 0.55)))
    gl = Image.new("RGBA", (Wt, Ht), col + (0,))
    gl.putalpha(g)
    im = Image.alpha_composite(im, gl)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((pad, pad, pad + size, pad + size), radius=size // 9, fill=(58, 61, 68, 235),
                        outline=col + (255,), width=max(3, size // 45))
    # icône
    ic = item_icon(key).copy()
    ic.thumbnail((int(size * 0.82), int(size * 0.82)), Image.LANCZOS)
    im.alpha_composite(ic, (pad + (size - ic.width) // 2, pad + (size - ic.height) // 2))
    if count > 1:
        f = font("BebasNeue-Regular.ttf", int(size * 0.32))
        bx, by = pad + size - int(size * 0.08), pad + int(size * 0.08)
        d.ellipse((bx - size * 0.2, by - size * 0.12, bx + size * 0.12, by + size * 0.2), fill=col + (255,))
        d.text((bx - size * 0.04, by + size * 0.04), f"x{count}", font=f, fill=(15, 15, 15, 255), anchor="mm")
    if label:
        txt = ITEM[key][1]
        f = fit_font(txt.upper(), "Oswald.ttf", int(size * 0.17), size + 2 * pad - 6, 500)
        d.text((Wt / 2, pad + size + lab_h * 0.55), txt.upper(), font=f, fill=(235, 235, 235, 255), anchor="mm",
               stroke_width=3, stroke_fill=(0, 0, 0, 255))
    return im


@functools.lru_cache(None)
def model_layer(fn, height, col):
    im = Image.open(os.path.join(ASSETS, fn)).convert("RGBA")
    bb = im.getchannel("A").getbbox()
    im = im.crop(bb)
    w = int(im.width * height / im.height)
    im = im.resize((w, height), Image.LANCZOS)
    pad = 60
    out = Image.new("RGBA", (w + 2 * pad, height + 2 * pad), (0, 0, 0, 0))
    a = Image.new("L", out.size, 0)
    a.paste(im.getchannel("A"), (pad, pad))
    g = a.filter(ImageFilter.GaussianBlur(26)).point(lambda v: int(v * 0.75))
    gl = Image.new("RGBA", out.size, col + (0,))
    gl.putalpha(g)
    out = Image.alpha_composite(out, gl)
    out.alpha_composite(im, (pad, pad))
    return out


# ---------------------------------------------------------------- fonds
@functools.lru_cache(None)
def still(name):
    p = os.path.join(ASSETS, name) if name.endswith(".jpg") else os.path.join(WORK, name)
    im = Image.open(p).convert("RGB")
    BW, BH = int(W * 1.12), int(H * 1.12)
    r = max(BW / im.width, BH / im.height)
    im = im.resize((int(im.width * r + 1), int(im.height * r + 1)), Image.LANCZOS)
    x, y = (im.width - BW) // 2, (im.height - BH) // 2
    im = im.crop((x, y, x + BW, y + BH))
    if not name.endswith(".jpg"):
        im = im.filter(ImageFilter.UnsharpMask(2, 60, 2))
    return im


def kenburns(name, u, zoom=0.07, pan=(0.0, 0.0)):
    im = still(name)
    s = 1.0 / (1.0 + zoom * u)
    cw, ch = im.width / 1.12 * 1.12 * s / 1.0, im.height * s
    cw = im.width * s
    cx = im.width / 2 + pan[0] * u * im.width * 0.03
    cy = im.height / 2 + pan[1] * u * im.height * 0.03
    box = (cx - cw / 2, cy - ch / 2, cx + cw / 2, cy + ch / 2)
    return im.resize((W, H), Image.BILINEAR, box=box)


@functools.lru_cache(None)
def blurred_bg(name, dark=0.35, tint=None):
    im = still(name).resize((W, H), Image.LANCZOS).filter(ImageFilter.GaussianBlur(14))
    a = np.asarray(im).astype(np.float32) * dark
    if tint:
        a = a * 0.7 + np.array(tint, np.float32) * 0.3 * dark
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


@functools.lru_cache(None)
def card_bg(col):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.sqrt(((xx - W / 2) / (W * 0.55)) ** 2 + ((yy - H * 0.45) / (H * 0.6)) ** 2)
    glow = np.clip(1 - r, 0, 1) ** 1.6
    base = np.zeros((H, W, 3), np.float32) + 9
    base += glow[..., None] * np.array(col, np.float32) * 0.28
    # grille de confinement
    grid = ((xx % 80 < 1.5) | (yy % 80 < 1.5)).astype(np.float32) * 10 * np.clip(1.2 - r, 0, 1)
    base += grid[..., None]
    # lignes de scan
    base *= (1 - 0.06 * ((yy.astype(int) // 3) % 2))[..., None]
    img = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8)).convert("RGBA")
    # sol
    d = ImageDraw.Draw(img)
    return img


@functools.lru_cache(None)
def vignette():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
    return (1 - 0.55 * np.clip(r - 0.45, 0, 1) ** 1.4)[..., None].astype(np.float32)


@functools.lru_cache(None)
def grain(k):
    rng = np.random.default_rng(k)
    n = rng.normal(0, 7, (H // 2, W // 2)).astype(np.float32)
    n = np.asarray(Image.fromarray(n).resize((W, H), Image.BILINEAR))
    return n[..., None]


def finish(img, t, flash=0.0, fade=1.0):
    a = np.asarray(img.convert("RGB")).astype(np.float32)
    a = a * vignette() + grain(int(t * FPS) % 6)
    if flash > 0:
        a = a + (255 - a) * flash
    if fade < 1:
        a = a * fade
    return np.clip(a, 0, 255).astype(np.uint8)


# ---------------------------------------------------------------- scènes
def bars_t(i):
    return i * BAR


S_INTRO = 0
S_IMG = len(INTRO)
S_TEXT = S_IMG + len(IMAGES)
S_CLS = S_TEXT + len(TEXT)
S_LINE = S_CLS + len(CLASSES)
S_OUT = S_LINE + len(LINEUP)

IMG_SEQ = ["still_17.png", "still_24.png", "still_31.png", "20261217203928_1.jpg",
           "20261217203319_1.jpg", "20261217202655_1.jpg", "20261217204857_1.jpg"]
PANS = [(0.5, 0.2), (-0.5, 0), (0.4, -0.2), (-0.3, 0.3), (0.5, 0), (-0.4, -0.2), (0.3, 0.3)]


@functools.lru_cache(None)
def big_text(txt, size, glowcol=(200, 30, 30), track=4, maxw=1700):
    f = fit_font(txt, "BebasNeue-Regular.ttf", size, maxw, track=track)
    return text_layer(txt, f, glow=glowcol, glow_r=16, track=track)


def text_anim(base, layer, cx, cy, tl, t_in, t_out, dur_in=0.6, dur_out=0.6):
    a = ease_out((tl - t_in) / dur_in) * (1 - ease_out((tl - t_out) / dur_out))
    s = 1.04 - 0.04 * ease_out((tl - t_in) / (dur_in * 2))
    paste_center(base, layer, cx, cy, alpha=a, scale=s)


def scene_intro(tl):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    # lueur rouge lointaine
    g = card_bg((90, 0, 0))
    img = Image.blend(img, g, 0.6)
    text_anim(img, big_text("VOUS L'ATTENDIEZ...", 150), W / 2, H / 2, tl, 0.6, 4.6, 0.9, 0.7)
    text_anim(img, big_text("IL EST DE RETOUR...", 150), W / 2, H / 2, tl, 5.4, 9.3, 0.9, 0.8)
    return finish(img, tl)


def scene_images(tl):
    k = int(tl // BAR)
    u = (tl - k * BAR) / BAR
    img = kenburns(IMG_SEQ[k], u, pan=PANS[k])
    a = np.asarray(img).astype(np.float32)
    # étalonnage léger : contraste + ombres froides
    a = np.clip((a - 128) * 1.08 + 124, 0, 255)
    flash = 0.85 * math.exp(-(tl - k * BAR) / 0.09)
    # fondu au noir juste avant la coupe suivante
    lt = (k + 1) * BAR - tl
    fade = 1.0 if lt > 0.25 else 0.35 + 0.65 * lt / 0.25
    return finish(Image.fromarray(a.astype(np.uint8)), tl, flash=flash, fade=fade)


def scene_text(tl):
    img = blurred_bg("20261217201859_1.jpg", dark=0.4).convert("RGBA")
    l1 = big_text("PLEIN DE NOUVELLES", 120)
    l2 = big_text("VARIANTES DE CLASSE", 190)
    text_anim(img, l1, W / 2, H / 2 - 110, tl, 0.05, 2 * BAR - 0.55, 0.5, 0.5)
    text_anim(img, l2, W / 2, H / 2 + 70, tl, BEAT, 2 * BAR - 0.55, 0.5, 0.5)
    flash = 0.8 * math.exp(-tl / 0.09) + 0.35 * math.exp(-max(0, tl - BAR) / 0.08) * (tl >= BAR)
    return finish(img, tl, flash=flash)


def header(img, fac, tl, sub="NOUVELLE VARIANTE"):
    col = COL[fac]
    a = ease_out((tl - 0.05) / 0.4)
    l1 = text_layer(sub + "  //  ", font("Oswald.ttf", 30, 500), fill=(210, 210, 210), glow=None, track=5)
    l2 = text_layer(ROLE_TAG[fac], font("Oswald.ttf", 30, 600), fill=col, glow=None, track=5)
    tw = l1.width + l2.width - 2 * 50
    x0 = W / 2 - tw / 2
    paste_center(img, l1, x0 + l1.width / 2 - 25, 40 - 15 * (1 - a), alpha=a)
    paste_center(img, l2, x0 + l1.width - 50 + l2.width / 2 - 0, 40 - 15 * (1 - a), alpha=a)


def class_name_layer(name, col, size=118, maxw=1700):
    return big_text(name.upper(), size, glowcol=col, maxw=maxw)


def scene_solo(c, tl, dur, special=None):
    col = COL[c["faction"]]
    img = card_bg(col).copy()
    header(img, c["faction"], tl)
    # modèle
    ml = model_layer(c["model"], 820, col)
    a = ease_out(tl / 0.35)
    s = 1.06 - 0.06 * ease_out(tl / 0.5) + 0.015 * tl / dur
    paste_center(img, ml, W / 2, 80 + 410 + 30 * (1 - a), alpha=a, scale=s)
    items = c["items"]
    if special:
        main = [e for e in items if e[0] == special]
        rest = [e for e in items if e[0] != special]
        # carte mise en évidence à droite avec rayons
        rt = ease_out((tl - 0.45) / 0.5)
        if rt > 0:
            rays = Image.new("RGBA", (900, 900), (0, 0, 0, 0))
            dr = ImageDraw.Draw(rays)
            ang0 = tl * 12
            for k in range(14):
                th = math.radians(ang0 + k * 360 / 14)
                th2 = th + math.radians(7)
                dr.polygon([(450, 450), (450 + 460 * math.cos(th), 450 + 460 * math.sin(th)),
                            (450 + 460 * math.cos(th2), 450 + 460 * math.sin(th2))], fill=(255, 215, 90, 70))
            rays = rays.filter(ImageFilter.GaussianBlur(6))
            yy, xx = np.mgrid[0:900, 0:900]
            rm = np.clip(1 - np.hypot(xx - 450, yy - 450) / 440, 0, 1) ** 0.8
            ra = (np.asarray(rays.getchannel('A')).astype(np.float32) * rm).astype(np.uint8)
            rays.putalpha(Image.fromarray(ra))
            paste_center(img, rays, 1470, 470, alpha=rt)
            pulse = 1 + 0.03 * math.sin(tl * 2 * math.pi / BEAT)
            tile = item_tile(main[0][0], main[0][1], 330, (255, 205, 70), True)
            paste_center(img, tile, 1470, 470, alpha=rt, scale=(0.4 + 0.6 * ease_back((tl - 0.45) / 0.5)) * pulse)
        pos = [(470, 330), (470, 640)]
        for i, (e, p) in enumerate(zip(rest, pos)):
            st = 0.2 + 0.12 * i
            sc = ease_back((tl - st) / 0.35)
            paste_center(img, item_tile(e[0], e[1], 165, col), p[0], p[1], alpha=clamp01((tl - st) / 0.15), scale=sc)
    else:
        n = len(items)
        nl = (n + 1) // 2
        left, right = items[:nl], items[nl:]
        order = []
        for i in range(max(len(left), len(right))):
            if i < len(left):
                order.append(("L", i, left[i]))
            if i < len(right):
                order.append(("R", i, right[i]))
        size = 165 if n <= 6 else 150
        for j, (side, i, e) in enumerate(order):
            m = len(left) if side == "L" else len(right)
            step = 215 if n <= 6 else 195
            yc = 480 + (i - (m - 1) / 2) * step
            norm = (yc - 480) / 400
            dx = 470 + 60 * (1 - norm * norm)
            x = W / 2 - dx if side == "L" else W / 2 + dx
            st = 0.22 + 0.1 * j
            sc = ease_back((tl - st) / 0.35)
            paste_center(img, item_tile(e[0], e[1], size, col), x, yc, alpha=clamp01((tl - st) / 0.15), scale=sc)
    # nom de la classe
    nl_ = class_name_layer(c["name"], col)
    na = ease_out((tl - 0.12) / 0.4)
    paste_center(img, nl_, W / 2, 985 + 40 * (1 - na), alpha=na)
    flash = 0.75 * math.exp(-tl / 0.08)
    lt = dur - tl
    fade = 1.0 if lt > 0.2 else 0.3 + 0.7 * lt / 0.2
    return finish(img, tl, flash=flash, fade=fade)


def scene_group(cs, tl, dur):
    col = COL["ClassD"]
    img = card_bg(col).copy()
    header(img, "ClassD", tl, sub="NOUVELLES VARIANTES")
    xs = [330, 960, 1590]
    for k, (c, x) in enumerate(zip(cs, xs)):
        t0 = k * BEAT
        tk = tl - t0
        if tk < 0:
            continue
        a = ease_out(tk / 0.35)
        ml = model_layer(c["model"], 580, col)
        paste_center(img, ml, x, 90 + 290 + 25 * (1 - a), alpha=a, scale=1.05 - 0.05 * ease_out(tk / 0.5))
        its = c["items"]
        xs_i = [x - 175, x, x + 175]
        for i, e in enumerate(its):
            special = e[0] not in ("Flashlight", "Coin")
            st = 0.2 + 0.1 * i
            sz = 132 if special else 104
            tile = item_tile(e[0], e[1], sz, (255, 200, 80) if special else col, special)
            paste_center(img, tile, xs_i[i], 790, alpha=clamp01((tk - st) / 0.15), scale=ease_back((tk - st) / 0.35))
        nl_ = big_text(c["name"].upper(), 76, glowcol=col, track=2, maxw=590)
        na = ease_out((tk - 0.1) / 0.4)
        paste_center(img, nl_, x, 985 + 25 * (1 - na), alpha=na)
    flash = 0.75 * math.exp(-tl / 0.08) + sum(0.25 * math.exp(-(tl - k * BEAT) / 0.07) for k in (1, 2)
                                             if tl >= k * BEAT)
    lt = dur - tl
    fade = 1.0 if lt > 0.2 else 0.3 + 0.7 * lt / 0.2
    return finish(img, tl, flash=flash, fade=fade)


def scene_lineup(tl):
    img = card_bg((150, 20, 20)).copy()
    mods = [("674px-ClassDNoArmor.png", "ClassD"), ("600px-ScientistNoArmor.png", "Scientist"),
            ("674px-GuardNoArmor.png", "Guard"), ("674px-NTFCombatArmor.png", "NTF"),
            ("600px-ChaosCombatArmor.webp", "Chaos"), ("600px-ScientistHeavyArmor.png", "Scientist")]
    order = [2, 0, 4, 1, 5, 3]
    xs = [300, 560, 820, 1100, 1360, 1620]
    for j, k in enumerate(order):
        fn, fac = mods[k]
        st = j * 0.09
        a = ease_out((tl - st) / 0.3)
        ml = model_layer(fn, 700, COL[fac])
        paste_center(img, ml, xs[j], 90 + 350 + 30 * (1 - a), alpha=a)
    lay = big_text("QUI SEREZ-VOUS ?", 140)
    text_anim(img, lay, W / 2, 965, tl, BEAT, BAR + 1, 0.45, 0.3)
    flash = 0.8 * math.exp(-tl / 0.09)
    lt = BAR - tl
    fade = 1.0 if lt > 0.35 else 0.15 + 0.85 * lt / 0.35
    return finish(img, tl, flash=flash, fade=fade)


def scene_outro(tl, dur):
    img = blurred_bg("20261217202655_1.jpg", dark=0.55).convert("RGBA")
    text_anim(img, big_text("TRÈS PROCHAINEMENT...", 150), W / 2, H / 2, tl, 0.1, 2 * BAR - 0.6, 0.7, 0.55)
    text_anim(img, big_text("RENDEZ-VOUS DÈS DEMAIN SOIR...", 140), W / 2, H / 2, tl, 2 * BAR, dur - 1.6, 0.7,
              1.2)
    flash = 0.5 * math.exp(-tl / 0.12)
    fade = clamp01(tl / 0.6) * clamp01((dur - tl) / 1.0)
    return finish(img, tl, flash=flash, fade=fade)


CLS = None


def classes():
    global CLS
    if CLS is None:
        L = lambda f: load_class(f)
        sci1, sci2 = L("81-scientifique-troubadour.yml"), L("82-scientifique-betoneuse.yml")
        d = [L(f) for f in ["61-classe-d-un-peu-chanceux.yml", "62-classe-d-moyen-chanceux.yml",
                            "64-classe-d-pepsi.yml", "65-classe-d-sherlock.yml",
                            "66-classe-d-enorme-kiffeur.yml", "67-classe-d-lucas.yml"]]
        elu = L("63-classe-d-elu-divin.yml")
        ntf_dieu, chaos = L("15-ntf-soldat-de-dieu.yml"), L("34-chaos-sous-crack.yml")
        sniper, guard = L("14-ntf-sniper.yml"), L("52-guard-buveur-244b.yml")
        seq = [("solo", sci1, 6), ("solo", sci2, 6), ("group", d[:3], 7), ("group", d[3:], 7),
               ("elu", elu, 6), ("solo", ntf_dieu, 6), ("solo", chaos, 6), ("solo", sniper, 6),
               ("solo", guard, 6)]
        out, b = [], 0
        for kind, c, nb in seq:
            out.append((b * BEAT, nb * BEAT, kind, c))
            b += nb
        assert abs(b * BEAT - len(CLASSES) * BAR) < 1e-6, b
        CLS = out
    return CLS


def scene_classes(tl):
    for st, du, kind, c in classes():
        if st <= tl < st + du:
            x = tl - st
            if kind == "solo":
                return scene_solo(c, x, du)
            if kind == "elu":
                return scene_solo(c, x, du, special="KeycardO5")
            return scene_group(c, x, du)
    st, du, kind, c = classes()[-1]
    return scene_solo(c, du - 1e-3, du)


def render(i):
    t = i / FPS
    b = t / BAR
    if b < S_IMG:
        return scene_intro(t)
    if b < S_TEXT:
        return scene_images(t - S_IMG * BAR)
    if b < S_CLS:
        return scene_text(t - S_TEXT * BAR)
    if b < S_LINE:
        return scene_classes(t - S_CLS * BAR)
    if b < S_OUT:
        return scene_lineup(t - S_LINE * BAR)
    return scene_outro(t - S_OUT * BAR, TOTAL_V - S_OUT * BAR)


# ---------------------------------------------------------------- audio
def build_audio(src, dst):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", src, "-vn", "-ac", "2", "-ar", "48000", "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    sr = 48000
    a = np.frombuffer(raw, np.float32).reshape(-1, 2)
    xf = 0.012
    n_out = int((len(BARS) * BAR + 0.5) * sr)
    out = np.zeros((n_out, 2), np.float32)
    for j, bi in enumerate(BARS):
        s_src = GRID0 + bi * BAR
        last = j == len(BARS) - 1
        seg_len = (len(a) / sr - s_src) if last else BAR
        s0 = s_src - xf
        n = int((seg_len + 2 * xf) * sr)
        i0 = int(round(s0 * sr))
        seg = np.zeros((n, 2), np.float32)
        src_seg = a[max(0, i0): i0 + n]
        seg[max(0, -i0): max(0, -i0) + len(src_seg)] = src_seg
        w = np.ones(n, np.float32)
        r = int(2 * xf * sr)
        w[:r] = np.linspace(0, 1, r)
        if not last:
            w[-r:] = np.linspace(1, 0, r)
        o0 = int(round((j * BAR - xf) * sr))
        lo = max(0, o0)
        seg = seg[lo - o0:]
        w = w[lo - o0:]
        hi = min(n_out, lo + len(seg))
        out[lo:hi] += seg[: hi - lo] * w[: hi - lo, None]
    # retire la queue silencieuse
    nz = np.where(np.abs(out).max(1) > 1e-4)[0]
    out = out[: nz[-1] + sr // 4]
    out.astype(np.float32).tofile(dst + ".f32")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(sr), "-ac", "2", "-i", dst + ".f32",
                    "-c:a", "pcm_s16le", dst], check=True)
    os.remove(dst + ".f32")
    return len(out) / sr


TOTAL_V = TOTAL


def main():
    global TOTAL_V
    src, out = sys.argv[1], sys.argv[2]
    wav = os.path.join(WORK, "trailer_audio.wav")
    dur = build_audio(src, wav)
    TOTAL_V = dur
    nfr = int(dur * FPS)
    if "--frames" in sys.argv:  # aperçu de quelques images
        ts = [float(x) for x in sys.argv[sys.argv.index("--frames") + 1].split(",")]
        for t in ts:
            Image.fromarray(render(int(t * FPS))).save(os.path.join(WORK, f"pv_{t:07.2f}.png"))
        return
    from multiprocessing import Pool
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                            "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "medium", "-crf", "19",
                            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest",
                            "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    with Pool(os.cpu_count()) as pool:
        for k, fr in enumerate(pool.imap(render, range(nfr), chunksize=6)):
            enc.stdin.write(fr.tobytes())
            if k % 300 == 0:
                print(f"{k}/{nfr}", flush=True)
    enc.stdin.close()
    enc.wait()
    print("done", out, dur)


if __name__ == "__main__":
    main()
