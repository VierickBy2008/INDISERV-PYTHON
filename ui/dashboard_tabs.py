"""
ui/dashboard_tabs.py — Dashboard principal y sus 5 pestañas de telemetría.
"""

from __future__ import annotations

import math
import sys
import threading
import tkinter as tk
from tkinter import messagebox as _msgbox
import customtkinter as ctk

from core.hardware import LectorHardware, calcular_health_score, _inferir_refrigeracion
from core.diagnostico import EvaluadorTelemetria, generar_recomendaciones_upgrade
from core.cloud_gateway import CloudGateway
from core.mantenimiento import (
    escanear_temporales_seguros,
    limpiar_temporales_seguros,
    benchmark_disco_rapido,
    benchmark_internet_rapido,
    detectar_entorno_bios,
    obtener_advertencias_bios,
    reiniciar_a_bios_uefi,
    activar_virtualizacion_windows,
)
from core.sistema_experto import (
    listar_aplicaciones_arranque,
    cambiar_estado_arranque,
    consultar_puntos_restauracion,
    crear_punto_restauracion,
    habilitar_proteccion_sistema,
    abrir_restaurar_sistema_windows,
    verificar_integridad_windows,
    ejecutar_auditoria_integridad_elevada,
    ejecutar_autodiagnostico_express,
)
from core.ui_theme import (
    P,
    F_H2, F_H3, F_SMALL, F_CAPTION,
    Badge,
    BarraMetrica,
    TarjetaMetrica,
    boton,
    tarjeta,
    entrada,
    overline,
    estilo_tabview,
    estilo_textbox,
    habilitar_scroll_fluido,
    toast,
    nivel_por_umbral,
    color_por_umbral,
)


