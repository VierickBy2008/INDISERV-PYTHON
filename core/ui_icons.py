"""
core/ui_icons.py — Motor de Iconografía Vectorial HiDPI (Pillow 6x Supersampling)
=================================================================================
Genera iconos geométricos monocromos/duotono consistentes sin dependencias externas
ni emojis estructurales. Adapta el grosor de trazo al idioma del sistema operativo:
  - windows (Fluent):     trazo equilibrado 1.65 px
  - macos (SF Symbols):   trazo refinado 1.45 px
  - linux (Libadwaita):   trazo técnico firme 1.85 px
"""

from __future__ import annotations

import math
from typing import Callable

import customtkinter as ctk
from PIL import Image, ImageDraw

_PIL_CACHE: dict[tuple[str, str, int, str], Image.Image] = {}
_CTK_CACHE: dict[tuple[str, str, int, str], ctk.CTkImage] = {}


def _rgba(hex_col: str, alpha: int = 255) -> tuple[int, int, int, int]:
    h = (hex_col or "#F3F6FC").lstrip("#")
    if len(h) != 6:
        return (243, 246, 252, alpha)
    try:
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), alpha)
    except ValueError:
        return (243, 246, 252, alpha)


def _stroke_width(s: int, os_style: str) -> int:
    factor = {"windows": 0.082, "macos": 0.072, "linux": 0.092}.get(os_style, 0.082)
    return max(3, int(round(s * factor)))


def _d_dashboard(d: ImageDraw.ImageDraw, s: int, c: tuple, w: int) -> None:
    r = max(4, int(s * 0.08))
    d.rounded_rectangle((s * 0.14, s * 0.14, s * 0.46, s * 0.56), radius=r, outline=c, width=w)
    d.rounded_rectangle((s * 0.54, s * 0.14, s * 0.86, s * 0.38), radius=r, outline=c, width=w)
    d.rounded_rectangle((s * 0.54, s * 0.46, s * 0.86, s * 0.86), radius=r, outline=c, width=w)
    d.rounded_rectangle((s * 0.14, s * 0.64, s * 0.46, s * 0.86), radius=r, outline=c, width=w)


