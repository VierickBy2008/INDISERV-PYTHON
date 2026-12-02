"""
core/mantenimiento.py — Limpiador Seguro de Temporales y Benchmark Rápido de Disco.
Seguridad estricta:
- Solo opera dentro de rutas temporales del usuario explícitamente permitidas (whitelist).
- Rechaza symlinks, reparse points y cualquier ruta que escape del prefijo realpath permitido.
- Ignora archivos bloqueados o en uso sin interrumpir ni tocar archivos de sistema.
"""

from __future__ import annotations

import http.client
import os
import secrets
import ssl
import tempfile
import time
import urllib.error
import urllib.request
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


def benchmark_internet_rapido(on_progreso=None) -> dict:
    """
    Mide latencia (ping), jitter, pérdida de paquetes, velocidad de bajada (Mbps)
    y velocidad de subida (Mbps) en memoria contra Cloudflare Speedtest (HTTPS TLS).
    No escribe archivos temporales en disco.
    """
    def _notify(msg: str) -> None:
        if callable(on_progreso):
            try:
                on_progreso(msg)
            except Exception:
                pass

    try:
        import certifi  # type: ignore
        ctx = ssl.create_default_context(cafile=certifi.where())
    except Exception:
        ctx = ssl.create_default_context()

    ua = "IndiServ-Analytica/2.0"

    # 1. Calentamiento TLS + 6 muestras de latencia sobre conexión persistente (Ping, Jitter y Pérdida)
    _notify("Midiendo ping y jitter (6 muestras)…")
    rtts: list[float] = []
    fallos = 0
    total_probes = 6
    conn = http.client.HTTPSConnection("speed.cloudflare.com", 443, timeout=6, context=ctx)
    hdrs_ping = {"User-Agent": ua, "Cache-Control": "no-cache", "Connection": "keep-alive"}
    try:
        try:
            conn.request("GET", f"/__down?bytes=0&t={secrets.token_hex(4)}", headers=hdrs_ping)
            conn.getresponse().read()
        except Exception:
            conn.close()
            conn = http.client.HTTPSConnection("speed.cloudflare.com", 443, timeout=6, context=ctx)

        for _ in range(total_probes):
            t0 = time.perf_counter()
            try:
                conn.request("GET", f"/__down?bytes=0&t={secrets.token_hex(4)}", headers=hdrs_ping)
                conn.getresponse().read()
                rtts.append((time.perf_counter() - t0) * 1000.0)
            except Exception:
                fallos += 1
                try:
                    conn.close()
                except Exception:
                    pass
                conn = http.client.HTTPSConnection("speed.cloudflare.com", 443, timeout=6, context=ctx)
    finally:
        try:
            conn.close()
        except Exception:
            pass

    if not rtts:
        return {"ok": False, "error": "Sin respuesta de internet. Verifica tu conexión Wi-Fi o Ethernet."}

    ping_ms = round(sum(rtts) / len(rtts), 1)
    if len(rtts) >= 2:
        diffs = [abs(rtts[i] - rtts[i - 1]) for i in range(1, len(rtts))]
        jitter_ms = round(sum(diffs) / len(diffs), 1)
    else:
        jitter_ms = 0.0
    loss_pct = round((fallos / total_probes) * 100.0, 1)

    # 2. Velocidad de Bajada (10 MB en streaming hacia memoria)
    _notify("Midiendo velocidad de bajada (10 MB)…")
    down_bytes = 0
    dl_mbps = 0.0
    try:
        url_dl = f"https://speed.cloudflare.com/__down?bytes=10000000&t={secrets.token_hex(4)}"
        req_dl = urllib.request.Request(url_dl, headers={"User-Agent": ua, "Cache-Control": "no-cache"})
        t_dl0 = time.perf_counter()
        with urllib.request.urlopen(req_dl, timeout=20, context=ctx) as resp:
            while True:
                chunk = resp.read(65536)
                if not chunk:
                    break
                down_bytes += len(chunk)
        t_dl = max(0.01, time.perf_counter() - t_dl0)
        dl_mbps = round((down_bytes * 8.0) / (t_dl * 1_000_000.0), 2)
    except Exception as exc:
        return {"ok": False, "error": f"Error midiendo bajada: {str(exc)[:90]}"}

    # 3. Velocidad de Subida (4 MB en streaming desde memoria)
    _notify("Midiendo velocidad de subida (4 MB)…")
    up_mbps = 0.0
    try:
        payload_up = secrets.token_bytes(4 * 1024 * 1024)
        url_up = f"https://speed.cloudflare.com/__up?t={secrets.token_hex(4)}"
        req_up = urllib.request.Request(
            url_up,
            data=payload_up,
            method="POST",
            headers={
                "User-Agent": ua,
                "Content-Type": "application/octet-stream",
                "Cache-Control": "no-cache",
            },
        )
        t_up0 = time.perf_counter()
        with urllib.request.urlopen(req_up, timeout=22, context=ctx) as resp:
            resp.read()
        t_up = max(0.01, time.perf_counter() - t_up0)
        up_mbps = round((len(payload_up) * 8.0) / (t_up * 1_000_000.0), 2)
    except Exception:
        up_mbps = 0.0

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
    }
