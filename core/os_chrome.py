"""
core/os_chrome.py — Identidad Nativa Multi-SO (Windows 11, macOS, Linux) y Adaptador DWM
========================================================================================
Define las tres direcciones visuales nativas de IndiServ Analytica:
  - windows : Fluent Hardware Workbench (Mica grafito, Azul Hielo #38BDF8, Segoe UI + Cascadia Mono)
  - macos   : Instruments & Studio Precision (Grafito #141518, Acero #64D2FF / Verde #30D158, SF Pro + SF Mono)
  - linux   : GTK4 Libadwaita + Neoterminal (Carbón #101215, HeaderBar #202227, Teal #14B8A6, keycaps [1]-[7])

Además integra DWM (Desktop Window Manager) en Windows 11 vía ctypes para fusionar la barra
de título nativa con la paleta activa, con degradación silenciosa en Windows 10, macOS y Linux.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

PERFILES_VALIDOS = ("windows", "macos", "linux")
PREFERENCIAS_VALIDAS = ("auto", "windows", "macos", "linux")

# Catálogo oficial de paquetes de estilo SO en Tienda (S/ 10.00 = 1000 céntimos PEN).
# El estilo nativo del sistema operativo actual siempre está incluido gratis;
# usar la apariencia de otro sistema operativo requiere titularidad validada en servidor.
OS_THEME_ITEM_IDS: dict[str, str] = {
    "windows": "os_theme_windows",
    "macos":   "os_theme_macos",
    "linux":   "os_theme_linux",
}
OS_THEME_BY_ITEM_ID: dict[str, str] = {v: k for k, v in OS_THEME_ITEM_IDS.items()}
OS_THEME_PRICE_CENTS: int = 1000
OS_THEME_PRICE_LABEL: str = "S/ 10.00"

_PREFS_PATH_DEFAULT = Path.home() / ".indiserv_ui_prefs.json"

OS_THEMES: dict[str, dict[str, Any]] = {
    "windows": {
        "id": "windows",
        "palette": {
            "bg":           "#161920",
            "rail":         "#12151B",
            "header":       "#161920",
            "surface":      "#1C2029",
            "card":         "#181C23",
            "card_alt":     "#1F242E",
            "borde":        "#2C323E",
            "borde_fuerte": "#3B4354",
            "texto":        "#F3F6FC",
            "texto_sec":    "#9BA5B8",
            "texto_dim":    "#687387",
            "primario":     "#10B981",
            "primario_h":   "#1DD197",
            "primario_p":   "#059669",
            "acento":       "#38BDF8",
            "acento_h":     "#7DD3FC",
            "acento_bg":    "#0C2738",
            "cian":         "#38BDF8",
            "azul":         "#2563EB",
            "azul_h":       "#3B82F6",
            "violeta":      "#818CF8",
            "violeta_h":    "#A5B4FC",
            "ambar":        "#F59E0B",
            "ambar_h":      "#FBBF24",
            "rojo":         "#EF4444",
            "rojo_h":       "#F87171",
            "neutro":       "#222834",
            "neutro_h":     "#2C3444",
            "ok_bg":        "#072B21",
            "warn_bg":      "#332007",
            "err_bg":       "#361215",
            "info_bg":      "#0C2738",
        },
        "spec": {
            "os_id":               "windows",
            "display_name":        "Windows 11 · Fluent",
            "short_name":          "Win11",
            "subtitle":            "Fluent Hardware Workbench",
            "radius_panel":        10,
            "radius_card":         8,
            "radius_btn":          6,
            "radius_input":        6,
            "radius_badge":        6,
            "rail_width":          234,
            "rail_indicator":      "bar_left",
            "header_style":        "fluent",
            "show_keycaps":        False,
            "show_traffic_lights": False,
            "show_segmented_bar":  False,
            "shortcut_label":      "Ctrl+K",
            "icon_style":          "windows",
            "dwm_mica":            True,
        },
        "fonts": {
            "sans_candidates":      ("Segoe UI Variable Text", "Segoe UI", "DejaVu Sans"),
            "sans_bold_candidates": ("Segoe UI Variable Display", "Segoe UI Semibold", "Segoe UI", "DejaVu Sans"),
            "mono_candidates":      ("Cascadia Mono", "Consolas", "DejaVu Sans Mono"),
        },
    },
    "macos": {
        "id": "macos",
        "palette": {
            "bg":           "#141518",
            "rail":         "#18191F",
            "header":       "#1A1B21",
            "surface":      "#101114",
            "card":         "#1B1C22",
            "card_alt":     "#22242C",
            "borde":        "#2A2C34",
            "borde_fuerte": "#3D404B",
            "texto":        "#F5F5F7",
            "texto_sec":    "#A1A1AA",
            "texto_dim":    "#6E6E78",
            "primario":     "#30D158",
            "primario_h":   "#43DE6B",
            "primario_p":   "#24B348",
            "acento":       "#64D2FF",
            "acento_h":     "#8CE0FF",
            "acento_bg":    "#102836",
            "cian":         "#64D2FF",
            "azul":         "#0A84FF",
            "azul_h":       "#409CFF",
            "violeta":      "#BF5AF2",
            "violeta_h":    "#DA8FFF",
            "ambar":        "#FFD60A",
            "ambar_h":      "#FFE249",
            "rojo":         "#FF453A",
            "rojo_h":       "#FF6961",
            "neutro":       "#262830",
            "neutro_h":     "#323540",
            "ok_bg":        "#0C2B17",
            "warn_bg":      "#332906",
            "err_bg":       "#381312",
            "info_bg":      "#102836",
        },
        "spec": {
            "os_id":               "macos",
            "display_name":        "macOS · Instruments",
            "short_name":          "macOS",
            "subtitle":            "Instruments & Studio Precision",
            "radius_panel":        12,
            "radius_card":         10,
            "radius_btn":          8,
            "radius_input":        8,
            "radius_badge":        9,
            "rail_width":          228,
            "rail_indicator":      "pill",
            "header_style":        "macos_toolbar",
            "show_keycaps":        False,
            "show_traffic_lights": True,
            "show_segmented_bar":  True,
            "shortcut_label":      "⌘K",
            "icon_style":          "macos",
            "dwm_mica":            False,
        },
        "fonts": {
            "sans_candidates":      ("SF Pro Text", "Helvetica Neue", "Segoe UI", "DejaVu Sans"),
            "sans_bold_candidates": ("SF Pro Display", "Helvetica Neue", "Segoe UI Semibold", "DejaVu Sans"),
            "mono_candidates":      ("SF Mono", "Menlo", "Cascadia Mono", "Consolas", "DejaVu Sans Mono"),
        },
    },
    "linux": {
        "id": "linux",
        "palette": {
            "bg":           "#101215",
            "rail":         "#15171B",
            "header":       "#202227",
            "surface":      "#0C0E11",
            "card":         "#16181D",
            "card_alt":     "#1C1F26",
            "borde":        "#282C34",
            "borde_fuerte": "#3B414D",
            "texto":        "#EEF2F6",
            "texto_sec":    "#9CA3AF",
            "texto_dim":    "#6B7280",
            "primario":     "#14B8A6",
            "primario_h":   "#2DD4BF",
            "primario_p":   "#0D9488",
            "acento":       "#14B8A6",
            "acento_h":     "#2DD4BF",
            "acento_bg":    "#0B2A28",
            "cian":         "#14B8A6",
            "azul":         "#38BDF8",
            "azul_h":       "#7DD3FC",
            "violeta":      "#A78BFA",
            "violeta_h":    "#C4B5FD",
            "ambar":        "#F59E0B",
            "ambar_h":      "#FBBF24",
            "rojo":         "#F43F5E",
            "rojo_h":       "#FB7185",
            "neutro":       "#22252D",
            "neutro_h":     "#2D313B",
            "ok_bg":        "#082A27",
            "warn_bg":      "#322007",
            "err_bg":       "#36101B",
            "info_bg":      "#0C2634",
        },
        "spec": {
            "os_id":               "linux",
            "display_name":        "Linux · Libadwaita",
            "short_name":          "Linux",
            "subtitle":            "GTK4 Libadwaita + Neoterminal",
            "radius_panel":        8,
            "radius_card":         6,
            "radius_btn":          5,
            "radius_input":        5,
            "radius_badge":        4,
            "rail_width":          240,
            "rail_indicator":      "terminal_box",
            "header_style":        "adwaita",
            "show_keycaps":        True,
            "show_traffic_lights": False,
            "show_segmented_bar":  False,
            "shortcut_label":      "Ctrl+K",
            "icon_style":          "linux",
            "dwm_mica":            False,
        },
        "fonts": {
            "sans_candidates":      ("Inter", "Adwaita Sans", "Cantarell", "DejaVu Sans", "Segoe UI"),
            "sans_bold_candidates": ("Inter", "Adwaita Sans", "Cantarell", "DejaVu Sans", "Segoe UI Semibold"),
            "mono_candidates":      ("JetBrains Mono", "Cascadia Mono", "DejaVu Sans Mono", "Consolas"),
        },
    },
}


def detectar_so_nativo(platform: str | None = None) -> str:
    """Mapea sys.platform a uno de los 3 perfiles soportados: windows, macos o linux."""
    plat = (platform if platform is not None else sys.platform).lower()
    if plat.startswith("win"):
        return "windows"
    if plat == "darwin":
        return "macos"
    return "linux"


def normalizar_perfil_so(valor: str | None, platform: str | None = None) -> str:
    """Resuelve alias o 'auto' al perfil concreto ('windows' | 'macos' | 'linux')."""
    v = (valor or "").strip().lower()
    if v in ("win", "win32", "win11", "windows", "fluent", "os_theme_windows"):
        return "windows"
    if v in ("mac", "macos", "osx", "darwin", "instruments", "os_theme_macos"):
        return "macos"
    if v in ("linux", "gtk", "gtk4", "libadwaita", "adwaita", "os_theme_linux"):
        return "linux"
    return detectar_so_nativo(platform)


def item_id_estilo_so(perfil: str) -> str:
    """Devuelve el item_id oficial en public.cosmetic_catalog para un estilo de SO."""
    p = normalizar_perfil_so(perfil)
    return OS_THEME_ITEM_IDS.get(p, "os_theme_windows")


def estilo_so_desbloqueado(
    perfil: str,
    owned_items: set[str] | list[str] | tuple[str, ...] | None = None,
    platform: str | None = None,
) -> bool:
    """
    El estilo nativo del sistema operativo actual está incluido gratis siempre.
    Un estilo de otro sistema operativo requiere tener su paquete (S/ 10.00)
    confirmado en owned_items por el servidor.
    """
    objetivo = normalizar_perfil_so(perfil, platform=platform)
    nativo = detectar_so_nativo(platform)
    if objetivo == nativo:
        return True
    if not owned_items:
        return False
    owned_set = {str(x).strip().lower() for x in owned_items if x}
    return item_id_estilo_so(objetivo).lower() in owned_set


def cargar_preferencia_so(ruta: Path | None = None) -> str:
    """Lee la preferencia persistida ('auto' | 'windows' | 'macos' | 'linux')."""
    env_val = os.environ.get("INDISERV_OS_THEME", "").strip().lower()
    if env_val in PREFERENCIAS_VALIDAS or env_val in ("win", "win11", "mac", "darwin", "gtk"):
        return "auto" if env_val == "auto" else normalizar_perfil_so(env_val)
    destino = ruta or _PREFS_PATH_DEFAULT
    try:
        if destino.exists():
            data = json.loads(destino.read_text(encoding="utf-8"))
            pref = str(data.get("os_theme", "auto")).strip().lower()
            if pref == "auto":
                return "auto"
            if pref in PERFILES_VALIDOS:
                return pref
    except Exception:
        pass
    return "auto"


def guardar_preferencia_so(preferencia: str, ruta: Path | None = None) -> str:
    """Guarda la preferencia de estilo SO en disco sin alterar archivos del repositorio."""
    pref_norm = "auto" if (preferencia or "").strip().lower() == "auto" else normalizar_perfil_so(preferencia)
    destino = ruta or _PREFS_PATH_DEFAULT
    try:
        payload: dict[str, Any] = {}
        if destino.exists():
            try:
                payload = json.loads(destino.read_text(encoding="utf-8"))
                if not isinstance(payload, dict):
                    payload = {}
            except Exception:
                payload = {}
        payload["os_theme"] = pref_norm
        destino.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass
    return pref_norm


def resolver_fuente_familia(candidatas: tuple[str, ...], familias_instaladas: set[str] | None = None) -> str:
    """Devuelve la primera fuente disponible en el sistema o un fallback seguro por SO."""
    if familias_instaladas:
        mapa_lower = {f.lower(): f for f in familias_instaladas}
        for c in candidatas:
            match = mapa_lower.get(c.lower())
            if match:
                return match
    # Fallback seguro antes de que exista la ventana raíz Tk
    plat = detectar_so_nativo()
    if plat == "windows":
        for c in candidatas:
            if any(k in c for k in ("Segoe UI", "Cascadia", "Consolas")):
                return c
        return "Segoe UI"
    if plat == "macos":
        for c in candidatas:
            if any(k in c for k in ("SF ", "Menlo", "Helvetica")):
                return c
        return "Helvetica Neue"
    return candidatas[-1] if candidatas else "DejaVu Sans"


def hex_a_colorref(hex_col: str) -> int:
    """Convierte '#RRGGBB' a entero Windows COLORREF (0x00BBGGRR)."""
    h = (hex_col or "#161920").lstrip("#")
    if len(h) != 6:
        return 0x00201916
    try:
        r = int(h[0:2], 16)
        g = int(h[2:4], 16)
        b = int(h[4:6], 16)
        return (b << 16) | (g << 8) | r
    except ValueError:
        return 0x00201916


def aplicar_chrome_nativo_ventana(ventana: Any, perfil: str = "windows") -> bool:
    """
    Aplica atributos DWM en Windows 11 (modo oscuro, esquinas redondeadas,
    color exacto de barra de título/borde y Mica cuando corresponde).
    Degrada silenciosamente en Windows 10, macOS, Linux o sin HWND válido.
    """
    if sys.platform != "win32" or ventana is None:
        return False
    tema = OS_THEMES.get(normalizar_perfil_so(perfil), OS_THEMES["windows"])
    pal = tema["palette"]
    spec = tema["spec"]
    try:
        import ctypes

        ventana.update_idletasks()
        wid = int(ventana.winfo_id())
        if not wid:
            return False
        user32 = ctypes.windll.user32
        dwmapi = ctypes.windll.dwmapi
        hwnd = int(user32.GetParent(wid)) or wid

        def _set_dword(attr: int, val: int) -> None:
            c_val = ctypes.c_int(int(val))
            dwmapi.DwmSetWindowAttribute(
                ctypes.c_void_p(hwnd),
                ctypes.c_uint(attr),
                ctypes.byref(c_val),
                ctypes.sizeof(c_val),
            )

        # 20: DWMWA_USE_IMMERSIVE_DARK_MODE (19 en builds tempranas de Win10)
        _set_dword(20, 1)
        _set_dword(19, 1)
        # 33: DWMWA_WINDOW_CORNER_PREFERENCE -> 2 (DWMWCP_ROUND)
        _set_dword(33, 2)
        # 35: DWMWA_CAPTION_COLOR, 34: DWMWA_BORDER_COLOR, 36: DWMWA_TEXT_COLOR
        _set_dword(35, hex_a_colorref(pal["header"]))
        _set_dword(34, hex_a_colorref(pal["borde"]))
        _set_dword(36, hex_a_colorref(pal["texto"]))
        # 38: DWMWA_SYSTEMBACKDROP_TYPE -> 2 (Mica) en Win11 Fluent, 1 (None) en vistas macOS/Linux
        _set_dword(38, 2 if spec.get("dwm_mica") else 1)
        return True
    except Exception:
        return False