def _d_cpu(d: ImageDraw.ImageDraw, s: int, c: tuple, w: int) -> None:
    r = max(4, int(s * 0.08))
    d.rounded_rectangle((s * 0.24, s * 0.24, s * 0.76, s * 0.76), radius=r, outline=c, width=w)
    d.rounded_rectangle((s * 0.39, s * 0.39, s * 0.61, s * 0.61), radius=max(2, r // 2), outline=c, width=max(2, w - 1))
    for p in (0.36, 0.50, 0.64):
        d.line((s * p, s * 0.10, s * p, s * 0.24), fill=c, width=w)
        d.line((s * p, s * 0.76, s * p, s * 0.90), fill=c, width=w)
        d.line((s * 0.10, s * p, s * 0.24, s * p), fill=c, width=w)
        d.line((s * 0.76, s * p, s * 0.90, s * p), fill=c, width=w)


def _d_gpu(d: ImageDraw.ImageDraw, s: int, c: tuple, w: int) -> None:
    r = max(4, int(s * 0.08))
    d.rounded_rectangle((s * 0.12, s * 0.24, s * 0.88, s * 0.74), radius=r, outline=c, width=w)
    d.ellipse((s * 0.22, s * 0.36, s * 0.46, s * 0.60), outline=c, width=w)
    d.ellipse((s * 0.54, s * 0.36, s * 0.78, s * 0.60), outline=c, width=w)
    d.line((s * 0.22, s * 0.82, s * 0.58, s * 0.82), fill=c, width=w)
    d.line((s * 0.68, s * 0.82, s * 0.78, s * 0.82), fill=c, width=w)


def _d_disk(d: ImageDraw.ImageDraw, s: int, c: tuple, w: int) -> None:
    r = max(4, int(s * 0.09))
    d.rounded_rectangle((s * 0.18, s * 0.14, s * 0.82, s * 0.86), radius=r, outline=c, width=w)
    d.ellipse((s * 0.33, s * 0.24, s * 0.67, s * 0.58), outline=c, width=w)
    d.ellipse((s * 0.46, s * 0.37, s * 0.54, s * 0.45), fill=c)
    d.line((s * 0.28, s * 0.73, s * 0.54, s * 0.73), fill=c, width=w)
    d.ellipse((s * 0.66, s * 0.69, s * 0.74, s * 0.77), fill=c)


def _d_network(d: ImageDraw.ImageDraw, s: int, c: tuple, w: int) -> None:
    d.arc((s * 0.12, s * 0.20, s * 0.88, s * 0.96), start=225, end=315, fill=c, width=w)
    d.arc((s * 0.25, s * 0.34, s * 0.75, s * 0.84), start=225, end=315, fill=c, width=w)
    d.arc((s * 0.38, s * 0.48, s * 0.62, s * 0.72), start=220, end=320, fill=c, width=w)
    d.ellipse((s * 0.44, s * 0.68, s * 0.56, s * 0.80), fill=c)


def _d_startup(d: ImageDraw.ImageDraw, s: int, c: tuple, w: int) -> None:
    d.line((s * 0.50, s * 0.14, s * 0.50, s * 0.50), fill=c, width=w)
    d.arc((s * 0.18, s * 0.22, s * 0.82, s * 0.86), start=-55, end=235, fill=c, width=w)


def _d_maintenance(d: ImageDraw.ImageDraw, s: int, c: tuple, w: int) -> None:
    for y, kx in ((0.28, 0.36), (0.50, 0.66), (0.72, 0.44)):
        d.line((s * 0.14, s * y, s * 0.86, s * y), fill=c, width=w)
        r = s * 0.085
        d.ellipse((s * kx - r, s * y - r, s * kx + r, s * y + r), fill=c)


def _d_tree(d: ImageDraw.ImageDraw, s: int, c: tuple, w: int) -> None:
    r = max(3, int(s * 0.05))
    d.rounded_rectangle((s * 0.37, s * 0.12, s * 0.63, s * 0.32), radius=r, outline=c, width=w)
    d.rounded_rectangle((s * 0.12, s * 0.66, s * 0.38, s * 0.86), radius=r, outline=c, width=w)
    d.rounded_rectangle((s * 0.62, s * 0.66, s * 0.88, s * 0.86), radius=r, outline=c, width=w)
    d.line((s * 0.50, s * 0.32, s * 0.50, s * 0.50), fill=c, width=w)
    d.line((s * 0.25, s * 0.50, s * 0.75, s * 0.50), fill=c, width=w)
    d.line((s * 0.25, s * 0.50, s * 0.25, s * 0.66), fill=c, width=w)
    d.line((s * 0.75, s * 0.50, s * 0.75, s * 0.66), fill=c, width=w)


def _d_multisymptom(d: ImageDraw.ImageDraw, s: int, c: tuple, w: int) -> None:
    for y in (0.26, 0.50, 0.74):
        d.line((s * 0.16, s * y, s * 0.24, s * (y + 0.06)), fill=c, width=w)
        d.line((s * 0.24, s * (y + 0.06), s * 0.34, s * (y - 0.06)), fill=c, width=w)
        d.line((s * 0.44, s * y, s * 0.86, s * y), fill=c, width=w)


def _d_ai_search(d: ImageDraw.ImageDraw, s: int, c: tuple, w: int) -> None:
    d.ellipse((s * 0.16, s * 0.16, s * 0.66, s * 0.66), outline=c, width=w)
    d.line((s * 0.60, s * 0.60, s * 0.84, s * 0.84), fill=c, width=w)
    d.line((s * 0.41, s * 0.30, s * 0.41, s * 0.52), fill=c, width=max(2, w - 1))
    d.line((s * 0.30, s * 0.41, s * 0.52, s * 0.41), fill=c, width=max(2, w - 1))


def _d_stress(d: ImageDraw.ImageDraw, s: int, c: tuple, w: int) -> None:
    pts = [
        (s * 0.10, s * 0.54),
        (s * 0.27, s * 0.54),
        (s * 0.37, s * 0.22),
        (s * 0.50, s * 0.78),
        (s * 0.63, s * 0.34),
        (s * 0.73, s * 0.54),
        (s * 0.90, s * 0.54),
    ]
    d.line(pts, fill=c, width=w, joint="curve")


def _d_map2d(d: ImageDraw.ImageDraw, s: int, c: tuple, w: int) -> None:
    r = max(4, int(s * 0.07))
    d.rounded_rectangle((s * 0.14, s * 0.14, s * 0.86, s * 0.86), radius=r, outline=c, width=w)
    d.rectangle((s * 0.26, s * 0.26, s * 0.50, s * 0.50), outline=c, width=max(2, w - 1))
    d.line((s * 0.50, s * 0.38, s * 0.74, s * 0.38), fill=c, width=max(2, w - 1))
    d.line((s * 0.38, s * 0.50, s * 0.38, s * 0.74), fill=c, width=max(2, w - 1))
    d.line((s * 0.58, s * 0.58, s * 0.74, s * 0.58), fill=c, width=max(2, w - 1))
    d.line((s * 0.58, s * 0.70, s * 0.74, s * 0.70), fill=c, width=max(2, w - 1))


def _d_twin3d(d: ImageDraw.ImageDraw, s: int, c: tuple, w: int) -> None:
    top = (s * 0.50, s * 0.12)
    r_up = (s * 0.84, s * 0.30)
    r_dn = (s * 0.84, s * 0.70)
    bot = (s * 0.50, s * 0.88)
    l_dn = (s * 0.16, s * 0.70)
    l_up = (s * 0.16, s * 0.30)
    ctr = (s * 0.50, s * 0.50)
    d.polygon([top, r_up, r_dn, bot, l_dn, l_up], outline=c, width=w)
    d.line((l_up, ctr, r_up), fill=c, width=w)
    d.line((ctr, bot), fill=c, width=w)


def _d_tickets(d: ImageDraw.ImageDraw, s: int, c: tuple, w: int) -> None:
    r = max(4, int(s * 0.08))
    d.rounded_rectangle((s * 0.20, s * 0.12, s * 0.80, s * 0.88), radius=r, outline=c, width=w)
    d.line((s * 0.32, s * 0.34, s * 0.68, s * 0.34), fill=c, width=w)
    d.line((s * 0.32, s * 0.52, s * 0.68, s * 0.52), fill=c, width=w)
    d.line((s * 0.32, s * 0.70, s * 0.54, s * 0.70), fill=c, width=w)


def _d_account(d: ImageDraw.ImageDraw, s: int, c: tuple, w: int) -> None:
    d.ellipse((s * 0.34, s * 0.16, s * 0.66, s * 0.48), outline=c, width=w)
    d.arc((s * 0.18, s * 0.54, s * 0.82, s * 1.06), start=195, end=345, fill=c, width=w)


def _d_store(d: ImageDraw.ImageDraw, s: int, c: tuple, w: int) -> None:
    pts = [(s * 0.50, s * 0.12), (s * 0.84, s * 0.42), (s * 0.50, s * 0.88), (s * 0.16, s * 0.42)]
    d.polygon(pts, outline=c, width=w)
    d.line((s * 0.16, s * 0.42, s * 0.84, s * 0.42), fill=c, width=max(2, w - 1))


def _d_shield(d: ImageDraw.ImageDraw, s: int, c: tuple, w: int) -> None:
    pts = [
        (s * 0.50, s * 0.12),
        (s * 0.82, s * 0.24),
        (s * 0.78, s * 0.58),
        (s * 0.50, s * 0.88),
        (s * 0.22, s * 0.58),
        (s * 0.18, s * 0.24),
    ]
    d.polygon(pts, outline=c, width=w)
    d.line((s * 0.36, s * 0.50, s * 0.47, s * 0.61, s * 0.65, s * 0.39), fill=c, width=w)


def _d_feedback(d: ImageDraw.ImageDraw, s: int, c: tuple, w: int) -> None:
    r = max(4, int(s * 0.09))
    d.rounded_rectangle((s * 0.14, s * 0.18, s * 0.86, s * 0.70), radius=r, outline=c, width=w)
    d.line((s * 0.32, s * 0.70, s * 0.24, s * 0.86, s * 0.48, s * 0.70), fill=c, width=w)
    d.line((s * 0.28, s * 0.38, s * 0.72, s * 0.38), fill=c, width=max(2, w - 1))
    d.line((s * 0.28, s * 0.52, s * 0.58, s * 0.52), fill=c, width=max(2, w - 1))


def _d_bios(d: ImageDraw.ImageDraw, s: int, c: tuple, w: int) -> None:
    r = max(4, int(s * 0.08))
    d.rounded_rectangle((s * 0.12, s * 0.18, s * 0.88, s * 0.82), radius=r, outline=c, width=w)
    d.line((s * 0.26, s * 0.38, s * 0.42, s * 0.50, s * 0.26, s * 0.62), fill=c, width=w)
    d.line((s * 0.48, s * 0.62, s * 0.72, s * 0.62), fill=c, width=w)


def _d_save(d: ImageDraw.ImageDraw, s: int, c: tuple, w: int) -> None:
    pts = [
        (s * 0.16, s * 0.16),
        (s * 0.70, s * 0.16),
        (s * 0.84, s * 0.30),
        (s * 0.84, s * 0.84),
        (s * 0.16, s * 0.84),
    ]
    d.polygon(pts, outline=c, width=w)
    d.rectangle((s * 0.30, s * 0.16, s * 0.64, s * 0.38), outline=c, width=max(2, w - 1))
    d.rectangle((s * 0.28, s * 0.56, s * 0.72, s * 0.84), outline=c, width=max(2, w - 1))


def _d_refresh(d: ImageDraw.ImageDraw, s: int, c: tuple, w: int) -> None:
    d.arc((s * 0.18, s * 0.18, s * 0.82, s * 0.82), start=35, end=325, fill=c, width=w)
    d.line((s * 0.64, s * 0.16, s * 0.82, s * 0.28, s * 0.66, s * 0.38), fill=c, width=w)


def _d_fullscreen(d: ImageDraw.ImageDraw, s: int, c: tuple, w: int) -> None:
    # 4 esquinas hacia afuera
    d.line((s * 0.16, s * 0.36, s * 0.16, s * 0.16, s * 0.36, s * 0.16), fill=c, width=w)
    d.line((s * 0.64, s * 0.16, s * 0.84, s * 0.16, s * 0.84, s * 0.36), fill=c, width=w)
    d.line((s * 0.84, s * 0.64, s * 0.84, s * 0.84, s * 0.64, s * 0.84), fill=c, width=w)
    d.line((s * 0.36, s * 0.84, s * 0.16, s * 0.84, s * 0.16, s * 0.64), fill=c, width=w)


def _d_exit_fullscreen(d: ImageDraw.ImageDraw, s: int, c: tuple, w: int) -> None:
    d.line((s * 0.16, s * 0.36, s * 0.36, s * 0.36, s * 0.36, s * 0.16), fill=c, width=w)
    d.line((s * 0.64, s * 0.16, s * 0.64, s * 0.36, s * 0.84, s * 0.36), fill=c, width=w)
    d.line((s * 0.84, s * 0.64, s * 0.64, s * 0.64, s * 0.64, s * 0.84), fill=c, width=w)
    d.line((s * 0.36, s * 0.84, s * 0.36, s * 0.64, s * 0.16, s * 0.64), fill=c, width=w)


def _d_logout(d: ImageDraw.ImageDraw, s: int, c: tuple, w: int) -> None:
    d.line((s * 0.48, s * 0.18, s * 0.20, s * 0.18, s * 0.20, s * 0.82, s * 0.48, s * 0.82), fill=c, width=w)
    d.line((s * 0.42, s * 0.50, s * 0.84, s * 0.50), fill=c, width=w)
    d.line((s * 0.68, s * 0.34, s * 0.84, s * 0.50, s * 0.68, s * 0.66), fill=c, width=w)


def _d_search(d: ImageDraw.ImageDraw, s: int, c: tuple, w: int) -> None:
    d.ellipse((s * 0.16, s * 0.16, s * 0.68, s * 0.68), outline=c, width=w)
    d.line((s * 0.61, s * 0.61, s * 0.84, s * 0.84), fill=c, width=w)


def _d_play(d: ImageDraw.ImageDraw, s: int, c: tuple, w: int) -> None:
    d.polygon([(s * 0.28, s * 0.18), (s * 0.80, s * 0.50), (s * 0.28, s * 0.82)], outline=c, width=w)


def _d_stop(d: ImageDraw.ImageDraw, s: int, c: tuple, w: int) -> None:
    r = max(4, int(s * 0.08))
    d.rounded_rectangle((s * 0.22, s * 0.22, s * 0.78, s * 0.78), radius=r, outline=c, width=w)


def _d_check(d: ImageDraw.ImageDraw, s: int, c: tuple, w: int) -> None:
    d.line((s * 0.20, s * 0.52, s * 0.42, s * 0.74, s * 0.82, s * 0.28), fill=c, width=w)


def _d_warn(d: ImageDraw.ImageDraw, s: int, c: tuple, w: int) -> None:
    d.polygon([(s * 0.50, s * 0.14), (s * 0.88, s * 0.84), (s * 0.12, s * 0.84)], outline=c, width=w)
    d.line((s * 0.50, s * 0.38, s * 0.50, s * 0.60), fill=c, width=w)
    d.ellipse((s * 0.46, s * 0.68, s * 0.54, s * 0.76), fill=c)


def _d_error(d: ImageDraw.ImageDraw, s: int, c: tuple, w: int) -> None:
    d.ellipse((s * 0.14, s * 0.14, s * 0.86, s * 0.86), outline=c, width=w)
    d.line((s * 0.34, s * 0.34, s * 0.66, s * 0.66), fill=c, width=w)
    d.line((s * 0.66, s * 0.34, s * 0.34, s * 0.66), fill=c, width=w)


def _d_info(d: ImageDraw.ImageDraw, s: int, c: tuple, w: int) -> None:
    d.ellipse((s * 0.14, s * 0.14, s * 0.86, s * 0.86), outline=c, width=w)
    d.ellipse((s * 0.46, s * 0.29, s * 0.54, s * 0.37), fill=c)
    d.line((s * 0.50, s * 0.46, s * 0.50, s * 0.72), fill=c, width=w)


def _d_restore(d: ImageDraw.ImageDraw, s: int, c: tuple, w: int) -> None:
    d.arc((s * 0.18, s * 0.18, s * 0.82, s * 0.82), start=220, end=140, fill=c, width=w)
    d.line((s * 0.18, s * 0.22, s * 0.18, s * 0.42, s * 0.38, s * 0.42), fill=c, width=w)
    d.line((s * 0.50, s * 0.32, s * 0.50, s * 0.52, s * 0.66, s * 0.60), fill=c, width=w)


def _d_lock(d: ImageDraw.ImageDraw, s: int, c: tuple, w: int) -> None:
    r = max(4, int(s * 0.08))
    d.rounded_rectangle((s * 0.20, s * 0.44, s * 0.80, s * 0.86), radius=r, outline=c, width=w)
    d.arc((s * 0.30, s * 0.14, s * 0.70, s * 0.58), start=180, end=360, fill=c, width=w)
    d.line((s * 0.30, s * 0.36, s * 0.30, s * 0.44), fill=c, width=w)
    d.line((s * 0.70, s * 0.36, s * 0.70, s * 0.44), fill=c, width=w)


def _d_key(d: ImageDraw.ImageDraw, s: int, c: tuple, w: int) -> None:
    d.ellipse((s * 0.14, s * 0.30, s * 0.50, s * 0.66), outline=c, width=w)
    d.line((s * 0.50, s * 0.48, s * 0.86, s * 0.48), fill=c, width=w)
    d.line((s * 0.70, s * 0.48, s * 0.70, s * 0.66), fill=c, width=w)
    d.line((s * 0.82, s * 0.48, s * 0.82, s * 0.62), fill=c, width=w)


def _d_os_windows(d: ImageDraw.ImageDraw, s: int, c: tuple, w: int) -> None:
    d.rectangle((s * 0.16, s * 0.16, s * 0.46, s * 0.46), fill=c)
    d.rectangle((s * 0.54, s * 0.16, s * 0.84, s * 0.46), fill=c)
    d.rectangle((s * 0.16, s * 0.54, s * 0.46, s * 0.84), fill=c)
    d.rectangle((s * 0.54, s * 0.54, s * 0.84, s * 0.84), fill=c)


def _d_os_macos(d: ImageDraw.ImageDraw, s: int, c: tuple, w: int) -> None:
    # Símbolo geométrico Command ⌘ (4 lazos + cuadro central)
    d.rectangle((s * 0.36, s * 0.36, s * 0.64, s * 0.64), outline=c, width=w)
    d.ellipse((s * 0.16, s * 0.16, s * 0.36, s * 0.36), outline=c, width=w)
    d.ellipse((s * 0.64, s * 0.16, s * 0.84, s * 0.36), outline=c, width=w)
    d.ellipse((s * 0.16, s * 0.64, s * 0.36, s * 0.84), outline=c, width=w)
    d.ellipse((s * 0.64, s * 0.64, s * 0.84, s * 0.84), outline=c, width=w)


def _d_os_linux(d: ImageDraw.ImageDraw, s: int, c: tuple, w: int) -> None:
    r = max(4, int(s * 0.08))
    d.rounded_rectangle((s * 0.14, s * 0.18, s * 0.86, s * 0.82), radius=r, outline=c, width=w)
    d.line((s * 0.28, s * 0.38, s * 0.44, s * 0.50, s * 0.28, s * 0.62), fill=c, width=w)
    d.line((s * 0.52, s * 0.62, s * 0.72, s * 0.62), fill=c, width=w)


def _d_palette(d: ImageDraw.ImageDraw, s: int, c: tuple, w: int) -> None:
    d.ellipse((s * 0.14, s * 0.14, s * 0.86, s * 0.86), outline=c, width=w)
    d.ellipse((s * 0.30, s * 0.32, s * 0.40, s * 0.42), fill=c)
    d.ellipse((s * 0.54, s * 0.28, s * 0.64, s * 0.38), fill=c)
    d.ellipse((s * 0.62, s * 0.52, s * 0.72, s * 0.62), fill=c)
    d.ellipse((s * 0.34, s * 0.58, s * 0.44, s * 0.68), fill=c)


def _d_bolt(d: ImageDraw.ImageDraw, s: int, c: tuple, w: int) -> None:
    pts = [
        (s * 0.56, s * 0.12),
        (s * 0.24, s * 0.54),
        (s * 0.48, s * 0.54),
        (s * 0.42, s * 0.88),
        (s * 0.76, s * 0.44),
        (s * 0.52, s * 0.44),
    ]
    d.polygon(pts, outline=c, width=w)


def _d_external(d: ImageDraw.ImageDraw, s: int, c: tuple, w: int) -> None:
    d.line((s * 0.52, s * 0.20, s * 0.18, s * 0.20, s * 0.18, s * 0.82, s * 0.80, s * 0.82, s * 0.80, s * 0.48), fill=c, width=w)
    d.line((s * 0.46, s * 0.54, s * 0.82, s * 0.18), fill=c, width=w)
    d.line((s * 0.60, s * 0.18, s * 0.82, s * 0.18, s * 0.82, s * 0.40), fill=c, width=w)


def _d_copy(d: ImageDraw.ImageDraw, s: int, c: tuple, w: int) -> None:
    r = max(3, int(s * 0.06))
    d.rounded_rectangle((s * 0.32, s * 0.32, s * 0.84, s * 0.84), radius=r, outline=c, width=w)
    d.line((s * 0.68, s * 0.32, s * 0.68, s * 0.16, s * 0.16, s * 0.16, s * 0.16, s * 0.68, s * 0.32, s * 0.68), fill=c, width=w)


def _d_back(d: ImageDraw.ImageDraw, s: int, c: tuple, w: int) -> None:
    d.line((s * 0.80, s * 0.50, s * 0.20, s * 0.50), fill=c, width=w)
    d.line((s * 0.42, s * 0.26, s * 0.20, s * 0.50, s * 0.42, s * 0.74), fill=c, width=w)


def _d_close(d: ImageDraw.ImageDraw, s: int, c: tuple, w: int) -> None:
    d.line((s * 0.22, s * 0.22, s * 0.78, s * 0.78), fill=c, width=w)
    d.line((s * 0.78, s * 0.22, s * 0.22, s * 0.78), fill=c, width=w)


def _d_clock(d: ImageDraw.ImageDraw, s: int, c: tuple, w: int) -> None:
    d.ellipse((s * 0.14, s * 0.14, s * 0.86, s * 0.86), outline=c, width=w)
    d.line((s * 0.50, s * 0.28, s * 0.50, s * 0.52, s * 0.68, s * 0.62), fill=c, width=w)


def _d_command(d: ImageDraw.ImageDraw, s: int, c: tuple, w: int) -> None:
    _d_os_macos(d, s, c, w)


_DRAWERS: dict[str, Callable[[ImageDraw.ImageDraw, int, tuple, int], None]] = {
    "dashboard":       _d_dashboard,
    "cpu":             _d_cpu,
    "gpu":             _d_gpu,
    "disk":            _d_disk,
    "network":         _d_network,
    "startup":         _d_startup,
    "maintenance":     _d_maintenance,
    "tree":            _d_tree,
    "multisymptom":    _d_multisymptom,
    "ai_search":       _d_ai_search,
    "stress":          _d_stress,
    "map2d":           _d_map2d,
    "twin3d":          _d_twin3d,
    "tickets":         _d_tickets,
    "account":         _d_account,
    "store":           _d_store,
    "shield":          _d_shield,
    "feedback":        _d_feedback,
    "bios":            _d_bios,
    "save":            _d_save,
    "refresh":         _d_refresh,
    "fullscreen":      _d_fullscreen,
    "exit_fullscreen": _d_exit_fullscreen,
    "logout":          _d_logout,
    "search":          _d_search,
    "play":            _d_play,
    "stop":            _d_stop,
    "check":           _d_check,
    "warn":            _d_warn,
    "error":           _d_error,
    "info":            _d_info,
    "restore":         _d_restore,
    "lock":            _d_lock,
    "key":             _d_key,
    "os_windows":      _d_os_windows,
    "os_macos":        _d_os_macos,
    "os_linux":        _d_os_linux,
    "palette":         _d_palette,
    "bolt":            _d_bolt,
    "external":        _d_external,
    "copy":            _d_copy,
    "back":            _d_back,
    "close":           _d_close,
    "clock":           _d_clock,
    "command":         _d_command,
}

ICONOS_DISPONIBLES: tuple[str, ...] = tuple(sorted(_DRAWERS.keys()))


def render_icono_pil(
    nombre: str,
    color: str = "#F3F6FC",
    size: int = 16,
    os_style: str = "windows",
) -> Image.Image:
    """Renderiza un icono vectorial 2x HiDPI en RGBA con caché determinista."""
    px = max(10, int(size))
    key = (nombre, color.lower(), px, os_style)
    cached = _PIL_CACHE.get(key)
    if cached is not None:
        return cached

    s = max(96, px * 6)
    lienzo = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    draw = ImageDraw.Draw(lienzo)
    drawer = _DRAWERS.get(nombre, _d_info)
    drawer(draw, s, _rgba(color), _stroke_width(s, os_style))

    img = lienzo.resize((px * 2, px * 2), Image.Resampling.LANCZOS)
    _PIL_CACHE[key] = img
    return img


def icono_ui(
    nombre: str,
    color: str | None = None,
    size: int = 16,
    os_style: str | None = None,
) -> ctk.CTkImage:
    """Devuelve un CTkImage HiDPI listo para botones y filas de navegación."""
    from core.ui_theme import P, THEME_SPEC

    col = color or P["texto_sec"]
    style = os_style or THEME_SPEC.get("icon_style", "windows")
    px = max(10, int(size))
    key = (nombre, col.lower(), px, style)
    cached = _CTK_CACHE.get(key)
    if cached is not None:
        return cached
    pil_img = render_icono_pil(nombre, color=col, size=px, os_style=style)
    ctk_img = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=(px, px))
    _CTK_CACHE[key] = ctk_img
    return ctk_img


def limpiar_cache_iconos() -> None:
    _CTK_CACHE.clear()
