"""
core/sistema_experto.py — Motor Experto de Telemetría Avanzada, Arranque y Respaldo
===================================================================================
Módulos implementados (lectura segura sin UAC por defecto; UAC puntual solo al modificar sistema):
  1. Gestor de Aplicaciones de Arranque (HKCU/HKLM Run, Startup Folders, Scheduled Tasks AtLogon)
     con toggle nativo vía Explorer\\StartupApproved (sin borrar claves) y auditoría MITRE T1547.001.
  2. Puntos de Restauración (VSS / SystemRestore): consulta, creación segura, activación y rstrui.exe.
  A. S.M.A.R.T. y Desgaste Real SSD/NVMe (Get-PhysicalDisk + Get-StorageReliabilityCounter).
  B. Forense de Eventos Críticos y Minidumps (últimos 14 días: Kernel-Power 41, BugCheck 1001, WHEA, Disk).
  C. Salud Real de Batería (Laptops: Design vs FullCharged + Ciclos) y Plan de Energía Windows.
  D. Auditoría PnP (Device Manager ConfigManagerErrorCode != 0) y Reinicio Pendiente.
  E. Auto-Diagnóstico Express con Explicación Causal y preselección de MatrizSintomas.
  F. Integridad de Windows (DISM /CheckHealth + SFC /verifyonly), Wi-Fi/DNS profundo y Línea Base Histórica.
"""

from __future__ import annotations

import base64
import ctypes
import datetime
import json
import os
import re
import shlex
import socket
import struct
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import psutil


# =============================================================================
# UTILIDADES SEGURAS DEL SISTEMA OPERATIVO
# =============================================================================

