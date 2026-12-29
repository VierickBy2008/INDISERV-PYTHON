"""Pruebas unitarias y de seguridad del puente IPC WebView2 (Opción A)."""

from __future__ import annotations

import json
import time
import unittest

import build_executable
from core.os_chrome import detectar_so_nativo
from ui.webview_app import resolver_ruta_web_dist
from ui.webview_bridge import IndiServBridge, _es_url_mercadopago_segura


class TestWebViewBridgeSecurityAndContract(unittest.TestCase):
    def test_dist_bundle_and_build_hidden_imports_present(self):
        from pathlib import Path
        dist = resolver_ruta_web_dist()
        self.assertTrue((dist / "index.html").is_file(), f"Falta {dist / 'index.html'}")
        for mod in ("ui.webview_bridge", "ui.webview_app", "webview", "segno"):
            self.assertIn(mod, build_executable.HIDDEN_IMPORTS)
        req_txt = (Path(build_executable.ROOT) / "requirements.txt").read_text(encoding="utf-8")
        self.assertIn("pywebview", req_txt)
        self.assertIn("segno", req_txt)
        self.assertIn("PyQt6-WebEngine", req_txt)

    def test_cross_platform_window_move_and_bounds(self):
        import types
        b = IndiServBridge()
        try:
            moves = []
            resizes = []
            b._window = types.SimpleNamespace(
                x=120,
                y=80,
                width=1280,
                height=800,
                move=lambda x, y: moves.append((x, y)),
                resize=lambda w, h: resizes.append((w, h)),
                maximize=lambda: None,
                restore=lambda: None,
            )
            r_mv = b.window_move_to(240, 150)
            self.assertTrue(r_mv["ok"])
            self.assertEqual(moves[-1], (240, 150))

            # Tamaño mínimo protegido (1040x680)
            r_bd = b.window_set_bounds(10, 20, 600, 400)
            self.assertTrue(r_bd["ok"])
            self.assertEqual(resizes[-1], (1040, 680))
            self.assertEqual(moves[-1], (10, 20))
        finally:
            b._live_stop.set()

    def test_mercadopago_https_whitelist(self):
        self.assertTrue(_es_url_mercadopago_segura("https://www.mercadopago.com.pe/checkout/v1/redirect?pref_id=123"))
        self.assertTrue(_es_url_mercadopago_segura("https://mercadopago.com/pay"))
        self.assertFalse(_es_url_mercadopago_segura("http://www.mercadopago.com.pe/checkout"))
        self.assertFalse(_es_url_mercadopago_segura("https://mercadopago.com.pe.evil.test/checkout"))
        self.assertFalse(_es_url_mercadopago_segura("javascript:alert(1)"))
        self.assertFalse(_es_url_mercadopago_segura("file:///C:/Windows/win.ini"))

    def test_external_url_rejects_non_https(self):
        b = IndiServBridge()
        self.assertFalse(b.open_external_url("http://example.com")["ok"])
        self.assertFalse(b.open_external_url("javascript:alert(1)")["ok"])
        self.assertFalse(b.open_external_url("file:///C:/Windows/System32/cmd.exe")["ok"])

    def test_boot_and_paid_os_theme_gate(self):
        b = IndiServBridge()
        boot = b.get_app_boot()
        native = detectar_so_nativo()
        self.assertEqual(boot["native_os"], native)
        self.assertEqual(boot["active_theme"], native)
        self.assertEqual(boot["os_price_label"], "S/ 10.00")
        self.assertEqual(len(boot["ramas_arbol"]), 8)
        self.assertEqual(len(boot["sintomas"]), 15)
        self.assertGreaterEqual(len(boot["catalogo_dictamenes"]), 20)

        # Bloqueado sin compra para los otros dos SO
        for alt in ("windows", "macos", "linux"):
            if alt == native:
                res_ok = b.account_set_os_theme(alt)
                self.assertTrue(res_ok["ok"])
            else:
                res_lock = b.account_set_os_theme(alt)
                self.assertFalse(res_lock["ok"])
                self.assertTrue(res_lock.get("locked"))
                self.assertEqual(b._active_theme, native)

        # Desbloqueado al tener el ítem en owned_items del servidor
        b._user_info["owned_items"] = ["os_theme_macos", "os_theme_linux", "os_theme_windows"]
        other = "macos" if native != "macos" else "linux"
        res_unlocked = b.account_set_os_theme(other)
        self.assertTrue(res_unlocked["ok"])
        self.assertEqual(res_unlocked["active_theme"], other)

        # Al cerrar sesión revierte al SO nativo
        out_logout = b.auth_logout()
        self.assertEqual(out_logout["active_theme"], native)

    def test_fast_hardware_scan_and_diagnostics_json_safe(self):
        b = IndiServBridge()
        # Evitar disparar escaneo profundo en background durante el test rápido
        b.start_hardware_deep_scan = lambda: {"ok": True}  # type: ignore[method-assign]
        t0 = time.perf_counter()
        fast = b.scan_hardware_fast()
        dt_ms = (time.perf_counter() - t0) * 1000.0
        self.assertTrue(fast["ok"])
        self.assertLess(dt_ms, 1500.0, f"Fase rápida demasiado lenta: {dt_ms:.1f} ms")
        json.dumps(fast)

        live = b.get_live_metrics()
        self.assertTrue(live["ok"])
        self.assertIn("cpu", live)
        self.assertIn("ram", live)

        ms = b.diag_eval_multisymptom([0, 3, 7])
        self.assertTrue(ms["ok"])
        self.assertTrue(len(ms["resultados"]) > 0)
        json.dumps(ms)

        srch = b.diag_search_natural("pantalla azul jugando")
        self.assertTrue(srch["ok"])
        json.dumps(srch)

        v = b.diag_get_verdict(202)
        self.assertTrue(v["ok"])
        self.assertEqual(v["dictamen"]["codigo"], 202)
        json.dumps(v)

    def test_auth_login_handles_autenticado_flat_and_otp_responses(self):
        from core.cloud_gateway import CloudGateway

        orig = CloudGateway.iniciar_login_otp
        orig_cat = CloudGateway.obtener_catalogo_tienda
        CloudGateway.obtener_catalogo_tienda = staticmethod(lambda *a, **k: {"ok": False})
        try:
            b = IndiServBridge()
            # Caso 1: login directo exitoso (CloudGateway devuelve 'autenticado': True sin 'ok' ni 'user')
            CloudGateway.iniciar_login_otp = staticmethod(
                lambda dni, correo, pw, dh, dl: {
                    "autenticado": True,
                    "session_token": "tok_demo_123456",
                    "dni": dni,
                    "correo": correo,
                    "nickname": "Jesus",
                    "avatar_data": None,
                    "rol": "operator",
                }
            )
            r1 = b.auth_login("61303860", "jesus@unmsm.edu.pe", "pepe1234")
            self.assertTrue(r1["ok"])
            self.assertEqual(r1["user"]["dni"], "61303860")
            self.assertEqual(r1["user"]["nickname"], "Jesus")
            self.assertEqual(b._dni, "61303860")

            # Caso 2: dispositivo nuevo requiere OTP
            CloudGateway.iniciar_login_otp = staticmethod(
                lambda dni, correo, pw, dh, dl: {
                    "autenticado": False,
                    "requires_otp": True,
                    "challenge_id": "chl_abc",
                    "masked_email": "je***@unmsm.edu.pe",
                    "expires_in_sec": 600,
                    "resend_cooldown_sec": 60,
                }
            )
            r2 = b.auth_login("61303860", "jesus@unmsm.edu.pe", "pepe1234")
            self.assertTrue(r2["ok"])
            self.assertTrue(r2["requires_otp"])
            self.assertEqual(r2["challenge_id"], "chl_abc")
        finally:
            CloudGateway.iniciar_login_otp = orig
            CloudGateway.obtener_catalogo_tienda = orig_cat
            b.auth_logout()

    def test_diagnostic_catalog_and_ticket_normalization_and_twin_qr(self):
        from core.cloud_gateway import CloudGateway

        b = IndiServBridge()
        cat = b.get_diagnostic_catalog()
        self.assertTrue(cat["ok"])
        self.assertEqual(len(cat["ramas_arbol"]), 8)
        self.assertEqual(len(cat["sintomas"]), 15)
        self.assertGreaterEqual(len(cat["catalogo_dictamenes"]), 20)

        pol = b.get_legal_policy()
        self.assertTrue(pol["ok"])
        self.assertTrue(len(pol["text"]) > 100)

        # Normalización de tickets provenientes de Supabase (id_ticket + specs_json)
        orig_list = CloudGateway.listar_tickets_usuario
        orig_st = CloudGateway.obtener_share_token
        try:
            b._dni = "61303860"
            CloudGateway.listar_tickets_usuario = staticmethod(
                lambda dni, limite=120: [
                    {
                        "id_ticket": "6130-SCAN-ABCD1234",
                        "fecha_creacion": "2026-12-03T19:45:12+00:00",
                        "health_score": 92,
                        "cpu": "AMD Ryzen 7 7735HS with Radeon Graphics",
                        "placa_base": "LENOVO LNVNB161216",
                        "diagnostico": "Operación nominal",
                        "specs_json": {
                            "tipo_equipo": "laptop",
                            "tipo_evento": "Escaneo Profundo Manual",
                            "modelo_comercial": "Lenovo IdeaPad Gaming",
                            "errores_detectados": [{"area": "RAM", "titulo": "Uso alto"}],
                        },
                    }
                ]
            )
            CloudGateway.obtener_share_token = staticmethod(lambda tid: "st_demo_72h")

            res = b.list_my_tickets()
            self.assertTrue(res["ok"])
            self.assertEqual(len(res["tickets"]), 1)
            t = res["tickets"][0]
            self.assertEqual(t["id_ticket"], "6130-SCAN-ABCD1234")
            self.assertEqual(t["ticket_id"], "6130-SCAN-ABCD1234")
            self.assertEqual(t["tipo_equipo_label"], "Laptop")
            self.assertEqual(t["modelo_comercial"], "Lenovo IdeaPad Gaming")
            self.assertEqual(t["fecha_fmt"], "2026-12-03 19:45")
            self.assertEqual(len(t["errores_detectados"]), 1)

            twin = b.get_twin_3d_url("6130-SCAN-ABCD1234")
            self.assertTrue(twin["ok"])
            self.assertEqual(twin["ticket_id"], "6130-SCAN-ABCD1234")
            self.assertTrue(twin["has_share_token"])
            self.assertIn("#st=st_demo_72h", twin["url"])
            self.assertIn("<svg", twin["qr_svg"])
        finally:
            CloudGateway.listar_tickets_usuario = orig_list
            CloudGateway.obtener_share_token = orig_st

    def test_micro_stress_starts_emits_samples_and_3d_uploads_laptop_sync(self):
        import threading
        from core.cloud_gateway import CloudGateway

        b = IndiServBridge()
        events = []
        done_ev = threading.Event()

        def _cap_emit(ev_name, payload):
            events.append((ev_name, payload))
            if ev_name == "stress_done":
                done_ev.set()

        b._emit = _cap_emit  # type: ignore[method-assign]
        res = b.stress_start(5)
        self.assertTrue(res["ok"])
        self.assertGreaterEqual(res["workers"], 1)
        # Dejar tomar al menos una muestra y cancelar limpiamente
        time.sleep(1.3)
        b.stress_stop()
        self.assertTrue(done_ev.wait(timeout=5.0), "stress_done no llegó tras detener Micro-Stress")
        sample_evs = [p for n, p in events if n == "stress_sample"]
        self.assertGreaterEqual(len(sample_evs), 1, "Micro-Stress debe emitir muestras reales")
        self.assertIn("mops", sample_evs[0])
        self.assertIn("uso_pct", sample_evs[0])

        # Verificar que un dictamen del árbol se sube síncronamente con tipo_equipo='laptop' al abrir 3D
        uploaded_payloads = []
        orig_up = CloudGateway.subir_ticket
        orig_st = CloudGateway.obtener_share_token
        try:
            b._dni = "61303860"
            b._hw = {
                "tipo_equipo": "laptop",
                "equipo_modelo_comercial": "LENOVO LOQ 15ARP10E (83S0)",
                "nombre_cpu": "AMD Ryzen 7 7735HS",
                "mb_fabricante": "LENOVO",
                "mb_modelo": "LNVNB161216",
            }
            b._hw_deep_ready = True
            CloudGateway.subir_ticket = staticmethod(
                lambda tid, dni, hw, diag: (uploaded_payloads.append((tid, hw.get("tipo_equipo"))), True)[1]
            )
            CloudGateway.obtener_share_token = staticmethod(lambda tid: "st_laptop_sync")

            v = b.diag_get_verdict(302)
            self.assertTrue(v["ok"])
            self.assertIn("rama_id", v)
            twin = b.get_twin_3d_url(v["ticket_id"])
            self.assertTrue(twin["ok"])
            self.assertTrue(twin["uploaded"])
            self.assertEqual(twin["tipo_equipo"], "laptop")
            self.assertEqual(len(uploaded_payloads), 1)
            self.assertEqual(uploaded_payloads[0][0], v["ticket_id"])
            self.assertEqual(uploaded_payloads[0][1], "laptop")
        finally:
            CloudGateway.subir_ticket = orig_up
            CloudGateway.obtener_share_token = orig_st

    def test_live_metrics_background_sampler_and_twin_window_reopen_after_close(self):
        import types
        import webview
        from core.cloud_gateway import CloudGateway

        b = IndiServBridge()
        try:
            # Esperar una ventana real de muestreo del hilo dedicado (~0.55 s)
            time.sleep(0.9)
            snap = b.get_live_metrics()
            self.assertTrue(snap["ok"])
            self.assertIsInstance(snap["cores"], list)
            self.assertGreaterEqual(len(snap["cores"]), 1)
            expected_avg = round(sum(snap["cores"]) / len(snap["cores"]), 1)
            self.assertAlmostEqual(snap["cpu"], expected_avg, delta=0.2)
            self.assertGreater(snap["ram"], 0.0)
            self.assertGreater(snap["ram_total_gb"], 0.0)

            # Verificar _ventana_webview_viva para None y ventana cerrada (fuera de webview.windows)
            self.assertFalse(IndiServBridge._ventana_webview_viva(None))

            class _FakeEvent:
                def __init__(self):
                    self.handlers = []

                def __iadd__(self, fn):
                    self.handlers.append(fn)
                    return self

                def fire(self):
                    for fn in list(self.handlers):
                        fn()

            class _FakeWin:
                def __init__(self, title):
                    self.title = title
                    self.loaded_urls = []
                    self.native = types.SimpleNamespace(IsDisposed=False)
                    self.events = types.SimpleNamespace(closed=_FakeEvent())

                def load_url(self, u):
                    self.loaded_urls.append(u)

            created = []
            orig_windows = list(webview.windows)
            orig_create = webview.create_window
            orig_up = CloudGateway.subir_ticket
            orig_st = CloudGateway.obtener_share_token

            def _fake_create_window(**kwargs):
                w = _FakeWin(kwargs.get("title", ""))
                created.append(w)
                webview.windows.append(w)
                return w

            try:
                b._dni = "61303860"
                b._hw = {"tipo_equipo": "laptop", "nombre_cpu": "Test CPU"}
                b._hw_deep_ready = True
                CloudGateway.subir_ticket = staticmethod(lambda *a, **k: True)
                CloudGateway.obtener_share_token = staticmethod(lambda tid: "st_reopen_ok")
                webview.create_window = _fake_create_window

                # 1. Primera apertura: crea ventana nueva
                r1 = b.open_twin_3d_window("6130-VISOR-TEST01")
                self.assertTrue(r1["ok"])
                self.assertFalse(r1["reused"])
                self.assertEqual(len(created), 1)
                first_win = created[0]

                # 2. Si sigue abierta y viva: reutiliza sin crear duplicado
                r2 = b.open_twin_3d_window("6130-VISOR-TEST01")
                self.assertTrue(r2["ok"])
                self.assertTrue(r2["reused"])
                self.assertEqual(len(created), 1)
                self.assertEqual(len(first_win.loaded_urls), 1)

                # 3. Usuario cierra la ventana (FormClosed -> sale de webview.windows + dispara closed)
                webview.windows.remove(first_win)
                first_win.native.IsDisposed = True
                first_win.events.closed.fire()
                self.assertIsNone(b._twin_window)

                # 4. Re-apertura tras cerrar: crea una nueva ventana limpia
                r3 = b.open_twin_3d_window("6130-VISOR-TEST01")
                self.assertTrue(r3["ok"])
                self.assertFalse(r3["reused"])
                self.assertEqual(len(created), 2)
                self.assertIs(b._twin_window, created[1])

                # 5. Caso borde: ventana muerta sin haber disparado events.closed aún
                second_win = created[1]
                webview.windows.remove(second_win)
                second_win.native.IsDisposed = True
                r4 = b.open_twin_3d_window("6130-VISOR-TEST01")
                self.assertTrue(r4["ok"])
                self.assertFalse(r4["reused"])
                self.assertEqual(len(created), 3)
            finally:
                webview.create_window = orig_create
                webview.windows[:] = orig_windows
                CloudGateway.subir_ticket = orig_up
                CloudGateway.obtener_share_token = orig_st
        finally:
            b._live_stop.set()

    def test_security_audit_round8_hardening(self):
        """Valida los parches de seguridad Ronda 8 (#1 UAC System32, #5 CSP/QR, #8 Loopback, #9 Reportes/Bóveda, #10 Requirements)."""
        import ctypes
        import sys
        import tempfile
        from pathlib import Path
        from unittest import mock

        from core.cloud_gateway import _ReusableLoopbackHTTPServer
        from core.mantenimiento import (
            _resolver_ejecutable_system32,
            activar_virtualizacion_windows,
            reiniciar_a_bios_uefi,
        )
        import core.security as sec_mod
        from ui.webview_bridge import IndiServBridge

        root = Path(__file__).resolve().parent.parent

        # #1: UAC solo acepta binarios absolutos dentro de System32 y usa -EncodedCommand
        self.assertIsNone(_resolver_ejecutable_system32("..\\cmd.exe"))
        self.assertIsNone(_resolver_ejecutable_system32("archivo_inexistente_12345.exe"))
        if sys.platform == "win32":
            sh_path = _resolver_ejecutable_system32("shutdown.exe")
            ps_path = _resolver_ejecutable_system32("powershell.exe")
            self.assertIsNotNone(sh_path)
            self.assertIsNotNone(ps_path)
            self.assertIn("system32", sh_path.lower())
            self.assertIn("system32", ps_path.lower())

            with mock.patch.object(ctypes.windll.shell32, "ShellExecuteW", return_value=42) as m_sh:
                res_bios = reiniciar_a_bios_uefi()
                self.assertTrue(res_bios["ok"])
                called_exe = m_sh.call_args[0][2]
                self.assertEqual(called_exe, sh_path)

                res_virt = activar_virtualizacion_windows()
                self.assertTrue(res_virt["ok"])
                called_ps = m_sh.call_args[0][2]
                called_params = m_sh.call_args[0][3]
                self.assertEqual(called_ps, ps_path)
                self.assertIn("-EncodedCommand ", called_params)

        # #5: CSP sin 'unsafe-inline' en script-src ni wildcard *.vercel.app, y cero dangerouslySetInnerHTML
        for html_path in (root / "web_ui" / "index.html", root / "web_ui" / "dist" / "index.html"):
            txt = html_path.read_text(encoding="utf-8")
            self.assertNotIn("script-src 'self' 'unsafe-inline'", txt)
            self.assertNotIn("*.vercel.app", txt)
            self.assertIn("object-src 'none'", txt)
        views_src = (root / "web_ui" / "src" / "views" / "VisualAndAccountViews.jsx").read_text(encoding="utf-8")
        self.assertNotIn("dangerouslySetInnerHTML", views_src)

        # #8: Servidor OAuth loopback en Windows desactiva SO_REUSEADDR (evita secuestro de puerto)
        if sys.platform == "win32":
            self.assertFalse(_ReusableLoopbackHTTPServer.allow_reuse_address)
        else:
            self.assertTrue(_ReusableLoopbackHTTPServer.allow_reuse_address)

        # #9: Bóveda POSIX v2 roundtrip (en dir temporal) + save_verdict_report en Path.home()/Reportes_IndiServ
        with tempfile.TemporaryDirectory() as tmp_home:
            with mock.patch.object(sec_mod, "_POSIX_VAULT_SECRET_PATH", str(Path(tmp_home) / ".vault_key_test")):
                box = sec_mod._posix_aesgcm_encrypt(b'{"token":"tok_test","device_hash":"dev_test"}')
                self.assertIsNotNone(box)
                self.assertIn("aesgcm_v2", box)
                dec = sec_mod._posix_aesgcm_decrypt(box["aesgcm_v2"], version=2)
                self.assertEqual(dec, b'{"token":"tok_test","device_hash":"dev_test"}')

            b = IndiServBridge()
            try:
                with mock.patch("ui.webview_bridge.Path.home", return_value=Path(tmp_home)):
                    b._hw = {"nombre_cpu": "Test CPU", "ram_total_mb": 16384, "ram_disponible_mb": 8192}
                    b._hw_deep_ready = True
                    b._dni = None
                    rep = b.save_verdict_report({"codigo": 101, "categoria": "Test", "solucion": "OK"}, guardar_local=True)
                    self.assertTrue(rep["ok"])
                    self.assertEqual(len(rep["files"]), 2)
                    for fp in rep["files"]:
                        self.assertTrue(Path(fp).is_file())
                        self.assertIn(str(Path(tmp_home) / "Reportes_IndiServ"), fp)
                    twin = b.get_twin_3d_url("TEST-QR-001")
                    self.assertTrue(twin.get("qr_data_uri", "").startswith("data:image/svg+xml;base64,"))
                    self.assertIn('xmlns="http://www.w3.org/2000/svg"', twin.get("qr_svg", ""))
                    self.assertTrue(twin.get("qr_png_data_uri", "").startswith("data:image/png;base64,"))
            finally:
                b._live_stop.set()

        # #10: requirements.txt sin rangos abiertos (>=, <=, ~=)
        req_lines = [
            ln.strip()
            for ln in (root / "requirements.txt").read_text(encoding="utf-8").splitlines()
            if ln.strip() and not ln.strip().startswith("#")
        ]
        for ln in req_lines:
            pkg_part = ln.split(";", 1)[0].strip()
            self.assertIn("==", pkg_part, f"Dependencia sin versión exacta fijada: {ln}")
            self.assertNotIn(">=", pkg_part)
            self.assertNotIn("<=", pkg_part)
            self.assertNotIn("~=", pkg_part)

    def test_updater_versioning_allowlist_sha256_and_offline_fail_open(self):
        import hashlib
        import tempfile
        from pathlib import Path
        from unittest import mock
        import core.updater as upd

        self.assertEqual(upd.parse_version_tuple("v2.3.1"), (2, 3, 1))
        self.assertTrue(upd.is_newer_version("2.3.0", "2.2.0"))
        self.assertFalse(upd.is_newer_version("2.2.0", "2.2.0"))
        self.assertFalse(upd.is_newer_version("2.1.9", "2.2.0"))

        self.assertTrue(upd.is_allowed_update_url("https://github.com/By2002/IndiServ_Python/releases/latest/download/release-manifest.json"))
        self.assertTrue(upd.is_allowed_update_url("https://objects.githubusercontent.com/github-production-release-asset/foo.exe"))
        self.assertFalse(upd.is_allowed_update_url("http://github.com/By2002/IndiServ_Python/releases/latest/download/foo.exe"))
        self.assertFalse(upd.is_allowed_update_url("https://evil.example.com/foo.exe"))
        self.assertFalse(upd.is_allowed_update_url("https://user@github.com/By2002/foo.exe"))

        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "bin.dat"
            payload = b"IndiServ-Updater-Test-Payload"
            f.write_bytes(payload)
            digest = hashlib.sha256(payload).hexdigest()
            self.assertTrue(upd.verify_sha256(f, digest))
            self.assertFalse(upd.verify_sha256(f, "0" * 64))

        # Fail-open sin conexión: nunca bloquea offline
        class _FailOpener:
            def open(self, *_a, **_kw):
                raise OSError("Sin red")

        with mock.patch.object(upd, "_build_opener", return_value=_FailOpener()):
            off = upd.check_for_update(current_version="2.2.0")
            self.assertFalse(off["ok"])
            self.assertTrue(off["offline"])
            self.assertFalse(off["update_available"])
            self.assertFalse(off["mandatory"])

        # Manifiesto remoto con versión superior activa actualización obligatoria en .exe (frozen)
        import io
        import json as _json

        fake_manifest = {
            "version": "2.4.0",
            "mandatory": True,
            "notes": "Mejoras críticas",
            "assets": {
                upd._platform_asset_key(): {
                    "filename": "IndiServ_Analytica.exe",
                    "url": "https://github.com/By2002/IndiServ_Python/releases/latest/download/IndiServ_Analytica.exe",
                    "sha256": "a" * 64,
                    "size_bytes": 123456,
                }
            },
        }

        class _FakeResp(io.BytesIO):
            def __enter__(self):
                return self
            def __exit__(self, *_a):
                return False

        class _OkOpener:
            def open(self, *_a, **_kw):
                return _FakeResp(_json.dumps(fake_manifest).encode("utf-8"))

        with (
            mock.patch.object(upd, "_build_opener", return_value=_OkOpener()),
            mock.patch.object(upd.sys, "frozen", True, create=True),
        ):
            on = upd.check_for_update(current_version="2.2.0")
            self.assertTrue(on["ok"])
            self.assertFalse(on["offline"])
            self.assertTrue(on["update_available"])
            self.assertTrue(on["mandatory"])
            self.assertEqual(on["latest_version"], "2.4.0")

    def test_micro_stress_ram_mode_integrity_and_thermal_fields(self):
        from core.diagnostico import MicroStressTest

        muestras = []
        done = {}
        st = MicroStressTest(
            callback_progreso=lambda _m: None,
            callback_resultado=lambda r: done.update(r),
            callback_muestra=lambda m: muestras.append(m),
            duracion_seg=1.5,
            tipo_carga="ram",
        )
        self.assertTrue(st.iniciar())
        self.assertTrue(st.esperar(timeout=8.0))
        self.assertEqual(done.get("tipo_carga"), "ram")
        self.assertEqual(done.get("ram_errors"), 0)
        self.assertGreater(done.get("ram_tested_mb", 0), 0)
        self.assertGreater(done.get("ram_mb_s", 0), 0)
        self.assertIn("throttling_termico", done)
        self.assertGreaterEqual(len(muestras), 1)
        self.assertEqual(muestras[0].get("tipo_carga"), "ram")

    def test_baseline_mark_before_and_comparison_deltas(self):
        import tempfile
        from pathlib import Path
        from unittest import mock
        import core.sistema_experto as se

        with tempfile.TemporaryDirectory() as td:
            p_hist = Path(td) / "baseline_history.json"
            p_before = Path(td) / "service_before.json"
            with (
                mock.patch.object(se, "_ruta_historial_linea_base", return_value=p_hist),
                mock.patch.object(se, "_ruta_punto_antes_servicio", return_value=p_before),
            ):
                hw_before = {
                    "particiones": [{"letra": "C:", "libre_gb": 40.0}],
                    "arranque_resumen": {"habilitadas": 12},
                    "eventos_criticos": {"total_criticos": 5},
                    "bateria_energia": {"salud_bateria_pct": 84.0},
                }
                hw_after = {
                    "particiones": [{"letra": "C:", "libre_gb": 65.5}],
                    "arranque_resumen": {"habilitadas": 6},
                    "eventos_criticos": {"total_criticos": 1},
                    "bateria_energia": {"salud_bateria_pct": 84.0},
                }
                b = IndiServBridge()
                try:
                    b._hw = hw_before
                    r1 = b.baseline_mark_before("Antes limpieza")
                    self.assertTrue(r1["ok"])
                    b._hw = hw_after
                    comp = b.baseline_get_comparison()
                    self.assertTrue(comp["ok"])
                    self.assertTrue(comp["tiene_antes_manual"])
                    self.assertEqual(comp["deltas"]["c_libre_gb"], 25.5)
                    self.assertEqual(comp["deltas"]["startup_habilitadas"], -6)
                    self.assertEqual(comp["deltas"]["errores_14d"], -4)
                finally:
                    b._live_stop.set()

        # Verificar que alertas/penalizaciones de batería solo aplican en laptops verificadas
        from core.diagnostico import EvaluadorTelemetria, generar_recomendaciones_upgrade
        from core.hardware import calcular_health_score

        base_bat = {"tiene_bateria": True, "bateria_degradada": True, "salud_bateria_pct": 45.0, "ciclos": 620}
        hw_desk = {"tipo_equipo": "desktop", "bateria_energia": base_bat}
        hw_lap = {"tipo_equipo": "laptop", "bateria_energia": base_bat}
        self.assertFalse(any("Batería degradada" in e.get("texto", "") for e in EvaluadorTelemetria.evaluar(hw_desk)))
        self.assertTrue(any("Batería degradada" in e.get("texto", "") for e in EvaluadorTelemetria.evaluar(hw_lap)))
        self.assertFalse(any("Batería" in r.get("componente", "") for r in generar_recomendaciones_upgrade(hw_desk)))
        self.assertTrue(any("Batería" in r.get("componente", "") for r in generar_recomendaciones_upgrade(hw_lap)))
        self.assertGreater(calcular_health_score(hw_desk), calcular_health_score(hw_lap))

    def test_i18n_25_locales_parity_and_language_persistence(self):
        import json
        import re
        import tempfile
        from pathlib import Path
        from unittest import mock
        from core.updater import APP_VERSION

        self.assertEqual(APP_VERSION, "2.3.0")
        locales_dir = Path(__file__).resolve().parent.parent / "web_ui" / "src" / "i18n" / "locales"
        files = sorted(locales_dir.glob("*.json"))
        self.assertEqual(len(files), 25, f"Se esperaban 25 diccionarios, hay {len(files)}")

        es_dict = json.loads((locales_dir / "es.json").read_text(encoding="utf-8"))
        es_keys = set(es_dict.keys())
        ph_re = re.compile(r"\{([a-zA-Z0-9_]+)\}")
        for f in files:
            d = json.loads(f.read_text(encoding="utf-8"))
            self.assertEqual(set(d.keys()), es_keys, f"Claves desalineadas en {f.name}")
            for k, v in d.items():
                self.assertTrue(isinstance(v, str) and v.strip(), f"Valor vacío en {f.name}:{k}")
                self.assertEqual(sorted(ph_re.findall(v)), sorted(ph_re.findall(es_dict[k])), f"Placeholders distintos en {f.name}:{k}")

        with tempfile.TemporaryDirectory() as td:
            p_prefs = Path(td) / "ui_prefs.json"
            with mock.patch.object(IndiServBridge, "_ruta_ui_prefs", staticmethod(lambda: p_prefs)):
                b = IndiServBridge()
                try:
                    bad = b.set_language("xx-invalid")
                    self.assertFalse(bad["ok"])
                    ok_ja = b.set_language("ja")
                    self.assertTrue(ok_ja["ok"])
                    self.assertEqual(ok_ja["language"], "ja")
                    ok_ar = b.set_language("ar")
                    self.assertTrue(ok_ar["ok"])
                    bad_mode = b.set_color_mode("solarized")
                    self.assertFalse(bad_mode["ok"])
                    ok_light = b.set_color_mode("light")
                    self.assertTrue(ok_light["ok"])
                    self.assertEqual(ok_light["color_mode"], "light")
                    boot = b.get_app_boot()
                    self.assertEqual(boot["language"], "ar")
                    self.assertEqual(boot["color_mode"], "light")
                    self.assertEqual(boot["app_version"], "2.3.0")
                    ok_dark = b.set_color_mode("dark")
                    self.assertTrue(ok_dark["ok"])
                    self.assertEqual(b.get_app_boot()["color_mode"], "dark")
                finally:
                    b._live_stop.set()

    def test_partition_wizard_validation_and_uac_safety(self):
        import ctypes
        import sys
        from unittest import mock
        from core.mantenimiento import (
            _construir_script_formateo,
            _construir_script_particion,
            _validar_parametros_formateo,
            _validar_parametros_particion,
            abrir_administrador_discos_windows,
            crear_particion_windows,
            formatear_volumen_windows,
            obtener_esquema_discos_particiones,
        )

        # Validaciones estrictas anti-inyección y límites
        self.assertFalse(_validar_parametros_particion("delete", "C", None, 20)["ok"])
        self.assertFalse(_validar_parametros_particion("shrink", "C; rm -rf", None, 20)["ok"])
        self.assertFalse(_validar_parametros_particion("shrink", "C", None, 0.5)["ok"])
        self.assertFalse(_validar_parametros_particion("shrink", "C", None, 20, new_letter="C")["ok"])
        self.assertFalse(_validar_parametros_particion("shrink", "C", None, 20, new_letter="D", used_letters={"C", "D"})["ok"])
        self.assertFalse(_validar_parametros_particion("shrink", "C", None, 20, label="Datos'; calc.exe") ["ok"])
        self.assertFalse(_validar_parametros_particion("shrink", "C", None, 20, fs="FAT32")["ok"])
        self.assertFalse(_validar_parametros_particion("unallocated", "", -1, 10)["ok"])

        v_ok = _validar_parametros_particion(
            "shrink", "c:", None, 25.5, new_letter="E", label="Datos_PRO 1", fs="exfat", used_letters={"C"}, format_mode="full"
        )
        self.assertTrue(v_ok["ok"])
        self.assertEqual(v_ok["drive_letter"], "C")
        self.assertEqual(v_ok["new_letter"], "E")
        self.assertEqual(v_ok["fs"], "exFAT")
        self.assertEqual(v_ok["format_mode"], "full")
        scr = _construir_script_particion(v_ok)
        self.assertIn("Resize-Partition -DriveLetter 'C'", scr)
        self.assertIn("-DriveLetter 'E'", scr)
        self.assertIn("-FileSystem 'exFAT'", scr)
        self.assertIn(" -Full", scr)
        self.assertFalse(_validar_parametros_particion("shrink", "C", None, 20, format_mode="wipe")["ok"])

        # Validaciones estrictas de formateo con triple candado (Opción B)
        self.assertFalse(_validar_parametros_formateo("C", "Win", "NTFS", "full", "FORMATEAR C:")["ok"])
        self.assertFalse(_validar_parametros_formateo("A", "Floppy", "NTFS", "quick", "FORMATEAR A:")["ok"])
        self.assertFalse(_validar_parametros_formateo("E", "USB", "NTFS", "full", "WRONG")["ok"])
        self.assertFalse(_validar_parametros_formateo("E", "USB'; calc", "NTFS", "quick", "FORMATEAR E:")["ok"])
        self.assertFalse(_validar_parametros_formateo("E", "USB", "EXT4", "quick", "FORMATEAR E:")["ok"])
        f_ok = _validar_parametros_formateo("e:", "Mi USB", "fat32", "full", "formatear e:")
        self.assertTrue(f_ok["ok"])
        self.assertEqual(f_ok["drive_letter"], "E")
        self.assertEqual(f_ok["fs"], "FAT32")
        f_scr = _construir_script_formateo(f_ok)
        self.assertIn("Format-Volume -DriveLetter 'E'", f_scr)
        self.assertIn(" -Full", f_scr)
        self.assertIn("FAT32", f_scr)

        if sys.platform == "win32":
            layout = obtener_esquema_discos_particiones()
            self.assertTrue(layout["ok"])
            self.assertTrue(layout["supported"])
            self.assertGreaterEqual(len(layout["disks"]), 1)

            fake_layout = {
                "ok": True,
                "supported": True,
                "disks": [{
                    "number": 0,
                    "name": "Test NVMe",
                    "size_gb": 500.0,
                    "unallocated_gb": 30.0,
                    "style": "GPT",
                    "partitions": [{
                        "partition_number": 3,
                        "drive_letter": "C",
                        "size_gb": 470.0,
                        "free_gb": 120.0,
                        "used_gb": 350.0,
                        "fs": "NTFS",
                        "type": "Basic",
                        "can_shrink": True,
                        "max_shrink_gb": 100.0,
                    }],
                }],
                "used_letters": ["C"],
                "free_letters": ["D", "E", "F"],
                "formattable_volumes": [
                    {
                        "drive_letter": "E",
                        "label": "USB",
                        "fs": "exFAT",
                        "drive_type": "Removable",
                        "size_gb": 16.0,
                        "free_gb": 10.0,
                        "is_ssd": False,
                        "can_format": True,
                    },
                    {
                        "drive_letter": "F",
                        "label": "Backup",
                        "fs": "NTFS",
                        "drive_type": "Fixed",
                        "size_gb": 64.0,
                        "free_gb": 50.0,
                        "is_ssd": True,
                        "can_format": True,
                    },
                ],
            }
            with mock.patch("core.mantenimiento.obtener_esquema_discos_particiones", return_value=fake_layout), \
                 mock.patch.object(ctypes.windll.shell32, "ShellExecuteW", return_value=42) as m_sh:
                r_bad = crear_particion_windows("shrink", "C", None, 150.0, "D", "Datos", "NTFS")
                self.assertFalse(r_bad["ok"])
                m_sh.assert_not_called()

                r_ok = crear_particion_windows("shrink", "C", None, 20.0, "D", "Datos", "NTFS", format_mode="full")
                self.assertTrue(r_ok["ok"])
                self.assertIn("system32", m_sh.call_args[0][2].lower())
                self.assertIn("-EncodedCommand ", m_sh.call_args[0][3])

                r_ua = crear_particion_windows("unallocated", "", 0, 20.0, "E", "Backup", "exFAT")
                self.assertTrue(r_ua["ok"])
                self.assertIn("-EncodedCommand ", m_sh.call_args[0][3])

                # Opción B: C: y FAT32 > 32GB bloqueados, USB E: permitido con frase exacta
                self.assertFalse(formatear_volumen_windows("C", "Win", "NTFS", "full", "FORMATEAR C:")["ok"])
                self.assertFalse(formatear_volumen_windows("F", "Big", "FAT32", "quick", "FORMATEAR F:")["ok"])
                r_fmt = formatear_volumen_windows("E", "MiUSB", "FAT32", "full", "FORMATEAR E:")
                self.assertTrue(r_fmt["ok"])
                self.assertIn("-EncodedCommand ", m_sh.call_args[0][3])

                r_msc = abrir_administrador_discos_windows()
                self.assertTrue(r_msc["ok"])
                self.assertIn("mmc.exe", m_sh.call_args[0][2].lower())
                self.assertIn("diskmgmt.msc", m_sh.call_args[0][3].lower())

            # Contrato IPC del bridge
            b = IndiServBridge()
            try:
                self.assertFalse(b.disk_create_partition("invalid")["ok"])
                self.assertFalse(b.disk_format_volume("invalid")["ok"])
            finally:
                b._live_stop.set()


if __name__ == "__main__":
    unittest.main()
