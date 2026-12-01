"""
core/mantenimiento.py — Limpiador Seguro de Temporales y Benchmark Rápido de Disco.
Seguridad estricta:
- Solo opera dentro de rutas temporales del usuario explícitamente permitidas (whitelist).
- Rechaza symlinks, reparse points y cualquier ruta que escape del prefijo realpath permitido.
- Ignora archivos bloqueados o en uso sin interrumpir ni tocar archivos de sistema.
"""

from __future__ import annotations

import os
import secrets
import tempfile
import time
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