def _resolver_sys32(nombre_exe: str) -> str:
    """Devuelve ruta absoluta bajo System32 para prevenir PATH hijacking."""
    if sys.platform != "win32":
        return nombre_exe
    sys_root = os.environ.get("SystemRoot") or r"C:\Windows"
    if nombre_exe.lower() == "powershell.exe":
        ps = os.path.join(sys_root, "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
        return ps if os.path.isfile(ps) else nombre_exe
    cand = os.path.join(sys_root, "System32", nombre_exe)
    return cand if os.path.isfile(cand) else nombre_exe


def _run_ps_json(script: str, timeout: int = 12) -> Any:
    """Ejecuta PowerShell silencioso en solo lectura y retorna JSON decodificado (o None)."""
    if sys.platform != "win32":
        return None
    ps_exe = _resolver_sys32("powershell.exe")
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        res = subprocess.run(
            [ps_exe, "-NonInteractive", "-NoProfile", "-Command", script],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            creationflags=flags,
        )
        out = (res.stdout or "").strip()
        if res.returncode != 0 or not out:
            return None
        return json.loads(out)
    except Exception:
        return None


def _run_elevated_ps(script: str) -> dict[str, Any]:
    """
    Ejecuta un script PowerShell bajo elevación UAC puntual usando -EncodedCommand (UTF-16LE Base64),
    eliminando por diseño cualquier riesgo de inyección de comillas o argumentos.
    """
    if sys.platform != "win32":
        return {"ok": False, "error": "Esta operación requiere Windows."}
    try:
        b64 = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
        ps_exe = _resolver_sys32("powershell.exe")
        params = f"-NoProfile -ExecutionPolicy Bypass -EncodedCommand {b64}"
        rc = int(ctypes.windll.shell32.ShellExecuteW(None, "runas", ps_exe, params, None, 1))
        if rc > 32:
            return {"ok": True}
        if rc == 5:
            return {"ok": False, "error": "Permiso de Administrador cancelado por el usuario (UAC)."}
        return {"ok": False, "error": f"Windows no pudo abrir la consola elevada (código {rc})."}
    except Exception as exc:
        return {"ok": False, "error": f"Error invocando elevación UAC: {exc}"}


def _parse_dotnet_date(raw: Any) -> datetime.datetime | None:
    """Convierte '/Date(1700000000000)/' o ISO-8601 a datetime naive UTC/local."""
    if not raw:
        return None
    s = str(raw).strip()
    m = re.search(r"/Date\((\d+)\)/", s)
    if m:
        try:
            return datetime.datetime.fromtimestamp(int(m.group(1)) / 1000.0)
        except Exception:
            return None
    # Formato WMI DMTF: 20261202153000.000000-000
    m2 = re.match(r"^(\d{4})(\d{2})(\d{2})(\d{2})(\d{2})(\d{2})", s)
    if m2:
        try:
            return datetime.datetime(
                int(m2.group(1)), int(m2.group(2)), int(m2.group(3)),
                int(m2.group(4)), int(m2.group(5)), int(m2.group(6)),
            )
        except Exception:
            return None
    try:
        return datetime.datetime.fromisoformat(s.replace("Z", "+00:00")).replace(tzinfo=None)
    except Exception:
        return None


def _filetime_ahora_bytes() -> bytes:
    """Devuelve timestamp Windows FILETIME actual (8 bytes little-endian) para StartupApproved."""
    # Época FILETIME: 1601-01-01 en intervalos de 100 ns
    ft = int((time.time() + 11644473600.0) * 10_000_000)
    return struct.pack("<Q", max(0, ft))


# =============================================================================
# 1. GESTOR DE APLICACIONES DE ARRANQUE + AUDITORÍA MITRE T1547.001
# =============================================================================

_SISTEMA_PROTEGIDO_KW = (
    "securityhealth",
    "windows defender",
    "msascui",
    "rtkaud",
    "realtek",
    "ravbg64",
    "syntpenh",
    "etdctrl",
    "igfx",
    "nvbackend",
    "nvcontainer",
    "amdow",
    "radeonsoftware",
    "ctfmon",
    "onedrivesetup",
)

_LOLBINS_SOSPECHOSOS = (
    "mshta.exe",
    "wscript.exe",
    "cscript.exe",
    "rundll32.exe",
    "regsvr32.exe",
    "certutil.exe",
    "bitsadmin.exe",
    "installutil.exe",
)

_EXT_SCRIPTS_RIESGO = (".vbs", ".vbe", ".js", ".jse", ".hta", ".bat", ".cmd", ".ps1", ".scr", ".pif")


def _extraer_ejecutable_comando(comando: str) -> str:
    """Extrae y expande la ruta del ejecutable principal desde una línea de comando Windows."""
    raw = str(comando or "").strip()
    if not raw:
        return ""
    expandido = os.path.expandvars(raw).strip()
    if expandido.startswith('"'):
        fin = expandido.find('"', 1)
        if fin > 1:
            return expandido[1:fin].strip()
    try:
        partes = shlex.split(expandido, posix=False)
        if partes:
            cand = partes[0].strip('"').strip("'")
            if os.path.isfile(cand):
                return cand
    except Exception:
        pass
    # Heurística para rutas con espacios sin comillas (ej. C:\Program Files\App\app.exe --arg)
    m = re.match(r'^([A-Za-z]:\\.+?\.(?:exe|bat|cmd|vbs|ps1|hta|lnk|msc|dll|scr))(?:\s|$)', expandido, re.IGNORECASE)
    if m:
        return m.group(1).strip()
    return expandido.split()[0].strip('"').strip("'")


def _leer_mapa_startup_approved() -> dict[tuple[str, str, str], bool]:
    """
    Lee HKCU/HKLM\\...\\Explorer\\StartupApproved\\{Run,Run32,StartupFolder}.
    Retorna {(hive, subkey, nombre_lower): habilitada_bool}.
    """
    mapa: dict[tuple[str, str, str], bool] = {}
    if sys.platform != "win32":
        return mapa
    try:
        import winreg  # type: ignore
    except ImportError:
        return mapa

    hives = [("HKCU", winreg.HKEY_CURRENT_USER), ("HKLM", winreg.HKEY_LOCAL_MACHINE)]
    subkeys = ("Run", "Run32", "StartupFolder")
    for hive_name, hive_const in hives:
        for sk in subkeys:
            ruta = rf"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\{sk}"
            try:
                with winreg.OpenKey(hive_const, ruta, 0, winreg.KEY_READ) as k:
                    idx = 0
                    while True:
                        try:
                            val_name, val_data, _ = winreg.EnumValue(k, idx)
                            idx += 1
                            if isinstance(val_data, (bytes, bytearray)) and len(val_data) >= 1:
                                # Par (0x02, 0x06, 0x00) = habilitado; Impar (0x03, 0x01, 0x05) = deshabilitado
                                mapa[(hive_name, sk, str(val_name).lower())] = (val_data[0] % 2 == 0)
                        except OSError:
                            break
            except OSError:
                continue
    return mapa


def _verificar_firmas_lote(rutas: list[str]) -> dict[str, dict[str, str]]:
    """Verifica firma digital Authenticode en un único proceso PowerShell para rutas existentes."""
    unicas = []
    vistas: set[str] = set()
    for r in rutas:
        if r and os.path.isfile(r):
            k = os.path.normcase(r)
            if k not in vistas:
                vistas.add(k)
                unicas.append(r)
    if not unicas or sys.platform != "win32":
        return {}
    # Escapar comillas simples y limitar lote a 50 binarios únicos
    lote = unicas[:50]
    arr_ps = ", ".join("'" + p.replace("'", "''") + "'" for p in lote)
    script = (
        f"$paths = @({arr_ps}); "
        "$out = @(); "
        "foreach ($p in $paths) { "
        "  try { "
        "    $sig = Get-AuthenticodeSignature -FilePath $p -ErrorAction SilentlyContinue; "
        "    $subj = if ($sig -and $sig.SignerCertificate) { [string]$sig.SignerCertificate.Subject } else { '' }; "
        "    $st = if ($sig) { [string]$sig.Status } else { 'Unknown' }; "
        "    $out += [PSCustomObject]@{ path = $p; status = $st; subject = $subj } "
        "  } catch { } "
        "}; "
        "$out | ConvertTo-Json -Depth 2 -Compress"
    )
    data = _run_ps_json(script, timeout=14)
    if isinstance(data, dict):
        data = [data]
    firmas: dict[str, dict[str, str]] = {}
    if isinstance(data, list):
        for row in data:
            if not isinstance(row, dict):
                continue
            p = str(row.get("path") or "")
            subj = str(row.get("subject") or "")
            cn = ""
            m_cn = re.search(r"CN=([^,]+)", subj)
            if m_cn:
                cn = m_cn.group(1).strip().strip('"')
            firmas[os.path.normcase(p)] = {
                "status": str(row.get("status") or "Unknown"),
                "publicador": cn or "Sin editor verificado",
            }
    return firmas


def _clasificar_riesgo_arranque(
    nombre: str,
    comando: str,
    exe_path: str,
    firma_info: dict[str, str] | None,
) -> tuple[str, str, bool]:
    """
    Clasifica cada entrada de arranque según MITRE ATT&CK T1547.001 / T1053.005:
    Retorna (nivel_riesgo, motivo, protegido_sistema).
    """
    low_cmd = str(comando or "").lower()
    low_exe = str(exe_path or "").lower()
    low_nom = str(nombre or "").lower()
    base_exe = os.path.basename(low_exe)
    firmado_ok = bool(firma_info and firma_info.get("status") == "Valid")
    pub_low = str((firma_info or {}).get("publicador") or "").lower()

    protegido = any(k in low_nom or k in base_exe for k in _SISTEMA_PROTEGIDO_KW) or (
        firmado_ok and "microsoft windows" in pub_low and "edge" not in low_nom and "teams" not in low_nom
    )

    # Indicadores de persistencia sospechosa (MITRE T1547.001)
    if any(lb in base_exe for lb in _LOLBINS_SOSPECHOSOS):
        return "sospechoso", f"Usa binario de sistema LOLBin ({base_exe}) en arranque (MITRE T1547.001).", False
    if "powershell" in base_exe and any(f in low_cmd for f in ("-enc", "-encodedcommand", "-w hidden", "windowstyle hidden", "downloadstring")):
        return "sospechoso", "Ejecución PowerShell ofuscada u oculta en arranque (MITRE T1547.001).", False
    if any(seg in low_exe for seg in ("\\temp\\", "\\tmp\\", "\\downloads\\", "\\public\\")):
        return "sospechoso", "Ejecutable ubicado en carpeta temporal/pública (riesgo de persistencia).", False
    if any(low_exe.endswith(ext) for ext in _EXT_SCRIPTS_RIESGO) and not firmado_ok:
        return "sospechoso", f"Script sin firma digital en inicio ({os.path.basename(exe_path) or nombre}).", False
    if not exe_path or (not os.path.isfile(exe_path) and "\\" in exe_path):
        return "atencion", "Archivo destino no encontrado (entrada huérfana en registro).", False
    if not firmado_ok and any(seg in low_exe for seg in ("\\appdata\\", "\\programdata\\")):
        return "sospechoso", "Binario sin firma digital ejecutándose desde AppData/ProgramData.", False
    if not firmado_ok:
        return "atencion", "Programa de terceros sin firma Authenticode verificada.", protegido
    return "seguro", f"Firma digital válida ({(firma_info or {}).get('publicador', 'Verificado')}).", protegido


def listar_aplicaciones_arranque(incluir_tareas: bool = True) -> dict[str, Any]:
    """
    Inventario completo de aplicaciones de inicio (HKCU/HKLM Run, Startup Folders y Tareas AtLogon)
    con estado nativo de Task Manager (StartupApproved) y auditoría de firma digital.
    """
    if sys.platform != "win32":
        return {
            "ok": False,
            "items": [],
            "total": 0,
            "habilitadas": 0,
            "sospechosas": 0,
            "sin_firma": 0,
            "error": "El gestor de arranque nativo está disponible solo en Windows.",
        }
    try:
        import winreg  # type: ignore
    except ImportError:
        return {"ok": False, "items": [], "total": 0, "habilitadas": 0, "sospechosas": 0, "sin_firma": 0}

    approved = _leer_mapa_startup_approved()
    crudos: list[dict[str, Any]] = []

    # 1. Registro Run / RunOnce (HKCU y HKLM + WOW6432Node)
    reg_fuentes = [
        ("HKCU", winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", "Run", "Registro Usuario (HKCU)", False),
        ("HKCU", winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\RunOnce", "Run", "Registro Usuario RunOnce", False),
        ("HKLM", winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\Run", "Run", "Registro Equipo (HKLM)", True),
        ("HKLM", winreg.HKEY_LOCAL_MACHINE, r"Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Run", "Run32", "Registro Equipo 32-bit", True),
    ]
    for hive_nom, hive_const, reg_path, approved_sk, etiqueta_origen, req_uac in reg_fuentes:
        try:
            with winreg.OpenKey(hive_const, reg_path, 0, winreg.KEY_READ) as key:
                idx = 0
                while True:
                    try:
                        val_nom, val_cmd, _ = winreg.EnumValue(key, idx)
                        idx += 1
                        cmd_str = str(val_cmd or "").strip()
                        if not cmd_str:
                            continue
                        hab = approved.get((hive_nom, approved_sk, str(val_nom).lower()), True)
                        crudos.append({
                            "id": f"{hive_nom}:{approved_sk}:{val_nom}",
                            "nombre": str(val_nom),
                            "comando": cmd_str,
                            "exe_path": _extraer_ejecutable_comando(cmd_str),
                            "origen": etiqueta_origen,
                            "tipo": "registry",
                            "hive": hive_nom,
                            "approved_subkey": approved_sk,
                            "habilitada": hab,
                            "requiere_uac": req_uac,
                        })
                    except OSError:
                        break
        except OSError:
            continue

    # 2. Carpetas Startup (Usuario y Todos los Usuarios)
    carpetas = [
        ("HKCU", os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs\Startup"), "Carpeta Inicio Usuario", False),
        ("HKLM", os.path.join(os.environ.get("ProgramData", r"C:\ProgramData"), r"Microsoft\Windows\Start Menu\Programs\Startup"), "Carpeta Inicio Equipo", True),
    ]
    for hive_nom, carpeta, etiqueta, req_uac in carpetas:
        if not carpeta or not os.path.isdir(carpeta):
            continue
        try:
            for ent in os.scandir(carpeta):
                if not ent.is_file() or ent.name.lower() == "desktop.ini":
                    continue
                hab = approved.get((hive_nom, "StartupFolder", ent.name.lower()), True)
                crudos.append({
                    "id": f"{hive_nom}:StartupFolder:{ent.name}",
                    "nombre": Path(ent.name).stem,
                    "valor_clave": ent.name,
                    "comando": ent.path,
                    "exe_path": ent.path,
                    "origen": etiqueta,
                    "tipo": "startup_folder",
                    "hive": hive_nom,
                    "approved_subkey": "StartupFolder",
                    "habilitada": hab,
                    "requiere_uac": req_uac,
                })
        except OSError:
            continue

    # 3. Tareas programadas AtLogon de terceros (excluyendo \Microsoft\Windows\*)
    if incluir_tareas:
        ps_tasks = (
            "$res = @(); "
            "Get-ScheduledTask -ErrorAction SilentlyContinue | Where-Object { "
            "  $_.TaskPath -notlike '\\Microsoft\\Windows\\*' -and $_.State -ne 'Unknown' "
            "} | ForEach-Object { "
            "  $hasLogon = $false; "
            "  foreach ($t in $_.Triggers) { "
            "    if ($t -and ($t.CimClass.CimClassName -match 'Logon|Boot')) { $hasLogon = $true; break } "
            "  }; "
            "  if ($hasLogon) { "
            "    $act = $_.Actions | Select-Object -First 1; "
            "    $exe = if ($act -and $act.Execute) { [string]$act.Execute } else { '' }; "
            "    $arg = if ($act -and $act.Arguments) { [string]$act.Arguments } else { '' }; "
            "    $res += [PSCustomObject]@{ "
            "      name = [string]$_.TaskName; path = [string]$_.TaskPath; "
            "      enabled = ($_.State -ne 'Disabled'); cmd = ($exe + ' ' + $arg).Trim(); exe = $exe "
            "    } "
            "  } "
            "}; "
            "$res | Select-Object -First 25 | ConvertTo-Json -Depth 2 -Compress"
        )
        tareas = _run_ps_json(ps_tasks, timeout=10)
        if isinstance(tareas, dict):
            tareas = [tareas]
        if isinstance(tareas, list):
            for t in tareas:
                if not isinstance(t, dict) or not t.get("name"):
                    continue
                exe_t = os.path.expandvars(str(t.get("exe") or "").strip().strip('"'))
                crudos.append({
                    "id": f"TASK:{t.get('path', '\\')}{t.get('name')}",
                    "nombre": str(t.get("name")),
                    "task_path": str(t.get("path") or "\\"),
                    "comando": str(t.get("cmd") or exe_t),
                    "exe_path": exe_t,
                    "origen": "Tarea Programada (Logon)",
                    "tipo": "scheduled_task",
                    "hive": "TASK",
                    "approved_subkey": "",
                    "habilitada": bool(t.get("enabled", True)),
                    "requiere_uac": True,
                })

    firmas = _verificar_firmas_lote([c.get("exe_path", "") for c in crudos])
    items: list[dict[str, Any]] = []
    for c in crudos:
        exe = c.get("exe_path", "")
        f_info = firmas.get(os.path.normcase(exe)) if exe else None
        nivel, motivo, protegido = _clasificar_riesgo_arranque(c["nombre"], c["comando"], exe, f_info)
        items.append({
            **c,
            "firma_estado": (f_info or {}).get("status", "NotChecked"),
            "publicador": (f_info or {}).get("publicador", "Desconocido / Sin firma"),
            "nivel_riesgo": nivel,
            "motivo_riesgo": motivo,
            "protegido_sistema": protegido,
        })

    # Orden: sospechosos primero, luego habilitados, luego alfabético
    prio_orden = {"sospechoso": 0, "atencion": 1, "seguro": 2}
    items.sort(key=lambda x: (prio_orden.get(x["nivel_riesgo"], 2), 0 if x["habilitada"] else 1, x["nombre"].lower()))

    habilitadas = sum(1 for x in items if x["habilitada"])
    sospechosas = sum(1 for x in items if x["nivel_riesgo"] == "sospechoso" and x["habilitada"])
    sin_firma = sum(1 for x in items if x["firma_estado"] != "Valid" and x["habilitada"])

    return {
        "ok": True,
        "items": items,
        "total": len(items),
        "habilitadas": habilitadas,
        "sospechosas": sospechosas,
        "sin_firma": sin_firma,
    }


def cambiar_estado_arranque(item: dict[str, Any], habilitar: bool) -> dict[str, Any]:
    """
    Habilita o deshabilita una aplicación de arranque usando el mecanismo oficial
    Explorer\\StartupApproved (sin borrar claves) o Enable/Disable-ScheduledTask.
    """
    if sys.platform != "win32":
        return {"ok": False, "error": "Solo disponible en Windows."}

    tipo = str(item.get("tipo") or "")
    hive = str(item.get("hive") or "")
    subkey = str(item.get("approved_subkey") or "")
    val_name = str(item.get("valor_clave") or item.get("nombre") or "").strip()

    if not val_name or len(val_name) > 180:
        return {"ok": False, "error": "Nombre de entrada de arranque inválido."}

    # 1. Tarea programada (requiere UAC puntual)
    if tipo == "scheduled_task":
        t_name = str(item.get("nombre") or "").strip()
        t_path = str(item.get("task_path") or "\\").strip()
        if not t_name or not t_path.startswith("\\"):
            return {"ok": False, "error": "Identificador de tarea programada inválido."}
        sn = t_name.replace("'", "''")
        sp = t_path.replace("'", "''")
        verb = "Enable-ScheduledTask" if habilitar else "Disable-ScheduledTask"
        ps = (
            f"try {{ {verb} -TaskName '{sn}' -TaskPath '{sp}' -ErrorAction Stop | Out-Null; "
            "Write-Host 'OK: Estado de tarea programada actualizado.' -ForegroundColor Green "
            "} catch { Write-Host ('ERROR: ' + $_.Exception.Message) -ForegroundColor Red }; "
            "Start-Sleep -Seconds 2"
        )
        res = _run_elevated_ps(ps)
        if res.get("ok"):
            res["elevado"] = True
        return res

    if subkey not in ("Run", "Run32", "StartupFolder"):
        return {"ok": False, "error": "Tipo de registro StartupApproved no soportado."}

    blob = (b"\x02" + b"\x00" * 11) if habilitar else (b"\x03\x00\x00\x00" + _filetime_ahora_bytes())

    # 2. HKCU: sin UAC, directo vía winreg oficial (sincronizado con Administrador de Tareas)
    if hive == "HKCU":
        try:
            import winreg  # type: ignore
            reg_path = rf"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\{subkey}"
            with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, reg_path, 0, winreg.KEY_SET_VALUE) as key:
                winreg.SetValueEx(key, val_name, 0, winreg.REG_BINARY, blob)
            return {"ok": True, "elevado": False, "habilitada": habilitar}
        except OSError as exc:
            return {"ok": False, "error": f"No se pudo actualizar StartupApproved en HKCU: {exc}"}

    # 3. HKLM: elevación UAC puntual con script Base64 seguro
    if hive == "HKLM":
        arr_bytes = ",".join(str(b) for b in blob)
        sn = val_name.replace("'", "''")
        reg_ps = f"HKLM:\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Explorer\\StartupApproved\\{subkey}"
        ps = (
            f"try {{ if (-not (Test-Path '{reg_ps}')) {{ New-Item -Path '{reg_ps}' -Force | Out-Null }}; "
            f"[byte[]]$b = @({arr_bytes}); "
            f"Set-ItemProperty -Path '{reg_ps}' -Name '{sn}' -Value $b -Type Binary -ErrorAction Stop; "
            "Write-Host 'OK: Estado de arranque actualizado en HKLM.' -ForegroundColor Green "
            "} catch { Write-Host ('ERROR: ' + $_.Exception.Message) -ForegroundColor Red }; "
            "Start-Sleep -Seconds 2"
        )
        res = _run_elevated_ps(ps)
        if res.get("ok"):
            res["elevado"] = True
        return res

    return {"ok": False, "error": "Origen de arranque no editable."}


# =============================================================================
# 2. PUNTOS DE RESTAURACIÓN (OPCIÓN + RECOMENDACIÓN ACTIVA)
# =============================================================================

_RESTORE_TYPES = {
    0: "Instalación App",
    1: "Desinstalación App",
    10: "Cambio de Dispositivo/Driver",
    12: "Modificación de Ajustes",
    13: "Cancelación",
    16: "Punto Programado Windows",
}


def consultar_puntos_restauracion() -> dict[str, Any]:
    """
    Consulta estado de Protección del Sistema y lista puntos de restauración recientes
    sin modificar nada (solo lectura).
    """
    if sys.platform != "win32":
        return {
            "ok": False,
            "proteccion_activa": False,
            "puntos": [],
            "alerta_sin_reciente": False,
            "error": "Los puntos de restauración solo aplican a Windows.",
        }

    proteccion_activa = True
    try:
        import winreg  # type: ignore
        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE,
            r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\SystemRestore",
            0,
            winreg.KEY_READ,
        ) as k:
            try:
                val_rp, _ = winreg.QueryValueEx(k, "RPSessionInterval")
                if int(val_rp) == 0:
                    proteccion_activa = False
            except OSError:
                pass
            try:
                val_dis, _ = winreg.QueryValueEx(k, "DisableSR")
                if int(val_dis) == 1:
                    proteccion_activa = False
            except OSError:
                pass
    except OSError:
        pass

    ps = (
        "$pts = @(); "
        "try { "
        "  $raw = Get-CimInstance -Namespace root/default -ClassName SystemRestore -ErrorAction Stop; "
        "  foreach ($r in $raw) { "
        "    $pts += [PSCustomObject]@{ "
        "      seq = [int]$r.SequenceNumber; desc = [string]$r.Description; "
        "      created = [string]$r.CreationTime; rtype = [int]$r.RestorePointType "
        "    } "
        "  } "
        "} catch { "
        "  try { "
        "    $raw2 = Get-ComputerRestorePoint -ErrorAction SilentlyContinue; "
        "    foreach ($r in $raw2) { "
        "      $pts += [PSCustomObject]@{ "
        "        seq = [int]$r.SequenceNumber; desc = [string]$r.Description; "
        "        created = [string]$r.CreationTime; rtype = [int]$r.RestorePointType "
        "      } "
        "    } "
        "  } catch { } "
        "}; "
        "$pts | Sort-Object -Property seq -Descending | Select-Object -First 10 | ConvertTo-Json -Depth 2 -Compress"
    )
    raw_pts = _run_ps_json(ps, timeout=10)
    if isinstance(raw_pts, dict):
        raw_pts = [raw_pts]
    puntos: list[dict[str, Any]] = []
    ahora = datetime.datetime.now()
    if isinstance(raw_pts, list):
        for p in raw_pts:
            if not isinstance(p, dict):
                continue
            dt = _parse_dotnet_date(p.get("created"))
            dias_ant = max(0, int((ahora - dt).total_seconds() // 86400)) if dt else None
            horas_ant = max(0.0, (ahora - dt).total_seconds() / 3600.0) if dt else None
            puntos.append({
                "secuencia": int(p.get("seq") or 0),
                "descripcion": str(p.get("desc") or "Punto de Restauración")[:80],
                "fecha": dt.strftime("%d/%m/%Y %H:%M") if dt else "Fecha N/D",
                "dias_antiguedad": dias_ant,
                "horas_antiguedad": round(horas_ant, 1) if horas_ant is not None else None,
                "tipo": _RESTORE_TYPES.get(int(p.get("rtype") or 12), "Sistema"),
            })

    if puntos:
        proteccion_activa = True

    ultimo_dias = puntos[0]["dias_antiguedad"] if puntos else None
    ultimo_horas = puntos[0]["horas_antiguedad"] if puntos else None
    creado_24h = bool(ultimo_horas is not None and ultimo_horas < 24.0)
    alerta_sin_reciente = (not proteccion_activa) or (len(puntos) == 0) or (ultimo_dias is not None and ultimo_dias > 14)

    if not proteccion_activa:
        recomendacion = "Protección del Sistema desactivada en C:. Actívala y crea un punto antes de actualizar drivers o tocar ajustes."
    elif not puntos:
        recomendacion = "No se detectan puntos de restauración guardados. Crea uno ahora como red de seguridad."
    elif ultimo_dias is not None and ultimo_dias > 14:
        recomendacion = f"El último punto de restauración tiene {ultimo_dias} días. Se recomienda crear uno nuevo."
    elif creado_24h:
        recomendacion = f"Respaldo vigente: último punto creado hace {ultimo_horas:.1f} h (Windows limita 1 punto automático cada 24 h)."
    else:
        recomendacion = f"Protección saludable: último punto hace {ultimo_dias} día(s) ({puntos[0]['fecha']})."

    return {
        "ok": True,
        "proteccion_activa": proteccion_activa,
        "puntos": puntos,
        "total": len(puntos),
        "ultimo_dias": ultimo_dias,
        "creado_ultimas_24h": creado_24h,
        "alerta_sin_reciente": alerta_sin_reciente,
        "recomendacion": recomendacion,
    }


def crear_punto_restauracion(descripcion: str = "IndiServ_Pre_Mantenimiento") -> dict[str, Any]:
    """Crea un Punto de Restauración oficial vía Checkpoint-Computer con UAC puntual."""
    limpia = re.sub(r"[^A-Za-z0-9 _\-.:]", "", str(descripcion or "").strip())[:52] or "IndiServ_Pre_Mantenimiento"
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M")
    desc_final = f"{limpia}_{stamp}".replace("'", "")
    ps = (
        f"Write-Host 'Creando Punto de Restauración: {desc_final}' -ForegroundColor Cyan; "
        "try { "
        "  Enable-ComputerRestore -Drive 'C:\\' -ErrorAction SilentlyContinue; "
        f"  Checkpoint-Computer -Description '{desc_final}' -RestorePointType 'MODIFY_SETTINGS' -WarningVariable w -ErrorAction Stop; "
        "  if ($w) { Write-Host ('AVISO: ' + ($w -join ' ')) -ForegroundColor Yellow } "
        "  else { Write-Host 'OK: Punto de Restauración creado correctamente.' -ForegroundColor Green } "
        "} catch { "
        "  Write-Host ('ERROR: ' + $_.Exception.Message) -ForegroundColor Red "
        "}; "
        "Write-Host ''; Read-Host 'Presiona Enter para cerrar'"
    )
    return _run_elevated_ps(ps)


def habilitar_proteccion_sistema() -> dict[str, Any]:
    """Habilita Protección del Sistema en C: y asigna 10% máximo a VSS bajo UAC puntual."""
    ps = (
        "Write-Host 'Habilitando Protección del Sistema en unidad C: ...' -ForegroundColor Cyan; "
        "try { "
        "  Enable-ComputerRestore -Drive 'C:\\' -ErrorAction Stop; "
        "  vssadmin.exe resize shadowstorage /for=C: /on=C: /maxsize=10% | Out-Null; "
        "  Write-Host 'OK: Protección del Sistema activada en C: (límite 10%).' -ForegroundColor Green "
        "} catch { "
        "  Write-Host ('ERROR: ' + $_.Exception.Message) -ForegroundColor Red "
        "}; "
        "Write-Host ''; Read-Host 'Presiona Enter para cerrar'"
    )
    return _run_elevated_ps(ps)


def abrir_restaurar_sistema_windows() -> dict[str, Any]:
    """Abre el asistente oficial de Restaurar Sistema de Windows (rstrui.exe)."""
    if sys.platform != "win32":
        return {"ok": False, "error": "Disponible solo en Windows."}
    rstrui = _resolver_sys32("rstrui.exe")
    try:
        rc = int(ctypes.windll.shell32.ShellExecuteW(None, "open", rstrui, None, None, 1))
        if rc > 32:
            return {"ok": True}
        return {"ok": False, "error": f"No se pudo abrir Restaurar Sistema (código {rc})."}
    except Exception as exc:
        return {"ok": False, "error": f"Error abriendo rstrui.exe: {exc}"}


# =============================================================================
# A. S.M.A.R.T. Y DESGASTE REAL SSD / NVMe
# =============================================================================

def escanear_smart_discos() -> dict[str, Any]:
    """
    Lee salud real S.M.A.R.T. y contadores de fiabilidad StorageReliabilityCounter
    (temperatura °C, desgaste Wear %, horas encendido, errores I/O) sin privilegios admin.
    """
    if sys.platform != "win32":
        return {"ok": False, "smart_estado": "N/D", "smart_alerta": False, "discos": []}

    ps = (
        "$out = @(); "
        "$pred = @{}; "
        "try { "
        "  Get-CimInstance -Namespace root/wmi -ClassName MSStorageDriver_FailurePredictStatus -ErrorAction SilentlyContinue | ForEach-Object { "
        "    $pred[[string]$_.InstanceName] = [bool]$_.PredictFailure "
        "  } "
        "} catch { }; "
        "$pds = Get-PhysicalDisk -ErrorAction SilentlyContinue; "
        "foreach ($d in $pds) { "
        "  $rel = $null; "
        "  try { $rel = $d | Get-StorageReliabilityCounter -ErrorAction SilentlyContinue } catch { }; "
        "  $out += [PSCustomObject]@{ "
        "    modelo = [string]$d.FriendlyName; "
        "    media = [string]$d.MediaType; "
        "    bus = [string]$d.BusType; "
        "    salud = [string]$d.HealthStatus; "
        "    operativo = [string]($d.OperationalStatus -join ', '); "
        "    desgaste_pct = if ($rel -and $null -ne $rel.Wear) { [int]$rel.Wear } else { $null }; "
        "    temp_c = if ($rel -and $null -ne $rel.Temperature -and $rel.Temperature -gt 0) { [int]$rel.Temperature } else { $null }; "
        "    horas = if ($rel -and $null -ne $rel.PowerOnHours) { [int]$rel.PowerOnHours } else { $null }; "
        "    err_lect = if ($rel -and $null -ne $rel.ReadErrorsTotal) { [int]$rel.ReadErrorsTotal } else { 0 }; "
        "    err_escr = if ($rel -and $null -ne $rel.WriteErrorsTotal) { [int]$rel.WriteErrorsTotal } else { 0 }; "
        "    predict_fail = ($pred.Values -contains $true) "
        "  } "
        "}; "
        "$out | ConvertTo-Json -Depth 2 -Compress"
    )
    raw = _run_ps_json(ps, timeout=10)
    if isinstance(raw, dict):
        raw = [raw]
    discos: list[dict[str, Any]] = []
    alerta_crit = False
    alerta_warn = False
    desgaste_max = 0
    temp_max = 0

    if isinstance(raw, list):
        for item in raw:
            if not isinstance(item, dict):
                continue
            salud = str(item.get("salud") or "Healthy")
            wear = item.get("desgaste_pct")
            temp = item.get("temp_c")
            err_io = int(item.get("err_lect") or 0) + int(item.get("err_escr") or 0)
            pfail = bool(item.get("predict_fail"))

            if isinstance(wear, (int, float)):
                desgaste_max = max(desgaste_max, int(wear))
            if isinstance(temp, (int, float)):
                temp_max = max(temp_max, int(temp))

            if salud.lower() == "unhealthy" or pfail or (isinstance(wear, (int, float)) and wear >= 85):
                alerta_crit = True
            elif salud.lower() == "warning" or err_io > 0 or (isinstance(wear, (int, float)) and wear >= 70) or (isinstance(temp, (int, float)) and temp >= 65):
                alerta_warn = True

            discos.append({
                "modelo": str(item.get("modelo") or "Unidad Física"),
                "media": str(item.get("media") or "SSD/HDD"),
                "bus": str(item.get("bus") or ""),
                "salud": salud,
                "operativo": str(item.get("operativo") or "OK"),
                "desgaste_pct": int(wear) if isinstance(wear, (int, float)) else None,
                "vida_restante_pct": max(0, 100 - int(wear)) if isinstance(wear, (int, float)) else None,
                "temp_c": int(temp) if isinstance(temp, (int, float)) else None,
                "horas": int(item["horas"]) if isinstance(item.get("horas"), (int, float)) else None,
                "errores_io": err_io,
                "predict_fail": pfail,
            })

    if alerta_crit:
        smart_estado = f"Riesgo Crítico (Desgaste {desgaste_max}% · Respaldo urgente)"
    elif alerta_warn:
        partes = []
        if desgaste_max >= 70:
            partes.append(f"Desgaste {desgaste_max}%")
        if temp_max >= 65:
            partes.append(f"{temp_max}°C")
        smart_estado = "Advertencia S.M.A.R.T." + (f" ({', '.join(partes)})" if partes else "")
    elif discos:
        smart_estado = "OK (Saludable)"
    else:
        smart_estado = "OK"

    return {
        "ok": True,
        "smart_estado": smart_estado,
        "smart_alerta": alerta_crit or alerta_warn,
        "smart_critico": alerta_crit,
        "desgaste_max_pct": desgaste_max,
        "temp_max_c": temp_max,
        "discos": discos,
    }


# =============================================================================
# B. FORENSE DE EVENTOS CRÍTICOS Y MINIDUMPS (ÚLTIMOS 14 DÍAS)
# =============================================================================

def escanear_eventos_criticos(dias: int = 14) -> dict[str, Any]:
    """
    Lee en solo lectura el visor de eventos System de Windows (últimos N días):
    ID 41 (Kernel-Power), ID 1001 (BugCheck BSOD), ID 18/19 (WHEA hardware),
    ID 7/11/51/55/153 (errores de disco/NTFS) + escaneo de C:\\Windows\\Minidump.
    """
    if sys.platform != "win32":
        return {"ok": False, "total_criticos": 0, "eventos": [], "minidumps": []}

    dias_c = max(1, min(30, int(dias or 14)))
    ps = (
        f"$since = (Get-Date).AddDays(-{dias_c}); "
        "$ids = @(41, 1001, 18, 19, 7, 11, 51, 55, 153); "
        "$evs = @(); "
        "try { "
        "  $raw = Get-WinEvent -FilterHashtable @{ LogName='System'; Id=$ids; StartTime=$since } -MaxEvents 40 -ErrorAction SilentlyContinue; "
        "  foreach ($e in $raw) { "
        "    $prov = [string]$e.ProviderName; "
        "    $id = [int]$e.Id; "
        "    if ($id -eq 1001 -and $prov -notmatch 'BugCheck|WER') { continue }; "
        "    if ($id -in @(18,19) -and $prov -notmatch 'WHEA') { continue }; "
        "    if ($id -eq 41 -and $prov -notmatch 'Kernel-Power') { continue }; "
        "    if ($id -in @(7,11,51,55,153) -and $prov -notmatch 'disk|ntfs|storahci|stornvme|partmgr|volmgr|atapi|nvme') { continue }; "
        "    $msg = ([string]$e.Message -replace '[\\r\\n]+', ' ').Trim(); "
        "    if ($msg.Length -gt 160) { $msg = $msg.Substring(0, 160) }; "
        "    $evs += [PSCustomObject]@{ id = $id; provider = $prov; time = [string]$e.TimeCreated.ToString('dd/MM/yyyy HH:mm'); msg = $msg } "
        "  } "
        "} catch { }; "
        "$evs | ConvertTo-Json -Depth 2 -Compress"
    )
    raw = _run_ps_json(ps, timeout=10)
    if isinstance(raw, dict):
        raw = [raw]

    kp41 = bsod = whea = disk_io = 0
    eventos: list[dict[str, Any]] = []
    if isinstance(raw, list):
        for ev in raw:
            if not isinstance(ev, dict):
                continue
            eid = int(ev.get("id") or 0)
            msg = str(ev.get("msg") or "")
            if eid == 41:
                kp41 += 1
                tipo = "Apagado brusco (Kernel-Power 41)"
            elif eid == 1001:
                bsod += 1
                m_hex = re.search(r"0x[0-9a-fA-F]{6,8}", msg)
                tipo = f"Pantalla Azul BSOD ({m_hex.group(0)})" if m_hex else "Pantalla Azul BSOD (1001)"
            elif eid in (18, 19):
                whea += 1
                tipo = f"Error Hardware WHEA (ID {eid})"
            else:
                disk_io += 1
                tipo = f"Error I/O Disco/NTFS (ID {eid})"
            eventos.append({
                "id": eid,
                "tipo": tipo,
                "fecha": str(ev.get("time") or ""),
                "origen": str(ev.get("provider") or "System"),
                "detalle": msg,
            })

    # Minidumps recientes (solo lectura, tolera falta de permisos)
    minidumps: list[dict[str, str]] = []
    md_dir = os.path.join(os.environ.get("SystemRoot") or r"C:\Windows", "Minidump")
    limite_ts = time.time() - (dias_c * 86400)
    if os.path.isdir(md_dir):
        try:
            for ent in os.scandir(md_dir):
                if ent.is_file() and ent.name.lower().endswith(".dmp"):
                    st = ent.stat()
                    if st.st_mtime >= limite_ts:
                        minidumps.append({
                            "archivo": ent.name,
                            "fecha": datetime.datetime.fromtimestamp(st.st_mtime).strftime("%d/%m/%Y %H:%M"),
                        })
        except OSError:
            pass

    return {
        "ok": True,
        "dias": dias_c,
        "kernel_power_41": kp41,
        "bsod_1001": bsod,
        "whea_hw": whea,
        "disk_io": disk_io,
        "minidumps_recientes": len(minidumps),
        "minidumps": minidumps[:5],
        "total_criticos": kp41 + bsod + whea + disk_io,
        "eventos": eventos[:12],
    }


# =============================================================================
# C. SALUD REAL DE BATERÍA (LAPTOPS) Y PLAN DE ENERGÍA
# =============================================================================

def escanear_bateria_y_energia() -> dict[str, Any]:
    """
    Lee el plan de energía activo de Windows y, en laptops, calcula salud real de la batería
    (FullChargedCapacity vs DesignedCapacity) y ciclos de carga vía root\\wmi.
    """
    plan_nombre = "Desconocido"
    plan_ahorro = False
    if sys.platform == "win32":
        try:
            pcfg = _resolver_sys32("powercfg.exe")
            res = subprocess.run(
                [pcfg, "/getactivescheme"],
                capture_output=True,
                text=True,
                encoding="cp850",
                errors="replace",
                timeout=4,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            out = (res.stdout or "").strip()
            m = re.search(r"\(([^)]+)\)", out)
            if m:
                plan_nombre = m.group(1).strip()
            elif out:
                plan_nombre = out[-45:]
            low_p = plan_nombre.lower()
            plan_ahorro = any(k in low_p for k in ("economizador", "power saver", "ahorro"))
        except Exception:
            pass

    bat_ps = None
    try:
        bat_ps = psutil.sensors_battery()
    except Exception:
        bat_ps = None

    tiene_bat = bat_ps is not None
    carga_pct = round(float(bat_ps.percent), 1) if bat_ps else None
    conectada = bool(bat_ps.power_plugged) if bat_ps else None

    design_mwh = None
    full_mwh = None
    ciclos = None
    salud_pct = None

    if tiene_bat and sys.platform == "win32":
        # 1. Fuente primaria oficial sin UAC: powercfg /batteryreport /xml (elimina temporal en finally)
        import tempfile
        import xml.etree.ElementTree as ET
        tmp_xml = os.path.join(tempfile.gettempdir(), f"indiserv_bat_{os.getpid()}.xml")
        try:
            pcfg = _resolver_sys32("powercfg.exe")
            subprocess.run(
                [pcfg, "/batteryreport", "/xml", "/output", tmp_xml],
                capture_output=True,
                timeout=6,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            if os.path.isfile(tmp_xml):
                tree = ET.parse(tmp_xml)
                root_xml = tree.getroot()
                # Ignorar namespace XML si existe
                for elem in root_xml.iter():
                    tag = elem.tag.split("}")[-1]
                    if tag == "Battery":
                        for child in elem:
                            ctag = child.tag.split("}")[-1]
                            txt = (child.text or "").strip()
                            if ctag == "DesignCapacity" and txt.isdigit() and int(txt) > 0:
                                design_mwh = int(txt)
                            elif ctag == "FullChargeCapacity" and txt.isdigit() and int(txt) > 0:
                                full_mwh = int(txt)
                            elif ctag == "CycleCount" and txt.isdigit() and int(txt) > 0:
                                ciclos = int(txt)
                        if design_mwh and full_mwh:
                            salud_pct = round(min(100.0, (full_mwh / design_mwh) * 100.0), 1)
                            break
        except Exception:
            pass
        finally:
            try:
                if os.path.isfile(tmp_xml):
                    os.unlink(tmp_xml)
            except OSError:
                pass

        # 2. Respaldo CIM root\wmi si powercfg no devolvió capacidad
        if salud_pct is None:
            ps_bat = (
                "$st = Get-CimInstance -Namespace root/wmi -ClassName BatteryStaticData -ErrorAction SilentlyContinue | Select-Object -First 1; "
                "$fc = Get-CimInstance -Namespace root/wmi -ClassName BatteryFullChargedCapacity -ErrorAction SilentlyContinue | Select-Object -First 1; "
                "$cy = Get-CimInstance -Namespace root/wmi -ClassName BatteryCycleCount -ErrorAction SilentlyContinue | Select-Object -First 1; "
                "[PSCustomObject]@{ "
                "  design = if ($st) { [int]$st.DesignedCapacity } else { 0 }; "
                "  full = if ($fc) { [int]$fc.FullChargedCapacity } else { 0 }; "
                "  cycles = if ($cy) { [int]$cy.CycleCount } else { 0 } "
                "} | ConvertTo-Json -Compress"
            )
            bdata = _run_ps_json(ps_bat, timeout=6)
            if isinstance(bdata, dict):
                d_cap = int(bdata.get("design") or 0)
                f_cap = int(bdata.get("full") or 0)
                cyc = int(bdata.get("cycles") or 0)
                if d_cap > 0 and f_cap > 0:
                    design_mwh = d_cap
                    full_mwh = f_cap
                    salud_pct = round(min(100.0, (f_cap / d_cap) * 100.0), 1)
                if cyc > 0 and ciclos is None:
                    ciclos = cyc

    return {
        "ok": True,
        "plan_energia": plan_nombre,
        "plan_ahorro": plan_ahorro,
        "tiene_bateria": tiene_bat,
        "carga_pct": carga_pct,
        "conectada_ac": conectada,
        "design_mwh": design_mwh,
        "full_mwh": full_mwh,
        "salud_bateria_pct": salud_pct,
        "desgaste_bateria_pct": round(100.0 - salud_pct, 1) if salud_pct is not None else None,
        "ciclos": ciclos,
        "bateria_degradada": bool(salud_pct is not None and salud_pct < 60.0),
    }


# =============================================================================
# D. AUDITORÍA PnP (DEVICE MANAGER) Y REINICIO PENDIENTE
# =============================================================================

_PNP_CODIGOS = {
    1: "Configuración incorrecta (Código 1)",
    10: "El dispositivo no pudo iniciar (Código 10)",
    12: "Conflicto de recursos (Código 12)",
    14: "Requiere reiniciar Windows (Código 14)",
    22: "Deshabilitado manualmente (Código 22)",
    28: "Falta instalar controlador/driver (Código 28)",
    31: "Windows no pudo cargar los drivers (Código 31)",
    43: "Fallo reportado por hardware o driver (Código 43)",
    45: "Dispositivo desconectado actualmente (Código 45)",
}


def escanear_pnp_y_reinicio() -> dict[str, Any]:
    """Detecta dispositivos con error en Device Manager y banderas de reinicio pendiente."""
    if sys.platform != "win32":
        return {"ok": False, "errores_pnp": [], "errores_criticos": 0, "reinicio_pendiente": False, "motivos_reinicio": []}

    ps = (
        "$devs = @(Get-CimInstance -ClassName Win32_PnPEntity -Filter 'ConfigManagerErrorCode != 0' -ErrorAction SilentlyContinue | "
        "Select-Object -First 20 Name, PNPClass, ConfigManagerErrorCode); "
        "$devs | ConvertTo-Json -Depth 2 -Compress"
    )
    raw = _run_ps_json(ps, timeout=8)
    if isinstance(raw, dict):
        raw = [raw]
    errores_pnp: list[dict[str, Any]] = []
    if isinstance(raw, list):
        for d in raw:
            if not isinstance(d, dict):
                continue
            cod = int(d.get("ConfigManagerErrorCode") or 0)
            if cod == 0:
                continue
            errores_pnp.append({
                "nombre": str(d.get("Name") or "Dispositivo desconocido")[:90],
                "clase": str(d.get("PNPClass") or "Sistema"),
                "codigo": cod,
                "detalle": _PNP_CODIGOS.get(cod, f"Error de dispositivo Windows (Código {cod})"),
                "critico": cod not in (22, 45),
            })

    motivos_reinicio: list[str] = []
    try:
        import winreg  # type: ignore
        checks = [
            (r"SOFTWARE\Microsoft\Windows\CurrentVersion\Component Based Servicing\RebootPending", None, "Actualización de componentes (CBS)"),
            (r"SOFTWARE\Microsoft\Windows\CurrentVersion\WindowsUpdate\Auto Update\RebootRequired", None, "Windows Update esperando reinicio"),
            (r"SYSTEM\CurrentControlSet\Control\Session Manager", "PendingFileRenameOperations", "Archivos de sistema pendientes de reemplazo"),
        ]
        for path_k, val_k, desc in checks:
            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path_k, 0, winreg.KEY_READ) as k:
                    if val_k is None:
                        motivos_reinicio.append(desc)
                    else:
                        v, _ = winreg.QueryValueEx(k, val_k)
                        if v:
                            motivos_reinicio.append(desc)
            except OSError:
                continue
    except ImportError:
        pass

    return {
        "ok": True,
        "errores_pnp": errores_pnp,
        "errores_criticos": sum(1 for x in errores_pnp if x["critico"]),
        "reinicio_pendiente": bool(motivos_reinicio),
        "motivos_reinicio": motivos_reinicio,
    }


# =============================================================================
# F. INTEGRIDAD WINDOWS (DISM / SFC), WI-FI/DNS PROFUNDO Y LÍNEA BASE HISTÓRICA
# =============================================================================

def verificar_integridad_windows() -> dict[str, Any]:
    """
    Ejecuta DISM /Online /Cleanup-Image /CheckHealth (solo lectura).
    Si no tiene permisos elevados, informa limpiamente para ofrecer consola UAC segura.
    """
    if sys.platform != "win32":
        return {"ok": False, "estado": "No aplica", "detalle": "Solo disponible en Windows."}
    dism_exe = _resolver_sys32("dism.exe")
    try:
        res = subprocess.run(
            [dism_exe, "/Online", "/Cleanup-Image", "/CheckHealth"],
            capture_output=True,
            text=True,
            encoding="cp850",
            errors="replace",
            timeout=25,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        out = ((res.stdout or "") + "\n" + (res.stderr or "")).strip()
        low = out.lower()
        if res.returncode == 740 or "740" in low or "elevat" in low or "elevados" in low:
            return {
                "ok": False,
                "requiere_uac": True,
                "estado": "Requiere permiso Administrador (UAC)",
                "detalle": "DISM y SFC necesitan permiso de Administrador para inspeccionar el almacén de componentes de Windows.",
            }
        if "no component store corruption" in low or "no se detectaron daños" in low:
            return {
                "ok": True,
                "sano": True,
                "estado": "Imagen de Windows íntegra",
                "detalle": "DISM /CheckHealth confirmó que no existen daños en el almacén de componentes.",
            }
        if "repairable" in low or "reparable" in low:
            return {
                "ok": True,
                "sano": False,
                "estado": "Corrupción reparable detectada",
                "detalle": "DISM detectó daños reparables en componentes del SO. Crea un Punto de Restauración y ejecuta /RestoreHealth.",
            }
        return {
            "ok": res.returncode == 0,
            "sano": res.returncode == 0,
            "estado": "Verificación completada",
            "detalle": out[-260:] if out else f"DISM finalizó con código {res.returncode}.",
        }
    except Exception as exc:
        return {"ok": False, "estado": "Error DISM", "detalle": str(exc)}


def ejecutar_auditoria_integridad_elevada() -> dict[str, Any]:
    """Abre consola elevada (solo lectura) ejecutando DISM /CheckHealth + SFC /verifyonly."""
    ps = (
        "Write-Host '=== AUDITORIA DE INTEGRIDAD WINDOWS (SOLO LECTURA) ===' -ForegroundColor Cyan; "
        "Write-Host '[1/2] Ejecutando DISM /Online /Cleanup-Image /CheckHealth ...' -ForegroundColor Yellow; "
        "dism.exe /Online /Cleanup-Image /CheckHealth; "
        "Write-Host ''; "
        "Write-Host '[2/2] Ejecutando sfc /verifyonly (no modifica archivos)...' -ForegroundColor Yellow; "
        "sfc.exe /verifyonly; "
        "Write-Host ''; "
        "Write-Host 'Auditoria completada. Si se detectan errores, crea un Punto de Restauracion antes de reparar.' -ForegroundColor Green; "
        "Read-Host 'Presiona Enter para cerrar'"
    )
    return _run_elevated_ps(ps)


def _medir_dns_udp(servidor_ip: str, timeout: float = 1.5) -> float | None:
    """Envía una consulta DNS estándar (A www.cloudflare.com) por UDP 53 y mide latencia en ms."""
    # Cabecera DNS estándar (ID=0x1234, RD=1, QDCOUNT=1) + QNAME www.cloudflare.com + QTYPE A + QCLASS IN
    pkt = (
        b"\x12\x34\x01\x00\x00\x01\x00\x00\x00\x00\x00\x00"
        b"\x03www\x0acloudflare\x03com\x00\x00\x01\x00\x01"
    )
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.settimeout(timeout)
    try:
        t0 = time.perf_counter()
        s.sendto(pkt, (servidor_ip, 53))
        data, _ = s.recvfrom(512)
        if data and len(data) >= 12:
            return round((time.perf_counter() - t0) * 1000.0, 1)
    except OSError:
        return None
    finally:
        s.close()
    return None


def escanear_wifi_y_dns() -> dict[str, Any]:
    """Lee intensidad de señal Wi-Fi (netsh wlan) y compara latencia DNS (Sistema vs 1.1.1.1 vs 8.8.8.8)."""
    wifi: dict[str, Any] = {"conectado": False, "ssid": "", "senal_pct": None, "radio": "", "canal": "", "vel_rx_mbps": ""}
    if sys.platform == "win32":
        try:
            netsh = _resolver_sys32("netsh.exe")
            res = subprocess.run(
                [netsh, "wlan", "show", "interfaces"],
                capture_output=True,
                text=True,
                encoding="oem",
                errors="replace",
                timeout=4,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            out = res.stdout or ""
            for linea in out.splitlines():
                if ":" not in linea:
                    continue
                k, v = linea.split(":", 1)
                kl = k.strip().lower()
                vl = v.strip()
                if kl == "ssid" and vl:
                    wifi["ssid"] = vl
                    wifi["conectado"] = True
                elif ("signal" in kl or ("se" in kl and "al" in kl)) and "%" in vl:
                    m_s = re.search(r"(\d+)", vl)
                    if m_s:
                        wifi["senal_pct"] = int(m_s.group(1))
                elif "radio" in kl and vl:
                    wifi["radio"] = vl
                elif kl in ("channel", "canal") and vl:
                    wifi["canal"] = vl
                elif ("receive rate" in kl or "velocidad de recepci" in kl) and vl:
                    wifi["vel_rx_mbps"] = vl
        except Exception:
            pass

    # Comparador DNS rápido en paralelo
    dns_sys_ms: float | None = None
    try:
        t0 = time.perf_counter()
        socket.getaddrinfo("www.cloudflare.com", 443)
        dns_sys_ms = round((time.perf_counter() - t0) * 1000.0, 1)
    except OSError:
        dns_sys_ms = None

    dns_cf_ms = _medir_dns_udp("1.1.1.1", timeout=1.5)
    dns_gg_ms = _medir_dns_udp("8.8.8.8", timeout=1.5)

    mejor_dns = "Actual (Sistema)"
    cand = [(dns_cf_ms, "Cloudflare 1.1.1.1"), (dns_gg_ms, "Google 8.8.8.8")]
    validos = [(ms, nom) for ms, nom in cand if ms is not None]
    if validos:
        validos.sort(key=lambda x: x[0])
        if dns_sys_ms is None or (validos[0][0] + 15.0 < dns_sys_ms):
            mejor_dns = f"{validos[0][1]} ({validos[0][0]} ms)"

    return {
        "ok": True,
        "wifi": wifi,
        "dns_sistema_ms": dns_sys_ms,
        "dns_cloudflare_ms": dns_cf_ms,
        "dns_google_ms": dns_gg_ms,
        "recomendacion_dns": mejor_dns,
    }


def _ruta_historial_linea_base() -> Path:
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    carpeta = Path(base) / "IndiServ_Analytica"
    carpeta.mkdir(parents=True, exist_ok=True)
    return carpeta / "baseline_history.json"


def _ruta_punto_antes_servicio() -> Path:
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    carpeta = Path(base) / "IndiServ_Analytica"
    carpeta.mkdir(parents=True, exist_ok=True)
    return carpeta / "service_before.json"


def _escribir_json_privado(ruta: Path, data: Any) -> None:
    ruta.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    if os.name != "nt":
        try:
            os.chmod(ruta, 0o600)
        except OSError:
            pass


def _extraer_snapshot_metricas(hw: dict[str, Any], score: int, etiqueta: str = "") -> dict[str, Any]:
    c_libre = None
    for p in hw.get("particiones", []) or []:
        if str(p.get("letra", "")).upper().startswith("C") or str(p.get("letra", "")) == "/":
            c_libre = float(p.get("libre_gb") or 0.0)
            break

    smart = hw.get("smart_info") if isinstance(hw.get("smart_info"), dict) else {}
    evs = hw.get("eventos_criticos") if isinstance(hw.get("eventos_criticos"), dict) else {}
    bat = hw.get("bateria_energia") if isinstance(hw.get("bateria_energia"), dict) else {}
    arr = hw.get("arranque_resumen") if isinstance(hw.get("arranque_resumen"), dict) else {}
    pnp = hw.get("pnp_reinicio") if isinstance(hw.get("pnp_reinicio"), dict) else {}

    return {
        "fecha": datetime.datetime.now().strftime("%d/%m/%Y %H:%M"),
        "ts": int(time.time()),
        "etiqueta": etiqueta,
        "health_score": int(score),
        "c_libre_gb": round(c_libre, 1) if c_libre is not None else None,
        "startup_habilitadas": int(arr.get("habilitadas") or 0),
        "smart_desgaste_max": int(smart.get("desgaste_max_pct") or 0),
        "bateria_salud_pct": bat.get("salud_bateria_pct"),
        "errores_14d": int(evs.get("total_criticos") or 0),
        "pnp_errores": int(pnp.get("errores_criticos") or 0),
    }


def _calcular_deltas_snapshot(actual: dict[str, Any], base_ref: dict[str, Any] | None) -> dict[str, Any]:
    if not isinstance(base_ref, dict):
        return {}
    deltas: dict[str, Any] = {
        "health_score": int(actual.get("health_score") or 0) - int(base_ref.get("health_score") or 0),
        "startup_habilitadas": int(actual.get("startup_habilitadas") or 0) - int(base_ref.get("startup_habilitadas") or 0),
        "errores_14d": int(actual.get("errores_14d") or 0) - int(base_ref.get("errores_14d") or 0),
        "pnp_errores": int(actual.get("pnp_errores") or 0) - int(base_ref.get("pnp_errores") or 0),
        "smart_desgaste_max": int(actual.get("smart_desgaste_max") or 0) - int(base_ref.get("smart_desgaste_max") or 0),
    }
    if actual.get("c_libre_gb") is not None and base_ref.get("c_libre_gb") is not None:
        deltas["c_libre_gb"] = round(float(actual["c_libre_gb"]) - float(base_ref["c_libre_gb"]), 1)
    else:
        deltas["c_libre_gb"] = None
    if actual.get("bateria_salud_pct") is not None and base_ref.get("bateria_salud_pct") is not None:
        deltas["bateria_salud_pct"] = round(
            float(actual["bateria_salud_pct"]) - float(base_ref["bateria_salud_pct"]), 1
        )
    else:
        deltas["bateria_salud_pct"] = None
    return deltas


def _leer_punto_antes_guardado() -> dict[str, Any] | None:
    ruta = _ruta_punto_antes_servicio()
    try:
        if ruta.is_file():
            raw = json.loads(ruta.read_text(encoding="utf-8", errors="replace"))
            if isinstance(raw, dict) and raw.get("fecha"):
                return raw
    except Exception:
        pass
    return None


def fijar_linea_base_manual(
    hw: dict[str, Any], score: int, etiqueta: str = "Antes del servicio"
) -> dict[str, Any]:
    """Fija explícitamente el snapshot 'Antes del servicio' para compararlo luego del mantenimiento."""
    snap = _extraer_snapshot_metricas(hw, score, etiqueta=etiqueta)
    try:
        _escribir_json_privado(_ruta_punto_antes_servicio(), snap)
    except OSError as exc:
        return {"ok": False, "error": f"No se pudo guardar punto de referencia: {exc}"}
    return {
        "ok": True,
        "antes": snap,
        "actual": snap,
        "deltas": _calcular_deltas_snapshot(snap, snap),
        "mensaje": f"Punto '{etiqueta}' fijado ({snap['fecha']}).",
    }


def leer_comparativa_antes_despues(hw: dict[str, Any], score: int) -> dict[str, Any]:
    """Compara la telemetría actual contra el punto 'Antes del servicio' (o el snapshot previo)."""
    actual = _extraer_snapshot_metricas(hw, score, etiqueta="Después / Actual")
    antes = _leer_punto_antes_guardado()
    origen = "manual"
    if not antes:
        origen = "automatico"
        ruta = _ruta_historial_linea_base()
        try:
            if ruta.is_file():
                raw = json.loads(ruta.read_text(encoding="utf-8", errors="replace"))
                if isinstance(raw, list) and raw:
                    antes = raw[0] if len(raw) > 1 else raw[-1]
        except Exception:
            antes = None

    deltas = _calcular_deltas_snapshot(actual, antes)
    return {
        "ok": True,
        "origen": origen,
        "tiene_antes_manual": origen == "manual" and antes is not None,
        "antes": antes,
        "actual": actual,
        "deltas": deltas,
    }


def registrar_y_comparar_linea_base(hw: dict[str, Any], score: int) -> dict[str, Any]:
    """
    Guarda un snapshot local anónimo (sin PII ni DNI) y calcula diferencias contra el escaneo anterior.
    """
    actual = _extraer_snapshot_metricas(hw, score)

    ruta = _ruta_historial_linea_base()
    hist: list[dict[str, Any]] = []
    try:
        if ruta.is_file():
            raw = json.loads(ruta.read_text(encoding="utf-8", errors="replace"))
            if isinstance(raw, list):
                hist = [x for x in raw if isinstance(x, dict)]
    except Exception:
        hist = []

    previo = hist[-1] if hist else None
    cambios: list[str] = []
    if previo:
        ds = actual["health_score"] - int(previo.get("health_score") or actual["health_score"])
        if abs(ds) >= 3:
            signo = "+" if ds > 0 else ""
            cambios.append(f"Score de Salud: {signo}{ds} pts ({previo.get('health_score')} → {actual['health_score']})")

        if actual["c_libre_gb"] is not None and previo.get("c_libre_gb") is not None:
            dg = round(actual["c_libre_gb"] - float(previo["c_libre_gb"]), 1)
            if abs(dg) >= 1.5:
                cambios.append(f"Espacio libre en C:: {'+' if dg > 0 else ''}{dg} GB")

        da = actual["startup_habilitadas"] - int(previo.get("startup_habilitadas") or 0)
        if da != 0:
            cambios.append(f"Apps de inicio habilitadas: {'+' if da > 0 else ''}{da} ({actual['startup_habilitadas']} activas)")

        dw = actual["smart_desgaste_max"] - int(previo.get("smart_desgaste_max") or 0)
        if dw > 0:
            cambios.append(f"Desgaste SSD S.M.A.R.T.: +{dw}% ({actual['smart_desgaste_max']}%)")

        de = actual["errores_14d"] - int(previo.get("errores_14d") or 0)
        if de > 0:
            cambios.append(f"Eventos críticos Windows (14 d): +{de} nuevos")

        if actual["bateria_salud_pct"] is not None and previo.get("bateria_salud_pct") is not None:
            db = round(float(actual["bateria_salud_pct"]) - float(previo["bateria_salud_pct"]), 1)
            if db <= -2.0:
                cambios.append(f"Salud de batería: {db}% ({actual['bateria_salud_pct']}%)")

    # Evitar duplicar registros si el re-escaneo fue hace menos de 10 minutos con iguales métricas
    guardar = True
    if previo and (actual["ts"] - int(previo.get("ts") or 0)) < 600 and not cambios:
        guardar = False

    if guardar:
        hist.append(actual)
        hist = hist[-15:]
        try:
            _escribir_json_privado(ruta, hist)
        except OSError:
            pass

    antes_manual = _leer_punto_antes_guardado()
    ref_comp = antes_manual or previo or (hist[0] if hist else None)

    return {
        "ok": True,
        "total_snapshots": len(hist),
        "fecha_anterior": previo.get("fecha") if previo else None,
        "cambios": cambios,
        "actual": actual,
        "previo": previo,
        "antes_manual": antes_manual,
        "referencia": ref_comp,
        "deltas": _calcular_deltas_snapshot(actual, ref_comp),
        "resumen": (
            f"Comparado vs {previo['fecha']}: " + " · ".join(cambios)
            if previo and cambios
            else (
                f"Sin variaciones relevantes desde el último escaneo ({previo['fecha']})."
                if previo
                else "Primera línea base guardada hoy para futuras comparaciones."
            )
        ),
    }


# =============================================================================
# RECOLECTOR EXPERTO CONCURRENTE + E. AUTO-DIAGNÓSTICO EXPRESS
# =============================================================================

def escanear_telemetria_experta_rapida() -> dict[str, Any]:
    """
    Ejecuta en paralelo todos los sensores expertos de solo lectura (A, B, C, D,
    Arranque, Puntos de Restauración y Wi-Fi/DNS) con aislamiento de errores.
    """
    def _seguro(fn, defecto):
        try:
            return fn()
        except Exception:
            return defecto

    with ThreadPoolExecutor(max_workers=6) as pool:
        f_smart = pool.submit(_seguro, escanear_smart_discos, {"ok": False, "smart_estado": "OK", "smart_alerta": False, "discos": []})
        f_evs = pool.submit(_seguro, escanear_eventos_criticos, {"ok": False, "total_criticos": 0, "eventos": []})
        f_bat = pool.submit(_seguro, escanear_bateria_y_energia, {"ok": False, "plan_energia": "N/D", "tiene_bateria": False})
        f_pnp = pool.submit(_seguro, escanear_pnp_y_reinicio, {"ok": False, "errores_pnp": [], "errores_criticos": 0, "reinicio_pendiente": False})
        f_rst = pool.submit(_seguro, consultar_puntos_restauracion, {"ok": False, "proteccion_activa": False, "puntos": [], "alerta_sin_reciente": False})
        f_arr = pool.submit(_seguro, lambda: listar_aplicaciones_arranque(incluir_tareas=True), {"ok": False, "items": [], "total": 0, "habilitadas": 0, "sospechosas": 0})
        f_net = pool.submit(_seguro, escanear_wifi_y_dns, {"ok": False, "wifi": {"conectado": False}})

        smart = f_smart.result()
        evs = f_evs.result()
        bat = f_bat.result()
        pnp = f_pnp.result()
        rst = f_rst.result()
        arr = f_arr.result()
        net = f_net.result()

    return {
        "smart_estado": smart.get("smart_estado", "OK"),
        "smart_info": smart,
        "eventos_criticos": evs,
        "bateria_energia": bat,
        "pnp_reinicio": pnp,
        "puntos_restauracion": rst,
        "arranque_resumen": arr,
        "wifi_dns": net,
    }


def ejecutar_autodiagnostico_express(hw: dict[str, Any] | None) -> dict[str, Any]:
    """
    Motor E: Auto-Diagnóstico Express con Explicación Causal.
    Cruza EvaluadorTelemetria + sensores A/B/C/D/F + Arranque + Puntos de Restauración,
    preselecciona los síntomas reales de MatrizSintomas y genera un ranking explicable.
    """
    from core.diagnostico import EvaluadorTelemetria, MatrizSintomas

    hw = hw or {}
    evidencias_base = EvaluadorTelemetria.evaluar(hw)
    sintomas_idx: set[int] = set()
    trazas: list[dict[str, Any]] = []

    smart = hw.get("smart_info") if isinstance(hw.get("smart_info"), dict) else {}
    evs = hw.get("eventos_criticos") if isinstance(hw.get("eventos_criticos"), dict) else {}
    bat = hw.get("bateria_energia") if isinstance(hw.get("bateria_energia"), dict) else {}
    pnp = hw.get("pnp_reinicio") if isinstance(hw.get("pnp_reinicio"), dict) else {}
    rst = hw.get("puntos_restauracion") if isinstance(hw.get("puntos_restauracion"), dict) else {}
    arr = hw.get("arranque_resumen") if isinstance(hw.get("arranque_resumen"), dict) else {}
    wnet = hw.get("wifi_dns") if isinstance(hw.get("wifi_dns"), dict) else {}

    # 1. Evidencias de sensores base + correlación con índices de MatrizSintomas (0..14)
    for ev in evidencias_base:
        cods = ev.get("codigos") or []
        trazas.append({
            "nivel": ev.get("nivel", "info"),
            "area": "Telemetría / Reglas",
            "titulo": ev.get("texto", ""),
            "codigo_dictamen": cods[0] if cods else None,
        })
        if any(c in (301, 302) for c in cods):
            sintomas_idx.add(5)  # Temperatura / throttling CPU
        if any(c in (601, 603) for c in cods):
            sintomas_idx.add(7)  # Sistema lento
        if 602 in cods:
            sintomas_idx.add(8)  # Disco al 100% / saturado
        if any(c in (701, 702) for c in cods):
            sintomas_idx.add(9)  # RAM al límite / inestable
        if any(c in (202, 204) for c in cods):
            sintomas_idx.add(10)  # GPU
        if 502 in cods:
            sintomas_idx.add(13)  # Errores disco
        if any(c in (801, 802, 803) for c in cods):
            sintomas_idx.add(14)  # Red inestable

    # 2. Eventos críticos Windows (B)
    if int(evs.get("bsod_1001") or 0) > 0 or int(evs.get("minidumps_recientes") or 0) > 0:
        sintomas_idx.add(3)  # Pantallas azules BSOD
    if int(evs.get("kernel_power_41") or 0) > 0:
        sintomas_idx.add(12)  # Apagados bruscos
        sintomas_idx.add(4)   # Reinicios aleatorios
    if int(evs.get("whea_hw") or 0) > 0:
        sintomas_idx.add(3)
        sintomas_idx.add(4)
    if int(evs.get("disk_io") or 0) > 0 or smart.get("smart_alerta"):
        sintomas_idx.add(13)

    # 3. PnP GPU / Red (D)
    for err_d in (pnp.get("errores_pnp") or []):
        if not err_d.get("critico"):
            continue
        cls_l = str(err_d.get("clase") or "").lower()
        nom_l = str(err_d.get("nombre") or "").lower()
        if "display" in cls_l or "video" in nom_l or "nvidia" in nom_l or "radeon" in nom_l:
            sintomas_idx.add(10)
        elif "net" in cls_l or "wi-fi" in nom_l or "ethernet" in nom_l:
            sintomas_idx.add(14)
        else:
            sintomas_idx.add(7)

    # 4. Ranking causal ponderado
    sintomas_ordenados = sorted(sintomas_idx)
    ranking = MatrizSintomas.calcular_probabilidades(sintomas_ordenados)[:3]

    # Acciones rápidas priorizadas
    acciones_sugeridas: list[dict[str, str]] = []
    if rst.get("alerta_sin_reciente"):
        acciones_sugeridas.append({
            "tipo": "restore_point",
            "titulo": "Crear Punto de Restauración preventivo",
            "detalle": str(rst.get("recomendacion") or "Sin respaldo reciente en Windows."),
        })
    if int(arr.get("sospechosas") or 0) > 0:
        acciones_sugeridas.append({
            "tipo": "startup_manager",
            "titulo": f"Revisar {arr['sospechosas']} entrada(s) sospechosa(s) en Arranque",
            "detalle": "Se detectaron ejecutables sin firma o rutas riesgosas al iniciar Windows (MITRE T1547.001).",
        })
    elif int(arr.get("habilitadas") or 0) > 8:
        acciones_sugeridas.append({
            "tipo": "startup_manager",
            "titulo": f"Optimizar arranque ({arr['habilitadas']} apps habilitadas)",
            "detalle": "Desactivar programas innecesarios reduce el tiempo de encendido y consumo de RAM.",
        })
    if pnp.get("reinicio_pendiente"):
        acciones_sugeridas.append({
            "tipo": "info",
            "titulo": "Reiniciar Windows para completar actualizaciones pendientes",
            "detalle": ", ".join(pnp.get("motivos_reinicio") or ["Windows Update pendiente"]),
        })
    if bat.get("plan_ahorro"):
        acciones_sugeridas.append({
            "tipo": "info",
            "titulo": f"Plan de energía restrictivo activo ({bat.get('plan_energia')})",
            "detalle": "Cambiar a 'Equilibrado' o 'Alto rendimiento' elimina recortes artificiales de frecuencia CPU.",
        })
    wifi_s = (wnet.get("wifi") or {}).get("senal_pct")
    if isinstance(wifi_s, int) and wifi_s < 50:
        acciones_sugeridas.append({
            "tipo": "info",
            "titulo": f"Señal Wi-Fi débil ({wifi_s}%)",
            "detalle": "Acércate al router, cambia a banda 5 GHz limpia o usa cable Ethernet para bajar latencia.",
        })

    if not trazas and not ranking:
        veredicto = "Equipo en estado nominal — sin anomalías críticas detectadas"
        nivel_global = "ok"
    elif any(t["nivel"] == "err" for t in trazas) or smart.get("smart_critico") or int(evs.get("bsod_1001") or 0) > 0:
        veredicto = "Hallazgos críticos detectados — acción recomendada"
        nivel_global = "err"
    else:
        veredicto = f"{len(trazas)} observación(es) preventiva(s) detectada(s)"
        nivel_global = "warn"

    return {
        "ok": True,
        "veredicto": veredicto,
        "nivel_global": nivel_global,
        "sintomas_detectados": sintomas_ordenados,
        "sintomas_nombres": [MatrizSintomas.SINTOMAS[i] for i in sintomas_ordenados],
        "ranking_causas": ranking,
        "evidencias_trazables": trazas,
        "acciones_sugeridas": acciones_sugeridas,
    }
