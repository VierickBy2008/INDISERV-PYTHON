"""
ui/webview_app.py — Lanzador Nativo WebView2 (Opción A: Python Cython + React/Tailwind/Motion)
==============================================================================================
Abre IndiServ Analytica dentro de Edge WebView2 (Windows), WKWebView (macOS) o WebKitGTK (Linux)
sirviendo el bundle compilado `web_ui/dist/index.html` desde un servidor local aislado (127.0.0.1).
En Windows 11/10 instala un hook DWM/Win32 sin bordes que habilita Aero Snap nativo (arrastrar al
borde superior maximiza automáticamente, mitades izquierda/derecha, doble clic y redimensionado).
"""

from __future__ import annotations

import ctypes
import sys

try:
    from ctypes import wintypes  # Solo existe de forma fiable en Windows
except Exception:  # macOS / Linux: tipos mínimos equivalentes (no se usan fuera de win32)
    class _WinTypesFallback:
        DWORD = ctypes.c_uint32
        UINT = ctypes.c_uint
        BOOL = ctypes.c_long

        class RECT(ctypes.Structure):
            _fields_ = [
                ("left", ctypes.c_long),
                ("top", ctypes.c_long),
                ("right", ctypes.c_long),
                ("bottom", ctypes.c_long),
            ]

    wintypes = _WinTypesFallback  # type: ignore[assignment]
from pathlib import Path
from typing import Any

from ui.webview_bridge import IndiServBridge

# ── Constantes Win32 para ventana borderless con Aero Snap nativo ────────────
_GWL_STYLE = -16
_GWLP_WNDPROC = -4
_WS_CAPTION = 0x00C00000
_WS_THICKFRAME = 0x00040000
_WS_MINIMIZEBOX = 0x00020000
_WS_MAXIMIZEBOX = 0x00010000
_WS_SYSMENU = 0x00080000

_WM_NCCALCSIZE = 0x0083
_WM_GETMINMAXINFO = 0x0024
_WM_NCLBUTTONDOWN = 0x00A1
_WM_APP_START_HIT = 0x8000 + 101  # Mensaje interno thread-safe para iniciar drag/resize en UI thread

_SWP_NOSIZE = 0x0001
_SWP_NOMOVE = 0x0002
_SWP_NOZORDER = 0x0004
_SWP_FRAMECHANGED = 0x0020

_SM_CXSIZEFRAME = 32
_SM_CYSIZEFRAME = 33
_SM_CXPADDEDBORDER = 92

_DWMWA_WINDOW_CORNER_PREFERENCE = 33
_DWMWCP_ROUND = 2


class _MARGINS(ctypes.Structure):
    _fields_ = [
        ("cxLeftWidth", ctypes.c_int),
        ("cxRightWidth", ctypes.c_int),
        ("cyTopHeight", ctypes.c_int),
        ("cyBottomHeight", ctypes.c_int),
    ]


class _NCCALCSIZE_PARAMS(ctypes.Structure):
    _fields_ = [
        ("rgrc", wintypes.RECT * 3),
        ("lppos", ctypes.c_void_p),
    ]


class _POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


class _MINMAXINFO(ctypes.Structure):
    _fields_ = [
        ("ptReserved", _POINT),
        ("ptMaxSize", _POINT),
        ("ptMaxPosition", _POINT),
        ("ptMinTrackSize", _POINT),
        ("ptMaxTrackSize", _POINT),
    ]


class _MONITORINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("rcMonitor", wintypes.RECT),
        ("rcWork", wintypes.RECT),
        ("dwFlags", wintypes.DWORD),
    ]


