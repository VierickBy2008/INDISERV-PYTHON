"""
ui/workbench_shell.py — Shell Multi-SO (Rail Lateral, Escenario Unificado y Paleta Ctrl+K)
==========================================================================================
Marco de escritorio nativo con identidad fija por sistema operativo:
  - Windows 11 : Fluent Hardware Workbench (barra lateral 3px Azul Hielo + buscador Ctrl+K)
  - macOS      : Instruments & Studio Precision (Source List + semáforos + barra segmentada + ⌘K)
  - Linux      : GTK4 Libadwaita + Neoterminal (HeaderBar + keycaps [1]-[7] + bordes técnicos)

Todas las vistas (Telemetría, Diagnóstico Experto, Mapa 2D, Mis Tickets y Mi Cuenta/Tienda)
se montan directamente en el panel principal al costado del rail lateral sin ocultar la barra.
Cambiar al estilo de otro sistema operativo es un cosmético premium de S/ 10.00 en Tienda.
"""

from __future__ import annotations

import sys
import tkinter as tk
from typing import Callable

import customtkinter as ctk

from core.os_chrome import (
    OS_THEMES,
    OS_THEME_PRICE_LABEL,
    aplicar_chrome_nativo_ventana,
    cargar_preferencia_so,
    detectar_so_nativo,
    estilo_so_desbloqueado,
    normalizar_perfil_so,
)
from core.ui_icons import icono_ui, limpiar_cache_iconos
from core.ui_theme import (
    P,
    THEME_SPEC,
    Badge,
    BarraActividadTopbar,
    SkeletonVista,
    animar_slide_entrada,
    aplicar_perfil_so,
    boton,
    estilizar_toplevel,
    font,
    habilitar_scroll_fluido,
    obtener_perfil_so_activo,
    obtener_preferencia_so,
    overline,
    toast,
)

# Definición canónica de las 7 vistas de telemetría (sin emojis estructurales)
WORKBENCH_TABS: tuple[dict[str, str], ...] = (
    {
        "id": "General",
        "label": "Resumen y Salud",
        "short": "Resumen",
        "icon": "dashboard",
        "keycap": "1",
        "subtitle": "Salud global, osciloscopio en vivo y observaciones técnicas",
    },
    {
        "id": "CPU / RAM",
        "label": "CPU y Memoria",
        "short": "CPU/RAM",
        "icon": "cpu",
        "keycap": "2",
        "subtitle": "Arquitectura del procesador, memoria instalada y sensores",
    },
    {
        "id": "Gráficos",
        "label": "Gráficos y GPU",
        "short": "GPU",
        "icon": "gpu",
        "keycap": "3",
        "subtitle": "Adaptadores de video, VRAM dedicada y resolución activa",
    },
    {
        "id": "Discos",
        "label": "Discos y S.M.A.R.T.",
        "short": "Discos",
        "icon": "disk",
        "keycap": "4",
        "subtitle": "Particiones, salud S.M.A.R.T. y prueba rápida de lectura/escritura",
    },
    {
        "id": "Red",
        "label": "Red y Speedtest",
        "short": "Red",
        "icon": "network",
        "keycap": "5",
        "subtitle": "Interfaces activas, latencia y velocidad multi-flujo",
    },
    {
        "id": "Inicio & Respaldo",
        "label": "Arranque y Respaldo",
        "short": "Arranque",
        "icon": "startup",
        "keycap": "6",
        "subtitle": "StartupApproved, puntos de restauración e integridad del sistema",
    },
    {
        "id": "IA & Mantenimiento",
        "label": "BIOS y Mantenimiento",
        "short": "Mant.",
        "icon": "maintenance",
        "keycap": "7",
        "subtitle": "Limpieza segura, mejoras recomendadas y asistente BIOS/UEFI",
    },
)

WORKBENCH_TAB_BY_ID: dict[str, dict[str, str]] = {t["id"]: t for t in WORKBENCH_TABS}

WORKBENCH_VIEW_TITLES: dict[str, str] = {
    **{t["id"]: t["label"] for t in WORKBENCH_TABS},
    "arbol": "Árbol de Diagnóstico",
    "multisintoma": "Diagnóstico Multisíntoma",
    "buscador": "Buscador Asistido IA",
    "stress": "Micro-Stress Test CPU",
    "mapa2d": "Mapa 2D de Hardware",
    "tickets": "Mis Tickets Privados",
    "cuenta": "Mi Cuenta y Tienda",
}


class _EmbeddedViewHost:
    """
    Adaptador ligero para que vistas que antes eran CTkToplevel (Mi Cuenta, Mis Tickets)
    funcionen embebidas al costado del rail lateral conservando sus callbacks async.
    """

    def __init__(self, app, frame: ctk.CTkFrame):
        self._app = app
        self.frame = frame

    def winfo_exists(self) -> bool:
        try:
            return bool(self.frame.winfo_exists())
        except Exception:
            return False

    def destroy(self) -> None:
        try:
            if self.frame.winfo_exists():
                self.frame.destroy()
        except Exception:
            pass
        try:
            self._app._ir_a_tab_dashboard("General")
        except Exception:
            pass

    def protocol(self, *_args, **_kwargs) -> None:
        return None

    def title(self, *_args, **_kwargs) -> None:
        return None

    def grab_set(self) -> None:
        return None

    def focus_force(self) -> None:
        return None

    def __getattr__(self, name: str):
        return getattr(self.frame, name)


