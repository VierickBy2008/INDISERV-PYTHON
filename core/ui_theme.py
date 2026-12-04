"""
core/ui_theme.py — Sistema de Diseño Multi-SO y Componentes de Ingeniería
=========================================================================
Paleta, tipografías tabulares, geometría nativa por sistema operativo
(Windows 11 Fluent, macOS Instruments, Linux Libadwaita) y componentes
reutilizables optimizados para CustomTkinter + Pillow HiDPI + Cython.
"""

from __future__ import annotations

import math
import sys
import tkinter as tk
from typing import Callable

import customtkinter as ctk
from PIL import Image, ImageDraw

from core.os_chrome import (
    OS_THEMES,
    aplicar_chrome_nativo_ventana,
    cargar_preferencia_so,
    detectar_so_nativo,
    guardar_preferencia_so,
    normalizar_perfil_so,
    resolver_fuente_familia,
)

FRAME_MS: int = 16

# Diccionarios mutados in-place al cambiar de perfil SO para que cualquier módulo
# que importó `from core.ui_theme import P, THEME_SPEC, FUENTES` refleje el nuevo tema al instante.
P: dict[str, str] = {}
THEME_SPEC: dict[str, object] = {}
FUENTES: dict[str, tuple] = {}
_VARIANTES: dict[str, tuple[str, str, str]] = {}
_BADGES: dict[str, tuple[str, str]] = {}

_PREFERENCIA_SO: str = "auto"
_PERFIL_SO_ACTIVO: str = detectar_so_nativo()
_FAMILIAS_TK_CACHE: set[str] | None = None

_SANS = "Segoe UI"
_SANS_BOLD = "Segoe UI Semibold"
_MONO = "Consolas"

F_H1: tuple = (_SANS_BOLD, 22)
F_H2: tuple = (_SANS_BOLD, 17)
F_H3: tuple = (_SANS_BOLD, 13)
F_BODY: tuple = (_SANS, 12)
F_SMALL: tuple = (_SANS, 11)
F_CAPTION: tuple = (_SANS, 10)
F_MONO: tuple = (_MONO, 11)
F_METRIC: tuple = (_MONO, 19, "bold")
F_METRIC_MONO: tuple = (_MONO, 19, "bold")


def _recalcular_variantes_y_badges() -> None:
    _VARIANTES.clear()
    _VARIANTES.update({
        "primario":   (P["primario"], P["primario_h"], "#03160f"),
        "acento":     (P["acento"], P["acento_h"], "#061520"),
        "modulo":     (P["card_alt"], P["neutro_h"], P["texto"]),
        "util":       (P["card"], P["card_alt"], P["texto"]),
        "azul":       (P["azul"], P["azul_h"], "#ffffff"),
        "violeta":    (P["violeta"], P["violeta_h"], "#ffffff"),
        "ambar":      (P["ambar"], P["ambar_h"], "#1a1002"),
        "peligro":    (P["err_bg"], "#571a23", "#fca5a5"),
        "neutro":     (P["neutro"], P["neutro_h"], P["texto"]),
        "fantasma":   ("transparent", P["card_alt"], P["texto_sec"]),
    })
    _BADGES.clear()
    _BADGES.update({
        "ok":      (P["ok_bg"], P["primario"]),
        "warn":    (P["warn_bg"], P["ambar"]),
        "err":     (P["err_bg"], P["rojo"]),
        "info":    (P["info_bg"], P["acento"]),
        "neutro":  (P["card_alt"], P["texto_sec"]),
        "violeta": ("#24123f", P["violeta_h"]),
    })


def _recalcular_fuentes(tema_fonts: dict[str, tuple[str, ...]], perfil: str) -> None:
    global _SANS, _SANS_BOLD, _MONO
    global F_H1, F_H2, F_H3, F_BODY, F_SMALL, F_CAPTION, F_MONO, F_METRIC, F_METRIC_MONO

    _SANS = resolver_fuente_familia(tema_fonts["sans_candidates"], _FAMILIAS_TK_CACHE)
    _SANS_BOLD = resolver_fuente_familia(tema_fonts["sans_bold_candidates"], _FAMILIAS_TK_CACHE)
    _MONO = resolver_fuente_familia(tema_fonts["mono_candidates"], _FAMILIAS_TK_CACHE)

    usa_bold = _SANS_BOLD == _SANS or perfil == "linux"
    F_H1 = (_SANS_BOLD, 21, "bold") if usa_bold else (_SANS_BOLD, 21)
    F_H2 = (_SANS_BOLD, 16, "bold") if usa_bold else (_SANS_BOLD, 16)
    F_H3 = (_SANS_BOLD, 12, "bold") if usa_bold else (_SANS_BOLD, 13)
    F_BODY = (_SANS, 12)
    F_SMALL = (_SANS, 11)
    F_CAPTION = (_SANS, 10)
    F_MONO = (_MONO, 11)
    F_METRIC = (_MONO, 19, "bold")
    F_METRIC_MONO = (_MONO, 19, "bold")

    FUENTES.clear()
    FUENTES.update({
        "h1":          F_H1,
        "h2":          F_H2,
        "h3":          F_H3,
        "body":        F_BODY,
        "small":       F_SMALL,
        "small_bold":  (_SANS_BOLD, 11, "bold") if usa_bold else (_SANS_BOLD, 11),
        "caption":     F_CAPTION,
        "overline":    (_SANS_BOLD, 9, "bold") if usa_bold else (_SANS_BOLD, 9),
        "badge":       (_SANS_BOLD, 10, "bold") if usa_bold else (_SANS_BOLD, 10),
        "mono":        F_MONO,
        "mono_small":  (_MONO, 10),
        "mono_bold":   (_MONO, 11, "bold"),
        "metric":      F_METRIC,
        "metric_mono": F_METRIC_MONO,
        "metric_lg":   (_MONO, 24, "bold"),
    })


def font(rol: str = "body") -> tuple:
    """Devuelve la tupla de fuente viva para el rol indicado del perfil SO actual."""
    return FUENTES.get(rol, F_BODY)


def sincronizar_fuentes_sistema(root=None) -> None:
    """Detecta familias reales instaladas en el sistema operativo una vez existe Tk."""
    global _FAMILIAS_TK_CACHE
    try:
        from tkinter import font as tkfont

        fams = set(tkfont.families(root))
        if fams:
            _FAMILIAS_TK_CACHE = fams
            tema = OS_THEMES.get(_PERFIL_SO_ACTIVO, OS_THEMES["windows"])
            _recalcular_fuentes(tema["fonts"], _PERFIL_SO_ACTIVO)
    except Exception:
        pass