def instalar_win32_aero_snap(window: Any, bridge: IndiServBridge) -> int:
    """
    Habilita Aero Snap nativo de Windows 11/10 (arrastrar al borde superior para maximizar,
    mitades laterales, redimensionamiento por bordes y esquinas redondeadas DWM) sobre la
    ventana frameless de pywebview sin mostrar la barra blanca clásica de Windows.
    """
    if sys.platform != "win32":
        return 0
    try:
        native = getattr(window, "native", None)
        hwnd = 0
        if native is not None and hasattr(native, "Handle"):
            hwnd = int(native.Handle.ToInt64())
        if not hwnd:
            return 0

        user32 = ctypes.windll.user32
        dwmapi = ctypes.windll.dwmapi

        is_64 = ctypes.sizeof(ctypes.c_void_p) == 8
        LONG_PTR = ctypes.c_ssize_t
        WNDPROC_TYPE = ctypes.WINFUNCTYPE(LONG_PTR, ctypes.c_void_p, wintypes.UINT, ctypes.c_size_t, LONG_PTR)

        get_wl = user32.GetWindowLongPtrW if is_64 else user32.GetWindowLongW
        set_wl = user32.SetWindowLongPtrW if is_64 else user32.SetWindowLongW
        get_wl.argtypes = [ctypes.c_void_p, ctypes.c_int]
        get_wl.restype = LONG_PTR
        set_wl.argtypes = [ctypes.c_void_p, ctypes.c_int, LONG_PTR]
        set_wl.restype = LONG_PTR

        call_wndproc = user32.CallWindowProcW
        call_wndproc.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wintypes.UINT, ctypes.c_size_t, LONG_PTR]
        call_wndproc.restype = LONG_PTR

        user32.IsZoomed.argtypes = [ctypes.c_void_p]
        user32.IsZoomed.restype = wintypes.BOOL
        user32.SendMessageW.argtypes = [ctypes.c_void_p, wintypes.UINT, ctypes.c_size_t, LONG_PTR]
        user32.SendMessageW.restype = LONG_PTR
        user32.GetCursorPos.argtypes = [ctypes.POINTER(_POINT)]
        user32.GetCursorPos.restype = wintypes.BOOL
        user32.MonitorFromWindow.argtypes = [ctypes.c_void_p, wintypes.DWORD]
        user32.MonitorFromWindow.restype = ctypes.c_void_p
        user32.GetMonitorInfoW.argtypes = [ctypes.c_void_p, ctypes.POINTER(_MONITORINFO)]
        user32.GetMonitorInfoW.restype = wintypes.BOOL

        orig_proc_holder = [0]

        def _wndproc(h, msg, wparam, lparam):
            try:
                if msg == _WM_NCCALCSIZE and wparam:
                    # Al estar maximizada, ajustar el rectángulo cliente al área de trabajo real
                    # para que los 8px de borde invisible de Windows no recorten la barra superior.
                    if user32.IsZoomed(h):
                        params = ctypes.cast(lparam, ctypes.POINTER(_NCCALCSIZE_PARAMS)).contents
                        fx = user32.GetSystemMetrics(_SM_CXSIZEFRAME) + user32.GetSystemMetrics(_SM_CXPADDEDBORDER)
                        fy = user32.GetSystemMetrics(_SM_CYSIZEFRAME) + user32.GetSystemMetrics(_SM_CXPADDEDBORDER)
                        params.rgrc[0].left += fx
                        params.rgrc[0].top += fy
                        params.rgrc[0].right -= fx
                        params.rgrc[0].bottom -= fy
                    return 0

                if msg == _WM_GETMINMAXINFO and lparam:
                    # Respetar barra de tareas al maximizar y mantener tamaño mínimo limpio
                    hmon = user32.MonitorFromWindow(h, 2)  # MONITOR_DEFAULTTONEAREST
                    if hmon:
                        mi = _MONITORINFO()
                        mi.cbSize = ctypes.sizeof(_MONITORINFO)
                        if user32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
                            mmi = ctypes.cast(lparam, ctypes.POINTER(_MINMAXINFO)).contents
                            work = mi.rcWork
                            mon = mi.rcMonitor
                            mmi.ptMaxPosition.x = work.left - mon.left
                            mmi.ptMaxPosition.y = work.top - mon.top
                            mmi.ptMaxSize.x = work.right - work.left
                            mmi.ptMaxSize.y = work.bottom - work.top
                            return 0

                if msg == _WM_APP_START_HIT:
                    # Ejecutado directamente en el hilo de UI de WinForms: captura nativa para Aero Snap / Resize
                    ht_code = int(wparam)
                    pt = _POINT()
                    user32.GetCursorPos(ctypes.byref(pt))
                    lp_pos = ((pt.y & 0xFFFF) << 16) | (pt.x & 0xFFFF)
                    user32.ReleaseCapture()
                    user32.SendMessageW(h, _WM_NCLBUTTONDOWN, ht_code, lp_pos)
                    return 0
            except Exception:
                pass
            return call_wndproc(orig_proc_holder[0], h, msg, wparam, lparam)

        cb = WNDPROC_TYPE(_wndproc)
        # Mantener referencia viva en el bridge para evitar GC
        bridge._win32_wndproc_ref = cb
        bridge._win32_hwnd = hwnd

        orig_proc = set_wl(hwnd, _GWLP_WNDPROC, ctypes.cast(cb, ctypes.c_void_p).value)
        orig_proc_holder[0] = orig_proc

        # Agregar estilos necesarios para Aero Snap (maximizar al borde superior y snap lateral)
        style = get_wl(hwnd, _GWL_STYLE)
        new_style = style | _WS_THICKFRAME | _WS_MAXIMIZEBOX | _WS_MINIMIZEBOX | _WS_CAPTION | _WS_SYSMENU
        set_wl(hwnd, _GWL_STYLE, new_style)

        # Sombra y esquinas redondeadas nativas Windows 11
        try:
            pref = ctypes.c_int(_DWMWCP_ROUND)
            dwmapi.DwmSetWindowAttribute(
                ctypes.c_void_p(hwnd),
                wintypes.DWORD(_DWMWA_WINDOW_CORNER_PREFERENCE),
                ctypes.byref(pref),
                ctypes.sizeof(pref),
            )
            margins = _MARGINS(0, 0, 1, 0)
            dwmapi.DwmExtendFrameIntoClientArea(ctypes.c_void_p(hwnd), ctypes.byref(margins))
        except Exception:
            pass

        user32.SetWindowPos(
            ctypes.c_void_p(hwnd), None, 0, 0, 0, 0,
            _SWP_NOMOVE | _SWP_NOSIZE | _SWP_NOZORDER | _SWP_FRAMECHANGED,
        )
        return hwnd
    except Exception as exc:
        print(f"[WebView2] Aviso al habilitar Aero Snap Win32: {exc}")
        return 0