class _WorkbenchTabsProxy:
    """Gestiona las 7 vistas de telemetría (cacheadas), vistas embebidas cacheadas y Skeleton shimmer."""

    def __init__(self, app, stage: ctk.CTkFrame):
        self._app = app
        self._stage = stage
        self._containers: dict[str, ctk.CTkFrame] = {}
        self._embedded_cache: dict[str, ctk.CTkFrame] = {}
        self._embedded_transient: ctk.CTkFrame | None = None
        self._embedded_active_id: str | None = None
        self._skeleton: SkeletonVista | None = None
        self._nav_seq: int = 0
        self._current: str = "General"

    def winfo_exists(self) -> bool:
        try:
            return bool(self._stage.winfo_exists())
        except Exception:
            return False

    def _ocultar_skeleton(self) -> None:
        sk = self._skeleton
        if sk is not None:
            try:
                sk.detener()
                sk.place_forget()
            except Exception:
                pass
        try:
            self._app._set_actividad_topbar(False)
        except Exception:
            pass

    def _ocultar_todo(self) -> None:
        self._ocultar_skeleton()
        for cont in list(self._containers.values()):
            try:
                if cont.winfo_exists():
                    cont.place_forget()
            except Exception:
                pass
        for emb in list(self._embedded_cache.values()):
            try:
                if emb.winfo_exists():
                    emb.place_forget()
            except Exception:
                pass
        if self._embedded_transient is not None:
            try:
                if self._embedded_transient.winfo_exists():
                    self._embedded_transient.destroy()
            except Exception:
                pass
            self._embedded_transient = None
        self._embedded_active_id = None

    def _limpiar_embebida(self) -> None:
        if self._embedded_transient is not None:
            try:
                if self._embedded_transient.winfo_exists():
                    self._embedded_transient.destroy()
            except Exception:
                pass
            self._embedded_transient = None
        for emb in list(self._embedded_cache.values()):
            try:
                if emb.winfo_exists():
                    emb.place_forget()
            except Exception:
                pass
        self._embedded_active_id = None

    def invalidar_cache_embebida(self, view_id: str | None = None) -> None:
        if view_id is None:
            for emb in list(self._embedded_cache.values()):
                try:
                    if emb.winfo_exists():
                        emb.destroy()
                except Exception:
                    pass
            self._embedded_cache.clear()
        else:
            emb = self._embedded_cache.pop(view_id, None)
            if emb is not None:
                try:
                    if emb.winfo_exists():
                        emb.destroy()
                except Exception:
                    pass

    def tiene_embebida_cacheada(self, view_id: str) -> bool:
        emb = self._embedded_cache.get(view_id)
        if emb is None:
            return False
        try:
            return bool(emb.winfo_exists())
        except Exception:
            return False

    def show_skeleton(self, view_id: str, titulo: str | None = None, subtitulo: str = "Preparando telemetría e interfaz…") -> int:
        """Muestra instantáneamente (<2 ms) el Skeleton animado mientras se construye la vista."""
        self._nav_seq += 1
        seq = self._nav_seq
        self._ocultar_todo()
        tit = titulo or WORKBENCH_VIEW_TITLES.get(view_id, "Cargando…")
        if self._skeleton is None or not self._skeleton.winfo_exists():
            self._skeleton = SkeletonVista(self._stage, titulo=f"Cargando {tit}…", subtitulo=subtitulo)
        else:
            self._skeleton.configurar_texto(f"Cargando {tit}…", subtitulo)
        self._skeleton.place(relx=0.0, rely=0.0, relwidth=1.0, relheight=1.0)
        tk.Misc.lift(self._skeleton)
        self._skeleton.iniciar()
        self._current = view_id
        self._app._vista_activa_id = "dashboard" if view_id in WORKBENCH_TAB_BY_ID else view_id
        self._app._sincronizar_indicadores_workbench(view_id, titulo_override=tit)
        try:
            self._app._set_actividad_topbar(True)
        except Exception:
            pass
        return seq

    def run_with_skeleton(
        self,
        view_id: str,
        builder_fn: Callable[[], None],
        titulo: str | None = None,
        subtitulo: str = "Preparando telemetría e interfaz…",
        delay_ms: int = 18,
    ) -> None:
        """Pinta el Skeleton en el frame 0 y construye la vista real en el siguiente tick sin congelar el clic."""
        seq = self.show_skeleton(view_id, titulo=titulo, subtitulo=subtitulo)

        def _ejecutar():
            if seq != self._nav_seq or not self.winfo_exists():
                return
            try:
                builder_fn()
            finally:
                if seq == self._nav_seq:
                    self._ocultar_skeleton()

        self._app.after(delay_ms, _ejecutar)

    def tab(self, nombre: str) -> ctk.CTkFrame:
        cont = self._containers.get(nombre)
        if cont is None or not cont.winfo_exists():
            cont = ctk.CTkFrame(self._stage, fg_color="transparent", corner_radius=0)
            self._containers[nombre] = cont
        return cont

    def get(self) -> str:
        return self._current

    def set(self, nombre: str, animar: bool = True) -> None:
        if nombre not in WORKBENCH_TAB_BY_ID:
            return
        self._nav_seq += 1
        stress = getattr(self._app, "_stress_actual", None)
        if stress and getattr(stress, "activo", False):
            try:
                stress.cancelar()
            except Exception:
                pass
        self._ocultar_todo()
        self._current = nombre
        self._app._vista_activa_id = "dashboard"
        target = self.tab(nombre)
        if animar:
            animar_slide_entrada(target, pasos=5, intervalo_ms=14, offset_px=10)
        else:
            target.place(relx=0.0, rely=0.0, relwidth=1.0, relheight=1.0, y=0)
        target.lift()
        self._app._sincronizar_indicadores_workbench(nombre)

    def show_cached_embedded(self, view_id: str, titulo: str | None = None, animar: bool = True) -> bool:
        """Muestra una vista embebida ya construida en <20 ms con transición suave."""
        if not self.tiene_embebida_cacheada(view_id):
            return False
        self._nav_seq += 1
        if view_id != "stress":
            stress = getattr(self._app, "_stress_actual", None)
            if stress and getattr(stress, "activo", False):
                try:
                    stress.cancelar()
                except Exception:
                    pass
        self._ocultar_todo()
        emb = self._embedded_cache[view_id]
        if animar:
            animar_slide_entrada(emb, pasos=5, intervalo_ms=14, offset_px=10)
        else:
            emb.place(relx=0.0, rely=0.0, relwidth=1.0, relheight=1.0, y=0)
        emb.lift()
        self._embedded_active_id = view_id
        self._current = view_id
        self._app._vista_activa_id = view_id
        self._app._sincronizar_indicadores_workbench(view_id, titulo_override=titulo)
        return True

    def mount_embedded(
        self,
        view_id: str,
        titulo: str | None = None,
        cacheable: bool = False,
        animar: bool = True,
    ) -> ctk.CTkFrame:
        """Oculta las pestañas de telemetría y monta una vista experta/cuenta en el mismo panel derecho."""
        self._nav_seq += 1
        if view_id != "stress":
            stress = getattr(self._app, "_stress_actual", None)
            if stress and getattr(stress, "activo", False):
                try:
                    stress.cancelar()
                except Exception:
                    pass
        self._ocultar_todo()
        if cacheable:
            prev = self._embedded_cache.pop(view_id, None)
            if prev is not None:
                try:
                    if prev.winfo_exists():
                        prev.destroy()
                except Exception:
                    pass
        emb = ctk.CTkFrame(self._stage, fg_color="transparent", corner_radius=0)
        if animar:
            animar_slide_entrada(emb, pasos=5, intervalo_ms=14, offset_px=10)
        else:
            emb.place(relx=0.0, rely=0.0, relwidth=1.0, relheight=1.0, y=0)
        emb.lift()
        if cacheable:
            self._embedded_cache[view_id] = emb
        else:
            self._embedded_transient = emb
        self._embedded_active_id = view_id
        self._current = view_id
        self._app._vista_activa_id = view_id
        self._app._sincronizar_indicadores_workbench(view_id, titulo_override=titulo)
        return emb


