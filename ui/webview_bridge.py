"""
ui/webview_bridge.py — Puente IPC Seguro Python (Cython) ↔ WebView2 (React + Motion)
====================================================================================
Expone una lista blanca estricta de métodos Python al frontend React/Tailwind/Motion
sin eval arbitrario ni ejecución libre de shell. Conserva 100 % de las capacidades de
core/ (telemetría WMI/psutil, sistema experto, mantenimiento, Micro-Stress C,
CloudGateway/Supabase, Gemelo Digital 3D y monetización de estilos SO S/ 10.00).
"""

from __future__ import annotations

import base64
import html as _html
import io
import json
import os
import platform
import re
import socket
import sys
import threading
import time
import webbrowser
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlparse

import psutil
from PIL import Image, ImageOps

from core.cloud_gateway import CloudGateway
from core.config import WEB_VIEWER_URL
from core.diagnostico import (
    BuscadorAsistido,
    CATALOGO_DICTAMENES,
    EvaluadorTelemetria,
    MatrizSintomas,
    MicroStressTest,
    MotorDiagnostico,
    RAMAS_ARBOL,
    acciones_para,
    generar_recomendaciones_upgrade,
    obtener_dictamen,
    rama_de_codigo,
)
from core.hardware import LectorHardware, _inferir_refrigeracion, calcular_health_score
from core.legal import POLITICA_PRIVACIDAD_TEXTO, VERSION_POLITICA
from core.mantenimiento import (
    abrir_administrador_discos_windows,
    activar_virtualizacion_windows,
    benchmark_disco_rapido,
    benchmark_internet_rapido,
    crear_particion_windows,
    detectar_entorno_bios,
    escanear_temporales_seguros,
    formatear_volumen_windows,
    limpiar_temporales_seguros,
    obtener_advertencias_bios,
    obtener_esquema_discos_particiones,
    reiniciar_a_bios_uefi,
)
from core.os_chrome import (
    OS_THEMES,
    OS_THEME_BY_ITEM_ID,
    OS_THEME_ITEM_IDS,
    OS_THEME_PRICE_CENTS,
    OS_THEME_PRICE_LABEL,
    cargar_preferencia_so,
    detectar_so_nativo,
    estilo_so_desbloqueado,
    guardar_preferencia_so,
    item_id_estilo_so,
    normalizar_perfil_so,
)
from core.security import (
    check_login_rate_limit,
    clear_session_token,
    generate_secure_ticket_id,
    get_device_fingerprint,
    is_honey_credential,
    load_session_token,
    record_failed_login,
    reset_login_rate_limit,
    save_session_token,
    trigger_honeytoken_alert,
)
from core.sistema_experto import (
    abrir_restaurar_sistema_windows,
    cambiar_estado_arranque,
    consultar_puntos_restauracion,
    crear_punto_restauracion,
    ejecutar_auditoria_integridad_elevada,
    ejecutar_autodiagnostico_express,
    fijar_linea_base_manual,
    habilitar_proteccion_sistema,
    leer_comparativa_antes_despues,
    listar_aplicaciones_arranque,
    verificar_integridad_windows,
)
from core.updater import (
    APP_VERSION,
    check_for_update,
    download_and_apply_update,
)

_ALLOWED_MP_HOSTS = (
    "mercadopago.com",
    "mercadopago.com.pe",
    "mercadolibre.com",
    "mercadolibre.com.pe",
)


def _es_url_mercadopago_segura(raw_url: str) -> bool:
    try:
        parsed = urlparse(str(raw_url or "").strip())
        if parsed.scheme != "https":
            return False
        host = (parsed.hostname or "").lower()
        return any(host == dom or host.endswith("." + dom) for dom in _ALLOWED_MP_HOSTS)
    except Exception:
        return False


def _comprimir_imagen_segura(ruta: str, size: tuple[int, int], max_bytes: int) -> str:
    """Recorta, elimina EXIF y comprime imagen a WebP/JPEG con protección anti-DecompressionBomb."""
    if not os.path.isfile(ruta) or os.path.getsize(ruta) > 15_000_000:
        raise ValueError("El archivo no existe o supera el límite seguro de 15 MB.")
    prev_max = Image.MAX_IMAGE_PIXELS
    Image.MAX_IMAGE_PIXELS = 40_000_000
    try:
        img = Image.open(ruta)
        img = ImageOps.exif_transpose(img).convert("RGB")
        img = ImageOps.fit(img, size, Image.Resampling.LANCZOS)
    finally:
        Image.MAX_IMAGE_PIXELS = prev_max

    for fmt, mime in (("WEBP", "image/webp"), ("JPEG", "image/jpeg")):
        for q in (82, 70, 56, 44):
            buf = io.BytesIO()
            try:
                if fmt == "WEBP":
                    img.save(buf, format=fmt, quality=q, method=4)
                else:
                    img.save(buf, format=fmt, quality=q, optimize=True)
            except Exception:
                break
            raw = buf.getvalue()
            if len(raw) <= max_bytes:
                return f"data:{mime};base64,{base64.b64encode(raw).decode('ascii')}"
    raise ValueError(f"La imagen no pudo comprimirse por debajo de {max_bytes // 1024} KB.")


def _safe_cpu_freq():
    """Devuelve psutil.cpu_freq() de forma segura (en VMs Apple Silicon/macOS puede lanzar FileNotFoundError)."""
    try:
        return psutil.cpu_freq()
    except Exception:
        return None


def _num(val: Any, default: float = 0.0) -> float:
    try:
        return float(str(val).replace("%", "").split()[0])
    except Exception:
        return default


def _escribir_archivo_privado(ruta: Path, contenido: str) -> None:
    """Crea la carpeta privada del usuario (0700 en POSIX) y escribe texto con permisos 0600."""
    carpeta = ruta.parent
    carpeta.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        try:
            os.chmod(carpeta, 0o700)
        except OSError:
            pass
        fd = os.open(str(ruta), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(contenido)
        try:
            os.chmod(str(ruta), 0o600)
        except OSError:
            pass
    else:
        ruta.write_text(contenido, encoding="utf-8")


def _json_safe(obj: Any) -> Any:
    """Convierte recursivamente estructuras Python a JSON puro seguro para WebView."""
    if obj is None or isinstance(obj, (str, int, float, bool)):
        return obj
    if isinstance(obj, dict):
        return {str(k): _json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple, set)):
        return [_json_safe(x) for x in obj]
    return str(obj)


