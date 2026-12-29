# Spec SDD: Soporte Multi-Idioma (i18n) Offline — Desktop, Web3D y Android APK

- **Estado:** Implementado (25 idiomas reales offline + `diagMeta` `es`/`en`/`pt` + v2.3.0)
- **Repositorios:** `IndiServ_Python` (`web_ui` + persistencia en `ui/webview_bridge.py`) y `IndiServ_Web3D` (Web + Android Capacitor)
- **Fecha:** 2026-12-29

## 1. Objetivo
Incorporar soporte real de **internacionalización (i18n)** 100 % offline, sin CDN ni llamadas a servicios externos de traducción (preservando CSP estricta y privacidad), con cambio en vivo y persistencia en ambos proyectos.

## 2. Decisiones de Arquitectura
1. **Motor i18n propio y liviano (cero dependencias nuevas):**
   - Módulo `src/i18n/index.jsx` con `I18nProvider`, hook `useI18n()`, función `t(key, params)` y fallback determinista `idioma actual → en → es`.
   - Carga diferida (*lazy dynamic `import()`*) de cada diccionario por idioma para mantener pequeño el bundle inicial.
   - Sin CDN ni Google Translate en vivo: los datos de diagnóstico nunca salen del equipo y funciona 100 % offline.
2. **Catálogo inicial de idiomas (24 idiomas reales):**
   - **América / Europa Occidental:** `es` (Español, defecto), `en` (English), `pt` (Português), `fr` (Français), `de` (Deutsch), `it` (Italiano), `nl` (Nederlands), `ca` (Català), `sv` (Svenska).
   - **Europa Central / Este / Mediterráneo:** `pl` (Polski), `ro` (Română), `cs` (Čeština), `tr` (Türkçe), `ru` (Русский), `uk` (Українська), `el` (Ελληνικά).
   - **RTL (derecha a izquierda):** `ar` (العربية), `he` (עברית) con `document.documentElement.dir = "rtl"` automático.
   - **Asia:** `hi` (हिन्दी), `id` (Bahasa Indonesia), `vi` (Tiếng Việt), `zh-CN` (简体中文), `zh-TW` (繁體中文), `ja` (日本語), `ko` (한국어) *(25 idiomas totales si incluimos `zh-CN` y `zh-TW`, o 24 sin `ca`)*.
3. **Detección y Persistencia:**
   - Primera carga: detecta `navigator.language` y selecciona el idioma soportado más cercano (fallback `es`).
   - Persistencia en `localStorage` (`indiserv_lang`) en Web3D/Android y en `localStorage` + archivo de preferencias local en `IndiServ_Python` vía `set_language(code)` / `get_app_boot()`.
   - Selector de idioma accesible (bandera/código + nombre nativo + buscador) en:
     - **Desktop (`IndiServ_Python`):** barra lateral / cabecera, portal de login (`AuthPortal`) y `CommandPalette` (`Ctrl+K`).
     - **Web3D / Android (`IndiServ_Web3D`):** barra de navegación / `MobileAuthView`, `MobileAccountView`, `ClientServiceReceipt` y barra superior del visor 3D.
4. **Soporte tipográfico y RTL:**
   - Fallback de fuentes nativas del SO en `index.css` para CJK, cirílico, árabe, hebreo y devanagari sin cargar fuentes externas.
   - Ajuste automático de `dir` y `lang` en `<html>`.

## 3. Alcance
### Incluido
- Capa 1 (todos los idiomas): navegación, cabecera, login, modal obligatorio de auto-actualización, KPIs principales, vistas de telemetría, Stress Test multi-modo, ficha de batería (solo laptops), comparador Antes/Después, árbol y buscador (chrome UI), tickets, Gemelo 3D / QR, Recibo de Cliente, tienda/cuenta, alertas y toasts.
- Capa 2 (opcional según aclaración): traducción de categorías/subcategorías/veredictos del catálogo de diagnóstico (`CATALOGO_DICTAMENES` y `mobileDiagnosticTree.js`) en los idiomas principales (`es`, `en`, `pt`).
- Pruebas automatizadas de paridad: cada archivo de idioma debe tener el 100 % de claves, cero valores vacíos y los mismos placeholders `{...}` que `es`.

### Excluido
- Interfaz legada de fallback CustomTkinter (solo se mantiene la UI principal WebView2 React + Web3D/Android React).
- Traducción automática vía API externa en tiempo de ejecución.

## 4. Plan de Verificación
- Script/test de paridad de claves y placeholders para los 25 diccionarios en ambos repositorios.
- `npm run build` en `IndiServ_Python/web_ui`.
- `npm run lint -- --max-warnings=0` y `npm run build` en `IndiServ_Web3D`.
- `python -m unittest tests.test_webview_bridge tests.test_native_redesign -v` en `IndiServ_Python`.
- Push a `main` en ambos repos y recompilación local de `dist/IndiServ_Analytica.exe` (`0/22` módulos en `.pyc`).
