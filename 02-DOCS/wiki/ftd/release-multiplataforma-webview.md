# Publicación Multiplataforma WebView (Windows, Linux y macOS)

## Intent
Publicar la nueva generación de **IndiServ Analytica** (núcleo Python compilado a Cython + interfaz WebView acelerada con React 19, Tailwind v4 y Motion) en `main` para que GitHub Actions compile y suba los binarios descargables para **Windows**, **Linux** y **macOS**.

## Scope
- `requirements.txt`: añadidos `pywebview>=6.2,<7.0`, `segno>=1.6,<2.0` y dependencias `PyQt6` / `PyQt6-WebEngine` / `QtPy` para Linux (`sys_platform == "linux"`).
- `build_executable.py`: imports ocultos y `--collect-all` condicionales por sistema operativo (`win32` Edge WebView2 + pythonnet/clr_loader, `darwin` Cocoa/WebKit + `--osx-bundle-identifier com.indiserv.analytica`, `linux` QtWebEngine).
- `ui/webview_app.py`, `ui/webview_bridge.py` y `web_ui/src/lib/windowChrome.jsx`: soporte completo de arrastre y redimensionado de ventana sin bordes en macOS (`cocoa`) y Linux (`qt`/`gtk`) conservando Win32 Aero Snap nativo en Windows.
- `.github/workflows/build_multiplataforma.yml`: paso Node.js 22 (`npm ci && npm run build`), librerías de sistema Qt6/WebEngine/X11/OpenGL en Linux, validación `tests.test_webview_bridge` por plataforma y publicación automática en GitHub Releases (`latest`, `SHA256SUMS-Desktop.txt`, SLSA provenance).

## Checklist
- [x] Adaptar `requirements.txt` y `build_executable.py` para Windows, Linux y macOS
- [x] Implementar arrastre, maximize/restore y redimensionado multiplataforma sin romper Aero Snap Win32
- [x] Actualizar `.github/workflows/build_multiplataforma.yml` con compilación React (`web_ui/dist`) y dependencias Linux/macOS
- [x] Verificar suite unitaria completa (`18/18 OK`)
- [ ] Fusionar en `main`, hacer `git push` y confirmar los 5 jobs verdes en GitHub Actions
