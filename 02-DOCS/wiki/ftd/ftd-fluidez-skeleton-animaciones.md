# FTD — Fluidez Percibida, Pantallas Skeleton y Animaciones Suaves

- **Rama:** `feat/native-os-redesign`
- **Intención:** Eliminar la sensación de lentitud al hacer clic en pestañas, vistas expertas y arranque, combinando velocidad real (caché de vistas embebidas, rail diferencial, paginación en Arranque, pre-calentamiento en segundo plano) con pantallas de carga animadas (`SkeletonVista`, `AnimacionCargaFluida`, `BarraActividadTopbar`) y transiciones `animar_slide_entrada` a ~60 FPS sobre `tk.Canvas`.

## Checklist verificado
- [x] Primitivas `BarraActividadTopbar`, `SkeletonVista`, `AnimacionCargaFluida` y `animar_slide_entrada` en `core/ui_theme.py`
- [x] Rail diferencial (2 ítems en lugar de 15), caché de vistas embebidas (`_embedded_cache`) y transición skeleton-first en `ui/workbench_shell.py`
- [x] Skeleton-first + pre-calentamiento silencioso en `ui/dashboard_tabs.py`, paginación + debounce en `Inicio & Respaldo`, caché en `ui/diagnostico_views.py`, `ui/stress_y_arbol.py` y `ui/modales.py`, y Splash orbital animado en `ui/app_core.py`
- [x] `py_compile` y `unittest` (`8/8 OK` en `4.223s`, antes `11.386s`)
- [x] Medición real antes vs después + inspección visual `PrintWindow` (`live_ui_splash_fluid.png`, `live_ui_skeleton_loader.png`)
- [x] Compilación nativa `dist/IndiServ_Analytica.exe` completada (`0/19 .pyc`, `19/19` nativo Cython)

## Evidencia medida (antes vs después)
- Respuesta visual inmediata al primer clic (`SkeletonVista`): **`50.3 ms`**
- `Mi Cuenta` (clic repetido): **`1,805.3 ms` → `102.7 ms`** (`17.5×` más rápido)
- `Buscador IA` (clic repetido): **`753.9 ms` → `103.1 ms`** (`7.3×` más rápido)
- `Micro-Stress CPU` (clic repetido): **`678.6 ms` → `105.7 ms`** (`6.4×` más rápido)
- `Multisíntoma` (clic repetido): **`628.3 ms` → `114.8 ms`** (`5.5×` más rápido)
- `Mis Tickets` (clic repetido): **`402.1 ms` → `77.6 ms`** (`5.2×` más rápido)
- `Tab General` (clic repetido): **`391.8 ms` → `94.9 ms`** (`4.1×` más rápido)
- `Tab Inicio & Respaldo` (clic repetido): **`1,447.9 ms` → `267.2 ms`** (`5.4×` más rápido)
