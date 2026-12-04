# Plan Técnico — Rediseño Nativo Multiplataforma (`native-os-ui-redesign`)

- **Spec:** [native-os-ui-redesign.md](file:///c:/Users/Lenovo/Desktop/By2002/IndiServ_Python/02-DOCS/wiki/sdd/specs/native-os-ui-redesign.md)
- **Rama:** `feat/native-os-redesign`

## Arquitectura de módulos

### 1. `core/os_chrome.py` (Nuevo)
- Detección de plataforma (`detectar_so_nativo()`) con soporte para `INDISERV_OS_THEME` y persistencia en `~/.indiserv_ui_prefs.json` (`auto` | `windows` | `macos` | `linux`).
- Definición canónica de perfiles `OS_THEMES`:
  - **`windows` (*Fluent Hardware Workbench*):** Mica grafito `#161920`, rail `#13161C`, card `#181C23`, card_alt `#1F242E`, borde `#2C323E`, acento `#38BDF8`, ok `#10B981`, fuentes `Segoe UI Variable` / `Segoe UI` + `Cascadia Mono`, indicador lateral de `3px`, esquinas `8px`.
  - **`macos` (*Instruments & Studio Precision*):** Grafito neutro `#141518`, rail `#18191F`, card `#1C1D23`, card_alt `#23252D`, borde `#2A2C33`, acento `#64D2FF`, ok `#30D158`, fuentes `SF Pro` (fallback `Segoe UI`) + `SF Mono` / `Menlo` (fallback `Cascadia Mono`), control segmentado superior, cabecera estilo semáforo en modo preview, esquinas `10px`.
  - **`linux` (*GTK4 Libadwaita + Neoterminal*):** Carbón mate `#101215`, headerbar `#202227`, rail `#15171B`, card `#16181D`, card_alt `#1D2027`, borde `#282C34`, acento `#14B8A6`, ok `#14B8A6`, ámbar `#F59E0B`, fuentes `Inter` / `DejaVu Sans` + `JetBrains Mono`, keycaps `[1]`–`[7]` y `[Ctrl+K]`, esquinas `6px`.
- Adaptador nativo DWM Windows 11 (`aplicar_chrome_nativo_ventana(ventana, perfil)`) vía `ctypes` (`dwmapi.dll`):
  - `DWMWA_USE_IMMERSIVE_DARK_MODE (20)`
  - `DWMWA_WINDOW_CORNER_PREFERENCE (33)`
  - `DWMWA_BORDER_COLOR (34)`, `DWMWA_CAPTION_COLOR (35)`, `DWMWA_TEXT_COLOR (36)`
  - `DWMWA_SYSTEMBACKDROP_TYPE (38)` (Mica/MainWindow seguro con degradación silenciosa).

### 2. `core/ui_icons.py` (Nuevo)
- Motor de iconos vectoriales rasterizados con Pillow (`ImageDraw`, supersampling 6x -> LANCZOS 2x para HiDPI) con caché en memoria por `(nombre, color_hex, size, os_style)`.
- Cubre todo el vocabulario de IndiServ: `dashboard`, `cpu`, `gpu`, `disk`, `network`, `startup`, `maintenance`, `tree`, `multisymptom`, `ai_search`, `stress`, `map2d`, `twin3d`, `tickets`, `account`, `store`, `shield`, `feedback`, `bios`, `save`, `refresh`, `fullscreen`, `exit_fullscreen`, `logout`, `search`, `play`, `stop`, `check`, `warn`, `error`, `info`, `restore`, `lock`, `key`, `sparkles`, `palette`, `os_windows`, `os_macos`, `os_linux`, `external`, `copy`, `bolt`, `clock`.
- Cero dependencias externas, 100 % compatible con Cython y PyInstaller.

### 3. `core/ui_theme.py` (Evolución compatible hacia atrás)
- Mantiene `P` (mutado in-place), `_VARIANTES`, `_BADGES`, `THEME_SPEC` (mutado in-place) y `FUENTES` (mutado in-place) + `aplicar_perfil_so(perfil)`.
- Actualiza `F_H1..F_METRIC`, `font(rol)` y agrega `F_METRIC_MONO` para cifras tabulares que no saltan al cambiar dígitos.
- Actualiza `boton`, `tarjeta`, `entrada`, `etiqueta`, `overline`, `Badge`, `BarraMetrica`, `TarjetaMetrica`, `Sparkline`, `estilizar_toplevel` (que invoca `aplicar_chrome_nativo_ventana`), y `toast` (usando iconos vectoriales/símbolos sobrios y contraste exacto por SO).
- Añade `OsciloscopioCanvas` (osciloscopio técnico multi-serie en `tk.Canvas` con rejilla suiza, relleno suave por polígono/línea y lecturas tabulares en vivo).

### 4. `ui/workbench_shell.py` (Nuevo Mixin / Componentes del Shell)
- **`CommandPaletteModal` (`Ctrl+K` / `Cmd+K`):** Ventana modal instantánea (0 ms de retardo per `emil-design-eng`) con buscador en vivo, navegación por teclado (`Up`/`Down`/`Return`/`Escape`), categorías (`Telemetría`, `Diagnóstico`, `Herramientas`, `Cuenta`, `Estilo de Sistema Operativo`), y disparo directo de cualquier acción o cambio de tema SO.
- **Constructores del Shell por SO (`construir_shell_workbench`):**
  - Barra superior unificada (adaptada a Win11 Fluent / macOS Toolbar + Control Segmentado / Linux Adwaita HeaderBar).
  - Rail lateral izquierdo (`228px`) con secciones agrupadas, indicador activo específico por SO (`3px` barra vertical en Win11, píldora translúcida en macOS, bloque técnico + keycap `[1]..[7]` en Linux), widget compacto de Salud Global y footer de utilidad.
  - Selector rápido de tema SO en vivo (`Win11` / `macOS` / `Linux`) con persistencia y reconstrucción limpia de la vista activa.

### 5. Actualización de vistas existentes (0 pérdida funcional)
- `ui/app_core.py`: Integra `WorkbenchShellMixin`, registra atajos globales `<Control-k>`, `<Command-k>`, `<Control-1>..7`, aplica chrome DWM a la ventana raíz, moderniza Login / Registro / Recuperar / OTP / Splash y `_crear_encabezado_vista` sin emojis estructurales y con selector de estilo SO accesible incluso desde el Login.
- `ui/dashboard_tabs.py`: Reemplaza el layout antiguo (topbar + dock inferior de 9 botones + `CTkTabview` tradicional) por el nuevo Shell Workbench con rail lateral, contenedor de vistas con lazy-loading, osciloscopio en vivo en `General` y `CPU / RAM`, tipografía tabular y limpieza completa de emojis estructurales en las 7 vistas (`General`, `CPU / RAM`, `Gráficos`, `Discos`, `Red`, `Inicio & Respaldo`, `IA & Mantenimiento`).
- `ui/diagnostico_views.py` y `ui/stress_y_arbol.py`: Unifica encabezados, iconos vectoriales, tipografía tabular y paleta dinámica en Multisíntoma, Buscador IA, Stress Test, Árbol de Diagnóstico y Mapa 2D.
- `ui/modales.py`: Limpia emojis estructurales en headers/botones (manteniendo intactos los cosméticos de la Tienda PRO), añade bloque "Apariencia y Estilo de Sistema Operativo" dentro de `modal_mi_cuenta`, y garantiza chrome DWM oscuro en todos los modales.
- `build_executable.py`: Agrega `core.os_chrome`, `core.ui_icons`, `ui.workbench_shell` a `HIDDEN_IMPORTS`.

## Desglose de tareas y pruebas (TDD)
1. **T1 (Tests + Core Theme/Icons/Chrome):** Crear `tests/test_native_redesign.py` (red → green) cubriendo perfiles SO, mutación in-place de `P`/`FUENTES`/`THEME_SPEC`, generación HiDPI de todos los iconos de `core/ui_icons.py`, degradación segura DWM, y contrato de `HIDDEN_IMPORTS` en `build_executable.py`.
2. **T2 (Shell + Ctrl+K + AppCore):** Implementar `ui/workbench_shell.py` e integrar en `ui/app_core.py` (atajos, DWM raíz, cambio de tema en vivo, pantallas Auth modernas).
3. **T3 (Dashboard + 7 Vistas + Osciloscopio):** Rediseñar `ui/dashboard_tabs.py` integrando el rail lateral, header por SO, osciloscopio en vivo y limpieza total de emojis estructurales en las 7 vistas.
4. **T4 (Diagnósticos + Stress/Árbol/Mapa + Modales):** Rediseñar `ui/diagnostico_views.py`, `ui/stress_y_arbol.py` y `ui/modales.py` (incluyendo selector de estilo SO en Mi Cuenta).
5. **T5 (Verificación integral + Screenshots reales de los 3 SO):** Ejecutar `unittest`, `py_compile`, pruebas GUI reales en Tk levantando la ventana de IndiServ con los 3 perfiles (`windows`, `macos`, `linux`) y capturando capturas reales (o verificación de layout/geometría sin solapamientos ni excepciones) + revisión de seguridad rápida.
