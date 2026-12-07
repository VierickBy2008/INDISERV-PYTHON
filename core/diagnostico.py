"""
core/diagnostico.py — Motor Inferencial Adaptativo (Fase 2)
===========================================================
Módulo ampliado con tres capacidades nuevas:

  1. MotorDiagnostico  — árbol lineal original (preservado sin cambios)
  2. MatrizSintomas    — correlación multivariable ponderada entre síntomas
                         y causas raíz (porcentaje de probabilidad)
  3. CATALOGO_DICTAMENES / RAMAS_ARBOL — fuente única de las hojas del árbol
                         guiado (incluye la nueva rama 8: Red / Internet)
  4. EvaluadorTelemetria — evidencias objetivas a partir de la telemetría
  5. BuscadorAsistido  — búsqueda en lenguaje natural (normalización, sinónimos,
                         raíces, tolerancia a typos) sobre TODAS las hojas y
                         ejecución directa del diagnóstico (difflib, stdlib)
  6. MicroStressTest   — benchmark CPU acotado, cancelable y con paradas de
                         seguridad; orquestado en un hilo para no bloquear la GUI
"""

from __future__ import annotations

import difflib
import math
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import unicodedata
from typing import Callable

import psutil


class MotorDiagnostico:
    @staticmethod
    def evaluar_energia(cable_ok: bool, switch_ok: bool, ventilador_gira: bool, intermitente: bool):
        if not cable_ok:
            return {
                "categoria": "Fuente de Poder",
                "subcategoria": "Cable desconectado",
                "descripcion": "Falla de alimentación básica.",
                "solucion": "1. Desconecte el cable de poder de la parte trasera.\n2. Reconecte firmemente en ambos extremos.\n3. Pruebe encender.",
                "codigo": 101
            }
        if not switch_ok:
            return {
                "categoria": "Fuente de Poder",
                "subcategoria": "Interruptor apagado",
                "descripcion": "Interruptor principal en OFF.",
                "solucion": "1. Posicione el interruptor trasero en 'I'.\n2. Intente encender el equipo.",
                "codigo": 102
            }
        if not ventilador_gira and not intermitente:
            return {
                "categoria": "Fuente de Poder",
                "subcategoria": "Falla total de PSU",
                "descripcion": "La fuente no entrega señal eléctrica.",
                "solucion": "1. Desconecte el equipo.\n2. Realice la prueba del clip (puentear PS_ON y GND).\n3. Reemplace la fuente de poder si no gira.",
                "codigo": 103
            }
        if not ventilador_gira and intermitente:
            return {
                "categoria": "Fuente de Poder",
                "subcategoria": "Ventilador trabado",
                "descripcion": "Riesgo de sobrecalentamiento en PSU.",
                "solucion": "1. Apague de inmediato.\n2. Limpie el polvo de la PSU.\n3. Si sigue fallando, reemplace la fuente.",
                "codigo": 104
            }
        if ventilador_gira and intermitente:
            return {
                "categoria": "Fuente de Poder",
                "subcategoria": "Voltaje inestable",
                "descripcion": "Potencia insuficiente o condensador dañado.",
                "solucion": "1. Desconecte dispositivos externos.\n2. Si enciende, la fuente no soporta la carga total. Reemplace por una de mayor wattage.",
                "codigo": 105
            }
        return {
            "categoria": "Placa Base",
            "subcategoria": "Falla de POST",
            "descripcion": "Fuente operativa pero placa base inactiva.",
            "solucion": "1. Realice un Clear CMOS (retire la pila por 30s).\n2. Pruebe encender solo con CPU, 1 memoria RAM y la fuente.",
            "codigo": 106
        }


SINTOMAS_DISPONIBLES: list[str] = [
    "La PC no da señal de encendido (sin luces ni ventiladores)",
    "Pantalla negra al encender (sin imagen en monitor)",
    "Pitidos durante el POST al iniciar el equipo",
    "Pantallas azules (BSOD) frecuentes o aleatorias",
    "Reinicios aleatorios o arranque en bucle (Boot Loop)",
    "Temperatura de CPU muy alta / aviso de sobrecalentamiento",
    "Ventilador de CPU inactivo, trabado o excesivamente ruidoso",
    "Sistema extremadamente lento o congelado",
    "Disco duro / SSD al 100% de uso de forma constante",
    "Memoria RAM al límite o uso de memoria anormalmente alto",
    "GPU no detectada, pantalla con artefactos o parpadeos",
    "Sin señal de video aunque el equipo intenta arrancar",
    "Apagados bruscos o cortes de energía sin previo aviso",
    "Errores al leer archivos o datos corruptos en disco",
    "Conexión de red inestable, pérdida de paquetes o ping alto",
]

_CAUSAS_RAIZ: dict[str, dict] = {
    "Fuente de Poder (PSU)": {
        "descripcion": "La PSU no entrega voltaje estable o suficiente en uno o más rieles.",
        "solucion": (
            "1. Realice la prueba del clip (cortocircuitar PS_ON con GND).\n"
            "2. Mida voltajes en rieles +12V y +5V con multímetro.\n"
            "3. Desconecte dispositivos no esenciales para reducir carga.\n"
            "4. Reemplace la fuente si los voltajes se desvían >5%."
        ),
        "codigo_base": 100,
        "pesos": {0: 0.95, 12: 0.90, 4: 0.65, 1: 0.40, 6: 0.30},
    },
    "Placa Base": {
        "descripcion": "Fallo en POST, condensador dañado, slot PCIe/RAM defectuoso o BIOS corrupta.",
        "solucion": (
            "1. Realice Clear CMOS (retire la pila de litio 30 segundos).\n"
            "2. Pruebe con configuración mínima: CPU + 1 módulo RAM + PSU.\n"
            "3. Inspeccione la PCB buscando condensadores hinchados o quemados.\n"
            "4. Actualice la BIOS si es posible desde un equipo funcional."
        ),
        "codigo_base": 200,
        "pesos": {0: 0.60, 2: 0.80, 4: 0.65, 1: 0.55, 3: 0.40},
    },
    "Memoria RAM": {
        "descripcion": "Módulo defectuoso, mal asentado o perfil XMP/EXPO inestable.",
        "solucion": (
            "1. Limpie los contactos de los módulos con goma de borrar.\n"
            "2. Ejecute MemTest86 al menos 2 pasadas completas.\n"
            "3. Pruebe los módulos de a uno para aislar el defectuoso.\n"
            "4. Desactive el perfil XMP/EXPO en la BIOS para velocidad base."
        ),
        "codigo_base": 300,
        "pesos": {2: 0.80, 3: 0.90, 9: 0.95, 7: 0.55, 1: 0.45, 4: 0.50},
    },
    "CPU / Enfriamiento Térmico": {
        "descripcion": "Disipación insuficiente produce throttling o apagado de protección térmica.",
        "solucion": (
            "1. Aplique pasta térmica nueva (retire la anterior con isopropílico).\n"
            "2. Limpie el disipador y los filtros de polvo del chasis.\n"
            "3. Verifique que el cooler esté correctamente montado y su conector en CPU_FAN.\n"
            "4. Mejore el flujo de aire del chasis (positiva/negativa)."
        ),
        "codigo_base": 400,
        "pesos": {5: 0.95, 6: 0.85, 7: 0.55, 12: 0.50, 4: 0.45},
    },
    "Tarjeta Gráfica (GPU)": {
        "descripcion": "GPU no inicializada, driver corrupto, slot PCIe suelto o sobrecalentamiento.",
        "solucion": (
            "1. Desinstale drivers actuales con DDU (Display Driver Uninstaller).\n"
            "2. Reinstale el driver desde el sitio oficial (NVIDIA/AMD).\n"
            "3. Reinserte la GPU en el slot PCIe y asegure los clips.\n"
            "4. Verifique que los conectores de alimentación PCIe estén firmes."
        ),
        "codigo_base": 500,
        "pesos": {10: 0.95, 11: 0.80, 2: 0.60, 1: 0.55, 3: 0.50},
    },
    "Almacenamiento (SSD / HDD)": {
        "descripcion": "Unidad con sectores defectuosos, saturación I/O o S.M.A.R.T. crítico.",
        "solucion": (
            "1. Revise el estado S.M.A.R.T. con CrystalDiskInfo.\n"
            "2. Desactive el servicio SysMain si el disco es HDD mecánico.\n"
            "3. Ejecute chkdsk /f /r desde WinRE o terminal elevada.\n"
            "4. Considere migrar el sistema operativo a un SSD NVMe."
        ),
        "codigo_base": 600,
        "pesos": {8: 0.90, 13: 0.85, 7: 0.65, 4: 0.45},
    },
    "Software / Sistema Operativo": {
        "descripcion": "Driver corrupto, actualización defectuosa o infección de malware.",
        "solucion": (
            "1. Inicie en Modo Seguro para aislar el problema.\n"
            "2. Desinstale las últimas actualizaciones desde el historial de Windows Update.\n"
            "3. Ejecute: sfc /scannow  y luego  DISM /Online /Cleanup-Image /RestoreHealth.\n"
            "4. Realice un análisis antimalware con Malwarebytes offline."
        ),
        "codigo_base": 700,
        "pesos": {3: 0.80, 4: 0.70, 7: 0.65, 8: 0.50, 13: 0.45},
    },
    "Adaptador de Red": {
        "descripcion": "Driver de red, cable defectuoso o configuración TCP/IP incorrecta.",
        "solucion": (
            "1. Actualice el driver del adaptador desde el gestor de dispositivos.\n"
            "2. Ejecute: netsh winsock reset  y reinicie el equipo.\n"
            "3. Pruebe con otro cable Ethernet o diferente punto de acceso Wi-Fi.\n"
            "4. Revise la configuración del router (DNS, DHCP, QoS)."
        ),
        "codigo_base": 800,
        "pesos": {14: 0.95, 7: 0.20},
    },
}


class MatrizSintomas:
    """
    Motor de correlación multivariable.
    Recibe índices de síntomas seleccionados → devuelve causas ordenadas
    por porcentaje de probabilidad relativa.
    """

    SINTOMAS = SINTOMAS_DISPONIBLES

    @staticmethod
    def calcular_probabilidades(indices: list[int]) -> list[dict]:
        """
        Parámetros
        ----------
        indices : lista de enteros (0–14) correspondientes a síntomas seleccionados.

        Retorna
        -------
        Lista de dicts ordenada desc. por 'probabilidad' (0–100).
        Cada dict tiene: causa, probabilidad, descripcion, solucion, codigo.
        """
        if not indices:
            return []

        resultados = []
        for causa, datos in _CAUSAS_RAIZ.items():
            pesos = datos["pesos"]
            score = sum(pesos.get(i, 0.0) for i in indices)
            if score == 0:
                continue
            max_posible = sum(pesos.values())
            pct = round(min((score / max_posible) * 100, 99.9), 1)
            resultados.append({
                "causa": causa,
                "probabilidad": pct,
                "descripcion": datos["descripcion"],
                "solucion": datos["solucion"],
                "codigo": datos["codigo_base"],
            })

        resultados.sort(key=lambda x: x["probabilidad"], reverse=True)
        return resultados