class DashboardMixin:
    """Mixin con el dashboard principal y las pestañas General, CPU/RAM, Gráficos, Discos y Red."""

    def pantalla_dashboard(self, forzar_reconstruccion: bool = False):
        hw = self.hardware_detectado or {}
        cache_key = (id(hw), self.dni_usuario_activo)
        dash = getattr(self, "_dashboard_frame", None)
        if (
            not forzar_reconstruccion
            and dash is not None
            and getattr(self, "_dashboard_cache_key", None) == cache_key
        ):
            try:
                if dash.winfo_exists():
                    self.limpiar_panel(mostrar_fondo=False, destruir_dashboard=False)
                    dash.place(relx=0.5, rely=0.5, relwidth=0.96, relheight=0.94, anchor="center")
                    dash.lift()
                    self._refrescar_avatar_topbar()
                    self._actualizar_texto_btn_fullscreen()
                    return
            except Exception:
                pass

        self.limpiar_panel(mostrar_fondo=False, destruir_dashboard=True)
        score = calcular_health_score(hw)
        if score >= 80:
            t_score, lbl_score = "ok", f"Salud Global: {score}/100 · Óptimo"
        elif score >= 55:
            t_score, lbl_score = "warn", f"Salud Global: {score}/100 · Atención"
        else:
            t_score, lbl_score = "err", f"Salud Global: {score}/100 · Crítico"

        frame = ctk.CTkFrame(
            self, corner_radius=14,
            fg_color=P["bg"], border_width=1, border_color=P["borde_fuerte"]
        )
        frame.place(relx=0.5, rely=0.5, relwidth=0.96, relheight=0.94, anchor="center")
        self._dashboard_frame = frame
        self._dashboard_cache_key = cache_key

        topbar = ctk.CTkFrame(
            frame, fg_color=P["surface"], corner_radius=11,
            border_width=1, border_color=P["borde"]
        )
        topbar.pack(side="top", fill="x", padx=14, pady=(12, 8))

        izq = ctk.CTkFrame(topbar, fg_color="transparent")
        izq.pack(side="left", padx=14, pady=9)
        fila_tit = ctk.CTkFrame(izq, fg_color="transparent")
        fila_tit.pack(anchor="w")

        self._lbl_topbar_avatar = ctk.CTkLabel(
            fila_tit, text="", width=32, height=32, corner_radius=16,
            fg_color=P["card_alt"], text_color=P["cian"], font=F_SMALL, cursor="hand2"
        )
        self._lbl_topbar_avatar.pack(side="left", padx=(0, 8))
        self._lbl_topbar_avatar.bind("<Button-1>", lambda _e: self.modal_mi_cuenta())
        self._refrescar_avatar_topbar()

        ctk.CTkLabel(
            fila_tit, text="●", font=("Segoe UI", 14), text_color=P["primario"]
        ).pack(side="left", padx=(0, 7))
        ctk.CTkLabel(
            fila_tit, text="IndiServ Analytica",
            font=F_H2, text_color=P["texto"]
        ).pack(side="left")
        Badge(fila_tit, f"ID {self.dni_usuario_activo or 'LOCAL'}", tipo="info").pack(
            side="left", padx=(10, 0)
        )
        Badge(fila_tit, lbl_score, tipo=t_score).pack(side="left", padx=(6, 0))

        der = ctk.CTkFrame(topbar, fg_color="transparent")
        der.pack(side="right", padx=10, pady=9)
        boton(der, "💾 Guardar Ticket", self._guardar_escaneo_manual,
              variante="primario", width=122, height=32, font=F_SMALL).pack(side="left", padx=(0, 5))
        boton(der, "👤 Mi Cuenta", self.modal_mi_cuenta,
              variante="util", width=102, height=32, font=F_SMALL,
              hover_border_color=P["primario"]).pack(side="left", padx=(0, 5))
        self._btn_fullscreen = boton(
            der, self._texto_btn_fullscreen(), self.alternar_pantalla_completa,
            variante="util", width=124, height=32, font=F_SMALL
        )
        self._btn_fullscreen.pack(side="left", padx=(0, 5))
        boton(der, "⟳ Re-escanear", self._reescanear_rapido,
              variante="util", width=106, height=32, font=F_SMALL,
              hover_border_color=P["cian"]).pack(side="left", padx=(0, 5))
        boton(der, "Cerrar Sesión", self.cerrar_sesion,
              variante="peligro", width=104, height=32, font=F_SMALL).pack(side="left")

        # Empaquetar el Command Dock ANTES del Tabview con side="bottom" garantiza
        # que nunca se recorte verticalmente en ninguna resolución ni en pantalla completa.
        dock = ctk.CTkFrame(
            frame, fg_color=P["surface"], corner_radius=12,
            border_width=1, border_color=P["borde"]
        )
        dock.pack(side="bottom", fill="x", padx=14, pady=(6, 12))

        fila1 = ctk.CTkFrame(dock, fg_color="transparent")
        fila1.pack(fill="x", padx=12, pady=(10, 6))
        for col in range(4):
            fila1.grid_columnconfigure(col, weight=1, uniform="diag_primary")

        boton(
            fila1, "▶  Árbol de Diagnóstico", self.iniciar_diagnostico,
            variante="primario", height=40, font=F_H3,
        ).grid(row=0, column=0, sticky="ew", padx=(0, 6))
        boton(
            fila1, "◈  Diagnóstico Multisíntoma", self.pantalla_multisintoma,
            variante="modulo", height=40, font=F_H3,
            hover_border_color=P["cian"],
        ).grid(row=0, column=1, sticky="ew", padx=6)
        boton(
            fila1, "✦  Buscador Asistido IA", self.pantalla_buscador,
            variante="modulo", height=40, font=F_H3,
            hover_border_color=P["azul_h"],
        ).grid(row=0, column=2, sticky="ew", padx=6)
        boton(
            fila1, "⚡  Micro-Stress Test CPU", self.pantalla_stress_test,
            variante="modulo", height=40, font=F_H3,
            hover_border_color=P["violeta_h"],
        ).grid(row=0, column=3, sticky="ew", padx=(6, 0))

        ctk.CTkFrame(dock, height=1, fg_color=P["borde"]).pack(fill="x", padx=12, pady=(2, 6))

        fila2 = ctk.CTkFrame(dock, fg_color="transparent")
        fila2.pack(fill="x", padx=12, pady=(0, 10))
        for col in range(5):
            fila2.grid_columnconfigure(col, weight=1, uniform="diag_util")

        boton(
            fila2, "Mapa 2D Hardware",
            lambda: self._abrir_mapa_desde_vista("", self.pantalla_dashboard),
            variante="util", height=34, font=F_SMALL,
            hover_border_color=P["ambar"],
        ).grid(row=0, column=0, sticky="ew", padx=(0, 5))
        boton(
            fila2, "Gemelo Digital 3D", self.abrir_visor_3d,
            variante="util", height=34, font=F_SMALL,
            hover_border_color=P["cian"],
        ).grid(row=0, column=1, sticky="ew", padx=5)
        boton(
            fila2, "Mis Tickets Privados", self.modal_mis_tickets,
            variante="util", height=34, font=F_SMALL,
            hover_border_color=P["primario"],
        ).grid(row=0, column=2, sticky="ew", padx=5)
        boton(
            fila2, "Sugerencias", self.modal_sugerencias,
            variante="util", height=34, font=F_SMALL,
            hover_border_color=P["borde_fuerte"],
        ).grid(row=0, column=3, sticky="ew", padx=5)
        boton(
            fila2, "Privacidad y Legal", self.modal_politica_privacidad,
            variante="util", height=34, font=F_SMALL,
            hover_border_color=P["borde_fuerte"],
        ).grid(row=0, column=4, sticky="ew", padx=(5, 0))

        self._hw_dashboard = hw
        self._tabs_cargadas: set[str] = set()
        self.tabs_dashboard = ctk.CTkTabview(
            frame, command=self._cargar_tab_dashboard_actual, **estilo_tabview()
        )
        self.tabs_dashboard.pack(side="top", fill="both", expand=True, pady=(0, 4), padx=14)

        for nombre in ("General", "CPU / RAM", "Gráficos", "Discos", "Red", "Inicio & Respaldo", "IA & Mantenimiento"):
            self.tabs_dashboard.add(nombre)

        # Renderizado diferido (lazy): solo construimos "General" al entrar y
        # las demás pestañas se crean al primer clic para ahorrar >70% de widgets iniciales.
        self._cargar_tab_dashboard("General")

    def _ir_a_tab_dashboard(self, nombre_tab: str):
        """Vuelve al dashboard y selecciona directamente la pestaña solicitada."""
        if not hasattr(self, "tabs_dashboard") or not self.tabs_dashboard.winfo_exists():
            self.pantalla_dashboard()
        try:
            self.tabs_dashboard.set(nombre_tab)
            self._cargar_tab_dashboard(nombre_tab)
        except Exception:
            pass

    def _cargar_tab_dashboard_actual(self):
        try:
            nombre = self.tabs_dashboard.get()
        except Exception:
            return
        self._cargar_tab_dashboard(nombre)

    def _cargar_tab_dashboard(self, nombre: str):
        if nombre in self._tabs_cargadas:
            return
        self._tabs_cargadas.add(nombre)
        hw = self._hw_dashboard or {}
        tab = self.tabs_dashboard.tab(nombre)
        constructores = {
            "General": self._tab_general,
            "CPU / RAM": self._tab_cpu_ram,
            "Gráficos": self._tab_graficos,
            "Discos": self._tab_discos,
            "Red": self._tab_red,
            "Inicio & Respaldo": self._tab_inicio_respaldo,
            "IA & Mantenimiento": self._tab_ia_mantenimiento,
        }
        fn = constructores.get(nombre)
        if fn:
            fn(tab, hw)

    def _refrescar_avatar_topbar(self):
        lbl = getattr(self, "_lbl_topbar_avatar", None)
        if not lbl:
            return
        try:
            if not lbl.winfo_exists():
                return
        except Exception:
            return
        info = getattr(self, "usuario_activo_info", {}) or {}
        av_img = self._decodificar_avatar_ctk(info.get("avatar_data"), size=30, cache_key="topbar")
        if av_img is not None:
            lbl.configure(image=av_img, text="", fg_color="transparent")
        else:
            nick = str(info.get("nickname") or self.dni_usuario_activo or "OP").strip()
            iniciales = nick[:2].upper()
            lbl.configure(image=None, text=iniciales, fg_color=P["card_alt"], text_color=P["cian"])

    def _guardar_escaneo_manual(self):
        """Guarda manualmente un ticket del perfil actual de hardware en Supabase solo si el usuario lo pide."""
        hw = self.hardware_detectado or {}
        if not self.dni_usuario_activo:
            toast(self, "Inicie sesión con su cuenta para guardar tickets en la nube.", tipo="warn")
            return
        score = calcular_health_score(hw)
        ficha = EvaluadorTelemetria.generar_ficha_cpuz_texto(hw)
        t_id = self._registrar_evento_nube(
            tipo_evento="Escaneo Profundo Manual",
            categoria="Perfil Técnico de Hardware",
            subcategoria=f"{hw.get('nombre_cpu', 'CPU')} · {hw.get('so', 'OS')} · Salud {score}/100",
            solucion=ficha or "Escaneo técnico guardado bajo demanda por el operador.",
            prefijo_evento="SCAN",
        )
        if t_id:
            toast(self, f"Ticket guardado en tu historial privado: {t_id}", tipo="ok")

    def _reescanear_rapido(self):
        toast(self, "Actualizando telemetría de hardware del equipo en segundo plano…", tipo="info", duracion_ms=1800)

        def _bg():
            try:
                self.hardware_detectado = LectorHardware.escanear_entorno()
            except Exception:
                pass
            self._post_ui(lambda: self.pantalla_dashboard(forzar_reconstruccion=True))

        threading.Thread(target=_bg, daemon=True).start()

    def _textbox(self, parent, height=360) -> ctk.CTkTextbox:
        """Crea y retorna un CTkTextbox estilizado."""
        tb = ctk.CTkTextbox(parent, width=820, height=height, **estilo_textbox())
        tb.pack(padx=8, pady=6, fill="both", expand=True)
        return tb

    def _insertar_y_bloquear(self, tb: ctk.CTkTextbox, texto: str):
        tb.configure(state="normal")
        tb.delete("0.0", "end")
        tb.insert("0.0", texto)
        tb.configure(state="disabled")

    def _fila_dato(self, parent, clave: str, valor: str, badge: tuple[str, str] | None = None):
        f = ctk.CTkFrame(parent, fg_color="transparent")
        f.pack(fill="x", padx=12, pady=3)
        ctk.CTkLabel(
            f, text=clave, font=F_SMALL, text_color=P["texto_dim"], width=155, anchor="w"
        ).pack(side="left")
        ctk.CTkLabel(
            f, text=str(valor), font=("Segoe UI Semibold", 12),
            text_color=P["texto"], anchor="w"
        ).pack(side="left", fill="x", expand=True)
        if badge:
            Badge(f, badge[0], tipo=badge[1]).pack(side="right")

    def _tab_general(self, tab, hw: dict):
        score = calcular_health_score(hw)
        refrig = _inferir_refrigeracion(hw)
        evidencias = EvaluadorTelemetria.evaluar(hw)

        kpis = ctk.CTkFrame(tab, fg_color="transparent")
        kpis.pack(fill="x", padx=8, pady=(6, 6))
        for col in range(4):
            kpis.grid_columnconfigure(col, weight=1, uniform="kpi")

        TarjetaMetrica(
            kpis, "SCORE DE SALUD", f"{score}/100",
            "Auditoría automática de subsistemas",
            color=color_por_umbral(100 - score, warn=20, err=45)
        ).grid(row=0, column=0, padx=4, sticky="nsew")

        TarjetaMetrica(
            kpis, "SISTEMA OPERATIVO", str(hw.get("so", "Desconocido")),
            f"Build {hw.get('so_build', 'N/A')} · Uptime {hw.get('uptime', 'N/A')}",
            color=P["cian"]
        ).grid(row=0, column=1, padx=4, sticky="nsew")

        TarjetaMetrica(
            kpis, "PERFIL TÉRMICO", refrig[:24],
            f"CPU uso actual: {hw.get('uso_cpu_total', 0)}%",
            color=P["primario"]
        ).grid(row=0, column=2, padx=4, sticky="nsew")

        n_alertas = sum(1 for e in evidencias if e.get("nivel") in ("err", "warn"))
        n_tips = sum(1 for e in evidencias if e.get("nivel") == "info")
        if n_alertas > 0:
            kpi_alerta_val = f"{n_alertas} alerta(s)"
            kpi_alerta_sub = f"+ {n_tips} sugerencia(s)" if n_tips else "Revise recomendaciones abajo"
            kpi_alerta_col = P["rojo"] if any(e.get("nivel") == "err" for e in evidencias) else P["ambar"]
        elif n_tips > 0:
            kpi_alerta_val = f"{n_tips} sugerencia(s)"
            kpi_alerta_sub = "Sin fallas críticas (solo tips)"
            kpi_alerta_col = P["cian"]
        else:
            kpi_alerta_val = "0 anomalías"
            kpi_alerta_sub = "Telemetría en rango nominal"
            kpi_alerta_col = P["primario"]
        TarjetaMetrica(
            kpis, "OBSERVACIONES",
            kpi_alerta_val,
            kpi_alerta_sub,
            color=kpi_alerta_col
        ).grid(row=0, column=3, padx=4, sticky="nsew")

        cuerpo = ctk.CTkFrame(tab, fg_color="transparent")
        cuerpo.pack(fill="both", expand=True, padx=8, pady=4)
        cuerpo.grid_columnconfigure(0, weight=3)
        cuerpo.grid_columnconfigure(1, weight=2)
        cuerpo.grid_rowconfigure(0, weight=1)

        c_mb = tarjeta(cuerpo)
        c_mb.grid(row=0, column=0, padx=(0, 6), sticky="nsew")
        overline(c_mb, "Placa Base, Firmware BIOS y Entorno", color=P["cian"]).pack(
            anchor="w", padx=12, pady=(10, 6)
        )
        es_laptop = hw.get("tipo_equipo") == "laptop"
        self._fila_dato(
            c_mb,
            "Tipo de Equipo",
            "Laptop / Portátil" if es_laptop else "PC de Escritorio",
            ("PORTÁTIL", "info") if es_laptop else ("ESCRITORIO", "info"),
        )
        modelo_eq_txt = hw.get("equipo_modelo_comercial") or f"{hw.get('mb_fabricante', '?')} {hw.get('mb_modelo', '?')}"
        es_oem = bool(hw.get("equipo_es_oem"))
        badge_modelo = (
            ("LAPTOP OEM", "info")
            if (es_laptop and es_oem)
            else (("EQUIPO OEM", "info") if es_oem else ("PERSONALIZADO", "neutro"))
        )
        self._fila_dato(c_mb, "Modelo del Equipo", modelo_eq_txt, badge_modelo)
        self._fila_dato(c_mb, "Fabricante Placa", hw.get("mb_fabricante", "N/A"))
        self._fila_dato(
            c_mb,
            "Modelo de Placa",
            hw.get("mb_modelo", "N/A"),
            ("PCB PORTÁTIL" if es_laptop else "PCB ATX", "info"),
        )
        self._fila_dato(c_mb, "Proveedor BIOS", hw.get("bios_fabricante", "N/A"))
        self._fila_dato(
            c_mb, "Versión / Fecha BIOS",
            f"v{hw.get('bios_version', '?')}  [{hw.get('bios_fecha', '?')}]"
        )
        self._fila_dato(c_mb, "Refrigeración Inferida", refrig)
        self._fila_dato(
            c_mb, "Procesador Principal", hw.get("nombre_cpu", "N/A")
        )
        self._fila_dato(c_mb, "Gráficos Primarios", hw.get("gpu_principal", "N/A"))

        lic = hw.get("licencia_windows") if isinstance(hw.get("licencia_windows"), dict) else {}
        if sys.platform == "win32" or lic.get("aplicable"):
            est_lic = str(lic.get("estado") or "No verificada")
            pk = str(lic.get("partial_key") or "").strip()
            dias = lic.get("dias_restantes")
            if lic.get("sospecha_kms") and dias:
                val_lic = f"KMS No Oficial · Vence en {dias} días" + (f" · …{pk}" if pk else "")
            else:
                uefi_tag = " (UEFI)" if lic.get("tiene_llave_uefi") and lic.get("canal", "").startswith("OEM") else ""
                val_lic = f"{est_lic}{uefi_tag}" + (f" · …{pk}" if pk else "")
            self._fila_dato(
                c_mb,
                "Licencia Windows",
                val_lic,
                (lic.get("etiqueta_badge", "INFO"), lic.get("tipo_badge", "info")),
            )
            detalle_lic = str(lic.get("detalle") or "").strip()
            if detalle_lic:
                ctk.CTkLabel(
                    c_mb,
                    text=f"ℹ {detalle_lic}",
                    font=F_CAPTION,
                    text_color=P["texto_dim"],
                    anchor="w",
                    wraplength=470,
                    justify="left",
                ).pack(fill="x", padx=12, pady=(0, 6))

        c_ev = tarjeta(cuerpo)
        c_ev.grid(row=0, column=1, padx=(6, 0), sticky="nsew")
        overline(c_ev, "Observaciones Didácticas en Vivo", color=P["ambar"]).pack(
            anchor="w", padx=12, pady=(10, 6)
        )

        BarraMetrica(
            c_ev, "Índice de Salud del Sistema", score,
            f"{score}%", warn=101, err=101
        ).pack(fill="x", padx=12, pady=(2, 8))

        if not evidencias:
            Badge(c_ev, "✔ Todos los indicadores dentro de parámetros normales", tipo="ok").pack(
                anchor="w", padx=12, pady=4
            )
            ctk.CTkLabel(
                c_ev,
                text="Sin alertas activas en telemetría, S.M.A.R.T., eventos ni arranque.",
                font=F_SMALL, text_color=P["texto_sec"], wraplength=320, justify="left"
            ).pack(anchor="w", padx=12, pady=2)
        else:
            prio_lvl = {"err": 0, "warn": 1, "info": 2}
            ev_ordenadas = sorted(evidencias, key=lambda x: prio_lvl.get(x.get("nivel", "info"), 2))
            for e in ev_ordenadas[:3]:
                niv_e = str(e.get("nivel") or "info")
                etq_e = "CRÍTICO" if niv_e == "err" else ("AVISO" if niv_e == "warn" else "TIP")
                fila_e = ctk.CTkFrame(c_ev, fg_color=P["surface"], corner_radius=8)
                fila_e.pack(fill="x", padx=12, pady=3)
                Badge(fila_e, etq_e, tipo=niv_e).pack(side="left", padx=8, pady=6)
                ctk.CTkLabel(
                    fila_e, text=e["texto"], font=F_SMALL, text_color=P["texto"],
                    wraplength=220, justify="left"
                ).pack(side="left", padx=(0, 6), pady=6)
                cods = e.get("codigos") or []
                if cods:
                    cod = cods[0]
                    boton(
                        fila_e, "Diagnosticar",
                        lambda c=cod: self.ejecutar_diagnostico_directo(c),
                        variante="ambar", width=88, height=26, font=F_CAPTION
                    ).pack(side="right", padx=6)

        # Resumen de Sensores Expertos (A/B/C/D/Arranque/Respaldo/Línea Base) + Auto-Diagnóstico Express (E)
        exp_box = ctk.CTkFrame(
            c_ev, fg_color=P["card_alt"], corner_radius=8, border_width=1, border_color=P["borde"]
        )
        exp_box.pack(fill="x", padx=12, pady=(8, 6))
        overline(exp_box, "Sensores Expertos Activos", color=P["cian"]).pack(anchor="w", padx=10, pady=(6, 2))

        smart_s = str(hw.get("smart_estado") or "OK")
        evs_d = hw.get("eventos_criticos") if isinstance(hw.get("eventos_criticos"), dict) else {}
        bat_d = hw.get("bateria_energia") if isinstance(hw.get("bateria_energia"), dict) else {}
        pnp_d = hw.get("pnp_reinicio") if isinstance(hw.get("pnp_reinicio"), dict) else {}
        arr_d = hw.get("arranque_resumen") if isinstance(hw.get("arranque_resumen"), dict) else {}
        rst_d = hw.get("puntos_restauracion") if isinstance(hw.get("puntos_restauracion"), dict) else {}
        lb_d = hw.get("linea_base_diff") if isinstance(hw.get("linea_base_diff"), dict) else {}

        bat_txt = (
            f"{bat_d['salud_bateria_pct']}% vida"
            if bat_d.get("salud_bateria_pct") is not None
            else str(bat_d.get("plan_energia") or "N/D")[:18]
        )
        resumen_lineas = (
            f"• S.M.A.R.T.: {smart_s[:30]}  ·  Eventos 14d: {evs_d.get('total_criticos', 0)}\n"
            f"• Energía/Bat.: {bat_txt}  ·  Drivers PnP err: {pnp_d.get('errores_criticos', 0)}\n"
            f"• Arranque: {arr_d.get('habilitadas', 0)} activas ({arr_d.get('sospechosas', 0)} sospech.)  ·  "
            f"Respaldo: {'OK' if (rst_d.get('ok') and not rst_d.get('alerta_sin_reciente')) else 'Revisar'}"
        )
        ctk.CTkLabel(
            exp_box, text=resumen_lineas, font=F_CAPTION, text_color=P["texto_sec"],
            anchor="w", justify="left", wraplength=330
        ).pack(fill="x", padx=10, pady=(0, 4))

        if lb_d.get("resumen"):
            ctk.CTkLabel(
                exp_box, text=f"📈 {lb_d['resumen']}", font=F_CAPTION, text_color=P["cian"],
                anchor="w", justify="left", wraplength=330
            ).pack(fill="x", padx=10, pady=(0, 6))

        btn_exp_row = ctk.CTkFrame(c_ev, fg_color="transparent")
        btn_exp_row.pack(fill="x", padx=12, pady=(2, 10))
        boton(
            btn_exp_row, "⚡ Auto-Diagnóstico Express",
            lambda h=hw: self._abrir_modal_autodiagnostico_express(h),
            variante="primario", width=200, height=32, font=F_SMALL
        ).pack(side="left", padx=(0, 6))
        boton(
            btn_exp_row, "🚀 Inicio & Respaldo",
            lambda: self._ir_a_tab_dashboard("Inicio & Respaldo"),
            variante="azul", width=145, height=32, font=F_SMALL
        ).pack(side="left")

    def _abrir_modal_autodiagnostico_express(self, hw: dict):
        """Modal E: Auto-Diagnóstico Express con explicación causal paso a paso."""
        res = ejecutar_autodiagnostico_express(hw)
        win = ctk.CTkToplevel(self)
        win.title("IndiServ Analytica — Auto-Diagnóstico Express por Evidencia")
        win.geometry("720x560")
        win.configure(fg_color=P["bg"])
        win.transient(self)
        try:
            win.grab_set()
        except Exception:
            pass

        top = ctk.CTkFrame(win, fg_color=P["surface"], corner_radius=0)
        top.pack(fill="x")
        ctk.CTkLabel(
            top, text="⚡ Auto-Diagnóstico Express — Inferencia Causal Automática",
            font=F_H3, text_color=P["texto"], anchor="w"
        ).pack(side="left", padx=16, pady=12)
        Badge(
            top,
            "CRÍTICO" if res["nivel_global"] == "err" else ("PREVENTIVO" if res["nivel_global"] == "warn" else "ÓPTIMO"),
            tipo=res["nivel_global"],
        ).pack(side="right", padx=16, pady=12)

        body = ctk.CTkScrollableFrame(win, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=14, pady=8)
        habilitar_scroll_fluido(body)

        c_verd = tarjeta(body)
        c_verd.pack(fill="x", pady=(0, 8))
        ctk.CTkLabel(
            c_verd, text=res["veredicto"], font=F_H3,
            text_color=P["rojo"] if res["nivel_global"] == "err" else (P["ambar"] if res["nivel_global"] == "warn" else P["primario"]),
            anchor="w", wraplength=650, justify="left"
        ).pack(fill="x", padx=12, pady=(10, 4))
        sints = res.get("sintomas_nombres") or []
        ctk.CTkLabel(
            c_verd,
            text=(
                f"Síntomas auto-detectados ({len(sints)}): " + " · ".join(sints[:4])
                if sints else "Ningún síntoma de falla hardware/SO activado en los sensores."
            ),
            font=F_CAPTION, text_color=P["texto_sec"], anchor="w", wraplength=650, justify="left"
        ).pack(fill="x", padx=12, pady=(0, 10))

        # Top-3 causas raíz rankeadas
        c_rank = tarjeta(body)
        c_rank.pack(fill="x", pady=(0, 8))
        overline(c_rank, "1. Top-3 Causas Probables (Correlación Ponderada)", color=P["cian"]).pack(
            anchor="w", padx=12, pady=(10, 4)
        )
        ranking = res.get("ranking_causas") or []
        if not ranking:
            ctk.CTkLabel(
                c_rank, text="No hay causas de falla activas. El equipo opera en parámetros nominales.",
                font=F_SMALL, text_color=P["primario"], anchor="w"
            ).pack(fill="x", padx=12, pady=(0, 10))
        else:
            for idx_r, r in enumerate(ranking, 1):
                f_r = ctk.CTkFrame(c_rank, fg_color=P["card_alt"], corner_radius=8)
                f_r.pack(fill="x", padx=12, pady=3)
                BarraMetrica(
                    f_r, f"#{idx_r} {r['causa']}", float(r["probabilidad"]),
                    f"{r['probabilidad']:.1f}%", warn=50, err=75
                ).pack(fill="x", padx=10, pady=(6, 2))
                ctk.CTkLabel(
                    f_r, text=r["descripcion"], font=F_CAPTION, text_color=P["texto_sec"],
                    anchor="w", wraplength=610, justify="left"
                ).pack(fill="x", padx=10, pady=(0, 6))
            ctk.CTkFrame(c_rank, height=4, fg_color="transparent").pack()

        # Traza explicable de evidencias
        c_traza = tarjeta(body)
        c_traza.pack(fill="x", pady=(0, 8))
        overline(c_traza, "2. Evidencia Objetiva que Disparó Cada Regla", color=P["ambar"]).pack(
            anchor="w", padx=12, pady=(10, 4)
        )
        trazas = res.get("evidencias_trazables") or []
        if not trazas:
            ctk.CTkLabel(
                c_traza, text="✔ Sin alertas en S.M.A.R.T., visor de eventos, drivers PnP, RAM ni arranque.",
                font=F_SMALL, text_color=P["texto_sec"], anchor="w"
            ).pack(fill="x", padx=12, pady=(0, 10))
        else:
            for tr in trazas[:8]:
                f_t = ctk.CTkFrame(c_traza, fg_color=P["surface"], corner_radius=6)
                f_t.pack(fill="x", padx=12, pady=2)
                Badge(f_t, tr["nivel"].upper(), tipo=tr["nivel"]).pack(side="left", padx=8, pady=5)
                ctk.CTkLabel(
                    f_t, text=tr["titulo"], font=F_CAPTION, text_color=P["texto"],
                    anchor="w", wraplength=540, justify="left"
                ).pack(side="left", padx=(0, 8), pady=5)
            ctk.CTkFrame(c_traza, height=4, fg_color="transparent").pack()

        # Acciones sugeridas
        accs = res.get("acciones_sugeridas") or []
        if accs:
            c_acc = tarjeta(body)
            c_acc.pack(fill="x", pady=(0, 8))
            overline(c_acc, "3. Acciones Preventivas Recomendadas", color=P["primario"]).pack(
                anchor="w", padx=12, pady=(10, 4)
            )
            for a in accs:
                ctk.CTkLabel(
                    c_acc, text=f"• {a['titulo']}: {a['detalle']}",
                    font=F_CAPTION, text_color=P["texto_sec"], anchor="w", wraplength=640, justify="left"
                ).pack(fill="x", padx=12, pady=2)
            ctk.CTkFrame(c_acc, height=6, fg_color="transparent").pack()

        # Pie de acciones rápidas
        foot = ctk.CTkFrame(win, fg_color="transparent")
        foot.pack(fill="x", padx=14, pady=(4, 12))

        def _ir_multisintoma():
            s_idx = list(res.get("sintomas_detectados") or [])
            win.destroy()
            self.pantalla_multisintoma(sintomas_preseleccionados=s_idx)

        def _crear_rp():
            out_rp = crear_punto_restauracion("IndiServ_AutoDiagnostico")
            if out_rp.get("ok"):
                toast(self, "Consola UAC abierta para crear Punto de Restauración.", tipo="ok")
            else:
                toast(self, out_rp.get("error", "No se pudo iniciar la creación del punto."), tipo="err")

        boton(foot, "◈ Abrir en Matriz Multisíntoma", _ir_multisintoma, variante="primario", width=220, height=34, font=F_SMALL).pack(side="left", padx=(0, 6))
        boton(foot, "🛡️ Crear Punto Restauración", _crear_rp, variante="ambar", width=200, height=34, font=F_SMALL).pack(side="left", padx=(0, 6))
        boton(foot, "Cerrar", win.destroy, variante="neutro", width=95, height=34, font=F_SMALL).pack(side="right")

    def _tab_cpu_ram(self, tab, hw: dict):
        cont = ctk.CTkFrame(tab, fg_color="transparent")
        cont.pack(fill="both", expand=True, padx=6, pady=4)
        cont.grid_columnconfigure(0, weight=1, uniform="cr")
        cont.grid_columnconfigure(1, weight=1, uniform="cr")
        cont.grid_rowconfigure(0, weight=1)

        # ── COLUMNA IZQUIERDA: CPU CON SCROLL COMPLETO Y FLUIDO ───────────────
        c_cpu = tarjeta(cont)
        c_cpu.grid(row=0, column=0, padx=(0, 5), sticky="nsew")

        enc_cpu = ctk.CTkFrame(c_cpu, fg_color="transparent")
        enc_cpu.pack(fill="x", padx=12, pady=(10, 2))
        overline(enc_cpu, "Unidad Central de Procesamiento (CPU)", color=P["cian"]).pack(side="left")
        uso_cpu = self._num(hw.get("uso_cpu_total", 0))
        Badge(
            enc_cpu, f"{hw.get('nucleos_fisicos', '?')}C / {hw.get('nucleos', '?')}T",
            tipo="info"
        ).pack(side="right")

        ctk.CTkLabel(
            c_cpu, text=str(hw.get("nombre_cpu", "Procesador no identificado")),
            font=F_H3, text_color=P["texto"], anchor="w", wraplength=420
        ).pack(fill="x", padx=12, pady=(0, 4))

        body_cpu = ctk.CTkScrollableFrame(c_cpu, fg_color="transparent", corner_radius=0)
        body_cpu.pack(fill="both", expand=True, padx=6, pady=(0, 8))
        habilitar_scroll_fluido(body_cpu)

        # Panel estructurado de Telemetría de Silicio (cuadrícula + cachés + ISA)
        spec_grid = ctk.CTkFrame(body_cpu, fg_color="transparent")
        spec_grid.pack(fill="x", padx=6, pady=(2, 8))
        for col in range(4):
            spec_grid.grid_columnconfigure(col, weight=1, uniform="spec_cell")

        def _celda_silicio(parent, row, col, label, valor, color_val=P["texto"], colspan=1):
            cell = ctk.CTkFrame(
                parent, fg_color=P["surface"], corner_radius=7,
                border_width=1, border_color=P["borde"]
            )
            cell.grid(
                row=row, column=col, columnspan=colspan,
                padx=(0 if col == 0 else 2, 0 if col + colspan == 4 else 2),
                pady=2, sticky="nsew"
            )
            overline(cell, label).pack(anchor="w", padx=8, pady=(4, 0))
            ctk.CTkLabel(
                cell, text=str(valor or "N/D"), font=("Segoe UI Semibold", 11),
                text_color=color_val, anchor="w"
            ).pack(fill="x", padx=8, pady=(0, 4))

        _celda_silicio(spec_grid, 0, 0, "CODE NAME", hw.get("cpu_codename", "N/D"), P["cian"], colspan=2)
        _celda_silicio(spec_grid, 0, 2, "SOCKET", hw.get("cpu_socket", "N/D"), P["texto"])
        _celda_silicio(
            spec_grid, 0, 3, "TECH · TDP",
            f"{hw.get('cpu_tecnologia_nm', '?')} · {hw.get('cpu_tdp_max_w', '?')}",
            P["primario"],
        )

        f_actual_mhz = hw.get("frecuencia_actual_mhz")
        reloj_txt = f"{float(f_actual_mhz):.0f} MHz" if isinstance(f_actual_mhz, (int, float)) and f_actual_mhz > 0 else f"{hw.get('frecuencia_actual_ghz', '?')} GHz"
        bus_val = self._num(hw.get("cpu_bus_mhz"), 100.0)
        _celda_silicio(spec_grid, 1, 0, "RELOJ ACTUAL", reloj_txt, P["cian"])
        _celda_silicio(spec_grid, 1, 1, "MULTIPLICADOR", hw.get("cpu_multiplicador", "N/D"), P["texto"])
        _celda_silicio(spec_grid, 1, 2, "BUS · VCORE", f"{bus_val:.1f} MHz · {hw.get('cpu_voltaje_v', 'N/D')}", P["ambar"])
        _celda_silicio(
            spec_grid, 1, 3, "FAM / MOD / STEP",
            f"{hw.get('cpu_family', '?')} / {hw.get('cpu_model', '?')} / {hw.get('cpu_stepping', '?')}",
            P["texto_sec"],
        )

        _celda_silicio(
            spec_grid, 2, 0, "CACHÉS DEL SILICIO (L1 / L2 / L3)",
            f"L1: {hw.get('cpu_l1_cache', 'N/D')}    |    L2: {hw.get('cpu_l2_cache', 'N/D')}    |    L3: {hw.get('cpu_l3_cache', 'N/D')}",
            P["texto"], colspan=3,
        )
        virt_raw = hw.get("cpu_virtualizacion")
        virt_txt = "✔ Activa" if virt_raw is True else ("✖ Inactiva" if virt_raw is False else "N/D")
        virt_col = P["primario"] if virt_raw is True else (P["ambar"] if virt_raw is False else P["texto_dim"])
        _celda_silicio(spec_grid, 2, 3, "VT-x / AMD-V", virt_txt, virt_col)

        isa_lista = hw.get("cpu_isa_flags") or []
        isa_str = " · ".join(isa_lista) if isa_lista else "N/D"
        isa_bar = ctk.CTkFrame(
            spec_grid, fg_color=P["surface"], corner_radius=7,
            border_width=1, border_color=P["borde"]
        )
        isa_bar.grid(row=3, column=0, columnspan=4, pady=(2, 0), sticky="ew")
        overline(isa_bar, "INSTRUCCIONES SOPORTADAS (ISA)", color=P["cian"]).pack(anchor="w", padx=8, pady=(4, 0))
        ctk.CTkLabel(
            isa_bar, text=isa_str, font=F_CAPTION, text_color=P["texto_sec"],
            anchor="w", justify="left", wraplength=405
        ).pack(fill="x", padx=8, pady=(0, 5))

        BarraMetrica(
            body_cpu, "Carga Global de CPU", uso_cpu, f"{uso_cpu:.1f}%", warn=70, err=90
        ).pack(fill="x", padx=6, pady=(2, 8))

        overline(body_cpu, "Distribución por Hilo Lógico", color=P["cian"]).pack(anchor="w", padx=6, pady=(2, 4))
        box_cores = ctk.CTkFrame(
            body_cpu, fg_color=P["surface"], corner_radius=8,
            border_width=1, border_color=P["borde"]
        )
        box_cores.pack(fill="x", padx=6, pady=(0, 6))

        usos = [float(p or 0.0) for p in (hw.get("uso_por_nucleo", []) or [])]
        filas_cores = max(1, (len(usos) + 1) // 2)
        alto_canvas = max(96, filas_cores * 34 + 16)
        canvas_cores = tk.Canvas(
            box_cores, height=alto_canvas, bg=P["surface"], highlightthickness=0, bd=0
        )
        canvas_cores.pack(fill="x", padx=6, pady=6)

        def _dibujar_cores(event=None):
            w = max(320, event.width if event else canvas_cores.winfo_width())
            if w <= 1:
                w = 380
            canvas_cores.delete("all")
            pad_x, gap_x, row_h = 8, 16, 34
            col_w = max(110, (w - 2 * pad_x - gap_x) / 2.0)
            for idx, pct in enumerate(usos):
                col = idx % 2
                row = idx // 2
                x0 = pad_x + col * (col_w + gap_x)
                y0 = 8 + row * row_h
                pct_c = max(0.0, min(100.0, pct))
                fill_col = color_por_umbral(pct_c, warn=75, err=92)
                canvas_cores.create_text(
                    x0, y0, text=f"Core #{idx}", anchor="nw",
                    fill=P["texto_sec"], font=F_CAPTION
                )
                canvas_cores.create_text(
                    x0 + col_w, y0, text=f"{pct_c:.0f}%", anchor="ne",
                    fill=P["texto"], font=F_CAPTION
                )
                by = y0 + 17
                canvas_cores.create_rectangle(
                    x0, by, x0 + col_w, by + 6, fill=P["card_alt"], outline=""
                )
                fw = max(2.0, col_w * (pct_c / 100.0)) if pct_c > 0 else 0
                if fw > 0:
                    canvas_cores.create_rectangle(
                        x0, by, x0 + fw, by + 6, fill=fill_col, outline=""
                    )

        canvas_cores.bind("<Configure>", _dibujar_cores)
        _dibujar_cores()

        # ── COLUMNA DERECHA: RAM CON SCROLL COMPLETO Y FLUIDO ─────────────────
        c_ram = tarjeta(cont)
        c_ram.grid(row=0, column=1, padx=(5, 0), sticky="nsew")

        enc_ram = ctk.CTkFrame(c_ram, fg_color="transparent")
        enc_ram.pack(fill="x", padx=12, pady=(10, 2))
        overline(enc_ram, "Subsistema de Memoria Principal (RAM)", color=P["primario"]).pack(side="left")
        Badge(
            enc_ram,
            f"{hw.get('ram_tipo', 'DDR')} @ {hw.get('ram_velocidad_mhz', '?')} MHz",
            tipo="ok"
        ).pack(side="right")

        body_ram = ctk.CTkScrollableFrame(c_ram, fg_color="transparent", corner_radius=0)
        body_ram.pack(fill="both", expand=True, padx=6, pady=(4, 8))
        habilitar_scroll_fluido(body_ram)

        ram_grid = ctk.CTkFrame(body_ram, fg_color="transparent")
        ram_grid.pack(fill="x", padx=6, pady=(2, 8))
        for col in range(3):
            ram_grid.grid_columnconfigure(col, weight=1, uniform="ram_cell")

        def _celda_ram(col, label, valor, color_val=P["texto"]):
            cell = ctk.CTkFrame(
                ram_grid, fg_color=P["surface"], corner_radius=7,
                border_width=1, border_color=P["borde"]
            )
            cell.grid(
                row=0, column=col,
                padx=(0 if col == 0 else 2, 0 if col == 2 else 2),
                sticky="nsew"
            )
            overline(cell, label).pack(anchor="w", padx=8, pady=(4, 0))
            ctk.CTkLabel(
                cell, text=str(valor), font=("Segoe UI Semibold", 11),
                text_color=color_val, anchor="w"
            ).pack(fill="x", padx=8, pady=(0, 4))

        es_dual = (hw.get("ram_ranuras_ocupadas") or 0) >= 2
        _celda_ram(0, "CAPACIDAD TOTAL", hw.get("ram_total_mb", "?"), P["texto"])
        _celda_ram(1, "DISPONIBLE", hw.get("ram_disponible_mb", "?"), P["primario"])
        _celda_ram(
            2, "MODO DE CANAL",
            f"{hw.get('ram_canal_modo', 'Dual-Channel' if es_dual else 'Single-Channel')} ({hw.get('ram_ranuras_ocupadas', '?')} slot)",
            P["primario"] if es_dual else P["ambar"],
        )

        uso_ram = self._num(hw.get("ram_uso_pct", 0))
        BarraMetrica(
            body_ram, "Uso de Memoria Física", uso_ram, f"{uso_ram:.1f}%", warn=75, err=90
        ).pack(fill="x", padx=6, pady=(0, 10))

        overline(body_ram, "Módulos Físicos Detectados (SMBIOS)", color=P["primario"]).pack(anchor="w", padx=6, pady=(2, 4))
        box_ram = ctk.CTkFrame(
            body_ram, fg_color=P["surface"], corner_radius=8,
            border_width=1, border_color=P["borde"]
        )
        box_ram.pack(fill="x", padx=6, pady=(0, 6))

        modulos = hw.get("ram_modulos", []) or []
        if not modulos:
            ctk.CTkLabel(
                box_ram, text="Sin detalle individual de slots vía WMI.",
                font=F_SMALL, text_color=P["texto_dim"]
            ).pack(anchor="w", padx=10, pady=10)
        for i, m in enumerate(modulos, 1):
            item = ctk.CTkFrame(
                box_ram, fg_color=P["card_alt"], corner_radius=8,
                border_width=1, border_color=P["borde"]
            )
            item.pack(fill="x", padx=6, pady=5)
            f1 = ctk.CTkFrame(item, fg_color="transparent")
            f1.pack(fill="x", padx=10, pady=(6, 2))
            ctk.CTkLabel(
                f1, text=f"Slot #{i} · {m.get('ranura', 'DIMM')} ({m.get('formato', 'DIMM')})",
                font=F_H3, text_color=P["texto"]
            ).pack(side="left")
            Badge(f1, f"{m.get('capacidad_gb', '?')} GB", tipo="info").pack(side="right")
            v_mv = f" · {m['voltaje_mv'] / 1000:.2f} V" if m.get("voltaje_mv") else ""
            cfg_spd = m.get("velocidad_config_mhz", m.get("velocidad_mhz", "?"))
            ctk.CTkLabel(
                item,
                text=(
                    f"{m.get('fabricante', 'OEM')} · {m.get('tipo', '?')} @ {cfg_spd} MHz "
                    f"(Nominal: {m.get('velocidad_mhz', '?')} MHz{v_mv})\n"
                    f"Part Number: {m.get('part_number', 'N/D')} · Banco: {m.get('banco', 'N/A')}"
                ),
                font=F_CAPTION, text_color=P["texto_sec"], anchor="w", justify="left"
            ).pack(fill="x", padx=10, pady=(0, 6))

    def _tab_graficos(self, tab, hw: dict):
        gpus = hw.get("gpus", []) or []
        scroll = ctk.CTkScrollableFrame(tab, fg_color="transparent")
        scroll.pack(fill="both", expand=True, padx=6, pady=4)
        habilitar_scroll_fluido(scroll)

        if not gpus:
            c = tarjeta(scroll)
            c.pack(fill="x", padx=6, pady=6)
            Badge(c, "⚠ No se detectaron adaptadores gráficos dedicados/integrados", tipo="warn").pack(
                anchor="w", padx=14, pady=14
            )
            return

        for i, g in enumerate(gpus, 1):
            c = tarjeta(scroll)
            c.pack(fill="x", padx=6, pady=6)
            enc = ctk.CTkFrame(c, fg_color="transparent")
            enc.pack(fill="x", padx=14, pady=(12, 4))
            overline(enc, f"Adaptador Gráfico #{i}", color=P["cian"]).pack(side="left")
            vram = self._num(g.get("vram_mb", 0))
            Badge(
                enc, f"VRAM: {g.get('vram_mb', '?')} MB",
                tipo="ok" if vram >= 2048 else "info"
            ).pack(side="right")

            ctk.CTkLabel(
                c, text=str(g.get("nombre", "GPU Desconocida")),
                font=F_H2, text_color=P["texto"], anchor="w"
            ).pack(fill="x", padx=14, pady=(0, 6))

            self._fila_dato(c, "Procesador de Video", g.get("procesador", "N/A"))
            self._fila_dato(c, "Memoria Dedicada", f"{g.get('vram_mb', '?')} MB")
            self._fila_dato(
                c, "Versión de Driver", g.get("driver_version", "N/A"),
                ("WDDM Activo", "ok")
            )
            if g.get("resolucion") and g.get("resolucion") != "N/D":
                hz_txt = f" @ {g['refresh_hz']} Hz" if g.get("refresh_hz") else ""
                self._fila_dato(c, "Salida de Pantalla", f"{g['resolucion']}{hz_txt}")
            BarraMetrica(
                c, "Capacidad de VRAM (referencia 16 GB)",
                min(100.0, (vram / 16384.0) * 100.0 if vram > 0 else 25.0),
                f"{vram:.0f} MB", warn=101, err=101
            ).pack(fill="x", padx=14, pady=(6, 12))

    def _tab_discos(self, tab, hw: dict):
        fisicos = hw.get("discos_fisicos", []) or []
        partics = hw.get("particiones", []) or []

        cont = ctk.CTkFrame(tab, fg_color="transparent")
        cont.pack(fill="both", expand=True, padx=6, pady=4)
        cont.grid_columnconfigure(0, weight=2)
        cont.grid_columnconfigure(1, weight=3)
        cont.grid_rowconfigure(0, weight=1)

        c_fis = tarjeta(cont)
        c_fis.grid(row=0, column=0, padx=(0, 5), sticky="nsew")
        overline(c_fis, "Unidades Físicas Detectadas", color=P["cian"]).pack(
            anchor="w", padx=12, pady=(10, 6)
        )
        sf = ctk.CTkScrollableFrame(c_fis, fg_color=P["surface"], corner_radius=8)
        sf.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        habilitar_scroll_fluido(sf)

        smart_lista = (hw.get("smart_info") or {}).get("discos") or [] if isinstance(hw.get("smart_info"), dict) else []
        if not fisicos:
            ctk.CTkLabel(
                sf, text="Sin unidades reportadas vía WMI.", font=F_SMALL, text_color=P["texto_dim"]
            ).pack(anchor="w", padx=8, pady=8)
        for idx_d, d in enumerate(fisicos):
            tipo = str(d.get("tipo", "Disco"))
            es_ssd = "SSD" in tipo.upper() or "NVME" in tipo.upper()
            modelo_d = str(d.get("modelo", "Unidad"))
            # Emparejar telemetría S.M.A.R.T. real por nombre o índice
            sm_match = None
            for sm in smart_lista:
                if not isinstance(sm, dict):
                    continue
                if modelo_d.lower()[:12] in str(sm.get("modelo", "")).lower() or str(sm.get("modelo", "")).lower()[:12] in modelo_d.lower():
                    sm_match = sm
                    break
            if sm_match is None and idx_d < len(smart_lista) and isinstance(smart_lista[idx_d], dict):
                sm_match = smart_lista[idx_d]

            item = ctk.CTkFrame(
                sf, fg_color=P["card_alt"], corner_radius=8,
                border_width=1, border_color=P["borde"]
            )
            item.pack(fill="x", padx=4, pady=4)
            f1 = ctk.CTkFrame(item, fg_color="transparent")
            f1.pack(fill="x", padx=10, pady=(8, 2))
            ctk.CTkLabel(f1, text=modelo_d, font=F_H3, text_color=P["texto"]).pack(side="left")
            Badge(f1, tipo, tipo="ok" if es_ssd else "warn").pack(side="right")
            ctk.CTkLabel(
                item,
                text=f"Interfaz: {d.get('interfaz', '?')}   ·   Capacidad: {d.get('capacidad_gb', '?')} GB",
                font=F_CAPTION, text_color=P["texto_sec"], anchor="w"
            ).pack(fill="x", padx=10, pady=(0, 3 if sm_match else 8))
            if sm_match:
                salud_s = str(sm_match.get("salud") or "Healthy")
                partes_sm = [f"S.M.A.R.T.: {salud_s}"]
                if sm_match.get("vida_restante_pct") is not None:
                    partes_sm.append(f"Vida útil: {sm_match['vida_restante_pct']}%")
                if sm_match.get("temp_c") is not None:
                    partes_sm.append(f"Temp: {sm_match['temp_c']}°C")
                if sm_match.get("horas") is not None:
                    partes_sm.append(f"Uso: {sm_match['horas']} h")
                if int(sm_match.get("errores_io") or 0) > 0:
                    partes_sm.append(f"Errores I/O: {sm_match['errores_io']}")
                col_sm = P["rojo"] if (salud_s.lower() == "unhealthy" or sm_match.get("predict_fail")) else (
                    P["ambar"] if (salud_s.lower() == "warning" or int(sm_match.get("errores_io") or 0) > 0) else P["primario"]
                )
                ctk.CTkLabel(
                    item, text=" · ".join(partes_sm),
                    font=F_CAPTION, text_color=col_sm, anchor="w", wraplength=320, justify="left"
                ).pack(fill="x", padx=10, pady=(0, 8))

        c_par = tarjeta(cont)
        c_par.grid(row=0, column=1, padx=(5, 0), sticky="nsew")
        overline(c_par, "Particiones Lógicas y Nivel de Ocupación", color=P["primario"]).pack(
            anchor="w", padx=12, pady=(10, 6)
        )
        sp = ctk.CTkScrollableFrame(c_par, fg_color=P["surface"], corner_radius=8)
        sp.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        habilitar_scroll_fluido(sp)

        if not partics:
            ctk.CTkLabel(sp, text="No se detectaron particiones.", font=F_SMALL).pack(padx=8, pady=8)
        for p in partics:
            uso = float(p.get("uso_pct", 0) or 0)
            niv = nivel_por_umbral(uso, warn=80, err=90)
            txt_estado = "SATURADO (≥90%)" if uso >= 90 else ("Carga Alta" if uso >= 80 else "Saludable")
            item = ctk.CTkFrame(
                sp, fg_color=P["card_alt"], corner_radius=8,
                border_width=1, border_color=P["borde"]
            )
            item.pack(fill="x", padx=4, pady=5)
            top_p = ctk.CTkFrame(item, fg_color="transparent")
            top_p.pack(fill="x", padx=10, pady=(8, 2))
            ctk.CTkLabel(
                top_p,
                text=f"Volumen {p.get('letra', '?')}  ({p.get('fs', 'NTFS')})",
                font=F_H3, text_color=P["texto"]
            ).pack(side="left")
            Badge(top_p, txt_estado, tipo=niv).pack(side="right")

            BarraMetrica(
                item,
                f"Usado: {p.get('usado_gb', 0)} GB de {p.get('total_gb', 0)} GB",
                uso,
                f"Libre: {p.get('libre_gb', 0)} GB ({uso:.1f}%)",
                warn=80, err=90
            ).pack(fill="x", padx=10, pady=(2, 8))

    def _tab_red(self, tab, hw: dict):
        scroll = ctk.CTkScrollableFrame(tab, fg_color="transparent")
        scroll.pack(fill="both", expand=True)

        adaptador = str(hw.get("adaptador_activo", "Ninguno"))
        ip = str(hw.get("ip_local", "N/A"))
        lat = str(hw.get("latencia_ms", "N/A"))
        lat_ms = self._num(lat, default=-1.0)
        conectado = adaptador not in ("", "Ninguno") and not lat.upper().startswith("N/A")

        kpis = ctk.CTkFrame(scroll, fg_color="transparent")
        kpis.pack(fill="x", padx=8, pady=(6, 8))
        for c in range(3):
            kpis.grid_columnconfigure(c, weight=1, uniform="red")

        TarjetaMetrica(
            kpis, "ADAPTADOR DE RED ACTIVO", adaptador,
            "Interfaz principal de salida",
            color=P["primario"] if conectado else P["rojo"]
        ).grid(row=0, column=0, padx=4, sticky="nsew")

        TarjetaMetrica(
            kpis, "DIRECCIÓN IPv4 LOCAL", ip,
            "Asignación de pila TCP/IP",
            color=P["cian"]
        ).grid(row=0, column=1, padx=4, sticky="nsew")

        TarjetaMetrica(
            kpis, "LATENCIA DNS (PING)", lat,
            "Óptima (<60 ms)" if 0 <= lat_ms < 60 else ("Elevada" if lat_ms >= 60 else "Sin respuesta ICMP"),
            color=P["primario"] if 0 <= lat_ms < 100 else P["ambar"]
        ).grid(row=0, column=2, padx=4, sticky="nsew")

        card = tarjeta(scroll)
        card.pack(fill="x", padx=12, pady=4)
        overline(card, "Diagnóstico Rápido de Conectividad y Entorno", color=P["cian"]).pack(
            anchor="w", padx=14, pady=(12, 6)
        )
        self._fila_dato(
            card, "Estado de Enlace",
            "Conectado y con salida DNS" if conectado else "Enlace limitado o sin respuesta",
            ("ONLINE" if conectado else "REVISAR", "ok" if conectado else "warn")
        )
        self._fila_dato(card, "Sistema Operativo", f"{hw.get('so', '?')} (Build {hw.get('so_build', '?')})")
        self._fila_dato(card, "Tiempo Activo (Uptime)", hw.get("uptime", "?"))

        if lat_ms >= 0:
            calidad = max(5.0, min(100.0, 100.0 - (lat_ms / 2.5)))
            BarraMetrica(
                card, "Calidad de Respuesta de Red",
                calidad, f"{lat} (índice {calidad:.0f}/100)", warn=101, err=101
            ).pack(fill="x", padx=14, pady=(10, 8))

        fila_acc = ctk.CTkFrame(card, fg_color="transparent")
        fila_acc.pack(fill="x", padx=14, pady=(6, 10))
        boton(
            fila_acc, "🌐 Diagnosticar Red en Árbol (Rama #8)",
            lambda: self.seleccionar_sintoma(7),
            variante="azul", width=260, height=32, font=F_SMALL
        ).pack(side="left", padx=(0, 8))
        boton(
            fila_acc, "🗺️ Ver Panel I/O en Mapa 2D",
            lambda: self._abrir_mapa_desde_vista("Adaptador de Red", self.pantalla_dashboard),
            variante="neutro", width=220, height=32, font=F_SMALL
        ).pack(side="left", padx=(0, 8))

        # Diagnóstico profundo Wi-Fi & Comparador DNS (F)
        wnet = hw.get("wifi_dns") if isinstance(hw.get("wifi_dns"), dict) else {}
        if wnet.get("ok"):
            box_wf = ctk.CTkFrame(
                card, fg_color=P["surface"], corner_radius=10, border_width=1, border_color=P["borde"]
            )
            box_wf.pack(fill="x", padx=14, pady=(2, 8))
            overline(box_wf, "📶 Análisis Wi-Fi y Comparador DNS (Sistema vs 1.1.1.1 / 8.8.8.8)", color=P["primario"]).pack(
                anchor="w", padx=12, pady=(8, 3)
            )
            wf = wnet.get("wifi") if isinstance(wnet.get("wifi"), dict) else {}
            if wf.get("conectado"):
                sig = wf.get("senal_pct")
                sig_txt = f"{sig}% ({'Excelente' if sig and sig >= 75 else ('Media' if sig and sig >= 50 else 'Débil')})" if sig is not None else "N/D"
                wf_line = (
                    f"Wi-Fi: {wf.get('ssid') or 'Activo'}  ·  Señal: {sig_txt}"
                    + (f"  ·  Radio: {wf['radio']}" if wf.get("radio") else "")
                    + (f"  ·  Canal: {wf['canal']}" if wf.get("canal") else "")
                    + (f"  ·  Enlace Rx: {wf['vel_rx_mbps']} Mbps" if wf.get("vel_rx_mbps") else "")
                )
            else:
                wf_line = "Wi-Fi: No conectado (enlace por Ethernet o interfaz inalámbrica inactiva)."
            dns_sys = f"{wnet['dns_sistema_ms']} ms" if wnet.get("dns_sistema_ms") is not None else "N/D"
            dns_cf = f"{wnet['dns_cloudflare_ms']} ms" if wnet.get("dns_cloudflare_ms") is not None else "N/D"
            dns_gg = f"{wnet['dns_google_ms']} ms" if wnet.get("dns_google_ms") is not None else "N/D"
            dns_line = (
                f"DNS → Sistema: {dns_sys}  ·  Cloudflare 1.1.1.1: {dns_cf}  ·  Google 8.8.8.8: {dns_gg}  ·  "
                f"Sugerido: {wnet.get('recomendacion_dns', 'Actual')}"
            )
            ctk.CTkLabel(
                box_wf, text=wf_line + "\n" + dns_line,
                font=F_CAPTION, text_color=P["texto_sec"], anchor="w", justify="left", wraplength=760
            ).pack(fill="x", padx=12, pady=(0, 8))

        # Test de Velocidad de Internet estilo Ookla (Velocímetro en vivo + multi-flujo)
        box_net = ctk.CTkFrame(
            card, fg_color=P["card_alt"], corner_radius=12, border_width=1, border_color=P["borde"]
        )
        box_net.pack(fill="x", padx=14, pady=(4, 14))

        hdr_net = ctk.CTkFrame(box_net, fg_color="transparent")
        hdr_net.pack(fill="x", padx=14, pady=(10, 4))
        overline(hdr_net, "⚡ SPEEDTEST DE INTERNET · MOTOR MULTI-FLUJO (ESTILO OOKLA)", color=P["cian"]).pack(
            side="left", fill="x", expand=True
        )
        lbl_net_srv = ctk.CTkLabel(
            hdr_net, text="Servidor: Cloudflare Edge", font=F_CAPTION, text_color=P["texto_dim"]
        )
        lbl_net_srv.pack(side="right")

        # Fila superior de 4 KPIs tipo Ookla (Ping, Jitter, Bajada, Subida)
        kpi_net = ctk.CTkFrame(box_net, fg_color="transparent")
        kpi_net.pack(fill="x", padx=14, pady=(2, 6))
        for col_i in range(4):
            kpi_net.grid_columnconfigure(col_i, weight=1, uniform="netkpi")

        def _mk_net_kpi(col_idx: int, titulo: str, color: str):
            f = ctk.CTkFrame(kpi_net, fg_color=P["surface"], corner_radius=8, border_width=1, border_color=P["borde"])
            f.grid(row=0, column=col_idx, padx=3, sticky="ew")
            ctk.CTkLabel(f, text=titulo, font=("Segoe UI", 9, "bold"), text_color=color).pack(pady=(5, 0))
            val = ctk.CTkLabel(f, text="—", font=("Consolas", 14, "bold"), text_color=P["texto"])
            val.pack(pady=(0, 5))
            return val

        lbl_kpi_ping = _mk_net_kpi(0, "PING (ms)", P["ambar"])
        lbl_kpi_jit = _mk_net_kpi(1, "JITTER (ms)", P["texto_sec"])
        lbl_kpi_dl = _mk_net_kpi(2, "↓ BAJADA (Mbps)", P["cian"])
        lbl_kpi_ul = _mk_net_kpi(3, "↑ SUBIDA (Mbps)", P["violeta"])

        # Velocímetro semicircular estilo Ookla (escala logarítmica 0..1000 Mbps)
        body_net = ctk.CTkFrame(box_net, fg_color="transparent")
        body_net.pack(fill="x", padx=14, pady=(2, 8))

        canvas_w, canvas_h = 330, 195
        cv_gauge = tk.Canvas(
            body_net, width=canvas_w, height=canvas_h,
            bg=P["card_alt"], highlightthickness=0, bd=0
        )
        cv_gauge.pack(side="left", padx=(4, 14))

        _OOKLA_TICKS = [0, 5, 10, 25, 50, 100, 250, 500, 1000]

        def _mbps_to_frac(mbps: float) -> float:
            v = max(0.0, float(mbps or 0.0))
            if v <= 0.0:
                return 0.0
            for idx in range(len(_OOKLA_TICKS) - 1):
                lo, hi = _OOKLA_TICKS[idx], _OOKLA_TICKS[idx + 1]
                if v <= hi:
                    seg = (v - lo) / max(1e-6, hi - lo)
                    return (idx + seg) / (len(_OOKLA_TICKS) - 1)
            return 1.0

        def _draw_ookla_gauge(mbps: float = 0.0, phase: str = "idle", subtext: str = "LISTO PARA MEDIR"):
            if not cv_gauge.winfo_exists():
                return
            cv_gauge.delete("all")
            cx, cy, r = canvas_w // 2, 132, 92
            start_deg = 210.0
            sweep_deg = 240.0

            # Arco base (pista gris oscura)
            cv_gauge.create_arc(
                cx - r, cy - r, cx + r, cy + r,
                start=start_deg, extent=-sweep_deg,
                style=tk.ARC, outline="#1e293b", width=14
            )

            frac = _mbps_to_frac(mbps)
            if phase == "download":
                arc_col = "#06b6d4"
            elif phase == "upload":
                arc_col = "#a855f7"
            elif phase == "done":
                arc_col = "#10b981"
            else:
                arc_col = "#38bdf8"

            if frac > 0.004:
                cv_gauge.create_arc(
                    cx - r, cy - r, cx + r, cy + r,
                    start=start_deg, extent=-sweep_deg * frac,
                    style=tk.ARC, outline=arc_col, width=14
                )

            # Marcas y etiquetas logarítmicas estilo Ookla
            for idx, tv in enumerate(_OOKLA_TICKS):
                tf = idx / (len(_OOKLA_TICKS) - 1)
                ang_rad = math.radians(start_deg - sweep_deg * tf)
                x_lbl = cx + (r + 22) * math.cos(ang_rad)
                y_lbl = cy - (r + 22) * math.sin(ang_rad)
                cv_gauge.create_text(
                    x_lbl, y_lbl, text=str(tv),
                    fill="#94a3b8", font=("Consolas", 8, "bold")
                )

            # Aguja dinámica
            needle_rad = math.radians(start_deg - sweep_deg * frac)
            nx = cx + (r - 16) * math.cos(needle_rad)
            ny = cy - (r - 16) * math.sin(needle_rad)
            cv_gauge.create_line(cx, cy, nx, ny, fill=arc_col, width=3, capstyle=tk.ROUND)
            cv_gauge.create_oval(cx - 5, cy - 5, cx + 5, cy + 5, fill="#f8fafc", outline=arc_col, width=2)

            # Lectura digital central
            cv_gauge.create_text(
                cx, cy + 28,
                text=f"{mbps:.1f}" if mbps >= 100 else f"{mbps:.2f}",
                fill="#f8fafc", font=("Consolas", 22, "bold")
            )
            cv_gauge.create_text(cx, cy + 48, text="Mbps", fill="#94a3b8", font=("Segoe UI", 9, "bold"))
            cv_gauge.create_text(cx, cy - 36, text=subtext, fill=arc_col, font=("Segoe UI", 8, "bold"))

        _draw_ookla_gauge(0.0, "idle", "PULSA GO PARA MEDIR")

        # Panel lateral derecho: botón GO/Detener + estado y diagnóstico
        side_net = ctk.CTkFrame(body_net, fg_color="transparent")
        side_net.pack(side="left", fill="both", expand=True, pady=(8, 4))

        lbl_net_res = ctk.CTkLabel(
            side_net,
            text="Mide tu velocidad real con 8 flujos de bajada y 4 de subida en paralelo (100% en memoria).",
            font=F_CAPTION, text_color=P["texto_sec"], anchor="w", justify="left", wraplength=340
        )
        lbl_net_res.pack(fill="x", pady=(4, 12))

        cancel_ref: list[threading.Event | None] = [None]

        def _correr_speedtest():
            if cancel_ref[0] is not None:
                cancel_ref[0].set()
                cancel_ref[0] = None
                btn_net.configure(text="▶  GO · MEDIR INTERNET")
                lbl_net_res.configure(text="Prueba cancelada por el usuario.", text_color=P["texto_sec"])
                _draw_ookla_gauge(0.0, "idle", "CANCELADO")
                return

            ev = threading.Event()
            cancel_ref[0] = ev
            btn_net.configure(text="■  DETENER TEST")
            lbl_kpi_ping.configure(text="…")
            lbl_kpi_jit.configure(text="…")
            lbl_kpi_dl.configure(text="…")
            lbl_kpi_ul.configure(text="…")
            lbl_net_res.configure(text="Conectando con el nodo más cercano…", text_color=P["cian"])
            _draw_ookla_gauge(0.0, "ping", "MIDIENDO PING…")

            def _on_prog(msg: str):
                self._post_ui(lambda m=msg: lbl_net_res.winfo_exists() and lbl_net_res.configure(text=m, text_color=P["cian"]))

            def _on_sample(s: dict):
                def _upd():
                    if not cv_gauge.winfo_exists():
                        return
                    ph = s.get("phase", "idle")
                    val = float(s.get("mbps") or 0.0)
                    if s.get("ping_ms"):
                        lbl_kpi_ping.configure(text=f"{s['ping_ms']}")
                    if s.get("jitter_ms") is not None and ph != "ping":
                        lbl_kpi_jit.configure(text=f"{s['jitter_ms']}")
                    if s.get("server"):
                        isp_txt = f" · {s['isp']}" if s.get("isp") else ""
                        lbl_net_srv.configure(text=f"{s['server']}{isp_txt}")
                    if ph == "download":
                        lbl_kpi_dl.configure(text=f"{val:.1f}")
                        _draw_ookla_gauge(val, "download", "↓ MIDIENDO BAJADA")
                    elif ph == "upload":
                        if s.get("download_mbps"):
                            lbl_kpi_dl.configure(text=f"{s['download_mbps']}")
                        lbl_kpi_ul.configure(text=f"{val:.1f}")
                        _draw_ookla_gauge(val, "upload", "↑ MIDIENDO SUBIDA")
                    elif ph == "ping":
                        _draw_ookla_gauge(0.0, "ping", "MIDIENDO LATENCIA")
                self._post_ui(_upd)

            def _bg():
                res = benchmark_internet_rapido(on_progreso=_on_prog, on_sample=_on_sample, cancel_event=ev)

                def _apply():
                    cancel_ref[0] = None
                    if not lbl_net_res.winfo_exists():
                        return
                    btn_net.configure(text="▶  GO · MEDIR DE NUEVO")
                    if res.get("aborted"):
                        return
                    if res.get("ok"):
                        lbl_kpi_ping.configure(text=f"{res['ping_ms']}")
                        lbl_kpi_jit.configure(text=f"{res['jitter_ms']}")
                        lbl_kpi_dl.configure(text=f"{res['download_mbps']}")
                        lbl_kpi_ul.configure(text=f"{res['upload_mbps']}")
                        _draw_ookla_gauge(float(res["download_mbps"]), "done", "✔ TEST COMPLETADO")
                        lbl_net_res.configure(
                            text=(
                                f"✔ {res['perfil']}\n"
                                f"Pérdida de paquetes: {res['loss_pct']}%  ·  "
                                f"Bajada: {res['download_mbps']} Mbps  ·  Subida: {res['upload_mbps']} Mbps"
                            ),
                            text_color=P["primario"] if res.get("nivel") == "ok" else P["ambar"],
                        )
                    else:
                        _draw_ookla_gauge(0.0, "idle", "ERROR DE RED")
                        lbl_net_res.configure(
                            text=f"✖ {res.get('error') or 'No se pudo completar el test de internet.'}",
                            text_color=P["rojo"],
                        )

                self._post_ui(_apply)

            threading.Thread(target=_bg, daemon=True).start()

        btn_net = boton(
            side_net, "▶  GO · MEDIR INTERNET", _correr_speedtest,
            variante="primario", width=210, height=38, font=F_SMALL
        )
        btn_net.pack(anchor="w")

    def _tab_inicio_respaldo(self, tab, hw: dict):
        """Pestaña dedicada: Puntos de Restauración (Opción + Recomendación) y Gestor de Arranque."""
        scroll = ctk.CTkScrollableFrame(tab, fg_color="transparent")
        scroll.pack(fill="both", expand=True, padx=6, pady=4)
        habilitar_scroll_fluido(scroll)

        # ── 1. PUNTOS DE RESTAURACIÓN WINDOWS (OPCIÓN + RECOMENDACIÓN) ────────
        card_rp = tarjeta(scroll)
        card_rp.pack(fill="x", padx=6, pady=(4, 10))
        hdr_rp = ctk.CTkFrame(card_rp, fg_color="transparent")
        hdr_rp.pack(fill="x", padx=14, pady=(10, 4))
        overline(hdr_rp, "🛡️ Puntos de Restauración Windows (Opción Manual + Recomendación)", color=P["cian"]).pack(
            side="left", fill="x", expand=True
        )
        badge_rp = Badge(hdr_rp, "Consultando…", tipo="info")
        badge_rp.pack(side="right")

        lbl_rp_rec = ctk.CTkLabel(
            card_rp, text="", font=F_SMALL, text_color=P["texto_sec"],
            anchor="w", justify="left", wraplength=780
        )
        lbl_rp_rec.pack(fill="x", padx=14, pady=(2, 6))

        box_rp_list = ctk.CTkFrame(
            card_rp, fg_color=P["surface"], corner_radius=8, border_width=1, border_color=P["borde"]
        )
        box_rp_list.pack(fill="x", padx=14, pady=(0, 8))

        def _render_rp(data_rp: dict):
            if not box_rp_list.winfo_exists():
                return
            for w in box_rp_list.winfo_children():
                w.destroy()
            if not data_rp.get("ok"):
                badge_rp.set("NO DISPONIBLE", tipo="neutro")
                lbl_rp_rec.configure(text=data_rp.get("error", "Solo disponible en Windows."), text_color=P["texto_dim"])
                return
            activa = bool(data_rp.get("proteccion_activa"))
            alerta = bool(data_rp.get("alerta_sin_reciente"))
            if not activa:
                badge_rp.set("PROTECCIÓN APAGADA", tipo="err")
                lbl_rp_rec.configure(text=f"⚠ {data_rp.get('recomendacion', '')}", text_color=P["rojo"])
            elif alerta:
                badge_rp.set("SIN RESPALDO RECIENTE", tipo="warn")
                lbl_rp_rec.configure(text=f"💡 Recomendación: {data_rp.get('recomendacion', '')}", text_color=P["ambar"])
            else:
                badge_rp.set(f"{data_rp.get('total', 0)} PUNTO(S) OK", tipo="ok")
                lbl_rp_rec.configure(text=f"✔ {data_rp.get('recomendacion', '')}", text_color=P["primario"])

            pts = data_rp.get("puntos") or []
            if not pts:
                ctk.CTkLabel(
                    box_rp_list,
                    text="No hay puntos de restauración listados aún (o se requiere crear el primero con UAC).",
                    font=F_CAPTION, text_color=P["texto_dim"], anchor="w"
                ).pack(fill="x", padx=10, pady=8)
            else:
                for p in pts[:6]:
                    row_p = ctk.CTkFrame(box_rp_list, fg_color=P["card_alt"], corner_radius=6)
                    row_p.pack(fill="x", padx=6, pady=3)
                    dias_p = p.get("dias_antiguedad")
                    ant_txt = f"hace {dias_p} d" if dias_p is not None else ""
                    ctk.CTkLabel(
                        row_p,
                        text=f"#{p.get('secuencia', '?')} · {p.get('descripcion', 'Punto')}  ({p.get('tipo', 'Sistema')})",
                        font=F_SMALL, text_color=P["texto"], anchor="w"
                    ).pack(side="left", padx=8, pady=5)
                    ctk.CTkLabel(
                        row_p,
                        text=f"{p.get('fecha', '')} {ant_txt}".strip(),
                        font=F_CAPTION, text_color=P["cian"], anchor="e"
                    ).pack(side="right", padx=8, pady=5)

        def _refrescar_rp():
            badge_rp.set("Actualizando…", tipo="info")

            def _bg():
                d_new = consultar_puntos_restauracion()
                hw["puntos_restauracion"] = d_new
                self._post_ui(lambda d=d_new: _render_rp(d))

            threading.Thread(target=_bg, daemon=True).start()

        def _accion_crear_rp():
            out = crear_punto_restauracion("IndiServ_Manual")
            if out.get("ok"):
                toast(self, "Consola elevada abierta para crear Punto de Restauración. Luego pulsa Actualizar.", tipo="ok")
            else:
                toast(self, out.get("error", "No se pudo crear el punto."), tipo="err")

        def _accion_habilitar_rp():
            out = habilitar_proteccion_sistema()
            if out.get("ok"):
                toast(self, "Consola elevada abierta para activar Protección del Sistema en C:.", tipo="ok")
            else:
                toast(self, out.get("error", "No se pudo activar la protección."), tipo="err")

        def _accion_abrir_rstrui():
            out = abrir_restaurar_sistema_windows()
            if not out.get("ok"):
                toast(self, out.get("error", "No se pudo abrir rstrui.exe."), tipo="err")

        btn_rp_row = ctk.CTkFrame(card_rp, fg_color="transparent")
        btn_rp_row.pack(fill="x", padx=14, pady=(0, 12))
        boton(btn_rp_row, "🛡️ Crear Punto Ahora (UAC)", _accion_crear_rp, variante="primario", width=205, height=34, font=F_SMALL).pack(side="left", padx=(0, 6))
        boton(btn_rp_row, "⚙️ Activar Protección C:", _accion_habilitar_rp, variante="azul", width=185, height=34, font=F_SMALL).pack(side="left", padx=(0, 6))
        boton(btn_rp_row, "↺ Restaurar Sistema (Windows)", _accion_abrir_rstrui, variante="ambar", width=215, height=34, font=F_SMALL).pack(side="left", padx=(0, 6))
        boton(btn_rp_row, "⟳ Actualizar", _refrescar_rp, variante="neutro", width=105, height=34, font=F_SMALL).pack(side="right")

        _render_rp(hw.get("puntos_restauracion") if isinstance(hw.get("puntos_restauracion"), dict) else {"ok": False})

        # ── 2. GESTOR DE APLICACIONES DE ARRANQUE (MITRE T1547.001 + STARTUPAPPROVED)
        card_arr = tarjeta(scroll)
        card_arr.pack(fill="x", padx=6, pady=(0, 12))
        hdr_arr = ctk.CTkFrame(card_arr, fg_color="transparent")
        hdr_arr.pack(fill="x", padx=14, pady=(10, 4))
        overline(hdr_arr, "🚀 Aplicaciones de Arranque (Control Seguro + Auditoría Firma Digital)", color=P["primario"]).pack(
            side="left", fill="x", expand=True
        )
        badge_arr_cnt = Badge(hdr_arr, "0 activas", tipo="info")
        badge_arr_cnt.pack(side="right")
        badge_arr_risk = Badge(hdr_arr, "0 sospechosas", tipo="ok")
        badge_arr_risk.pack(side="right", padx=(0, 6))

        ctk.CTkLabel(
            card_arr,
            text=(
                "Desactivar un programa usa el interruptor oficial de Windows (StartupApproved) sin borrar sus archivos. "
                "Los programas marcados como 'Sistema' muestran confirmación extra antes de apagarse."
            ),
            font=F_CAPTION, text_color=P["texto_sec"], anchor="w", justify="left", wraplength=780
        ).pack(fill="x", padx=14, pady=(0, 6))

        bar_arr = ctk.CTkFrame(card_arr, fg_color="transparent")
        bar_arr.pack(fill="x", padx=14, pady=(0, 6))
        entry_arr_q = entrada(bar_arr, "Filtrar por nombre, editor o origen (ej. Steam, Edge, HKCU, sospechoso)…", height=32)
        entry_arr_q.pack(side="left", fill="x", expand=True, padx=(0, 8))

        box_arr_list = ctk.CTkFrame(
            card_arr, fg_color=P["surface"], corner_radius=8, border_width=1, border_color=P["borde"]
        )
        box_arr_list.pack(fill="x", padx=14, pady=(0, 12))

        arr_state: dict = {
            "data": hw.get("arranque_resumen") if isinstance(hw.get("arranque_resumen"), dict) else {"ok": False, "items": []}
        }

        def _toggle_app_arranque(item_app: dict):
            hab_actual = bool(item_app.get("habilitada"))
            nuevo_estado = not hab_actual
            if not nuevo_estado and item_app.get("protegido_sistema"):
                ok_conf = _msgbox.askyesno(
                    "Aplicación Crítica de Sistema",
                    f"«{item_app.get('nombre')}» ({item_app.get('publicador')}) está marcada como componente sensible "
                    "(seguridad, audio, gráficos o panel táctil).\n\n"
                    "Desactivarla puede afectar funciones básicas de Windows.\n"
                    "¿Seguro que deseas deshabilitarla al inicio?",
                    default="no",
                    parent=self,
                )
                if not ok_conf:
                    return
            if item_app.get("requiere_uac"):
                ok_uac = _msgbox.askyesno(
                    "Permiso de Administrador (UAC)",
                    f"«{item_app.get('nombre')}» pertenece a {item_app.get('origen')}.\n\n"
                    "Windows solicitará permiso de Administrador (UAC) para actualizar su estado sin borrar el programa.\n"
                    "¿Deseas continuar?",
                    default="yes",
                    parent=self,
                )
                if not ok_uac:
                    return

            def _bg_tog():
                r_tog = cambiar_estado_arranque(item_app, nuevo_estado)

                def _done_tog():
                    if r_tog.get("ok"):
                        accion_txt = "habilitada" if nuevo_estado else "deshabilitada"
                        if r_tog.get("elevado"):
                            toast(self, f"Solicitud UAC enviada para dejar «{item_app['nombre']}» {accion_txt}. Actualizando…", tipo="ok")
                            self.after(2200, _reescanear_arranque)
                        else:
                            item_app["habilitada"] = nuevo_estado
                            arr_state["data"]["habilitadas"] = sum(1 for x in arr_state["data"].get("items", []) if x.get("habilitada"))
                            arr_state["data"]["sospechosas"] = sum(
                                1 for x in arr_state["data"].get("items", [])
                                if x.get("nivel_riesgo") == "sospechoso" and x.get("habilitada")
                            )
                            _render_arranque()
                            toast(self, f"✔ «{item_app['nombre']}» {accion_txt} en el arranque de Windows.", tipo="ok")
                    else:
                        toast(self, f"✖ {r_tog.get('error', 'No se pudo cambiar el estado.')}", tipo="err")

                self._post_ui(_done_tog)

            threading.Thread(target=_bg_tog, daemon=True).start()

        def _render_arranque(*_):
            if not box_arr_list.winfo_exists():
                return
            for w in box_arr_list.winfo_children():
                w.destroy()
            data_a = arr_state["data"] or {}
            items_all = data_a.get("items") or []
            hab_n = int(data_a.get("habilitadas") or 0)
            sosp_n = int(data_a.get("sospechosas") or 0)

            badge_arr_cnt.set(f"{hab_n} / {len(items_all)} activas", tipo="warn" if hab_n > 8 else "info")
            badge_arr_risk.set(
                f"🚨 {sosp_n} sospechosa(s)" if sosp_n > 0 else "✔ 0 sospechosas",
                tipo="err" if sosp_n > 0 else "ok",
            )

            if not data_a.get("ok") and not items_all:
                ctk.CTkLabel(
                    box_arr_list, text=data_a.get("error", "Sin entradas de arranque detectadas."),
                    font=F_SMALL, text_color=P["texto_dim"], anchor="w"
                ).pack(fill="x", padx=10, pady=10)
                return

            q = (entry_arr_q.get() or "").strip().lower()
            filtrados = [
                it for it in items_all
                if not q or q in (
                    f"{it.get('nombre', '')} {it.get('publicador', '')} {it.get('origen', '')} "
                    f"{it.get('nivel_riesgo', '')} {it.get('comando', '')}"
                ).lower()
            ]
            if not filtrados:
                ctk.CTkLabel(
                    box_arr_list, text="Ninguna aplicación coincide con el filtro actual.",
                    font=F_CAPTION, text_color=P["texto_dim"], anchor="w"
                ).pack(fill="x", padx=10, pady=10)
                return

            for it in filtrados[:35]:
                hab = bool(it.get("habilitada"))
                riesgo = str(it.get("nivel_riesgo") or "seguro")
                b_col = P["rojo"] if riesgo == "sospechoso" else (P["ambar"] if riesgo == "atencion" else P["borde"])
                fila = ctk.CTkFrame(
                    box_arr_list, fg_color=P["card_alt"], corner_radius=8, border_width=1, border_color=b_col
                )
                fila.pack(fill="x", padx=6, pady=4)

                izq_f = ctk.CTkFrame(fila, fg_color="transparent")
                izq_f.pack(side="left", fill="x", expand=True, padx=10, pady=6)

                top_l = ctk.CTkFrame(izq_f, fg_color="transparent")
                top_l.pack(fill="x")
                ctk.CTkLabel(
                    top_l,
                    text=f"{'● ' if hab else '○ '}{it.get('nombre', 'App')}",
                    font=F_H3,
                    text_color=P["texto"] if hab else P["texto_dim"],
                    anchor="w",
                ).pack(side="left")

                if riesgo == "sospechoso":
                    Badge(top_l, "🚨 SOSPECHOSO (T1547)", tipo="err").pack(side="left", padx=(8, 0))
                elif riesgo == "atencion":
                    Badge(top_l, "⚠ SIN FIRMA", tipo="warn").pack(side="left", padx=(8, 0))
                else:
                    Badge(top_l, "✔ FIRMADO", tipo="ok").pack(side="left", padx=(8, 0))

                if it.get("protegido_sistema"):
                    Badge(top_l, "🛡️ SISTEMA", tipo="info").pack(side="left", padx=(6, 0))

                sub_txt = (
                    f"{it.get('origen', '')}  ·  Editor: {it.get('publicador', 'Desconocido')}\n"
                    f"{str(it.get('motivo_riesgo') or '')}  ·  {str(it.get('comando') or '')[:95]}"
                )
                ctk.CTkLabel(
                    izq_f, text=sub_txt, font=F_CAPTION,
                    text_color=P["rojo"] if riesgo == "sospechoso" else P["texto_sec"],
                    anchor="w", justify="left", wraplength=580,
                ).pack(fill="x", pady=(2, 0))

                uac_tag = " (UAC)" if it.get("requiere_uac") else ""
                boton(
                    fila,
                    f"Desactivar{uac_tag}" if hab else f"Activar{uac_tag}",
                    lambda x=it: _toggle_app_arranque(x),
                    variante="peligro" if (hab and riesgo == "sospechoso") else ("neutro" if hab else "primario"),
                    width=130, height=32, font=F_CAPTION,
                ).pack(side="right", padx=10, pady=8)

        def _reescanear_arranque():
            badge_arr_cnt.set("Escaneando…", tipo="info")

            def _bg():
                d_arr = listar_aplicaciones_arranque(incluir_tareas=True)
                hw["arranque_resumen"] = d_arr
                arr_state["data"] = d_arr
                self._post_ui(_render_arranque)

            threading.Thread(target=_bg, daemon=True).start()

        boton(bar_arr, "⟳ Re-escanear", _reescanear_arranque, variante="util", width=120, height=32, font=F_SMALL).pack(side="right")
        entry_arr_q.bind("<KeyRelease>", _render_arranque)
        _render_arranque()

    def _tab_ia_mantenimiento(self, tab, hw: dict):
        """Pestaña unificada: Auditoría Forense IA Desktop + Asistente de Upgrades + Limpiador Seguro & Benchmark."""
        scroll = ctk.CTkScrollableFrame(tab, fg_color="transparent")
        scroll.pack(fill="both", expand=True, padx=6, pady=4)
        habilitar_scroll_fluido(scroll)

        # 1. AUDITORÍA FORENSE IA (DESKTOP PC/LAPTOP)
        card_ia = tarjeta(scroll)
        card_ia.pack(fill="x", padx=6, pady=(4, 8))
        hdr_ia = ctk.CTkFrame(card_ia, fg_color="transparent")
        hdr_ia.pack(fill="x", padx=14, pady=(10, 4))
        overline(hdr_ia, "🤖 Auditoría Forense IA — Hardware PC / Laptop (Gemini + Heurística)", color=P["cian"]).pack(
            side="left", fill="x", expand=True
        )
        lbl_ia_badge = Badge(hdr_ia, "Listo", tipo="info")
        lbl_ia_badge.pack(side="right")

        box_ia = ctk.CTkTextbox(card_ia, height=130, **estilo_textbox())
        box_ia.pack(fill="x", padx=14, pady=(2, 8))
        self._insertar_y_bloquear(
            box_ia,
            "Presiona 'Ejecutar Auditoría IA' para evaluar equilibrio CPU/RAM/GPU/SSD, cuellos de botella "
            "y salud térmica mediante el motor analizar-dispositivo-ia (requiere sesión iniciada)."
        )

        def _correr_auditoria_ia():
            tok = getattr(self, "_session_token", None)
            if not tok:
                toast(self, "Inicie sesión con su cuenta para usar Auditoría IA en la nube.", tipo="warn")
                return
            btn_ia.configure(state="disabled", text="Analizando con IA…")
            lbl_ia_badge.set("Consultando…", tipo="warn")
            score = calcular_health_score(hw)
            particiones = hw.get("particiones") if isinstance(hw.get("particiones"), list) else []
            disk_max = max((float(p.get("porcentaje") or 0) for p in particiones if isinstance(p, dict)), default=0.0)
            payload_tel = {
                "tipo_equipo": "laptop" if hw.get("bateria_presente") else "desktop",
                "cpu": str(hw.get("cpu_nombre") or hw.get("cpu") or "CPU N/D")[:120],
                "ram": f"{hw.get('ram_total_gb', '?')} GB ({hw.get('ram_tipo', 'DDR')})",
                "gpu": str(hw.get("gpu_principal") or hw.get("gpu") or "GPU N/D")[:120],
                "almacenamiento": str(hw.get("disco_principal") or "Disco N/D")[:120],
                "placa_base": str(hw.get("placa_base") or "Placa Base")[:120],
                "refrigeracion": _inferir_refrigeracion(hw),
                "health_score": score,
                "cpu_temp_c": self._num(hw.get("cpu_temp"), default=0.0) or None,
                "ram_usage_pct": self._num(hw.get("ram_uso_pct"), default=0.0) or None,
                "disk_usage_pct": round(disk_max, 1) or None,
                "smart_status": str(hw.get("smart_estado") or "OK")[:60],
                "os": str(hw.get("so") or "Windows")[:80],
            }

            def _bg():
                res = CloudGateway.auditar_equipo_ia(tok, self._device_hash, payload_tel)

                def _apply():
                    if not box_ia.winfo_exists():
                        return
                    btn_ia.configure(state="normal", text="🤖 Ejecutar Auditoría IA")
                    if res.get("error") or res.get("error_conexion"):
                        lbl_ia_badge.set("Error", tipo="err")
                        self._insertar_y_bloquear(
                            box_ia,
                            f"✖ {res.get('error') or res.get('error_conexion')}"
                        )
                        return
                    verd = str(res.get("veredicto") or "Auditado")
                    conf = res.get("confianza_pct", 80)
                    orig = str(res.get("origen") or "ia").upper()
                    tipo_b = "ok" if "Óptimo" in verd else ("err" if "Alerta" in verd else "warn")
                    lbl_ia_badge.set(f"{verd} · {conf}%", tipo=tipo_b)
                    lineas = [
                        f"VEREDICTO [{orig}]: {verd} (Confianza: {conf}%)",
                        f"EQUIPO: {res.get('nombre_comercial', 'PC / Laptop')}",
                        "",
                        f"RESUMEN: {res.get('resumen', '')}",
                        "",
                        "DESGLOSE POR SUBSISTEMA:",
                    ]
                    for c in (res.get("componentes") or []):
                        if isinstance(c, dict):
                            lineas.append(f"  • [{c.get('estado', 'OK')}] {c.get('parte', '')}: {c.get('detalle', '')}")
                    if res.get("nota_fisica"):
                        lineas += ["", f"NOTA FÍSICA: {res['nota_fisica']}"]
                    self._insertar_y_bloquear(box_ia, "\n".join(lineas))

                self._post_ui(_apply)

            threading.Thread(target=_bg, daemon=True).start()

        fila_ia = ctk.CTkFrame(card_ia, fg_color="transparent")
        fila_ia.pack(fill="x", padx=14, pady=(0, 10))
        btn_ia = boton(
            fila_ia, "🤖 Ejecutar Auditoría IA", _correr_auditoria_ia,
            variante="primario", width=210, height=34, font=F_SMALL
        )
        btn_ia.pack(side="left")

        # 2. ASISTENTE DE UPGRADES DETERMINISTA
        card_up = tarjeta(scroll)
        card_up.pack(fill="x", padx=6, pady=(0, 8))
        overline(card_up, "📈 Asistente de Upgrades Determinista (Basado en Telemetría Real)", color=P["primario"]).pack(
            anchor="w", padx=14, pady=(10, 6)
        )
        hw_norm_up = {
            "ram": {
                "total_gb": self._num(hw.get("ram_total_gb"), default=0.0),
                "porcentaje": self._num(hw.get("ram_uso_pct"), default=0.0),
                "tipo": str(hw.get("ram_tipo") or "DDR4"),
                "velocidad_mhz": str(hw.get("ram_velocidad") or ""),
                "ranuras_totales": int(self._num(hw.get("ram_slots_totales"), default=0)),
                "modulos": hw.get("ram_modulos") if isinstance(hw.get("ram_modulos"), list) else [],
            },
            "discos": hw.get("particiones") if isinstance(hw.get("particiones"), list) else [],
            "cpu": {"temperatura_c": self._num(hw.get("cpu_temp"), default=0.0)},
            "smart_info": hw.get("smart_info") if isinstance(hw.get("smart_info"), dict) else {},
            "puntos_restauracion": hw.get("puntos_restauracion") if isinstance(hw.get("puntos_restauracion"), dict) else {},
            "arranque_resumen": hw.get("arranque_resumen") if isinstance(hw.get("arranque_resumen"), dict) else {},
            "bateria_energia": hw.get("bateria_energia") if isinstance(hw.get("bateria_energia"), dict) else {},
        }
        recs = generar_recomendaciones_upgrade(hw_norm_up)
        for rec in recs:
            prio = rec.get("prioridad", "info")
            b_col = P["rojo"] if prio == "alta" else (P["ambar"] if prio == "media" else P["primario"])
            item_f = ctk.CTkFrame(
                card_up, fg_color=P["card_alt"], corner_radius=8, border_width=1, border_color=b_col
            )
            item_f.pack(fill="x", padx=14, pady=3)
            ctk.CTkLabel(
                item_f,
                text=f"[{prio.upper()}] {rec['componente']} — {rec['titulo']}",
                font=F_SMALL,
                text_color=P["texto"],
                anchor="w",
            ).pack(fill="x", padx=10, pady=(6, 1))
            ctk.CTkLabel(
                item_f,
                text=rec["detalle"],
                font=F_CAPTION,
                text_color=P["texto_sec"],
                anchor="w",
                wraplength=760,
                justify="left",
            ).pack(fill="x", padx=10, pady=(0, 6))
        ctk.CTkFrame(card_up, height=6, fg_color="transparent").pack()

        # 3. LIMPIADOR SEGURO DE TEMPORALES + BENCHMARK RÁPIDO DE DISCO
        fila_herr = ctk.CTkFrame(scroll, fg_color="transparent")
        fila_herr.pack(fill="x", padx=6, pady=(0, 8))
        fila_herr.grid_columnconfigure(0, weight=1, uniform="mant")
        fila_herr.grid_columnconfigure(1, weight=1, uniform="mant")

        card_clean = tarjeta(fila_herr)
        card_clean.grid(row=0, column=0, padx=(0, 5), sticky="nsew")
        overline(card_clean, "🧹 Limpiador Seguro (Solo %TEMP% Usuario)", color=P["ambar"]).pack(
            anchor="w", padx=12, pady=(10, 4)
        )
        lbl_clean_res = ctk.CTkLabel(
            card_clean,
            text="Escanea únicamente directorios temporales de usuario (rechaza symlinks y rutas de sistema).",
            font=F_CAPTION, text_color=P["texto_sec"], wraplength=380, justify="left", anchor="w"
        )
        lbl_clean_res.pack(fill="x", padx=12, pady=(0, 8))

        def _escanear_temp():
            lbl_clean_res.configure(text="Escaneando temporales seguros…", text_color=P["texto_sec"])

            def _bg():
                res = escanear_temporales_seguros()
                self._post_ui(lambda: lbl_clean_res.winfo_exists() and lbl_clean_res.configure(
                    text=f"Detectados {res['archivos']} archivo(s) temporales (~{res['mb']:.2f} MB) en rutas seguras de usuario.",
                    text_color=P["cian"],
                ))

            threading.Thread(target=_bg, daemon=True).start()

        def _limpiar_temp():
            btn_clean_go.configure(state="disabled", text="Limpiando…")
            lbl_clean_res.configure(text="Eliminando archivos temporales antiguos (>5 min)…", text_color=P["texto_sec"])

            def _bg():
                res = limpiar_temporales_seguros(min_edad_seg=300)

                def _apply():
                    if not lbl_clean_res.winfo_exists():
                        return
                    btn_clean_go.configure(state="normal", text="🧹 Limpiar Temporales")
                    lbl_clean_res.configure(
                        text=f"✔ Liberados {res['mb_liberados']:.2f} MB ({res['eliminados']} borrados, {res['omitidos']} omitidos/en uso).",
                        text_color=P["primario"],
                    )

                self._post_ui(_apply)

            threading.Thread(target=_bg, daemon=True).start()

        btn_c_row = ctk.CTkFrame(card_clean, fg_color="transparent")
        btn_c_row.pack(fill="x", padx=12, pady=(0, 10))
        boton(btn_c_row, "🔍 Escanear", _escanear_temp, variante="neutro", width=115, height=32, font=F_SMALL).pack(
            side="left", padx=(0, 6)
        )
        btn_clean_go = boton(
            btn_c_row, "🧹 Limpiar Temporales", _limpiar_temp, variante="primario", width=165, height=32, font=F_SMALL
        )
        btn_clean_go.pack(side="left")

        card_bench = tarjeta(fila_herr)
        card_bench.grid(row=0, column=1, padx=(5, 0), sticky="nsew")
        overline(card_bench, "⚡ Benchmark Rápido de Disco (32 MB)", color=P["violeta"]).pack(
            anchor="w", padx=12, pady=(10, 4)
        )
        lbl_bench_res = ctk.CTkLabel(
            card_bench,
            text="Mide velocidad secuencial real de escritura (con fsync) y lectura, eliminando el archivo temporal al finalizar.",
            font=F_CAPTION, text_color=P["texto_sec"], wraplength=380, justify="left", anchor="w"
        )
        lbl_bench_res.pack(fill="x", padx=12, pady=(0, 8))

        def _correr_bench():
            btn_bench_go.configure(state="disabled", text="Midiendo disco…")
            lbl_bench_res.configure(text="Escribiendo y leyendo 32 MB en disco…", text_color=P["texto_sec"])

            def _bg():
                res = benchmark_disco_rapido(tamano_mb=32)

                def _apply():
                    if not lbl_bench_res.winfo_exists():
                        return
                    btn_bench_go.configure(state="normal", text="⚡ Medir Velocidad Disco")
                    if res.get("ok"):
                        lbl_bench_res.configure(
                            text=f"✔ Escritura: {res['write_mb_s']} MB/s  ·  Lectura: {res['read_mb_s']} MB/s\n"
                                 f"Perfil: {res['perfil']} (temporal eliminado).",
                            text_color=P["primario"],
                        )
                    else:
                        lbl_bench_res.configure(text=f"✖ {res.get('error', 'Error en benchmark')}", text_color=P["rojo"])

                self._post_ui(_apply)

            threading.Thread(target=_bg, daemon=True).start()

        btn_b_row = ctk.CTkFrame(card_bench, fg_color="transparent")
        btn_b_row.pack(fill="x", padx=12, pady=(0, 10))
        btn_bench_go = boton(
            btn_b_row, "⚡ Medir Velocidad Disco", _correr_bench, variante="azul", width=190, height=32, font=F_SMALL
        )
        btn_bench_go.pack(side="left")

        # 3B. INTEGRIDAD WINDOWS (DISM/SFC) & FORENSE DE EVENTOS CRÍTICOS + LÍNEA BASE (B, D, F)
        fila_exp2 = ctk.CTkFrame(scroll, fg_color="transparent")
        fila_exp2.pack(fill="x", padx=6, pady=(0, 8))
        fila_exp2.grid_columnconfigure(0, weight=1, uniform="mant2")
        fila_exp2.grid_columnconfigure(1, weight=1, uniform="mant2")

        card_int = tarjeta(fila_exp2)
        card_int.grid(row=0, column=0, padx=(0, 5), sticky="nsew")
        overline(card_int, "🩺 Integridad Windows (DISM / SFC) & Drivers PnP", color=P["cian"]).pack(
            anchor="w", padx=12, pady=(10, 4)
        )
        pnp_d = hw.get("pnp_reinicio") if isinstance(hw.get("pnp_reinicio"), dict) else {}
        pnp_errs = pnp_d.get("errores_pnp") or []
        pnp_txt = (
            f"Drivers PnP con error: {pnp_d.get('errores_criticos', 0)}  ·  "
            f"Reinicio pendiente: {'Sí' if pnp_d.get('reinicio_pendiente') else 'No'}"
        )
        if pnp_errs:
            pnp_txt += f"\nÚltimo dispositivo: {pnp_errs[0].get('nombre', '')} ({pnp_errs[0].get('detalle', '')})"
        lbl_int_res = ctk.CTkLabel(
            card_int, text=pnp_txt + "\nVerifica salud del almacén de componentes sin modificar archivos.",
            font=F_CAPTION, text_color=P["texto_sec"], wraplength=380, justify="left", anchor="w"
        )
        lbl_int_res.pack(fill="x", padx=12, pady=(0, 8))

        def _check_dism_ro():
            btn_dism_ro.configure(state="disabled", text="Verificando DISM…")
            lbl_int_res.configure(text="Consultando DISM /CheckHealth (solo lectura)…", text_color=P["cian"])

            def _bg():
                res_d = verificar_integridad_windows()

                def _apply():
                    if not lbl_int_res.winfo_exists():
                        return
                    btn_dism_ro.configure(state="normal", text="🔍 DISM /CheckHealth")
                    col_d = P["primario"] if res_d.get("sano") else (P["ambar"] if res_d.get("requiere_uac") else P["rojo"])
                    lbl_int_res.configure(text=f"{res_d.get('estado', '')}: {res_d.get('detalle', '')}", text_color=col_d)

                self._post_ui(_apply)

            threading.Thread(target=_bg, daemon=True).start()

        def _audit_sfc_uac():
            res_u = ejecutar_auditoria_integridad_elevada()
            if res_u.get("ok"):
                lbl_int_res.configure(
                    text="✔ Consola elevada abierta ejecutando DISM /CheckHealth + SFC /verifyonly (solo lectura).",
                    text_color=P["primario"],
                )
            else:
                lbl_int_res.configure(text=f"✖ {res_u.get('error', 'Cancelado')}", text_color=P["rojo"])

        btn_int_row = ctk.CTkFrame(card_int, fg_color="transparent")
        btn_int_row.pack(fill="x", padx=12, pady=(0, 10))
        btn_dism_ro = boton(btn_int_row, "🔍 DISM /CheckHealth", _check_dism_ro, variante="neutro", width=155, height=32, font=F_CAPTION)
        btn_dism_ro.pack(side="left", padx=(0, 6))
        boton(btn_int_row, "🛡️ DISM + SFC (UAC)", _audit_sfc_uac, variante="azul", width=155, height=32, font=F_CAPTION).pack(side="left")

        card_evs = tarjeta(fila_exp2)
        card_evs.grid(row=0, column=1, padx=(5, 0), sticky="nsew")
        overline(card_evs, "📜 Forense Eventos (14 días) & Línea Base Local", color=P["ambar"]).pack(
            anchor="w", padx=12, pady=(10, 4)
        )
        evs_d = hw.get("eventos_criticos") if isinstance(hw.get("eventos_criticos"), dict) else {}
        lb_d = hw.get("linea_base_diff") if isinstance(hw.get("linea_base_diff"), dict) else {}
        evs_resumen = (
            f"Apagones (ID 41): {evs_d.get('kernel_power_41', 0)}  ·  BSOD (1001): {evs_d.get('bsod_1001', 0)}  ·  "
            f"WHEA HW: {evs_d.get('whea_hw', 0)}  ·  Disco I/O: {evs_d.get('disk_io', 0)}  ·  "
            f"Minidumps: {evs_d.get('minidumps_recientes', 0)}"
        )
        ev_lista = evs_d.get("eventos") or []
        ult_ev = f"\nÚltimo: [{ev_lista[0]['fecha']}] {ev_lista[0]['tipo']}" if ev_lista else "\n✔ Sin eventos críticos registrados en 14 días."
        lb_txt = f"\n📈 {lb_d.get('resumen', '')}" if lb_d.get("resumen") else ""
        ctk.CTkLabel(
            card_evs, text=evs_resumen + ult_ev + lb_txt,
            font=F_CAPTION, text_color=P["texto_sec"], wraplength=380, justify="left", anchor="w"
        ).pack(fill="x", padx=12, pady=(0, 8))
        btn_ev_row = ctk.CTkFrame(card_evs, fg_color="transparent")
        btn_ev_row.pack(fill="x", padx=12, pady=(0, 10))
        boton(
            btn_ev_row, "⚡ Abrir Auto-Diagnóstico Express",
            lambda h=hw: self._abrir_modal_autodiagnostico_express(h),
            variante="primario", width=230, height=32, font=F_CAPTION
        ).pack(side="left")

        # 4. ASISTENTE BIOS / UEFI & VIRTUALIZACIÓN (CON 3 ADVERTENCIAS FUNDAMENTADAS)
        guia_bios = detectar_entorno_bios(hw)
        card_bios = tarjeta(scroll)
        card_bios.pack(fill="x", padx=6, pady=(0, 12))

        hdr_bios = ctk.CTkFrame(card_bios, fg_color="transparent")
        hdr_bios.pack(fill="x", padx=14, pady=(12, 4))
        overline(hdr_bios, "🛡️ Asistente BIOS / UEFI & Virtualización", color=P["cian"]).pack(
            side="left", fill="x", expand=True
        )
        Badge(
            hdr_bios,
            guia_bios["estado_virt"].upper(),
            tipo="ok" if guia_bios["virt_activa"] else "warn",
        ).pack(side="right", padx=(6, 0))
        Badge(
            hdr_bios,
            guia_bios["firmware"].upper(),
            tipo="info" if guia_bios["es_uefi"] else "warn",
        ).pack(side="right")

        ctk.CTkLabel(
            card_bios,
            text=(
                f"Placa detectada: {guia_bios['mb_vendor']} (BIOS {guia_bios['bios_version']})  ·  "
                f"Procesador: {guia_bios['cpu_vendor']}  ·  Tecla manual: {guia_bios['tecla_bios']}"
            ),
            font=F_CAPTION, text_color=P["texto_sec"], anchor="w", justify="left", wraplength=780
        ).pack(fill="x", padx=14, pady=(2, 6))

        box_rutas = ctk.CTkFrame(
            card_bios, fg_color=P["card_alt"], corner_radius=8, border_width=1, border_color=P["borde"]
        )
        box_rutas.pack(fill="x", padx=14, pady=(0, 8))
        ctk.CTkLabel(
            box_rutas,
            text=f"🔹 Ruta Virtualización (VT-x / AMD-V):  {guia_bios['ruta_virt']}",
            font=F_SMALL, text_color=P["texto"], anchor="w", justify="left", wraplength=750
        ).pack(fill="x", padx=12, pady=(8, 2))
        ctk.CTkLabel(
            box_rutas,
            text=f"🔹 Ruta RAM XMP / DOCP / EXPO:  {guia_bios['ruta_xmp']}",
            font=F_CAPTION, text_color=P["texto_sec"], anchor="w", justify="left", wraplength=750
        ).pack(fill="x", padx=12, pady=(0, 8))

        lbl_bios_msg = ctk.CTkLabel(
            card_bios,
            text=(
                "Por seguridad de hardware, Windows no permite encender VT-x/AMD-V sin entrar a la BIOS. "
                "Puedes saltar directo a la BIOS tras leer 3 advertencias de seguridad, o activar el módulo de Windows (WSL2/VM) sin entrar a la BIOS."
            ),
            font=F_CAPTION, text_color=P["texto_sec"], anchor="w", justify="left", wraplength=780
        )
        lbl_bios_msg.pack(fill="x", padx=14, pady=(0, 8))

        def _abrir_modal_advertencias_bios():
            if not guia_bios["soporta_salto_uefi"]:
                lbl_bios_msg.configure(
                    text=(
                        f"Tu equipo arranca en modo {guia_bios['firmware']} (no UEFI), por lo que Windows no soporta salto automático (/fw). "
                        f"Reinicia manualmente y presiona repetidamente {guia_bios['tecla_bios']} al encender."
                    ),
                    text_color=P["ambar"],
                )
                return

            advertencias = obtener_advertencias_bios(guia_bios)
            paso_idx = [0]

            win = ctk.CTkToplevel(self)
            win.title("IndiServ Analytica — Advertencias de Seguridad antes de BIOS/UEFI")
            win.geometry("620x470")
            win.resizable(False, False)
            win.configure(fg_color=P["bg"])
            win.transient(self)
            try:
                win.grab_set()
            except Exception:
                pass

            # Cabecera con indicador de progreso (1/3, 2/3, 3/3)
            top_w = ctk.CTkFrame(win, fg_color=P["surface"], corner_radius=0)
            top_w.pack(fill="x")
            lbl_step_badge = ctk.CTkLabel(
                top_w, text="⚠️ ADVERTENCIA 1 DE 3", font=("Segoe UI", 11, "bold"), text_color=P["ambar"]
            )
            lbl_step_badge.pack(anchor="w", padx=18, pady=(12, 2))
            lbl_step_title = ctk.CTkLabel(
                top_w, text="", font=F_H3, text_color=P["texto"], anchor="w", wraplength=580, justify="left"
            )
            lbl_step_title.pack(fill="x", padx=18, pady=(0, 10))

            prog_bar = ctk.CTkProgressBar(win, height=6, progress_color=P["ambar"], fg_color=P["borde"])
            prog_bar.pack(fill="x", padx=18, pady=(10, 6))

            body_w = ctk.CTkFrame(
                win, fg_color=P["card"], corner_radius=10, border_width=1, border_color=P["borde_fuerte"]
            )
            body_w.pack(fill="both", expand=True, padx=18, pady=6)

            lbl_resumen = ctk.CTkLabel(
                body_w, text="", font=("Segoe UI", 12, "bold"), text_color=P["cian"],
                anchor="w", justify="left", wraplength=545
            )
            lbl_resumen.pack(fill="x", padx=14, pady=(12, 6))

            lbl_fund = ctk.CTkLabel(
                body_w, text="", font=F_SMALL, text_color=P["texto_sec"],
                anchor="w", justify="left", wraplength=545
            )
            lbl_fund.pack(fill="x", padx=14, pady=(0, 10))

            var_acepto = tk.BooleanVar(value=False)
            chk_final = ctk.CTkCheckBox(
                body_w,
                text="Confirmo que cerré mis archivos, entendí las 3 advertencias y deseo reiniciar directo a la BIOS.",
                variable=var_acepto,
                font=F_CAPTION,
                text_color=P["texto"],
                fg_color=P["primario"],
                hover_color=P["primario_h"],
            )

            foot_w = ctk.CTkFrame(win, fg_color="transparent")
            foot_w.pack(fill="x", padx=18, pady=(6, 14))

            def _actualizar_estado_final(*_):
                if paso_idx[0] == len(advertencias) - 1:
                    btn_next.configure(state="normal" if var_acepto.get() else "disabled")

            var_acepto.trace_add("write", _actualizar_estado_final)

            def _render_paso():
                idx = paso_idx[0]
                adv = advertencias[idx]
                es_ultimo = idx == len(advertencias) - 1
                col_step = P["rojo"] if es_ultimo else P["ambar"]
                lbl_step_badge.configure(text=f"⚠️ ADVERTENCIA {adv['paso']} DE {adv['total']}", text_color=col_step)
                lbl_step_title.configure(text=adv["titulo"])
                prog_bar.configure(progress_color=col_step)
                prog_bar.set(adv["paso"] / adv["total"])
                lbl_resumen.configure(text=adv["resumen"])
                lbl_fund.configure(text=adv["fundamento"])
                btn_next.configure(text=adv["boton"])
                btn_prev.configure(state="normal" if idx > 0 else "disabled")
                if es_ultimo:
                    var_acepto.set(False)
                    chk_final.pack(fill="x", padx=14, pady=(4, 10))
                    btn_next.configure(state="disabled")
                else:
                    chk_final.pack_forget()
                    btn_next.configure(state="normal")

            def _ir_atras():
                if paso_idx[0] > 0:
                    paso_idx[0] -= 1
                    _render_paso()

            def _ir_siguiente():
                if paso_idx[0] < len(advertencias) - 1:
                    paso_idx[0] += 1
                    _render_paso()
                    return
                # Último paso confirmado -> ejecutar salto UEFI con UAC
                win.destroy()
                res_fw = reiniciar_a_bios_uefi()
                if res_fw.get("ok"):
                    lbl_bios_msg.configure(
                        text="✔ Reinicio directo a BIOS/UEFI programado. Windows se reiniciará ahora.",
                        text_color=P["primario"],
                    )
                else:
                    lbl_bios_msg.configure(
                        text=f"✖ {res_fw.get('error', 'No se pudo iniciar el reinicio a UEFI.')}",
                        text_color=P["rojo"],
                    )

            boton(foot_w, "Cancelar", win.destroy, variante="neutro", width=95, height=34, font=F_SMALL).pack(
                side="left"
            )
            btn_prev = boton(foot_w, "← Atrás", _ir_atras, variante="neutro", width=95, height=34, font=F_SMALL)
            btn_prev.pack(side="left", padx=(8, 0))
            btn_next = boton(foot_w, "", _ir_siguiente, variante="ambar", width=360, height=34, font=F_SMALL)
            btn_next.pack(side="right")

            _render_paso()

        def _activar_vm_windows():
            res_vm = activar_virtualizacion_windows()
            if res_vm.get("ok"):
                lbl_bios_msg.configure(
                    text="✔ Consola elevada abierta para habilitar VirtualMachinePlatform + WSL2 en Windows (sin entrar a la BIOS).",
                    text_color=P["primario"],
                )
            else:
                lbl_bios_msg.configure(
                    text=f"✖ {res_vm.get('error', 'No se pudo activar la virtualización de Windows.')}",
                    text_color=P["rojo"],
                )

        def _crear_rp_previo_bios():
            out_rp = crear_punto_restauracion("IndiServ_Pre_BIOS_DISM")
            if out_rp.get("ok"):
                lbl_bios_msg.configure(
                    text="✔ Consola elevada abierta para crear un Punto de Restauración antes de aplicar cambios.",
                    text_color=P["primario"],
                )
            else:
                lbl_bios_msg.configure(
                    text=f"✖ {out_rp.get('error', 'No se pudo crear el punto de restauración.')}",
                    text_color=P["rojo"],
                )

        btn_bios_row = ctk.CTkFrame(card_bios, fg_color="transparent")
        btn_bios_row.pack(fill="x", padx=14, pady=(0, 12))
        boton(
            btn_bios_row,
            "🛡️ Reiniciar a BIOS / UEFI (3 avisos)",
            _abrir_modal_advertencias_bios,
            variante="ambar", width=265, height=34, font=F_SMALL,
        ).pack(side="left", padx=(0, 6))
        boton(
            btn_bios_row,
            "⚙️ Virtualización Windows (DISM)",
            _activar_vm_windows,
            variante="azul", width=240, height=34, font=F_SMALL,
        ).pack(side="left", padx=(0, 6))
        boton(
            btn_bios_row,
            "💾 Punto Restauración Previo",
            _crear_rp_previo_bios,
            variante="primario", width=215, height=34, font=F_SMALL,
        ).pack(side="left")
