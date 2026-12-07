# SDD Spec — Auto-Actualizador Obligatorio + Pilar 1 (Diagnóstico Profundo) + Pilar 3 (Experiencia Cliente ↔ Técnico)

- **Fecha:** 2026-12-07
- **Repositorios:** `IndiServ_Python` (`main`) e `IndiServ_Web3D` (`main`)
- **Regla operativa:** Todo cambio implementado se valida con tests/lint/build, se sube a GitHub (`main`) y se recompila el ejecutable local `IndiServ_Python/dist/IndiServ_Analytica.exe`.

---

## Bloque 1 — Auto-Actualizador Obligatorio Multiplataforma (Escritorio + Android + Web + CI)

### 1.1 Manifiestos de versión en CI
- **`IndiServ_Python/.github/workflows/build_multiplataforma.yml`:**
  - Generar `release-manifest.json` en el job `release` con: `version` (tag o `2.1.<run_number>`), `build_number` (`github.run_number`), `commit`, `published_at`, `mandatory: true`, `notes`, y mapa `assets` (`windows`, `linux`, `macos`) con `filename`, `sha256`, `size` y `url`.
  - Inyectar `BUILD_VERSION` / `BUILD_NUMBER` en compilación (`core/build_meta.py` generado o constantes de versión) y adjuntar `release-manifest.json` al GitHub Release `latest`.
- **`IndiServ_Web3D/.github/workflows/build_android_apk.yml` + `android/app/build.gradle`:**
  - Leer `ANDROID_VERSION_CODE` (default `github.run_number`, >= 2) y `ANDROID_VERSION_NAME` en `build.gradle` para que cada APK publicado tenga `versionCode` creciente.
  - Generar `release-manifest.json` con `version_code`, `version_name`, `mandatory: true`, `apk_url`, `sha256`, `size`, `notes` y adjuntarlo al Release `android-latest`.
- **`IndiServ_Web3D` (Web Vercel):**
  - Emitir `public/version.json` en `vite build` con el hash/timestamp de compilación para avisar si la pestaña web abierta quedó desactualizada.

### 1.2 Escritorio (`core/updater.py` + `ui/webview_bridge.py` + `web_ui/src/App.jsx`)
- Nuevo módulo `core/updater.py` (incluido en `build_executable.py` `HIDDEN_IMPORTS` para Cython):
  - `check_for_update()`: descarga `release-manifest.json` por HTTPS (`certifi`, timeout 6 s, allowlist estricto de host `github.com` / `objects.githubusercontent.com` / `release-assets.githubusercontent.com`). Compara `build_number` y SHA-256 del binario actual (`sys.executable` si `getattr(sys, "frozen", False)`).
  - Si no hay internet o GitHub no responde, devuelve `{ ok: false, offline: true, update_available: false }` (fail-open offline para nunca dejar inusable la herramienta en taller sin red).
  - Si hay actualización y el binario es empaquetado (`frozen`), devuelve `mandatory: true`. En modo desarrollo (`python main.py`), devuelve `dev_mode: true` para no intentar sobrescribir `python.exe`.
  - `download_and_apply_update(manifest, on_progress)`: descarga a directorio temporal con límite máximo de tamaño (250 MB), emite progreso por `_emit("update_progress", ...)`, **verifica SHA-256 exacto** contra `manifest` (aborta si no coincide), y aplica reemplazo seguro por SO:
    - **Windows:** escribe un script `.cmd` temporal en `%TEMP%` con rutas absolutas escapadas que espera el fin del PID actual, respalda `.bak`, mueve el `.exe` verificado encima y relanza el ejecutable.
    - **Linux:** reemplaza el binario de forma atómica (`os.replace`), aplica `0o755` y relanza.
    - **macOS:** extrae el `.zip` con `/usr/bin/ditto -xk`, reemplaza el `.app` o binario y relanza con `/usr/bin/open`.
- **UI Escritorio (`web_ui/src/App.jsx`):**
  - Al iniciar (antes o sobre la pantalla principal), llama `check_app_update`.
  - Si `update_available && mandatory`: muestra un **modal bloqueante obligatorio** (sin cerrar con `Esc` ni botón "Omitir"), con versión actual vs nueva, notas, barra de progreso y botón único **"Actualizar ahora"** (más "Reintentar" si falla la red).

### 1.3 Android (`AppUpdaterPlugin.java` + `AndroidManifest.xml` + `IndiServ_Web3D/src/App.jsx`)
- Añadir permiso `android.permission.REQUEST_INSTALL_PACKAGES` en `AndroidManifest.xml` y ruta de caché de updates en `res/xml/file_paths.xml`.
- Nuevo plugin nativo `AppUpdaterPlugin.java` registrado en `MainActivity.java`:
  - `getInstalledVersion()`: devuelve `versionCode` y `versionName` reales desde `PackageManager`.
  - `downloadAndInstallApk({ url, sha256 })`: valida host HTTPS GitHub en lista blanca, descarga el `.apk` a `getCacheDir()/updates/IndiServ_Analytica.apk` emitiendo progreso, **verifica SHA-256 exacto** en Java, y lanza el instalador del sistema con `FileProvider.getUriForFile(...)` (`Intent.ACTION_VIEW`, `FLAG_GRANT_READ_URI_PERMISSION`). Si falta permiso de orígenes desconocidos (`canRequestPackageInstalls()`), abre el ajuste exacto de Android para habilitarlo.