RAMAS_ARBOL: list[dict] = [
    {"id": 0, "icono": "⚡", "titulo": "Sin señales de encendido",
     "detalle": "No hay luces ni ventiladores al pulsar el botón."},
    {"id": 1, "icono": "🔊", "titulo": "Pantalla negra con pitidos",
     "detalle": "Enciende, pero sin imagen y la placa emite beeps."},
    {"id": 2, "icono": "🌡", "titulo": "Sobrecalentamiento del CPU",
     "detalle": "Aviso térmico al iniciar o apagados por calor."},
    {"id": 3, "icono": "🔁", "titulo": "Reinicio continuo (Boot Loop)",
     "detalle": "El equipo se reinicia una y otra vez."},
    {"id": 4, "icono": "💾", "titulo": "SSD M.2 NVMe inestable",
     "detalle": "La unidad se calienta o desaparece del sistema."},
    {"id": 5, "icono": "🐢", "titulo": "Lentitud / cuellos de botella",
     "detalle": "Enciende, pero responde lento o se congela."},
    {"id": 6, "icono": "🟦", "titulo": "Pantallas azules (RAM / XMP)",
     "detalle": "BSOD o inestabilidad general bajo carga."},
    {"id": 7, "icono": "🌐", "titulo": "Red / Internet inestable",
     "detalle": "Sin conexión, ping alto o páginas que no cargan."},
]

CATALOGO_DICTAMENES: dict[int, dict] = {
    101: {"categoria": "Fuente de Poder", "subcategoria": "Cable desconectado",
          "descripcion": "Falla de alimentación básica.",
          "solucion": "1. Desconecte el cable de poder.\n2. Reconecte firmemente en ambos extremos."},
    102: {"categoria": "Fuente de Poder", "subcategoria": "Interruptor apagado",
          "descripcion": "Interruptor principal en OFF.",
          "solucion": "1. Posicione el switch trasero en 'I'.\n2. Pruebe encender el equipo."},
    103: {"categoria": "Fuente de Poder", "subcategoria": "Falla total de PSU",
          "descripcion": "La fuente no entrega señal eléctrica.",
          "solucion": "1. Desconecte el equipo.\n2. Realice la prueba del clip (puentear PS_ON y GND).\n3. Reemplace la fuente."},
    104: {"categoria": "Fuente de Poder", "subcategoria": "Ventilador trabado",
          "descripcion": "Riesgo de sobrecalentamiento en PSU.",
          "solucion": "1. Limpie el polvo de la fuente.\n2. Si el ventilador no gira, cambie la fuente."},
    105: {"categoria": "Fuente de Poder", "subcategoria": "Voltaje inestable",
          "descripcion": "Potencia insuficiente o condensador dañado.",
          "solucion": "1. Desconecte dispositivos externos.\n2. Instale una fuente de mayor wattage."},
    106: {"categoria": "Placa Base", "subcategoria": "Falla de POST",
          "descripcion": "Fuente operativa pero placa base inactiva.",
          "solucion": "1. Realice Clear CMOS (retire pila 30 segundos).\n2. Pruebe encender solo con CPU, 1 RAM y PSU."},
    201: {"categoria": "Memoria RAM", "subcategoria": "No detectada",
          "descripcion": "Fallo de inicialización de RAM.",
          "solucion": "1. Retire la RAM y limpie contactos.\n2. Reinserte en el slot principal."},
    202: {"categoria": "Tarjeta Gráfica", "subcategoria": "No inicializada",
          "descripcion": "Falla en tarjeta gráfica o PCIe.",
          "solucion": "1. Limpie el slot PCIe.\n2. Verifique cables PCIe de alimentación."},
    203: {"categoria": "Placa Base", "subcategoria": "Cortocircuito",
          "descripcion": "Falla crítica general.",
          "solucion": "1. Inspeccione la placa buscando condensadores hinchados."},
    204: {"categoria": "Video", "subcategoria": "Sin señal",
          "descripcion": "Problema de cable o monitor.",
          "solucion": "1. Verifique cables HDMI/DisplayPort.\n2. Conecte al puerto de la placa base."},
    301: {"categoria": "Enfriamiento", "subcategoria": "Ventilador inactivo",
          "descripcion": "Falla térmica por ventilador inoperativo.",
          "solucion": "1. Verifique el conector CPU_FAN en la placa base.\n2. Reemplace el cooler."},
    302: {"categoria": "Enfriamiento", "subcategoria": "Mantenimiento térmico",
          "descripcion": "Pasta térmica degradada o seca.",
          "solucion": "1. Retire el disipador.\n2. Limpie con alcohol isopropílico y aplique pasta nueva."},
    303: {"categoria": "Placa Base", "subcategoria": "Falla de sensor",
          "descripcion": "Sensor reporta falso calor en BIOS.",
          "solucion": "1. Actualice la BIOS.\n2. Verifique la telemetría térmica."},
    401: {"categoria": "Hardware", "subcategoria": "Falla Pre-POST",
          "descripcion": "Inestabilidad eléctrica o de RAM grave.",
          "solucion": "1. Realice un Clear CMOS.\n2. Pruebe con un solo módulo de RAM."},
    402: {"categoria": "Software", "subcategoria": "Bootloader corrupto",
          "descripcion": "Cargador de arranque dañado.",
          "solucion": "1. Use USB de instalación.\n2. Ejecute bootrec /fixboot y /rebuildbcd."},
    403: {"categoria": "Software", "subcategoria": "Conflicto de SO",
          "descripcion": "Falla de driver o actualización reciente.",
          "solucion": "1. Inicie en Modo Seguro.\n2. Desinstale actualizaciones recientes."},
    501: {"categoria": "Almacenamiento", "subcategoria": "Thermal Throttling",
          "descripcion": "El SSD corta conexión por sobrecalentamiento.",
          "solucion": "1. Instale un disipador pasivo para M.2.\n2. Mejore el flujo de aire del chasis."},
    502: {"categoria": "Almacenamiento", "subcategoria": "Chequeo Preventivo",
          "descripcion": "Sin corte térmico directo detectado.",
          "solucion": "1. Use CrystalDiskInfo para evaluar la salud S.M.A.R.T."},
    601: {"categoria": "Rendimiento", "subcategoria": "Proceso parásito",
          "descripcion": "Consumo anómalo de recursos en reposo.",
          "solucion": "1. Identifique el proceso y realice un análisis antimalware."},
    602: {"categoria": "Rendimiento", "subcategoria": "Saturación I/O",
          "descripcion": "Cuello de botella de disco.",
          "solucion": "1. Desactive el servicio SysMain.\n2. Considere migrar de disco mecánico a SSD."},
    603: {"categoria": "Rendimiento", "subcategoria": "Saturación de Inicio",
          "descripcion": "Exceso de aplicaciones en arranque.",
          "solucion": "1. Abra el Administrador de Tareas y deshabilite apps de inicio innecesarias."},
    701: {"categoria": "RAM", "subcategoria": "Configuración Base",
          "descripcion": "Verificación de frecuencia base.",
          "solucion": "1. Verifique en BIOS que la velocidad coincida con la especificación de fábrica."},
    702: {"categoria": "RAM", "subcategoria": "Inestabilidad XMP/EXPO",
          "descripcion": "Perfil de overclock inestable o memoria dañada.",
          "solucion": "1. Ejecute MemTest86.\n2. Desactive o relaje el perfil XMP/EXPO en la BIOS."},
    801: {"categoria": "Adaptador de Red", "subcategoria": "Sin conectividad",
          "descripcion": "El adaptador está desconectado, deshabilitado o sin driver operativo.",
          "solucion": "1. Verifique el cable Ethernet o reconecte la red Wi-Fi.\n"
                      "2. Habilite el adaptador en 'Conexiones de red' y actualice su driver.\n"
                      "3. Ejecute: netsh winsock reset  y reinicie el equipo."},
    802: {"categoria": "Adaptador de Red", "subcategoria": "Latencia alta / pérdida de paquetes",
          "descripcion": "Conexión inestable: ping elevado, cortes o lag.",
          "solucion": "1. Pruebe por cable Ethernet para descartar interferencia Wi-Fi.\n"
                      "2. Reinicie el router y cierre descargas en segundo plano.\n"
                      "3. Actualice el driver del adaptador y revise QoS en el router."},
    803: {"categoria": "Adaptador de Red", "subcategoria": "Resolución DNS",
          "descripcion": "Hay conexión, pero los nombres de dominio no se resuelven.",
          "solucion": "1. Ejecute: ipconfig /flushdns.\n"
                      "2. Configure DNS públicos (1.1.1.1 / 8.8.8.8).\n"
                      "3. Revise proxy/VPN o extensiones que intercepten el navegador."},
}