def aplicar_perfil_so(preferencia: str = "auto", persistir: bool = False) -> str:
    """
    Aplica en caliente el perfil de diseño ('auto' | 'windows' | 'macos' | 'linux').
    Muta P, THEME_SPEC, FUENTES, _VARIANTES y _BADGES in-place.
    """
    global _PREFERENCIA_SO, _PERFIL_SO_ACTIVO

    pref_norm = "auto" if (preferencia or "").strip().lower() == "auto" else normalizar_perfil_so(preferencia)
    perfil = normalizar_perfil_so(pref_norm)
    _PREFERENCIA_SO = pref_norm
    _PERFIL_SO_ACTIVO = perfil

    if persistir:
        guardar_preferencia_so(pref_norm)

    tema = OS_THEMES.get(perfil, OS_THEMES["windows"])
    P.clear()
    P.update(tema["palette"])
    THEME_SPEC.clear()
    THEME_SPEC.update(tema["spec"])
    _recalcular_variantes_y_badges()
    _recalcular_fuentes(tema["fonts"], perfil)
    return perfil


def obtener_perfil_so_activo() -> str:
    return _PERFIL_SO_ACTIVO


def obtener_preferencia_so() -> str:
    return _PREFERENCIA_SO


# Inicialización inmediata al importar el módulo
aplicar_perfil_so(_PREFERENCIA_SO, persistir=False)


def _hex_to_rgb(hex_col: str) -> tuple[int, int, int]:
    h = (hex_col or "#000000").lstrip("#")
    if len(h) != 6:
        return (22, 25, 32)
    try:
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
    except ValueError:
        return (22, 25, 32)


def _lerp_hex(c1: str, c2: str, t: float) -> str:
    """Interpolación lineal RGB entre dos colores hexadecimales (0.0 <= t <= 1.0)."""
    if c1 == "transparent":
        c1 = P["card"]
    if c2 == "transparent":
        c2 = P["card"]
    t = max(0.0, min(1.0, float(t)))
    r1, g1, b1 = _hex_to_rgb(c1)
    r2, g2, b2 = _hex_to_rgb(c2)
    r = int(r1 + (r2 - r1) * t)
    g = int(g1 + (g2 - g1) * t)
    b = int(b1 + (b2 - b1) * t)
    return f"#{r:02x}{g:02x}{b:02x}"