class CommandPaletteModal(ctk.CTkToplevel):
    """Paleta de comandos instantánea (Ctrl+K / ⌘K) con filtro difuso y navegación por teclado."""

    def __init__(self, app):
        super().__init__(app)
        self._app = app
        self._acciones = app._obtener_catalogo_comandos()
        self._filtradas: list[dict] = list(self._acciones)
        self._idx_sel: int = 0
        self._row_widgets: list[tuple[ctk.CTkFrame, ctk.CTkLabel, ctk.CTkLabel]] = []

        estilizar_toplevel(self, app, "Paleta de Comandos — IndiServ Analytica", 580, 456, modal=True)
        self.configure(fg_color=P["card"])
        radio = int(THEME_SPEC.get("radius_panel", 10))

        contenedor = ctk.CTkFrame(
            self,
            fg_color=P["card"],
            corner_radius=radio,
            border_width=1,
            border_color=P["borde_fuerte"],
        )
        contenedor.pack(fill="both", expand=True, padx=10, pady=10)

        barra = ctk.CTkFrame(
            contenedor,
            fg_color=P["surface"],
            corner_radius=int(THEME_SPEC.get("radius_input", 6)),
            border_width=1,
            border_color=P["acento"],
        )
        barra.pack(fill="x", padx=12, pady=(12, 8))

        ic_search = icono_ui("search", color=P["acento"], size=16)
        lbl_ic = ctk.CTkLabel(barra, text="", image=ic_search, width=26)
        lbl_ic._ic_ref = ic_search
        lbl_ic.pack(side="left", padx=(10, 4), pady=7)

        self._var_query = tk.StringVar(value="")
        self._entry = ctk.CTkEntry(
            barra,
            textvariable=self._var_query,
            placeholder_text="Ir a vista, diagnóstico, BIOS, tickets o tienda...",
            fg_color="transparent",
            border_width=0,
            text_color=P["texto"],
            placeholder_text_color=P["texto_dim"],
            font=font("body"),
            height=34,
        )
        self._entry.pack(side="left", fill="x", expand=True, padx=(0, 8), pady=4)
        Badge(barra, "ESC", tipo="neutro").pack(side="right", padx=(0, 8))

        self._scroll = ctk.CTkScrollableFrame(
            contenedor,
            fg_color="transparent",
            scrollbar_button_color=P["neutro"],
            scrollbar_button_hover_color=P["neutro_h"],
        )
        self._scroll.pack(fill="both", expand=True, padx=10, pady=(0, 8))
        habilitar_scroll_fluido(self._scroll)

        pie = ctk.CTkFrame(contenedor, fg_color=P["surface"], corner_radius=6, height=30)
        pie.pack(fill="x", padx=12, pady=(0, 10))
        ctk.CTkLabel(
            pie,
            text="↑/↓ Navegar   ·   Enter Ejecutar   ·   Esc Cerrar   ·   Ctrl+1..7 Telemetría",
            font=font("mono_small"),
            text_color=P["texto_dim"],
        ).pack(side="left", padx=10, pady=5)

        self._var_query.trace_add("write", lambda *_: self._refrescar_lista())
        self.bind("<Escape>", lambda _e: self._cerrar())
        self.bind("<Down>", lambda _e: self._mover_seleccion(1))
        self.bind("<Up>", lambda _e: self._mover_seleccion(-1))
        self.bind("<Return>", lambda _e: self._ejecutar_seleccion())
        self._entry.bind("<Down>", lambda _e: self._mover_seleccion(1))
        self._entry.bind("<Up>", lambda _e: self._mover_seleccion(-1))
        self._entry.bind("<Return>", lambda _e: self._ejecutar_seleccion())

        self._refrescar_lista()
        self.after(10, lambda: self._entry.focus_set() if self.winfo_exists() else None)

    def _cerrar(self):
        try:
            self.grab_release()
        except Exception:
            pass
        try:
            self.destroy()
        except Exception:
            pass

    def _mover_seleccion(self, delta: int):
        if not self._filtradas:
            return "break"
        self._idx_sel = (self._idx_sel + delta) % len(self._filtradas)
        self._actualizar_resaltado()
        return "break"

    def _ejecutar_seleccion(self):
        if not self._filtradas:
            return "break"
        item = self._filtradas[self._idx_sel]
        self._ejecutar_item(item)
        return "break"

    def _ejecutar_item(self, item: dict):
        self._cerrar()
        fn = item.get("command")
        if callable(fn):
            self._app.after(10, fn)

    def _refrescar_lista(self):
        q = self._var_query.get().strip().lower()
        if not q:
            self._filtradas = list(self._acciones)
        else:
            tokens = q.split()
            res = []
            for a in self._acciones:
                hay = f"{a['title']} {a['group']} {a.get('keywords', '')}".lower()
                if all(tok in hay for tok in tokens):
                    res.append(a)
            self._filtradas = res

        self._idx_sel = 0
        for w in self._scroll.winfo_children():
            w.destroy()
        self._row_widgets.clear()

        if not self._filtradas:
            ctk.CTkLabel(
                self._scroll,
                text="Sin comandos coincidentes. Prueba con 'BIOS', 'CPU', 'Stress', 'Tickets' o 'Tienda'.",
                font=font("small"),
                text_color=P["texto_dim"],
            ).pack(pady=28)
            return

        radio = int(THEME_SPEC.get("radius_btn", 6))
        for idx, item in enumerate(self._filtradas):
            row = ctk.CTkFrame(
                self._scroll,
                fg_color="transparent",
                corner_radius=radio,
                border_width=1,
                border_color=P["card"],
            )
            row.pack(fill="x", pady=2, padx=2)

            ic = icono_ui(item.get("icon", "info"), color=P["texto_sec"], size=15)
            btn_t = ctk.CTkButton(
                row,
                text=f"  {item['title']}",
                image=ic,
                compound="left",
                command=lambda it=item: self._ejecutar_item(it),
                fg_color="transparent",
                hover_color=P["acento_bg"],
                text_color=P["texto"],
                font=font("small_bold"),
                anchor="w",
                corner_radius=radio,
                height=32,
            )
            btn_t._ic_ref = ic
            btn_t.pack(side="left", padx=(4, 4), pady=1, fill="x", expand=True)

            tag_txt = item.get("shortcut") or item["group"]
            lbl_g = ctk.CTkLabel(
                row,
                text=tag_txt,
                font=font("mono_small"),
                text_color=P["texto_dim"],
                anchor="e",
            )
            lbl_g.pack(side="right", padx=(4, 10), pady=4)
            btn_t.bind("<Enter>", lambda _e, i=idx: self._set_seleccion(i), add="+")
            self._row_widgets.append((row, btn_t, lbl_g))

        self._actualizar_resaltado()

    def _set_seleccion(self, idx: int):
        if 0 <= idx < len(self._filtradas) and idx != self._idx_sel:
            self._idx_sel = idx
            self._actualizar_resaltado()

    def _actualizar_resaltado(self):
        for i, (row, btn_t, lbl_g) in enumerate(self._row_widgets):
            try:
                if i == self._idx_sel:
                    row.configure(fg_color=P["acento_bg"], border_color=P["acento"])
                    btn_t.configure(text_color=P["texto"])
                    lbl_g.configure(text_color=P["acento"])
                else:
                    row.configure(fg_color="transparent", border_color=P["card"])
                    btn_t.configure(text_color=P["texto_sec"])
                    lbl_g.configure(text_color=P["texto_dim"])
            except Exception:
                pass


