# SDD Spec & Plan: Evolución IndiServ Pro + Perfil Vivo + Monetización Cosmética

- **Estado**: Aprobado con desacople total entre Perfil/Tienda y Modelos 2D/3D (pendiente elección manual vs autopilot)
- **Carril**: SDD (Spec-Driven Development)
- **Repositorios**: `IndiServ_Web3D` (Web3D, Android APK, Vercel Proxy, Supabase SQL/Edge) e `IndiServ_Python` (Desktop Windows/Linux/macOS)
- **Fecha**: 2026-12-01

---

## 1. Decisiones aprobadas por el usuario
1. **Ejecución por fases ordenadas (con separación estricta de dominios)**:
   - **Fase 1**: Perfil Vivo + Tienda Cosmética Segura + Tarjeta Pública opcional (**100% independiente** de los modelados 2D/3D y del flujo de diagnóstico).
   - **Fase 2**: Mapa Térmico 3D + Auditoría IA en PC/Laptop + Asistente de Upgrade + Comparativa "Antes vs. Después" (solo capa técnica de diagnóstico/visor).
   - **Fase 3**: Exportación PDF + QR de Gemelo 3D + Tablero de Flota + Limpiador seguro y benchmark rápido de disco en Desktop.
2. **Monetización sin puntos gratis farmeables**:
   - Cero monedas/XP por repetir escaneos o tickets.
   - Motor antifraude 100% en servidor (`cosmetic_catalog`, `user_entitlements`, `payment_orders`, `redemption_vouchers`), webhooks listos para **Stripe / MercadoPago / Culqi** y **Códigos/Vouchers de 1 uso emitidos solo por Admin** operativos desde el día 1.
3. **Privacidad y alcance de la Tarjeta Pública (`?operador=<slug>`)**:
   - Privada por defecto (`public_profile_enabled = false`).
   - El usuario la activa voluntariamente; muestra únicamente identidad visual (portada, overlay, avatar con marco, nickname, bio, estado, tema e insignia) — nunca `dni`, `correo`, tickets ni modelos 3D.

---

## 2. Reglas de seguridad innegociables
- Todas las tablas nuevas en PostgreSQL llevan `ENABLE ROW LEVEL SECURITY` y `REVOKE ALL FROM PUBLIC, anon, authenticated`.
- Todos los RPC nuevos se restringen exclusivamente a `service_role`.
- Al equipar cualquier cosmético (`frame`, `overlay`, `theme`, `badge`, `pro_pass`), `auth-otp` verifica propiedad en `user_entitlements` (o `price_cents = 0` en `cosmetic_catalog`); cualquier intento de equipar algo no comprado responde HTTP `403`.
- Los vouchers se almacenan únicamente como hash **HMAC-SHA256** (`voucher_hash`), se consumen de forma atómica con `FOR UPDATE` y tienen rate-limit estricto (`5` intentos / `15 min` por DNI).
- El webhook de pago (`payment-webhook`) valida firma criptográfica HMAC, verifica coincidencia de monto contra `cosmetic_catalog` y garantiza idempotencia por `(provider, external_payment_id)`.

---

## 3. Detalle por Fases

### Fase 1 — Perfil Vivo + Tienda Cosmética Segura + Tarjeta Pública Opcional (Desacoplada del 3D)
- **Base de datos** (`IndiServ_Web3D/supabase/migrations/20261201_living_profile_cosmetics_store.sql`):
  - Columnas en `usuarios_app`: `bio`, `operator_status`, `public_profile_enabled`, `public_slug` (único), `equipped_frame`, `equipped_overlay`, `equipped_theme`, `equipped_badge`, `plan_tier`.
  - Tablas: `cosmetic_catalog`, `user_entitlements`, `redemption_vouchers`, `payment_orders`.
  - Catálogo inicial curado (puramente de perfil): ítems base gratuitos + colecciones premium (marcos animados de avatar, overlays animados sobre portada `3:1`, paletas de tema de perfil, insignias coleccionables y Pase *Especialista Pro*).
  - RPCs (`service_role`): `obtener_perfil_cuenta` (extendido), `actualizar_perfil_vivo`, `listar_catalogo_y_inventario`, `canjear_voucher_cosmetico`, `emitir_voucher_cosmetico` (solo `admin`), `otorgar_entitlement_pago`, `consultar_perfil_publico`.
