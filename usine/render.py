"""Rendu vidéo 1080x1920 : dessin des images avec Pillow, encodage par scène avec ffmpeg.

Chaque scène est encodée dans son propre fichier MP4 (mêmes réglages), puis les fichiers
sont assemblés avec le démuxeur concat sans réencodage, puis le son est ajouté.
"""
from __future__ import annotations

import math
import os
import subprocess
from dataclasses import dataclass

from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
# Zones sûres : l'interface Shorts/TikTok masque le bas (~25 %) et la colonne de boutons à droite.
SAFE_X0, SAFE_X1 = 80, 900
SAFE_Y0, SAFE_Y1 = 220, 1440
MIN_FONT_PX = 40  # en dessous, illisible sur téléphone : le contrôle qualité bloque

# Polices Inter (licence SIL OFL, redistribuable) incluses dans assets/fonts
FONT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "fonts")
FONTS = {
    "black": os.path.join(FONT_DIR, "InterDisplay-Black.otf"),
    "bold": os.path.join(FONT_DIR, "InterDisplay-Bold.otf"),
    "semibold": os.path.join(FONT_DIR, "InterDisplay-SemiBold.otf"),
    "medium": os.path.join(FONT_DIR, "InterDisplay-Medium.otf"),
}
COLORS = {
    "bg_top": (12, 20, 36), "bg_bottom": (24, 36, 62),
    "white": (245, 247, 250), "muted": (160, 174, 196),
    "amber": (245, 165, 36), "red": (235, 77, 82), "violet": (150, 115, 245),
    "teal": (45, 190, 170), "green": (80, 210, 120), "panel": (34, 48, 78),
}

_font_cache: dict = {}
min_font_used = [10_000]


def font(weight: str, size: int) -> ImageFont.FreeTypeFont:
    min_font_used[0] = min(min_font_used[0], size)
    key = (weight, size)
    if key not in _font_cache:
        _font_cache[key] = ImageFont.truetype(FONTS[weight], size)
    return _font_cache[key]


def col(name_or_rgb, alpha: float = 1.0):
    rgb = COLORS[name_or_rgb] if isinstance(name_or_rgb, str) else name_or_rgb
    return (*rgb, int(255 * max(0.0, min(1.0, alpha))))