def _ease_out_quart(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 4


def color_por_umbral(pct: float, warn: float = 70, err: float = 90) -> str:
    """Verde < warn <= ámbar < err <= rojo."""
    if pct >= err:
        return P["rojo"]
    if pct >= warn:
        return P["ambar"]
    return P["primario"]


def nivel_por_umbral(pct: float, warn: float = 70, err: float = 90) -> str:
    if pct >= err:
        return "err"
    if pct >= warn:
        return "warn"
    return "ok"


def _vivo(widget) -> bool:
    try:
        return bool(widget.winfo_exists())
    except Exception:
        return False


def animar_entrada_panel(
    panel,
    relx: float = 0.5,
    rely_final: float = 0.5,
    desplazamiento: float = 0.0,
    pasos: int = 1,
) -> None:
    """Posiciona el panel al instante sin re-layouts incrementales."""
    if not _vivo(panel):
        return
    panel.place(relx=relx, rely=rely_final, anchor="center")


def habilitar_scroll_fluido(scroll_frame) -> None:
    """Ajusta el incremento nativo del canvas según plataforma para scroll suave."""
    canvas = getattr(scroll_frame, "_parent_canvas", None)
    if canvas is None:
        return
    try:
        if sys.platform.startswith("win"):
            inc = 3
        elif sys.platform == "darwin":
            inc = 6
        else:
            inc = 32
        canvas.configure(yscrollincrement=inc)
    except Exception:
        pass


def _adjuntar_hover_borde_60fps(widget, color_base: str, color_hover: str, pasos: int = 8) -> None:
    """Realza el borde en 1 paso nítido al pasar el cursor."""
    if color_base == color_hover:
        return

    def _on_enter(_e=None):
        if _vivo(widget):
            try:
                widget.configure(border_color=color_hover)
            except Exception:
                pass

    def _on_leave(_e=None):
        if _vivo(widget):
            try:
                widget.configure(border_color=color_base)
            except Exception:
                pass

    try:
        widget.bind("<Enter>", _on_enter, add="+")
        widget.bind("<Leave>", _on_leave, add="+")
    except Exception:
        pass


def boton(
    parent,
    texto: str,
    comando: Callable | None = None,
    variante: str = "primario",
    icono: str | None = None,
    icono_size: int = 15,
    icono_color: str | None = None,
    **kw,
) -> ctk.CTkButton:
    fg, hover, txt = _VARIANTES.get(variante, _VARIANTES["primario"])
    hover_borde = kw.pop("hover_border_color", None)
    radio = int(THEME_SPEC.get("radius_btn", 7))
    opciones = dict(
        text=texto,
        command=comando,
        fg_color=fg,
        hover_color=hover,
        text_color=txt,
        corner_radius=radio,
        height=34,
        font=font("h3"),
    )
    if variante == "modulo":
        opciones.update(border_width=1, border_color=P["borde"])
        hover_borde = hover_borde or P["acento"]
    elif variante == "util":
        opciones.update(border_width=1, border_color=P["borde"])
        hover_borde = hover_borde or P["borde_fuerte"]
    elif variante == "peligro":
        opciones.update(border_width=1, border_color="#6b1d25")
        hover_borde = hover_borde or P["rojo"]
    elif variante == "neutro":
        opciones.update(border_width=1, border_color=P["borde_fuerte"])
        hover_borde = hover_borde or P["acento"]
    elif variante == "fantasma":
        opciones.update(border_width=1, border_color=P["borde"])
        hover_borde = hover_borde or P["acento"]

    icon_ref = None
    if icono and "image" not in kw:
        from core.ui_icons import icono_ui

        ic_col = icono_color or (txt if variante in ("primario", "acento", "azul", "violeta", "ambar") else P["texto_sec"])
        icon_ref = icono_ui(icono, color=ic_col, size=icono_size)
        opciones["image"] = icon_ref
        opciones.setdefault("compound", "left")

    opciones.update(kw)
    btn = ctk.CTkButton(parent, **opciones)
    if icon_ref is not None:
        btn._ui_icon_ref = icon_ref
    borde_base = opciones.get("border_color", P["borde_fuerte"])
    tiene_borde = bool(hover_borde and opciones.get("border_width", 0))
    if tiene_borde:
        _adjuntar_hover_borde_60fps(btn, borde_base, hover_borde)
    return btn


_OAUTH_PIL_CACHE: dict[tuple[str, int], Image.Image] = {}


def _dibujar_pil_google(size: int = 18) -> Image.Image:
    """Renderiza programáticamente la 'G' multicolor oficial de Google con supersampling 6x."""
    px = max(12, int(size))
    key = ("google", px)
    if key in _OAUTH_PIL_CACHE:
        return _OAUTH_PIL_CACHE[key]

    s = max(128, px * 6)
    cx = cy = s / 2.0
    r_out = s * 0.44
    r_in = s * 0.255
    bbox_out = (cx - r_out, cy - r_out, cx + r_out, cy + r_out)
    bbox_in = (cx - r_in, cy - r_in, cx + r_in, cy + r_in)

    azul = (66, 133, 244, 255)
    verde = (52, 168, 83, 255)
    amarillo = (251, 188, 5, 255)
    rojo = (234, 67, 53, 255)

    lienzo = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    draw = ImageDraw.Draw(lienzo)
    draw.pieslice(bbox_out, 214, 318, fill=rojo)
    draw.pieslice(bbox_out, 146, 214, fill=amarillo)
    draw.pieslice(bbox_out, 50, 146, fill=verde)
    draw.pieslice(bbox_out, -13, 50, fill=azul)
    draw.ellipse(bbox_in, fill=(0, 0, 0, 0))

    barra_layer = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d_bar = ImageDraw.Draw(barra_layer)
    bar_top = cy - s * 0.088
    bar_bot = cy + s * 0.088
    d_bar.rectangle((cx - s * 0.01, bar_top, cx + r_out, bar_bot), fill=azul)

    mask_circ = Image.new("L", (s, s), 0)
    ImageDraw.Draw(mask_circ).ellipse(bbox_out, fill=255)
    barra_recortada = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    barra_recortada.paste(barra_layer, (0, 0), mask_circ)

    lienzo = Image.alpha_composite(lienzo, barra_recortada)
    img_final = lienzo.resize((px * 2, px * 2), Image.Resampling.LANCZOS)
    _OAUTH_PIL_CACHE[key] = img_final
    return img_final


def _dibujar_pil_github(size: int = 18) -> Image.Image:
    """Renderiza programáticamente la silueta blanca oficial de GitHub (Invertocat) a alta nitidez."""
    px = max(12, int(size))
    key = ("github", px)
    if key in _OAUTH_PIL_CACHE:
        return _OAUTH_PIL_CACHE[key]

    s = max(128, px * 6)
    blanco = (255, 255, 255, 255)
    transparente = (0, 0, 0, 0)

    lienzo = Image.new("RGBA", (s, s), transparente)
    draw = ImageDraw.Draw(lienzo)
    pad = s * 0.055
    draw.ellipse((pad, pad, s - pad, s - pad), fill=blanco)
    draw.ellipse((s * 0.235, s * 0.285, s * 0.765, s * 0.685), fill=transparente)
    draw.polygon(
        [(s * 0.255, s * 0.39), (s * 0.235, s * 0.185), (s * 0.405, s * 0.295)],
        fill=transparente,
    )
    draw.polygon(
        [(s * 0.745, s * 0.39), (s * 0.765, s * 0.185), (s * 0.595, s * 0.295)],
        fill=transparente,
    )
    draw.rounded_rectangle(
        (s * 0.375, s * 0.635, s * 0.625, s * 0.98),
        radius=int(s * 0.08),
        fill=transparente,
    )
    draw.arc(
        (s * 0.17, s * 0.60, s * 0.43, s * 0.84),
        start=30,
        end=195,
        fill=transparente,
        width=max(4, int(s * 0.068)),
    )

    img_final = lienzo.resize((px * 2, px * 2), Image.Resampling.LANCZOS)
    _OAUTH_PIL_CACHE[key] = img_final
    return img_final


def icono_google(size: int = 18) -> ctk.CTkImage:
    px = max(12, int(size))
    img = _dibujar_pil_google(px)
    return ctk.CTkImage(light_image=img, dark_image=img, size=(px, px))


def icono_github(size: int = 18) -> ctk.CTkImage:
    px = max(12, int(size))
    img = _dibujar_pil_github(px)
    return ctk.CTkImage(light_image=img, dark_image=img, size=(px, px))


def separador_oauth(parent, texto: str = "o continúa con") -> ctk.CTkFrame:
    fila = ctk.CTkFrame(parent, fg_color="transparent")
    fila.grid_columnconfigure(0, weight=1)
    fila.grid_columnconfigure(2, weight=1)

    ctk.CTkFrame(fila, height=1, fg_color=P["borde"], corner_radius=0).grid(
        row=0, column=0, sticky="ew", padx=(0, 10)
    )
    ctk.CTkLabel(fila, text=texto, font=font("caption"), text_color=P["texto_dim"]).grid(
        row=0, column=1
    )
    ctk.CTkFrame(fila, height=1, fg_color=P["borde"], corner_radius=0).grid(
        row=0, column=2, sticky="ew", padx=(10, 0)
    )
    return fila


def boton_oauth(
    parent,
    proveedor: str,
    comando: Callable | None = None,
    texto: str | None = None,
    icon_size: int = 18,
    **kw,
) -> ctk.CTkButton:
    prov = str(proveedor or "").strip().lower()
    if prov == "google":
        icono = icono_google(icon_size)
        etiqueta_txt = texto or "  Continuar con Google"
        hover_borde = "#4285f4"
    elif prov == "github":
        icono = icono_github(icon_size)
        etiqueta_txt = texto or "  Continuar con GitHub"
        hover_borde = "#e2e8f0"
    else:
        raise ValueError(f"Proveedor OAuth no soportado: {proveedor!r}")

    radio = int(THEME_SPEC.get("radius_btn", 7))
    opciones = dict(
        text=etiqueta_txt,
        image=icono,
        compound="left",
        command=comando,
        fg_color=P["card_alt"],
        hover_color=P["neutro_h"],
        text_color=P["texto"],
        border_width=1,
        border_color=P["borde_fuerte"],
        corner_radius=radio,
        height=36,
        font=font("h3"),
    )
    opciones.update(kw)
    btn = ctk.CTkButton(parent, **opciones)
    btn._oauth_icon_ref = icono
    _adjuntar_hover_borde_60fps(btn, opciones.get("border_color", P["borde_fuerte"]), hover_borde)
    return btn


def tarjeta(parent, alt: bool = False, hover: bool = False, **kw) -> ctk.CTkFrame:
    borde_ini = kw.get("border_color", P["borde"])
    radio = int(THEME_SPEC.get("radius_card", 8))
    opciones = dict(
        fg_color=P["card_alt"] if alt else P["card"],
        corner_radius=radio,
        border_width=1,
        border_color=borde_ini,
    )
    opciones.update(kw)
    frame = ctk.CTkFrame(parent, **opciones)
    if hover:
        _adjuntar_hover_borde_60fps(frame, borde_ini, P["borde_fuerte"])
    return frame


def entrada(parent, placeholder: str, **kw) -> ctk.CTkEntry:
    radio = int(THEME_SPEC.get("radius_input", 6))
    opciones = dict(
        placeholder_text=placeholder,
        height=36,
        corner_radius=radio,
        fg_color=P["surface"],
        border_color=P["borde_fuerte"],
        border_width=1,
        text_color=P["texto"],
        placeholder_text_color=P["texto_dim"],
        font=font("body"),
    )
    opciones.update(kw)
    ent = ctk.CTkEntry(parent, **opciones)
    _adjuntar_hover_borde_60fps(ent, P["borde_fuerte"], P["acento"])
    try:
        ent.bind("<FocusIn>", lambda _e: ent.configure(border_color=P["acento"]), add="+")
        ent.bind("<FocusOut>", lambda _e: ent.configure(border_color=P["borde_fuerte"]), add="+")
    except Exception:
        pass
    return ent


def etiqueta(parent, texto: str, estilo: str = "body", **kw) -> ctk.CTkLabel:
    mapa = {
        "h1":      (font("h1"), P["texto"]),
        "h2":      (font("h2"), P["texto"]),
        "h3":      (font("h3"), P["texto"]),
        "body":    (font("body"), P["texto"]),
        "sec":     (font("small"), P["texto_sec"]),
        "caption": (font("caption"), P["texto_dim"]),
        "mono":    (font("mono"), P["texto_sec"]),
        "metric":  (font("metric"), P["texto"]),
    }
    fuente, color = mapa.get(estilo, mapa["body"])
    opciones = dict(text=texto, font=fuente, text_color=color, anchor="w", justify="left")
    opciones.update(kw)
    return ctk.CTkLabel(parent, **opciones)


def overline(parent, texto: str, color: str | None = None) -> ctk.CTkLabel:
    """Encabezado compacto de sección en estilo hoja técnica."""
    return ctk.CTkLabel(
        parent,
        text=texto.upper(),
        font=font("overline"),
        text_color=color or P["texto_dim"],
        anchor="w",
    )


def estilo_checkbox() -> dict:
    return dict(
        fg_color=P["primario"],
        hover_color=P["primario_h"],
        border_color=P["borde_fuerte"],
        checkmark_color="#04140e",
        text_color=P["texto"],
        corner_radius=4,
        border_width=2,
    )


def estilo_combo() -> dict:
    radio = int(THEME_SPEC.get("radius_input", 6))
    return dict(
        fg_color=P["surface"],
        border_color=P["borde_fuerte"],
        button_color=P["neutro"],
        button_hover_color=P["neutro_h"],
        dropdown_fg_color=P["card_alt"],
        dropdown_hover_color=P["neutro"],
        dropdown_text_color=P["texto"],
        text_color=P["texto"],
        font=font("small"),
        dropdown_font=font("small"),
        corner_radius=radio,
    )


def estilo_segmentado() -> dict:
    radio = int(THEME_SPEC.get("radius_btn", 6))
    return dict(
        fg_color=P["surface"],
        selected_color=P["acento"],
        selected_hover_color=P["acento_h"],
        unselected_color=P["card"],
        unselected_hover_color=P["card_alt"],
        text_color=P["texto"],
        font=font("small"),
        corner_radius=radio,
    )


def estilo_tabview() -> dict:
    radio = int(THEME_SPEC.get("radius_card", 8))
    return dict(
        fg_color=P["card"],
        border_width=1,
        border_color=P["borde"],
        corner_radius=radio,
        segmented_button_fg_color=P["surface"],
        segmented_button_selected_color=P["acento"],
        segmented_button_selected_hover_color=P["acento_h"],
        segmented_button_unselected_color=P["surface"],
        segmented_button_unselected_hover_color=P["card_alt"],
        text_color=P["texto"],
    )


def estilo_textbox() -> dict:
    radio = int(THEME_SPEC.get("radius_card", 8))
    return dict(
        fg_color=P["surface"],
        border_width=1,
        border_color=P["borde"],
        text_color=P["texto_sec"],
        font=font("mono"),
        corner_radius=radio,
        scrollbar_button_color=P["neutro"],
        scrollbar_button_hover_color=P["neutro_h"],
    )


class Badge(ctk.CTkLabel):
    """Pastilla de estado: ok / warn / err / info / neutro / violeta."""

    def __init__(self, parent, texto: str, tipo: str = "neutro", **kw):
        bg, fg = _BADGES.get(tipo, _BADGES["neutro"])
        radio = int(THEME_SPEC.get("radius_badge", 6))
        opciones = dict(
            text=f"  {texto}  ",
            fg_color=bg,
            text_color=fg,
            corner_radius=radio,
            font=font("badge"),
            height=22,
        )
        opciones.update(kw)
        super().__init__(parent, **opciones)
        self.tipo = tipo

    def set(self, texto: str, tipo: str | None = None):
        if tipo:
            bg, fg = _BADGES.get(tipo, _BADGES["neutro"])
            self.configure(fg_color=bg, text_color=fg)
            self.tipo = tipo
        self.configure(text=f"  {texto}  ")


class BarraMetrica(ctk.CTkFrame):
    """Etiqueta + lectura tabular monoespaciada + barra de progreso."""

    def __init__(
        self,
        parent,
        titulo: str,
        valor_pct: float = 0.0,
        texto_valor: str = "",
        warn: float = 70,
        err: float = 90,
        alto_barra: int = 7,
        animar: bool = False,
        **kw,
    ):
        super().__init__(parent, fg_color="transparent", **kw)
        self._warn, self._err = warn, err
        self._actual = 0.0
        self._color_actual = P["primario"]
        self._after: str | None = None

        fila = ctk.CTkFrame(self, fg_color="transparent")
        fila.pack(fill="x")
        self.lbl_titulo = ctk.CTkLabel(
            fila, text=titulo, font=font("small"), text_color=P["texto_sec"], anchor="w"
        )
        self.lbl_titulo.pack(side="left")
        self.lbl_valor = ctk.CTkLabel(
            fila, text=texto_valor, font=font("mono_bold"), text_color=P["texto"], anchor="e"
        )
        self.lbl_valor.pack(side="right")

        self.barra = ctk.CTkProgressBar(
            self, height=alto_barra, corner_radius=3, fg_color=P["surface"], progress_color=P["primario"]
        )
        self.barra.pack(fill="x", pady=(4, 0))
        self.barra.set(0)
        self.set(valor_pct, texto_valor, animar=animar)

    def set(self, valor_pct: float, texto_valor: str | None = None, animar: bool = False):
        try:
            destino = max(0.0, min(100.0, float(valor_pct)))
        except (TypeError, ValueError):
            destino = 0.0
        if texto_valor is not None:
            self.lbl_valor.configure(text=texto_valor)
        color_dest = color_por_umbral(destino, self._warn, self._err)
        if self._after:
            try:
                self.after_cancel(self._after)
            except Exception:
                pass
            self._after = None
        if not animar or abs(destino - self._actual) < 0.5:
            self._actual = destino
            if color_dest != self._color_actual:
                self._color_actual = color_dest
                self.barra.configure(progress_color=color_dest)
            self.barra.set(destino / 100)
            return
        if color_dest != self._color_actual:
            self._color_actual = color_dest
            self.barra.configure(progress_color=color_dest)
        self._animar(self._actual, destino, paso=0, total=3)

    def _animar(self, desde: float, hasta: float, paso: int, total: int):
        if not _vivo(self):
            return
        t = _ease_out_quart((paso + 1) / total)
        valor = desde + (hasta - desde) * t
        self._actual = valor
        self.barra.set(valor / 100)
        if paso + 1 < total:
            self._after = self.after(18, lambda: self._animar(desde, hasta, paso + 1, total))
        else:
            self._after = None

    @property
    def valor(self) -> float:
        return self._actual


class TarjetaMetrica(ctk.CTkFrame):
    """KPI técnico con tipografía tabular auto-escalable para evitar recortes en textos largos."""

    @staticmethod
    def _fuente_valor(texto: str) -> tuple:
        n = len(str(texto or ""))
        if n <= 11:
            return font("metric_mono")
        if n <= 17:
            return (_MONO, 15, "bold")
        return font("h3")

    def __init__(
        self,
        parent,
        titulo: str,
        valor: str = "—",
        subtitulo: str = "",
        color: str | None = None,
        **kw,
    ):
        radio = int(THEME_SPEC.get("radius_card", 8))
        opciones = dict(
            fg_color=P["card"],
            corner_radius=radio,
            border_width=1,
            border_color=P["borde"],
        )
        opciones.update(kw)
        super().__init__(parent, **opciones)
        self._acento = color or P["acento"]
        overline(self, titulo).pack(anchor="w", padx=12, pady=(10, 2))
        self.lbl_valor = ctk.CTkLabel(
            self,
            text=valor,
            font=self._fuente_valor(valor),
            text_color=color or P["texto"],
            anchor="w",
        )
        self.lbl_valor.pack(anchor="w", fill="x", padx=12)
        self.lbl_sub = ctk.CTkLabel(
            self, text=subtitulo, font=font("caption"), text_color=P["texto_dim"], anchor="w"
        )
        self.lbl_sub.pack(anchor="w", fill="x", padx=12, pady=(1, 10))

    def set(self, valor: str, subtitulo: str | None = None, color: str | None = None):
        self.lbl_valor.configure(text=valor, font=self._fuente_valor(valor))
        if color and color != self._acento:
            self._acento = color
            self.lbl_valor.configure(text_color=color)
        if subtitulo is not None:
            self.lbl_sub.configure(text=subtitulo)


class PuntoPulso(ctk.CTkLabel):
    """Indicador de estado con respiración suave solo durante pruebas activas."""

    def __init__(self, parent, color: str | None = None, **kw):
        super().__init__(parent, text="●", font=font("body"), text_color=P["texto_dim"], **kw)
        self._color = color or P["primario"]
        self._on = False
        self._fase = 0.0
        self._after: str | None = None

    def iniciar(self, color: str | None = None):
        if color:
            self._color = color
        if self._after:
            try:
                self.after_cancel(self._after)
            except Exception:
                pass
            self._after = None
        self._on = True
        self._tick()

    def detener(self, color: str | None = None):
        self._on = False
        if self._after:
            try:
                self.after_cancel(self._after)
            except Exception:
                pass
            self._after = None
        if _vivo(self):
            self.configure(text_color=color or P["texto_dim"])

    def _tick(self):
        if not self._on or not _vivo(self):
            return
        self._fase = (self._fase + 0.8) % (2.0 * math.pi)
        onda = 0.5 + 0.5 * math.sin(self._fase)
        col = _lerp_hex(P["borde_fuerte"], self._color, onda)
        self.configure(text_color=col)
        self._after = self.after(250, self._tick)


class Sparkline(tk.Canvas):
    """Osciloscopio/mini-gráfico de líneas con rejilla suiza y redibujado directo."""

    def __init__(self, parent, ancho: int = 400, alto: int = 96, max_puntos: int = 48, **kw):
        super().__init__(
            parent,
            width=ancho,
            height=alto,
            bg=P["surface"],
            highlightthickness=1,
            highlightbackground=P["borde"],
            **kw,
        )
        self.W, self.H = ancho, alto
        self.max_puntos = max_puntos
        self.series: dict[str, dict] = {}
        self.bind("<Configure>", self._al_redimensionar)
        self._dibujar_rejilla()

    def _al_redimensionar(self, event=None):
        if event is None:
            return
        nw, nh = int(getattr(event, "width", 0)), int(getattr(event, "height", 0))
        if nw > 40 and nh > 30 and (nw != self.W or nh != self.H):
            self.W, self.H = nw, nh
            self.delete("grid")
            self._dibujar_rejilla()
            self._redibujar()

    def agregar_serie(self, nombre: str, color: str, maximo: float | None = None):
        self.series[nombre] = {"color": color, "datos": [], "max": maximo}

    def limpiar(self):
        for s in self.series.values():
            s["datos"].clear()
        self._redibujar()

    def push(self, nombre: str, valor: float):
        s = self.series.get(nombre)
        if s is None:
            return
        v = float(valor or 0.0)
        s["datos"].append(v)
        if len(s["datos"]) > self.max_puntos:
            s["datos"].pop(0)
        if _vivo(self):
            self._redibujar()

    def _dibujar_rejilla(self):
        # Líneas horizontales de 25%, 50%, 75%
        for i in range(1, 4):
            y = self.H * i / 4
            self.create_line(0, y, self.W, y, fill=P["borde"], dash=(2, 4), tags="grid")
        # Líneas verticales técnicas cada 20%
        for j in range(1, 5):
            x = self.W * j / 5
            self.create_line(x, 0, x, self.H, fill=_lerp_hex(P["surface"], P["borde"], 0.65), dash=(1, 5), tags="grid")

    def _redibujar(self):
        self.delete("serie")
        pad = 8
        trazas: list[tuple[dict, list[float]]] = []
        for s in self.series.values():
            datos = s["datos"]
            if len(datos) < 2:
                continue
            tope = s["max"] or max(max(datos), 1e-9) * 1.15
            paso = (self.W - 2 * pad) / max(1, (self.max_puntos - 1))
            offset_x = (self.max_puntos - len(datos)) * paso
            puntos: list[float] = []
            for i, v in enumerate(datos):
                x = pad + offset_x + i * paso
                y = self.H - pad - (min(max(v, 0.0), tope) / tope) * (self.H - 2 * pad)
                puntos.extend((x, y))
            trazas.append((s, puntos))

        # Paso 1: relleno sutil solo para la serie primaria para no ocultar la secundaria
        if trazas:
            s0, pts0 = trazas[0]
            poly = [pts0[0], self.H - pad] + pts0 + [pts0[-2], self.H - pad]
            fill_tint = _lerp_hex(P["surface"], s0["color"], 0.16)
            self.create_polygon(*poly, fill=fill_tint, outline="", tags="serie")

        # Paso 2: todas las líneas y puntos terminales encima para máxima legibilidad
        for s, puntos in trazas:
            self.create_line(*puntos, fill=s["color"], width=2, smooth=False, tags="serie")
            lx, ly = puntos[-2], puntos[-1]
            col_halo = _lerp_hex(P["surface"], s["color"], 0.45)
            self.create_oval(lx - 5, ly - 5, lx + 5, ly + 5, outline=col_halo, width=1, tags="serie")
            self.create_oval(lx - 3, ly - 3, lx + 3, ly + 3, fill=s["color"], outline="", tags="serie")


class OsciloscopioTelemetria(ctk.CTkFrame):
    """Instrumento en vivo de telemetría (CPU % y RAM %) con lectura tabular y pausa segura."""

    def __init__(self, parent, titulo: str = "Osciloscopio de Telemetría en Vivo", alto: int = 112, **kw):
        radio = int(THEME_SPEC.get("radius_card", 8))
        opciones = dict(
            fg_color=P["card"],
            corner_radius=radio,
            border_width=1,
            border_color=P["borde"],
        )
        opciones.update(kw)
        super().__init__(parent, **opciones)
        self._after_id: str | None = None
        self._activo: bool = False

        cab = ctk.CTkFrame(self, fg_color="transparent")
        cab.pack(fill="x", padx=12, pady=(10, 6))
        overline(cab, titulo, color=P["acento"]).pack(side="left")

        ley = ctk.CTkFrame(cab, fg_color="transparent")
        ley.pack(side="right")
        ram_col = P["ambar"] if P["primario"].lower() == P["acento"].lower() else P["primario"]
        self._lbl_cpu = ctk.CTkLabel(
            ley, text="CPU  --.-%", font=font("mono_bold"), text_color=P["acento"]
        )
        self._lbl_cpu.pack(side="left", padx=(0, 12))
        self._lbl_ram = ctk.CTkLabel(
            ley, text="RAM  --.-%", font=font("mono_bold"), text_color=ram_col
        )
        self._lbl_ram.pack(side="left")

        self.canvas = Sparkline(self, ancho=520, alto=alto, max_puntos=48)
        self.canvas.pack(fill="x", expand=True, padx=12, pady=(0, 10))
        self.canvas.agregar_serie("cpu", P["acento"], maximo=100.0)
        self.canvas.agregar_serie("ram", ram_col, maximo=100.0)

        self.bind("<Destroy>", lambda _e: self.detener(), add="+")

    def iniciar(self, intervalo_ms: int = 1000) -> None:
        if self._activo:
            return
        self._activo = True
        self._intervalo = max(400, int(intervalo_ms))
        self._tick()

    def detener(self) -> None:
        self._activo = False
        if self._after_id:
            try:
                self.after_cancel(self._after_id)
            except Exception:
                pass
            self._after_id = None

    def _tick(self) -> None:
        if not self._activo or not _vivo(self):
            return
        try:
            visible = bool(self.winfo_viewable())
        except Exception:
            visible = True
        if visible:
            try:
                import psutil

                cpu = float(psutil.cpu_percent(interval=None))
                ram = float(psutil.virtual_memory().percent)
                self.canvas.push("cpu", cpu)
                self.canvas.push("ram", ram)
                self._lbl_cpu.configure(text=f"CPU {cpu:5.1f}%")
                self._lbl_ram.configure(text=f"RAM {ram:5.1f}%")
            except Exception:
                pass
        if self._activo and _vivo(self):
            self._after_id = self.after(self._intervalo, self._tick)


def fade_in(ventana, duracion_ms: int = 0, pasos: int = 1):
    """Muestra la ventana al instante sin parpadeo alpha."""
    return


class BarraActividadTopbar(tk.Canvas):
    """Línea fluida de 2px bajo la barra superior que se desliza suavemente durante cargas."""

    def __init__(self, parent, alto: int = 2, **kw):
        super().__init__(
            parent,
            height=alto,
            bg=P["borde"],
            highlightthickness=0,
            bd=0,
            **kw,
        )
        self._h = alto
        self._activo = False
        self._fase = 0.0
        self._after_id: str | None = None
        self._bar_id = self.create_rectangle(0, 0, 0, alto, fill=P["acento"], outline="")
        self._glow_id = self.create_rectangle(0, 0, 0, alto, fill=P["primario"], outline="")
        self.bind("<Destroy>", lambda _e: self.detener(), add="+")

    def iniciar(self) -> None:
        if self._activo:
            return
        self._activo = True
        self._fase = 0.0
        self.configure(bg=P["borde"])
        self.itemconfigure(self._bar_id, fill=P["acento"])
        self.itemconfigure(self._glow_id, fill=P["primario"])
        self._tick()

    def detener(self) -> None:
        self._activo = False
        if self._after_id:
            try:
                self.after_cancel(self._after_id)
            except Exception:
                pass
            self._after_id = None
        if _vivo(self):
            try:
                self.coords(self._bar_id, 0, 0, 0, self._h)
                self.coords(self._glow_id, 0, 0, 0, self._h)
            except Exception:
                pass

    def _tick(self) -> None:
        if not self._activo or not _vivo(self):
            return
        w = max(120, self.winfo_width())
        self._fase = (self._fase + 0.045) % 1.0
        eased = 0.5 - 0.5 * math.cos(self._fase * math.pi * 2.0)
        seg_w = max(90.0, w * (0.22 + 0.14 * eased))
        x0 = -seg_w + (w + seg_w) * self._fase
        x1 = x0 + seg_w
        try:
            self.coords(self._bar_id, x0, 0, x1, self._h)
            self.coords(self._glow_id, x1 - min(42.0, seg_w * 0.25), 0, x1, self._h)
        except Exception:
            return
        self._after_id = self.after(18, self._tick)


class SkeletonVista(tk.Canvas):
    """
    Pantalla de carga tipo Skeleton con barrido luminoso (shimmer) en un único tk.Canvas.
    Se crea en <2 ms para que cada clic responda al instante mientras se construye la vista real.
    """

    def __init__(self, parent, titulo: str = "Cargando módulo…", subtitulo: str = "Preparando telemetría e interfaz", **kw):
        super().__init__(
            parent,
            bg=P["bg"],
            highlightthickness=0,
            bd=0,
            **kw,
        )
        self._titulo = titulo
        self._subtitulo = subtitulo
        self._activo = False
        self._fase = 0.0
        self._after_id: str | None = None
        self._blocks: list[tuple[int, float, float]] = []  # (item_id, x_norm, base_factor)
        self._wave_id: int | None = None
        self._lbl_title_id: int | None = None
        self._lbl_sub_id: int | None = None
        self._built_size: tuple[int, int] = (0, 0)
        self.bind("<Configure>", self._al_redimensionar, add="+")
        self.bind("<Destroy>", lambda _e: self.detener(), add="+")

    def configurar_texto(self, titulo: str, subtitulo: str = "Preparando telemetría e interfaz") -> None:
        self._titulo = titulo
        self._subtitulo = subtitulo
        if self._lbl_title_id is not None and _vivo(self):
            try:
                self.itemconfigure(self._lbl_title_id, text=titulo)
                self.itemconfigure(self._lbl_sub_id, text=subtitulo)
            except Exception:
                pass

    def _al_redimensionar(self, event=None) -> None:
        w = int(getattr(event, "width", 0) or self.winfo_width() or 920)
        h = int(getattr(event, "height", 0) or self.winfo_height() or 600)
        if w < 120 or h < 120:
            return
        if abs(w - self._built_size[0]) < 14 and abs(h - self._built_size[1]) < 14:
            return
        self._built_size = (w, h)
        self._construir_esquema(w, h)

    def _rect_redondeado(self, x0: float, y0: float, x1: float, y1: float, r: float, **kw) -> int:
        r = max(2.0, min(r, (x1 - x0) / 2.0, (y1 - y0) / 2.0))
        pts = [
            x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r,
            x1, y1 - r, x1, y1, x1 - r, y1, x0 + r, y1,
            x0, y1, x0, y1 - r, x0, y0 + r, x0, y0,
        ]
        return self.create_polygon(pts, smooth=True, **kw)

    def _construir_esquema(self, w: int, h: int) -> None:
        self.delete("all")
        self._blocks.clear()
        self.configure(bg=P["bg"])
        card_bg = P["card"]
        borde = P["borde"]
        shim_base = P["card_alt"]

        pad = 6
        # Encabezado de carga sutil + barra de progreso fluida
        self._rect_redondeado(pad, 4, w - pad, 62, 8, fill=card_bg, outline=borde, width=1)
        self._lbl_title_id = self.create_text(
            pad + 16, 21, text=self._titulo, anchor="w",
            fill=P["texto"], font=font("h3")
        )
        self._lbl_sub_id = self.create_text(
            pad + 16, 41, text=self._subtitulo, anchor="w",
            fill=P["texto_dim"], font=font("caption")
        )
        # Pista del barrido de carga con margen inferior limpio
        self.create_rectangle(pad + 16, 56, w - pad - 16, 58, fill=P["surface"], outline="")
        self._wave_id = self.create_rectangle(pad + 16, 56, pad + 120, 58, fill=P["acento"], outline="")

        # Fila de 4 KPIs skeleton
        y_kpi = 74
        h_kpi = 82
        gap = 10
        col_w = (w - 2 * pad - 3 * gap) / 4.0
        for i in range(4):
            x0 = pad + i * (col_w + gap)
            x1 = x0 + col_w
            self._rect_redondeado(x0, y_kpi, x1, y_kpi + h_kpi, 8, fill=card_bg, outline=borde, width=1)
            b1 = self._rect_redondeado(x0 + 14, y_kpi + 14, x0 + col_w * 0.48, y_kpi + 24, 4, fill=shim_base, outline="")
            b2 = self._rect_redondeado(x0 + 14, y_kpi + 34, x0 + col_w * 0.72, y_kpi + 54, 5, fill=shim_base, outline="")
            b3 = self._rect_redondeado(x0 + 14, y_kpi + 62, x0 + col_w * 0.60, y_kpi + 70, 4, fill=shim_base, outline="")
            xn = (x0 + col_w * 0.5) / max(1.0, float(w))
            self._blocks.extend([(b1, xn, 0.20), (b2, xn, 0.34), (b3, xn, 0.16)])

        # Dos paneles principales skeleton
        y_body = y_kpi + h_kpi + 12
        h_body = max(200, h - y_body - 8)
        split_x = pad + (w - 2 * pad - gap) * 0.56
        # Panel izquierdo
        self._rect_redondeado(pad, y_body, split_x, y_body + h_body, 8, fill=card_bg, outline=borde, width=1)
        # Panel derecho
        self._rect_redondeado(split_x + gap, y_body, w - pad, y_body + h_body, 8, fill=card_bg, outline=borde, width=1)

        # Filas skeleton en ambos paneles
        n_rows = min(7, max(3, int((h_body - 30) // 42)))
        for r_i in range(n_rows):
            ry = y_body + 20 + r_i * 42
            if ry + 26 > y_body + h_body - 12:
                break
            frac_l = 0.84 if r_i % 2 == 0 else 0.68
            bl = self._rect_redondeado(
                pad + 16, ry, pad + 16 + (split_x - pad - 32) * frac_l, ry + 22, 5, fill=shim_base, outline=""
            )
            frac_r = 0.78 if r_i % 2 == 1 else 0.62
            rx0 = split_x + gap + 16
            br = self._rect_redondeado(
                rx0, ry, rx0 + (w - pad - rx0 - 16) * frac_r, ry + 22, 5, fill=shim_base, outline=""
            )
            self._blocks.append((bl, 0.25 + r_i * 0.04, 0.26))
            self._blocks.append((br, 0.72 + r_i * 0.04, 0.26))

    def iniciar(self) -> None:
        if self._activo:
            return
        self._activo = True
        self._fase = 0.0
        if self._built_size == (0, 0):
            self._construir_esquema(max(720, self.winfo_width() or 920), max(480, self.winfo_height() or 600))
        self._tick()

    def detener(self) -> None:
        self._activo = False
        if self._after_id:
            try:
                self.after_cancel(self._after_id)
            except Exception:
                pass
            self._after_id = None

    def _tick(self) -> None:
        if not self._activo or not _vivo(self):
            return
        self._fase = (self._fase + 0.055) % 1.0
        base = P["card_alt"]
        hi = _lerp_hex(P["card_alt"], P["acento"], 0.24)
        for item_id, x_norm, _bf in self._blocks:
            dist = abs(((self._fase * 1.35) - 0.15) - x_norm)
            intens = max(0.0, 1.0 - dist * 2.8)
            col = _lerp_hex(base, hi, intens * intens) if intens > 0.02 else base
            try:
                self.itemconfigure(item_id, fill=col)
            except Exception:
                return
        if self._wave_id is not None:
            w = max(200, self._built_size[0] or self.winfo_width() or 800)
            p_l = 22.0
            p_r = float(w - 22)
            span = max(80.0, p_r - p_l)
            seg = span * 0.28
            wx0 = p_l + (span - seg) * (0.5 - 0.5 * math.cos(self._fase * math.pi * 2.0))
            try:
                self.coords(self._wave_id, wx0, 56, wx0 + seg, 58)
            except Exception:
                return
        self._after_id = self.after(24, self._tick)


class AnimacionCargaFluida(tk.Canvas):
    """Animación orbital + pulso de telemetría a ~50 FPS para pantallas de Splash y Sesión."""

    def __init__(self, parent, ancho: int = 84, alto: int = 84, bg_color: str | None = None, **kw):
        super().__init__(
            parent,
            width=ancho,
            height=alto,
            bg=bg_color or P["card"],
            highlightthickness=0,
            bd=0,
            **kw,
        )
        self._cw = ancho
        self._ch = alto
        self._activo = False
        self._ang = 0.0
        self._after_id: str | None = None

        cx, cy = ancho / 2.0, alto / 2.0
        r_out = min(ancho, alto) * 0.40
        r_in = min(ancho, alto) * 0.25
        # Anillo base tenue
        self.create_oval(
            cx - r_out, cy - r_out, cx + r_out, cy + r_out,
            outline=P["borde"], width=2
        )
        self._arc_out = self.create_arc(
            cx - r_out, cy - r_out, cx + r_out, cy + r_out,
            start=0, extent=110, style=tk.ARC, outline=P["acento"], width=3
        )
        self._arc_in = self.create_arc(
            cx - r_in, cy - r_in, cx + r_in, cy + r_in,
            start=180, extent=95, style=tk.ARC, outline=P["primario"], width=2
        )
        self._core = self.create_oval(
            cx - 6, cy - 6, cx + 6, cy + 6, fill=P["acento"], outline=""
        )
        self.bind("<Destroy>", lambda _e: self.detener(), add="+")

    def iniciar(self) -> None:
        if self._activo:
            return
        self._activo = True
        self._tick()

    def detener(self) -> None:
        self._activo = False
        if self._after_id:
            try:
                self.after_cancel(self._after_id)
            except Exception:
                pass
            self._after_id = None

    def _tick(self) -> None:
        if not self._activo or not _vivo(self):
            return
        self._ang = (self._ang + 11.0) % 360.0
        pulse = 0.5 + 0.5 * math.sin(math.radians(self._ang * 2.0))
        cx, cy = self._cw / 2.0, self._ch / 2.0
        r_c = 4.5 + 2.5 * pulse
        try:
            self.itemconfigure(self._arc_out, start=-self._ang, extent=85 + 45 * pulse)
            self.itemconfigure(self._arc_in, start=(self._ang * 1.45) % 360.0, extent=75 + 35 * (1.0 - pulse))
            self.coords(self._core, cx - r_c, cy - r_c, cx + r_c, cy + r_c)
            self.itemconfigure(self._core, fill=_lerp_hex(P["acento"], P["primario"], pulse))
        except Exception:
            return
        self._after_id = self.after(20, self._tick)


def animar_slide_entrada(widget, pasos: int = 5, intervalo_ms: int = 16, offset_px: int = 12) -> None:
    """
    Desliza suavemente una vista hacia arriba (ease-out quart, ~80 ms) usando place().
    Si otra transición inicia antes de terminar, cancela la anterior sin bloquear clics.
    """
    if not _vivo(widget):
        return
    prev = getattr(widget, "_slide_after_id", None)
    if prev:
        try:
            widget.after_cancel(prev)
        except Exception:
            pass
        widget._slide_after_id = None

    if pasos <= 1 or offset_px <= 0:
        try:
            widget.place(relx=0.0, rely=0.0, relwidth=1.0, relheight=1.0, y=0)
        except Exception:
            pass
        return

    def _step(i: int):
        if not _vivo(widget):
            return
        t = _ease_out_quart(i / float(pasos))
        y_off = int(round(offset_px * (1.0 - t)))
        try:
            widget.place(relx=0.0, rely=0.0, relwidth=1.0, relheight=1.0, y=y_off)
        except Exception:
            return
        if i < pasos:
            widget._slide_after_id = widget.after(intervalo_ms, lambda: _step(i + 1))
        else:
            widget._slide_after_id = None

    _step(1)


def estilizar_toplevel(ventana, master, titulo: str, ancho: int, alto: int, modal: bool = True):
    """Fondo nativo del SO activo, DWM en Windows 11, centrado y apertura modal inmediata."""
    ventana.title(titulo)
    ventana.configure(fg_color=P["bg"])
    ventana.resizable(False, False)
    try:
        master.update_idletasks()
        x = master.winfo_rootx() + (master.winfo_width() - ancho) // 2
        y = master.winfo_rooty() + (master.winfo_height() - alto) // 2
        ventana.geometry(f"{ancho}x{alto}+{max(0, x)}+{max(0, y)}")
    except Exception:
        ventana.geometry(f"{ancho}x{alto}")
    try:
        ventana.transient(master)
    except Exception:
        pass
    aplicar_chrome_nativo_ventana(ventana, _PERFIL_SO_ACTIVO)
    if modal:
        def _grab():
            if _vivo(ventana):
                try:
                    ventana.grab_set()
                    ventana.focus_force()
                except Exception:
                    pass
        ventana.after(0, _grab)


def toast(master, mensaje: str, tipo: str = "ok", duracion_ms: int = 3800):
    """Notificación flotante inferior con icono vectorial HiDPI."""
    from core.ui_icons import icono_ui

    bg, fg = _BADGES.get(tipo, _BADGES["info"])
    mapa_ic = {"ok": "check", "warn": "warn", "err": "error", "info": "info"}
    ic = icono_ui(mapa_ic.get(tipo, "info"), color=fg, size=15)
    radio = int(THEME_SPEC.get("radius_card", 8))
    marco = ctk.CTkFrame(
        master, fg_color=bg, corner_radius=radio, border_width=1, border_color=fg
    )
    lbl = ctk.CTkLabel(
        marco,
        text=f"  {mensaje}",
        image=ic,
        compound="left",
        font=font("small"),
        text_color=fg,
        wraplength=520,
        justify="left",
    )
    lbl._toast_icon_ref = ic
    lbl.pack(padx=14, pady=8)
    marco.place(relx=0.5, rely=0.96, anchor="s")
    marco.lift()
    marco.after(duracion_ms, lambda: marco.destroy() if _vivo(marco) else None)
    return marco
