"""Pruebas unitarias del rediseño multiplataforma (Windows 11, macOS y Linux)."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path


class TestOSChromeAndThemes(unittest.TestCase):
    def test_detect_native_os_mapping(self):
        from core.os_chrome import normalizar_perfil_so, detectar_so_nativo

        self.assertEqual(detectar_so_nativo("win32"), "windows")
        self.assertEqual(detectar_so_nativo("darwin"), "macos")
        self.assertEqual(detectar_so_nativo("linux"), "linux")
        self.assertEqual(detectar_so_nativo("freebsd"), "linux")

        self.assertEqual(normalizar_perfil_so("win"), "windows")
        self.assertEqual(normalizar_perfil_so("macOS"), "macos")
        self.assertEqual(normalizar_perfil_so("Linux"), "linux")
        self.assertEqual(normalizar_perfil_so("auto", platform="darwin"), "macos")

    def test_theme_persistence_roundtrip(self):
        from core.os_chrome import guardar_preferencia_so, cargar_preferencia_so

        with tempfile.TemporaryDirectory() as tmp:
            pref_file = Path(tmp) / "ui_prefs.json"
            guardar_preferencia_so("macos", ruta=pref_file)
            self.assertEqual(cargar_preferencia_so(ruta=pref_file), "macos")
            guardar_preferencia_so("auto", ruta=pref_file)
            self.assertEqual(cargar_preferencia_so(ruta=pref_file), "auto")

    def test_three_os_palettes_are_distinct_and_mutate_in_place(self):
        import core.ui_theme as ui_theme

        p_ref = ui_theme.P
        spec_ref = ui_theme.THEME_SPEC

        ui_theme.aplicar_perfil_so("windows")
        win_bg = p_ref["bg"]
        win_accent = p_ref["acento"]
        win_rail = spec_ref["rail_indicator"]

        ui_theme.aplicar_perfil_so("macos")
        mac_bg = p_ref["bg"]
        mac_accent = p_ref["acento"]
        mac_rail = spec_ref["rail_indicator"]

        ui_theme.aplicar_perfil_so("linux")
        lin_bg = p_ref["bg"]
        lin_accent = p_ref["acento"]
        lin_rail = spec_ref["rail_indicator"]

        self.assertIs(p_ref, ui_theme.P)
        self.assertIs(spec_ref, ui_theme.THEME_SPEC)
        self.assertEqual(len({win_bg, mac_bg, lin_bg}), 3)
        self.assertEqual(len({win_accent, mac_accent, lin_accent}), 3)
        self.assertEqual(win_rail, "bar_left")
        self.assertEqual(mac_rail, "pill")
        self.assertEqual(lin_rail, "terminal_box")
        self.assertTrue(spec_ref["show_keycaps"])

        # Restaurar perfil nativo
        ui_theme.aplicar_perfil_so("auto")

    def test_paid_os_theme_entitlement_rules(self):
        from core.os_chrome import estilo_so_desbloqueado, item_id_estilo_so, OS_THEME_PRICE_CENTS

        self.assertEqual(OS_THEME_PRICE_CENTS, 1000)
        self.assertEqual(item_id_estilo_so("macos"), "os_theme_macos")
        self.assertEqual(item_id_estilo_so("linux"), "os_theme_linux")
        self.assertEqual(item_id_estilo_so("windows"), "os_theme_windows")

        # En Windows: Windows gratis, macOS y Linux bloqueados sin compra
        self.assertTrue(estilo_so_desbloqueado("windows", owned_items=[], platform="win32"))
        self.assertFalse(estilo_so_desbloqueado("macos", owned_items=[], platform="win32"))
        self.assertFalse(estilo_so_desbloqueado("linux", owned_items=[], platform="win32"))

        # Con compra verificada en servidor: desbloqueado
        self.assertTrue(estilo_so_desbloqueado("macos", owned_items=["os_theme_macos"], platform="win32"))
        self.assertTrue(estilo_so_desbloqueado("linux", owned_items=["os_theme_linux"], platform="win32"))

        # En macOS: macOS gratis, Windows bloqueado sin compra
        self.assertTrue(estilo_so_desbloqueado("macos", owned_items=[], platform="darwin"))
        self.assertFalse(estilo_so_desbloqueado("windows", owned_items=[], platform="darwin"))

    def test_hex_to_colorref_bgr(self):
        from core.os_chrome import hex_a_colorref

        # #161920 -> R=0x16, G=0x19, B=0x20 -> COLORREF 0x00201916
        self.assertEqual(hex_a_colorref("#161920"), 0x00201916)
        self.assertEqual(hex_a_colorref("#38BDF8"), 0x00F8BD38)


class TestVectorIconsEngine(unittest.TestCase):
    def test_all_registered_icons_render_hidpi_rgba(self):
        from core.ui_icons import ICONOS_DISPONIBLES, render_icono_pil

        self.assertGreaterEqual(len(ICONOS_DISPONIBLES), 30)
        for style in ("windows", "macos", "linux"):
            for name in ICONOS_DISPONIBLES:
                img = render_icono_pil(name, color="#38BDF8", size=18, os_style=style)
                self.assertEqual(img.mode, "RGBA")
                self.assertEqual(img.size, (36, 36))
                # Confirmar que el icono no está vacío (tiene píxeles visibles)
                alpha_bbox = img.getchannel("A").getbbox()
                self.assertIsNotNone(alpha_bbox, f"Icono vacío: {name} ({style})")


class TestBuildPackagingContract(unittest.TestCase):
    def test_new_modules_listed_in_build_hidden_imports(self):
        import build_executable

        hidden = set(build_executable.HIDDEN_IMPORTS)
        for mod in ("core.os_chrome", "core.ui_icons", "ui.workbench_shell"):
            self.assertIn(mod, hidden, f"Falta {mod} en build_executable.HIDDEN_IMPORTS")


class TestWorkbenchGUISmoke(unittest.TestCase):
    """Levanta la ventana real de IndiServ sin red y verifica los 3 perfiles SO y todas las vistas."""

    SAMPLE_HW = {
        "nombre_cpu": "Intel Core i7-13620H",
        "nucleos": 10,
        "hilos": 16,
        "uso_cpu_total": 18.4,
        "frecuencia_actual_ghz": 3.85,
        "frecuencia_actual_mhz": 3850,
        "ram_total_mb": "16384 MB",
        "ram_disponible_mb": "9120 MB",
        "ram_total_gb": 16.0,
        "ram_uso_pct": 44.3,
        "ram_tipo": "DDR5",
        "ram_velocidad": "4800 MHz",
        "ram_slots_totales": 2,
        "ram_ranuras_ocupadas": 1,
        "gpu_principal": "NVIDIA GeForce RTX 4060 Laptop GPU",
        "mb_fabricante": "LENOVO",
        "mb_modelo": "LNVNB161216",
        "bios_fabricante": "LENOVO",
        "bios_version": "SUCN16WW",
        "bios_fecha": "2025-11-10",
        "so": "Windows 11 Home",
        "so_build": "26100",
        "uptime": "4h 12m",
        "tipo_equipo": "laptop",
        "equipo_es_oem": True,
        "equipo_modelo_comercial": "Lenovo LOQ 15IRH8",
        "particiones": [
            {"dispositivo": "C:\\", "punto_montaje": "C:\\", "total_gb": 476.0, "usado_gb": 210.0, "libre_gb": 266.0, "porcentaje": 44.1}
        ],
        "smart_estado": "OK (NVMe 98% vida)",
        "arranque_resumen": {"habilitadas": 5, "sospechosas": 0},
        "puntos_restauracion": {"ok": True, "proteccion_activa": True, "alerta_sin_reciente": False, "total": 2, "puntos": []},
        "eventos_criticos": {"total_criticos": 0, "kernel_power_41": 0, "bsod_1001": 0, "whea_hw": 0, "disk_io": 0, "minidumps_recientes": 0, "eventos": []},
        "bateria_energia": {"salud_bateria_pct": 94, "plan_energia": "Equilibrado"},
        "pnp_reinicio": {"errores_criticos": 0, "reinicio_pendiente": False, "errores_pnp": []},
        "red_interfaces": [{"nombre": "Wi-Fi", "ip": "192.168.1.42", "velocidad_mbps": 866, "activa": True}],
        "latencia_red_ms": 14.2,
    }

    def test_render_all_os_profiles_tabs_palette_and_views(self):
        import customtkinter as ctk
        from ui.app_core import AppIndiServ
        from ui.workbench_shell import WORKBENCH_TABS, CommandPaletteModal
        from core.os_chrome import detectar_so_nativo
        from core.ui_theme import obtener_perfil_so_activo

        orig_init_sess = AppIndiServ._iniciar_con_sesion_o_login
        orig_full = AppIndiServ._aplicar_pantalla_completa
        try:
            AppIndiServ._iniciar_con_sesion_o_login = lambda self: None
            AppIndiServ._aplicar_pantalla_completa = lambda self, activar: None
            app = AppIndiServ()
        finally:
            AppIndiServ._iniciar_con_sesion_o_login = orig_init_sess
            AppIndiServ._aplicar_pantalla_completa = orig_full

        try:
            app.withdraw()
            app.dni_usuario_activo = "75509123"
            app.usuario_activo_info = {"dni": "75509123", "nickname": "By2002", "rol": "operator", "owned_items": []}
            app.hardware_detectado = dict(self.SAMPLE_HW)
            app.pantalla_dashboard()
            app.update_idletasks()

            so_nat = detectar_so_nativo()
            self.assertEqual(obtener_perfil_so_activo(), so_nat)

            # 1. Bloqueo de pago S/ 10.00: sin compra NO permite cambiar a otro SO
            otro_so = "macos" if so_nat != "macos" else "linux"
            res_bloq = app.cambiar_perfil_so(otro_so, notificar=False, validar_compra=True)
            self.assertEqual(res_bloq, so_nat)
            self.assertEqual(obtener_perfil_so_activo(), so_nat)

            # 2. Verificar que TODOS los botones del rail lateral son CTkButton clicables
            self.assertGreaterEqual(len(app._rail_nav_items), 14)
            for meta in WORKBENCH_TABS:
                item = app._rail_nav_items[meta["id"]]
                self.assertIsInstance(item["btn"], ctk.CTkButton)
                item["btn"].invoke()
                app.update_idletasks()
                self.assertEqual(app.tabs_dashboard.get(), meta["id"])
                self.assertTrue(app._workbench_activo())

            # 3. Verificar que Diagnóstico Experto, Mapa 2D, Tickets y Cuenta se abren AL COSTADO del rail sin ocultarlo
            for view_id in ("multisintoma", "buscador", "stress", "arbol", "mapa2d", "tickets", "cuenta"):
                app._rail_nav_items[view_id]["btn"].invoke()
                app.update_idletasks()
                self.assertTrue(app._workbench_activo(), f"El rail desapareció al abrir {view_id}")
                self.assertEqual(app.tabs_dashboard.get(), view_id)

            # Volver a General por clic del rail
            app._rail_nav_items["General"]["btn"].invoke()
            app.update_idletasks()
            self.assertEqual(app.tabs_dashboard.get(), "General")

            # 4. Con compra validada en owned_items, SÍ permite activar macOS y Linux
            app.usuario_activo_info["owned_items"] = ["os_theme_windows", "os_theme_macos", "os_theme_linux"]
            for perfil in ("windows", "macos", "linux"):
                activo = app.cambiar_perfil_so(perfil, notificar=False, validar_compra=True)
                self.assertEqual(activo, perfil)
                self.assertEqual(obtener_perfil_so_activo(), perfil)
                app.update_idletasks()

            # 5. Verificar Paleta Ctrl+K (contiene acceso a Tienda S/ 10.00 y no cambio gratuito)
            pal = CommandPaletteModal(app)
            app.update_idletasks()
            self.assertGreaterEqual(len(pal._acciones), 15)
            pal._var_query.set("tienda")
            app.update_idletasks()
            self.assertTrue(any("10.00" in a["title"] for a in pal._filtradas))
            pal._cerrar()
        finally:
            try:
                app.cambiar_perfil_so("auto", notificar=False, validar_compra=False)
            except Exception:
                pass
            try:
                app.destroy()
            except Exception:
                pass


if __name__ == "__main__":
    unittest.main()