def resolver_ruta_web_dist() -> Path:
    """Resuelve la carpeta estática web_ui/dist tanto en desarrollo como empaquetado (PyInstaller _MEIPASS)."""
    bases: list[Path] = []
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        bases.append(Path(sys._MEIPASS))
    bases.append(Path(__file__).resolve().parent.parent)
    bases.append(Path.cwd())
    for base in bases:
        cand = base / "web_ui" / "dist"
        if (cand / "index.html").is_file():
            return cand
    return Path(__file__).resolve().parent.parent / "web_ui" / "dist"


def run_webview_app(debug: bool = False) -> bool:
    """
    Arranca la ventana nativa WebView2 acelerada por GPU.
    Retorna True si se ejecutó con éxito, False si se debe usar el fallback CustomTkinter.
    """
    dist_dir = resolver_ruta_web_dist()
    index_file = dist_dir / "index.html"
    if not index_file.is_file():
        print(f"[WebView2] No se encontró {index_file}; usando modo CustomTkinter.")
        return False

    try:
        import webview
    except Exception as exc:
        print(f"[WebView2] pywebview no disponible ({exc}); usando modo CustomTkinter.")
        return False

    bridge = IndiServBridge()
    if sys.platform == "win32":
        gui_backend = "edgechromium"
    elif sys.platform == "darwin":
        gui_backend = "cocoa"
    else:
        try:
            import qtpy  # noqa: F401
            gui_backend = "qt"
        except Exception:
            gui_backend = None
    window = webview.create_window(
        title="IndiServ Analytica — Hardware Workbench",
        url=str(index_file),
        js_api=bridge,
        width=1360,
        height=840,
        min_size=(1040, 680),
        resizable=True,
        frameless=True,
        easy_drag=False,
        background_color="#0d1117",
    )
    bridge.attach_window(window)

    def _on_shown():
        instalar_win32_aero_snap(window, bridge)

    try:
        window.events.shown += _on_shown
    except Exception:
        pass

    icon_path = None
    for cand in (
        dist_dir.parent.parent / "assets" / "indiserv.ico",
        Path(getattr(sys, "_MEIPASS", "")) / "assets" / "indiserv.ico",
    ):
        if cand.is_file():
            icon_path = str(cand)
            break

    start_kwargs: dict = {
        "http_server": True,
        "debug": bool(debug),
    }
    if gui_backend:
        start_kwargs["gui"] = gui_backend
    if icon_path and sys.platform != "darwin":
        start_kwargs["icon"] = icon_path

    webview.start(**start_kwargs)
    return True
