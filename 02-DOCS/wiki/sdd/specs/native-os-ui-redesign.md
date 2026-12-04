# Spec — Rediseño Nativo Multiplataforma (Windows 11, macOS y Linux)

- **Slug:** `native-os-ui-redesign`
- **Fecha:** 2026-12-03
- **Estado:** `approved in autopilot (item-by-item review deferred by user)`
- **Rama de trabajo:** `feat/native-os-redesign`
- **Respaldo previo:** rama `backup/pre-redesign-ui`, tag `backup-pre-redesign-ui` (`509b69b`) y `backups/IndiServ_UI_Backup_pre_redesign_20261203_141019.zip`

## Problem & why
La interfaz actual de IndiServ Analytica usa una estética única (`#090c12`) con tarjetas genéricas, emojis en la estructura de navegación y un dock inferior doble de 9 botones que satura la pantalla y hace que la aplicación se perciba como un panel genérico en lugar de una herramienta de ingeniería informática nativa en Windows 11, macOS y Linux.

## Cost of not building it
La aplicación mantiene fricción visual y sobrecarga cognitiva en su pantalla principal, carece de atajos rápidos de teclado y conserva un aspecto no nativo que resta credibilidad técnica frente a herramientas de referencia (Sysinternals, Xcode Instruments, GNOME Mission Center).

## The cheapest alternative
Aplicar únicamente un cambio mínimo de colores y quitar emojis en la paleta actual sin reestructurar la navegación ni adaptar la ergonomía por sistema operativo. Esto no resuelve el dock inferior saturado, la falta de rail lateral ni la ausencia de búsqueda rápida `Ctrl+K`/`Cmd+K`.

## Goals
1. Entregar una identidad visual diferenciada y coherente para **Windows 11** (*Fluent Hardware Workbench*), **macOS** (*Instruments & Studio Precision*) y **Linux** (*GTK4 Libadwaita + Neoterminal*).
2. Reemplazar el dock inferior doble de 9 botones por un **rail lateral de navegación** organizado por grupos funcionales + barra superior unificada + **paleta de comandos `Ctrl+K` / `Cmd+K`**.
3. Eliminar todos los emojis estructurales de la interfaz de navegación y botones, sustituyéndolos por iconos vectoriales consistentes en alta densidad y métricas en tipografía monoespaciada tabular.
4. Permitir **detección automática del SO** y además un **selector en vivo** (`Automático`, `Windows 11`, `macOS`, `Linux`) accesible desde `Ctrl+K`, la barra superior y Mi Cuenta para previsualizar y probar los 3 diseños desde cualquier máquina.
5. Preservar el **100 % de las funcionalidades existentes** en los 7 apartados reales (Auth/OAuth/OTP, Telemetría y 7 pestañas, Diagnóstico Árbol/Multisíntoma/IA/Stress, Mapa 2D, Gemelo 3D, Mis Tickets PDF/JSON/QR, Mi Cuenta/Perfil Vivo/Tienda PRO/ARCO) y la compatibilidad total con la compilación nativa de `build_executable.py`.

## Non-goals / out of scope
- No se migra el framework de interfaz a PySide6, Qt, Tauri ni Electron (decisión confirmada por el usuario: Dirección 1).
- No se alteran reglas de negocio del motor experto (`core/diagnostico.py`, `core/sistema_experto.py`, `core/hardware.py`, `core/cloud_gateway.py`, `core/security.py`).
- No se hace merge ni push automático hacia `main` sin confirmación explícita final.

## Users & context
Usuarios técnicos, estudiantes y soporte técnico que diagnostican equipos Windows, macOS o Linux y necesitan lectura rápida de métricas, navegación directa por teclado y cero pérdida de herramientas.