- **Backend** (`auth-otp/index.ts`, `payment-webhook/index.ts`, `api/auth-proxy.js`):
  - Nuevas acciones en `auth-otp` y `ALLOWED_ACTIONS`: `profile_update_live`, `store_get_catalog`, `store_redeem_voucher`, `admin_issue_voucher`, `public_profile_get`.
  - Nueva Edge Function `payment-webhook/index.ts` preparada para recibir webhooks firmados (Stripe / MercadoPago / Culqi) y acreditar `user_entitlements` de forma idempotente.
- **Web3D / Android** (`MobileAccountView.jsx`, `PublicOperatorCard.jsx`, `App.jsx`, `src/utils/cosmetics.js`):
  - Editor de perfil vivo (nickname, bio, estado en vivo y toggle de tarjeta pública con enlace copiable).
  - Tienda y Armario Cosmético con vista previa inmediata, canje de vouchers de 1 uso y generador de vouchers visible solo para `rol === 'admin'`.
  - Vista pública `?operador=<slug>` con portada, overlay animado, avatar con marco, nickname, bio, estado e insignia (sin tickets ni 3D).
- **Desktop Python** (`core/cloud_gateway.py`, `ui/modales.py`):
  - Métodos `CloudGateway` para perfil vivo, catálogo/inventario, canje de voucher y emisión admin.
  - Pestaña mejorada en `modal_mi_cuenta` con bio, estado, enlace público, selector de cosméticos desbloqueados y canje de códigos sincronizado con Web/Android.

### Fase 2 — Mapa Térmico 3D + Auditoría IA PC + Asistente de Upgrade + Comparativa
- **Visor 3D** (`ChassisScene.jsx`, `HardwareAssembler.jsx`):
  - Mapa térmico interactivo por componente (verde / ámbar / rojo según alertas/temperaturas del ticket) con salto directo a su guía de solución (sin tocar cosméticos de perfil).
- **Auditoría IA PC/Laptop** (`analizar-dispositivo-ia/index.ts` + Desktop `CloudGateway` + `ui/diagnostico_views.py`):
  - Soporte `platform: "desktop"` con prompt forense de hardware PC/Laptop (SMART, cuellos de botella, RAM/disco/térmica) y validación estricta del esquema JSON.
- **Asistente de Upgrade y Comparativa "Antes vs. Después"** (`TicketLookupBar.jsx` + Desktop):
  - Recomendaciones deterministas basadas en ranuras RAM libres/DDR/MHz y saturación de almacenamiento.
  - Comparación lado a lado de dos tickets propios del mismo equipo mostrando evolución de salud, uso de RAM, espacio libre y alertas.

### Fase 3 — Exportación PDF + QR + Tablero de Flota + Mantenimiento Desktop
- **PDF Técnico + QR de Gemelo 3D** (`TechSidebar.jsx` + Desktop `ui/modales.py`):
  - Exportación PDF limpia con resumen de salud, componentes, recomendaciones y código QR hacia el enlace `#st=` (72 h); si la cuenta posee *Pase Especialista Pro*, incluye su portada/bio/firma.
- **Tablero de Flota** (`TicketLookupBar.jsx` + Desktop):
  - Métricas agregadas de todos los equipos propios (salud promedio, distribución por plataforma, alertas críticas y fallos frecuentes).
- **Limpiador Seguro y Benchmark Rápido de Disco en Desktop** (`core/mantenimiento.py` + `ui/dashboard_tabs.py`):
  - Limpieza de temporales del usuario con lista blanca estricta, verificación `realpath` y rechazo de symlinks.
  - Prueba rápida de lectura/escritura secuencial de disco (`64 MB` temporales con limpieza garantizada en `finally`).

---

## 4. Verificación y puertas de salida por fase
- **Web3D**: `npm run lint` (`0 errors, 0 warnings`), `npm audit` (`0 vulnerabilities`), `npm run build` (`exit 0`).
- **Desktop**: `python -m compileall`, pruebas de seguridad/regresión (denegación `403` ante cosmético no comprado, consumo atómico de voucher, sanitización de rutas en limpiador) y rebuild Cython (`build_executable.py`) con `SecurityGate [OK]`.
- **Supabase**: migraciones idempotentes con `REVOKE ALL` verificado (`401` ante `anon`).
