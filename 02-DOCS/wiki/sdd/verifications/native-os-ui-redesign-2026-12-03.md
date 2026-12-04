# Verificación SDD — Rediseño Nativo Multi-SO (Iteración 2: Rail, Vistas Embebidas y Estilos S/ 10.00)

- **Fecha:** 2026-12-03
- **Rama:** `feat/native-os-redesign`
- **Respaldos verificados:** rama `backup/pre-redesign-ui`, tag `backup-pre-redesign-ui` (`509b69b`) y ZIP `backups/IndiServ_UI_Backup_pre_redesign_20261203_141019.zip`.

## Cambios verificados en esta iteración

1. **Bug de navegación en el rail lateral (`ui/workbench_shell.py`)**
   - Reemplazado el contenedor `CTkFrame` + `CTkLabel.bind("<Button-1>")` por botones nativos `ctk.CTkButton(command=...)` en `_crear_item_rail_nav` para los 15 ítems del rail (`TELEMETRÍA`, `DIAGNÓSTICO EXPERTO` y `VISUALIZACIÓN Y CUENTA`).
   - Reemplazado también el disparador `Ctrl+K` de la barra superior y las filas de `CommandPaletteModal` por `CTkButton`.
2. **Vistas embebidas al costado del rail (`ui/workbench_shell.py`, `ui/diagnostico_views.py`, `ui/stress_y_arbol.py`, `ui/modales.py`, `ui/app_core.py`, `ui/dashboard_tabs.py`)**
   - Añadido `_WorkbenchTabsProxy.mount_embedded(view_id, titulo)`, `_EmbeddedViewHost`, `_workbench_activo()` y `_montar_vista_en_workbench(...)`.
   - `pantalla_diagnostico`, `pantalla_multisintoma`, `pantalla_buscador`, `pantalla_stress_test`, `pantalla_hardware_map`, `modal_mis_tickets` y `modal_mi_cuenta` se renderizan en el escenario derecho manteniendo visible el rail izquierdo persistente.
3. **Identidad nativa única por SO + packs premium `S/ 10.00` (`core/os_chrome.py`, `core/ui_theme.py`, `ui/workbench_shell.py`, `ui/modales.py`, `IndiServ_Web3D/supabase/migrations/20261203_os_theme_packs_10pen.sql`)**
   - Eliminados todos los selectores gratuitos de SO en Topbar, Login, Mapa 2D y `Ctrl+K`.
   - Arranque estrictamente en el SO nativo (`detectar_so_nativo()`); ningún archivo JSON local puede aplicar otro estilo sin validación de `owned_items` del servidor.
   - `estilo_so_desbloqueado(perfil, owned_items)` permite gratis el SO nativo y exige `os_theme_windows`, `os_theme_macos` o `os_theme_linux` (`1000` céntimos PEN = `S/ 10.00`) para cambiar al estilo de otro SO.
   - Tab `Estilo de SO` en **Mi Cuenta** muestra `SO NATIVO · INCLUIDO` / `ACTIVO` para el SO actual y `PREMIUM · S/ 10.00` + botón `Comprar S/ 10.00` conectado a `CloudGateway.crear_checkout_compra` (Mercado Pago / Tarjeta / Yape) para los otros dos SO.
   - Al cerrar sesión (`cerrar_sesion`), la aplicación revierte inmediatamente al SO nativo.

## Evidencia de pruebas automatizadas

- `py_compile`: todos los módulos modificados compilan sin errores.
- `.venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py" -v`: **8/8 OK** en `11.386s`:
  - `test_new_modules_listed_in_build_hidden_imports` — ok
  - `test_detect_native_os_mapping` — ok
  - `test_hex_to_colorref_bgr` — ok
  - `test_paid_os_theme_entitlement_rules` — ok
  - `test_theme_persistence_roundtrip` — ok
  - `test_three_os_palettes_are_distinct_and_mutate_in_place` — ok
  - `test_all_registered_icons_render_hidpi_rgba` — ok
  - `test_render_all_os_profiles_tabs_palette_and_views` — ok (invoca `.invoke()` en botones del rail, valida las 7 pestañas de telemetría y las 7 vistas embebidas junto al rail, verifica bloqueo sin compra y desbloqueo con `owned_items`)

## Evidencia visual real (`PrintWindow`)

Todas las capturas (`PW=1`, `1536×864` y `743×617` para `Ctrl+K`) fueron inspeccionadas directamente:
- `live_ui_windows11.png`: Topbar limpia sin switcher gratuito, rail clicable, osciloscopio y KPIs nítidos.
- `live_ui_embedded_multisintoma.png`: Multisíntoma embebido a la derecha del rail persistente con indicador activo.
- `live_ui_embedded_cuenta_estilos.png`: Mi Cuenta embebido a la derecha del rail mostrando `SO NATIVO · INCLUIDO` y packs `PREMIUM · S/ 10.00` con `Comprar S/ 10.00`.
- `live_ui_macos.png` y `live_ui_linux.png`: renderizado limpio de ambos temas tras desbloqueo en `owned_items`.
- `live_ui_ctrl_k.png` y `live_ui_login.png`: sin switchers gratuitos.
