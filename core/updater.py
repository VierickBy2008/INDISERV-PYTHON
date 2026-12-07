"""
core/updater.py — Auto-Actualizador Seguro Multiplataforma (Windows / Linux / macOS)
====================================================================================
Verifica `release-manifest.json` en GitHub Releases por HTTPS (TLS >= 1.2 + certifi),
valida criptográficamente el hash SHA-256 antes de tocar el ejecutable actual y aplica
reemplazo atómico con reinicio automático tras la aceptación del usuario.

Reglas de seguridad:
- Fail-open offline: si no hay internet o GitHub no responde, nunca bloquea el inicio.
- Allowlist estricta de hosts HTTPS de GitHub (bloquea redirecciones a terceros).
- Verificación SHA-256 obligatoria antes de reemplazar el binario.
- En modo desarrollo (`not sys.frozen`), nunca intenta sobrescribir el intérprete Python.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import shutil
import ssl
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable

APP_VERSION: str = "2.2.0"
GITHUB_REPO: str = "VierickBy2008/INDISERV-PYTHON"
MANIFEST_URL: str = f"https://github.com/{GITHUB_REPO}/releases/latest/download/release-manifest.json"
MAX_DOWNLOAD_BYTES: int = 250 * 1024 * 1024  # 250 MB

_ALLOWED_EXACT_HOSTS: frozenset[str] = frozenset({
    "github.com",
    "objects.githubusercontent.com",
    "release-assets.githubusercontent.com",
    "github-releases.githubusercontent.com",
})


def parse_version_tuple(raw: str | None) -> tuple[int, int, int]:
    """Convierte 'v2.2.1', '2.2.0-beta', etc. en tupla comparable (major, minor, patch)."""
    txt = str(raw or "").strip().lstrip("vV")
    nums = [int(x) for x in re.findall(r"\d+", txt)[:3]]
    while len(nums) < 3:
        nums.append(0)
    return (nums[0], nums[1], nums[2])


def is_newer_version(remote_version: str | None, current_version: str = APP_VERSION) -> bool:
    """Retorna True estrictamente cuando la versión remota es superior a la instalada."""
    return parse_version_tuple(remote_version) > parse_version_tuple(current_version)


def is_allowed_update_url(raw_url: str | None) -> bool:
    """Exige HTTPS y host perteneciente a GitHub Releases / GitHub User Content."""
    try:
        parsed = urllib.parse.urlparse(str(raw_url or "").strip())
        if parsed.scheme != "https":
            return False
        if parsed.username is not None or parsed.password is not None:
            return False
        host = (parsed.hostname or "").lower()
        if not host:
            return False
        return host in _ALLOWED_EXACT_HOSTS or host.endswith(".githubusercontent.com")
    except Exception:
        return False


def _platform_asset_key() -> str:
    if sys.platform == "win32":
        return "windows"
    if sys.platform == "darwin":
        return "macos"
    return "linux"


def _build_tls_context() -> ssl.SSLContext:
    cafile = None
    try:
        import certifi  # type: ignore
        cafile = certifi.where()
    except Exception:
        cafile = None
    ctx = ssl.create_default_context(cafile=cafile) if cafile else ssl.create_default_context()
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.check_hostname = True
    ctx.verify_mode = ssl.CERT_REQUIRED
    return ctx


class _SafeGitHubRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Bloquea cualquier redirección HTTP hacia hosts fuera de la lista blanca HTTPS de GitHub."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[override]
        if not is_allowed_update_url(newurl):
            raise urllib.error.URLError("Redirección bloqueada hacia origen fuera de GitHub Releases.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _build_opener() -> urllib.request.OpenerDirector:
    return urllib.request.build_opener(
        urllib.request.HTTPSHandler(context=_build_tls_context()),
        _SafeGitHubRedirectHandler(),
    )


def compute_file_sha256(path: Path) -> str:
    """Calcula el SHA-256 hexadecimal en minúsculas leyendo el archivo por bloques."""
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            chunk = fh.read(262_144)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest().lower()


def verify_sha256(path: Path, expected_sha256: str) -> bool:
    """Compara el hash SHA-256 en tiempo constante contra un digest hexadecimal de 64 caracteres."""
    exp = str(expected_sha256 or "").strip().lower()
    if not re.fullmatch(r"[0-9a-f]{64}", exp):
        return False
    if not path.is_file():
        return False
    actual = compute_file_sha256(path)
    return hmac.compare_digest(actual, exp)


def check_for_update(
    manifest_url: str = MANIFEST_URL,
    current_version: str = APP_VERSION,
    timeout: float = 6.0,
) -> dict[str, Any]:
    """
    Consulta `release-manifest.json` en GitHub Releases.
    Si no hay conexión o el manifiesto no está disponible, retorna `update_available=False`
    con `offline=True` para no bloquear jamás el uso sin internet.
    """
    is_frozen = bool(getattr(sys, "frozen", False))
    base = {
        "ok": True,
        "offline": False,
        "frozen": is_frozen,
        "current_version": current_version,
        "update_available": False,
        "mandatory": False,
    }
    if not is_allowed_update_url(manifest_url):
        return {**base, "ok": False, "offline": True, "error": "URL de manifiesto fuera de lista blanca."}

    req = urllib.request.Request(
        manifest_url,
        method="GET",
        headers={
            "User-Agent": f"IndiServ-Analytica/{current_version}",
            "Accept": "application/json",
            "Cache-Control": "no-cache",
        },
    )
    try:
        with _build_opener().open(req, timeout=timeout) as resp:
            raw = resp.read(256 * 1024).decode("utf-8", errors="replace")
            manifest = json.loads(raw) if raw else {}
    except Exception:
        return {**base, "ok": False, "offline": True}

    if not isinstance(manifest, dict):
        return {**base, "ok": False, "offline": True}

    remote_version = str(manifest.get("version") or "").strip()
    assets = manifest.get("assets") if isinstance(manifest.get("assets"), dict) else {}
    plat_key = _platform_asset_key()
    asset = assets.get(plat_key) if isinstance(assets.get(plat_key), dict) else None
    if not remote_version or not asset:
        return base

    dl_url = str(asset.get("url") or "").strip()
    sha256 = str(asset.get("sha256") or "").strip().lower()
    if not is_allowed_update_url(dl_url) or not re.fullmatch(r"[0-9a-f]{64}", sha256):
        return base

    newer = is_newer_version(remote_version, current_version)
    if not newer:
        return {
            **base,
            "latest_version": remote_version,
            "update_available": False,
            "mandatory": False,
        }

    return {
        **base,
        "latest_version": remote_version,
        "update_available": True,
        # Obligatoria cuando corre como ejecutable empaquetado; en desarrollo no bloquea python.exe
        "mandatory": bool(manifest.get("mandatory", True)) and is_frozen,
        "dev_mode": not is_frozen,
        "notes": str(manifest.get("notes") or "Mejoras de rendimiento, diagnóstico y seguridad.").strip()[:600],
        "published_at": str(manifest.get("published_at") or "").strip(),
        "asset": {
            "platform": plat_key,
            "filename": str(asset.get("filename") or "").strip(),
            "url": dl_url,
            "sha256": sha256,
            "size": int(asset.get("size") or 0),
        },
    }


def _apply_windows_replacement(downloaded_exe: Path, current_exe: Path) -> None:
    """Lanza un script auxiliar en System32\\cmd.exe que reemplaza el .exe al cerrar este proceso."""
    sys_root = os.environ.get("SystemRoot") or r"C:\Windows"
    cmd_exe = os.path.join(sys_root, "System32", "cmd.exe")
    if not os.path.isfile(cmd_exe):
        raise RuntimeError("No se encontró cmd.exe en System32.")

    pid = os.getpid()
    bak_exe = current_exe.with_suffix(".exe.bak")
    bat_path = downloaded_exe.parent / "apply_indiserv_update.cmd"

    # Script robusto: espera a que libere el bloqueo el PID actual, respalda .bak, mueve el nuevo y relanza
    script = (
        "@echo off\r\n"
        "setlocal\r\n"
        f"set \"TARGET={current_exe}\"\r\n"
        f"set \"NEWBIN={downloaded_exe}\"\r\n"
        f"set \"BAK={bak_exe}\"\r\n"
        "set /a TRIES=0\r\n"
        ":WAITLOOP\r\n"
        f"tasklist /FI \"PID eq {pid}\" 2>nul | find \"{pid}\" >nul\r\n"
        "if %ERRORLEVEL%==0 (\r\n"
        "  set /a TRIES+=1\r\n"
        "  if %TRIES% GEQ 45 goto END\r\n"
        "  timeout /t 1 /nobreak >nul\r\n"
        "  goto WAITLOOP\r\n"
        ")\r\n"
        "timeout /t 1 /nobreak >nul\r\n"
        "if exist \"%BAK%\" del /f /q \"%BAK%\" >nul 2>&1\r\n"
        "move /y \"%TARGET%\" \"%BAK%\" >nul 2>&1\r\n"
        "move /y \"%NEWBIN%\" \"%TARGET%\" >nul 2>&1\r\n"
        "if errorlevel 1 (\r\n"
        "  if exist \"%BAK%\" move /y \"%BAK%\" \"%TARGET%\" >nul 2>&1\r\n"
        "  goto END\r\n"
        ")\r\n"
        "if exist \"%BAK%\" del /f /q \"%BAK%\" >nul 2>&1\r\n"
        "start \"\" \"%TARGET%\"\r\n"
        ":END\r\n"
        "del /f /q \"%~f0\" >nul 2>&1\r\n"
    )
    bat_path.write_text(script, encoding="utf-8")
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "DETACHED_PROCESS", 0)
    subprocess.Popen(
        [cmd_exe, "/c", str(bat_path)],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=flags,
        close_fds=True,
    )


def _apply_linux_replacement(downloaded_bin: Path, current_bin: Path) -> None:
    """Reemplaza de forma atómica el binario Linux, aplica +x y relanza la aplicación."""
    os.chmod(downloaded_bin, 0o755)
    tmp_target = current_bin.with_name(current_bin.name + ".new")
    shutil.copy2(downloaded_bin, tmp_target)
    os.chmod(tmp_target, 0o755)
    os.replace(tmp_target, current_bin)
    subprocess.Popen(
        [str(current_bin)],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
        close_fds=True,
    )


def _apply_macos_replacement(downloaded_zip: Path, current_exe: Path) -> None:
    """Extrae el .zip con ditto, reemplaza el .app o binario tras salir y reabre la aplicación."""
    extract_dir = downloaded_zip.parent / "extracted"
    extract_dir.mkdir(parents=True, exist_ok=True)
    ditto = "/usr/bin/ditto"
    if not os.path.isfile(ditto):
        raise RuntimeError("No se encontró /usr/bin/ditto en macOS.")
    res = subprocess.run([ditto, "-xk", str(downloaded_zip), str(extract_dir)], capture_output=True, timeout=60)
    if res.returncode != 0:
        raise RuntimeError("No se pudo extraer la actualización macOS.")

    # Detectar si corre dentro de un bundle .app
    app_bundle = None
    for parent in current_exe.parents:
        if parent.name.endswith(".app"):
            app_bundle = parent
            break

    sh_path = downloaded_zip.parent / "apply_update.sh"
    pid = os.getpid()
    if app_bundle is not None:
        new_apps = list(extract_dir.glob("*.app"))
        if not new_apps:
            raise RuntimeError("El paquete macOS no contiene el bundle .app.")
        new_app = new_apps[0]
        script = (
            "#!/bin/sh\n"
            f"PID={pid}\n"
            "for i in $(seq 1 40); do kill -0 \"$PID\" 2>/dev/null || break; sleep 0.5; done\n"
            f"rm -rf '{app_bundle}.bak'\n"
            f"mv '{app_bundle}' '{app_bundle}.bak' && mv '{new_app}' '{app_bundle}' && rm -rf '{app_bundle}.bak'\n"
            f"/usr/bin/open -a '{app_bundle}'\n"
            f"rm -rf '{downloaded_zip.parent}'\n"
        )
    else:
        new_bin = extract_dir / "IndiServ_Analytica-macOS"
        if not new_bin.is_file():
            raise RuntimeError("El paquete macOS no contiene el binario esperado.")
        os.chmod(new_bin, 0o755)
        script = (
            "#!/bin/sh\n"
            f"PID={pid}\n"
            "for i in $(seq 1 40); do kill -0 \"$PID\" 2>/dev/null || break; sleep 0.5; done\n"
            f"mv -f '{new_bin}' '{current_exe}' && chmod 755 '{current_exe}'\n"
            f"'{current_exe}' >/dev/null 2>&1 &\n"
            f"rm -rf '{downloaded_zip.parent}'\n"
        )
    sh_path.write_text(script, encoding="utf-8")
    os.chmod(sh_path, 0o700)
    subprocess.Popen(
        ["/bin/sh", str(sh_path)],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
        close_fds=True,
    )


def download_and_apply_update(
    update_info: dict[str, Any],
    on_progress: Callable[[dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    """
    Descarga el binario de actualización, verifica su SHA-256 criptográfico y prepara
    el reemplazo seguro con reinicio automático.
    """
    def _emit(payload: dict[str, Any]) -> None:
        if callable(on_progress):
            try:
                on_progress(payload)
            except Exception:
                pass

    if not getattr(sys, "frozen", False):
        return {
            "ok": False,
            "dev_mode": True,
            "error": "Modo desarrollo detectado (python main.py): actualiza ejecutando git pull o compilando el binario.",
        }

    asset = update_info.get("asset") if isinstance(update_info.get("asset"), dict) else None
    if not asset:
        return {"ok": False, "error": "Manifiesto de actualización incompleto."}

    url = str(asset.get("url") or "").strip()
    expected_sha = str(asset.get("sha256") or "").strip().lower()
    expected_size = int(asset.get("size") or 0)
    filename = re.sub(r"[^A-Za-z0-9._\-]", "_", str(asset.get("filename") or "IndiServ_Update.bin"))[:80]

    if not is_allowed_update_url(url) or not re.fullmatch(r"[0-9a-f]{64}", expected_sha):
        return {"ok": False, "error": "Origen o firma SHA-256 de actualización inválida."}

    tmp_dir = Path(tempfile.mkdtemp(prefix="indiserv_upd_"))
    target_tmp = tmp_dir / filename
    try:
        _emit({"stage": "downloading", "pct": 2, "downloaded_mb": 0.0, "total_mb": round(expected_size / 1_048_576, 1)})
        req = urllib.request.Request(
            url,
            method="GET",
            headers={"User-Agent": f"IndiServ-Analytica/{APP_VERSION}"},
        )
        downloaded = 0
        hasher = hashlib.sha256()
        with _build_opener().open(req, timeout=45) as resp:
            cl_hdr = resp.headers.get("Content-Length")
            total = int(cl_hdr) if (cl_hdr and cl_hdr.isdigit()) else expected_size
            if total > MAX_DOWNLOAD_BYTES:
                raise RuntimeError("El archivo de actualización supera el límite seguro (250 MB).")
            with open(target_tmp, "wb") as fh:
                while True:
                    chunk = resp.read(131_072)
                    if not chunk:
                        break
                    downloaded += len(chunk)
                    if downloaded > MAX_DOWNLOAD_BYTES:
                        raise RuntimeError("Descarga abortada por superar límite de tamaño.")
                    fh.write(chunk)
                    hasher.update(chunk)
                    pct = int(min(92, (downloaded * 90) / total)) if total > 0 else 50
                    _emit({
                        "stage": "downloading",
                        "pct": max(2, pct),
                        "downloaded_mb": round(downloaded / 1_048_576, 1),
                        "total_mb": round(total / 1_048_576, 1) if total > 0 else 0.0,
                    })

        _emit({"stage": "verifying", "pct": 95, "downloaded_mb": round(downloaded / 1_048_576, 1)})
        actual_sha = hasher.hexdigest().lower()
        if not hmac.compare_digest(actual_sha, expected_sha):
            shutil.rmtree(tmp_dir, ignore_errors=True)
            return {
                "ok": False,
                "error": "Integridad SHA-256 rechazada: el archivo descargado no coincide con el manifiesto oficial.",
            }

        _emit({"stage": "installing", "pct": 98})
        current_exe = Path(sys.executable).resolve()
        if sys.platform == "win32":
            _apply_windows_replacement(target_tmp, current_exe)
        elif sys.platform == "darwin":
            _apply_macos_replacement(target_tmp, current_exe)
        else:
            _apply_linux_replacement(target_tmp, current_exe)

        _emit({"stage": "restarting", "pct": 100, "restarting": True})
        return {"ok": True, "restarting": True, "version": str(update_info.get("latest_version") or "")}
    except Exception as exc:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        return {"ok": False, "error": f"No se pudo completar la actualización: {exc}"}