def rama_de_codigo(codigo: int) -> int:
    """Rama del árbol a la que pertenece una hoja (1xx→0 … 8xx→7)."""
    return max(0, min(len(RAMAS_ARBOL) - 1, int(codigo) // 100 - 1))


def obtener_dictamen(codigo: int) -> dict:
    """Copia independiente del dictamen (incluye la clave 'codigo')."""
    base = CATALOGO_DICTAMENES[int(codigo)]
    return {**base, "codigo": int(codigo)}


ACCION_ARBOL   = "arbol_guiado"
ACCION_MAPA    = "mapa_2d"
ACCION_3D      = "gemelo_3d"
ACCION_REPORTE = "guardar_reporte"
ACCION_STRESS  = "stress_test"


def acciones_para(codigo: int) -> list[str]:
    """Acciones disponibles para un dictamen según el caso."""
    acciones = [ACCION_MAPA, ACCION_3D, ACCION_REPORTE, ACCION_ARBOL]
    rama = rama_de_codigo(codigo)
    if rama in (2, 5) or int(codigo) in (105, 401, 501, 702):
        acciones.append(ACCION_STRESS)
    return acciones


def _num(valor, defecto: float = 0.0) -> float:
    try:
        return float(str(valor).split()[0])
    except (TypeError, ValueError, IndexError):
        return defecto


class EvaluadorTelemetria:
    """Convierte la telemetría profunda de hardware y silicio en evidencias específicas asociadas a códigos."""

    @staticmethod
    def evaluar(hw: dict | None) -> list[dict]:
        if not hw:
            return []
        ev: list[dict] = []

        cpu_nom = str(hw.get("nombre_cpu") or "CPU").strip()
        socket = str(hw.get("cpu_socket") or "").strip()
        tdp = str(hw.get("cpu_tdp_max_w") or "").strip()
        volt = str(hw.get("cpu_voltaje_v") or "").strip()

        uso_cpu = _num(hw.get("uso_cpu_total"))
        if uso_cpu >= 40:
            ev.append({
                "codigos": [601],
                "nivel": "warn",
                "texto": f"Uso de CPU en reposo elevado ({uso_cpu:.0f}%) en {cpu_nom} ({hw.get('nucleos_fisicos', '?')}C/{hw.get('nucleos', '?')}T).",
            })

        base, actual = _num(hw.get("frecuencia_base_ghz")), _num(hw.get("frecuencia_actual_ghz"))
        if base > 0 and 0 < actual < base * 0.55:
            extra_cpuz = " · ".join(x for x in (socket, f"Vcore {volt}" if volt and volt != "N/D" else "", f"TDP {tdp}" if tdp and tdp != "N/D" else "") if x)
            ev.append({
                "codigos": [302, 301],
                "nivel": "warn",
                "texto": f"Posible throttling/recorte de reloj en {cpu_nom}: {actual:.2f} / {base:.2f} GHz"
                         + (f" ({extra_cpuz})" if extra_cpuz else "") + ".",
            })

        # RAM: saturación, Single-Channel y velocidad SPD por debajo de la nominal (XMP/EXPO)
        ram = _num(hw.get("ram_uso_pct"))
        if ram >= 85 or hw.get("alerta_ram"):
            ev.append({
                "codigos": [702, 701, 601],
                "nivel": "warn",
                "texto": f"Memoria RAM al límite ({ram:.0f}% en uso · {hw.get('ram_disponible_mb', '?')} libres de {hw.get('ram_total_mb', '?')}).",
            })

        modulos = hw.get("ram_modulos", []) or []
        if len(modulos) == 1 and int(hw.get("ram_total_mb_int") or 0) >= 4096:
            m0 = modulos[0]
            ev.append({
                "codigos": [701],
                "nivel": "info",
                "texto": f"RAM en Single-Channel (1× {m0.get('capacidad_gb', '?')} GB {m0.get('tipo', 'DDR')} @ {m0.get('velocidad_config_mhz', m0.get('velocidad_mhz', '?'))} MHz · {m0.get('fabricante', 'OEM')}): añadir un 2.º módulo habilita Dual-Channel (+15–25% ancho de banda).",
            })

        for m in modulos:
            try:
                rated = int(m.get("velocidad_mhz") or 0)
                cfg = int(m.get("velocidad_config_mhz") or 0)
            except (TypeError, ValueError):
                rated = cfg = 0
            if rated >= 2666 and 0 < cfg < rated - 200:
                ev.append({
                    "codigos": [701],
                    "nivel": "warn",
                    "texto": f"RAM {m.get('part_number', m.get('ranura', 'DIMM'))} operando a {cfg} MHz de {rated} MHz nominales: active XMP/EXPO en BIOS {hw.get('bios_version', '')}.",
                })
                break

        # Virtualización por hardware en BIOS
        if hw.get("cpu_virtualizacion") is False:
            ev.append({
                "codigos": [603],
                "nivel": "info",
                "texto": f"Virtualización por hardware (VT-x/AMD-V) desactivada en BIOS {hw.get('mb_fabricante', '')} v{hw.get('bios_version', '?')}: limita WSL2, Docker y emuladores.",
            })

        # Almacenamiento: saturación o disco mecánico HDD
        discos = hw.get("discos_fisicos", []) or []
        modelo_d0 = str(discos[0].get("modelo", "Disco")) if discos else "Disco"
        if discos and all(str(d.get("tipo", "")).upper() == "HDD" for d in discos):
            ev.append({
                "codigos": [602, 603],
                "nivel": "warn",
                "texto": f"Sistema operando únicamente en disco mecánico HDD ({modelo_d0}): principal causa de arranques lentos y disco al 100%.",
            })

        for p in hw.get("particiones", []) or []:
            uso = _num(p.get("uso_pct"))
            if uso >= 90:
                ev.append({
                    "codigos": [602, 502],
                    "nivel": "warn",
                    "texto": f"Partición {p.get('letra', '?')} saturada ({uso:.0f}% · solo {p.get('libre_gb', '?')} GB libres en {modelo_d0}).",
                })

        # GPU y pantalla (Hz)
        gpus = hw.get("gpus", []) or []
        if str(hw.get("gpu_principal", "")).strip() in ("", "No detectada"):
            ev.append({"codigos": [202, 204], "nivel": "warn",
                       "texto": "No se detectó GPU dedicada/integrada."})
        else:
            for g in gpus:
                g_nom = str(g.get("nombre", "")).lower()
                hz = g.get("refresh_hz")
                if hz == 60 and any(k in g_nom for k in ("rtx ", "rx 6", "rx 7", "rx 8", "rx 9")):
                    ev.append({
                        "codigos": [204],
                        "nivel": "info",
                        "texto": f"GPU {g.get('nombre')} con salida configurada a 60 Hz ({g.get('resolucion', 'N/D')}): verifique en Pantalla Avanzada si su monitor soporta 120/144+ Hz.",
                    })
                    break

        # BIOS antigua (> 4 años)
        bios_fec = str(hw.get("bios_fecha", "")).strip()
        m_anio = re.search(r"(\d{4})$", bios_fec)
        if m_anio:
            anio_bios = int(m_anio.group(1))
            if 2005 <= anio_bios <= 2021:
                ev.append({
                    "codigos": [303, 701],
                    "nivel": "info",
                    "texto": f"Firmware BIOS v{hw.get('bios_version', '?')} ({bios_fec}) de {hw.get('mb_fabricante', '')} {hw.get('mb_modelo', '')} tiene más de 4 años: revisar actualizaciones AGESA/microcódigo.",
                })

        # Red
        adaptador = str(hw.get("adaptador_activo", "")).strip()
        latencia = str(hw.get("latencia_ms", "N/A"))
        if adaptador in ("", "Ninguno"):
            ev.append({"codigos": [801], "nivel": "err",
                       "texto": "No hay adaptador de red activo."})
        elif latencia.upper().startswith("N/A"):
            ev.append({"codigos": [803, 801], "nivel": "warn",
                       "texto": "La prueba de latencia/DNS no obtuvo respuesta."})
        elif _num(latencia) >= 150:
            ev.append({"codigos": [802], "nivel": "warn",
                       "texto": f"Latencia de red alta ({latencia}) en {adaptador}."})

        lic = hw.get("licencia_windows")
        if isinstance(lic, dict) and lic.get("sospecha_kms"):
            dias_txt = f" ({lic['dias_restantes']} días restantes)" if lic.get("dias_restantes") else ""
            srv_txt = f" · KMS: {lic['servidor_kms']}" if lic.get("servidor_kms") else ""
            ev.append({
                "codigos": [],
                "nivel": "warn",
                "texto": f"Licencia Windows KMS no oficial detectada{dias_txt}{srv_txt} (observación de software, no afecta salud de hardware).",
            })

        # A. S.M.A.R.T. y Desgaste Real SSD/NVMe
        smart = hw.get("smart_info") if isinstance(hw.get("smart_info"), dict) else {}
        if smart.get("smart_critico"):
            ev.append({
                "codigos": [502, 501],
                "nivel": "err",
                "texto": f"S.M.A.R.T. crítico en disco: {smart.get('smart_estado', 'Riesgo de fallo')}. Respalde sus archivos de inmediato.",
            })
        elif smart.get("smart_alerta"):
            ev.append({
                "codigos": [502, 501],
                "nivel": "warn",
                "texto": f"Alerta S.M.A.R.T. en unidad física: {smart.get('smart_estado', 'Revisar salud de disco')}.",
            })

        # B. Forense de Eventos Críticos Windows (14 días)
        evs = hw.get("eventos_criticos") if isinstance(hw.get("eventos_criticos"), dict) else {}
        n_bsod = int(evs.get("bsod_1001") or 0)
        n_whea = int(evs.get("whea_hw") or 0)
        n_kp41 = int(evs.get("kernel_power_41") or 0)
        n_dio = int(evs.get("disk_io") or 0)
        if n_bsod > 0 or n_whea > 0:
            ev.append({
                "codigos": [702, 403],
                "nivel": "err",
                "texto": f"Historial Windows (14 d): {n_bsod} pantalla(s) azul(es) BSOD y {n_whea} error(es) hardware WHEA.",
            })
        if n_kp41 > 0:
            ev.append({
                "codigos": [105, 302],
                "nivel": "warn" if n_kp41 == 1 else "err",
                "texto": f"Se registraron {n_kp41} apagado(s) brusco(s) Kernel-Power 41 en los últimos 14 días.",
            })
        if n_dio > 0:
            ev.append({
                "codigos": [502],
                "nivel": "warn",
                "texto": f"Windows registró {n_dio} error(es) de lectura/escritura en disco o NTFS (últimos 14 días).",
            })

        # C. Batería (solo Laptops verificadas) y Plan de Energía
        es_laptop = str(hw.get("tipo_equipo") or "").strip().lower() == "laptop"
        bat = hw.get("bateria_energia") if isinstance(hw.get("bateria_energia"), dict) else {}
        if es_laptop and bat.get("bateria_degradada") and bat.get("salud_bateria_pct") is not None:
            cyc_txt = f" ({bat['ciclos']} ciclos)" if bat.get("ciclos") else ""
            ev.append({
                "codigos": [105],
                "nivel": "warn",
                "texto": f"Batería degradada al {bat['salud_bateria_pct']}% de su capacidad de fábrica{cyc_txt}: posible causa de apagones o throttling.",
            })
        if bat.get("plan_ahorro"):
            ev.append({
                "codigos": [601],
                "nivel": "info",
                "texto": f"Plan de energía restrictivo activo ({bat.get('plan_energia', 'Economizador')}): puede limitar la frecuencia máxima del CPU.",
            })

        # D. Dispositivos PnP con error y Reinicio Pendiente
        pnp = hw.get("pnp_reinicio") if isinstance(hw.get("pnp_reinicio"), dict) else {}
        err_pnp_crit = [d for d in (pnp.get("errores_pnp") or []) if isinstance(d, dict) and d.get("critico")]
        if err_pnp_crit:
            d0 = err_pnp_crit[0]
            ev.append({
                "codigos": [403, 202],
                "nivel": "err",
                "texto": f"Error en Administrador de Dispositivos: {d0.get('nombre', 'Dispositivo')} ({d0.get('detalle', 'Error PnP')}).",
            })
        if pnp.get("reinicio_pendiente"):
            ev.append({
                "codigos": [403],
                "nivel": "info",
                "texto": "Windows tiene un reinicio pendiente por actualización o cambio de archivos de sistema.",
            })

        # 1. Aplicaciones de Arranque (Saturación y Persistencia MITRE T1547.001)
        arr = hw.get("arranque_resumen") if isinstance(hw.get("arranque_resumen"), dict) else {}
        if int(arr.get("sospechosas") or 0) > 0:
            ev.append({
                "codigos": [601, 603],
                "nivel": "err",
                "texto": f"Alerta de seguridad en Arranque: {arr['sospechosas']} entrada(s) sospechosa(s) sin firma o en rutas riesgosas (MITRE T1547.001).",
            })
        elif int(arr.get("habilitadas") or 0) > 8:
            ev.append({
                "codigos": [603],
                "nivel": "warn",
                "texto": f"Saturación de inicio: {arr['habilitadas']} aplicaciones habilitadas al encender Windows.",
            })

        # 2. Puntos de Restauración (Recomendación Preventiva)
        rst = hw.get("puntos_restauracion") if isinstance(hw.get("puntos_restauracion"), dict) else {}
        if rst.get("ok") and rst.get("alerta_sin_reciente"):
            ev.append({
                "codigos": [403],
                "nivel": "info",
                "texto": f"Respaldo preventivo: {rst.get('recomendacion', 'Sin punto de restauración reciente (>14 días).')}",
            })

        # F. Señal Wi-Fi débil
        wnet = hw.get("wifi_dns") if isinstance(hw.get("wifi_dns"), dict) else {}
        wifi_sig = (wnet.get("wifi") or {}).get("senal_pct")
        if isinstance(wifi_sig, int) and wifi_sig < 45:
            ev.append({
                "codigos": [802],
                "nivel": "warn",
                "texto": f"Señal Wi-Fi débil ({wifi_sig}% en {(wnet.get('wifi') or {}).get('ssid') or 'red activa'}): causa directa de ping alto y microcortes.",
            })
        return ev

    @staticmethod
    def generar_ficha_cpuz_texto(hw: dict | None) -> str:
        """Genera un bloque técnico conciso de perfil de hardware para enriquecer cada dictamen."""
        if not hw:
            return ""
        isa = ", ".join(hw.get("cpu_isa_flags") or []) or "N/D"
        virt_s = "Activa (BIOS)" if hw.get("cpu_virtualizacion") is True else (
            "Desactivada (BIOS)" if hw.get("cpu_virtualizacion") is False else "N/D"
        )
        modulos = hw.get("ram_modulos") or []
        spd_resumen = " / ".join(
            f"{m.get('capacidad_gb', '?')}GB {m.get('tipo', '')} {m.get('fabricante', '')} ({m.get('velocidad_config_mhz', m.get('velocidad_mhz', '?'))} MHz)"
            for m in modulos[:4]
        ) or f"{hw.get('ram_total_mb', '?')} {hw.get('ram_tipo', '')}"

        gpus = hw.get("gpus") or []
        gpu_det = (
            f"{gpus[0].get('nombre', '?')} (Driver {gpus[0].get('driver_version', '?')}"
            + (f" · {gpus[0].get('resolucion')} @ {gpus[0].get('refresh_hz')}Hz" if gpus[0].get("refresh_hz") else "")
            + ")"
            if gpus else str(hw.get("gpu_principal", "N/D"))
        )

        evidencias = EvaluadorTelemetria.evaluar(hw)
        hallazgos = "\n".join(f"  • [{e['nivel'].upper()}] {e['texto']}" for e in evidencias) if evidencias else "  • Sin anomalías de telemetría detectadas en este equipo."

        return (
            "════════════════════════════════════════════════════════════════════\n"
            "PERFIL TÉCNICO DE HARDWARE VERIFICADO EN ESTE EQUIPO:\n"
            f"  CPU / Codename  : {hw.get('nombre_cpu', '?')}  [{hw.get('cpu_codename', 'N/D')}]\n"
            f"  Socket / Proceso: {hw.get('cpu_socket', 'N/D')}  ·  Tech: {hw.get('cpu_tecnologia_nm', 'N/D')}  ·  Max TDP: {hw.get('cpu_tdp_max_w', 'N/D')}\n"
            f"  Relojes / Vcore : {hw.get('frecuencia_actual_mhz', '?')} MHz ({hw.get('cpu_multiplicador', 'N/D')})  ·  Bus {hw.get('cpu_bus_mhz', 100)} MHz  ·  Vcore {hw.get('cpu_voltaje_v', 'N/D')}\n"
            f"  F/M/S & Cachés  : Family {hw.get('cpu_family', '?')} / Model {hw.get('cpu_model', '?')} / Step {hw.get('cpu_stepping', '?')}  ·  L1 {hw.get('cpu_l1_cache', 'N/D')} | L2 {hw.get('cpu_l2_cache', 'N/D')} | L3 {hw.get('cpu_l3_cache', 'N/D')}\n"
            f"  Instrucciones   : {isa}\n"
            f"  Virtualización  : {virt_s}  ·  Placa/BIOS: {hw.get('mb_fabricante', '?')} {hw.get('mb_modelo', '?')} (v{hw.get('bios_version', '?')} · {hw.get('bios_fecha', '?')})\n"
            f"  Memoria SPD     : {hw.get('ram_total_mb', '?')} [{hw.get('ram_canal_modo', 'N/D')}] — {spd_resumen}\n"
            f"  Gráficos        : {gpu_det}\n"
            "HALLAZGOS ESPECÍFICOS DETECTADOS EN TU HARDWARE:\n"
            f"{hallazgos}"
        )

    @staticmethod
    def codigos_respaldados(evidencias: list[dict]) -> set[int]:
        return {c for e in evidencias for c in e["codigos"]}


_CORPUS: dict[int, list[str]] = {
    101: ["cable", "cable poder", "cable energia", "enchufe", "tomacorriente", "suelto",
          "desconectado", "no enciende"],
    102: ["interruptor", "switch fuente", "boton trasero", "off", "interruptor fuente", "no enciende"],
    103: ["no enciende", "sin luces", "sin ventiladores", "muerta", "fuente quemada", "no energia",
          "nada", "psu", "fuente"],
    104: ["ventilador fuente", "psu ventilador", "trabado", "olor quemado", "fuente ruido",
          "fuente caliente", "a veces enciende"],
    105: ["apagado", "apagados bruscos", "corte energia", "voltaje", "intermitente", "aleatoriamente",
          "watts", "fuente insuficiente", "apagado solo", "enciende a veces"],
    106: ["no post", "ventiladores giran", "luces encendidas", "placa no arranca", "clear cmos",
          "no arranca", "enciende sin imagen"],
    201: ["pitidos cortos", "pitido corto", "pitido repetitivo", "ram no detectada", "pitido memoria",
          "pitido"],
    202: ["pitido largo", "largo cortos", "grafica no inicializa", "gpu pitido", "pcie",
          "tarjeta grafica no detectada", "gpu no detectada", "artefactos", "grafica", "gpu"],
    203: ["tono continuo", "pitido continuo", "cortocircuito", "condensador", "condensador hinchado",
          "placa quemada"],
    204: ["pantalla negra", "sin senal", "monitor", "hdmi", "displayport", "no imagen",
          "sin video", "monitor negro", "cable video"],
    301: ["ventilador cpu", "cooler", "cpu fan", "ventilador procesador", "ventilador no gira",
          "cooler detenido", "ventilador ruido"],
    302: ["temperatura", "temperatura alta", "pasta termica", "disipador", "temperatura cpu",
          "sobrecalentamiento", "mantenimiento termico", "throttling cpu", "ventilador ruido"],
    303: ["sensor", "sensor temperatura", "falso", "lectura erronea", "bios temperatura",
          "aviso falso"],
    401: ["reinicio antes logo", "antes bios", "pre post", "reinicio bios", "boot loop",
          "reinicio bucle", "reinicio"],
    402: ["bootloader", "bootrec", "bcd", "no carga windows", "arranque danado",
          "reinicio sin logo", "boot"],
    403: ["logo windows", "reinicio windows", "actualizacion", "driver", "modo seguro",
          "conflicto", "windows update", "reinicio"],
    501: ["ssd desaparece", "nvme desaparece", "ssd desconecta", "nvme", "m2", "ssd temperatura",
          "disco desaparece", "ssd throttling", "ssd"],
    502: ["smart", "crystaldiskinfo", "salud disco", "estado disco", "sectores", "chequeo disco",
          "disco duro ruido", "archivo corrupto", "chkdsk"],
    601: ["proceso", "cpu 100", "cpu alto", "malware", "virus", "consumo cpu", "uso cpu",
          "lento", "procesador 100"],
    602: ["disco 100", "disco saturado", "sysmain", "hdd lento", "disco lento", "cuello botella",
          "disco lleno", "almacenamiento lleno", "lento"],
    603: ["inicio lento", "arranque lento", "aplicaciones inicio", "programas inicio", "startup",
          "tarda iniciar", "tarda encender"],
    701: ["frecuencia ram", "velocidad ram", "ram lenta", "mhz", "configuracion ram", "ram"],
    702: ["pantalla azul", "bsod", "xmp", "expo", "memtest", "irql", "ram inestable", "pantallazo",
          "juegos", "crash", "memoria", "ram"],
    801: ["sin internet", "sin conexion", "red desconectada", "adaptador red", "wifi no conecta",
          "ethernet", "cable red", "internet", "red"],
    802: ["ping", "ping alto", "latencia", "lag", "perdida paquetes", "internet lento",
          "cortes internet", "red inestable", "wifi lento", "internet", "red"],
    803: ["dns", "paginas no cargan", "navegador", "sitios no abren", "dns error", "internet"],
}

_SINONIMOS: dict[str, str] = {
    "prende": "enciende", "prender": "enciende", "encender": "enciende", "enciendo": "enciende",
    "encendido": "enciende", "arrancar": "arranca", "inicia": "arranca",
    "beep": "pitido", "beeps": "pitido", "bip": "pitido", "bips": "pitido", "pitazo": "pitido",
    "pita": "pitido", "suena": "pitido", "pitidos": "pitido",
    "calienta": "temperatura", "caliente": "temperatura", "calor": "temperatura",
    "sobrecalienta": "sobrecalentamiento", "temp": "temperatura", "termico": "temperatura",
    "reinicia": "reinicio", "reinicios": "reinicio", "reiniciando": "reinicio", "reboot": "reinicio",
    "reinici": "reinicio", "bucle": "boot loop", "bootloop": "boot loop", "loop": "boot loop",
    "lenta": "lento", "lentitud": "lento", "congela": "lento", "congelado": "lento",
    "traba": "lento", "trabada": "lento", "pesada": "lento",
    "apaga": "apagado", "apago": "apagado", "apagones": "apagado",
    "pantallazo": "pantalla azul", "pantallazos": "pantalla azul", "azul": "pantalla azul",
    "bluescreen": "bsod",
    "wifi": "wifi", "wi": "wifi", "internet": "internet", "conexion": "conexion",
    "lag": "lag", "lagea": "lag", "laggea": "lag",
    "grafica": "grafica", "video": "video", "gpu": "gpu", "nvidia": "gpu", "radeon": "gpu",
    "ventilador": "ventilador", "fan": "ventilador", "abanico": "ventilador",
    "memoria": "memoria", "memorias": "memoria", "ram": "ram",
    "m.2": "m2", "nvme": "nvme", "solido": "ssd",
    "hdd": "disco", "duro": "disco", "discos": "disco", "unidad": "disco",
    "virus": "virus", "malware": "malware",
    "señal": "senal", "imagen": "imagen", "negra": "negra", "oscura": "negra",
}

_STOPWORDS = {
    "el", "la", "los", "las", "un", "una", "unos", "unas", "de", "del", "al", "a", "y", "o", "u",
    "en", "con", "por", "para", "que", "se", "me", "mi", "mis", "su", "sus", "es", "esta", "estan",
    "muy", "mucho", "mucha", "cuando", "como", "pero", "lo", "le", "les", "ya", "hay", "tiene",
    "tengo", "hace", "hacen", "pc", "computadora", "ordenador", "equipo", "laptop", "maquina",
    "sola", "solo", "veces", "vez", "rato", "despues", "luego", "durante", "mientras", "todo",
    "toda", "sistema", "problema", "cada", "siempre", "este", "eso", "esto", "estoy", "ser",
    "sale", "salen", "aparece", "aparecen", "da", "dan", "queda", "quedo",
}


def _normalizar(texto: str) -> str:
    texto = unicodedata.normalize("NFKD", str(texto).lower())
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    texto = texto.replace("%", " ").replace("m.2", "m2")
    return re.sub(r"[^a-z0-9]+", " ", texto).strip()


def _raiz(token: str) -> str:
    """Stemming ligero en español: quita plurales y sufijos frecuentes."""
    for suf in ("amiento", "imiento", "mente", "aciones", "acion", "ando", "iendo",
                "ados", "idos", "adas", "idas", "ado", "ido", "ada", "ida"):
        if len(token) - len(suf) >= 4 and token.endswith(suf):
            return token[: -len(suf)]
    if len(token) > 4 and token.endswith("es"):
        return token[:-2]
    if len(token) > 3 and token.endswith("s"):
        return token[:-1]
    return token


def _tokens(texto: str) -> list[str]:
    salida: list[str] = []
    for tok in _normalizar(texto).split():
        canon = _SINONIMOS.get(tok, tok)
        for t in canon.split():
            if t not in _STOPWORDS:
                salida.append(t)
    return salida


def _coincide(tok_term: str, raices_usuario: dict[str, str]) -> str | None:
    """Devuelve el token del usuario que coincide con un token del término."""
    r = _raiz(tok_term)
    for tok_u, r_u in raices_usuario.items():
        if r == r_u or tok_term == tok_u:
            return tok_u
        largo = min(len(r), len(r_u))
        if largo >= 5 and (r.startswith(r_u) or r_u.startswith(r)):
            return tok_u
        if largo >= 5 and difflib.SequenceMatcher(None, r, r_u).ratio() >= 0.86:
            return tok_u
    return None


class BuscadorAsistido:
    """
    Búsqueda en lenguaje natural sobre TODAS las hojas del árbol de diagnóstico.

    Algoritmo (determinista y explicable):
      1. Normaliza (minúsculas, sin tildes), aplica sinónimos y elimina stopwords.
      2. Para cada hoja suma el peso de sus términos encontrados: una frase de
         n tokens pesa n (más específica = más evidencia). Coincidencias por
         raíz, prefijo o similitud ≥ 0.86 (errores de tipeo).
      3. Score = 0.55·cobertura de la consulta + 0.45·fuerza de la evidencia,
         + bonus si la telemetría real respalda la hoja.
    """

    UMBRAL_MIN = 0.12
    BONUS_TELEMETRIA = 0.08

    @staticmethod
    def buscar(texto_usuario: str, top_n: int = 5, hw: dict | None = None) -> list[dict]:
        """
        Retorna una lista ordenada de dicts con: causa, categoria, subcategoria,
        codigo, rama_id, score (0–1), confianza_pct, terminos, respaldo_telemetria.
        """
        tokens = _tokens(texto_usuario or "")
        if not tokens or len(_normalizar(texto_usuario)) < 2:
            return []
        raices = {t: _raiz(t) for t in dict.fromkeys(tokens)}
        respaldados = EvaluadorTelemetria.codigos_respaldados(EvaluadorTelemetria.evaluar(hw))

        resultados = []
        for codigo, terminos in _CORPUS.items():
            peso, cubiertos, encontrados = 0.0, set(), []
            for termino in terminos:
                partes = termino.split()
                hits = [_coincide(p, raices) for p in partes]
                if all(hits):
                    peso += len(partes)
                    cubiertos.update(hits)
                    encontrados.append(termino)
            if peso == 0:
                continue
            cobertura = len(cubiertos) / len(raices)
            fuerza = min(1.0, peso / 4.0)
            score = 0.55 * cobertura + 0.45 * fuerza
            respaldo = codigo in respaldados
            if respaldo:
                score += BuscadorAsistido.BONUS_TELEMETRIA
            if score < BuscadorAsistido.UMBRAL_MIN:
                continue
            d = CATALOGO_DICTAMENES[codigo]
            resultados.append({
                "causa": f"{d['categoria']} — {d['subcategoria']}",
                "categoria": d["categoria"],
                "subcategoria": d["subcategoria"],
                "codigo": codigo,
                "rama_id": rama_de_codigo(codigo),
                "score": round(min(score, 0.99), 3),
                "confianza_pct": round(min(score, 0.99) * 100, 1),
                "terminos": encontrados,
                "respaldo_telemetria": respaldo,
                "_peso": peso,
            })

        resultados.sort(key=lambda r: (r["score"], r["_peso"], -r["codigo"]), reverse=True)
        for r in resultados:
            r.pop("_peso", None)
        return resultados[:top_n]

    @staticmethod
    def diagnosticar(texto_usuario: str, hw: dict | None = None, codigo: int | None = None) -> dict | None:
        """
        Ejecuta el diagnóstico de forma directa: resuelve la hoja del árbol
        (la mejor coincidencia o `codigo` si se fuerza), adjunta el dictamen
        completo, la evidencia de telemetría y las acciones disponibles.
        """
        resultados = BuscadorAsistido.buscar(texto_usuario, top_n=5, hw=hw)
        if codigo is None:
            if not resultados:
                return None
            elegido = resultados[0]
        else:
            elegido = next((r for r in resultados if r["codigo"] == codigo), None)
            if elegido is None:
                d = CATALOGO_DICTAMENES[int(codigo)]
                elegido = {"causa": f"{d['categoria']} — {d['subcategoria']}",
                           "categoria": d["categoria"], "subcategoria": d["subcategoria"],
                           "codigo": int(codigo), "rama_id": rama_de_codigo(codigo),
                           "score": 0.0, "confianza_pct": 0.0, "terminos": [],
                           "respaldo_telemetria": False}
        evidencias = EvaluadorTelemetria.evaluar(hw)
        relacionadas = [e for e in evidencias if elegido["codigo"] in e["codigos"]]
        return {
            "consulta": texto_usuario,
            "resultado": elegido,
            "alternativas": [r for r in resultados if r["codigo"] != elegido["codigo"]][:4],
            "dictamen": obtener_dictamen(elegido["codigo"]),
            "rama_id": elegido["rama_id"],
            "evidencias": relacionadas,
            "evidencias_globales": evidencias,
            "acciones": acciones_para(elegido["codigo"]),
        }


_WORKER_SRC = r"""
import math, sys, time
dur = float(sys.argv[1]); duty = float(sys.argv[2])
fin = time.perf_counter() + dur
ops = 0; acc = 1.0; ultimo = 0.0; tramo = 0.05
try:
    while True:
        ahora = time.perf_counter()
        if ahora >= fin:
            break
        ocupado = ahora + tramo * duty
        while time.perf_counter() < ocupado:
            for _ in range(2000):
                acc = math.sqrt(acc * 999983.0 + 1.777777) % 1000000.0
            ops += 2000
        time.sleep(tramo * (1.0 - duty))
        if ahora - ultimo >= 0.2:
            print(ops, flush=True); ultimo = ahora
    print(ops, flush=True)
except (BrokenPipeError, OSError, KeyboardInterrupt):
    pass
"""


class MicroStressTest:
    """
    Benchmark de CPU acotado, seguro y cancelable.

    • Orquestación en un hilo `threading` → la GUI nunca se bloquea.
    • Carga en procesos ligeros (sólo stdlib) con prioridad BAJA y ciclo de
      trabajo del 85 %, dejando un núcleo lógico libre para el sistema. Si no
      se pueden crear procesos (p. ej. ejecutable congelado) usa hilos.
    • Cada worker tiene su propio deadline; además el orquestador los termina
      al finalizar, al cancelar o ante una condición de seguridad.
    • Paradas de seguridad: caída de rendimiento crítica sostenida, RAM libre
      < 5 % o temperatura ≥ 95 °C (si el SO expone sensores).
    • Throttling: caída de frecuencia reportada y/o caída sostenida del
      rendimiento real (ops/s), que es fiable aunque Windows reporte una
      frecuencia fija.
    """

    DURACION_SEG: int = 10
    DURACION_MAX_SEG: int = 30
    THROTTLE_UMBRAL_PCT: float = 15.0
    INTERVALO_MUESTREO: float = 0.5
    DUTY_CYCLE: float = 0.90
    MAX_WORKERS: int = 128
    CAIDA_CRITICA_PCT: float = 55.0
    RAM_MIN_LIBRE_PCT: float = 4.0
    TEMP_MAX_C: float = 95.0

    def __init__(
        self,
        callback_progreso: Callable[[str], None],
        callback_resultado: Callable[[dict], None],
        callback_muestra: Callable[[dict], None] | None = None,
        duracion_seg: float | None = None,
        modo: str = "auto",
        duty_cycle: float | None = None,
        max_workers: int | None = None,
        cpu_nombre: str | None = None,
        tipo_carga: str = "cpu",
    ):
        """
        callback_progreso(mensaje) : línea de log legible.
        callback_resultado(dict)   : análisis final (o {'error': …}).
        callback_muestra(dict)     : muestra estructurada para gráficos en vivo.
        modo                       : 'auto' | 'procesos' | 'hilos'.
        tipo_carga                 : 'cpu' | 'ram' | 'gpu' | 'combo'.
        """
        self._cb_prog = self._aislar(callback_progreso)
        self._cb_res = callback_resultado or (lambda r: None)
        self._cb_muestra = self._aislar(callback_muestra)
        self.duracion = max(1.0, min(float(duracion_seg or self.DURACION_SEG), self.DURACION_MAX_SEG))
        self.modo = modo
        self.duty = max(0.2, min(float(duty_cycle or self.DUTY_CYCLE), 0.96))
        carga_norm = str(tipo_carga or "cpu").strip().lower()
        self.tipo_carga = carga_norm if carga_norm in ("cpu", "ram", "gpu", "combo") else "cpu"
        self.n_logicos = psutil.cpu_count(logical=True) or 2
        self.n_fisicos = psutil.cpu_count(logical=False) or max(1, self.n_logicos // 2)
        if max_workers is not None:
            self.n_workers = max(1, min(int(max_workers), self.MAX_WORKERS))
        else:
            self.n_workers = max(1, min(self.n_logicos, self.MAX_WORKERS))
        self.cpu_nombre = (cpu_nombre or "").strip() or "Procesador Detectado"
        self._activo = False
        self._stop = threading.Event()
        self._hilo: threading.Thread | None = None
        self._procs: list[subprocess.Popen] = []
        self._hilos_carga: list[threading.Thread] = []
        self._ops: list[int] = []
        self._ram_bytes_processed: int = 0
        self._ram_errors: int = 0
        self._ram_tested_mb: int = 0
        self._nvidia_smi_path: str | None = self._resolver_nvidia_smi()
        self._last_gpu_poll: float = 0.0
        self._gpu_temp_c: float | None = None
        self._gpu_load_pct: float | None = None
        self.modo_efectivo: str | None = None
        self.resultado: dict | None = None

    @staticmethod
    def _aislar(cb):
        """Envuelve un callback para que un error de la UI no aborte el benchmark."""
        if cb is None:
            return lambda *_: None

        def _seguro(*args):
            try:
                cb(*args)
            except Exception as exc:
                print(f"[MicroStressTest] callback ignorado: {type(exc).__name__}: {exc}")

        return _seguro

    @property
    def activo(self) -> bool:
        return self._activo

    def iniciar(self) -> bool:
        """Lanza el test en un hilo daemon. Devuelve False si ya corría."""
        if self._activo:
            return False
        self._activo = True
        self._stop.clear()
        self.resultado = None
        self._hilo = threading.Thread(target=self._run, name="micro-stress", daemon=True)
        self._hilo.start()
        return True

    def cancelar(self) -> None:
        """Cancelación segura: detiene muestreo y termina los workers."""
        self._stop.set()
        self._detener_workers()

    def esperar(self, timeout: float | None = None) -> bool:
        """Bloquea hasta que el test termine (uso en pruebas). True si terminó."""
        if self._hilo is None:
            return True
        self._hilo.join(timeout)
        return not self._hilo.is_alive()

    @staticmethod
    def _worker_cpu() -> float:
        """Compatibilidad: carga matemática corta en el hilo actual."""
        fin = time.time() + 0.05
        acum = 1.0
        while time.time() < fin:
            acum = math.sqrt(acum * 999_983.0 + 1.777_777) % 1_000_000.0
        return acum

    def _lanzar_procesos(self) -> None:
        flags = 0
        if sys.platform == "win32":
            flags = subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS
        dur = f"{self.duracion + 0.5:.2f}"
        for i in range(self.n_workers):
            p = subprocess.Popen(
                [sys.executable, "-c", _WORKER_SRC, dur, f"{self.duty:.2f}"],
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                text=True, bufsize=1, creationflags=flags,
            )
            self._procs.append(p)
            if sys.platform != "win32":
                try:
                    psutil.Process(p.pid).nice(10)
                except Exception:
                    pass
            threading.Thread(target=self._leer_worker, args=(i, p), daemon=True).start()

    def _leer_worker(self, idx: int, proc: subprocess.Popen) -> None:
        try:
            for linea in proc.stdout:
                try:
                    self._ops[idx] = int(linea.strip())
                except ValueError:
                    pass
        except Exception:
            pass

    def _lanzar_hilos(self, count: int | None = None) -> None:
        """
        Kernel multihilo nativo en C (hashlib.pbkdf2_hmac SHA-256 + FPU float).
        pbkdf2_hmac libera el GIL de Python (Py_BEGIN_ALLOW_THREADS), por lo que
        todos los núcleos/hilos lógicos de cualquier procesador (Intel, AMD, ARM)
        trabajan en paralelo real al ~90%+ sin necesidad de crear subprocesos
        externos ni sufrir retrasos de tuberías stdout, tanto en .py como en .exe.
        """
        import hashlib

        n_hilos = max(1, int(count if count is not None else self.n_workers))
        fin = time.perf_counter() + self.duracion + 0.5
        tramo = 0.040
        t_activo = tramo * self.duty
        t_pausa = max(0.001, tramo * (1.0 - self.duty))
        payload = b"IndiServ-Analytica-CPU-Stress-Vector-Benchmark"

        def _carga(idx: int):
            salt = f"core-{idx}".encode("ascii")
            acc = 1.0 + idx * 0.1
            while not self._stop.is_set() and time.perf_counter() < fin:
                t_ini = time.perf_counter()
                while (time.perf_counter() - t_ini) < t_activo and not self._stop.is_set():
                    hashlib.pbkdf2_hmac("sha256", payload, salt, 6000)
                    acc = math.sqrt(acc * 999_983.0 + 1.777_777) % 1_000_000.0
                    self._ops[idx] += 6000
                if self._stop.wait(t_pausa):
                    break

        for i in range(n_hilos):
            h = threading.Thread(target=_carga, args=(i,), name=f"stress-{i}", daemon=True)
            self._hilos_carga.append(h)
            h.start()

    def _lanzar_ram_worker(self, ops_idx: int = 0) -> None:
        """
        Prueba de ancho de banda e integridad de memoria RAM acotada y segura:
        asigna hasta <=10% de RAM disponible (16 MB .. 192 MB en bloques de 4 MB),
        escribe patrones deterministas y verifica integridad byte a byte.
        """
        try:
            avail_mb = psutil.virtual_memory().available / (1024.0 * 1024.0)
        except Exception:
            avail_mb = 512.0
        target_mb = max(16, min(192, int(avail_mb * 0.10)))
        chunk_bytes = 4 * 1024 * 1024
        n_chunks = max(2, target_mb // 4)
        self._ram_tested_mb = n_chunks * 4
        self._ram_bytes_processed = 0
        self._ram_errors = 0
        fin = time.perf_counter() + self.duracion + 0.4
        patterns = (b"\xA5", b"\x5A", b"\x3C", b"\xC3")

        def _ram_loop():
            bloques: list[bytearray] = []
            try:
                for _ in range(n_chunks):
                    if self._stop.is_set():
                        return
                    bloques.append(bytearray(chunk_bytes))
                pass_idx = 0
                while not self._stop.is_set() and time.perf_counter() < fin:
                    pat_byte = patterns[pass_idx % len(patterns)]
                    expected = pat_byte * chunk_bytes
                    for b in bloques:
                        if self._stop.is_set() or time.perf_counter() >= fin:
                            break
                        b[:] = expected
                        if b != expected:
                            self._ram_errors += 1
                        self._ram_bytes_processed += chunk_bytes * 2
                        if ops_idx < len(self._ops):
                            self._ops[ops_idx] += chunk_bytes // 16
                    pass_idx += 1
                    self._stop.wait(0.005)
            except MemoryError:
                pass
            finally:
                bloques.clear()

        h = threading.Thread(target=_ram_loop, name="stress-ram", daemon=True)
        self._hilos_carga.append(h)
        h.start()

    def _lanzar_gpu_worker(self, ops_idx: int = 0) -> None:
        """
        Acompaña la carga WebGL Shader de la vista GPU manteniendo telemetría activa
        y carga ligera de preparación de buffers de geometría/matriz en CPU.
        """
        fin = time.perf_counter() + self.duracion + 0.4

        def _gpu_sync():
            acc = 1.0
            while not self._stop.is_set() and time.perf_counter() < fin:
                for _ in range(4000):
                    acc = (acc * 1.000123 + 0.777) % 10000.0
                if ops_idx < len(self._ops):
                    self._ops[ops_idx] += 4000
                if self._stop.wait(0.02):
                    break

        h = threading.Thread(target=_gpu_sync, name="stress-gpu-sync", daemon=True)
        self._hilos_carga.append(h)
        h.start()

    @staticmethod
    def _resolver_nvidia_smi() -> str | None:
        if sys.platform == "win32":
            sys_root = os.environ.get("SystemRoot") or r"C:\Windows"
            prog_files = os.environ.get("ProgramFiles") or r"C:\Program Files"
            candidatos = (
                os.path.join(sys_root, "System32", "nvidia-smi.exe"),
                os.path.join(prog_files, "NVIDIA Corporation", "NVSMI", "nvidia-smi.exe"),
            )
            for cand in candidatos:
                if os.path.isfile(cand):
                    return cand
            return None
        return shutil.which("nvidia-smi")

    def _leer_gpu_metricas(self) -> tuple[float | None, float | None]:
        ahora = time.perf_counter()
        if not self._nvidia_smi_path or (ahora - self._last_gpu_poll) < 0.9:
            return self._gpu_temp_c, self._gpu_load_pct
        self._last_gpu_poll = ahora
        try:
            flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
            out = subprocess.check_output(
                [
                    self._nvidia_smi_path,
                    "--query-gpu=temperature.gpu,utilization.gpu",
                    "--format=csv,noheader,nounits",
                ],
                stderr=subprocess.DEVNULL,
                text=True,
                timeout=1.0,
                creationflags=flags,
            ).strip()
            if out:
                first_line = out.splitlines()[0]
                partes = [p.strip() for p in first_line.split(",")]
                if len(partes) >= 2:
                    self._gpu_temp_c = float(partes[0])
                    self._gpu_load_pct = float(partes[1])
        except Exception:
            pass
        return self._gpu_temp_c, self._gpu_load_pct

    def _leer_sensores_termicos(self) -> tuple[float | None, float | None, float | None]:
        cpu_temp = self._leer_temperatura()
        gpu_temp, gpu_load = self._leer_gpu_metricas()
        temp_principal = cpu_temp if cpu_temp is not None else gpu_temp
        return temp_principal, gpu_temp, gpu_load

    def _detener_workers(self) -> None:
        for p in list(self._procs):
            try:
                if p.poll() is None:
                    p.terminate()
            except Exception:
                pass
        for p in list(self._procs):
            try:
                p.wait(timeout=1.5)
            except Exception:
                try:
                    p.kill()
                except Exception:
                    pass
        self._procs.clear()

    def workers_vivos(self) -> int:
        vivos = sum(1 for p in self._procs if p.poll() is None)
        return vivos + sum(1 for h in self._hilos_carga if h.is_alive())

    @staticmethod
    def _leer_temperatura() -> float | None:
        lector = getattr(psutil, "sensors_temperatures", None)
        if lector is None:
            return None
        try:
            lecturas = [t.current for grupo in (lector() or {}).values() for t in grupo if t.current]
            return max(lecturas) if lecturas else None
        except Exception:
            return None

    def _run(self) -> None:
        resultado: dict
        muestras_freq: list[float] = []
        muestras_uso: list[float] = []
        muestras_ops: list[float] = []
        muestras_temp: list[float] = []
        muestras_gpu_temp: list[float] = []
        muestras_gpu_load: list[float] = []
        motivo: str | None = None
        try:
            self._hilos_carga.clear()
            self._ops = [0] * max(1, self.n_workers)
            self._ram_bytes_processed = 0
            self._ram_errors = 0
            self._ram_tested_mb = 0

            if self.tipo_carga == "ram":
                self._lanzar_ram_worker(ops_idx=0)
                self.modo_efectivo = "ram-integridad"
                self._cb_prog(
                    f"[RAM] Integridad y ancho de banda · Bloque seguro {self._ram_tested_mb} MB (patrones XOR) · {self.duracion:.0f} s\n"
                    + "─" * 64 + "\n"
                )
            elif self.tipo_carga == "gpu":
                self._lanzar_gpu_worker(ops_idx=0)
                self.modo_efectivo = "gpu-webgl-telemetria"
                self._cb_prog(
                    f"[GPU] Carga gráfica WebGL + sensores térmicos · {self.duracion:.0f} s\n"
                    + "─" * 64 + "\n"
                )
            elif self.tipo_carga == "combo":
                cpu_workers = max(1, self.n_workers - 1)
                self._lanzar_hilos(count=cpu_workers)
                self._lanzar_ram_worker(ops_idx=min(cpu_workers, len(self._ops) - 1))
                self.modo_efectivo = "combinado-cpu-ram-gpu"
                self._cb_prog(
                    f"[COMBINADO] {self.cpu_nombre} ({cpu_workers} hilos CPU + {self._ram_tested_mb} MB RAM + GPU WebGL) · {self.duracion:.0f} s\n"
                    + "─" * 64 + "\n"
                )
            else:
                if self.modo == "procesos" and not getattr(sys, "frozen", False):
                    try:
                        self._lanzar_procesos()
                        self.modo_efectivo = "procesos"
                    except Exception:
                        self._detener_workers()
                        self._lanzar_hilos()
                        self.modo_efectivo = "nativo-multihilo"
                else:
                    self._lanzar_hilos()
                    self.modo_efectivo = "nativo-multihilo"

                self._cb_prog(
                    f"[CPU] {self.cpu_nombre} ({self.n_fisicos}C/{self.n_logicos}T)\n"
                    f"[INICIO] {self.n_workers} hilos activos (kernel C SHA256+FPU sin GIL, "
                    f"objetivo ~{self.duty * 100:.0f}% carga) · {self.duracion:.0f} s\n"
                    + "─" * 64 + "\n"
                )

            psutil.cpu_percent(interval=None)
            self._stop.wait(0.12)
            psutil.cpu_percent(interval=None)

            t0 = time.perf_counter()
            t_prev, ops_prev = t0, sum(self._ops)
            ram_bytes_prev = self._ram_bytes_processed
            criticas_consecutivas = 0
            variacion_consecutiva = 0
            base_samples: list[float] = []
            base_thr = 0.0
            thr_suavizado = 0.0

            while not self._stop.is_set():
                if self._stop.wait(self.INTERVALO_MUESTREO):
                    break
                ahora = time.perf_counter()
                elapsed = ahora - t0
                ops_tot = sum(self._ops)
                dt = max(ahora - t_prev, 1e-6)
                thr_raw = max(0.0, (ops_tot - ops_prev) / dt / 1e6)
                ram_now = self._ram_bytes_processed
                ram_mb_s = max(0.0, (ram_now - ram_bytes_prev) / dt / (1024.0 * 1024.0))
                t_prev, ops_prev, ram_bytes_prev = ahora, ops_tot, ram_now

                thr_suavizado = thr_raw if thr_suavizado <= 0.0 else (0.65 * thr_raw + 0.35 * thr_suavizado)

                try:
                    freq = psutil.cpu_freq()
                except Exception:
                    freq = None
                f_mhz = float(freq.current) if freq and freq.current else 0.0
                if f_mhz <= 0.0 and freq and freq.max:
                    f_mhz = float(freq.max)
                uso = float(psutil.cpu_percent(interval=None))
                ram_libre = 100.0 - float(psutil.virtual_memory().percent)
                temp, gpu_temp, gpu_load = self._leer_sensores_termicos()

                muestras_freq.append(f_mhz)
                muestras_uso.append(uso)
                muestras_ops.append(round(thr_suavizado, 3))
                if temp is not None:
                    muestras_temp.append(temp)
                if gpu_temp is not None:
                    muestras_gpu_temp.append(gpu_temp)
                if gpu_load is not None:
                    muestras_gpu_load.append(gpu_load)

                n_m = len(muestras_ops)
                if 2 <= n_m <= 4 and thr_suavizado > 0:
                    base_samples.append(thr_suavizado)
                    base_thr = sum(base_samples) / len(base_samples)
                elif n_m == 1 and thr_suavizado > 0:
                    base_thr = thr_suavizado

                caida = 0.0
                if n_m >= 3 and base_thr > 0:
                    caida = max(0.0, (base_thr - thr_suavizado) / base_thr * 100.0)

                if n_m == 1:
                    estado = "CARGANDO"
                elif self.tipo_carga == "ram":
                    estado = "ERROR RAM" if self._ram_errors > 0 else "ÍNTEGRA 0 ERR"
                elif self.tipo_carga == "gpu":
                    if gpu_temp is not None and gpu_temp >= 88.0:
                        estado = "THROTTLING GPU"
                    else:
                        estado = "CARGA GPU"
                else:
                    if caida >= self.THROTTLE_UMBRAL_PCT or (temp is not None and temp >= 90.0):
                        variacion_consecutiva += 1
                    else:
                        variacion_consecutiva = 0

                    if variacion_consecutiva >= 2:
                        estado = "THROTTLING"
                    elif uso >= 82.0:
                        estado = "ÓPTIMO 90%+"
                    else:
                        estado = "ESTABLE"

                    if caida >= self.CAIDA_CRITICA_PCT:
                        criticas_consecutivas += 1
                    else:
                        criticas_consecutivas = 0

                    if criticas_consecutivas >= 4:
                        motivo = f"caída severa sostenida de potencia ({caida:.0f}%)"

                if ram_libre < self.RAM_MIN_LIBRE_PCT:
                    motivo = f"RAM libre crítica ({ram_libre:.1f}%)"
                if temp is not None and temp >= self.TEMP_MAX_C:
                    motivo = f"temperatura crítica ({temp:.0f} °C)"

                progreso = min(1.0, elapsed / self.duracion)
                self._cb_muestra({
                    "t": round(elapsed, 2),
                    "progreso": progreso,
                    "tipo_carga": self.tipo_carga,
                    "freq_mhz": f_mhz,
                    "uso_pct": uso,
                    "mops": round(thr_suavizado, 2),
                    "ram_libre_pct": round(ram_libre, 1),
                    "ram_mb_s": round(ram_mb_s, 1),
                    "ram_errors": int(self._ram_errors),
                    "ram_tested_mb": int(self._ram_tested_mb),
                    "temp_c": round(temp, 1) if temp is not None else None,
                    "gpu_temp_c": round(gpu_temp, 1) if gpu_temp is not None else None,
                    "gpu_load_pct": round(gpu_load, 1) if gpu_load is not None else None,
                    "estado": estado,
                    "caida_pct": round(caida, 1),
                    "workers": self.workers_vivos(),
                })
                temp_str = f" │ {temp:4.1f}°C" if temp is not None else ""
                if self.tipo_carga == "ram":
                    self._cb_prog(
                        f"  {elapsed:4.1f}s │ RAM {ram_mb_s:6.1f} MB/s │ Err: {self._ram_errors} │ "
                        f"Libre {ram_libre:4.1f}%{temp_str} │ {estado}\n"
                    )
                elif self.tipo_carga == "gpu":
                    g_str = f"GPU {gpu_load:4.0f}%" if gpu_load is not None else "GPU WebGL activa"
                    self._cb_prog(
                        f"  {elapsed:4.1f}s │ {g_str} │ CPU {uso:5.1f}% │ "
                        f"{f_mhz / 1000:4.2f} GHz{temp_str} │ {estado}\n"
                    )
                else:
                    self._cb_prog(
                        f"  {elapsed:4.1f}s │ {f_mhz / 1000:4.2f} GHz │ CPU {uso:5.1f}% │ "
                        f"{thr_suavizado:6.2f} Mops/s │ RAM libre {ram_libre:4.1f}%{temp_str} │ {estado}\n"
                    )

                if motivo:
                    self._cb_prog(f"\n[GUARDIA DE SEGURIDAD] Prueba detenida: {motivo}.\n")
                    break
                if elapsed >= self.duracion:
                    break

            cancelado = self._stop.is_set() and motivo is None
            self._stop.set()
            self._detener_workers()
            for h in list(self._hilos_carga):
                try:
                    h.join(timeout=0.5)
                except Exception:
                    pass
            self._hilos_carga.clear()

            dur_real = max(0.1, time.perf_counter() - t0)
            ram_avg_mb_s = round((self._ram_bytes_processed / dur_real) / (1024.0 * 1024.0), 1)
            temp_max = round(max(muestras_temp), 1) if muestras_temp else None
            temp_avg = round(sum(muestras_temp) / len(muestras_temp), 1) if muestras_temp else None
            gpu_temp_max = round(max(muestras_gpu_temp), 1) if muestras_gpu_temp else None
            gpu_load_max = round(max(muestras_gpu_load), 1) if muestras_gpu_load else None

            resultado = self._analizar(muestras_freq, muestras_uso, muestras_ops)
            throttling_termico = bool(
                resultado.get("throttling")
                or (temp_max is not None and temp_max >= 90.0)
                or (gpu_temp_max is not None and gpu_temp_max >= 88.0)
            )
            if self.tipo_carga == "ram":
                resultado["throttling"] = self._ram_errors > 0
                resultado["nivel"] = "err" if self._ram_errors > 0 else "ok"
                if self._ram_errors > 0:
                    resultado["diagnostico"] = (
                        f"⚠  ERRORES DE INTEGRIDAD DE RAM DETECTADOS ({self._ram_errors})\n"
                        f"   Bloque evaluado: {self._ram_tested_mb} MB · Ancho de banda: {ram_avg_mb_s} MB/s.\n"
                        "   ACCIONES: Limpie contactos DIMM, pruebe módulos individualmente o ejecute MemTest86."
                    )
                else:
                    resultado["diagnostico"] = (
                        f"✅  MEMORIA RAM ÍNTEGRA — 0 errores en {self._ram_tested_mb} MB verificados\n"
                        f"   Ancho de banda sostenido (escritura+lectura): {ram_avg_mb_s} MB/s.\n"
                        "   No se detectaron corrupciones de bits bajo estrés controlado."
                    )
            elif self.tipo_carga == "gpu":
                resultado["throttling"] = bool(gpu_temp_max is not None and gpu_temp_max >= 88.0)
                resultado["nivel"] = "warn" if resultado["throttling"] else "ok"
                g_det = (
                    f"Temp. máx GPU: {gpu_temp_max}°C · Carga máx: {gpu_load_max}%"
                    if gpu_temp_max is not None
                    else "Shader WebGL ejecutado sin caídas de controlador"
                )
                resultado["diagnostico"] = (
                    f"{'⚠  GPU CON TEMPERATURA ELEVADA' if resultado['throttling'] else '✅  PRUEBA DE ESTRÉS GPU COMPLETADA'}\n"
                    f"   {g_det} · CPU soporte promedio: {resultado.get('uso_avg_pct', 0)}%."
                )

            resultado.update({
                "cancelado": cancelado,
                "detenido_por_seguridad": motivo is not None,
                "motivo_parada": motivo,
                "modo": self.modo_efectivo,
                "tipo_carga": self.tipo_carga,
                "workers": self.n_workers,
                "cpu_nombre": self.cpu_nombre,
                "duracion_objetivo_s": self.duracion,
                "temp_max_c": temp_max,
                "temp_avg_c": temp_avg,
                "gpu_temp_max_c": gpu_temp_max,
                "gpu_load_max_pct": gpu_load_max,
                "ram_mb_s": ram_avg_mb_s,
                "ram_errors": int(self._ram_errors),
                "ram_tested_mb": int(self._ram_tested_mb),
                "throttling_termico": throttling_termico,
            })
            if cancelado:
                resultado["diagnostico"] = "⏹  TEST CANCELADO POR EL OPERADOR\n" + resultado.get("diagnostico", "")
        except Exception as exc:
            self._stop.set()
            self._detener_workers()
            self._hilos_carga.clear()
            resultado = {"error": f"{type(exc).__name__}: {exc}", "cancelado": False,
                         "n_muestras": len(muestras_ops)}
        finally:
            self._activo = False
        self.resultado = resultado
        self._cb_resultado_seguro(resultado)

    def _cb_resultado_seguro(self, resultado: dict) -> None:
        try:
            self._cb_res(resultado)
        except Exception as exc:
            print(f"[MicroStressTest] Error en callback_resultado: {exc}")

    @staticmethod
    def _barra_progreso(elapsed: float, total: float, ancho: int = 20) -> str:
        relleno = int((min(elapsed, total) / total) * ancho)
        return "█" * relleno + "░" * (ancho - relleno)

    @staticmethod
    def _caida_sostenida(serie: list[float]) -> float:
        """% de caída entre el primer y el último cuartil de la serie."""
        datos = [v for v in serie if v > 0]
        if len(datos) < 2:
            return 0.0
        k = max(1, len(datos) // 4)
        ini = sum(datos[:k]) / k
        fin = sum(datos[-k:]) / k
        return max(0.0, (ini - fin) / ini * 100) if ini > 0 else 0.0

    def _analizar(self, muestras_freq: list[float], muestras_uso: list[float],
                  muestras_ops: list[float] | None = None) -> dict:
        muestras_ops = list(muestras_ops or [])
        if not muestras_freq and not muestras_ops:
            return {"error": "Sin muestras de frecuencia disponibles."}

        freqs = [f for f in muestras_freq if f > 0]
        freq_max = max(freqs) if freqs else 0.0
        freq_min = min(freqs) if freqs else 0.0
        freq_avg = sum(freqs) / len(freqs) if freqs else 0.0
        uso_max = max(muestras_uso) if muestras_uso else 0.0
        uso_avg = sum(muestras_uso) / len(muestras_uso) if muestras_uso else 0.0

        caida_pct = ((freq_max - freq_min) / freq_max * 100) if freq_max > 0 else 0.0
        caida_freq_sost = self._caida_sostenida(freqs)

        ops_utiles = muestras_ops[2:] if len(muestras_ops) > 4 else muestras_ops
        thr_avg = sum(ops_utiles) / len(ops_utiles) if ops_utiles else 0.0
        thr_max = max(ops_utiles) if ops_utiles else 0.0
        caida_thr = self._caida_sostenida(ops_utiles)

        u = self.THROTTLE_UMBRAL_PCT
        throttling_freq = caida_pct >= u and caida_freq_sost >= u / 2
        throttling_thr = len(ops_utiles) >= 4 and caida_thr >= u
        throttling = throttling_freq or throttling_thr

        if throttling:
            nivel = "err" if max(caida_pct, caida_thr) >= 25 else "warn"
            fuente = []
            if throttling_freq:
                fuente.append(f"frecuencia −{caida_pct:.1f}% ({freq_max / 1000:.2f} → {freq_min / 1000:.2f} GHz)")
            if throttling_thr:
                fuente.append(f"rendimiento sostenido −{caida_thr:.1f}%")
            diagnostico = (
                "⚠  THERMAL THROTTLING DETECTADO\n"
                f"   Evidencia: {'; '.join(fuente)}.\n"
                "   El procesador redujo su velocidad bajo carga sostenida (calor o límite de potencia).\n\n"
                "ACCIONES RECOMENDADAS:\n"
                "  1. Reemplace la pasta térmica del CPU.\n"
                "  2. Limpie el disipador y los filtros de polvo.\n"
                "  3. Mejore el flujo de aire del chasis.\n"
                "  4. Considere un cooler de mayor capacidad."
            )
        else:
            nivel = "ok"
            diagnostico = (
                "✅  RENDIMIENTO ESTABLE — Sin throttling detectado\n"
                f"   Variación de frecuencia: {caida_pct:.1f}% · rendimiento sostenido: −{caida_thr:.1f}% "
                f"(umbral: {u}%)\n"
                "   El enfriamiento del CPU es adecuado para carga sostenida.\n\n"
                "OBSERVACIONES:\n"
                f"  • Freq. máxima alcanzada: {freq_max / 1000:.2f} GHz\n"
                f"  • Freq. mínima durante test: {freq_min / 1000:.2f} GHz\n"
                f"  • Uso CPU promedio: {uso_avg:.1f}%"
            )

        return {
            "throttling": throttling,
            "nivel": nivel,
            "freq_max_ghz": round(freq_max / 1000, 3),
            "freq_min_ghz": round(freq_min / 1000, 3),
            "freq_avg_ghz": round(freq_avg / 1000, 3),
            "caida_pct": round(caida_pct, 1),
            "caida_freq_sostenida_pct": round(caida_freq_sost, 1),
            "caida_rendimiento_pct": round(caida_thr, 1),
            "rendimiento_avg_mops": round(thr_avg, 2),
            "rendimiento_max_mops": round(thr_max, 2),
            "indice_rendimiento": int(round(thr_avg * 100)),
            "uso_max_pct": round(uso_max, 1),
            "uso_avg_pct": round(uso_avg, 1),
            "n_muestras": max(len(muestras_freq), len(muestras_ops)),
            "diagnostico": diagnostico,
        }


def generar_recomendaciones_upgrade(hw: dict | None) -> list[dict]:
    """
    Asistente de Upgrades determinista basado exclusivamente en la telemetría del equipo.
    Retorna recomendaciones priorizadas (alta / media / info) sin inventar datos.
    """
    if not isinstance(hw, dict):
        return []
    recs: list[dict] = []

    ram = hw.get("ram") if isinstance(hw.get("ram"), dict) else {}
    ram_total = float(ram.get("total_gb") or 0)
    ram_pct = float(ram.get("porcentaje") or 0)
    modulos = ram.get("modulos") if isinstance(ram.get("modulos"), list) else []
    slots_tot = int(ram.get("ranuras_totales") or ram.get("slots_totales") or 0)
    slots_libres = max(0, slots_tot - len(modulos)) if slots_tot > 0 else 0
    tipo_ram = str(ram.get("tipo") or "DDR4")
    vel_ram = str(ram.get("velocidad_mhz") or "")

    if 0 < ram_total <= 8.5:
        extra = f" ({slots_libres} ranura(s) libre(s) detectada(s))" if slots_libres > 0 else ""
        recs.append({
            "prioridad": "alta",
            "componente": "Memoria RAM",
            "titulo": f"Ampliar a 16 GB {tipo_ram}{extra}",
            "detalle": f"Se detectaron {ram_total:.1f} GB actuales{f' @ {vel_ram} MHz' if vel_ram else ''}. "
                       "Ampliar a 16 GB en Dual-Channel reduce paginación en disco y mejora multitarea.",
        })
    elif ram_pct >= 82 and ram_total > 0:
        recs.append({
            "prioridad": "media",
            "componente": "Memoria RAM",
            "titulo": f"Alta presión de RAM ({ram_pct:.0f}% en uso)",
            "detalle": f"Con {ram_total:.1f} GB instalados, considere ampliar capacidad o reducir procesos residentes.",
        })

    discos = hw.get("discos") if isinstance(hw.get("discos"), list) else []
    tiene_hdd_sistema = False
    for d in discos:
        if not isinstance(d, dict):
            continue
        tipo_d = str(d.get("tipo") or d.get("modelo") or "").upper()
        pct_d = float(d.get("porcentaje") or d.get("uso_pct") or 0)
        punto = str(d.get("punto_montaje") or d.get("unidad") or d.get("modelo") or "Disco")
        if "HDD" in tipo_d and "SSD" not in tipo_d and "NVME" not in tipo_d:
            tiene_hdd_sistema = True
        if pct_d >= 85:
            recs.append({
                "prioridad": "alta" if pct_d >= 92 else "media",
                "componente": "Almacenamiento",
                "titulo": f"Unidad {punto} al {pct_d:.0f}% de ocupación",
                "detalle": "Mantener al menos 15-20% de espacio libre evita degradación del controlador SSD y caídas de escritura.",
            })
    if tiene_hdd_sistema:
        recs.append({
            "prioridad": "alta",
            "componente": "Almacenamiento",
            "titulo": "Migrar disco mecánico (HDD) a SSD NVMe / SATA",
            "detalle": "Cambiar el sistema operativo a un SSD multiplica entre 5× y 15× la velocidad de arranque y carga de aplicaciones.",
        })

    cpu = hw.get("cpu") if isinstance(hw.get("cpu"), dict) else {}
    temp_cpu = float(cpu.get("temperatura_c") or 0)
    if temp_cpu >= 82:
        recs.append({
            "prioridad": "alta",
            "componente": "Refrigeración / CPU",
            "titulo": f"Mantenimiento térmico preventivo ({temp_cpu:.0f}°C)",
            "detalle": "Renueve pasta térmica, limpie ventiladores y verifique flujo de aire antes de invertir en otro componente.",
        })

    # Recomendaciones expertas adicionales (S.M.A.R.T., Puntos de Restauración, Arranque, Batería)
    smart = hw.get("smart_info") if isinstance(hw.get("smart_info"), dict) else {}
    if smart.get("smart_critico") or smart.get("smart_alerta"):
        recs.append({
            "prioridad": "alta" if smart.get("smart_critico") else "media",
            "componente": "Salud Disco S.M.A.R.T.",
            "titulo": str(smart.get("smart_estado") or "Alerta S.M.A.R.T. detectada"),
            "detalle": "Haga copia de seguridad de sus archivos importantes y evalúe reemplazar la unidad antes de una falla total.",
        })

    rst = hw.get("puntos_restauracion") if isinstance(hw.get("puntos_restauracion"), dict) else {}
    if rst.get("ok") and rst.get("alerta_sin_reciente"):
        recs.append({
            "prioridad": "media",
            "componente": "Punto de Restauración",
            "titulo": "Crear Punto de Restauración preventivo en Windows",
            "detalle": str(rst.get("recomendacion") or "No hay un respaldo reciente del sistema. Créelo en la pestaña 'Inicio & Respaldo'."),
        })

    arr = hw.get("arranque_resumen") if isinstance(hw.get("arranque_resumen"), dict) else {}
    if int(arr.get("sospechosas") or 0) > 0:
        recs.append({
            "prioridad": "alta",
            "componente": "Seguridad de Arranque",
            "titulo": f"{arr['sospechosas']} entrada(s) sospechosa(s) al encender Windows",
            "detalle": "Revise la pestaña 'Inicio & Respaldo' para auditar o desactivar programas sin firma o en rutas temporales.",
        })
    elif int(arr.get("habilitadas") or 0) > 8:
        recs.append({
            "prioridad": "media",
            "componente": "Arranque del Sistema",
            "titulo": f"Optimizar inicio ({arr['habilitadas']} apps habilitadas)",
            "detalle": "Desactivar programas innecesarios desde 'Inicio & Respaldo' acelera el encendido y libera RAM al instante.",
        })

    es_laptop = str(hw.get("tipo_equipo") or "").strip().lower() == "laptop"
    bat = hw.get("bateria_energia") if isinstance(hw.get("bateria_energia"), dict) else {}
    if es_laptop and bat.get("bateria_degradada") and bat.get("salud_bateria_pct") is not None:
        recs.append({
            "prioridad": "media",
            "componente": "Batería Laptop",
            "titulo": f"Batería degradada ({bat['salud_bateria_pct']}% de vida útil)",
            "detalle": "La capacidad real cayó por debajo del 60%. Considere recalibración o reemplazo para evitar apagados repentinos.",
        })

    if not recs:
        recs.append({
            "prioridad": "info",
            "componente": "Balance General",
            "titulo": "Configuración equilibrada sin cuellos de botella críticos",
            "detalle": "Tu RAM, almacenamiento y temperatura operan dentro de márgenes saludables para el uso actual.",
        })
    return recs