- **UI Android (`IndiServ_Web3D/src/App.jsx`):**
  - Al arrancar en plataforma nativa, consulta `android-latest/release-manifest.json`; si `remote.version_code > local.versionCode`, muestra **modal bloqueante obligatorio** con botón **"Descargar e instalar actualización"** y barra de progreso.

---

## Bloque 2 — Pilar 1: Diagnóstico Profundo (`IndiServ_Python`)

1. **Stress Test de CPU, RAM, GPU y Combinado (`core/diagnostico.py` + `ui/webview_bridge.py` + `DiagnosticsViews.jsx`):**
   - Extender `MicroStressTest` con selector de modo (`cpu`, `ram`, `gpu`, `combo`):
     - `cpu`: workers matemáticos multiproceso existentes.
     - `ram`: asignación segura acotada (hasta 256–512 MB o 20 % de RAM libre, nunca OOM) con patrones de escritura/lectura/verificación de integridad (0 errores = RAM estable) y medición MB/s.
     - `gpu`: prueba de carga OpenGL/compute ligero o WebGL shader en WebView + lectura de carga/temperatura GPU vía `nvidia-smi` / WMI.
     - `combo`: CPU + RAM + GPU simultáneos para estrés térmico integral.
2. **Gráfica térmica en vivo (°C vs GHz):**
   - En `MicroStressTest` y `TelemetryViews`/`DiagnosticsViews`: muestrear cada 500 ms temperatura CPU/GPU/NVMe (cuando el hardware la expone, p. ej. `nvidia-smi`, `psutil.sensors_temperatures`, `MSAcpi_ThermalZoneTemperature`) junto a frecuencia GHz y carga %, trazando una gráfica SVG dual (`°C` vs `GHz`) con indicador automático de *thermal throttling* si cae frecuencia mientras sube temperatura.
3. **Ficha de desgaste real de batería (Laptops):**
   - Exponer en `TelemetryViews.jsx` una tarjeta dedicada alimentada por `hw.bateria_energia` (`design_mwh`, `full_mwh`, `ciclos`, `salud_bateria_pct`, `carga_pct`, `conectada`, `plan_energia`): barra de vida útil coloreada, mWh de diseño vs capacidad actual, ciclos registrados y veredicto claro (*Óptima / Desgaste moderado / Recomendar reemplazo*).
4. **Comparador "Antes vs Después" del servicio:**
   - Exponer el historial completo de `baseline_history.json` (`registrar_y_comparar_linea_base`) + botón "Fijar punto Antes" en `TelemetryViews.jsx` para comparar dos snapshots (*Health Score, espacio libre C:, apps de arranque, errores críticos 14d, salud de batería*) con badges de mejora verde/rojo y exportación al reporte técnico.

---

## Bloque 3 — Pilar 3: Experiencia Cliente ↔ Técnico (`IndiServ_Web3D`)

1. **Vista "Recibo de Servicio" en enlaces compartidos (`#st=`):**
   - Cuando se abre `?ticket=<id>#st=<token>` sin sesión autenticada (o mediante toggle "Vista Cliente / Vista Técnica"), renderizar `ClientServiceReceipt.jsx`:
     - Tarjeta ejecutiva clara: equipo, puntaje global de salud, estado visual, resumen del diagnóstico, solución aplicada, botón **Descargar PDF certificado** y acceso interactivo al **Gemelo Digital 3D** sin ruido técnico innecesario.
2. **Emparejamiento PC → Móvil por QR:**
   - Al abrir un enlace/QR de PC (`?ticket=...#st=...&pair=1` o desde la pestaña móvil "Importar ticket PC por QR/Enlace"), permitir traer el ticket del PC directo a la sesión móvil para abrir el **Comparador Lado a Lado** (PC vs Smartphone actual o vs otro ticket del usuario) sin copiar IDs manualmente.

---

## Criterios de Verificación
- `IndiServ_Python`: `npm run build` en `web_ui`, pruebas unitarias ampliadas (`unittest` cubriendo `updater`, SHA-256 verification, stress RAM, baseline diff y seguridad Round 8), push a `main` y compilación local `dist/IndiServ_Analytica.exe` (`0/22` módulos en `.pyc`).
- `IndiServ_Web3D`: `npm run lint` (`0` warnings), `npm run build`, verificación sintaxis Java/Gradle (`AppUpdaterPlugin.java`), push a `main`.
