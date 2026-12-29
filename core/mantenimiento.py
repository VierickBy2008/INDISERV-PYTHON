"""
core/mantenimiento.py — Limpiador Seguro de Temporales y Benchmark Rápido de Disco.
Seguridad estricta:
- Solo opera dentro de rutas temporales del usuario explícitamente permitidas (whitelist).
- Rechaza symlinks, reparse points y cualquier ruta que escape del prefijo realpath permitido.
- Ignora archivos bloqueados o en uso sin interrumpir ni tocar archivos de sistema.
"""

from __future__ import annotations

import base64
import ctypes
import http.client
import json
import os
import re
import secrets
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


def _obtener_rutas_temporales_permitidas() -> list[Path]:
    """Devuelve únicamente directorios temporales de usuario verificados."""
    candidatos: list[str] = []
    td = tempfile.gettempdir()
    if td:
        candidatos.append(td)
    local_app = os.environ.get("LOCALAPPDATA", "").strip()
    if local_app:
        candidatos.append(os.path.join(local_app, "Temp"))

    unicos: list[Path] = []
    vistos: set[str] = set()
    for raw in candidatos:
        try:
            real = os.path.realpath(raw)
            if not real or not os.path.isdir(real):
                continue
            # Jamás operar sobre raíces de unidad ni Windows/System32
            norm = os.path.normcase(real)
            if len(norm) <= 4 or "\\windows\\" in norm or norm.endswith("\\windows"):
                continue
            if norm not in vistos:
                vistos.add(norm)
                unicos.append(Path(real))
        except OSError:
            continue
    return unicos


def _es_ruta_segura_dentro_de(base: Path, destino: Path) -> bool:
    """Verifica que destino no sea symlink y permanezca estrictamente bajo base."""
    try:
        if os.path.islink(destino):
            return False
        base_real = os.path.normcase(os.path.realpath(str(base)))
        dest_real = os.path.normcase(os.path.realpath(str(destino)))
        if dest_real == base_real:
            return False
        sep = os.sep
        prefix = base_real if base_real.endswith(sep) else base_real + sep
        return dest_real.startswith(prefix)
    except OSError:
        return False


def escanear_temporales_seguros(max_archivos: int = 3000) -> dict:
    """Escanea archivos temporales seguros del usuario (solo lectura)."""
    bases = _obtener_rutas_temporales_permitidas()
    total_bytes = 0
    total_archivos = 0
    rutas_escaneadas: list[str] = []

    for base in bases:
        rutas_escaneadas.append(str(base))
        try:
            for root, dirs, files in os.walk(base, topdown=True, followlinks=False):
                # Filtrar subdirectorios symlink antes de descender
                dirs[:] = [
                    d for d in dirs
                    if not os.path.islink(os.path.join(root, d))
                ]
                for fname in files:
                    if total_archivos >= max_archivos:
                        break
                    fpath = Path(root) / fname
                    if not _es_ruta_segura_dentro_de(base, fpath):
                        continue
                    try:
                        st = fpath.lstat()
                        total_bytes += int(st.st_size)
                        total_archivos += 1
                    except OSError:
                        continue
                if total_archivos >= max_archivos:
                    break
        except OSError:
            continue

    return {
        "ok": True,
        "rutas": rutas_escaneadas,
        "archivos": total_archivos,
        "bytes": total_bytes,
        "mb": round(total_bytes / (1024 * 1024), 2),
    }


def limpiar_temporales_seguros(
    min_edad_seg: int = 300,
    max_archivos: int = 2000,
    rutas_override: list[Path] | None = None,
) -> dict:
    """
    Elimina archivos temporales del usuario con antigüedad >= min_edad_seg.
    Omite symlinks, archivos recientes y archivos bloqueados por otros procesos.
    """
    bases = rutas_override if rutas_override is not None else _obtener_rutas_temporales_permitidas()
    ahora = time.time()
    eliminados = 0
    omitidos = 0
    bytes_liberados = 0

    for base in bases:
        base_path = Path(os.path.realpath(str(base)))
        if not base_path.is_dir():
            continue
        try:
            for root, dirs, files in os.walk(base_path, topdown=True, followlinks=False):
                dirs[:] = [
                    d for d in dirs
                    if not os.path.islink(os.path.join(root, d))
                ]
                for fname in files:
                    if eliminados + omitidos >= max_archivos:
                        break
                    fpath = Path(root) / fname
                    if not _es_ruta_segura_dentro_de(base_path, fpath):
                        omitidos += 1
                        continue
                    try:
                        st = fpath.lstat()
                        if (ahora - float(st.st_mtime)) < min_edad_seg:
                            omitidos += 1
                            continue
                        size = int(st.st_size)
                        os.unlink(fpath)
                        eliminados += 1
                        bytes_liberados += size
                    except OSError:
                        omitidos += 1
                        continue
                if eliminados + omitidos >= max_archivos:
                    break
        except OSError:
            continue

    return {
        "ok": True,
        "eliminados": eliminados,
        "omitidos": omitidos,
        "bytes_liberados": bytes_liberados,
        "mb_liberados": round(bytes_liberados / (1024 * 1024), 2),
    }


def benchmark_disco_rapido(tamano_mb: int = 32, directorio: str | None = None) -> dict:
    """
    Ejecuta una prueba secuencial rápida de escritura + lectura en un archivo temporal
    y garantiza su eliminación inmediata en el bloque finally.
    """
    mb = max(4, min(128, int(tamano_mb or 32)))
    base_dir = directorio or tempfile.gettempdir()
    nombre = f"indiserv_bench_{secrets.token_hex(6)}.tmp"
    ruta = os.path.join(base_dir, nombre)
    bloque = secrets.token_bytes(1024 * 1024)  # 1 MB no compresible

    try:
        t0 = time.perf_counter()
        with open(ruta, "wb", buffering=0) as f:
            for _ in range(mb):
                f.write(bloque)
            f.flush()
            try:
                os.fsync(f.fileno())
            except OSError:
                pass
        t_write = max(0.001, time.perf_counter() - t0)

        t1 = time.perf_counter()
        leidos = 0
        with open(ruta, "rb", buffering=0) as f:
            while True:
                chunk = f.read(1024 * 1024)
                if not chunk:
                    break
                leidos += len(chunk)
        t_read = max(0.001, time.perf_counter() - t1)

        write_mbs = round(mb / t_write, 1)
        read_mbs = round((leidos / (1024 * 1024)) / t_read, 1)

        if write_mbs >= 800:
            perfil = "NVMe Gen3/Gen4 de alto rendimiento"
        elif write_mbs >= 250:
            perfil = "SSD SATA / NVMe estándar"
        elif write_mbs >= 90:
            perfil = "HDD rápido o SSD saturado"
        else:
            perfil = "Disco lento (HDD o unidad con cuello de botella)"

        return {
            "ok": True,
            "tamano_mb": mb,
            "write_mb_s": write_mbs,
            "read_mb_s": read_mbs,
            "perfil": perfil,
            "ruta_limpia": True,
        }
    except OSError as exc:
        return {"ok": False, "error": f"No se pudo completar el benchmark de disco: {exc}"}
    finally:
        try:
            if os.path.exists(ruta):
                os.unlink(ruta)
        except OSError:
            pass