def ease_out(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def ease_back(x: float) -> float:
    x = max(0.0, min(1.0, x))
    c1, c3 = 1.70158, 2.70158
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2


def fr_number(v: float, decimals: int = 2) -> str:
    s = f"{v:,.{decimals}f}".replace(",", " ").replace(".", ",")
    return s


def _background() -> Image.Image:
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    a, b = COLORS["bg_top"], COLORS["bg_bottom"]
    for y in range(H):
        k = y / (H - 1)
        d.line([(0, y), (W, y)], fill=tuple(int(a[i] + (b[i] - a[i]) * k) for i in range(3)))
    return img


BG = None


def text_center(d: ImageDraw.ImageDraw, y: float, txt: str, size: int, weight="black",
                color="white", alpha=1.0, shadow=True, x_center=(SAFE_X0 + SAFE_X1) / 2):
    f = font(weight, size)
    lines = txt.split("\n")
    lh = int(size * 1.12)
    for i, line in enumerate(lines):
        w = d.textlength(line, font=f)
        x = x_center - w / 2
        yy = y + i * lh
        if shadow:
            d.text((x + 4, yy + 5), line, font=f, fill=(0, 0, 0, int(140 * alpha)))
        d.text((x, yy), line, font=f, fill=col(color, alpha))
    return y + len(lines) * lh


def text_left(d, x, y, txt, size, weight="bold", color="white", alpha=1.0):
    f = font(weight, size)
    lh = int(size * 1.15)
    for i, line in enumerate(txt.split("\n")):
        d.text((x + 3, y + i * lh + 4), line, font=f, fill=(0, 0, 0, int(120 * alpha)))
        d.text((x, y + i * lh), line, font=f, fill=col(color, alpha))
    return y + len(txt.split("\n")) * lh


def fit_size(d, txt, weight, size, max_w):
    while size > MIN_FONT_PX and max(d.textlength(l, font=font(weight, size)) for l in txt.split("\n")) > max_w:
        size -= 2
    return size


@dataclass
class Ctx:
    spec: dict
    facts: dict
    total_dur: float
    t0: float  # début de la scène dans la vidéo


def chrome(d, ctx: Ctx, t_abs: float):
    """Bandeau de série + barre de progression (incite à regarder jusqu'au bout)."""
    s = ctx.spec
    text_left(d, SAFE_X0, 120, f"{s['series'].upper()}  ·  ÉP. {s['episode_number']}", 40, "bold", "muted")
    d.rounded_rectangle([SAFE_X0, 185, SAFE_X1, 195], 5, fill=col("panel"))
    p = min(1.0, t_abs / ctx.total_dur)
    d.rounded_rectangle([SAFE_X0, 185, SAFE_X0 + (SAFE_X1 - SAFE_X0) * p, 195], 5, fill=col("amber"))


# ---------------------------------------------------------------- scènes

def scene_hook(d, sc, t, ctx):
    y = 470
    first = ctx.t0 == 0  # tout premier plan de la vidéo : rien ne doit « arriver », tout est déjà là
    for ln in sc["lines"]:
        a = 1.0 if (first and ln["t"] == 0) else ease_out((t - ln["t"]) / 0.25)
        if t < ln["t"]:
            y += int(ln.get("size", 80) * 1.25) + 50
            continue
        size = ln.get("size", 80)
        dy = (1 - a) * 40
        if "counter" in ln:
            c = ln["counter"]
            k = 1.0 if (first and ln["t"] == 0) else ease_out((t - ln["t"]) / c["dur"])
            v = c["from"] + (c["to"] - c["from"]) * k
            txt = fr_number(v) + " €"
        else:
            txt = ln["text"]
        size = fit_size(d, txt, "black", size, SAFE_X1 - SAFE_X0)
        if ln.get("color") == "green" and t - ln["t"] < 0.5:  # effet « pop »
            pad = 30 * (1 - ease_out((t - ln["t"]) / 0.5))
            w = d.textlength(txt, font=font("black", size))
            cx = (SAFE_X0 + SAFE_X1) / 2
            d.rounded_rectangle([cx - w / 2 - 40 - pad, y + dy - 20 - pad, cx + w / 2 + 40 + pad,
                                 y + dy + size * 1.1 + pad], 30, fill=col("green", 0.18 * a))
        elif ln.get("color") == "green":
            w = d.textlength(txt, font=font("black", size))
            cx = (SAFE_X0 + SAFE_X1) / 2
            d.rounded_rectangle([cx - w / 2 - 40, y - 20, cx + w / 2 + 40, y + size * 1.1], 30,
                                fill=col("green", 0.18))
        text_center(d, y + dy, txt, size, "black", ln.get("color", "white"), a)
        y += int(size * 1.25) + 50


def scene_intro(d, sc, t, ctx):
    a = ease_out(t / 0.4)
    text_center(d, 560 + (1 - a) * 40, sc["title"], 104, "black", "white", a)
    a2 = ease_out((t - 0.5) / 0.4)
    text_center(d, 760, sc["subtitle"], 60, "semibold", "muted", a2)
    a3 = ease_out((t - 0.9) / 0.4)
    draw_tank(d, ctx, reveal=-1, grow=0, y_top=1000, h=340, alpha=a3, compact=True)
    text_center(d, 1120, fr_number(ctx.facts["total"]) + " €", 76, "black", "white", a3)
    text_center(d, 1400, sc["source"], 40, "medium", "muted", a2, shadow=False)


def draw_tank(d, ctx, reveal, grow, y_top=330, h=1040, alpha=1.0, compact=False):
    """Réservoir vertical rempli de segments proportionnels à leur montant."""
    segs = ctx.spec["segments"]
    total = ctx.facts["total"]
    if compact:
        x0, x1 = 300, 680
    else:
        x0, x1 = SAFE_X0 + 10, SAFE_X0 + 250
    d.rounded_rectangle([x0 - 8, y_top - 8, x1 + 8, y_top + h + 8], 34, outline=col("muted", 0.6 * alpha), width=5)
    y = y_top + h
    for i, sg in enumerate(segs):
        if i > reveal:
            break
        frac = ctx.facts[sg["fact"]] / total
        k = 1.0 if i < reveal else ease_out(grow)
        hh = h * frac * k
        r = 26 if i == 0 else 4
        d.rounded_rectangle([x0, y - hh, x1, y], r, fill=col(sg["color"], alpha))
        y -= h * frac if i < reveal else hh
    return x0, x1


def scene_stack(d, sc, t, ctx):
    k = sc["reveal"]
    grow = t / 0.9
    draw_tank(d, ctx, k, grow)
    segs = ctx.spec["segments"]
    # liste des parts déjà révélées, à droite du réservoir
    x = SAFE_X0 + 310
    maxw = SAFE_X1 - x
    y = 330
    for i, sg in enumerate(segs[: k + 1]):
        cur = i == k
        a = ease_out((t - 0.15) / 0.35) if cur else 0.55
        v = ctx.facts[sg["fact"]]
        if cur:
            v = v * ease_out(t / 0.9)
        d.rounded_rectangle([x, y + 12, x + 26, y + 38], 6, fill=col(sg["color"], a))
        lbl_size = fit_size(d, sg["label"], "bold", 50 if cur else 42, maxw - 44)
        text_left(d, x + 44, y, sg["label"], lbl_size, "bold", "white", a)
        # taille calée sur la valeur finale (pas de saut pendant le compteur) et jamais hors cadre
        val_size = fit_size(d, fr_number(ctx.facts[sg["fact"]]) + " €", "black", 108 if cur else 58, maxw)
        text_left(d, x, y + lbl_size * 1.3, fr_number(v) + " €", val_size, "black", sg["color"], a)
        y += int(lbl_size * 1.3 + val_size * 1.25 + 26)
        if cur:
            a2 = ease_out((t - 0.9) / 0.4)
            note = sc["note"]
            ns = fit_size(d, note, "semibold", 50, maxw)
            text_left(d, x, y, note, ns, "semibold", "white", a2)
            y += int(ns * 1.2 * (note.count("\n") + 1)) + 30
    text_center(d, 1400, f"{ctx.spec.get('total_label', 'sur un plein de')} {fr_number(ctx.facts['total'])} €", 40, "medium", "muted", 1, shadow=False)


def scene_summary(d, sc, t, ctx):
    text_center(d, 330, ctx.spec.get("summary_title", "Bilan du plein"), 88, "black", "white", ease_out(t / 0.3))
    y = 520
    for i, row in enumerate(sc["rows"]):
        a = ease_out((t - 0.35 - i * 0.55) / 0.35)
        if a <= 0:
            y += 280
            continue
        dx = (1 - a) * 60
        d.rounded_rectangle([SAFE_X0 + dx, y, SAFE_X1 + dx, y + 240], 30, fill=col("panel", 0.9 * a))
        d.rounded_rectangle([SAFE_X0 + dx, y, SAFE_X0 + 18 + dx, y + 240], 9, fill=col(row["color"], a))
        text_left(d, SAFE_X0 + 50 + dx, y + 26, row["label"], 46, "bold", "muted", a)
        text_left(d, SAFE_X0 + 50 + dx, y + 86, row["value"], 104, "black", row["color"], a)
        if row.get("sub"):
            sw = d.textlength(row["sub"], font=font("bold", 44))
            text_left(d, SAFE_X1 - 40 - sw + dx, y + 150, row["sub"], 44, "bold", "white", a)
        y += 280


def scene_outro(d, sc, t, ctx):
    a = ease_out(t / 0.4)
    s = 1 + 0.04 * math.sin(t * 4)
    text_center(d, 560, sc["question"], int(110 * s), "black", "white", a)
    a2 = ease_out((t - 0.8) / 0.4)
    d.rounded_rectangle([SAFE_X0 + 40, 950, SAFE_X1 - 40, 1100], 40, fill=col("amber", 0.95 * a2))
    text_center(d, 985, "Réponds en commentaire", 56, "black", (20, 24, 32), a2, shadow=False)
    text_center(d, 1220, sc["next"], 54, "bold", "muted", ease_out((t - 1.3) / 0.4))


SCENES = {"hook": scene_hook, "intro": scene_intro, "stack": scene_stack,
          "summary": scene_summary, "outro": scene_outro}


def draw_frame(sc, t, ctx: Ctx, caption: str | None = None) -> Image.Image:
    global BG
    if BG is None:
        BG = _background()
    img = BG.copy().convert("RGBA")
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    chrome(d, ctx, ctx.t0 + t)
    SCENES[sc["type"]](d, sc, t, ctx)
    if t < 0.3 and ctx.t0 > 0:  # « punch » de zoom à chaque changement de plan (rythme)
        k = 1 + 0.06 * (1 - ease_out(t / 0.3))
        big = layer.resize((int(W * k), int(H * k)), Image.BILINEAR)
        x0, y0 = (big.width - W) // 2, (big.height - H) // 2
        layer = big.crop((x0, y0, x0 + W, y0 + H))
        d = ImageDraw.Draw(layer)
    if caption:  # sous-titres de la voix off (mode voix)
        cs = fit_size(d, caption, "black", 58, SAFE_X1 - SAFE_X0 - 60)
        if "\n" not in caption and d.textlength(caption, font=font("black", cs)) > SAFE_X1 - SAFE_X0 - 60:
            # trop long même en petit : on passe sur deux lignes, coupées à l'espace le plus proche du milieu
            sp = [i for i, ch in enumerate(caption) if ch == " "]
            nums = set("un une deux trois quatre cinq six sept huit neuf dix onze douze treize quatorze quinze "
                       "seize vingt vingts trente quarante cinquante soixante cent cents mille et virgule".split())

            def in_number(i):  # ne jamais couper un nombre écrit en lettres entre deux lignes
                left = caption[:i].split()[-1].lower().strip(".,!?:;…").split("-")
                right = caption[i + 1:].split()[0].lower().strip(".,!?:;…").split("-")
                return all(x in nums for x in left if x) and all(x in nums | {"euro", "euros"} for x in right if x)
            sp = [i for i in sp if not in_number(i)] or sp
            if sp:
                i = min(sp, key=lambda k: abs(k - len(caption) / 2))
                caption = caption[:i] + "\n" + caption[i + 1:]
                cs = fit_size(d, caption, "black", 58, SAFE_X1 - SAFE_X0 - 60)
        tw = max(d.textlength(l, font=font("black", cs)) for l in caption.split("\n"))
        cx = (SAFE_X0 + SAFE_X1) / 2
        nl = caption.count("\n") + 1
        d.rounded_rectangle([cx - tw / 2 - 26, 1470, cx + tw / 2 + 26, 1490 + nl * cs * 1.15], 20, fill=(0, 0, 0, 170))
        text_center(d, 1478, caption, cs, "black", "white", 1, shadow=False)
    img.alpha_composite(layer)
    return img.convert("RGB")


def encode_scene(sc, dur, ctx, out_path, captions=None):
    """Envoie les images brutes à ffmpeg ; écrit dans un .tmp.mp4 puis renomme si succès."""
    tmp = out_path[:-4] + ".tmp.mp4"
    n = int(round(dur * FPS))
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
           "-crf", "18", "-pix_fmt", "yuv420p", "-r", str(FPS), tmp]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(n):
        t = i / FPS
        cap = None
        if captions:
            for (a, b, txt) in captions:
                if a <= t < b:
                    cap = txt
        p.stdin.write(draw_frame(sc, t, ctx, cap).tobytes())
    p.stdin.close()
    if p.wait() != 0:
        raise RuntimeError(f"ffmpeg a échoué pour {out_path}")
    os.replace(tmp, out_path)


def concat_and_mux(scene_files, audio_path, out_path, workdir):
    lst = os.path.join(workdir, "concat.txt")
    with open(lst, "w") as f:
        for p in scene_files:
            f.write(f"file '{os.path.abspath(p)}'\n")
    silent = os.path.join(workdir, "video_silent.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst,
                    "-c", "copy", silent], check=True)
    tmp = out_path[:-4] + ".tmp.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", silent, "-i", audio_path,
                    "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                    "-shortest", "-movflags", "+faststart", tmp], check=True)
    os.replace(tmp, out_path)
