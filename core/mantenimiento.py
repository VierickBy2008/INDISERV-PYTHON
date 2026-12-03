"""
core/mantenimiento.py — Limpiador Seguro de Temporales y Benchmark Rápido de Disco.
Seguridad estricta:
- Solo opera dentro de rutas temporales del usuario explícitamente permitidas (whitelist).
- Rechaza symlinks, reparse points y cualquier ruta que escape del prefijo realpath permitido.
- Ignora archivos bloqueados o en uso sin interrumpir ni tocar archivos de sistema.
"""

from __future__ import annotations

import http.client
import json
import os
import secrets
import ssl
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