def benchmark_internet_rapido(on_progreso=None, on_sample=None, cancel_event=None) -> dict:
    """
    Motor de medición de velocidad de internet estilo Ookla (multi-hilo, 100% en memoria):
    - Obtiene metadatos del enlace (ISP, ciudad, nodo Cloudflare).
    - Mide ping (mediana), jitter y pérdida de paquetes con 8 muestras sobre TLS keep-alive.
    - Mide bajada con 6 flujos HTTPS paralelos sostenidos durante 7.5 s (descartando 1.0 s de slow-start TCP).
    - Mide subida con 4 flujos HTTPS paralelos sostenidos durante 6.5 s (confirmados por servidor).
    Emite muestras en vivo vía `on_sample(dict)` cada ~120 ms para animar un velocímetro.
    """
    def _notify(msg: str) -> None:
        if callable(on_progreso):
            try:
                on_progreso(msg)
            except Exception:
                pass

    def _emit(payload: dict) -> None:
        if callable(on_sample):
            try:
                on_sample(payload)
            except Exception:
                pass

    def _cancelled() -> bool:
        return bool(cancel_event is not None and cancel_event.is_set())

    try:
        import certifi  # type: ignore
        ctx = ssl.create_default_context(cafile=certifi.where())
    except Exception:
        ctx = ssl.create_default_context()

    host = "speed.cloudflare.com"
    ua = "IndiServ-Analytica/2.1"
    hdrs_base = {"User-Agent": ua, "Cache-Control": "no-cache", "Connection": "keep-alive"}

    # 0. Metadatos del ISP y nodo cercano (no bloqueante si falla)
    isp_name = ""
    server_label = "Cloudflare Edge"
    _notify("Detectando servidor más cercano…")
    _emit({"phase": "ping", "mbps": 0.0, "progress": 0.02})
    try:
        conn_m = http.client.HTTPSConnection(host, 443, timeout=4, context=ctx)
        try:
            conn_m.request("GET", "/meta", headers=hdrs_base)
            resp_m = conn_m.getresponse()
            raw_m = resp_m.read(16384)
            if resp_m.status == 200 and raw_m:
                meta = json.loads(raw_m.decode("utf-8", errors="ignore"))
                isp_name = str(meta.get("asOrganization") or "").strip()
                city = str(meta.get("city") or "").strip()
                colo = str(meta.get("colo") or "").strip()
                if city and colo:
                    server_label = f"Cloudflare {city} ({colo})"
                elif colo:
                    server_label = f"Cloudflare ({colo})"
        finally:
            conn_m.close()
    except Exception:
        pass

    if _cancelled():
        return {"ok": False, "aborted": True}

    # 1. Calentamiento TLS + 8 muestras de latencia sobre conexión persistente (Ping, Jitter y Pérdida)
    _notify("Midiendo ping y jitter…")
    rtts: list[float] = []
    fallos = 0
    total_probes = 8
    conn = http.client.HTTPSConnection(host, 443, timeout=6, context=ctx)
    try:
        for _ in range(2):
            try:
                conn.request("GET", f"/__down?bytes=0&t={secrets.token_hex(4)}", headers=hdrs_base)
                conn.getresponse().read()
            except Exception:
                conn.close()
                conn = http.client.HTTPSConnection(host, 443, timeout=6, context=ctx)

        for idx in range(total_probes):
            if _cancelled():
                return {"ok": False, "aborted": True}
            t0 = time.perf_counter()
            try:
                conn.request("GET", f"/__down?bytes=0&t={secrets.token_hex(4)}", headers=hdrs_base)
                conn.getresponse().read()
                rtts.append((time.perf_counter() - t0) * 1000.0)
            except Exception:
                fallos += 1
                try:
                    conn.close()
                except Exception:
                    pass
                conn = http.client.HTTPSConnection(host, 443, timeout=6, context=ctx)
            _emit({
                "phase": "ping",
                "mbps": 0.0,
                "progress": 0.05 + 0.10 * ((idx + 1) / total_probes),
                "ping_ms": round(sorted(rtts)[len(rtts) // 2], 1) if rtts else 0.0,
                "isp": isp_name,
                "server": server_label,
            })
    finally:
        try:
            conn.close()
        except Exception:
            pass

    if not rtts:
        return {"ok": False, "error": "Sin respuesta de internet. Verifica tu conexión Wi-Fi o Ethernet."}

    rtts_sorted = sorted(rtts)
    mid = len(rtts_sorted) // 2
    ping_ms = round(
        rtts_sorted[mid] if len(rtts_sorted) % 2 == 1 else (rtts_sorted[mid - 1] + rtts_sorted[mid]) / 2.0,
        1,
    )
    if len(rtts) >= 2:
        diffs = [abs(rtts[i] - rtts[i - 1]) for i in range(1, len(rtts))]
        jitter_ms = round(sum(diffs) / len(diffs), 1)
    else:
        jitter_ms = 0.0
    loss_pct = round((fallos / total_probes) * 100.0, 1)

    # 2. Bajada multi-flujo (8 conexiones HTTPS paralelas, 8.0 s sostenidos, descarte 1.5 s slow-start)
    _notify("Midiendo velocidad de bajada (8 flujos paralelos)…")
    dl_duration = 8.0
    warmup_sec = 1.5
    dl_streams = 8
    dl_lock = threading.Lock()
    dl_total_bytes = 0
    dl_stop = threading.Event()

    def _dl_worker() -> None:
        nonlocal dl_total_bytes
        c = http.client.HTTPSConnection(host, 443, timeout=10, context=ctx)
        try:
            while not dl_stop.is_set() and not _cancelled():
                try:
                    c.request("GET", f"/__down?bytes=25000000&t={secrets.token_hex(4)}", headers=hdrs_base)
                    resp = c.getresponse()
                    while not dl_stop.is_set() and not _cancelled():
                        chunk = resp.read(131072)
                        if not chunk:
                            break
                        with dl_lock:
                            dl_total_bytes += len(chunk)
                    if dl_stop.is_set() or _cancelled():
                        break
                except Exception:
                    try:
                        c.close()
                    except Exception:
                        pass
                    if dl_stop.is_set() or _cancelled():
                        break
                    c = http.client.HTTPSConnection(host, 443, timeout=10, context=ctx)
        finally:
            try:
                c.close()
            except Exception:
                pass

    t_dl_start = time.perf_counter()
    dl_history: list[tuple[float, int]] = [(0.0, 0)]
    dl_bytes_at_warmup: int | None = None
    dl_t_at_warmup: float | None = None

    with ThreadPoolExecutor(max_workers=dl_streams) as pool:
        futs = [pool.submit(_dl_worker) for _ in range(dl_streams)]
        while True:
            time.sleep(0.12)
            now_rel = time.perf_counter() - t_dl_start
            with dl_lock:
                cur_b = dl_total_bytes
            dl_history.append((now_rel, cur_b))
            if dl_bytes_at_warmup is None and now_rel >= warmup_sec:
                dl_bytes_at_warmup = cur_b
                dl_t_at_warmup = now_rel

            # Ventana deslizante de 0.7 s para lectura en tiempo real
            win_t, win_b = dl_history[0]
            for ht, hb in reversed(dl_history):
                if now_rel - ht >= 0.7:
                    win_t, win_b = ht, hb
                    break
            dt_win = max(0.05, now_rel - win_t)
            live_mbps = round(((cur_b - win_b) * 8.0) / (dt_win * 1_000_000.0), 2)
            _emit({
                "phase": "download",
                "mbps": live_mbps,
                "progress": 0.15 + 0.45 * min(1.0, now_rel / dl_duration),
                "ping_ms": ping_ms,
                "jitter_ms": jitter_ms,
                "loss_pct": loss_pct,
                "isp": isp_name,
                "server": server_label,
            })
            if now_rel >= dl_duration or _cancelled():
                dl_stop.set()
                break
        for f in futs:
            f.cancel()

    if _cancelled():
        return {"ok": False, "aborted": True}

    t_dl_end = time.perf_counter() - t_dl_start
    with dl_lock:
        final_dl_bytes = dl_total_bytes
    if final_dl_bytes <= 0:
        return {"ok": False, "error": "No se pudo completar la medición de bajada."}
    if dl_bytes_at_warmup is not None and dl_t_at_warmup is not None and (t_dl_end - dl_t_at_warmup) >= 1.5:
        dl_mbps = round(((final_dl_bytes - dl_bytes_at_warmup) * 8.0) / ((t_dl_end - dl_t_at_warmup) * 1_000_000.0), 2)
    else:
        dl_mbps = round((final_dl_bytes * 8.0) / (max(0.1, t_dl_end) * 1_000_000.0), 2)

    # 3. Subida multi-flujo (4 conexiones HTTPS paralelas, 6.5 s sostenidos, confirmados por servidor)
    _notify("Midiendo velocidad de subida (4 flujos paralelos)…")
    up_duration = 6.5
    up_streams = 4
    up_chunk_size = 1024 * 1024  # 1 MB por POST -> ~35 req/s a 300 Mbps
    payload_up = secrets.token_bytes(up_chunk_size)
    up_hdrs = {
        "User-Agent": ua,
        "Content-Type": "application/octet-stream",
        "Cache-Control": "no-cache",
        "Connection": "keep-alive",
    }
    up_lock = threading.Lock()
    up_total_bytes = 0
    up_stop = threading.Event()

    def _up_worker() -> None:
        nonlocal up_total_bytes
        c = http.client.HTTPSConnection(host, 443, timeout=12, context=ctx)
        try:
            while not up_stop.is_set() and not _cancelled():
                try:
                    c.request("POST", f"/__up?t={secrets.token_hex(4)}", body=payload_up, headers=up_hdrs)
                    resp = c.getresponse()
                    resp.read()
                    if 200 <= resp.status < 300:
                        with up_lock:
                            up_total_bytes += up_chunk_size
                except Exception:
                    try:
                        c.close()
                    except Exception:
                        pass
                    if up_stop.is_set() or _cancelled():
                        break
                    c = http.client.HTTPSConnection(host, 443, timeout=12, context=ctx)
        finally:
            try:
                c.close()
            except Exception:
                pass

    t_up_start = time.perf_counter()
    up_history: list[tuple[float, int]] = [(0.0, 0)]
    up_bytes_at_warmup: int | None = None
    up_t_at_warmup: float | None = None

    with ThreadPoolExecutor(max_workers=up_streams) as pool:
        futs = [pool.submit(_up_worker) for _ in range(up_streams)]
        while True:
            time.sleep(0.12)
            now_rel = time.perf_counter() - t_up_start
            with up_lock:
                cur_b = up_total_bytes
            up_history.append((now_rel, cur_b))
            if up_bytes_at_warmup is None and now_rel >= warmup_sec:
                up_bytes_at_warmup = cur_b
                up_t_at_warmup = now_rel

            win_t, win_b = up_history[0]
            for ht, hb in reversed(up_history):
                if now_rel - ht >= 0.9:
                    win_t, win_b = ht, hb
                    break
            dt_win = max(0.05, now_rel - win_t)
            live_mbps = round(((cur_b - win_b) * 8.0) / (dt_win * 1_000_000.0), 2)
            _emit({
                "phase": "upload",
                "mbps": live_mbps,
                "progress": 0.60 + 0.40 * min(1.0, now_rel / up_duration),
                "ping_ms": ping_ms,
                "jitter_ms": jitter_ms,
                "loss_pct": loss_pct,
                "download_mbps": dl_mbps,
                "isp": isp_name,
                "server": server_label,
            })
            if now_rel >= up_duration or _cancelled():
                up_stop.set()
                break
        for f in futs:
            f.cancel()

    if _cancelled():
        return {"ok": False, "aborted": True}

    t_up_end = time.perf_counter() - t_up_start
    with up_lock:
        final_up_bytes = up_total_bytes
    if up_bytes_at_warmup is not None and up_t_at_warmup is not None and (t_up_end - up_t_at_warmup) >= 1.5 and final_up_bytes > up_bytes_at_warmup:
        up_mbps = round(((final_up_bytes - up_bytes_at_warmup) * 8.0) / ((t_up_end - up_t_at_warmup) * 1_000_000.0), 2)
    else:
        up_mbps = round((final_up_bytes * 8.0) / (max(0.1, t_up_end) * 1_000_000.0), 2)

    if dl_mbps >= 100 and ping_ms <= 50 and jitter_ms <= 15 and loss_pct == 0:
        perfil = "Excelente (Fibra · 4K · Gaming competitivo)"
        nivel = "ok"
    elif dl_mbps >= 25 and ping_ms <= 90 and loss_pct <= 5:
        perfil = "Buena (Streaming HD · Videollamadas estables)"
        nivel = "ok"
    elif jitter_ms > 25 or loss_pct > 5:
        perfil = "Inestable (Jitter alto o pérdida de paquetes)"
        nivel = "warn"
    else:
        perfil = "Conexión lenta o congestionada"
        nivel = "warn"

    return {
        "ok": True,
        "ping_ms": ping_ms,
        "jitter_ms": jitter_ms,
        "loss_pct": loss_pct,
        "download_mbps": dl_mbps,
        "upload_mbps": up_mbps,
        "perfil": perfil,
        "nivel": nivel,
        "isp": isp_name,
        "server": server_label,
    }


def detectar_entorno_bios(hw: dict | None = None) -> dict:
    """
    Detecta el tipo de firmware (UEFI vs Legacy), fabricante de placa base,
    estado de virtualización (VT-x / AMD-V) y la ruta exacta del menú BIOS.
    """
    hw = hw or {}
    firmware = "Desconocido"
    es_uefi = False
    if sys.platform == "win32":
        try:
            fw_val = ctypes.c_uint(0)
            ok = ctypes.windll.kernel32.GetFirmwareType(ctypes.byref(fw_val))
            if ok:
                if fw_val.value == 2:
                    firmware = "UEFI"
                    es_uefi = True
                elif fw_val.value == 1:
                    firmware = "BIOS Legacy (MBR)"
                    es_uefi = False
        except Exception:
            pass
        if firmware == "Desconocido":
            env_fw = str(os.environ.get("firmware_type", "")).strip().upper()
            if env_fw == "UEFI":
                firmware = "UEFI"
                es_uefi = True
            elif env_fw:
                firmware = "BIOS Legacy (MBR)"

    cpu_txt = f"{hw.get('cpu_nombre', '')} {hw.get('cpu', '')} {hw.get('cpu_fabricante', '')}".upper()
    cpu_vendor = "AMD" if ("AMD" in cpu_txt or "RYZEN" in cpu_txt) else ("Intel" if ("INTEL" in cpu_txt or "CORE" in cpu_txt) else "Desconocido")

    mb_raw = str(hw.get("mb_fabricante") or hw.get("fabricante") or hw.get("placa_base") or "Genérica").strip()
    mb_up = mb_raw.upper()

    if "ASUS" in mb_up:
        tecla = "F2 o Supr (Del)"
        ruta_virt = "Advanced → CPU Configuration → SVM Mode → Enabled" if cpu_vendor == "AMD" else "Advanced → CPU Configuration → Intel (VMX) Virtualization Technology → Enabled"
        ruta_xmp = "Ai Tweaker → Ai Overclock Tuner → DOCP / EXPO / XMP"
    elif "MSI" in mb_up or "MICRO-STAR" in mb_up:
        tecla = "Supr (Del)"
        ruta_virt = "OC → CPU Features → SVM Mode → Enabled" if cpu_vendor == "AMD" else "OC → CPU Features → Intel Virtualization Tech → Enabled"
        ruta_xmp = "OC → A-XMP / EXPO → Profile 1"
    elif "GIGABYTE" in mb_up or "AORUS" in mb_up:
        tecla = "Supr (Del)"
        ruta_virt = "Tweaker / M.I.T. → Advanced CPU Settings → SVM Mode → Enabled" if cpu_vendor == "AMD" else "Tweaker / M.I.T. → Advanced CPU Settings → Intel Virtualization Technology → Enabled"
        ruta_xmp = "Tweaker → Extreme Memory Profile (X.M.P. / EXPO) → Profile 1"
    elif "ASROCK" in mb_up:
        tecla = "F2 o Supr (Del)"
        ruta_virt = "Advanced → CPU Configuration → SVM Mode → Enabled" if cpu_vendor == "AMD" else "Advanced → CPU Configuration → Intel Virtualization Technology → Enabled"
        ruta_xmp = "OC Tweaker → DRAM Profile Configuration → XMP / EXPO"
    elif "LENOVO" in mb_up:
        tecla = "F2 (o Fn+F2 / botón Novo)"
        ruta_virt = "Configuration → AMD V Technology → Enabled" if cpu_vendor == "AMD" else "Configuration → Intel Virtual Technology → Enabled"
        ruta_xmp = "No suele exponer XMP en laptops estándar (perfil JEDEC automático)"
    elif "HP" in mb_up or "HEWLETT" in mb_up:
        tecla = "F10 (o Esc → F10)"
        ruta_virt = "System Configuration → Virtualization Technology (VTx / AMD-V) → Enabled"
        ruta_xmp = "Performance / Memory → XMP Profile (solo modelos OMEN/Workstation)"
    elif "DELL" in mb_up:
        tecla = "F2"
        ruta_virt = "Virtualization Support → Virtualization → Enable Intel Virtualization / AMD-V"
        ruta_xmp = "Performance → XMP Memory (solo modelos Alienware/XPS compatibles)"
    elif "ACER" in mb_up:
        tecla = "F2"
        ruta_virt = "Main / Advanced → AMD-V / Intel VTX → Enabled"
        ruta_xmp = "Perfil automático (XMP solo en desktops Predator)"
    else:
        tecla = "Supr (Del) o F2"
        ruta_virt = "Advanced → CPU Configuration → SVM Mode (AMD) / Intel Virtualization Technology (Intel)"
        ruta_xmp = "Overclocking / Memory → XMP / DOCP / EXPO → Profile 1"

    virt_raw = hw.get("cpu_virtualizacion")
    if virt_raw is True:
        estado_virt = "Activa en BIOS"
    elif virt_raw is False:
        estado_virt = "Desactivada en BIOS"
    else:
        estado_virt = "No reportada por WMI"

    return {
        "firmware": firmware,
        "es_uefi": es_uefi,
        "soporta_salto_uefi": bool(es_uefi and sys.platform == "win32"),
        "cpu_vendor": cpu_vendor,
        "mb_vendor": mb_raw,
        "bios_version": str(hw.get("bios_version") or "?"),
        "estado_virt": estado_virt,
        "virt_activa": virt_raw is True,
        "tecla_bios": tecla,
        "ruta_virt": ruta_virt,
        "ruta_xmp": ruta_xmp,
    }


def obtener_advertencias_bios(guia: dict) -> list[dict]:
    """
    Devuelve 3 advertencias fundamentadas, claras y progresivas que el usuario debe
    leer y confirmar antes de reiniciar directamente hacia el firmware BIOS/UEFI.
    """
    ruta_v = guia.get("ruta_virt", "Advanced → CPU Configuration → Virtualization")
    mb = guia.get("mb_vendor", "tu placa base")
    return [
        {
            "paso": 1,
            "total": 3,
            "titulo": "Advertencia 1 de 3 · Estabilidad del Hardware y Arranque",
            "resumen": "La BIOS/UEFI controla directamente el hardware antes de que cargue Windows.",
            "fundamento": (
                f"Activar únicamente la virtualización ({ruta_v}) es una operación segura. "
                "Sin embargo, tocar parámetros ajenos —como voltajes del procesador, frecuencias manuales, "
                "orden de arranque o modo de almacenamiento (AHCI / RAID / VMD)— puede provocar pantallas azules "
                "o impedir que Windows arranque.\n\n"
                f"Regla de oro para tu placa ({mb}): cambia SOLO la opción que necesitas y no modifiques "
                "ningún otro menú. Si entras a un ajuste que no reconoces, presiona Esc y elige "
                "«Discard Changes & Exit» (Descartar cambios)."
            ),
            "boton": "Entiendo el riesgo (1/3) → Siguiente",
        },
        {
            "paso": 2,
            "total": 3,
            "titulo": "Advertencia 2 de 3 · Cierra tu Trabajo y Asegura la Energía",
            "resumen": "El equipo se reiniciará de inmediato y un corte de luz al guardar puede dañar el ajuste.",
            "fundamento": (
                "Al confirmar el último paso, IndiServ ejecutará el comando oficial de Windows "
                "«shutdown /r /fw /t 0», que cierra el sistema inmediatamente sin esperar a que guardes "
                "archivos abiertos en Word, navegador, IDE o juegos.\n\n"
                "Además, si estás en laptop, conecta el cargador antes de entrar: un apagón repentino "
                "justo al guardar cambios en la memoria CMOS/NVRAM de la BIOS puede corromper la configuración "
                "de arranque y obligar a resetear la placa."
            ),
            "boton": "Ya guardé todo y tengo energía (2/3) → Siguiente",
        },
        {
            "paso": 3,
            "total": 3,
            "titulo": "Advertencia 3 de 3 · Cómo Navegar, Guardar y Recuperarte si Algo Falla",
            "resumen": "Dentro de la BIOS el teclado manda, F10 guarda, y siempre existe vuelta atrás.",
            "fundamento": (
                "1) Navegación: en muchas BIOS el mouse no responde; usa las flechas, Enter para elegir y Esc para volver.\n"
                f"2) Ruta objetivo: {ruta_v}\n"
                "3) Guardar y salir: al terminar presiona F10 → «Save Changes & Exit» (Guardar y salir) y Windows iniciará normalmente.\n"
                "4) Plan de rescate: si por error moviste otra opción y el equipo no arranca bien, vuelve a entrar a la BIOS "
                "y elige «Load Optimized Defaults» (Cargar valores de fábrica) para restaurar todo a un estado seguro.\n\n"
                "Al pulsar el botón final, Windows te mostrará la ventana oficial de Administrador (UAC) y reiniciará directo a la BIOS."
            ),
            "boton": "✅ Entiendo las 3 advertencias — Reiniciar directo a BIOS",
        },
    ]


def _resolver_ejecutable_system32(nombre_exe: str) -> str | None:
    """
    Resuelve la ruta absoluta de un binario oficial dentro de %SystemRoot%\\System32
    y falla cerrado (None) si no existe, impidiendo Binary Planting al elevar UAC.
    """
    sys_root = os.environ.get("SystemRoot") or r"C:\Windows"
    low = str(nombre_exe or "").strip().lower()
    if low == "powershell.exe":
        cand = os.path.join(sys_root, "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
    else:
        cand = os.path.join(sys_root, "System32", nombre_exe)
    try:
        real = os.path.realpath(cand)
        sys32_real = os.path.normcase(os.path.realpath(os.path.join(sys_root, "System32")))
        prefix = sys32_real if sys32_real.endswith(os.sep) else sys32_real + os.sep
        if os.path.isfile(real) and os.path.normcase(real).startswith(prefix):
            return real
    except OSError:
        pass
    return None


def reiniciar_a_bios_uefi() -> dict:
    """
    Solicita elevación UAC puntual en Windows y ejecuta `shutdown /r /fw /t 0`
    usando la ruta absoluta verificada en System32 para reiniciar al menú UEFI.
    """
    if sys.platform != "win32":
        return {"ok": False, "error": "El salto automático a BIOS/UEFI solo está disponible en Windows."}
    shutdown_exe = _resolver_ejecutable_system32("shutdown.exe")
    if not shutdown_exe:
        return {"ok": False, "error": "No se encontró shutdown.exe verificado en System32."}
    try:
        rc = int(ctypes.windll.shell32.ShellExecuteW(None, "runas", shutdown_exe, "/r /fw /t 0", None, 1))
        if rc > 32:
            return {"ok": True}
        if rc == 5:
            return {"ok": False, "error": "Permiso de Administrador cancelado por el usuario (UAC)."}
        return {"ok": False, "error": f"Windows no pudo programar el salto a UEFI (código {rc})."}
    except Exception as exc:
        return {"ok": False, "error": f"No se pudo invocar shutdown /r /fw: {exc}"}


def activar_virtualizacion_windows() -> dict:
    """
    Solicita elevación UAC puntual y habilita en Windows la Plataforma de Máquina Virtual
    (VirtualMachinePlatform) y WSL mediante DISM usando rutas absolutas en System32
    y PowerShell -EncodedCommand (inmune a Binary Planting e inyección de comillas).
    """
    if sys.platform != "win32":
        return {"ok": False, "error": "Esta acción solo está disponible en Windows."}
    ps_exe = _resolver_ejecutable_system32("powershell.exe")
    dism_exe = _resolver_ejecutable_system32("dism.exe")
    if not ps_exe or not dism_exe:
        return {"ok": False, "error": "No se encontraron powershell.exe o dism.exe verificados en System32."}
    try:
        dism_ps = dism_exe.replace("'", "''")
        script = (
            "Write-Host 'Habilitando VirtualMachinePlatform y WSL en Windows...' -ForegroundColor Cyan; "
            f"& '{dism_ps}' /online /enable-feature /featurename:VirtualMachinePlatform /all /norestart; "
            f"& '{dism_ps}' /online /enable-feature /featurename:Microsoft-Windows-Subsystem-Linux /all /norestart; "
            "Write-Host ''; Write-Host 'Listo. Reinicia Windows para aplicar los cambios.' -ForegroundColor Green; "
            "Read-Host 'Presiona Enter para cerrar'"
        )
        b64 = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
        params = f"-NoProfile -ExecutionPolicy Bypass -EncodedCommand {b64}"
        rc = int(ctypes.windll.shell32.ShellExecuteW(None, "runas", ps_exe, params, None, 1))
        if rc > 32:
            return {"ok": True}
        if rc == 5:
            return {"ok": False, "error": "Permiso de Administrador cancelado por el usuario (UAC)."}
        return {"ok": False, "error": f"No se pudo abrir la consola elevada de Windows (código {rc})."}
    except Exception as exc:
        return {"ok": False, "error": f"Error al ejecutar DISM: {exc}"}


# ── ASISTENTE SEGURO DE PARTICIONES (WINDOWS — SYSTEM32 + ENCODEDCOMMAND) ────

_PART_LABEL_RE = re.compile(r"^[A-Za-z0-9 _\-]{1,32}$")


def _validar_parametros_particion(
    modo: str,
    drive_letter: str = "",
    disk_number: int | None = None,
    size_gb: float = 0.0,
    new_letter: str = "",
    label: str = "Datos",
    fs: str = "NTFS",
    used_letters: set[str] | None = None,
    format_mode: str = "quick",
) -> dict:
    """Valida estrictamente todos los parámetros antes de construir el script PowerShell."""
    modo_clean = str(modo or "").strip().lower()
    if modo_clean not in ("shrink", "unallocated"):
        return {"ok": False, "error": "Modo de partición inválido (use 'shrink' o 'unallocated')."}

    try:
        sz = round(float(size_gb), 2)
    except (TypeError, ValueError):
        return {"ok": False, "error": "El tamaño en GB debe ser un número válido."}
    if sz < 1.0 or sz > 65536.0:
        return {"ok": False, "error": "El tamaño de la nueva partición debe estar entre 1 GB y 65536 GB."}

    dl_clean = str(drive_letter or "").strip().upper().rstrip(":\\/")
    if modo_clean == "shrink":
        if not re.fullmatch(r"[A-Z]", dl_clean):
            return {"ok": False, "error": "Selecciona una unidad de origen válida (ej. C, D)."}
    else:
        dl_clean = ""

    dn_clean: int | None = None
    if modo_clean == "unallocated":
        try:
            dn_clean = int(disk_number if disk_number is not None else -1)
        except (TypeError, ValueError):
            return {"ok": False, "error": "Número de disco inválido."}
        if dn_clean < 0 or dn_clean > 64:
            return {"ok": False, "error": "Número de disco fuera de rango (0–64)."}

    nl_clean = str(new_letter or "").strip().upper().rstrip(":\\/")
    if nl_clean in ("", "AUTO"):
        nl_clean = ""
    else:
        if not re.fullmatch(r"[D-Z]", nl_clean):
            return {"ok": False, "error": "La nueva letra debe estar entre D y Z (o Automática)."}
        if dl_clean and nl_clean == dl_clean:
            return {"ok": False, "error": "La nueva letra no puede coincidir con la unidad de origen."}
        if used_letters and nl_clean in {x.upper() for x in used_letters}:
            return {"ok": False, "error": f"La letra {nl_clean}: ya está en uso por otro volumen."}

    lbl_raw = str(label or "Datos").strip() or "Datos"
    if not _PART_LABEL_RE.fullmatch(lbl_raw):
        return {
            "ok": False,
            "error": "El nombre de la partición solo admite letras, números, espacios, guiones y _ (máx. 32).",
        }

    fs_clean = str(fs or "NTFS").strip().upper()
    if fs_clean == "EXFAT":
        fs_clean = "exFAT"
    elif fs_clean != "NTFS":
        return {"ok": False, "error": "Sistema de archivos inválido (use NTFS o exFAT)."}

    fmode = str(format_mode or "quick").strip().lower()
    if fmode not in ("quick", "full"):
        return {"ok": False, "error": "Tipo de formateo inválido (use 'quick' o 'full')."}

    return {
        "ok": True,
        "modo": modo_clean,
        "drive_letter": dl_clean,
        "disk_number": dn_clean,
        "size_gb": sz,
        "new_letter": nl_clean,
        "label": lbl_raw,
        "fs": fs_clean,
        "format_mode": fmode,
    }


def _validar_parametros_formateo(
    drive_letter: str,
    label: str = "Datos",
    fs: str = "NTFS",
    format_mode: str = "quick",
    confirm_text: str = "",
) -> dict:
    """Valida estrictamente un formateo de volumen secundario/USB con triple candado."""
    dl_clean = str(drive_letter or "").strip().upper().rstrip(":\\/")
    if not re.fullmatch(r"[A-Z]", dl_clean):
        return {"ok": False, "error": "Selecciona una letra de unidad válida."}
    if dl_clean in ("A", "B", "C"):
        return {
            "ok": False,
            "error": f"Por seguridad, la unidad {dl_clean}: está bloqueada y no se puede formatear desde aquí.",
        }

    expected = f"FORMATEAR {dl_clean}:"
    if str(confirm_text or "").strip().upper() != expected:
        return {"ok": False, "error": f"Escribe exactamente '{expected}' para confirmar el formateo."}

    lbl_raw = str(label or "Datos").strip() or "Datos"
    if not _PART_LABEL_RE.fullmatch(lbl_raw):
        return {
            "ok": False,
            "error": "El nombre solo admite letras, números, espacios, guiones y _ (máx. 32).",
        }

    fs_up = str(fs or "NTFS").strip().upper()
    if fs_up == "EXFAT":
        fs_clean = "exFAT"
    elif fs_up in ("NTFS", "FAT32"):
        fs_clean = fs_up
    else:
        return {"ok": False, "error": "Sistema de archivos inválido (use NTFS, exFAT o FAT32)."}

    fmode = str(format_mode or "quick").strip().lower()
    if fmode not in ("quick", "full"):
        return {"ok": False, "error": "Tipo de formateo inválido (use 'quick' o 'full')."}

    return {
        "ok": True,
        "drive_letter": dl_clean,
        "label": lbl_raw,
        "fs": fs_clean,
        "format_mode": fmode,
    }


def _as_list(val) -> list:
    if val is None:
        return []
    return val if isinstance(val, list) else [val]


def obtener_esquema_discos_particiones() -> dict:
    """
    Lee el mapa real de discos, particiones, volúmenes y espacio sin asignar en Windows
    (100 % solo lectura, sin requerir elevación UAC).
    """
    if sys.platform != "win32":
        return {
            "ok": False,
            "supported": False,
            "disks": [],
            "used_letters": [],
            "free_letters": [],
            "error": "El asistente de particiones nativo solo está disponible en Windows.",
        }
    ps_exe = _resolver_ejecutable_system32("powershell.exe")
    if not ps_exe:
        return {
            "ok": False,
            "supported": False,
            "disks": [],
            "used_letters": [],
            "free_letters": [],
            "error": "No se encontró powershell.exe verificado en System32.",
        }

    script = (
        "$ProgressPreference = 'SilentlyContinue'\n"
        "$ErrorActionPreference = 'Stop'\n"
        "$disks = @(Get-Disk | Sort-Object Number | Select-Object Number, FriendlyName, Size, AllocatedSize, LargestFreeExtent, PartitionStyle, BusType, IsBoot, IsSystem)\n"
        "$pds = @(try { Get-PhysicalDisk | Select-Object DeviceId, MediaType, BusType } catch { @() })\n"
        "$parts = @(Get-Partition | Sort-Object DiskNumber, PartitionNumber | Select-Object DiskNumber, PartitionNumber, DriveLetter, Size, Type, IsActive, IsBoot, IsSystem)\n"
        "$vols = @(Get-Volume | Where-Object { $_.DriveLetter } | Select-Object DriveLetter, DriveType, FileSystemLabel, FileSystem, Size, SizeRemaining, HealthStatus)\n"
        "[PSCustomObject]@{ disks=$disks; pds=$pds; partitions=$parts; volumes=$vols } | ConvertTo-Json -Depth 4 -Compress\n"
    )
    b64 = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    try:
        proc = subprocess.run(
            [ps_exe, "-NoProfile", "-NonInteractive", "-EncodedCommand", b64],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=12,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if proc.returncode != 0 or not proc.stdout.strip():
            return {
                "ok": False,
                "supported": True,
                "disks": [],
                "used_letters": [],
                "free_letters": [],
                "error": "No se pudo consultar la tabla de particiones de Windows.",
            }
        data = json.loads(proc.stdout.strip())
    except subprocess.TimeoutExpired:
        return {
            "ok": False,
            "supported": True,
            "disks": [],
            "used_letters": [],
            "free_letters": [],
            "error": "Tiempo de espera agotado al leer los discos de Windows.",
        }
    except Exception as exc:
        return {
            "ok": False,
            "supported": True,
            "disks": [],
            "used_letters": [],
            "free_letters": [],
            "error": f"Error leyendo particiones: {exc}",
        }

    pd_map: dict[int, dict] = {}
    for pd in _as_list(data.get("pds")):
        if not isinstance(pd, dict):
            continue
        try:
            pd_id = int(str(pd.get("DeviceId", "-1")).strip())
        except ValueError:
            continue
        if pd_id >= 0:
            pd_map[pd_id] = pd

    vol_map: dict[str, dict] = {}
    used_letters: set[str] = set()
    for v in _as_list(data.get("volumes")):
        if not isinstance(v, dict):
            continue
        dl = str(v.get("DriveLetter") or "").strip().upper()
        if dl:
            used_letters.add(dl)
            vol_map[dl] = v

    disk_meta_map: dict[int, dict] = {}
    for d in _as_list(data.get("disks")):
        if not isinstance(d, dict):
            continue
        dn = int(d.get("Number") or 0)
        pd_info = pd_map.get(dn, {})
        media = str(pd_info.get("MediaType") or "").strip()
        bus = str(d.get("BusType") or pd_info.get("BusType") or "").strip()
        is_ssd = media.upper() == "SSD" or bus.upper() == "NVME"
        disk_meta_map[dn] = {
            "media_type": media or ("SSD" if is_ssd else "HDD" if media.upper() == "HDD" else "Unknown"),
            "bus_type": bus,
            "is_ssd": is_ssd,
        }

    parts_by_disk: dict[int, list[dict]] = {}
    part_by_letter: dict[str, dict] = {}
    for p in _as_list(data.get("partitions")):
        if not isinstance(p, dict):
            continue
        dn = int(p.get("DiskNumber") or 0)
        raw_dl = p.get("DriveLetter")
        dl = str(raw_dl).strip().upper() if raw_dl else ""
        if dl and dl != "\x00":
            used_letters.add(dl)
        else:
            dl = ""

        size_b = int(p.get("Size") or 0)
        size_gb = round(size_b / (1024 ** 3), 2)
        vol = vol_map.get(dl, {}) if dl else {}
        free_b = int(vol.get("SizeRemaining") or 0)
        free_gb = round(free_b / (1024 ** 3), 2) if dl else 0.0
        used_gb = round(max(0.0, size_gb - free_gb), 2) if dl else size_gb
        fs_name = str(vol.get("FileSystem") or "").strip()
        drive_type = str(vol.get("DriveType") or "Fixed").strip()
        p_type = str(p.get("Type") or "Unknown").strip()
        is_boot = bool(p.get("IsBoot"))
        is_sys = bool(p.get("IsSystem"))
        reserve_gb = 20.0 if is_boot or dl == "C" else 5.0
        can_shrink = bool(
            dl
            and fs_name.upper() == "NTFS"
            and p_type.lower() in ("basic", "ifs")
            and not is_sys
            and (free_gb - reserve_gb) >= 1.0
        )
        max_shrink_gb = round(max(0.0, free_gb - reserve_gb), 1) if can_shrink else 0.0
        dmeta = disk_meta_map.get(dn, {"media_type": "Unknown", "bus_type": "", "is_ssd": False})

        p_obj = {
            "partition_number": int(p.get("PartitionNumber") or 0),
            "drive_letter": dl,
            "size_gb": size_gb,
            "free_gb": free_gb,
            "used_gb": used_gb,
            "fs": fs_name,
            "drive_type": drive_type,
            "label": str(vol.get("FileSystemLabel") or "").strip(),
            "type": p_type,
            "health": str(vol.get("HealthStatus") or "Healthy").strip(),
            "is_boot": is_boot,
            "is_system": is_sys,
            "is_ssd": dmeta["is_ssd"],
            "media_type": dmeta["media_type"],
            "disk_number": dn,
            "can_shrink": can_shrink,
            "max_shrink_gb": max_shrink_gb,
        }
        parts_by_disk.setdefault(dn, []).append(p_obj)
        if dl:
            part_by_letter[dl] = p_obj

    disks_out: list[dict] = []
    for d in _as_list(data.get("disks")):
        if not isinstance(d, dict):
            continue
        dn = int(d.get("Number") or 0)
        size_b = int(d.get("Size") or 0)
        alloc_b = int(d.get("AllocatedSize") or 0)
        largest_free_b = int(d.get("LargestFreeExtent") or 0)
        dmeta = disk_meta_map.get(dn, {"media_type": "Unknown", "bus_type": "", "is_ssd": False})
        disks_out.append({
            "number": dn,
            "name": str(d.get("FriendlyName") or f"Disk {dn}").strip(),
            "size_gb": round(size_b / (1024 ** 3), 2),
            "allocated_gb": round(alloc_b / (1024 ** 3), 2),
            "unallocated_gb": round(largest_free_b / (1024 ** 3), 2),
            "style": str(d.get("PartitionStyle") or "GPT").strip().upper(),
            "media_type": dmeta["media_type"],
            "bus_type": dmeta["bus_type"],
            "is_ssd": dmeta["is_ssd"],
            "is_boot": bool(d.get("IsBoot")),
            "is_system": bool(d.get("IsSystem")),
            "partitions": parts_by_disk.get(dn, []),
        })

    # Lista de volúmenes secundarios o USB formateables (C:, A:, B:, boot, system y recovery SIEMPRE excluidos)
    formattable_volumes: list[dict] = []
    for dl in sorted(vol_map.keys()):
        if dl in ("A", "B", "C"):
            continue
        vol = vol_map[dl]
        dtype = str(vol.get("DriveType") or "").strip()
        if dtype.lower() not in ("fixed", "removable"):
            continue
        pinfo = part_by_letter.get(dl, {})
        p_type = str(pinfo.get("type") or "").strip().lower()
        if pinfo.get("is_boot") or pinfo.get("is_system") or p_type in ("system", "reserved", "recovery", "efi"):
            continue
        sz_gb = round(int(vol.get("Size") or 0) / (1024 ** 3), 2)
        rem_gb = round(int(vol.get("SizeRemaining") or 0) / (1024 ** 3), 2)
        formattable_volumes.append({
            "drive_letter": dl,
            "label": str(vol.get("FileSystemLabel") or "").strip(),
            "fs": str(vol.get("FileSystem") or "").strip(),
            "drive_type": dtype,
            "size_gb": sz_gb,
            "free_gb": rem_gb,
            "disk_number": pinfo.get("disk_number"),
            "media_type": pinfo.get("media_type", "Unknown"),
            "is_ssd": bool(pinfo.get("is_ssd", False)),
            "can_format": True,
        })

    free_letters = [chr(c) for c in range(ord("D"), ord("Z") + 1) if chr(c) not in used_letters]
    return {
        "ok": True,
        "supported": True,
        "disks": disks_out,
        "used_letters": sorted(used_letters),
        "free_letters": free_letters,
        "formattable_volumes": formattable_volumes,
    }


def _construir_script_particion(params: dict) -> str:
    """Construye el script PowerShell seguro para ejecutar elevado bajo UAC."""
    modo = params["modo"]
    size_mb = int(round(float(params["size_gb"]) * 1024))
    label_ps = params["label"].replace("'", "''")
    fs = params["fs"]
    nl = params["new_letter"]
    assign_arg = f"-DriveLetter '{nl}'" if nl else "-AssignDriveLetter"
    full_flag = " -Full" if params.get("format_mode") == "full" else ""
    fmt_lbl = "COMPLETO (sobrescritura con ceros)" if full_flag else "RAPIDO"

    if modo == "shrink":
        dl = params["drive_letter"]
        headroom_gb = 10 if dl == "C" else 2
        return (
            "$ErrorActionPreference = 'Stop'\n"
            f"Write-Host '=== IndiServ Analytica · Asistente de Particiones ===' -ForegroundColor Cyan\n"
            f"Write-Host 'Operacion: reducir {dl}: y crear nueva particion de {params['size_gb']} GB ({fs}, etiqueta: {label_ps})' -ForegroundColor White\n"
            "Write-Host ''\n"
            "try {\n"
            f"  $part = Get-Partition -DriveLetter '{dl}'\n"
            f"  $vol = Get-Volume -DriveLetter '{dl}'\n"
            "  if ($vol.FileSystem -ne 'NTFS') { throw 'Solo se pueden reducir volumenes NTFS de forma segura.' }\n"
            "  if ($part.Type -notin @('Basic','IFS')) { throw 'La particion seleccionada es de sistema y no se modificara.' }\n"
            f"  $sup = Get-PartitionSupportedSize -DriveLetter '{dl}'\n"
            f"  $reqBytes = [int64]{size_mb} * 1MB\n"
            f"  $minFreeBytes = [int64]{headroom_gb} * 1GB\n"
            "  $maxShrinkBytes = [int64]$part.Size - [int64]$sup.SizeMin\n"
            "  if ($reqBytes -gt $maxShrinkBytes) {\n"
            "    $maxGb = [math]::Round($maxShrinkBytes / 1GB, 2)\n"
            "    throw ('Espacio reducible insuficiente por archivos inamovibles de Windows. Maximo real disponible: ' + $maxGb + ' GB.')\n"
            "  }\n"
            "  $newSourceSize = [int64]$part.Size - $reqBytes\n"
            "  $usedBytes = [int64]$vol.Size - [int64]$vol.SizeRemaining\n"
            "  if (($newSourceSize - $usedBytes) -lt $minFreeBytes) {\n"
            f"    throw 'La operacion dejaria menos de {headroom_gb} GB libres en {dl}:. Reduce el tamano solicitado.'\n"
            "  }\n"
            "  $diskBefore = Get-Disk -Number $part.DiskNumber\n"
            "  $priorFree = [int64]$diskBefore.LargestFreeExtent\n"
            f"  Write-Host '[1/3] Reduciendo unidad {dl}: ...' -ForegroundColor Yellow\n"
            f"  Resize-Partition -DriveLetter '{dl}' -Size $newSourceSize\n"
            "  Start-Sleep -Milliseconds 800\n"
            "  $diskAfter = Get-Disk -Number $part.DiskNumber\n"
            "  Write-Host '[2/3] Creando nueva particion...' -ForegroundColor Yellow\n"
            "  if ($priorFree -lt 16MB) {\n"
            f"    $newPart = New-Partition -DiskNumber $part.DiskNumber -UseMaximumSize {assign_arg}\n"
            "  } else {\n"
            "    $avail = [int64]$diskAfter.LargestFreeExtent\n"
            "    $alloc = [int64]([math]::Floor(([math]::Min($reqBytes, $avail)) / 1MB) * 1MB)\n"
            f"    $newPart = New-Partition -DiskNumber $part.DiskNumber -Size $alloc {assign_arg}\n"
            "  }\n"
            f"  Write-Host '[3/3] Formateando como {fs} ({label_ps}) - modo {fmt_lbl}...' -ForegroundColor Yellow\n"
            f"  Format-Volume -Partition $newPart -FileSystem '{fs}' -NewFileSystemLabel '{label_ps}'{full_flag} -Confirm:$false | Out-Null\n"
            "  Write-Host ''\n"
            "  Write-Host ('LISTO: Particion ' + $newPart.DriveLetter + ': creada correctamente.') -ForegroundColor Green\n"
            "} catch {\n"
            "  Write-Host ''\n"
            "  Write-Host ('ERROR: ' + $_.Exception.Message) -ForegroundColor Red\n"
            "  Write-Host 'Ningun dato existente fue eliminado.' -ForegroundColor Yellow\n"
            "}\n"
            "Write-Host ''\n"
            "Read-Host 'Presiona Enter para cerrar'\n"
        )

    dn = int(params["disk_number"])
    return (
        "$ErrorActionPreference = 'Stop'\n"
        "Write-Host '=== IndiServ Analytica · Asistente de Particiones ===' -ForegroundColor Cyan\n"
        f"Write-Host 'Operacion: crear particion de {params['size_gb']} GB en espacio libre del Disco {dn} ({fs}, etiqueta: {label_ps})' -ForegroundColor White\n"
        "Write-Host ''\n"
        "try {\n"
        f"  $disk = Get-Disk -Number {dn}\n"
        f"  $reqBytes = [int64]{size_mb} * 1MB\n"
        "  $avail = [int64]$disk.LargestFreeExtent\n"
        "  if ($avail -lt 512MB) { throw 'El disco no tiene suficiente espacio sin asignar (minimo 512 MB).' }\n"
        "  Write-Host '[1/2] Creando nueva particion...' -ForegroundColor Yellow\n"
        "  if ($reqBytes -ge ($avail * 0.98)) {\n"
        f"    $newPart = New-Partition -DiskNumber {dn} -UseMaximumSize {assign_arg}\n"
        "  } else {\n"
        "    $alloc = [int64]([math]::Floor($reqBytes / 1MB) * 1MB)\n"
        f"    $newPart = New-Partition -DiskNumber {dn} -Size $alloc {assign_arg}\n"
        "  }\n"
        f"  Write-Host '[2/2] Formateando como {fs} ({label_ps}) - modo {fmt_lbl}...' -ForegroundColor Yellow\n"
        f"  Format-Volume -Partition $newPart -FileSystem '{fs}' -NewFileSystemLabel '{label_ps}'{full_flag} -Confirm:$false | Out-Null\n"
        "  Write-Host ''\n"
        "  Write-Host ('LISTO: Particion ' + $newPart.DriveLetter + ': creada correctamente.') -ForegroundColor Green\n"
        "} catch {\n"
        "  Write-Host ''\n"
        "  Write-Host ('ERROR: ' + $_.Exception.Message) -ForegroundColor Red\n"
        "}\n"
        "Write-Host ''\n"
        "Read-Host 'Presiona Enter para cerrar'\n"
    )


def _construir_script_formateo(params: dict) -> str:
    """Construye el script PowerShell elevado para formatear una unidad secundaria o USB."""
    dl = params["drive_letter"]
    fs = params["fs"]
    label_ps = params["label"].replace("'", "''")
    is_full = params.get("format_mode") == "full"
    full_flag = " -Full" if is_full else ""
    fmt_lbl = "COMPLETO (sobrescribe con ceros y revisa sectores)" if is_full else "RAPIDO"
    return (
        "$ErrorActionPreference = 'Stop'\n"
        "Write-Host '=== IndiServ Analytica · Formateo Seguro de Unidad ===' -ForegroundColor Cyan\n"
        f"Write-Host 'Unidad: {dl}: | Formato: {fs} | Etiqueta: {label_ps} | Modo: {fmt_lbl}' -ForegroundColor White\n"
        "Write-Host ''\n"
        "try {\n"
        f"  if ('{dl}' -in @('A','B','C')) {{ throw 'Por seguridad, {dl}: no puede formatearse.' }}\n"
        f"  $vol = Get-Volume -DriveLetter '{dl}'\n"
        "  if ($vol.DriveType -notin @('Fixed','Removable')) { throw 'Tipo de unidad no compatible para formateo.' }\n"
        f"  if ('{fs}' -eq 'FAT32' -and [int64]$vol.Size -gt 32GB) {{ throw 'FAT32 solo admite volumenes de hasta 32 GB.' }}\n"
        f"  $part = Get-Partition -DriveLetter '{dl}' -ErrorAction SilentlyContinue\n"
        "  if ($part) {\n"
        "    if ($part.IsBoot -or $part.IsSystem) { throw 'Bloqueo de seguridad: particion de arranque o sistema.' }\n"
        "    if ($part.Type -in @('System','Reserved','Recovery')) { throw 'Bloqueo de seguridad: particion reservada o de recuperacion.' }\n"
        "  }\n"
        f"  Write-Host 'Formateando {dl}: ({fmt_lbl})...' -ForegroundColor Yellow\n"
        f"  Format-Volume -DriveLetter '{dl}' -FileSystem '{fs}' -NewFileSystemLabel '{label_ps}'{full_flag} -Force -Confirm:$false | Out-Null\n"
        "  Write-Host ''\n"
        f"  Write-Host 'LISTO: Unidad {dl}: formateada correctamente como {fs}.' -ForegroundColor Green\n"
        "} catch {\n"
        "  Write-Host ''\n"
        "  Write-Host ('ERROR: ' + $_.Exception.Message) -ForegroundColor Red\n"
        "}\n"
        "Write-Host ''\n"
        "Read-Host 'Presiona Enter para cerrar'\n"
    )


def crear_particion_windows(
    modo: str,
    drive_letter: str = "",
    disk_number: int | None = None,
    size_gb: float = 0.0,
    new_letter: str = "",
    label: str = "Datos",
    fs: str = "NTFS",
    format_mode: str = "quick",
) -> dict:
    """Solicita elevación UAC puntual y crea una partición nueva en Windows de forma segura."""
    if sys.platform != "win32":
        return {"ok": False, "error": "La creación de particiones solo está disponible en Windows."}

    layout = obtener_esquema_discos_particiones()
    used_letters = set(layout.get("used_letters") or []) if layout.get("ok") else set()
    val = _validar_parametros_particion(
        modo=modo,
        drive_letter=drive_letter,
        disk_number=disk_number,
        size_gb=size_gb,
        new_letter=new_letter,
        label=label,
        fs=fs,
        used_letters=used_letters,
        format_mode=format_mode,
    )
    if not val.get("ok"):
        return val

    if layout.get("ok") and val["modo"] == "shrink":
        encontrada = None
        for d in layout.get("disks", []):
            for p in d.get("partitions", []):
                if p.get("drive_letter") == val["drive_letter"]:
                    encontrada = p
                    break
        if not encontrada:
            return {"ok": False, "error": f"No se encontró la unidad {val['drive_letter']}:."}
        if not encontrada.get("can_shrink"):
            return {
                "ok": False,
                "error": f"La unidad {val['drive_letter']}: no tiene suficiente espacio NTFS seguro para reducir.",
            }
        if val["size_gb"] > float(encontrada.get("max_shrink_gb") or 0) + 0.5:
            return {
                "ok": False,
                "error": f"Tamaño superior al margen seguro estimado ({encontrada.get('max_shrink_gb')} GB).",
            }

    if layout.get("ok") and val["modo"] == "unallocated":
        disco = next((d for d in layout.get("disks", []) if int(d.get("number", -1)) == val["disk_number"]), None)
        if not disco:
            return {"ok": False, "error": f"No se encontró el Disco {val['disk_number']}."}
        if val["size_gb"] > float(disco.get("unallocated_gb") or 0) + 0.1:
            return {
                "ok": False,
                "error": f"El Disco {val['disk_number']} solo tiene {disco.get('unallocated_gb')} GB sin asignar.",
            }

    ps_exe = _resolver_ejecutable_system32("powershell.exe")
    if not ps_exe:
        return {"ok": False, "error": "No se encontró powershell.exe verificado en System32."}

    script = _construir_script_particion(val)
    b64 = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    params = f"-NoProfile -ExecutionPolicy Bypass -EncodedCommand {b64}"
    try:
        rc = int(ctypes.windll.shell32.ShellExecuteW(None, "runas", ps_exe, params, None, 1))
        if rc > 32:
            return {"ok": True, "launched": True}
        if rc == 5:
            return {"ok": False, "error": "Permiso de Administrador cancelado por el usuario (UAC)."}
        return {"ok": False, "error": f"No se pudo abrir la consola elevada de Windows (código {rc})."}
    except Exception as exc:
        return {"ok": False, "error": f"Error al iniciar asistente de particiones: {exc}"}


def formatear_volumen_windows(
    drive_letter: str,
    label: str = "Datos",
    fs: str = "NTFS",
    format_mode: str = "quick",
    confirm_text: str = "",
) -> dict:
    """Solicita elevación UAC y formatea un volumen secundario/USB con triple candado de seguridad."""
    if sys.platform != "win32":
        return {"ok": False, "error": "El formateo nativo solo está disponible en Windows."}

    val = _validar_parametros_formateo(
        drive_letter=drive_letter,
        label=label,
        fs=fs,
        format_mode=format_mode,
        confirm_text=confirm_text,
    )
    if not val.get("ok"):
        return val

    layout = obtener_esquema_discos_particiones()
    if not layout.get("ok"):
        return {"ok": False, "error": layout.get("error") or "No se pudo verificar la unidad en Windows."}

    vol = next(
        (v for v in (layout.get("formattable_volumes") or []) if v.get("drive_letter") == val["drive_letter"]),
        None,
    )
    if not vol:
        return {
            "ok": False,
            "error": f"La unidad {val['drive_letter']}: no existe o está protegida por el sistema.",
        }
    if val["fs"] == "FAT32" and float(vol.get("size_gb") or 0) > 32.0:
        return {"ok": False, "error": "FAT32 solo admite volúmenes de hasta 32 GB."}

    ps_exe = _resolver_ejecutable_system32("powershell.exe")
    if not ps_exe:
        return {"ok": False, "error": "No se encontró powershell.exe verificado en System32."}

    script = _construir_script_formateo(val)
    b64 = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    params = f"-NoProfile -ExecutionPolicy Bypass -EncodedCommand {b64}"
    try:
        rc = int(ctypes.windll.shell32.ShellExecuteW(None, "runas", ps_exe, params, None, 1))
        if rc > 32:
            return {"ok": True, "launched": True}
        if rc == 5:
            return {"ok": False, "error": "Permiso de Administrador cancelado por el usuario (UAC)."}
        return {"ok": False, "error": f"No se pudo abrir la consola elevada de Windows (código {rc})."}
    except Exception as exc:
        return {"ok": False, "error": f"Error al iniciar formateo: {exc}"}


def abrir_administrador_discos_windows() -> dict:
    """Abre la consola oficial Administración de Discos (diskmgmt.msc) verificada en System32."""
    if sys.platform != "win32":
        return {"ok": False, "error": "diskmgmt.msc solo está disponible en Windows."}
    mmc_exe = _resolver_ejecutable_system32("mmc.exe")
    msc_path = _resolver_ejecutable_system32("diskmgmt.msc")
    if not mmc_exe or not msc_path:
        return {"ok": False, "error": "No se encontraron mmc.exe o diskmgmt.msc verificados en System32."}
    try:
        rc = int(ctypes.windll.shell32.ShellExecuteW(None, "runas", mmc_exe, f'"{msc_path}"', None, 1))
        if rc > 32:
            return {"ok": True}
        if rc == 5:
            return {"ok": False, "error": "Permiso de Administrador cancelado por el usuario (UAC)."}
        return {"ok": False, "error": f"No se pudo abrir Administración de Discos (código {rc})."}
    except Exception as exc:
        return {"ok": False, "error": f"Error al abrir diskmgmt.msc: {exc}"}