class WorkbenchShellMixin:
    """Mixin del shell nativo por SO con rail lateral 100% clicable y vistas embebidas al costado."""

    def _registrar_atajos_workbench(self) -> None:
        self.bind("<Control-k>", lambda _e: self.abrir_paleta_comandos())
        self.bind("<Control-K>", lambda _e: self.abrir_paleta_comandos())
        if sys.platform == "darwin":
            self.bind("<Command-k>", lambda _e: self.abrir_paleta_comandos())
            self.bind("<Command-K>", lambda _e: self.abrir_paleta_comandos())

        for idx, meta in enumerate(WORKBENCH_TABS, start=1):
            tab_id = meta["id"]
            self.bind(f"<Control-Key-{idx}>", lambda _e, t=tab_id: self._atajo_ir_tab(t))
            if sys.platform == "darwin":
                self.bind(f"<Command-Key-{idx}>", lambda _e, t=tab_id: self._atajo_ir_tab(t))

    def _atajo_ir_tab(self, tab_id: str) -> None:
        if getattr(self, "hardware_detectado", None) is not None and getattr(self, "dni_usuario_activo", None):
            self._ir_a_tab_dashboard(tab_id)

    def _workbench_activo(self) -> bool:
        tabs = getattr(self, "tabs_dashboard", None)
        dash = getattr(self, "_dashboard_frame", None)
        if tabs is None or dash is None:
            return False
        try:
            return bool(tabs.winfo_exists() and dash.winfo_exists())
        except Exception:
            return False

    def _set_actividad_topbar(self, activo: bool) -> None:
        bar = getattr(self, "_topbar_activity", None)
        if bar is None:
            return
        try:
            if not bar.winfo_exists():
                return
            if activo:
                bar.iniciar()
            else:
                bar.detener()
        except Exception:
            pass

    def _mostrar_vista_cacheada_en_workbench(self, view_id: str, titulo: str | None = None) -> bool:
        if not self._workbench_activo():
            return False
        dash = getattr(self, "_dashboard_frame", None)
        try:
            if dash is not None and dash.winfo_exists():
                dash.place(relx=0.5, rely=0.5, relwidth=1.0, relheight=1.0, anchor="center")
                dash.lift()
        except Exception:
            pass
        return self.tabs_dashboard.show_cached_embedded(view_id, titulo=titulo)

    def _ejecutar_con_skeleton(
        self,
        view_id: str,
        builder_fn: Callable[[], None],
        titulo: str | None = None,
        subtitulo: str = "Preparando telemetría e interfaz…",
    ) -> bool:
        """Muestra el Skeleton shimmer al instante (<2 ms) y ejecuta builder_fn en el siguiente tick."""
        if not self._workbench_activo():
            return False
        self.tabs_dashboard.run_with_skeleton(
            view_id,
            builder_fn=builder_fn,
            titulo=titulo,
            subtitulo=subtitulo,
        )
        return True

    def _montar_vista_en_workbench(
        self,
        view_id: str,
        titulo: str | None = None,
        cacheable: bool = False,
    ) -> ctk.CTkFrame | None:
        """
        Asegura que el Shell Workbench esté montado y devuelve el panel derecho
        al costado del rail lateral para renderizar la vista solicitada.
        """
        if getattr(self, "hardware_detectado", None) is None and not self._workbench_activo():
            return None
        if not self._workbench_activo():
            self.pantalla_dashboard()
        else:
            dash = getattr(self, "_dashboard_frame", None)
            try:
                if dash is not None and dash.winfo_exists():
                    dash.place(relx=0.5, rely=0.5, relwidth=1.0, relheight=1.0, anchor="center")
                    dash.lift()
            except Exception:
                pass
        if not self._workbench_activo():
            return None
        return self.tabs_dashboard.mount_embedded(view_id, titulo=titulo, cacheable=cacheable)

    def abrir_paleta_comandos(self) -> None:
        prev = getattr(self, "_command_palette_win", None)
        if prev is not None:
            try:
                if prev.winfo_exists():
                    prev.focus_force()
                    return
            except Exception:
                pass
        self._command_palette_win = CommandPaletteModal(self)

    def _obtener_owned_items_usuario(self) -> list[str]:
        info = getattr(self, "usuario_activo_info", {}) or {}
        owned = info.get("owned_items")
        if isinstance(owned, (list, set, tuple)):
            return [str(x) for x in owned if x]
        return []

    def _obtener_catalogo_comandos(self) -> list[dict]:
        comandos: list[dict] = []
        tiene_dash = bool(getattr(self, "hardware_detectado", None) is not None and getattr(self, "dni_usuario_activo", None))

        if tiene_dash:
            for meta in WORKBENCH_TABS:
                tid = meta["id"]
                comandos.append({
                    "title": f"Ir a {meta['label']}",
                    "group": "Telemetría",
                    "icon": meta["icon"],
                    "shortcut": f"Ctrl+{meta['keycap']}",
                    "keywords": f"{tid} {meta['subtitle']}",
                    "command": lambda t=tid: self._ir_a_tab_dashboard(t),
                })

            comandos.extend([
                {
                    "title": "Iniciar Árbol de Diagnóstico Guiado",
                    "group": "Diagnóstico",
                    "icon": "tree",
                    "keywords": "arbol sintomas falla paso a paso",
                    "command": self.iniciar_diagnostico,
                },
                {
                    "title": "Abrir Diagnóstico Multisíntoma",
                    "group": "Diagnóstico",
                    "icon": "multisymptom",
                    "keywords": "multisintoma combinaciones probabilidad",
                    "command": self.pantalla_multisintoma,
                },
                {
                    "title": "Abrir Buscador Asistido IA",
                    "group": "Diagnóstico",
                    "icon": "ai_search",
                    "keywords": "buscador inteligencia artificial texto libre",
                    "command": self.pantalla_buscador,
                },
                {
                    "title": "Ejecutar Micro-Stress Test de CPU",
                    "group": "Diagnóstico",
                    "icon": "stress",
                    "keywords": "stress cpu temperatura throttling carga",
                    "command": self.pantalla_stress_test,
                },
                {
                    "title": "Ejecutar Autodiagnóstico Express",
                    "group": "Telemetría",
                    "icon": "bolt",
                    "keywords": "autodiagnostico express salud rapido",
                    "command": self._abrir_modal_autodiagnostico_express,
                },
                {
                    "title": "Abrir Mapa 2D de Hardware",
                    "group": "Visualización",
                    "icon": "map2d",
                    "keywords": "mapa 2d placa componentes esquema",
                    "command": lambda: self._abrir_mapa_desde_vista("", self.pantalla_dashboard),
                },
                {
                    "title": "Abrir Gemelo Digital 3D",
                    "group": "Visualización",
                    "icon": "twin3d",
                    "keywords": "gemelo 3d web3d visor",
                    "command": self.abrir_visor_3d,
                },
                {
                    "title": "Guardar Ticket de Escaneo Actual",
                    "group": "Acción",
                    "icon": "save",
                    "keywords": "guardar ticket nube supabase reporte",
                    "command": self._guardar_escaneo_manual,
                },
                {
                    "title": "Re-escanear Hardware del Equipo",
                    "group": "Acción",
                    "icon": "refresh",
                    "keywords": "reescanear actualizar sensores",
                    "command": self._reescanear_rapido,
                },
                {
                    "title": "Abrir Mis Tickets Privados (PDF / QR)",
                    "group": "Cuenta",
                    "icon": "tickets",
                    "keywords": "tickets reportes historial pdf qr",
                    "command": self.modal_mis_tickets,
                },
                {
                    "title": "Mi Cuenta, Perfil Vivo y Tienda PRO",
                    "group": "Cuenta",
                    "icon": "account",
                    "keywords": "perfil cuenta tienda pro arco dispositivos avatar",
                    "command": self.modal_mi_cuenta,
                },
                {
                    "title": f"Estilos de Sistema Operativo (Tienda · {OS_THEME_PRICE_LABEL})",
                    "group": "Tienda PRO",
                    "icon": "palette",
                    "shortcut": OS_THEME_PRICE_LABEL,
                    "keywords": "tema estilo windows macos linux comprar tienda apariencia",
                    "command": lambda: self.modal_mi_cuenta(tab_inicial="Estilo de SO"),
                },
                {
                    "title": "Enviar Sugerencias",
                    "group": "Utilidad",
                    "icon": "feedback",
                    "keywords": "sugerencias feedback comentario",
                    "command": self.modal_sugerencias,
                },
                {
                    "title": "Política de Privacidad y Marco Legal",
                    "group": "Utilidad",
                    "icon": "shield",
                    "keywords": "privacidad legal terminos arco",
                    "command": self.modal_politica_privacidad,
                },
            ])

        comandos.append({
            "title": "Alternar Pantalla Completa",
            "group": "Ventana",
            "icon": "fullscreen",
            "shortcut": "F11",
            "keywords": "ventana pantalla completa fullscreen",
            "command": self.alternar_pantalla_completa,
        })
        return comandos

    def cambiar_perfil_so(
        self,
        preferencia: str,
        notificar: bool = True,
        validar_compra: bool = True,
        owned_items: list[str] | set[str] | None = None,
    ) -> str:
        """
        Aplica un estilo de SO únicamente si corresponde al sistema operativo nativo
        o si el usuario posee el paquete premium de S/ 10.00 validado por el servidor.
        """
        objetivo = normalizar_perfil_so(preferencia)
        if validar_compra:
            owned = owned_items if owned_items is not None else self._obtener_owned_items_usuario()
            if not estilo_so_desbloqueado(objetivo, owned_items=owned):
                if notificar:
                    toast(
                        self,
                        f"El estilo {OS_THEMES[objetivo]['spec']['short_name']} es un paquete premium ({OS_THEME_PRICE_LABEL}). "
                        "Adquiérelo en Mi Cuenta → Estilo de SO.",
                        tipo="warn",
                        duracion_ms=3800,
                    )
                return obtener_perfil_so_activo()

        tab_prev = None
        if hasattr(self, "tabs_dashboard") and self.tabs_dashboard is not None:
            try:
                if self.tabs_dashboard.winfo_exists():
                    tab_prev = self.tabs_dashboard.get()
            except Exception:
                tab_prev = None

        perfil = aplicar_perfil_so(preferencia, persistir=True)
        limpiar_cache_iconos()
        try:
            self.configure(fg_color=P["bg"])
        except Exception:
            pass
        aplicar_chrome_nativo_ventana(self, perfil)

        vista = getattr(self, "_vista_activa_id", "login")
        if getattr(self, "hardware_detectado", None) is not None and getattr(self, "dni_usuario_activo", None):
            self._dashboard_frame = None
            self._dashboard_cache_key = None
            self.pantalla_dashboard(forzar_reconstruccion=True)
            if tab_prev and tab_prev in WORKBENCH_TAB_BY_ID:
                self._ir_a_tab_dashboard(tab_prev)
            elif vista == "multisintoma":
                self.pantalla_multisintoma()
            elif vista == "buscador":
                self.pantalla_buscador()
            elif vista == "stress":
                self.pantalla_stress_test()
            elif vista == "arbol":
                self.pantalla_diagnostico()
            elif vista == "mapa2d":
                self.pantalla_hardware_map("")
            elif vista == "tickets":
                self.modal_mis_tickets()
            elif vista == "cuenta":
                self.modal_mi_cuenta(tab_inicial="Estilo de SO")
        else:
            if vista == "registro":
                self.pantalla_registro()
            elif vista == "recuperar":
                self.pantalla_recuperar_password()
            else:
                self.pantalla_login()

        if notificar:
            etiqueta_tema = str(THEME_SPEC.get("display_name", perfil))
            sufijo = " (Nativo)" if obtener_preferencia_so() == "auto" else ""
            toast(self, f"Estilo activo: {etiqueta_tema}{sufijo}", tipo="ok", duracion_ms=2600)
        return perfil

    def _sincronizar_estilo_so_con_cuenta(self, owned_items: list[str] | set[str] | None = None) -> None:
        """Si el usuario guardó un estilo comprado y sigue siendo titular en el servidor, lo aplica."""
        pref = cargar_preferencia_so()
        if pref == "auto":
            return
        owned = owned_items if owned_items is not None else self._obtener_owned_items_usuario()
        if estilo_so_desbloqueado(pref, owned_items=owned):
            if normalizar_perfil_so(pref) != obtener_perfil_so_activo():
                self.cambiar_perfil_so(pref, notificar=False, validar_compra=True, owned_items=owned)
        else:
            if obtener_perfil_so_activo() != detectar_so_nativo():
                self.cambiar_perfil_so("auto", notificar=False, validar_compra=False)

    def _construir_shell_dashboard(self, hw: dict, score: int, t_score: str, lbl_score: str):
        """
        Construye el marco Workbench persistente del SO activo:
          - Rail lateral izquierdo con botones CTkButton 100% clicables para TODAS las vistas
          - Barra superior unificada (limpia, sin selector gratuito de SO)
          - Escenario derecho donde se montan tanto Telemetría como Diagnóstico, Mapa 2D, Tickets y Cuenta
        """
        perfil = obtener_perfil_so_activo()
        spec = THEME_SPEC
        radio_btn = int(spec.get("radius_btn", 6))
        rail_w = int(spec.get("rail_width", 234))

        aplicar_chrome_nativo_ventana(self, perfil)

        root_shell = ctk.CTkFrame(self, corner_radius=0, fg_color=P["bg"], border_width=0)
        root_shell.place(relx=0.5, rely=0.5, relwidth=1.0, relheight=1.0, anchor="center")

        # ── 1. RAIL LATERAL IZQUIERDO ──────────────────────────────────────────
        rail = ctk.CTkFrame(root_shell, width=rail_w, corner_radius=0, fg_color=P["rail"], border_width=0)
        rail.pack(side="left", fill="y")
        rail.pack_propagate(False)

        ctk.CTkFrame(root_shell, width=1, fg_color=P["borde"], corner_radius=0).pack(side="left", fill="y")

        rail_head = ctk.CTkFrame(rail, fg_color="transparent")
        rail_head.pack(fill="x", padx=12, pady=(10, 6))

        if spec.get("show_traffic_lights"):
            semaforo = ctk.CTkFrame(rail_head, fg_color="transparent")
            semaforo.pack(anchor="w", pady=(0, 6))
            for col_dot in ("#FF5F56", "#FFBD2E", "#27C93F"):
                ctk.CTkFrame(semaforo, width=10, height=10, corner_radius=5, fg_color=col_dot).pack(
                    side="left", padx=(0, 6)
                )
            ctk.CTkLabel(
                semaforo, text="Instruments", font=font("caption"), text_color=P["texto_dim"]
            ).pack(side="left", padx=(4, 0))

        brand_row = ctk.CTkFrame(rail_head, fg_color="transparent")
        brand_row.pack(fill="x")
        ic_brand = icono_ui(
            "os_windows" if perfil == "windows" else ("os_macos" if perfil == "macos" else "os_linux"),
            color=P["acento"],
            size=18,
        )
        lbl_brand_ic = ctk.CTkLabel(
            brand_row,
            text="",
            image=ic_brand,
            width=30,
            height=30,
            corner_radius=radio_btn,
            fg_color=P["acento_bg"],
        )
        lbl_brand_ic._ic_ref = ic_brand
        lbl_brand_ic.pack(side="left", padx=(0, 9))

        brand_txt = ctk.CTkFrame(brand_row, fg_color="transparent")
        brand_txt.pack(side="left", fill="x", expand=True)
        ctk.CTkLabel(
            brand_txt, text="IndiServ Analytica", font=font("h3"), text_color=P["texto"], anchor="w"
        ).pack(anchor="w")
        ctk.CTkLabel(
            brand_txt,
            text=str(spec.get("subtitle", "Hardware Workbench")),
            font=font("caption"),
            text_color=P["texto_dim"],
            anchor="w",
        ).pack(anchor="w")

        ctk.CTkFrame(rail, height=1, fg_color=P["borde"], corner_radius=0).pack(
            fill="x", padx=12, pady=(4, 4)
        )

        rail_scroll = ctk.CTkScrollableFrame(
            rail,
            fg_color="transparent",
            scrollbar_button_color=P["neutro"],
            scrollbar_button_hover_color=P["neutro_h"],
        )
        rail_scroll.pack(fill="both", expand=True, padx=4, pady=2)
        habilitar_scroll_fluido(rail_scroll)

        self._rail_nav_items: dict[str, dict] = {}
        self._rail_active_prev: str | None = None

        # Grupo 1: TELEMETRÍA
        overline(rail_scroll, "Telemetría").pack(anchor="w", padx=8, pady=(2, 2))
        for meta in WORKBENCH_TABS:
            tid = meta["id"]
            self._crear_item_rail_nav(
                rail_scroll,
                item_id=tid,
                label=meta["label"],
                ic_name=meta["icon"],
                comando=lambda t=tid: self._ir_a_tab_dashboard(t),
                keycap=meta["keycap"] if spec.get("show_keycaps") else None,
            )

        ctk.CTkFrame(rail_scroll, height=1, fg_color=P["borde"], corner_radius=0).pack(
            fill="x", padx=8, pady=5
        )

        # Grupo 2: DIAGNÓSTICO EXPERTO (todas embebidas al costado del rail)
        overline(rail_scroll, "Diagnóstico Experto").pack(anchor="w", padx=8, pady=(0, 2))
        diag_items = (
            ("arbol", "Árbol de Diagnóstico", "tree", self.iniciar_diagnostico, P["primario"]),
            ("multisintoma", "Multisíntoma", "multisymptom", self.pantalla_multisintoma, P["acento"]),
            ("buscador", "Buscador Asistido IA", "ai_search", self.pantalla_buscador, P["azul_h"]),
            ("stress", "Micro-Stress CPU", "stress", self.pantalla_stress_test, P["violeta_h"]),
        )
        for item_id, lbl_txt, ic_name, cmd_fn, accent_col in diag_items:
            self._crear_item_rail_nav(
                rail_scroll,
                item_id=item_id,
                label=lbl_txt,
                ic_name=ic_name,
                comando=cmd_fn,
                accent_color=accent_col,
            )

        ctk.CTkFrame(rail_scroll, height=1, fg_color=P["borde"], corner_radius=0).pack(
            fill="x", padx=8, pady=5
        )

        # Grupo 3: VISUALIZACIÓN Y CUENTA (embebidas al costado del rail)
        overline(rail_scroll, "Visualización y Cuenta").pack(anchor="w", padx=8, pady=(0, 2))
        viz_items = (
            ("mapa2d", "Mapa 2D Hardware", "map2d", lambda: self._abrir_mapa_desde_vista("", self.pantalla_dashboard), P["ambar"]),
            ("twin3d", "Gemelo Digital 3D", "twin3d", self.abrir_visor_3d, P["acento"]),
            ("tickets", "Mis Tickets Privados", "tickets", self.modal_mis_tickets, P["primario"]),
            ("cuenta", "Mi Cuenta y Tienda", "account", self.modal_mi_cuenta, P["acento"]),
        )
        for item_id, lbl_txt, ic_name, cmd_fn, accent_col in viz_items:
            self._crear_item_rail_nav(
                rail_scroll,
                item_id=item_id,
                label=lbl_txt,
                ic_name=ic_name,
                comando=cmd_fn,
                accent_color=accent_col,
            )

        # Footer del Rail: Medidor de Salud + utilidades rápidas
        rail_foot = ctk.CTkFrame(rail, fg_color=P["surface"], corner_radius=0)
        rail_foot.pack(side="bottom", fill="x")
        ctk.CTkFrame(rail_foot, height=1, fg_color=P["borde"], corner_radius=0).pack(fill="x")

        salud_box = ctk.CTkFrame(rail_foot, fg_color="transparent")
        salud_box.pack(fill="x", padx=12, pady=(8, 6))
        salud_top = ctk.CTkFrame(salud_box, fg_color="transparent")
        salud_top.pack(fill="x")
        ctk.CTkLabel(
            salud_top, text="Índice de Salud", font=font("caption"), text_color=P["texto_dim"]
        ).pack(side="left")
        col_sc = P["primario"] if score >= 80 else (P["ambar"] if score >= 55 else P["rojo"])
        ctk.CTkLabel(
            salud_top, text=f"{score}/100", font=font("mono_bold"), text_color=col_sc
        ).pack(side="right")
        bar_sc = ctk.CTkProgressBar(
            salud_box, height=5, corner_radius=3, fg_color=P["card"], progress_color=col_sc
        )
        bar_sc.pack(fill="x", pady=(4, 0))
        bar_sc.set(max(0.0, min(1.0, score / 100.0)))

        util_row = ctk.CTkFrame(rail_foot, fg_color="transparent")
        util_row.pack(fill="x", padx=10, pady=(2, 10))
        for col in range(3):
            util_row.grid_columnconfigure(col, weight=1, uniform="rail_util")

        boton(
            util_row, "Ideas", self.modal_sugerencias,
            variante="fantasma", icono="feedback", icono_size=13, height=28, font=font("caption"),
        ).grid(row=0, column=0, sticky="ew", padx=(0, 3))
        boton(
            util_row, "Legal", self.modal_politica_privacidad,
            variante="fantasma", icono="shield", icono_size=13, height=28, font=font("caption"),
        ).grid(row=0, column=1, sticky="ew", padx=2)
        boton(
            util_row, "Salir", self.cerrar_sesion,
            variante="peligro", icono="logout", icono_size=13, icono_color="#fca5a5", height=28, font=font("caption"),
        ).grid(row=0, column=2, sticky="ew", padx=(3, 0))

        # ── 2. COLUMNA DERECHA (TOPBAR UNIFICADA + ESCENARIO DE VISTAS) ───────
        main_col = ctk.CTkFrame(root_shell, fg_color=P["bg"], corner_radius=0)
        main_col.pack(side="left", fill="both", expand=True)

        topbar = ctk.CTkFrame(main_col, fg_color=P["header"], corner_radius=0, height=54)
        topbar.pack(side="top", fill="x")
        topbar.pack_propagate(False)
        self._topbar_activity = BarraActividadTopbar(main_col, alto=2)
        self._topbar_activity.pack(side="top", fill="x")

        tb_izq = ctk.CTkFrame(topbar, fg_color="transparent")
        tb_izq.pack(side="left", padx=(16, 8), fill="y")

        self._lbl_workbench_title = ctk.CTkLabel(
            tb_izq, text="Resumen y Salud", font=font("h2"), text_color=P["texto"]
        )
        self._lbl_workbench_title.pack(side="left")

        Badge(tb_izq, f"ID {self.dni_usuario_activo or 'LOCAL'}", tipo="info").pack(side="left", padx=(10, 0))
        Badge(tb_izq, lbl_score, tipo=t_score).pack(side="left", padx=(6, 0))

        tb_der = ctk.CTkFrame(topbar, fg_color="transparent")
        tb_der.pack(side="right", padx=(6, 14), fill="y")

        self._lbl_topbar_avatar = ctk.CTkLabel(
            tb_der,
            text="",
            width=30,
            height=30,
            corner_radius=15,
            fg_color=P["card_alt"],
            text_color=P["acento"],
            font=font("small_bold"),
            cursor="hand2",
        )
        self._lbl_topbar_avatar.pack(side="right", padx=(8, 0))
        self._lbl_topbar_avatar.bind("<Button-1>", lambda _e: self.modal_mi_cuenta())
        self._refrescar_avatar_topbar()

        self._btn_fullscreen = boton(
            tb_der,
            "",
            self.alternar_pantalla_completa,
            variante="util",
            icono="exit_fullscreen" if self._es_pantalla_completa else "fullscreen",
            icono_size=14,
            width=34,
            height=30,
            font=font("small"),
        )
        self._btn_fullscreen.pack(side="right", padx=(4, 0))

        boton(
            tb_der,
            "",
            self._reescanear_rapido,
            variante="util",
            icono="refresh",
            icono_size=14,
            width=34,
            height=30,
            hover_border_color=P["acento"],
        ).pack(side="right", padx=(4, 0))

        boton(
            tb_der,
            "Guardar",
            self._guardar_escaneo_manual,
            variante="primario",
            icono="save",
            icono_size=14,
            width=98,
            height=30,
            font=font("small_bold"),
        ).pack(side="right", padx=(6, 0))

        # Centro del Topbar: Disparador interactivo Ctrl+K / ⌘K (usando CTkButton real para 100% fiabilidad)
        tb_mid = ctk.CTkFrame(topbar, fg_color="transparent")
        tb_mid.pack(side="left", fill="x", expand=True, padx=12)

        shortcut_lbl = str(spec.get("shortcut_label", "Ctrl+K"))
        ic_cmd = icono_ui("search", color=P["texto_dim"], size=13)
        btn_cmd = ctk.CTkButton(
            tb_mid,
            text=f"  Buscar vista, diagnóstico, BIOS o tienda...   [{shortcut_lbl}]",
            image=ic_cmd,
            compound="left",
            command=self.abrir_paleta_comandos,
            fg_color=P["surface"],
            hover_color=P["card_alt"],
            border_width=1,
            border_color=P["borde"],
            text_color=P["texto_sec"],
            font=font("small"),
            anchor="w",
            corner_radius=radio_btn,
            height=30,
        )
        btn_cmd._ic_ref = ic_cmd
        btn_cmd.pack(fill="x", expand=True, pady=12, padx=4)

        # Sub-barra segmentada exclusiva del estilo macOS Instruments
        self._macos_seg_btns: dict[str, ctk.CTkButton] = {}
        if spec.get("show_segmented_bar"):
            sub_bar = ctk.CTkFrame(main_col, fg_color=P["surface"], corner_radius=0, height=38)
            sub_bar.pack(side="top", fill="x")
            sub_bar.pack_propagate(False)
            ctk.CTkFrame(main_col, height=1, fg_color=P["borde"], corner_radius=0).pack(
                side="top", fill="x"
            )
            seg_wrap = ctk.CTkFrame(
                sub_bar,
                fg_color=P["card"],
                corner_radius=8,
                border_width=1,
                border_color=P["borde"],
            )
            seg_wrap.pack(pady=5)
            for meta in WORKBENCH_TABS:
                tid = meta["id"]
                b = ctk.CTkButton(
                    seg_wrap,
                    text=meta["short"],
                    command=lambda t=tid: self._ir_a_tab_dashboard(t),
                    fg_color="transparent",
                    hover_color=P["card_alt"],
                    text_color=P["texto_sec"],
                    corner_radius=6,
                    height=24,
                    width=76,
                    font=font("caption"),
                )
                b.pack(side="left", padx=2, pady=2)
                self._macos_seg_btns[tid] = b

        stage = ctk.CTkFrame(main_col, fg_color=P["bg"], corner_radius=0)
        stage.pack(side="top", fill="both", expand=True, padx=14, pady=(10, 12))

        self.tabs_dashboard = _WorkbenchTabsProxy(self, stage)
        self._sincronizar_indicadores_workbench("General")
        return root_shell

    def _crear_item_rail_nav(
        self,
        parent,
        item_id: str,
        label: str,
        ic_name: str,
        comando: Callable,
        accent_color: str | None = None,
        keycap: str | None = None,
    ) -> None:
        """Crea un ítem del rail lateral basado en CTkButton nativo para clic instantáneo y 0 fallos."""
        spec = THEME_SPEC
        radio = int(spec.get("radius_btn", 6))
        row = ctk.CTkFrame(
            parent,
            fg_color="transparent",
            corner_radius=radio,
            border_width=1,
            border_color=P["rail"],
            height=30,
        )
        row.pack(fill="x", pady=1, padx=2)
        row.pack_propagate(False)

        ind = ctk.CTkFrame(row, width=3, height=16, corner_radius=2, fg_color="transparent")
        ind.pack(side="left", padx=(3, 2), pady=6)

        col_ic_idle = accent_color or P["texto_sec"]
        ic_inactive = icono_ui(ic_name, color=col_ic_idle, size=15)
        ic_active = icono_ui(ic_name, color=P["acento"], size=15)

        keycap_btn = None
        if keycap:
            keycap_btn = ctk.CTkButton(
                row,
                text=f"[{keycap}]",
                command=comando,
                fg_color="transparent",
                hover_color=P["card_alt"],
                text_color=P["texto_dim"],
                font=font("mono_small"),
                width=28,
                height=26,
                corner_radius=4,
            )
            keycap_btn.pack(side="right", padx=(0, 3), pady=1)

        btn = ctk.CTkButton(
            row,
            text=f"  {label}",
            image=ic_inactive,
            compound="left",
            command=comando,
            fg_color="transparent",
            hover_color=P["card_alt"],
            text_color=P["texto_sec"],
            font=font("small"),
            anchor="w",
            corner_radius=max(4, radio - 1),
            height=26,
        )
        btn.pack(side="left", fill="both", expand=True, padx=(1, 2), pady=1)

        self._rail_nav_items[item_id] = {
            "row": row,
            "ind": ind,
            "btn": btn,
            "keycap": keycap_btn,
            "ic_inactive": ic_inactive,
            "ic_active": ic_active,
        }

    def _aplicar_estilo_item_rail(self, iid: str, activo: bool, ind_style: str) -> None:
        item = getattr(self, "_rail_nav_items", {}).get(iid)
        if not item:
            return
        row = item["row"]
        ind = item["ind"]
        btn = item["btn"]
        kcap = item["keycap"]
        try:
            if not row.winfo_exists():
                return
            if activo:
                if ind_style == "bar_left":
                    row.configure(fg_color=P["card_alt"], border_color=P["borde"])
                    ind.configure(fg_color=P["acento"])
                elif ind_style == "pill":
                    row.configure(fg_color=P["acento_bg"], border_color=P["borde"])
                    ind.configure(fg_color="transparent")
                else:
                    row.configure(fg_color=P["acento_bg"], border_color=P["acento"])
                    ind.configure(fg_color=P["acento"])
                btn.configure(
                    text_color=P["texto"],
                    font=font("small_bold"),
                    image=item["ic_active"],
                )
                if kcap is not None:
                    kcap.configure(text_color=P["acento"])
            else:
                row.configure(fg_color="transparent", border_color=P["rail"])
                ind.configure(fg_color="transparent")
                btn.configure(
                    text_color=P["texto_sec"],
                    font=font("small"),
                    image=item["ic_inactive"],
                )
                if kcap is not None:
                    kcap.configure(text_color=P["texto_dim"])
        except Exception:
            pass

    def _sincronizar_indicadores_workbench(
        self, active_id: str, titulo_override: str | None = None
    ) -> None:
        prev_id = getattr(self, "_rail_active_prev", None)
        self._tab_activa_id = active_id
        titulo = titulo_override or WORKBENCH_VIEW_TITLES.get(active_id, "Resumen y Salud")
        lbl_t = getattr(self, "_lbl_workbench_title", None)
        if lbl_t is not None:
            try:
                if lbl_t.winfo_exists():
                    lbl_t.configure(text=titulo)
            except Exception:
                pass

        ind_style = str(THEME_SPEC.get("rail_indicator", "bar_left"))
        if prev_id is None:
            # Inicialización única: solo resaltar el activo (los demás ya nacen en estado inactivo)
            self._aplicar_estilo_item_rail(active_id, True, ind_style)
        elif prev_id != active_id:
            # Actualización diferencial: solo 2 ítems (anterior + nuevo) en vez de los 15
            self._aplicar_estilo_item_rail(prev_id, False, ind_style)
            self._aplicar_estilo_item_rail(active_id, True, ind_style)

        seg_btns = getattr(self, "_macos_seg_btns", {})
        if seg_btns:
            if prev_id in seg_btns and prev_id != active_id:
                try:
                    if seg_btns[prev_id].winfo_exists():
                        seg_btns[prev_id].configure(fg_color="transparent", text_color=P["texto_sec"])
                except Exception:
                    pass
            if active_id in seg_btns:
                try:
                    if seg_btns[active_id].winfo_exists():
                        seg_btns[active_id].configure(fg_color=P["acento_bg"], text_color=P["acento"])
                except Exception:
                    pass

        self._rail_active_prev = active_id
