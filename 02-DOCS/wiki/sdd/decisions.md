# SDD Decisions Log

## 2026-12-03 — `native-os-ui-redesign`
- **Arquitectura UI elegida:** Dirección 1 — Rediseño nativo por SO sobre CustomTkinter + Pillow HiDPI + DWM Windows 11 (`ctypes`), manteniendo 100 % compatibilidad con Cython/PyInstaller (`build_executable.py`) y cero reescritura destructiva de lógica.
- **Previsualización multi-SO:** Se habilita detección automática (`sys.platform`) + selector en vivo (`Automático` / `Windows 11` / `macOS` / `Linux`) en barra superior, `Ctrl+K` y Mi Cuenta.
- **Respaldo reversible:** Doble respaldo ejecutado antes del primer cambio de código (`backup/pre-redesign-ui`, tag `backup-pre-redesign-ui` en `509b69b` y `backups/IndiServ_UI_Backup_pre_redesign_20261203_141019.zip`).
- **Modo SDD:** Autopilot controlado autorizado por el usuario; se detendrá antes de cualquier merge o push a `main`.
