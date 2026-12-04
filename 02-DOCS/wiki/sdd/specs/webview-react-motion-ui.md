# SDD Spec — Opción A: Núcleo Python Cython + UI Nativa WebView2 (React 19 + Tailwind v4 + Motion)

- **Fecha:** 2026-12-03
- **Rama:** `feat/webview-react-motion-ui`
- **Respaldos verificados:**
  - Original pre-rediseño: rama `backup/pre-redesign-ui`, tag `backup-pre-redesign-ui` (`509b69b`), ZIP `backups/IndiServ_UI_Backup_pre_redesign_20261203_141019.zip`.
  - Rediseño CustomTkinter + Skeletons: rama `backup/ctk-pre-webview`, tag `backup-ctk-pre-webview` (`7932985`), ZIP `backups/IndiServ_CTk_Backup_pre_webview_20261203_193050.zip`, ejecutable `backups/IndiServ_Analytica_CTk_Backup_20261203_193050.exe`.

## 1. Arquitectura
- **Motor propietario (Python → Cython `.pyd`):** Todos los módulos en `core/` y `ui/` (incluyendo `ui/webview_bridge.py` y `ui/webview_app.py`) siguen compilándose a código máquina nativo sin bytecode `.pyc`.
- **Contenedor de escritorio nativo:** `pywebview 6.2.1` usando Microsoft Edge WebView2 (`edgechromium`) en Windows, WKWebView en macOS y WebKitGTK en Linux, con ventana `frameless=True` + controles integrados tipo Discord/Antigravity y servidor estático local en `127.0.0.1` sirviendo el bundle compilado `web_ui/dist/`.
- **Interfaz acelerada por GPU:** React 19 + Tailwind CSS v4 (`@tailwindcss/vite`) + `motion` (`motion/react`) + `lucide-react`.
- **Escaneo progresivo en 2 fases:** Fase rápida (`psutil`/OS `< 500 ms`) abre el Dashboard al instante; fase profunda (`LectorHardware.escanear_entorno()`) actualiza en segundo plano sin bloquear clics.

## 2. Reglas de Seguridad y Negocio
1. **Allowlist IPC estricta:** La UI solo invoca métodos públicos explícitos de `IndiServBridge` (`js_api`), sin `eval` arbitrario ni comandos shell desde JS.
2. **Validación de pagos y URLs externas:** Cualquier apertura de pago (`crear_checkout_compra`) verifica en Python la lista blanca HTTPS de Mercado Pago y abre el navegador del sistema.
3. **Estilos por SO monetizados:** El binario arranca estrictamente en el estilo nativo del SO (`detectar_so_nativo()`). Los otros dos estilos requieren titularidad confirmada en `owned_items` (`os_theme_windows`, `os_theme_macos`, `os_theme_linux` a `S/ 10.00`).
4. **Paridad funcional 100 %:** Login/OTP/OAuth, 7 pestañas de Telemetría, Árbol de Diagnóstico, Multisíntoma, Buscador IA, Micro-Stress CPU, Mapa 2D SVG, Gemelo Digital 3D, Mis Tickets Privados (PDF/QR/Comparador), Mi Cuenta/Tienda/Estilos SO/Equipos/ARCO, `Ctrl+K` instantáneo y fallback `--legacy-ctk`.