class IndiServBridge:
    """API segura expuesta al frontend WebView2 vía window.pywebview.api.*."""

    def __init__(self) -> None:
        self._window: Any = None
        self._twin_window: Any = None
        self._win32_hwnd: int = 0
        self._win32_wndproc_ref: Any = None
        self._device_hash, self._device_label = get_device_fingerprint()
        self._session_token: str | None = None
        self._dni: str | None = None
        self._user_info: dict[str, Any] = {}
        self._native_os: str = detectar_so_nativo()
        # Arranque estrictamente en el SO nativo (nunca aplica tema pago sin validar owned_items)
        self._active_theme: str = self._native_os
        self._language: str = self._cargar_idioma_guardado()
        self._color_mode: str = self._cargar_color_mode_guardado()
        self._hw: dict[str, Any] = {}
        self._hw_deep_ready: bool = False
        self._hw_scanning: bool = False
        self._hw_deep_done_ev = threading.Event()
        self._ticket_id_actual: str | None = None
        self._dictamen_actual: dict[str, Any] | None = None
        self._uploaded_tickets: set[str] = set()
        self._ticket_share_tokens: dict[str, str] = {}
        self._last_stress_result: dict[str, Any] | None = None
        self._stress: MicroStressTest | None = None
        self._speedtest_cancel: threading.Event | None = None
        self._pending_update: dict[str, Any] | None = None
        self._updating: bool = False
        self._oauth_cancel: threading.Event | None = None
        self._is_maximized: bool = False
        self._is_fullscreen: bool = False
        self._pre_max_bounds: tuple[int, int, int, int] | None = None
        self._lock = threading.Lock()
        self._live_stop = threading.Event()
        self._live_snapshot: dict[str, Any] = self._leer_live_snapshot_inicial()
        threading.Thread(target=self._loop_live_metrics, daemon=True, name="IndiServLiveMetrics").start()
        # Calentar conexiones TLS en segundo plano
        threading.Thread(target=CloudGateway.warm_up_async, daemon=True).start()

    @staticmethod
    def _leer_live_snapshot_inicial() -> dict[str, Any]:
        vm = psutil.virtual_memory()
        freq = _safe_cpu_freq()
        n_cores = psutil.cpu_count(logical=True) or 4
        return {
            "ok": True,
            "cpu": 0.0,
            "cores": [0.0] * n_cores,
            "ram": round(float(vm.percent), 1),
            "ram_used_gb": round(vm.used / (1024 ** 3), 2),
            "ram_total_gb": round(vm.total / (1024 ** 3), 1),
            "freq_ghz": round(float(freq.current) / 1000.0, 2) if freq else 0.0,
        }

    def _loop_live_metrics(self) -> None:
        """
        Muestreador dedicado en segundo plano (ventana real de 0.5 s por tick).
        Evita el clásico bug de psutil.cpu_percent(interval=None) devolviendo 0.0 %
        cuando múltiples lectores consultan CPU en la misma ventana de tick de Windows.
        """
        try:
            psutil.cpu_percent(interval=None, percpu=True)
        except Exception:
            pass
        while not self._live_stop.is_set():
            try:
                raw_cores = psutil.cpu_percent(interval=0.55, percpu=True)
                cores = [round(float(x), 1) for x in (raw_cores or [])]
                cpu = round(sum(cores) / len(cores), 1) if cores else 0.0
                vm = psutil.virtual_memory()
                freq = _safe_cpu_freq()
                snap = {
                    "ok": True,
                    "cpu": cpu,
                    "cores": cores,
                    "ram": round(float(vm.percent), 1),
                    "ram_used_gb": round(vm.used / (1024 ** 3), 2),
                    "ram_total_gb": round(vm.total / (1024 ** 3), 1),
                    "freq_ghz": round(float(freq.current) / 1000.0, 2) if freq else 0.0,
                }
                with self._lock:
                    self._live_snapshot = snap
            except Exception:
                self._live_stop.wait(0.5)

    def attach_window(self, window: Any) -> None:
        self._window = window

    def _emit(self, event_name: str, payload: Any) -> None:
        win = self._window
        if win is None:
            return
        try:
            data_json = json.dumps(_json_safe(payload), ensure_ascii=False)
            ev_json = json.dumps(str(event_name))
            win.evaluate_js(
                f"window.__indiservEvent && window.__indiservEvent({ev_json}, {data_json});"
            )
        except Exception:
            pass

    def _owned_items(self) -> list[str]:
        raw = self._user_info.get("owned_items")
        if isinstance(raw, (list, set, tuple)):
            return [str(x) for x in raw if x]
        return []

    def _sincronizar_estilo_con_cuenta(self) -> str:
        pref = cargar_preferencia_so()
        owned = self._owned_items()
        if pref != "auto" and estilo_so_desbloqueado(pref, owned_items=owned):
            self._active_theme = normalizar_perfil_so(pref)
        else:
            self._active_theme = self._native_os
        return self._active_theme

    # ── 1. VENTANA Y ARRANQUE ────────────────────────────────────────────────

    def _get_win32_hwnd(self) -> int:
        if self._win32_hwnd:
            return self._win32_hwnd
        try:
            native = getattr(self._window, "native", None)
            if native is not None and hasattr(native, "Handle"):
                self._win32_hwnd = int(native.Handle.ToInt64())
                return self._win32_hwnd
        except Exception:
            pass
        return 0

    def window_start_native_drag(self) -> dict:
        """
        Inicia arrastre nativo Win32 (HTCAPTION -> Aero Snap en Windows) o entrega coordenadas
        iniciales seguras para arrastre fluido en macOS (Cocoa) y Linux (Qt/GTK).
        """
        if sys.platform == "win32":
            hwnd = self._get_win32_hwnd()
            if not hwnd:
                return {"ok": False}
            try:
                import ctypes
                user32 = ctypes.windll.user32
                user32.PostMessageW(ctypes.c_void_p(hwnd), 0x8000 + 101, 2, 0)  # HTCAPTION = 2
                return {"ok": True, "mode": "win32"}
            except Exception as exc:
                return {"ok": False, "error": str(exc)}
        try:
            x = int(getattr(self._window, "x", 0) or 0)
            y = int(getattr(self._window, "y", 0) or 0)
            return {"ok": True, "mode": "js", "x": x, "y": y}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def window_move_to(self, x: int, y: int) -> dict:
        """Mueve la ventana a (x, y) para arrastre frameless en macOS/Linux."""
        if not self._window:
            return {"ok": False}
        try:
            self._window.move(int(x), int(y))
            return {"ok": True}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def window_start_resize(self, edge: str) -> dict:
        """Inicia redimensionamiento nativo Win32 o devuelve geometría inicial en macOS/Linux."""
        edge_norm = str(edge or "").strip().lower()
        ht_map = {
            "left": 10,
            "right": 11,
            "top": 12,
            "top-left": 13,
            "top-right": 14,
            "bottom": 15,
            "bottom-left": 16,
            "bottom-right": 17,
        }
        if edge_norm not in ht_map:
            return {"ok": False}
        if sys.platform == "win32":
            ht = ht_map[edge_norm]
            hwnd = self._get_win32_hwnd()
            if not hwnd:
                return {"ok": False}
            try:
                import ctypes
                user32 = ctypes.windll.user32
                user32.PostMessageW(ctypes.c_void_p(hwnd), 0x8000 + 101, ht, 0)
                return {"ok": True, "mode": "win32"}
            except Exception as exc:
                return {"ok": False, "error": str(exc)}
        try:
            return {
                "ok": True,
                "mode": "js",
                "edge": edge_norm,
                "bounds": {
                    "x": int(getattr(self._window, "x", 0) or 0),
                    "y": int(getattr(self._window, "y", 0) or 0),
                    "w": int(getattr(self._window, "width", 1360) or 1360),
                    "h": int(getattr(self._window, "height", 840) or 840),
                },
            }
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def window_set_bounds(self, x: int, y: int, width: int, height: int) -> dict:
        """Aplica tamaño y posición mínima segura desde bordes frameless en macOS/Linux."""
        if not self._window:
            return {"ok": False}
        try:
            w = max(1040, int(width))
            h = max(680, int(height))
            nx = int(x)
            ny = int(y)
            self._window.resize(w, h)
            self._window.move(nx, ny)
            return {"ok": True}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def window_minimize(self) -> dict:
        try:
            if sys.platform == "win32":
                hwnd = self._get_win32_hwnd()
                if hwnd:
                    import ctypes
                    ctypes.windll.user32.ShowWindow(ctypes.c_void_p(hwnd), 6)  # SW_MINIMIZE
                    return {"ok": True}
            if self._window:
                self._window.minimize()
            return {"ok": True}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def window_toggle_maximize(self) -> dict:
        try:
            if sys.platform == "win32":
                hwnd = self._get_win32_hwnd()
                if hwnd:
                    import ctypes
                    user32 = ctypes.windll.user32
                    user32.IsZoomed.argtypes = [ctypes.c_void_p]
                    is_max = bool(user32.IsZoomed(ctypes.c_void_p(hwnd)))
                    user32.ShowWindow(ctypes.c_void_p(hwnd), 9 if is_max else 3)  # SW_RESTORE=9, SW_MAXIMIZE=3
                    self._is_maximized = not is_max
                    return {"ok": True, "maximized": self._is_maximized}
            if self._window:
                if self._is_maximized:
                    if sys.platform == "darwin" and self._pre_max_bounds:
                        bx, by, bw, bh = self._pre_max_bounds
                        self._window.resize(bw, bh)
                        self._window.move(bx, by)
                    else:
                        self._window.restore()
                    self._is_maximized = False
                else:
                    if sys.platform == "darwin":
                        try:
                            self._pre_max_bounds = (
                                int(getattr(self._window, "x", 80) or 80),
                                int(getattr(self._window, "y", 60) or 60),
                                int(getattr(self._window, "width", 1360) or 1360),
                                int(getattr(self._window, "height", 840) or 840),
                            )
                        except Exception:
                            self._pre_max_bounds = (80, 60, 1360, 840)
                    self._window.maximize()
                    self._is_maximized = True
            return {"ok": True, "maximized": self._is_maximized}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def window_toggle_fullscreen(self) -> dict:
        try:
            if self._window:
                self._window.toggle_fullscreen()
                self._is_fullscreen = not self._is_fullscreen
            return {"ok": True, "fullscreen": self._is_fullscreen}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def window_close(self) -> dict:
        try:
            self._live_stop.set()
            if self._stress and self._stress.activo:
                self._stress.cancelar()
            if self._speedtest_cancel:
                self._speedtest_cancel.set()
            if self._oauth_cancel:
                self._oauth_cancel.set()
            if self._window:
                self._window.destroy()
            return {"ok": True}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    _SUPPORTED_LANGUAGES: frozenset[str] = frozenset({
        "es", "en", "pt", "fr", "de", "it", "nl", "ca", "sv",
        "pl", "ro", "cs", "tr", "ru", "uk", "el", "ar", "he",
        "hi", "id", "vi", "zh-CN", "zh-TW", "ja", "ko",
    })

    @staticmethod
    def _ruta_ui_prefs() -> Path:
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
        return Path(base) / "IndiServ_Analytica" / "ui_prefs.json"

    @classmethod
    def _cargar_idioma_guardado(cls) -> str:
        try:
            ruta = cls._ruta_ui_prefs()
            if ruta.is_file():
                data = json.loads(ruta.read_text(encoding="utf-8", errors="replace"))
                code = str(data.get("language") or "").strip() if isinstance(data, dict) else ""
                if code in cls._SUPPORTED_LANGUAGES:
                    return code
        except Exception:
            pass
        return ""

    def set_language(self, code: str) -> dict:
        """Persiste localmente el idioma seleccionado (100% offline, lista blanca de 25 códigos)."""
        clean = str(code or "").strip()
        if clean not in self._SUPPORTED_LANGUAGES:
            return {"ok": False, "error": "Idioma no soportado."}
        self._language = clean
        try:
            ruta = self._ruta_ui_prefs()
            data: dict[str, Any] = {}
            if ruta.is_file():
                raw = json.loads(ruta.read_text(encoding="utf-8", errors="replace"))
                if isinstance(raw, dict):
                    data = raw
            data["language"] = clean
            _escribir_archivo_privado(ruta, json.dumps(data, ensure_ascii=False, indent=2))
        except Exception as exc:
            return {"ok": False, "error": str(exc)}
        return {"ok": True, "language": clean}

    @classmethod
    def _cargar_color_mode_guardado(cls) -> str:
        try:
            ruta = cls._ruta_ui_prefs()
            if ruta.is_file():
                data = json.loads(ruta.read_text(encoding="utf-8", errors="replace"))
                mode = str(data.get("color_mode") or "").strip().lower() if isinstance(data, dict) else ""
                if mode in ("dark", "light"):
                    return mode
        except Exception:
            pass
        return "dark"

    def set_color_mode(self, mode: str) -> dict:
        """Persiste localmente el modo visual ('dark' o 'light')."""
        clean = str(mode or "").strip().lower()
        if clean not in ("dark", "light"):
            return {"ok": False, "error": "Modo de color inválido."}
        self._color_mode = clean
        try:
            ruta = self._ruta_ui_prefs()
            data: dict[str, Any] = {}
            if ruta.is_file():
                raw = json.loads(ruta.read_text(encoding="utf-8", errors="replace"))
                if isinstance(raw, dict):
                    data = raw
            data["color_mode"] = clean
            _escribir_archivo_privado(ruta, json.dumps(data, ensure_ascii=False, indent=2))
        except Exception as exc:
            return {"ok": False, "error": str(exc)}
        return {"ok": True, "color_mode": clean}

    def get_app_boot(self) -> dict:
        saved = load_session_token()
        has_saved = bool(saved and saved[1] == self._device_hash)
        catalogo = [
            {
                "codigo": int(k),
                "rama_id": rama_de_codigo(int(k)),
                "acciones": list(acciones_para(int(k))),
                **v,
            }
            for k, v in sorted(CATALOGO_DICTAMENES.items(), key=lambda kv: int(kv[0]))
        ]
        return _json_safe({
            "app_version": APP_VERSION,
            "language": self._language,
            "color_mode": self._color_mode,
            "native_os": self._native_os,
            "active_theme": self._active_theme,
            "os_price_label": OS_THEME_PRICE_LABEL,
            "os_price_cents": OS_THEME_PRICE_CENTS,
            "os_item_ids": OS_THEME_ITEM_IDS,
            "themes_meta": {
                k: {
                    "display_name": v["spec"]["display_name"],
                    "short_name": v["spec"]["short_name"],
                    "subtitle": v["spec"]["subtitle"],
                    "shortcut_label": v["spec"]["shortcut_label"],
                    "item_id": OS_THEME_ITEM_IDS[k],
                }
                for k, v in OS_THEMES.items()
            },
            "has_saved_session": has_saved,
            "device_label": self._device_label,
            "web_viewer_url": WEB_VIEWER_URL,
            "legal_version": VERSION_POLITICA,
            "legal_text": POLITICA_PRIVACIDAD_TEXTO,
            "ramas_arbol": RAMAS_ARBOL,
            "sintomas": list(MatrizSintomas.SINTOMAS),
            "catalogo_dictamenes": catalogo,
        })

    def get_diagnostic_catalog(self) -> dict:
        """Retorna el catálogo completo de diagnóstico (árbol, síntomas y dictámenes) bajo demanda."""
        catalogo = [
            {
                "codigo": int(k),
                "rama_id": rama_de_codigo(int(k)),
                "acciones": list(acciones_para(int(k))),
                **v,
            }
            for k, v in sorted(CATALOGO_DICTAMENES.items(), key=lambda kv: int(kv[0]))
        ]
        return _json_safe({
            "ok": True,
            "ramas_arbol": RAMAS_ARBOL,
            "sintomas": list(MatrizSintomas.SINTOMAS),
            "catalogo_dictamenes": catalogo,
        })

    def get_legal_policy(self) -> dict:
        return {
            "ok": True,
            "version": VERSION_POLITICA,
            "text": POLITICA_PRIVACIDAD_TEXTO,
        }

    # ── 1B. AUTO-ACTUALIZADOR OBLIGATORIO (GITHUB RELEASES + SHA-256) ────────

    def check_app_update(self) -> dict:
        """Verifica en GitHub Releases si existe una versión más reciente (fail-open offline)."""
        res = check_for_update()
        if res.get("ok") and res.get("update_available"):
            self._pending_update = res
        return _json_safe(res)

    def start_app_update(self) -> dict:
        """Descarga, valida SHA-256 e instala la actualización pendiente en segundo plano."""
        if self._updating:
            return {"ok": True, "in_progress": True}
        info = self._pending_update
        if not info or not info.get("update_available"):
            info = check_for_update()
            if not info.get("update_available"):
                return {"ok": False, "error": "Ya cuentas con la última versión instalada."}
            self._pending_update = info

        self._updating = True

        def _bg() -> None:
            try:
                res = download_and_apply_update(
                    info,
                    on_progress=lambda p: self._emit("update_progress", p),
                )
                self._emit("update_done", res)
                if res.get("ok") and res.get("restarting"):
                    time.sleep(0.45)
                    try:
                        self.window_close()
                    except Exception:
                        pass
            finally:
                self._updating = False

        threading.Thread(target=_bg, daemon=True).start()
        return {"ok": True, "started": True}

    # ── 2. AUTENTICACIÓN, OTP Y OAUTH ────────────────────────────────────────

    def validate_saved_session(self) -> dict:
        saved = load_session_token()
        if not saved:
            return {"ok": False}
        tok, dh = saved
        if dh != self._device_hash:
            clear_session_token()
            return {"ok": False}
        res = CloudGateway.validar_sesion_token(tok, self._device_hash)
        if res.get("ok") and res.get("user"):
            u = res["user"]
            self._session_token = tok
            self._dni = str(u.get("dni") or "")
            self._user_info = {
                "dni": self._dni,
                "correo": u.get("correo") or "",
                "nickname": u.get("nickname") or "Operador",
                "avatar_data": u.get("avatar_data"),
                "rol": u.get("rol") or "operator",
                "owned_items": list(u.get("owned_items") or []),
            }
            self._sync_store_entitlements_bg()
            return _json_safe({
                "ok": True,
                "user": self._user_info,
                "active_theme": self._active_theme,
            })
        clear_session_token()
        self._session_token = None
        return {"ok": False}

    def _aplicar_sesion_exitosa(
        self, res: dict, fallback_dni: str = "", fallback_correo: str = ""
    ) -> dict:
        tok = res.get("session_token") or self._session_token
        u = res.get("user") if isinstance(res.get("user"), dict) else res
        if tok:
            self._session_token = str(tok)
            save_session_token(self._session_token, self._device_hash)
        self._dni = str(u.get("dni") or fallback_dni or self._dni or "")
        self._user_info = {
            "dni": self._dni,
            "correo": u.get("correo") or fallback_correo or "",
            "nickname": u.get("nickname") or "Operador",
            "avatar_data": u.get("avatar_data"),
            "banner_data": u.get("banner_data"),
            "rol": u.get("rol") or "operator",
            "owned_items": list(u.get("owned_items") or []),
        }
        self._sync_store_entitlements_bg()
        return _json_safe({
            "ok": True,
            "user": self._user_info,
            "active_theme": self._active_theme,
        })

    def _sync_store_entitlements_bg(self) -> None:
        tok = self._session_token
        if not tok:
            return

        def _bg():
            try:
                res = CloudGateway.obtener_catalogo_tienda(tok, self._device_hash)
                if res.get("ok"):
                    self._user_info["owned_items"] = list(res.get("owned_items") or [])
                    self._user_info["plan_tier"] = str(res.get("plan_tier") or "free")
                    tema = self._sincronizar_estilo_con_cuenta()
                    self._emit("entitlements_updated", {
                        "owned_items": self._owned_items(),
                        "plan_tier": self._user_info.get("plan_tier", "free"),
                        "active_theme": tema,
                    })
            except Exception:
                pass

        threading.Thread(target=_bg, daemon=True).start()

    def auth_login(self, dni: str, correo: str, password: str) -> dict:
        clean_dni = str(dni or "").strip()
        clean_correo = str(correo or "").strip()
        clean_pw = str(password or "").strip()

        permitido, espera_s = check_login_rate_limit()
        if not permitido:
            return {
                "ok": False,
                "error": f"Demasiados intentos fallidos. Intenta nuevamente en {espera_s} s.",
            }

        if is_honey_credential(clean_dni, clean_correo):
            trigger_honeytoken_alert(
                tipo="CREDENCIAL_SENUELO_LOGIN_DESKTOP",
                detalle=f"Intento de acceso a cuenta trampa DNI='{clean_dni}' correo='{clean_correo}'",
            )
            return {"ok": False, "error": "Credenciales incorrectas o cuenta inexistente."}

        res = CloudGateway.iniciar_login_otp(
            clean_dni, clean_correo, clean_pw,
            self._device_hash, self._device_label,
        )
        if res.get("error_conexion"):
            return {"ok": False, "error": res["error_conexion"]}
        if res.get("requires_otp") and res.get("challenge_id"):
            reset_login_rate_limit()
            return _json_safe({"ok": True, **res})
        if (res.get("autenticado") or res.get("ok")) and res.get("session_token"):
            reset_login_rate_limit()
            return self._aplicar_sesion_exitosa(
                res, fallback_dni=clean_dni, fallback_correo=clean_correo
            )
        bloqueado, seg_lock = record_failed_login(clean_dni, clean_correo)
        if bloqueado:
            return {
                "ok": False,
                "error": f"Cuenta protegida contra fuerza bruta. Espera {seg_lock} s.",
            }
        return _json_safe({"ok": False, **res})

    def auth_verify_login_otp(self, challenge_id: str, code: str) -> dict:
        res = CloudGateway.verificar_otp_login(
            str(challenge_id).strip(), str(code).strip(),
            self._device_hash, self._device_label,
        )
        if (res.get("ok") or res.get("autenticado")) and res.get("session_token"):
            return self._aplicar_sesion_exitosa(res)
        return _json_safe(res)

    def auth_register(self, dni: str, nickname: str, correo: str, password: str) -> dict:
        res = CloudGateway.iniciar_registro_otp(
            str(dni).strip(), str(nickname).strip(), str(correo).strip(),
            str(password), self._device_hash, self._device_label,
        )
        return _json_safe(res)

    def auth_verify_register_otp(self, challenge_id: str, code: str) -> dict:
        res = CloudGateway.verificar_otp_registro(
            str(challenge_id).strip(), str(code).strip(),
            self._device_hash, self._device_label,
        )
        if (res.get("ok") or res.get("autenticado")) and res.get("session_token"):
            return self._aplicar_sesion_exitosa(res)
        return _json_safe(res)

    def auth_recover_password(self, dni: str, correo: str) -> dict:
        res = CloudGateway.iniciar_recuperacion_password(
            str(dni).strip(), str(correo).strip(),
            self._device_hash, self._device_label,
        )
        return _json_safe(res)

    def auth_verify_recover_password(
        self, dni: str, challenge_id: str, code: str, new_password: str
    ) -> dict:
        res = CloudGateway.verificar_recuperacion_password(
            str(dni).strip(), str(challenge_id).strip(), str(code).strip(),
            str(new_password), self._device_hash,
        )
        return _json_safe(res)

    def auth_oauth_start(self, provider: str, dni: str = "", origen: str = "login") -> dict:
        if self._oauth_cancel:
            self._oauth_cancel.set()
        ev = threading.Event()
        self._oauth_cancel = ev

        def _bg():
            res = CloudGateway.iniciar_sesion_oauth_escritorio(
                provider=str(provider).strip().lower(),
                device_hash=self._device_hash,
                device_label=self._device_label,
                dni=str(dni).strip(),
                origen=str(origen).strip().lower(),
                cancel_event=ev,
            )
            if (res.get("ok") or res.get("autenticado")) and res.get("session_token"):
                out = self._aplicar_sesion_exitosa(res, fallback_dni=str(dni).strip())
                self._emit("oauth_done", out)
            else:
                self._emit("oauth_done", _json_safe(res))

        threading.Thread(target=_bg, daemon=True).start()
        return {"ok": True, "waiting_browser": True}

    def auth_oauth_cancel(self) -> dict:
        if self._oauth_cancel:
            self._oauth_cancel.set()
            self._oauth_cancel = None
        return {"ok": True}

    def auth_logout(self) -> dict:
        tok = self._session_token
        clear_session_token()
        self._session_token = None
        self._dni = None
        self._user_info = {}
        self._active_theme = self._native_os
        if tok:
            threading.Thread(
                target=lambda: CloudGateway.revocar_sesion_token(tok, self._device_hash),
                daemon=True,
            ).start()
        return {"ok": True, "active_theme": self._active_theme}

    # ── 3. TELEMETRÍA EN 2 FASES (RÁPIDA <300ms + PROFUNDA EN BACKGROUND) ────

    def _empaquetar_hw(self, hw: dict[str, Any], deep_ready: bool) -> dict[str, Any]:
        score = calcular_health_score(hw)
        evidencias = EvaluadorTelemetria.evaluar(hw)
        refrig = _inferir_refrigeracion(hw)
        guia_bios = detectar_entorno_bios(hw)
        adv_bios = obtener_advertencias_bios(guia_bios)
        hw_norm_up = {
            "ram": {
                "total_gb": _num(hw.get("ram_total_gb"), 0.0) or round(_num(hw.get("ram_total_mb_int"), 0.0) / 1024.0, 1),
                "porcentaje": _num(hw.get("ram_uso_pct"), 0.0),
                "tipo": str(hw.get("ram_tipo") or "DDR4"),
                "velocidad_mhz": str(hw.get("ram_velocidad_mhz") or hw.get("ram_velocidad") or ""),
                "ranuras_totales": int(_num(hw.get("ram_slots_totales"), 0)),
                "modulos": hw.get("ram_modulos") if isinstance(hw.get("ram_modulos"), list) else [],
            },
            "discos": hw.get("particiones") if isinstance(hw.get("particiones"), list) else [],
            "cpu": {"temperatura_c": _num(hw.get("cpu_temp"), 0.0)},
            "smart_info": hw.get("smart_info") if isinstance(hw.get("smart_info"), dict) else {},
            "puntos_restauracion": hw.get("puntos_restauracion") if isinstance(hw.get("puntos_restauracion"), dict) else {},
            "arranque_resumen": hw.get("arranque_resumen") if isinstance(hw.get("arranque_resumen"), dict) else {},
            "bateria_energia": hw.get("bateria_energia") if isinstance(hw.get("bateria_energia"), dict) else {},
        }
        upgrades = generar_recomendaciones_upgrade(hw_norm_up)
        return _json_safe({
            "ok": True,
            "deep_ready": deep_ready,
            "scanning": self._hw_scanning,
            "hw": hw,
            "score": score,
            "refrigeracion": refrig,
            "evidencias": evidencias,
            "upgrades": upgrades,
            "bios": guia_bios,
            "bios_advertencias": adv_bios,
        })

    def scan_hardware_fast(self) -> dict:
        """Fase 1 (<300 ms): lee CPU, RAM, discos, red básica y SO con psutil para abrir el Dashboard al instante."""
        vm = psutil.virtual_memory()
        freq = _safe_cpu_freq()
        boot_ts = psutil.boot_time()
        up_s = max(0, int(time.time() - boot_ts))
        up_h, up_m = divmod(up_s // 60, 60)
        particiones = []
        for p in psutil.disk_partitions(all=False):
            try:
                u = psutil.disk_usage(p.mountpoint)
                particiones.append({
                    "letra": p.device or p.mountpoint,
                    "punto_montaje": p.mountpoint,
                    "fs": p.fstype or "NTFS",
                    "total_gb": round(u.total / (1024 ** 3), 1),
                    "usado_gb": round(u.used / (1024 ** 3), 1),
                    "libre_gb": round(u.free / (1024 ** 3), 1),
                    "uso_pct": round(u.percent, 1),
                    "porcentaje": round(u.percent, 1),
                })
            except Exception:
                continue

        adaptador = "Ninguno"
        ip_local = "N/A"
        try:
            stats = psutil.net_if_stats()
            addrs = psutil.net_if_addrs()
            for name, st in stats.items():
                if not st.isup or "loopback" in name.lower():
                    continue
                for a in addrs.get(name, []):
                    if a.family == socket.AF_INET and not a.address.startswith("127.") and not a.address.startswith("169.254."):
                        adaptador = name
                        ip_local = a.address
                        break
                if adaptador != "Ninguno":
                    break
        except Exception:
            pass

        bat = None
        try:
            bat = psutil.sensors_battery()
        except Exception:
            pass

        ram_total_mb = int(vm.total // (1024 * 1024))
        ram_disp_mb = int(vm.available // (1024 * 1024))
        fast_hw: dict[str, Any] = {
            "nombre_cpu": platform.processor() or "Procesador del Sistema",
            "nucleos_fisicos": psutil.cpu_count(logical=False) or 2,
            "nucleos": psutil.cpu_count(logical=True) or 4,
            "uso_cpu_total": round(float(psutil.cpu_percent(interval=None)), 1),
            "uso_por_nucleo": [round(float(x), 1) for x in psutil.cpu_percent(interval=None, percpu=True)],
            "frecuencia_actual_mhz": round(float(freq.current), 0) if freq else 0,
            "frecuencia_actual_ghz": round(float(freq.current) / 1000.0, 2) if freq else 0.0,
            "frecuencia_base_ghz": round(float(freq.max) / 1000.0, 2) if freq and freq.max else 0.0,
            "ram_total_mb_int": ram_total_mb,
            "ram_total_mb": f"{ram_total_mb} MB",
            "ram_disponible_mb": f"{ram_disp_mb} MB",
            "ram_total_gb": round(vm.total / (1024 ** 3), 1),
            "ram_uso_pct": round(float(vm.percent), 1),
            "ram_tipo": "DDR",
            "particiones": particiones,
            "discos_fisicos": [],
            "gpus": [],
            "gpu_principal": "Detectando GPU…",
            "mb_fabricante": "Consultando SMBIOS…",
            "mb_modelo": "…",
            "bios_version": "…",
            "bios_fecha": "…",
            "so": f"{platform.system()} {platform.release()}",
            "so_build": platform.version().split(".")[-1] if platform.version() else "N/A",
            "uptime": f"{up_h}h {up_m}m",
            "tipo_equipo": "laptop" if bat is not None else "desktop",
            "adaptador_activo": adaptador,
            "ip_local": ip_local,
            "latencia_ms": "Midiendo…",
            "smart_estado": "Consultando S.M.A.R.T.…",
        }
        with self._lock:
            if not self._hw_deep_ready:
                self._hw = fast_hw
        self.start_hardware_deep_scan()
        return self._empaquetar_hw(self._hw, self._hw_deep_ready)

    def start_hardware_deep_scan(self) -> dict:
        if self._hw_scanning:
            return {"ok": True, "already_running": True}
        self._hw_scanning = True
        self._hw_deep_done_ev.clear()

        def _bg():
            try:
                full = LectorHardware.escanear_entorno()
                with self._lock:
                    self._hw = full
                    self._hw_deep_ready = True
            except Exception as exc:
                print(f"[WebViewBridge] Error en escaneo profundo: {exc}")
            finally:
                self._hw_scanning = False
                self._hw_deep_done_ev.set()
                payload = self._empaquetar_hw(self._hw, self._hw_deep_ready)
                self._emit("hw_updated", payload)

        threading.Thread(target=_bg, daemon=True).start()
        return {"ok": True, "started": True}

    def get_hardware_state(self) -> dict:
        if not self._hw:
            return self.scan_hardware_fast()
        return self._empaquetar_hw(self._hw, self._hw_deep_ready)

    def get_live_metrics(self) -> dict:
        """Retorna el último muestreo continuo (ventana real 550 ms) sin caídas a 0.0 %."""
        try:
            with self._lock:
                snap = dict(self._live_snapshot)
                snap["cores"] = list(snap.get("cores") or [])
            return snap
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    # ── 4. DIAGNÓSTICO EXPERTO, ESTRÉS Y MANTENIMIENTO ───────────────────────

    def run_express_autodiag(self) -> dict:
        res = ejecutar_autodiagnostico_express(self._hw or None)
        return _json_safe({"ok": True, "result": res})

    def run_ai_hardware_audit(self) -> dict:
        tok = self._session_token
        if not tok:
            return {"ok": False, "error": "Inicia sesión para ejecutar Auditoría IA en la nube."}
        hw = self._hw or {}
        score = calcular_health_score(hw)
        particiones = hw.get("particiones") if isinstance(hw.get("particiones"), list) else []
        disk_max = max((_num(p.get("uso_pct", p.get("porcentaje", 0))) for p in particiones if isinstance(p, dict)), default=0.0)
        payload_tel = {
            "tipo_equipo": hw.get("tipo_equipo", "desktop"),
            "cpu": str(hw.get("nombre_cpu") or "CPU N/D")[:120],
            "ram": f"{hw.get('ram_total_gb', '?')} GB ({hw.get('ram_tipo', 'DDR')})",
            "gpu": str(hw.get("gpu_principal") or "GPU N/D")[:120],
            "almacenamiento": str(hw.get("disco_principal") or "Disco N/D")[:120],
            "placa_base": f"{hw.get('mb_fabricante', '')} {hw.get('mb_modelo', '')}".strip()[:120] or "Placa Base",
            "refrigeracion": _inferir_refrigeracion(hw),
            "health_score": score,
            "cpu_temp_c": _num(hw.get("cpu_temp"), 0.0) or None,
            "ram_usage_pct": _num(hw.get("ram_uso_pct"), 0.0) or None,
            "disk_usage_pct": round(disk_max, 1) or None,
            "smart_status": str(hw.get("smart_estado") or "OK")[:60],
            "os": str(hw.get("so") or "Windows")[:80],
        }
        res = CloudGateway.auditar_equipo_ia(tok, self._device_hash, payload_tel)
        return _json_safe(res)

    def scan_temp_files(self) -> dict:
        return _json_safe({"ok": True, **escanear_temporales_seguros()})

    def clean_temp_files(self) -> dict:
        return _json_safe({"ok": True, **limpiar_temporales_seguros(min_edad_seg=300)})

    def run_disk_benchmark(self) -> dict:
        return _json_safe(benchmark_disco_rapido(tamano_mb=32))

    def disk_get_partition_layout(self) -> dict:
        return _json_safe(obtener_esquema_discos_particiones())

    def disk_create_partition(self, payload: dict) -> dict:
        if not isinstance(payload, dict):
            return {"ok": False, "error": "Parámetros de partición inválidos."}
        return _json_safe(crear_particion_windows(
            modo=str(payload.get("modo") or "shrink"),
            drive_letter=str(payload.get("drive_letter") or ""),
            disk_number=payload.get("disk_number"),
            size_gb=payload.get("size_gb", 0),
            new_letter=str(payload.get("new_letter") or ""),
            label=str(payload.get("label") or "Datos"),
            fs=str(payload.get("fs") or "NTFS"),
            format_mode=str(payload.get("format_mode") or "quick"),
        ))

    def disk_format_volume(self, payload: dict) -> dict:
        if not isinstance(payload, dict):
            return {"ok": False, "error": "Parámetros de formateo inválidos."}
        return _json_safe(formatear_volumen_windows(
            drive_letter=str(payload.get("drive_letter") or ""),
            label=str(payload.get("label") or "Datos"),
            fs=str(payload.get("fs") or "NTFS"),
            format_mode=str(payload.get("format_mode") or "quick"),
            confirm_text=str(payload.get("confirm_text") or ""),
        ))

    def disk_open_diskmgmt(self) -> dict:
        return _json_safe(abrir_administrador_discos_windows())

    def run_dism_check(self) -> dict:
        return _json_safe(verificar_integridad_windows())

    def run_dism_sfc_uac(self) -> dict:
        return _json_safe(ejecutar_auditoria_integridad_elevada())

    def restore_refresh(self) -> dict:
        d = consultar_puntos_restauracion()
        self._hw["puntos_restauracion"] = d
        return _json_safe(d)

    def restore_create(self) -> dict:
        return _json_safe(crear_punto_restauracion("IndiServ_Manual"))

    def restore_enable_protection(self) -> dict:
        return _json_safe(habilitar_proteccion_sistema())

    def restore_open_rstrui(self) -> dict:
        return _json_safe(abrir_restaurar_sistema_windows())

    def startup_rescan(self) -> dict:
        d = listar_aplicaciones_arranque(incluir_tareas=True)
        self._hw["arranque_resumen"] = d
        return _json_safe(d)

    def startup_toggle(self, item: dict, habilitar: bool) -> dict:
        if not isinstance(item, dict):
            return {"ok": False, "error": "Elemento de arranque inválido."}
        res = cambiar_estado_arranque(item, bool(habilitar))
        return _json_safe(res)

    def bios_reboot_uefi(self) -> dict:
        return _json_safe(reiniciar_a_bios_uefi())

    def bios_enable_virtualization(self) -> dict:
        return _json_safe(activar_virtualizacion_windows())

    def speedtest_start(self) -> dict:
        if self._speedtest_cancel:
            self._speedtest_cancel.set()
        ev = threading.Event()
        self._speedtest_cancel = ev

        def _bg():
            res = benchmark_internet_rapido(
                on_progreso=lambda msg: self._emit("speedtest_progress", {"message": msg}),
                on_sample=lambda s: self._emit("speedtest_sample", s),
                cancel_event=ev,
            )
            self._speedtest_cancel = None
            self._emit("speedtest_done", res)

        threading.Thread(target=_bg, daemon=True).start()
        return {"ok": True}

    def speedtest_stop(self) -> dict:
        if self._speedtest_cancel:
            self._speedtest_cancel.set()
            self._speedtest_cancel = None
        return {"ok": True}

    def diag_eval_multisymptom(self, indices: list[int]) -> dict:
        limpios = [int(i) for i in (indices or []) if isinstance(i, int) or str(i).isdigit()]
        resultados = MatrizSintomas.calcular_probabilidades(limpios)
        return _json_safe({"ok": True, "resultados": resultados})

    def diag_search_natural(self, query: str) -> dict:
        q = str(query or "").strip()
        resultados = BuscadorAsistido.buscar(q, top_n=8, hw=self._hw or None) if q else []
        enriquecidos = []
        for r in resultados:
            cod = int(r.get("codigo", 101))
            df = obtener_dictamen(cod)
            enriquecidos.append({
                **df,
                **r,
                "codigo": cod,
                "rama_id": r.get("rama_id", rama_de_codigo(cod)),
                "acciones": list(acciones_para(cod)),
            })
        return _json_safe({"ok": True, "resultados": enriquecidos})

    def diag_get_verdict(self, code: int) -> dict:
        cod = int(code)
        df = obtener_dictamen(cod)
        self._dictamen_actual = df
        self._ticket_id_actual = generate_secure_ticket_id(self._dni, "TICKET")
        ficha = EvaluadorTelemetria.generar_ficha_cpuz_texto(self._hw or {})
        return _json_safe({
            "ok": True,
            "dictamen": df,
            "rama_id": rama_de_codigo(cod),
            "acciones": list(acciones_para(cod)),
            "ticket_id": self._ticket_id_actual,
            "ficha_cpuz": ficha,
        })

    def diag_eval_energy(self, ventilador_gira: bool, intermitente: bool) -> dict:
        df = MotorDiagnostico.evaluar_energia(
            cable_ok=True, switch_ok=True,
            ventilador_gira=bool(ventilador_gira),
            intermitente=bool(intermitente),
        )
        return self.diag_get_verdict(int(df["codigo"]))

    def baseline_mark_before(self, etiqueta: str = "Antes del servicio") -> dict:
        hw = dict(self._hw or {})
        score = int(calcular_health_score(hw)) if hw else 0
        res = fijar_linea_base_manual(hw, score, etiqueta=str(etiqueta or "Antes del servicio"))
        if res.get("ok") and isinstance(self._hw, dict):
            self._hw["linea_base_diff"] = {
                **(self._hw.get("linea_base_diff") if isinstance(self._hw.get("linea_base_diff"), dict) else {}),
                "antes_manual": res.get("antes"),
                "referencia": res.get("antes"),
                "actual": res.get("actual"),
                "deltas": res.get("deltas"),
            }
        return _json_safe(res)

    def baseline_get_comparison(self) -> dict:
        hw = dict(self._hw or {})
        score = int(calcular_health_score(hw)) if hw else 0
        return _json_safe(leer_comparativa_antes_despues(hw, score))

    def stress_start(self, duracion_seg: float = 10.0, tipo_carga: str = "cpu") -> dict:
        if self._stress and self._stress.activo:
            self._stress.cancelar()
        try:
            dur = float(duracion_seg or 10.0)
        except Exception:
            dur = 10.0
        dur = max(5.0, min(dur, float(getattr(MicroStressTest, "DURACION_MAX_SEG", 15.0))))
        carga_norm = str(tipo_carga or "cpu").strip().lower()
        if carga_norm not in ("cpu", "ram", "gpu", "combo"):
            carga_norm = "cpu"
        cpu_name = str((self._hw or {}).get("nombre_cpu") or platform.processor() or "Procesador Detectado")
        self._last_stress_result = None

        def _on_res(r: dict):
            self._last_stress_result = dict(r or {})
            self._emit("stress_done", r)

        self._stress = MicroStressTest(
            callback_progreso=lambda msg: self._emit("stress_log", {"message": str(msg)}),
            callback_resultado=_on_res,
            callback_muestra=lambda m: self._emit("stress_sample", m),
            duracion_seg=dur,
            cpu_nombre=cpu_name,
            tipo_carga=carga_norm,
        )
        self._stress.iniciar()
        return {
            "ok": True,
            "duracion_seg": dur,
            "tipo_carga": carga_norm,
            "workers": self._stress.n_workers,
            "ram_min_libre_pct": MicroStressTest.RAM_MIN_LIBRE_PCT,
            "umbral_pct": MicroStressTest.THROTTLE_UMBRAL_PCT,
        }

    def stress_stop(self) -> dict:
        if self._stress and self._stress.activo:
            self._stress.cancelar()
        return {"ok": True}

    def stress_save_ticket(self, resultado: dict | None = None) -> dict:
        if not self._dni:
            return {"ok": False, "error": "Inicia sesión para guardar resultados en la nube."}
        res = resultado if isinstance(resultado, dict) and resultado else self._last_stress_result
        if not res or res.get("cancelado") or "error" in res:
            return {"ok": False, "error": "Ejecuta un Micro-Stress completo antes de guardar."}
        hw = self._hw or {}
        modo_lbl = {
            "cpu": "CPU",
            "ram": "RAM",
            "gpu": "GPU",
            "combo": "Combinado (CPU+RAM+GPU)",
        }.get(str(res.get("tipo_carga") or "cpu").lower(), "CPU")
        estado_txt = "THROTTLING / ALERTA" if res.get("throttling") else "ESTABLE"
        ficha = EvaluadorTelemetria.generar_ficha_cpuz_texto(hw)
        t_id = generate_secure_ticket_id(self._dni, "STRESS")
        temp_part = f" · Temp máx {res['temp_max_c']}°C" if res.get("temp_max_c") is not None else ""
        ram_part = (
            f" · RAM {res.get('ram_mb_s', 0)} MB/s ({res.get('ram_errors', 0)} err)"
            if str(res.get("tipo_carga") or "") in ("ram", "combo")
            else ""
        )
        diag = {
            "codigo": 302 if res.get("throttling") else 0,
            "tipo_evento": f"Micro-Stress {modo_lbl}",
            "categoria": f"Micro-Stress {modo_lbl} ({estado_txt})",
            "subcategoria": (
                f"{res.get('rendimiento_avg_mops', 0)} Mops/s · "
                f"Freq prom. {res.get('freq_avg_ghz', 0)} GHz · "
                f"Uso máx. {res.get('uso_max_pct', 0)}%{temp_part}{ram_part}"
            ),
            "solucion": f"{res.get('diagnostico', 'Benchmark completado.')}\n\n{ficha}",
        }
        uploaded = bool(CloudGateway.subir_ticket(t_id, self._dni or "USER", hw, diag))
        if uploaded:
            self._uploaded_tickets.add(t_id)
            threading.Thread(
                target=lambda: CloudGateway.subir_sugerencia(t_id, diag["solucion"]),
                daemon=True,
            ).start()
        self._ticket_id_actual = t_id
        return {
            "ok": uploaded,
            "ticket_id": t_id,
            "error": "" if uploaded else "No se pudo sincronizar el ticket de Micro-Stress en Supabase.",
        }

    # ── 5. TICKETS, REPORTES, GEMELO 3D Y SUGERENCIAS ────────────────────────

    def _asegurar_hw_completo(self, timeout_s: float = 6.0) -> dict[str, Any]:
        """Espera brevemente si el escaneo profundo SMBIOS/GPU/Laptop sigue corriendo."""
        if self._hw_scanning and not self._hw_deep_ready:
            self._hw_deep_done_ev.wait(timeout=timeout_s)
        return self._hw or {}

    def save_manual_scan_ticket(self, sync: bool = True) -> dict:
        if not self._dni:
            return {"ok": False, "error": "Inicia sesión para guardar tickets en la nube."}
        hw = self._asegurar_hw_completo(timeout_s=5.0)
        score = calcular_health_score(hw)
        ficha = EvaluadorTelemetria.generar_ficha_cpuz_texto(hw)
        t_id = generate_secure_ticket_id(self._dni, "SCAN")
        diag = {
            "codigo": 0,
            "tipo_evento": "Escaneo Profundo Manual",
            "categoria": "Perfil Técnico de Hardware",
            "subcategoria": f"{hw.get('nombre_cpu', 'CPU')} · {hw.get('so', 'OS')} · Salud {score}/100",
            "solucion": ficha or "Escaneo técnico guardado bajo demanda por el operador.",
        }
        uploaded = False
        if sync:
            uploaded = bool(CloudGateway.subir_ticket(t_id, self._dni or "USER", hw, diag))
            if uploaded:
                self._uploaded_tickets.add(t_id)
                threading.Thread(
                    target=lambda: CloudGateway.subir_sugerencia(t_id, diag["solucion"]),
                    daemon=True,
                ).start()
        else:
            def _bg():
                if CloudGateway.subir_ticket(t_id, self._dni or "USER", hw, diag):
                    self._uploaded_tickets.add(t_id)
                CloudGateway.subir_sugerencia(t_id, diag["solucion"])

            threading.Thread(target=_bg, daemon=True).start()
            uploaded = True
        self._ticket_id_actual = t_id
        return {
            "ok": uploaded,
            "uploaded": uploaded,
            "ticket_id": t_id,
            "error": "" if uploaded else "No se pudo subir el ticket a Supabase. Verifica tu conexión.",
        }

    def save_verdict_report(self, dictamen: dict, guardar_local: bool = True) -> dict:
        df = dictamen if isinstance(dictamen, dict) and dictamen.get("codigo") else (self._dictamen_actual or obtener_dictamen(101))
        hw = self._asegurar_hw_completo(timeout_s=5.0)
        t_id = self._ticket_id_actual or generate_secure_ticket_id(self._dni, "TICKET")
        safe_id = re.sub(r"[^A-Za-z0-9_\-]", "", str(t_id)) or "TICKET"
        rutas: list[str] = []

        if guardar_local:
            carpeta = Path.home() / "Reportes_IndiServ"
            txt_p = carpeta / f"Reporte_Diagnostico_{safe_id}.txt"
            json_p = carpeta / f"Reporte_Diagnostico_{safe_id}.json"
            ficha = EvaluadorTelemetria.generar_ficha_cpuz_texto(hw)
            _escribir_archivo_privado(
                txt_p,
                f"INDISERV ANALYTICA — REPORTE {safe_id}\n"
                f"OPERADOR DNI: {self._dni or 'LOCAL'}\n"
                f"Categoría: {df.get('categoria')} | Subcategoría: {df.get('subcategoria')}\n"
                f"Descripción: {df.get('descripcion')}\n\n"
                f"GUÍA DE SOLUCIÓN:\n{df.get('solucion')}\n\n{ficha}\n",
            )
            _escribir_archivo_privado(
                json_p,
                json.dumps({"ticket_id": safe_id, "operador_dni": self._dni, "telemetria": hw, "diagnostico": df}, indent=2, ensure_ascii=False),
            )
            rutas = [str(txt_p), str(json_p)]

        uploaded = False
        if self._dni:
            uploaded = bool(CloudGateway.subir_ticket(safe_id, self._dni or "USER", hw, df))
            if uploaded:
                self._uploaded_tickets.add(safe_id)
                threading.Thread(
                    target=lambda: CloudGateway.subir_sugerencia(safe_id, str(df.get("solucion") or "Diagnóstico guardado.")),
                    daemon=True,
                ).start()

        self._ticket_id_actual = safe_id
        return {"ok": True, "uploaded": uploaded, "ticket_id": safe_id, "files": rutas}

    def get_twin_3d_url(self, ticket_id: str = "") -> dict:
        """
        Garantiza que el ticket exista en Supabase con la telemetría real del equipo
        (Laptop / PC / Smartphone + GPU + RAM + licencia) antes de construir la URL 3D y el QR,
        evitando el fallback a la PC genérica de demostración ('[Ticket no encontrado.]').
        """
        hw = self._asegurar_hw_completo(timeout_s=6.0)
        req_tid = str(ticket_id or "").strip()
        tid = req_tid or str(self._ticket_id_actual or "").strip()
        uploaded = tid in self._uploaded_tickets if tid else False

        if not tid:
            # No hay ticket activo: crear y subir escaneo real de forma síncrona
            if self._dni:
                res = self.save_manual_scan_ticket(sync=True)
                tid = str(res.get("ticket_id") or generate_secure_ticket_id(self._dni, "VISOR3D"))
                uploaded = bool(res.get("uploaded"))
            else:
                tid = generate_secure_ticket_id(None, "VISOR3D")
        elif self._dni and tid not in self._uploaded_tickets:
            # Si proviene de un dictamen recién creado (ej. Árbol/Buscador) que aún no se subió,
            # sincronizarlo de inmediato antes de abrir el visor 3D.
            if tid == self._ticket_id_actual:
                df = self._dictamen_actual or {
                    "codigo": 0,
                    "tipo_evento": "Gemelo Digital 3D",
                    "categoria": "Inspección Visual 3D",
                    "subcategoria": f"{hw.get('equipo_modelo_comercial') or hw.get('nombre_cpu') or 'Equipo'}",
                    "solucion": EvaluadorTelemetria.generar_ficha_cpuz_texto(hw) or "Inspección 3D generada.",
                }
                uploaded = bool(CloudGateway.subir_ticket(tid, self._dni, hw, df))
                if uploaded:
                    self._uploaded_tickets.add(tid)
            else:
                # Ticket histórico existente pasado desde Mis Tickets
                uploaded = True

        st = ""
        try:
            st = CloudGateway.obtener_share_token(tid) or self._ticket_share_tokens.get(tid, "")
            if not st and uploaded and self._dni:
                # Si es un ticket antiguo sin token en memoria, rotar/obtener token fresco 72h
                rot = CloudGateway.rotar_share_token(tid, ttl_hours=72)
                if rot.get("ok") and rot.get("share_token"):
                    st = str(rot["share_token"]).strip()
                    self._ticket_share_tokens[tid] = st
        except Exception:
            st = ""

        private_url = f"{WEB_VIEWER_URL}/?ticket={quote(tid)}"
        url = f"{private_url}#st={quote(st)}" if st else private_url
        qr_svg = ""
        qr_data_uri = ""
        qr_png_data_uri = ""
        try:
            import segno  # type: ignore
            qr_obj = segno.make(url)
            qr_svg = qr_obj.svg_inline(scale=4, border=2, dark="#0f172a", light="#ffffff")
            if qr_svg and "xmlns=" not in qr_svg:
                qr_svg = qr_svg.replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" ', 1)
            if qr_svg:
                qr_data_uri = "data:image/svg+xml;base64," + base64.b64encode(qr_svg.encode("utf-8")).decode("ascii")
            qr_png_data_uri = qr_obj.png_data_uri(scale=6, border=2, dark="#0f172a", light="#ffffff")
        except Exception:
            qr_svg = ""
            qr_data_uri = ""
            qr_png_data_uri = ""
        return {
            "ok": True,
            "uploaded": uploaded,
            "ticket_id": tid,
            "url": url,
            "private_url": private_url,
            "has_share_token": bool(st),
            "tipo_equipo": hw.get("tipo_equipo", "desktop"),
            "modelo_comercial": hw.get("equipo_modelo_comercial") or f"{hw.get('mb_fabricante', '')} {hw.get('mb_modelo', '')}".strip(),
            "qr_svg": qr_svg,
            "qr_data_uri": qr_data_uri,
            "qr_png_data_uri": qr_png_data_uri,
        }

    @staticmethod
    def _ventana_webview_viva(win: Any) -> bool:
        """Verifica si una ventana secundaria pywebview sigue realmente abierta en el SO."""
        if win is None:
            return False
        try:
            import webview  # type: ignore
            if win not in list(getattr(webview, "windows", []) or []):
                return False
            native = getattr(win, "native", None)
            if native is None:
                return False
            if getattr(native, "IsDisposed", False):
                return False
            if sys.platform == "win32" and hasattr(native, "Handle"):
                import ctypes
                hwnd = int(native.Handle.ToInt64())
                if not hwnd or not bool(ctypes.windll.user32.IsWindow(ctypes.c_void_p(hwnd))):
                    return False
            return True
        except Exception:
            return False

    def open_twin_3d_window(self, ticket_id: str = "") -> dict:
        """
        Abre el Gemelo Digital 3D en una ventana nativa independiente de Edge WebView2.
        Verifica si la ventana previa sigue realmente viva antes de reusarla; si el usuario
        la cerró, crea una ventana nueva limpiamente las veces que sea necesario.
        """
        info = self.get_twin_3d_url(ticket_id)
        if not info.get("ok") or not info.get("url"):
            return {"ok": False, "error": "No se pudo generar la URL del Gemelo Digital 3D."}
        url = str(info["url"])
        tid = str(info["ticket_id"])
        try:
            import webview  # type: ignore
            win_prev = self._twin_window
            if self._ventana_webview_viva(win_prev):
                try:
                    win_prev.load_url(url)
                    if sys.platform == "win32":
                        native = getattr(win_prev, "native", None)
                        if native is not None and hasattr(native, "Handle"):
                            import ctypes
                            hwnd = ctypes.c_void_p(int(native.Handle.ToInt64()))
                            if ctypes.windll.user32.IsIconic(hwnd):
                                ctypes.windll.user32.ShowWindow(hwnd, 9)  # SW_RESTORE
                            ctypes.windll.user32.SetForegroundWindow(hwnd)
                    return {"ok": True, "reused": True, "ticket_id": tid, "url": url}
                except Exception:
                    self._twin_window = None
            else:
                self._twin_window = None

            new_win = webview.create_window(
                title=f"IndiServ Analytica — Gemelo Digital 3D ({tid})",
                url=url,
                width=1280,
                height=780,
                min_size=(940, 600),
                resizable=True,
                background_color="#090d14",
            )

            def _on_closed():
                if self._twin_window is new_win:
                    self._twin_window = None

            try:
                new_win.events.closed += _on_closed
            except Exception:
                pass

            self._twin_window = new_win
            return {"ok": True, "reused": False, "ticket_id": tid, "url": url}
        except Exception as exc:
            self._twin_window = None
            return {
                "ok": False,
                "fallback_browser": True,
                "ticket_id": tid,
                "url": url,
                "error": f"No se pudo abrir ventana 3D nativa ({exc}).",
            }

    def open_external_url(self, url: str) -> dict:
        raw = str(url or "").strip()
        parsed = urlparse(raw)
        if parsed.scheme != "https":
            return {"ok": False, "error": "Solo se permiten enlaces HTTPS verificados."}
        webbrowser.open(raw)
        return {"ok": True}

    @staticmethod
    def _normalizar_ticket(item: dict) -> dict:
        """Normaliza columnas de Supabase (id_ticket, specs_json, tipo_equipo, fecha_creacion)."""
        row = dict(item or {})
        specs = row.get("specs_json") if isinstance(row.get("specs_json"), dict) else {}
        tid = str(row.get("id_ticket") or row.get("ticket_id") or "").strip()
        row["id_ticket"] = tid
        row["ticket_id"] = tid

        raw_tipo = str(specs.get("tipo_equipo") or row.get("tipo_equipo") or "").strip().lower()
        cpu_placa = f"{row.get('placa_base', '')} {row.get('cpu', '')}".lower()
        if raw_tipo in ("phone", "smartphone", "tablet", "mobile"):
            tipo_lbl = "Teléfono"
        elif raw_tipo == "laptop":
            tipo_lbl = "Laptop"
        elif raw_tipo == "desktop":
            tipo_lbl = "PC"
        elif any(k in cpu_placa for k in ("laptop", "notebook", "lnvnb", "thinkpad", "ideapad", "macbook", "7735hs", "7435hs")):
            tipo_lbl = "Laptop"
        else:
            tipo_lbl = "PC"

        modelo = str(
            specs.get("modelo_comercial")
            or row.get("equipo")
            or row.get("placa_base")
            or row.get("cpu")
            or "Equipo"
        ).strip()
        fecha_raw = str(row.get("fecha_creacion") or "")
        fecha_fmt = fecha_raw[:16].replace("T", " ") if len(fecha_raw) >= 16 else fecha_raw[:10]
        errs = specs.get("errores_detectados") if isinstance(specs.get("errores_detectados"), list) else []

        row["tipo_equipo_label"] = tipo_lbl
        row["modelo_comercial"] = modelo
        row["tipo_evento"] = str(specs.get("tipo_evento") or row.get("categoria") or "Diagnóstico")
        row["fecha_fmt"] = fecha_fmt
        row["fecha_dia"] = fecha_raw[:10] if len(fecha_raw) >= 10 else "Sin fecha"
        row["errores_detectados"] = errs
        row["health_score"] = int(row.get("health_score", 100) or 0)
        return row

    def list_my_tickets(self) -> dict:
        if not self._dni:
            return {"ok": False, "tickets": [], "error": "Inicia sesión para consultar tu historial."}
        filas = CloudGateway.listar_tickets_usuario(self._dni, limite=120)
        normalizadas = [self._normalizar_ticket(x) for x in (filas or []) if isinstance(x, dict)]
        for row in normalizadas:
            tid = str(row.get("id_ticket") or "").strip()
            if tid:
                self._uploaded_tickets.add(tid)
                st = str(row.get("share_token") or "").strip()
                if st:
                    self._ticket_share_tokens[tid] = st
        return _json_safe({"ok": True, "tickets": normalizadas})

    def list_honeytoken_alerts(self) -> dict:
        alertas = CloudGateway.listar_alertas_honeytoken()
        return _json_safe({"ok": True, "alerts": alertas})

    def rotate_ticket_share_token(self, ticket_id: str) -> dict:
        res = CloudGateway.rotar_share_token(str(ticket_id).strip(), ttl_hours=72)
        return _json_safe(res)

    def export_ticket_printable_html(self, item: dict, include_share_token: bool = False) -> dict:
        if not isinstance(item, dict):
            return {"ok": False, "error": "Ticket inválido."}
        raw_tid = str(item.get("id_ticket") or item.get("ticket_id") or "TICKET")
        tid = re.sub(r"[^A-Za-z0-9_\-]", "", raw_tid)[:48] or "TICKET"
        carpeta = Path.home() / "Reportes_IndiServ"
        carpeta.mkdir(parents=True, exist_ok=True)
        out = carpeta / f"Reporte_{tid}.html"

        norm = self._normalizar_ticket(item)
        eq = _html.escape(str(norm.get("modelo_comercial") or "Equipo PC"))
        sc = _html.escape(str(norm.get("health_score", "N/D")))
        cpu = _html.escape(str(norm.get("cpu") or "N/D"))
        ram = _html.escape(str(norm.get("ram") or "N/D"))
        gpu = _html.escape(str(norm.get("gpu") or "N/D"))
        alm = _html.escape(str(norm.get("almacenamiento") or "N/D"))
        diag = _html.escape(str(norm.get("diagnostico") or "Sin hallazgos críticos."))
        sol = _html.escape(str(norm.get("solucion") or "Operación nominal."))

        st = ""
        if include_share_token:
            st = str(norm.get("share_token") or "").strip()
            if not st:
                try:
                    st = CloudGateway.obtener_share_token(tid)
                except Exception:
                    st = ""
        url_3d = f"{WEB_VIEWER_URL}/?ticket={quote(tid)}" + (f"#st={quote(st)}" if st else "")

        uinfo = self._user_info or {}
        is_pro = str(uinfo.get("plan_tier") or "").lower() == "pro"
        img_re = re.compile(r"^data:image/(png|jpeg|webp);base64,[A-Za-z0-9+/=]+$")
        bn_uri = str(uinfo.get("banner_data") or "").strip()
        av_uri = str(uinfo.get("avatar_data") or "").strip()
        banner_html = (
            "<div style='width:100%;height:110px;border-radius:12px;overflow:hidden;margin-bottom:12px;border:1px solid #cbd5e1'>"
            f"<img src='{_html.escape(bn_uri)}' style='width:100%;height:100%;object-fit:cover;display:block'/></div>"
            if img_re.match(bn_uri)
            else ""
        )
        av_html = (
            f"<img src='{_html.escape(av_uri)}' style='width:40px;height:40px;border-radius:999px;object-fit:cover;border:2px solid #cbd5e1'/>"
            if img_re.match(av_uri)
            else ""
        )
        chip = (
            "<span style='background:#f59e0b;color:#fff;font-size:10px;font-weight:700;padding:2px 6px;border-radius:4px;margin-right:6px'>OPERADOR PRO VERIFICADO</span>"
            if is_pro
            else "<span style='background:#0f172a;color:#fff;font-size:10px;font-weight:700;padding:2px 6px;border-radius:4px;margin-right:6px'>OPERADOR TÉCNICO</span>"
        )
        pro_hdr = (
            f"<div style='display:flex;align-items:center;gap:10px;background:{'#fffbeb' if is_pro else '#f8fafc'};"
            f"border:1px solid {'#f59e0b' if is_pro else '#cbd5e1'};border-radius:10px;padding:10px;margin-bottom:14px'>"
            f"{av_html}<div>{chip}<strong>{_html.escape(str(uinfo.get('nickname') or 'Operador IndiServ'))}</strong>"
            + (f"<div style='font-size:11px;color:#475569;margin-top:2px'>{_html.escape(str(uinfo.get('bio')))}</div>" if uinfo.get("bio") else "")
            + "</div></div>"
        )

        qr_box = ""
        try:
            import segno  # type: ignore
            qr_svg = segno.make(url_3d).svg_inline(scale=3, border=1, dark="#0f172a")
            qr_box = (
                "<div style='text-align:center;border:1px solid #cbd5e1;border-radius:10px;padding:6px;flex-shrink:0'>"
                f"{qr_svg}<div style='font-size:9px;color:#475569;font-family:monospace'>Visor 3D QR{' (72 h)' if st else ' (Privado)'}</div></div>"
            )
        except Exception:
            qr_box = ""

        doc = (
            "<!doctype html><html lang='es'><head><meta charset='utf-8'/>"
            f"<title>Reporte {tid} — IndiServ Analytica</title>"
            "<style>body{font-family:Segoe UI,sans-serif;margin:28px;color:#0f172a;font-size:13px}"
            ".hdr{display:flex;justify-content:space-between;align-items:center;gap:16px;border-bottom:2px solid #0f172a;padding-bottom:12px;margin-bottom:14px}"
            ".box{border:1px solid #cbd5e1;border-radius:10px;padding:12px;margin:10px 0;background:#f8fafc}"
            "@media print{button{display:none}}</style></head><body>"
            f"{banner_html}"
            f"<div class='hdr'><div><h1 style='margin:0;font-size:20px'>IndiServ Analytica — Reporte Técnico {tid}</h1>"
            f"<p style='margin:4px 0 0;color:#475569'>Equipo: <strong>{eq}</strong> · Salud Global: <strong>{sc}/100</strong></p></div>{qr_box}</div>"
            f"{pro_hdr}"
            f"<div class='box'><strong>CPU:</strong> {cpu}<br/><strong>RAM:</strong> {ram}<br/>"
            f"<strong>GPU:</strong> {gpu}<br/><strong>Almacenamiento:</strong> {alm}</div>"
            f"<div class='box'><strong>Diagnóstico:</strong> {diag}<br/><br/>"
            f"<strong>Solución / Ficha:</strong><pre style='white-space:pre-wrap;font-family:Consolas,monospace;font-size:12px'>{sol}</pre></div>"
            f"<p>Visor 3D interactivo: <a href='{_html.escape(url_3d)}'>{_html.escape(url_3d)}</a></p>"
            "<button onclick='window.print()'>Imprimir / Guardar PDF</button>"
            "</body></html>"
        )
        _escribir_archivo_privado(out, doc)
        webbrowser.open(out.as_uri())
        return {"ok": True, "path": str(out), "ticket_id": tid}

    def submit_suggestion(self, texto: str) -> dict:
        msg = str(texto or "").strip()
        if len(msg) < 4:
            return {"ok": False, "error": "Escribe una sugerencia de al menos 4 caracteres."}
        t_id = generate_secure_ticket_id(self._dni, "IDEA")
        ok = CloudGateway.subir_sugerencia(t_id, msg)
        return {"ok": bool(ok), "ticket_id": t_id}

    # ── 6. MI CUENTA, PERFIL VIVO, TIENDA Y ESTILOS DE SO (S/ 10.00) ─────────

    def account_get_profile(self) -> dict:
        if not self._session_token:
            return {"ok": False, "error": "Sesión requerida."}
        res = CloudGateway.obtener_perfil_cuenta(self._session_token, self._device_hash)
        if res.get("ok") and isinstance(res.get("user"), dict):
            self._user_info.update(res["user"])
        return _json_safe(res)

    def account_get_store(self) -> dict:
        if not self._session_token:
            return {"ok": False, "error": "Sesión requerida."}
        res = CloudGateway.obtener_catalogo_tienda(self._session_token, self._device_hash)
        if res.get("ok"):
            self._user_info["owned_items"] = list(res.get("owned_items") or [])
            self._user_info["plan_tier"] = str(res.get("plan_tier") or "free")
            self._sincronizar_estilo_con_cuenta()
        return _json_safe({
            **res,
            "native_os": self._native_os,
            "active_theme": self._active_theme,
        })

    def account_update_living_profile(self, payload: dict) -> dict:
        if not self._session_token:
            return {"ok": False, "error": "Sesión requerida."}
        p = payload if isinstance(payload, dict) else {}
        res = CloudGateway.actualizar_perfil_vivo(
            self._session_token,
            self._device_hash,
            nickname=p.get("nickname"),
            bio=p.get("bio"),
            operator_status=p.get("operator_status"),
            public_profile_enabled=p.get("public_profile_enabled"),
            public_slug=p.get("public_slug"),
            equipped_frame=p.get("equipped_frame"),
            equipped_overlay=p.get("equipped_overlay"),
            equipped_theme=p.get("equipped_theme"),
            equipped_badge=p.get("equipped_badge"),
        )
        if res.get("ok") and isinstance(res.get("user"), dict):
            self._user_info.update(res["user"])
        return _json_safe(res)

    def account_pick_and_upload_avatar(self) -> dict:
        if not self._session_token or not self._window:
            return {"ok": False, "error": "Sesión o ventana no disponible."}
        import webview
        files = self._window.create_file_dialog(
            webview.FileDialog.OPEN,
            allow_multiple=False,
            file_types=("Imágenes (*.png;*.jpg;*.jpeg;*.webp)",),
        )
        if not files:
            return {"ok": False, "cancelled": True}
        data_uri = _comprimir_imagen_segura(files[0], (192, 192), 60_000)
        res = CloudGateway.actualizar_avatar(self._session_token, self._device_hash, data_uri)
        if res.get("ok"):
            self._user_info["avatar_data"] = data_uri
        return _json_safe({**res, "avatar_data": data_uri if res.get("ok") else None})

    def account_remove_avatar(self) -> dict:
        if not self._session_token:
            return {"ok": False, "error": "Sesión requerida."}
        res = CloudGateway.actualizar_avatar(self._session_token, self._device_hash, None)
        if res.get("ok"):
            self._user_info["avatar_data"] = None
        return _json_safe(res)

    def account_pick_and_upload_banner(self) -> dict:
        if not self._session_token or not self._window:
            return {"ok": False, "error": "Sesión o ventana no disponible."}
        import webview
        files = self._window.create_file_dialog(
            webview.FileDialog.OPEN,
            allow_multiple=False,
            file_types=("Imágenes (*.png;*.jpg;*.jpeg;*.webp)",),
        )
        if not files:
            return {"ok": False, "cancelled": True}
        data_uri = _comprimir_imagen_segura(files[0], (960, 320), 165_000)
        res = CloudGateway.actualizar_banner(self._session_token, self._device_hash, data_uri)
        if res.get("ok"):
            self._user_info["banner_data"] = data_uri
        return _json_safe({**res, "banner_data": data_uri if res.get("ok") else None})

    def account_remove_banner(self) -> dict:
        if not self._session_token:
            return {"ok": False, "error": "Sesión requerida."}
        res = CloudGateway.actualizar_banner(self._session_token, self._device_hash, None)
        if res.get("ok"):
            self._user_info["banner_data"] = None
        return _json_safe(res)

    def account_buy_item(self, item_id: str) -> dict:
        if not self._session_token:
            return {"ok": False, "error": "Inicia sesión para realizar compras."}
        iid = str(item_id or "").strip()
        if not iid:
            return {"ok": False, "error": "Ítem inválido."}
        res = CloudGateway.crear_checkout_compra(self._session_token, self._device_hash, iid)
        if res.get("ok") and res.get("checkout_url"):
            url = str(res["checkout_url"]).strip()
            if not _es_url_mercadopago_segura(url):
                return {"ok": False, "error": "Enlace de pago bloqueado por lista blanca Mercado Pago."}
            webbrowser.open(url)
            return {"ok": True, "opened": True, "item_id": iid}
        return _json_safe(res)

    def account_redeem_voucher(self, code: str) -> dict:
        if not self._session_token:
            return {"ok": False, "error": "Sesión requerida."}
        res = CloudGateway.canjear_voucher(self._session_token, self._device_hash, str(code or "").strip())
        if res.get("ok"):
            self._sync_store_entitlements_bg()
        return _json_safe(res)

    def account_set_os_theme(self, perfil: str) -> dict:
        """
        Regla estricta de negocio:
        - El estilo nativo del SO actual es siempre gratuito.
        - Cambiar a otro SO exige que os_theme_<perfil> exista en owned_items del servidor (S/ 10.00).
        """
        objetivo = normalizar_perfil_so(perfil)
        owned = self._owned_items()
        if not estilo_so_desbloqueado(objetivo, owned_items=owned):
            return {
                "ok": False,
                "locked": True,
                "item_id": item_id_estilo_so(objetivo),
                "price_label": OS_THEME_PRICE_LABEL,
                "active_theme": self._active_theme,
                "error": f"El estilo {OS_THEMES[objetivo]['spec']['short_name']} requiere compra ({OS_THEME_PRICE_LABEL}).",
            }
        self._active_theme = objetivo
        pref_to_save = "auto" if objetivo == self._native_os else objetivo
        guardar_preferencia_so(pref_to_save)
        return {"ok": True, "active_theme": self._active_theme, "native_os": self._native_os}

    def account_list_devices(self) -> dict:
        if not self._session_token:
            return {"ok": False, "devices": []}
        return _json_safe(CloudGateway.listar_dispositivos_confiables(self._session_token, self._device_hash))

    def account_revoke_device(self, device_id: str) -> dict:
        if not self._session_token:
            return {"ok": False, "error": "Sesión requerida."}
        res = CloudGateway.revocar_dispositivo_confiable(self._session_token, self._device_hash, str(device_id))
        if res.get("ok") and res.get("revoked_current"):
            clear_session_token()
            self._session_token = None
            self._dni = None
            self._user_info = {}
            self._active_theme = self._native_os
        return _json_safe(res)

    def account_change_password_init(self, current_password: str, new_password: str) -> dict:
        if not self._session_token or not self._dni:
            return {"ok": False, "error": "Sesión requerida."}
        return _json_safe(CloudGateway.iniciar_cambio_password(
            self._session_token, self._device_hash, self._device_label,
            self._dni, str(current_password), str(new_password),
        ))

    def account_change_password_verify(self, challenge_id: str, code: str) -> dict:
        if not self._session_token:
            return {"ok": False, "error": "Sesión requerida."}
        return _json_safe(CloudGateway.verificar_cambio_password(
            self._session_token, self._device_hash, str(challenge_id), str(code),
        ))

    def account_delete_init(self, current_password: str, confirm_text: str) -> dict:
        if not self._session_token or not self._dni:
            return {"ok": False, "error": "Sesión requerida."}
        return _json_safe(CloudGateway.iniciar_eliminacion_cuenta(
            self._session_token, self._device_hash, self._device_label,
            self._dni, str(current_password), str(confirm_text),
        ))

    def account_delete_verify(self, challenge_id: str, code: str) -> dict:
        if not self._session_token:
            return {"ok": False, "error": "Sesión requerida."}
        res = CloudGateway.verificar_eliminacion_cuenta(
            self._session_token, self._device_hash, str(challenge_id), str(code),
        )
        if res.get("ok"):
            clear_session_token()
            self._session_token = None
            self._dni = None
            self._user_info = {}
            self._active_theme = self._native_os
        return _json_safe(res)