## Behaviour
- **Detección y cambio de perfil SO:** Al iniciar, la app detecta `sys.platform` (o carga la preferencia guardada por el usuario / `INDISERV_OS_THEME`). Al cambiar el perfil de SO en vivo desde la barra superior, `Ctrl+K` o Mi Cuenta, la paleta, tipografía, radios, decoración de ventana (DWM en Windows 11), iconos y disposición del rail/barra se actualizan sin perder la sesión ni los datos de hardware escaneados.
- **Navegación por rail lateral y atajos:** Todas las pestañas de telemetría (1–7), los 4 motores de diagnóstico, Mapa 2D, Gemelo 3D, Tickets, Mi Cuenta, Sugerencias y Privacidad son accesibles desde el rail lateral. `Ctrl+K` (o `Cmd+K` en macOS) abre instantáneamente la paleta de comandos filtrable por teclado (`↑`/`↓`/`Enter`/`Esc`). En Linux y modos compatibles, `Ctrl+1`..`Ctrl+7` (o keycaps `[1]`..`[7]`) saltan directo a cada vista de telemetría.
- **Osciloscopio en vivo:** La pestaña principal y las vistas de carga muestran una gráfica en vivo de CPU/RAM con rejilla técnica y lectura tabular, deteniendo sus temporizadores limpiamente al destruir o cambiar de pantalla.
- **Pantallas de autenticación y modales:** Login, Registro, Recuperación, OTP, Splash y todos los modales heredan la paleta activa del SO, iconos vectoriales sin emojis y barra de título oscura nativa en Windows 11.
- **Estados borde y error:** Si las APIs DWM de Windows 11 no están disponibles (Windows 10, macOS, Linux o entorno headless), el adaptador degrada silenciosamente sin lanzar excepciones. Los ítems cosméticos de la Tienda PRO mantienen intactos sus datos y vistas previas.

## Acceptance criteria
- **AC-1 (Respaldo):** Given el repositorio previo al rediseño, When se verifica Git y `backups/`, Then existen la rama `backup/pre-redesign-ui`, el tag `backup-pre-redesign-ui` y un `.zip` local con `core/`, `ui/`, `main.py`, `assets/` y `build_executable.py`.
- **AC-2 (3 perfiles SO):** Given la aplicación en ejecución o en prueba unitaria, When se activa cada perfil (`windows`, `macos`, `linux`), Then la paleta `P`, tokens de geometría (`THEME_SPEC`), fuentes y variantes cambian a los valores exactos de cada plataforma y la detección automática mapea `win32→windows`, `darwin→macos`, `linux→linux`.
- **AC-3 (Iconografía sin emojis estructurales):** Given el motor de iconos vectoriales y la barra/rail/vistas principales, When se inspeccionan los botones de navegación y acciones del dashboard, Then usan iconos vectoriales HiDPI sin emojis estructurales.
- **AC-4 (Navegación completa y `Ctrl+K`):** Given el dashboard abierto con datos de hardware, When el usuario navega por el rail lateral o abre la paleta `Ctrl+K`, Then puede abrir las 7 pestañas de telemetría, los 4 flujos de diagnóstico, Mapa 2D, Gemelo 3D, Tickets, Mi Cuenta, Sugerencias, Privacidad, Guardar Ticket, Re-escanear y cambiar el estilo SO en vivo sin excepciones.
- **AC-5 (Compatibilidad y cero regresiones):** Given los módulos nuevos y modificados, When se ejecuta `py_compile`, la suite `unittest` y pruebas de renderizado headless/Tk en los 3 perfiles SO (`windows`, `macos`, `linux`), Then el 100 % de pruebas pasan y `build_executable.py` declara todos los módulos nuevos en `HIDDEN_IMPORTS`.

## Points to clarify
- **suposición tomada** — El selector de tema SO persiste la elección en un archivo JSON local de preferencias de usuario fuera del repositorio para recordar la elección entre reinicios. *Base:* No requiere cambios en base de datos Supabase. *Riesgo:* Bajo; si no se puede escribir, opera en memoria.
- **decisión diferida** — Compilación final del binario `.exe` vía `build_executable.py` (se verifican `HIDDEN_IMPORTS` y sintaxis Cython-safe; el build `.exe` completo queda listo para ejecutarse cuando el usuario lo pida).
- **suposición tomada** — Los emojis que pertenecen a nombres/datos cosméticos del catálogo de la Tienda PRO en `modales.py` se conservan como datos de producto, eliminando emojis solo de la iconografía estructural de botones, menús y encabezados.

## Decisiones registradas frente a objeción inicial
El usuario eligió expresamente **Dirección 1 (CustomTkinter + Pillow HiDPI + DWM Win11)**, **selector en vivo de los 3 SO**, **doble respaldo** y **autopilot controlado**, mitigando el riesgo de reescritura en PySide6 y habilitando validación visual de los 3 estilos desde Windows.
