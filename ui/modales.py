"""
ui/modales.py — Modales flotantes (Gemelo 3D, Reporte Final, Privacidad, Flota/Tickets y Sugerencias).
"""

from __future__ import annotations

import base64
import html as _html
import io
import json
import os
import random
import sys
import threading
import webbrowser
from tkinter import filedialog
import customtkinter as ctk
from PIL import Image, ImageDraw, ImageFont, ImageOps

from core.cloud_gateway import CloudGateway
from core.diagnostico import EvaluadorTelemetria, obtener_dictamen
from core.gemelo_digital import abrir_gemelo_digital
from core.legal import POLITICA_PRIVACIDAD_TEXTO, VERSION_POLITICA
from core.security import clear_session_token, generate_secure_ticket_id
from core.os_chrome import (
    OS_THEMES,
    OS_THEME_BY_ITEM_ID,
    OS_THEME_ITEM_IDS,
    OS_THEME_PRICE_LABEL,
    detectar_so_nativo,
    estilo_so_desbloqueado,
    item_id_estilo_so,
)
from core.ui_icons import icono_ui
from core.ui_theme import (
    P,
    F_H1, F_H2, F_H3, F_SMALL, F_CAPTION,
    Badge,
    boton,
    font,
    obtener_perfil_so_activo,
    obtener_preferencia_so,
    tarjeta,
    entrada,
    overline,
    estilo_combo,
    estilo_tabview,
    estilo_textbox,
    estilizar_toplevel,
    habilitar_scroll_fluido,
    toast,
)

COLOR_OK = P["primario"]
COLOR_ERR = P["rojo"]


def _decodificar_data_uri_rgba(data_uri: str | None) -> Image.Image | None:
    """Decodifica un Data URI base64 en PIL.Image RGBA con límite anti-DecompressionBomb."""
    raw = str(data_uri or "").strip()
    if not raw.startswith("data:image/") or ";base64," not in raw:
        return None
    try:
        b64 = raw.split(";base64,", 1)[1]
        prev_max = Image.MAX_IMAGE_PIXELS
        Image.MAX_IMAGE_PIXELS = 4_000_000
        try:
            with Image.open(io.BytesIO(base64.b64decode(b64))) as im:
                if im.width > 2048 or im.height > 2048 or (im.width * im.height) > 4_000_000:
                    return None
                return im.convert("RGBA")
        finally:
            Image.MAX_IMAGE_PIXELS = prev_max
    except Exception:
        return None


def _render_avatar_cosmetic_ctk(
    avatar_data: str | None,
    initials: str,
    frame_id: str,
    size: int = 92,
) -> ctk.CTkImage:
    """Renderiza el avatar circular + accesorio/marco equipado o en vista previa (HiDPI 2x)."""
    s = size * 2
    canvas = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    pad = max(12, int(s * 0.12))
    inner = s - (pad * 2)

    base_im = _decodificar_data_uri_rgba(avatar_data)
    if base_im is not None:
        fitted = ImageOps.fit(base_im, (inner, inner), Image.Resampling.LANCZOS)
    else:
        fitted = Image.new("RGBA", (inner, inner), (25, 34, 53, 255))
        d_txt = ImageDraw.Draw(fitted)
        txt = (initials or "OP")[:2].upper()
        try:
            font = ImageFont.truetype("segoeui.ttf", int(inner * 0.36))
        except Exception:
            font = ImageFont.load_default()
        bbox = d_txt.textbbox((0, 0), txt, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        d_txt.text(((inner - tw) // 2, (inner - th) // 2 - 2), txt, fill=(103, 232, 249, 255), font=font)

    mask = Image.new("L", (inner, inner), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, inner - 1, inner - 1), fill=255)
    canvas.paste(fitted, (pad, pad), mask)

    draw = ImageDraw.Draw(canvas)
    ring_colors = {
        "frame_none": (34, 211, 238, 120),
        "frame_cyber_cyan": (34, 211, 238, 255),
        "frame_thermal_pulse": (245, 158, 11, 255),
        "frame_matrix_ring": (16, 185, 129, 255),
        "frame_gold_analytica": (251, 191, 36, 255),
        "frame_neon_cat_ears": (232, 121, 249, 255),
        "frame_royal_crown": (251, 191, 36, 255),
        "frame_pixel_visor": (34, 211, 238, 255),
        "frame_plasma_orbit": (168, 85, 247, 255),
        "frame_emerald_wings": (52, 211, 153, 255),
        "frame_sakura_halo": (244, 114, 182, 255),
    }
    rc = ring_colors.get(frame_id, ring_colors["frame_none"])
    rw = 4 if frame_id != "frame_none" else 3
    draw.ellipse((pad, pad, pad + inner - 1, pad + inner - 1), outline=rc, width=rw)

    if frame_id == "frame_thermal_pulse":
        draw.ellipse((pad - 5, pad - 5, pad + inner + 4, pad + inner + 4), outline=(239, 68, 68, 175), width=3)
    elif frame_id in ("frame_matrix_ring", "frame_gold_analytica"):
        draw.ellipse((pad - 5, pad - 5, pad + inner + 4, pad + inner + 4), outline=rc, width=2)
    elif frame_id == "frame_neon_cat_ears":
        draw.polygon([(pad + 6, pad + 26), (pad - 4, 4), (pad + 34, pad + 8)], fill=(15, 23, 42, 245), outline=(34, 211, 238, 255), width=3)
        draw.polygon([(pad + 8, pad + 20), (pad + 2, 10), (pad + 25, pad + 12)], fill=(232, 121, 249, 220))
        draw.polygon([(s - pad - 6, pad + 26), (s - pad + 4, 4), (s - pad - 34, pad + 8)], fill=(15, 23, 42, 245), outline=(34, 211, 238, 255), width=3)
        draw.polygon([(s - pad - 8, pad + 20), (s - pad - 2, 10), (s - pad - 25, pad + 12)], fill=(232, 121, 249, 220))
    elif frame_id == "frame_royal_crown":
        cx = s // 2
        pts = [(cx - 34, pad + 6), (cx - 28, 6), (cx - 12, 18), (cx, 2), (cx + 12, 18), (cx + 28, 6), (cx + 34, pad + 6)]
        draw.polygon(pts, fill=(251, 191, 36, 255), outline=(254, 240, 138, 255), width=2)
        draw.rectangle((cx - 34, pad + 2, cx + 34, pad + 9), fill=(217, 119, 6, 255))
        draw.ellipse((cx - 4, 12, cx + 4, 20), fill=(34, 211, 238, 255))
    elif frame_id == "frame_pixel_visor":
        vy = pad + int(inner * 0.28)
        vh = int(inner * 0.22)
        draw.rounded_rectangle((pad + 6, vy, pad + inner - 6, vy + vh), radius=8, fill=(6, 182, 212, 115), outline=(34, 211, 238, 255), width=3)
        draw.line((pad + 18, vy + vh // 2, s // 2 - 8, vy + vh // 2), fill=(165, 243, 252, 255), width=3)
        draw.line((s // 2 + 8, vy + vh // 2, pad + inner - 18, vy + vh // 2), fill=(165, 243, 252, 255), width=3)
    elif frame_id == "frame_plasma_orbit":
        draw.arc((4, int(s * 0.28), s - 4, int(s * 0.72)), start=0, end=360, fill=(168, 85, 247, 230), width=3)
        draw.ellipse((s - 18, int(s * 0.42), s - 6, int(s * 0.54)), fill=(34, 211, 238, 255))
        draw.ellipse((6, int(s * 0.48), 16, int(s * 0.58)), fill=(244, 114, 182, 255))
    elif frame_id == "frame_emerald_wings":
        cy = s // 2
        draw.polygon([(pad + 4, cy - 4), (2, cy - 28), (12, cy - 8), (0, cy + 4), (16, cy + 12), (6, cy + 26), (pad + 6, cy + 16)], fill=(16, 185, 129, 130), outline=(52, 211, 153, 255), width=2)
        draw.polygon([(s - pad - 4, cy - 4), (s - 2, cy - 28), (s - 12, cy - 8), (s, cy + 4), (s - 16, cy + 12), (s - 6, cy + 26), (s - pad - 6, cy + 16)], fill=(16, 185, 129, 130), outline=(52, 211, 153, 255), width=2)
    elif frame_id == "frame_sakura_halo":
        cx = s // 2
        draw.ellipse((cx - 42, 4, cx + 42, 20), outline=(249, 168, 212, 255), width=4)
        draw.ellipse((pad - 2, pad + 6, pad + 8, pad + 16), fill=(244, 114, 182, 255))
        draw.ellipse((s - pad - 8, pad + 4, s - pad + 2, pad + 14), fill=(34, 211, 238, 255))
        draw.ellipse((s - pad - 4, s - pad - 14, s - pad + 6, s - pad - 4), fill=(251, 207, 232, 255))

    return ctk.CTkImage(light_image=canvas, dark_image=canvas, size=(size, size))


def _render_banner_cosmetic_ctk(
    banner_data: str | None,
    overlay_id: str,
    width: int = 620,
    height: int = 116,
    radius: int = 10,
) -> ctk.CTkImage:
    """Renderiza el banner 3:1 + accesorio/overlay equipado o en vista previa (HiDPI 2x)."""
    w, h = width * 2, height * 2
    base_im = _decodificar_data_uri_rgba(banner_data)
    if base_im is not None:
        canvas = ImageOps.fit(base_im, (w, h), Image.Resampling.LANCZOS)
    else:
        canvas = Image.new("RGBA", (w, h), (15, 29, 49, 255))
        d_bg = ImageDraw.Draw(canvas)
        d_bg.ellipse((-80, -40, w // 2, h + 60), fill=(16, 185, 129, 32))
        d_bg.ellipse((w // 2, -60, w + 90, h + 40), fill=(6, 182, 212, 42))
        try:
            font = ImageFont.truetype("seguisb.ttf", 22)
        except Exception:
            font = ImageFont.load_default()
        lbl = "INDISERV ANALYTICA"
        bbox = d_bg.textbbox((0, 0), lbl, font=font)
        d_bg.text(((w - (bbox[2] - bbox[0])) // 2, (h - (bbox[3] - bbox[1])) // 2), lbl, fill=(148, 163, 184, 125), font=font)

    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    if overlay_id == "overlay_telemetry_grid":
        for x in range(0, w, 40):
            d.line((x, 0, x, h), fill=(34, 211, 238, 65), width=2)
        for y in range(0, h, 40):
            d.line((0, y, w, y), fill=(34, 211, 238, 65), width=2)
    elif overlay_id == "overlay_laser_scan":
        ly = h // 2
        d.rectangle((0, ly - 16, w, ly + 16), fill=(34, 211, 238, 55))
        d.line((0, ly, w, ly), fill=(165, 243, 252, 220), width=4)
    elif overlay_id == "overlay_holo_prism":
        d.polygon([(0, h), (int(w * 0.35), 0), (int(w * 0.52), 0), (int(w * 0.18), h)], fill=(34, 211, 238, 65))
        d.polygon([(int(w * 0.42), h), (int(w * 0.72), 0), (int(w * 0.88), 0), (int(w * 0.58), h)], fill=(168, 85, 247, 65))
        d.polygon([(int(w * 0.75), h), (w, int(h * 0.15)), (w, int(h * 0.65)), (int(w * 0.9), h)], fill=(251, 191, 36, 55))
    elif overlay_id == "overlay_cyber_rain":
        for idx, pct in enumerate((0.08, 0.18, 0.29, 0.41, 0.53, 0.64, 0.76, 0.88)):
            rx = int(w * pct)
            ry = (idx * 37) % max(40, h - 70)
            d.line((rx, ry, rx, ry + 68), fill=(16, 185, 129, 215), width=4)
            d.ellipse((rx - 3, ry + 64, rx + 3, ry + 70), fill=(165, 243, 252, 240))
    elif overlay_id == "overlay_aurora_waves":
        d.ellipse((-60, 10, int(w * 0.55), h + 40), fill=(16, 185, 129, 80))
        d.ellipse((int(w * 0.3), -40, int(w * 0.85), h + 20), fill=(139, 92, 246, 85))
        d.ellipse((int(w * 0.6), 20, w + 80, h + 50), fill=(34, 211, 238, 70))
    elif overlay_id == "overlay_starfield_drift":
        d.ellipse((int(w * 0.52), -20, int(w * 0.92), h + 20), fill=(139, 92, 246, 65))
        for px, py, r in ((0.12, 0.24, 4), (0.26, 0.64, 3), (0.44, 0.28, 5), (0.61, 0.58, 4), (0.78, 0.26, 4), (0.89, 0.66, 3)):
            cx, cy = int(w * px), int(h * py)
            d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(255, 255, 255, 240))
    elif overlay_id == "overlay_circuit_corners":
        m, arm = 18, 74
        for lines in (
            [(m, m + arm), (m, m), (m + arm, m)],
            [(w - m, m + arm), (w - m, m), (w - m - arm, m)],
            [(m, h - m - arm), (m, h - m), (m + arm, h - m)],
            [(w - m, h - m - arm), (w - m, h - m), (w - m - arm, h - m)],
        ):
            d.line(lines, fill=(34, 211, 238, 235), width=4)
        for dx, dy in ((m + arm, m), (w - m - arm, m), (m + arm, h - m), (w - m - arm, h - m)):
            d.ellipse((dx - 5, dy - 5, dx + 5, dy + 5), fill=(16, 185, 129, 255))
    elif overlay_id == "overlay_sakura_petals":
        for px, py in ((0.1, 0.25), (0.24, 0.62), (0.42, 0.34), (0.58, 0.72), (0.76, 0.28), (0.89, 0.56)):
            cx, cy = int(w * px), int(h * py)
            d.ellipse((cx - 9, cy - 5, cx + 9, cy + 5), fill=(249, 168, 212, 225))
    elif overlay_id == "overlay_gold_confetti":
        for px, py in ((0.14, 0.3), (0.29, 0.68), (0.47, 0.26), (0.63, 0.6), (0.79, 0.32), (0.91, 0.7)):
            cx, cy = int(w * px), int(h * py)
            d.polygon([(cx, cy - 8), (cx + 7, cy), (cx, cy + 8), (cx - 7, cy)], fill=(251, 191, 36, 240))

    canvas = Image.alpha_composite(canvas, ov)
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), radius=radius * 2, fill=255)
    canvas.putalpha(mask)
    return ctk.CTkImage(light_image=canvas, dark_image=canvas, size=(width, height))


def _comprimir_imagen_avatar(ruta: str) -> str:
    """Recorta a 192×192 y comprime a WebP/JPEG (<= 60 KB) con protección anti-DecompressionBomb."""
    if os.path.getsize(ruta) > 15_000_000:
        raise ValueError("La imagen supera el límite seguro de 15 MB.")
    prev_max = Image.MAX_IMAGE_PIXELS
    Image.MAX_IMAGE_PIXELS = 40_000_000
    try:
        img = Image.open(ruta)
        img = ImageOps.exif_transpose(img).convert("RGB")
        img = ImageOps.fit(img, (192, 192), Image.Resampling.LANCZOS)
    finally:
        Image.MAX_IMAGE_PIXELS = prev_max

    for fmt, mime in (("WEBP", "image/webp"), ("JPEG", "image/jpeg")):
        for q in (82, 70, 56, 44):
            buf = io.BytesIO()
            try:
                img.save(buf, format=fmt, quality=q, method=4) if fmt == "WEBP" else img.save(
                    buf, format=fmt, quality=q, optimize=True
                )
            except Exception:
                break
            raw = buf.getvalue()
            if len(raw) <= 60_000:
                b64 = base64.b64encode(raw).decode("ascii")
                return f"data:{mime};base64,{b64}"
    raise ValueError("La imagen seleccionada no pudo comprimirse por debajo de 60 KB.")


def _comprimir_imagen_banner(ruta: str) -> str:
    """Recorta a relación 3:1 (960×320) y comprime a WebP/JPEG (<= 165 KB) sin EXIF."""
    if os.path.getsize(ruta) > 15_000_000:
        raise ValueError("La imagen supera el límite seguro de 15 MB.")
    prev_max = Image.MAX_IMAGE_PIXELS
    Image.MAX_IMAGE_PIXELS = 40_000_000
    try:
        img = Image.open(ruta)
        img = ImageOps.exif_transpose(img).convert("RGB")
        img = ImageOps.fit(img, (960, 320), Image.Resampling.LANCZOS)
    finally:
        Image.MAX_IMAGE_PIXELS = prev_max

    for fmt, mime in (("WEBP", "image/webp"), ("JPEG", "image/jpeg")):
        for q in (84, 72, 58, 46):
            buf = io.BytesIO()
            try:
                img.save(buf, format=fmt, quality=q, method=4) if fmt == "WEBP" else img.save(
                    buf, format=fmt, quality=q, optimize=True
                )
            except Exception:
                break
            raw = buf.getvalue()
            if len(raw) <= 165_000:
                b64 = base64.b64encode(raw).decode("ascii")
                return f"data:{mime};base64,{b64}"
    raise ValueError("La portada seleccionada no pudo comprimirse por debajo de 165 KB.")


def _obtener_carpeta_reportes() -> str:
    """Devuelve y crea la carpeta dedicada para reportes locales sin ensuciar la raíz del código."""
    if getattr(sys, "frozen", False):
        carpeta = os.path.join(os.path.expanduser("~"), "Documents", "IndiServ_Reportes")
    else:
        raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        carpeta = os.path.join(raiz, "reportes")
    try:
        os.makedirs(carpeta, exist_ok=True)
    except OSError:
        carpeta = os.path.join(os.getcwd(), "reportes")
        os.makedirs(carpeta, exist_ok=True)
    return carpeta


class ModalesMixin:
    """Mixin con los modales secundarios y visor Gemelo 3D."""

    def abrir_visor_3d(self, id_ticket: str | None = None):
        """
        Dispara el Gemelo Digital 3D en el navegador web pasando el id_ticket real.
        Funciona directamente desde el Dashboard sin necesidad de haber recorrido
        el Árbol de Diagnóstico, y espera la confirmación del upsert en Supabase
        para evitar condiciones de carrera donde el visor muestre el modelo demo.
        """
        if not id_ticket:
            id_ticket = self._asegurar_ticket()
        id_ticket = str(id_ticket).strip()

        hw = self.hardware_detectado or {}
        es_laptop = hw.get("tipo_equipo") == "laptop"
        df = self.dictamen_final or {
            "codigo": 0,
            "categoria": "Inspección General 3D",
            "subcategoria": f"Gemelo Digital ({'Laptop / Portátil' if es_laptop else 'PC de Escritorio'})",
            "solucion": "Auditoría visual 3D y perfil de telemetría generados directamente desde el Dashboard.",
        }

        def _sync_inmediato():
            exito = CloudGateway.subir_ticket(id_ticket, self.dni_usuario_activo or "USER", hw, df)
            if exito:
                self.ticket_sincronizado = bool(self.dictamen_final)
                print(f"[NUBE-3D] Ticket {id_ticket} sincronizado para Gemelo Digital 3D.")
            solucion_texto = str(df.get("solucion", "Sin recomendacion especifica.")).strip()
            CloudGateway.subir_sugerencia(id_ticket, solucion_texto)

        hilo_sync = threading.Thread(target=_sync_inmediato, daemon=True)
        hilo_sync.start()
        hilo_sync.join(timeout=4.0)

        st = CloudGateway.obtener_share_token(id_ticket)
        enlace_completo = abrir_gemelo_digital(id_ticket, root_widget=self, share_token=st)
        self.modal_gemelo_digital(id_ticket, enlace_completo)
        return enlace_completo

    def modal_gemelo_digital(self, id_ticket: str, url: str):
        """Ventana emergente informativa de lanzamiento del Gemelo Digital 3D."""
        v = ctk.CTkToplevel(self)
        estilizar_toplevel(v, self, "Gemelo Digital 3D — IndiServ Analytica", 580, 340)

        card = tarjeta(v)
        card.pack(fill="both", expand=True, padx=16, pady=16)

        enc = ctk.CTkFrame(card, fg_color="transparent")
        enc.pack(fill="x", padx=16, pady=(14, 4))
        ic_3d = icono_ui("twin3d", color=P["acento"], size=18)
        lbl_3d = ctk.CTkLabel(
            enc, text="  Gemelo Digital 3D en la Nube", image=ic_3d, compound="left",
            font=font("h2"), text_color=P["acento"]
        )
        lbl_3d._ic_ref = ic_3d
        lbl_3d.pack(side="left")
        Badge(enc, f"Ticket: {id_ticket}", tipo="info").pack(side="right")

        ctk.CTkLabel(
            card,
            text="El visor interactivo 3D se abrió en su navegador predeterminado. "
                 "El enlace temporal expira en 72 horas y no se copia automáticamente al portapapeles.",
            font=font("small"), text_color=P["texto_sec"], wraplength=510, justify="left", anchor="w"
        ).pack(fill="x", padx=16, pady=(2, 8))

        current_url = {"val": url}
        entry_url = entrada(card, "", width=510)
        entry_url.insert(0, current_url["val"])
        entry_url.configure(state="readonly")
        entry_url.pack(padx=16, pady=6, fill="x")

        lbl_copiado = ctk.CTkLabel(
            card,
            text="Enlace temporal con vigencia de 72 h · Presiona 'Copiar Enlace' solo si deseas compartirlo",
            font=font("small"), text_color=P["acento"]
        )
        lbl_copiado.pack(pady=(2, 6))

        def copiar_portapapeles():
            try:
                self.clipboard_clear()
                self.clipboard_append(current_url["val"])
                self.update()
                lbl_copiado.configure(text="Enlace temporal copiado al portapapeles", text_color=P["primario"])
            except Exception as e:
                lbl_copiado.configure(text=f"Error al copiar: {e}", text_color=P["rojo"])

        def rotar_enlace():
            btn_rotar.configure(state="disabled", text="Rotando…")
            lbl_copiado.configure(text="Invalidando enlace anterior y generando nuevo token…", text_color=P["texto_sec"])

            def _bg():
                res = CloudGateway.rotar_share_token(id_ticket, ttl_hours=72)

                def _apply():
                    if not v.winfo_exists():
                        return
                    btn_rotar.configure(state="normal", text="Rotar Enlace")
                    if res.get("ok") and res.get("share_token"):
                        from urllib.parse import quote
                        from core.config import WEB_VIEWER_URL
                        new_url = f"{WEB_VIEWER_URL}/?ticket={quote(str(id_ticket).strip())}#st={quote(str(res['share_token']).strip())}"
                        current_url["val"] = new_url
                        entry_url.configure(state="normal")
                        entry_url.delete(0, "end")
                        entry_url.insert(0, new_url)
                        entry_url.configure(state="readonly")
                        lbl_copiado.configure(
                            text="Enlace anterior revocado; nuevo token vigente por 72 h",
                            text_color=P["primario"],
                        )
                    else:
                        lbl_copiado.configure(
                            text=f"Error: {res.get('error') or res.get('error_conexion') or 'No se pudo rotar el enlace.'}",
                            text_color=P["rojo"],
                        )

                self._post_ui(_apply)

            threading.Thread(target=_bg, daemon=True).start()

        btn_box = ctk.CTkFrame(card, fg_color="transparent")
        btn_box.pack(pady=10)

        boton(btn_box, "Copiar Enlace", copiar_portapapeles,
              variante="azul", icono="copy", icono_size=14, width=132, height=34, font=font("small_bold")).pack(side="left", padx=4)
        btn_rotar = boton(btn_box, "Rotar Enlace", rotar_enlace,
              variante="ambar", icono="refresh", icono_size=14, width=132, height=34, font=font("small_bold"))
        btn_rotar.pack(side="left", padx=4)
        boton(btn_box, "Reabrir", lambda: webbrowser.open(current_url["val"]),
              variante="primario", icono="external", icono_size=14, width=110, height=34, font=font("small_bold")).pack(side="left", padx=4)
        boton(btn_box, "Cerrar", v.destroy,
              variante="neutro", width=88, height=34, font=font("small")).pack(side="left", padx=4)

    def guardar_reporte_final(self, permanecer: bool = False) -> tuple[str, str]:
        """Exporta el reporte en TXT y JSON, registra bitácora y sincroniza en la nube."""
        df = self.dictamen_final or obtener_dictamen(101)
        hw = self.hardware_detectado or {}
        ticket_id = self._asegurar_ticket()
        carpeta_reportes = _obtener_carpeta_reportes()

        nombre_txt = os.path.join(carpeta_reportes, f"Reporte_Diagnostico_{ticket_id}.txt")
        with open(nombre_txt, "w", encoding="utf-8") as f:
            f.write("================================================================\n")
            f.write("          REPORTE TÉCNICO DE DIAGNÓSTICO DE PC                  \n")
            f.write("================================================================\n")
            f.write(f"TICKET ID: {ticket_id}\n")
            f.write(f"OPERADOR DNI: {self.dni_usuario_activo}\n")
            f.write("----------------------------------------------------------------\n")
            f.write(f"CPU: {hw.get('nombre_cpu','?')}\n")
            f.write(f"Núcleos: {hw.get('nucleos_fisicos','?')} físicos / {hw.get('nucleos','?')} lógicos\n")
            f.write(f"Frecuencia: Base {hw.get('frecuencia_base_ghz','?')} GHz | Actual {hw.get('frecuencia_actual_ghz','?')} GHz\n")
            f.write(f"RAM Total: {hw.get('ram_total_mb','?')} | Tipo: {hw.get('ram_tipo','?')} @ {hw.get('ram_velocidad_mhz','?')} MHz\n")
            f.write(f"GPU: {hw.get('gpu_principal','?')}\n")
            f.write(f"Placa Base: {hw.get('mb_fabricante','?')} {hw.get('mb_modelo','?')}\n")
            f.write(f"BIOS: v{hw.get('bios_version','?')} [{hw.get('bios_fecha','?')}]\n")
            f.write(f"Sistema Operativo: {hw.get('so','?')} (Build {hw.get('so_build','?')})\n")
            f.write(f"Uptime: {hw.get('uptime','?')}\n")
            f.write("----------------------------------------------------------------\n")
            f.write(f"Categoría: {df['categoria']}\n")
            f.write(f"Subcategoría: {df['subcategoria']}\n")
            f.write(f"Falla detectada: {df['descripcion']}\n\n")
            f.write("GUÍA DE SOLUCIÓN:\n")
            f.write(f"{df['solucion']}\n")
            f.write(f"Código Interno: #{df['codigo']}\n\n")
            ficha_cpuz = EvaluadorTelemetria.generar_ficha_cpuz_texto(hw)
            if ficha_cpuz:
                f.write(ficha_cpuz + "\n")
            f.write("================================================================\n")

        nombre_json = os.path.join(carpeta_reportes, f"Reporte_Diagnostico_{ticket_id}.json")
        datos_json = {
            "ticket_id": ticket_id,
            "operador_dni": self.dni_usuario_activo,
            "telemetria": hw,
            "diagnostico": df,
        }
        with open(nombre_json, "w", encoding="utf-8") as f:
            json.dump(datos_json, f, indent=4, ensure_ascii=False)

        def tarea_nube():
            exito_ticket = CloudGateway.subir_ticket(ticket_id, self.dni_usuario_activo, hw, df)
            if exito_ticket:
                print(f"[NUBE] Ticket {ticket_id} sincronizado a Supabase.")
            else:
                print(f"[NUBE] Error al sincronizar ticket {ticket_id}.")

            solucion_texto = str(df.get("solucion", "Sin recomendacion especifica.")).strip()
            if not solucion_texto:
                solucion_texto = "Sin recomendacion especifica."
            CloudGateway.subir_sugerencia(ticket_id, solucion_texto)

        threading.Thread(target=tarea_nube, daemon=True).start()

        if not permanecer:
            self.pantalla_dashboard()
        toast(
            self,
            f"Reporte {ticket_id} guardado en {os.path.basename(carpeta_reportes)}/ (TXT + JSON) y sincronizando con Supabase.",
            tipo="ok",
        )
        return nombre_txt, nombre_json

    def modal_politica_privacidad(self, var_aceptar: ctk.BooleanVar | None = None):
        """Muestra la Política de Privacidad y Términos y Condiciones completos."""
        v = ctk.CTkToplevel(self)
        estilizar_toplevel(v, self, "Política de Privacidad y Términos — IndiServ Analytica", 680, 520)

        card = tarjeta(v)
        card.pack(fill="both", expand=True, padx=16, pady=16)

        enc = ctk.CTkFrame(card, fg_color="transparent")
        enc.pack(fill="x", padx=14, pady=(12, 6))
        ic_sh = icono_ui("shield", color=P["acento"], size=18)
        lbl_priv = ctk.CTkLabel(
            enc, text="  Política de Privacidad y Términos de Uso", image=ic_sh, compound="left",
            font=font("h2"), text_color=P["acento"]
        )
        lbl_priv._ic_ref = ic_sh
        lbl_priv.pack(side="left")
        Badge(enc, VERSION_POLITICA, tipo="info").pack(side="right")

        box = ctk.CTkTextbox(card, width=620, height=360, **estilo_textbox())
        box.pack(padx=14, pady=6, fill="both", expand=True)
        self._insertar_y_bloquear(box, POLITICA_PRIVACIDAD_TEXTO)

        fila_btn = ctk.CTkFrame(card, fg_color="transparent")
        fila_btn.pack(pady=(6, 12))

        if var_aceptar is not None:
            def _aceptar_y_cerrar():
                var_aceptar.set(True)
                v.destroy()
                toast(self, "Política de Privacidad y Términos aceptados.", tipo="ok", duracion_ms=2200)

            boton(
                fila_btn, "He leído y Acepto los Términos",
                _aceptar_y_cerrar, variante="primario", icono="check", icono_size=14, width=250, height=34, font=font("small_bold")
            ).pack(side="left", padx=6)

        boton(
            fila_btn, "Cerrar", v.destroy,
            variante="neutro", width=120, height=34, font=font("small")
        ).pack(side="left", padx=6)

    def modal_mi_cuenta(self, tab_inicial: str | None = None, _usar_skeleton: bool = True):
        """Sección Mi Cuenta: portada, foto de perfil, tienda, estilos de SO (S/ 10), seguridad OTP y ARCO."""
        from ui.workbench_shell import _EmbeddedViewHost

        if self._mostrar_vista_cacheada_en_workbench("cuenta", "Mi Cuenta y Tienda"):
            tabs_ref = getattr(self, "_cuenta_tabs_ref", None)
            if tab_inicial and tabs_ref is not None:
                try:
                    if tabs_ref.winfo_exists():
                        tabs_ref.set(tab_inicial)
                except Exception:
                    pass
            return

        if _usar_skeleton and self._workbench_activo():
            self._ejecutar_con_skeleton(
                "cuenta",
                lambda ti=tab_inicial: self.modal_mi_cuenta(tab_inicial=ti, _usar_skeleton=False),
                titulo="Mi Cuenta y Tienda",
                subtitulo="Sincronizando perfil vivo, cosméticos y estilos de SO…",
            )
            return

        stage_host = self._montar_vista_en_workbench("cuenta", "Mi Cuenta y Tienda", cacheable=True)
        embebido = stage_host is not None
        if embebido:
            v = _EmbeddedViewHost(self, stage_host)
            card = tarjeta(stage_host)
            card.pack(fill="both", expand=True, padx=2, pady=0)
        else:
            v = ctk.CTkToplevel(self)
            estilizar_toplevel(v, self, "Mi Cuenta y Seguridad — IndiServ Analytica", 860, 710)
            card = tarjeta(v)
            card.pack(fill="both", expand=True, padx=16, pady=16)

        info = getattr(self, "usuario_activo_info", {}) or {}
        dni = str(self.dni_usuario_activo or info.get("dni") or "").strip()
        tok = getattr(self, "_session_token", None)

        enc = ctk.CTkFrame(card, fg_color="transparent")
        enc.pack(fill="x", padx=16, pady=(12, 6))
        ic_acc = icono_ui("account", color=P["acento"], size=18)
        lbl_acc = ctk.CTkLabel(
            enc, text="  Mi Cuenta, Tienda y Seguridad", image=ic_acc, compound="left", font=font("h2"), text_color=P["texto"]
        )
        lbl_acc._ic_ref = ic_acc
        lbl_acc.pack(side="left")
        Badge(enc, f"DNI {dni or 'LOCAL'}", tipo="info").pack(side="left", padx=(10, 0))
        boton(
            enc, "Política v2.0", self.modal_politica_privacidad,
            variante="util", icono="shield", icono_size=13, width=122, height=28, font=font("caption")
        ).pack(side="right")

        if not tok or not dni:
            ctk.CTkLabel(
                card,
                text="Inicie sesión con su cuenta verificada para administrar su foto de perfil, "
                     "comprar estilos de SO, cambiar su contraseña o eliminar su cuenta.",
                font=font("small"), text_color=P["texto_sec"], wraplength=600, justify="center"
            ).pack(pady=40)
            if not embebido:
                boton(card, "Cerrar", v.destroy, variante="neutro", width=120, height=34).pack()
            return

        tabs = ctk.CTkTabview(card, **estilo_tabview())
        tabs.pack(fill="both", expand=True, padx=14, pady=(2, 12))
        self._cuenta_tabs_ref = tabs
        for tname in ("Perfil y Foto", "Perfil Vivo y Tienda", "Estilo de SO", "Equipos Confiables", "Cambiar Contraseña", "Eliminar Cuenta"):
            tabs.add(tname)
        if tab_inicial and tab_inicial in ("Perfil y Foto", "Perfil Vivo y Tienda", "Estilo de SO", "Equipos Confiables", "Cambiar Contraseña", "Eliminar Cuenta"):
            tabs.set(tab_inicial)

        # ── TAB: ESTILO DE SO (NATIVO GRATIS · OTROS SO PREMIUM S/ 10.00) ─────
        t_os = tabs.tab("Estilo de SO")
        scroll_os = ctk.CTkScrollableFrame(t_os, fg_color="transparent")
        scroll_os.pack(fill="both", expand=True, padx=6, pady=6)
        habilitar_scroll_fluido(scroll_os)

        hdr_os = ctk.CTkFrame(scroll_os, fg_color="transparent")
        hdr_os.pack(fill="x", padx=8, pady=(4, 4))
        overline(
            hdr_os,
            f"Identidad Nativa por SO · Personalización de Otros SO ({OS_THEME_PRICE_LABEL})",
            color=P["acento"],
        ).pack(side="left", fill="x", expand=True)

        so_nativo = detectar_so_nativo()
        so_nativo_lbl = str(OS_THEMES[so_nativo]["spec"]["display_name"])
        ctk.CTkLabel(
            scroll_os,
            text=(
                f"Este ejecutable corre sobre {so_nativo.upper()} e incluye gratis su diseño nativo ({so_nativo_lbl}). "
                f"Si deseas usar la interfaz de otro sistema operativo en este equipo, puedes desbloquear cada estilo "
                f"de forma permanente en tu cuenta por {OS_THEME_PRICE_LABEL} (Mercado Pago / Tarjeta / Yape)."
            ),
            font=font("small"), text_color=P["texto_sec"], wraplength=740, justify="left", anchor="w"
        ).pack(fill="x", padx=8, pady=(0, 6))

        lbl_os_status = ctk.CTkLabel(
            scroll_os, text="", font=font("caption"), text_color=P["acento"], anchor="w", wraplength=740, justify="left"
        )
        lbl_os_status.pack(fill="x", padx=8, pady=(0, 6))

        box_os_cards = ctk.CTkFrame(scroll_os, fg_color="transparent")
        box_os_cards.pack(fill="x", padx=4, pady=2)

        def _comprar_estilo_so(clave_so: str, titulo_so: str):
            iid = item_id_estilo_so(clave_so)
            lbl_os_status.configure(
                text=f"Generando enlace de pago ({OS_THEME_PRICE_LABEL}) para {titulo_so}…",
                text_color=P["acento"],
            )

            def _bg():
                res = CloudGateway.crear_checkout_compra(tok, self._device_hash, iid)

                def _apply():
                    if not v.winfo_exists():
                        return
                    if res.get("ok") and res.get("checkout_url"):
                        from urllib.parse import urlparse
                        raw_checkout = str(res["checkout_url"]).strip()
                        parsed_chk = urlparse(raw_checkout)
                        chk_host = (parsed_chk.hostname or "").lower()
                        allowed_mp = (
                            parsed_chk.scheme == "https"
                            and (
                                chk_host == "mercadopago.com"
                                or chk_host.endswith(".mercadopago.com")
                                or chk_host == "mercadopago.com.pe"
                                or chk_host.endswith(".mercadopago.com.pe")
                                or chk_host.endswith(".mercadolibre.com")
                                or chk_host.endswith(".mercadolibre.com.pe")
                            )
                        )
                        if not allowed_mp:
                            lbl_os_status.configure(
                                text="Enlace de pago bloqueado por seguridad: dominio fuera de lista blanca Mercado Pago.",
                                text_color=P["rojo"],
                            )
                            return
                        webbrowser.open(raw_checkout)
                        lbl_os_status.configure(
                            text=f"Checkout abierto en navegador ({titulo_so} · {OS_THEME_PRICE_LABEL}). Completa el pago y pulsa 'Actualizar compras'.",
                            text_color=P["primario"],
                        )
                    else:
                        err_txt = str(res.get("error") or res.get("error_conexion") or "No se pudo iniciar el pago.")
                        lbl_os_status.configure(
                            text=f"{err_txt} (Asegúrate de haber aplicado la migración SQL 20261203_os_theme_packs_10pen.sql en Supabase).",
                            text_color=P["ambar"],
                        )

                self._post_ui(_apply)

            threading.Thread(target=_bg, daemon=True).start()

        def _aplicar_estilo_so_validado(clave_so: str):
            owned_now = self._obtener_owned_items_usuario()
            self.after(15, lambda c=clave_so, ow=owned_now: self.cambiar_perfil_so(c, validar_compra=True, owned_items=ow))

        def _render_estilos_so():
            if not box_os_cards.winfo_exists():
                return
            for w in box_os_cards.winfo_children():
                w.destroy()
            perfil_activo = obtener_perfil_so_activo()
            owned_now = set(self._obtener_owned_items_usuario())
            tarjetas_so = (
                (
                    "windows",
                    "Windows 11 · Fluent Hardware Workbench",
                    "os_windows",
                    "Mica grafito (#161920), foco Azul Hielo (#38BDF8), barra lateral con indicador de 3px, DWM nativo y Cascadia Mono.",
                    OS_THEMES["windows"]["palette"]["acento"],
                ),
                (
                    "macos",
                    "macOS · Instruments & Studio Precision",
                    "os_macos",
                    "Grafito neutro (#141518), Source List con semáforos de estudio, barra segmentada superior, Acero (#64D2FF) y Verde (#30D158).",
                    OS_THEMES["macos"]["palette"]["acento"],
                ),
                (
                    "linux",
                    "Linux · GTK4 Libadwaita + Neoterminal",
                    "os_linux",
                    "Carbón mate (#101215), HeaderBar Adwaita (#202227), acento Phosphor Teal (#14B8A6), bordes técnicos y atajos [1]–[7].",
                    OS_THEMES["linux"]["palette"]["acento"],
                ),
            )
            for clave_so, tit_so, ic_so_name, desc_so, col_sw in tarjetas_so:
                es_nativo = clave_so == so_nativo
                es_activo = clave_so == perfil_activo
                desbloqueado = estilo_so_desbloqueado(clave_so, owned_items=owned_now)

                c_so = ctk.CTkFrame(
                    box_os_cards,
                    fg_color=P["acento_bg"] if es_activo else P["surface"],
                    corner_radius=8,
                    border_width=1,
                    border_color=col_sw if es_activo else P["borde"],
                )
                c_so.pack(fill="x", padx=4, pady=5)

                f_left = ctk.CTkFrame(c_so, fg_color="transparent")
                f_left.pack(side="left", fill="x", expand=True, padx=12, pady=10)

                f_title = ctk.CTkFrame(f_left, fg_color="transparent")
                f_title.pack(fill="x")
                ic_s = icono_ui(ic_so_name, color=col_sw, size=16)
                lbl_s = ctk.CTkLabel(
                    f_title, text=f"  {tit_so}", image=ic_s, compound="left",
                    font=font("h3"), text_color=P["texto"], anchor="w"
                )
                lbl_s._ic_ref = ic_s
                lbl_s.pack(side="left")

                if es_nativo:
                    Badge(f_title, "SO NATIVO · INCLUIDO", tipo="ok").pack(side="left", padx=(8, 0))
                elif desbloqueado:
                    Badge(f_title, "COMPRADO", tipo="info").pack(side="left", padx=(8, 0))
                else:
                    Badge(f_title, f"PREMIUM · {OS_THEME_PRICE_LABEL}", tipo="warn").pack(side="left", padx=(8, 0))

                ctk.CTkLabel(
                    f_left, text=desc_so, font=font("caption"), text_color=P["texto_sec"],
                    wraplength=540, justify="left", anchor="w"
                ).pack(anchor="w", pady=(3, 0))

                if es_activo:
                    Badge(c_so, "ACTIVO", tipo="ok").pack(side="right", padx=14)
                elif desbloqueado:
                    boton(
                        c_so, "Aplicar Estilo",
                        lambda c=("auto" if es_nativo else clave_so): _aplicar_estilo_so_validado(c),
                        variante="primario", width=130, height=30, font=font("small_bold"),
                    ).pack(side="right", padx=14)
                else:
                    boton(
                        c_so, f"Comprar {OS_THEME_PRICE_LABEL}",
                        lambda c=clave_so, t=tit_so: _comprar_estilo_so(c, t),
                        variante="ambar", icono="lock", icono_size=13, width=148, height=30, font=font("small_bold"),
                    ).pack(side="right", padx=14)

        _render_estilos_so()

        _THEME_BORDERS = {
            "theme_emerald": P["primario"],
            "theme_cyan_quantum": P["cian"],
            "theme_amber_overclock": P["ambar"],
            "theme_crimson_rog": P["rojo"],
            "theme_violet_lab": P["violeta"],
            "theme_gold_exec": P["ambar"],
        }
        _STATUS_LABELS = {
            "online": "🟢 En línea",
            "available": "🔵 Disponible",
            "diagnosing": "🟡 En diagnóstico",
            "lab": "🟣 En laboratorio",
            "busy": "🔴 Ocupado",
        }
        _BADGE_LABELS = {
            "badge_none": "",
            "badge_founding": "★ FOUNDER",
            "badge_supporter": "✦ SUPPORTER",
            "badge_lab_edition": "◈ LAB ED.",
        }
        _FRAME_LABELS = {
            "frame_none": "",
            "frame_cyber_cyan": "💠 Cyber Cyan",
            "frame_thermal_pulse": "🔥 Thermal Pulse",
            "frame_matrix_ring": "🟢 Matrix Ring",
            "frame_gold_analytica": "👑 Gold Analytica",
            "frame_neon_cat_ears": "🐱 Orejas Cyber Neón",
            "frame_royal_crown": "👑 Corona Analytica",
            "frame_pixel_visor": "🕶 Visor Cyber HUD",
            "frame_plasma_orbit": "🪐 Órbita Plasma",
            "frame_emerald_wings": "🪽 Alas Tech Esmeralda",
            "frame_sakura_halo": "🌸 Halo Sakura Neón",
        }
        _OVERLAY_LABELS = {
            "overlay_none": "",
            "overlay_telemetry_grid": "▦ Telemetry Grid",
            "overlay_laser_scan": "⚡ Laser Scan",
            "overlay_holo_prism": "🌈 Holo Prism",
            "overlay_cyber_rain": "🌧 Lluvia Matrix",
            "overlay_aurora_waves": "🌌 Aurora Boreal",
            "overlay_starfield_drift": "✨ Estrellas & Nebulosa",
            "overlay_circuit_corners": "🔌 Esquinas HUD",
            "overlay_sakura_petals": "🌸 Pétalos Sakura",
            "overlay_gold_confetti": "✨ Destellos Dorados",
        }

        # ── TAB 1: PERFIL Y FOTO ───────────────────────────────────────────────
        t_perf = tabs.tab("Perfil y Foto")
        fila_av = ctk.CTkFrame(
            t_perf,
            fg_color=P["surface"],
            corner_radius=12,
            border_width=2,
            border_color=_THEME_BORDERS.get(str(info.get("equipped_theme") or "theme_emerald"), P["borde"]),
        )
        fila_av.pack(fill="x", padx=12, pady=(10, 6))

        lbl_banner = ctk.CTkLabel(
            fila_av,
            text="INDISERV ANALYTICA · PORTADA DE PERFIL",
            width=620,
            height=116,
            corner_radius=10,
            fg_color=P["card_alt"],
            text_color=P["texto_dim"],
            font=F_CAPTION,
        )
        lbl_banner.pack(fill="x", padx=10, pady=(10, 0))

        fila_datos = ctk.CTkFrame(fila_av, fg_color="transparent")
        fila_datos.pack(fill="x")

        lbl_av = ctk.CTkLabel(
            fila_datos, text="", width=92, height=92, corner_radius=46,
            fg_color=P["card_alt"], text_color=P["cian"], font=F_H1
        )
        lbl_av.pack(side="left", padx=16, pady=12)

        col_datos = ctk.CTkFrame(fila_datos, fg_color="transparent")
        col_datos.pack(side="left", fill="both", expand=True, padx=(0, 14), pady=12)

        lbl_nick = ctk.CTkLabel(
            col_datos, text=str(info.get("nickname") or "Operador"),
            font=F_H2, text_color=P["texto"], anchor="w"
        )
        lbl_nick.pack(fill="x")
        lbl_correo = ctk.CTkLabel(
            col_datos, text=str(info.get("correo") or "Cargando correo…"),
            font=F_SMALL, text_color=P["cian"], anchor="w"
        )
        lbl_correo.pack(fill="x", pady=(2, 6))
        lbl_stats = ctk.CTkLabel(
            col_datos, text="Cargando estadísticas de dispositivos y tickets…",
            font=F_CAPTION, text_color=P["texto_sec"], anchor="w"
        )
        lbl_stats.pack(fill="x")
        lbl_live_meta = ctk.CTkLabel(
            col_datos,
            text=_STATUS_LABELS.get(str(info.get("operator_status") or "online"), "🟢 En línea"),
            font=F_CAPTION,
            text_color=P["primario"],
            anchor="w",
        )
        lbl_live_meta.pack(fill="x", pady=(3, 0))
        lbl_bio_view = ctk.CTkLabel(
            col_datos,
            text=str(info.get("bio") or ""),
            font=F_CAPTION,
            text_color=P["texto_dim"],
            anchor="w",
            wraplength=460,
            justify="left",
        )
        lbl_bio_view.pack(fill="x", pady=(2, 0))

        lbl_av_msg = ctk.CTkLabel(t_perf, text="", font=F_SMALL, text_color=P["texto_sec"])
        lbl_av_msg.pack(anchor="w", padx=16, pady=(4, 4))

        _preview_state = {"field": None, "item_id": None, "label": None}

        def _valor_visual(slot: str, default: str) -> str:
            if _preview_state["field"] == slot and _preview_state["item_id"]:
                return str(_preview_state["item_id"])
            return str(self.usuario_activo_info.get(slot) or default)

        def _pintar_avatar_modal(av_data: str | None = None):
            if not v.winfo_exists():
                return
            av_src = av_data if av_data is not None else self.usuario_activo_info.get("avatar_data")
            nick_txt = str(self.usuario_activo_info.get("nickname") or dni or "OP").strip()
            fr_id = _valor_visual("equipped_frame", "frame_none")
            img = _render_avatar_cosmetic_ctk(av_src, nick_txt, fr_id, size=92)
            lbl_av.configure(image=img, text="", fg_color="transparent")
            if lbl_prev_av.winfo_exists():
                img_prev = _render_avatar_cosmetic_ctk(av_src, nick_txt, fr_id, size=68)
                lbl_prev_av.configure(image=img_prev, text="", fg_color="transparent")

        def _pintar_banner_modal(bn_data: str | None = None):
            if not v.winfo_exists():
                return
            bn_src = bn_data if bn_data is not None else self.usuario_activo_info.get("banner_data")
            ov_id = _valor_visual("equipped_overlay", "overlay_none")
            img = _render_banner_cosmetic_ctk(bn_src, ov_id, width=620, height=116)
            lbl_banner.configure(image=img, text="", fg_color="transparent")
            if lbl_prev_banner.winfo_exists():
                img_prev = _render_banner_cosmetic_ctk(bn_src, ov_id, width=500, height=92)
                lbl_prev_banner.configure(image=img_prev, text="", fg_color="transparent")

        def _aplicar_tema_y_meta_preview():
            if not v.winfo_exists():
                return
            th_id = _valor_visual("equipped_theme", "theme_emerald")
            th_col = _THEME_BORDERS.get(th_id, P["borde"])
            fila_av.configure(border_color=th_col)
            if sec_preview.winfo_exists():
                sec_preview.configure(border_color=th_col)
            st_v = _STATUS_LABELS.get(self.usuario_activo_info.get("operator_status", "online"), "🟢 En línea")
            bg_v = _BADGE_LABELS.get(_valor_visual("equipped_badge", "badge_none"), "")
            fr_v = _FRAME_LABELS.get(_valor_visual("equipped_frame", "frame_none"), "")
            ov_v = _OVERLAY_LABELS.get(_valor_visual("equipped_overlay", "overlay_none"), "")
            extras_v = " · ".join(x for x in (bg_v, fr_v, ov_v) if x)
            lbl_live_meta.configure(text=f"{st_v}   {extras_v}".strip())
            if lbl_prev_meta.winfo_exists():
                nk_p = str(self.usuario_activo_info.get("nickname") or "Operador")
                if self.usuario_activo_info.get("plan_tier") == "pro":
                    nk_p = f"{nk_p} [PRO ✓]"
                lbl_prev_meta.configure(text=f"{nk_p}  ·  {st_v}" + (f"  ·  {extras_v}" if extras_v else ""))
            if lbl_prev_tag.winfo_exists():
                if _preview_state["item_id"]:
                    lbl_prev_tag.configure(
                        text=f"👁 Vista previa activa: {_preview_state['label']}",
                        text_color=P["violeta"],
                    )
                    btn_clear_prev.pack(side="right", padx=8)
                else:
                    lbl_prev_tag.configure(
                        text="Vista previa en vivo de tu Perfil y Portada",
                        text_color=P["cian"],
                    )
                    btn_clear_prev.pack_forget()

        _sync_vivo_cbs: list = []

        def _cargar_perfil_bg():
            res = CloudGateway.obtener_perfil_cuenta(tok, self._device_hash)

            def _apply():
                if not v.winfo_exists():
                    return
                if res.get("ok") and res.get("user"):
                    u = res["user"]
                    self.usuario_activo_info.update({
                        "dni": u.get("dni") or dni,
                        "correo": u.get("correo") or "",
                        "nickname": u.get("nickname") or "Operador",
                        "avatar_data": u.get("avatar_data"),
                        "banner_data": u.get("banner_data"),
                        "bio": u.get("bio") or "",
                        "operator_status": u.get("operator_status") or "online",
                        "public_profile_enabled": bool(u.get("public_profile_enabled")),
                        "public_slug": u.get("public_slug") or "",
                        "equipped_frame": u.get("equipped_frame") or "frame_none",
                        "equipped_overlay": u.get("equipped_overlay") or "overlay_none",
                        "equipped_theme": u.get("equipped_theme") or "theme_emerald",
                        "equipped_badge": u.get("equipped_badge") or "badge_none",
                        "plan_tier": u.get("plan_tier") or "free",
                        "owned_items": u.get("owned_items") if isinstance(u.get("owned_items"), list) else [],
                    })
                    nick_show = self.usuario_activo_info["nickname"]
                    if self.usuario_activo_info["plan_tier"] == "pro":
                        nick_show = f"{nick_show}  [PRO ✓]"
                    lbl_nick.configure(text=nick_show)
                    lbl_correo.configure(text=self.usuario_activo_info["correo"])
                    lbl_stats.configure(
                        text=f"Dispositivos confiables: {u.get('dispositivos_confiables', 0)}   ·   "
                             f"Tickets guardados: {u.get('tickets_count', 0)}"
                    )
                    st_txt = _STATUS_LABELS.get(self.usuario_activo_info["operator_status"], "🟢 En línea")
                    bg_txt = _BADGE_LABELS.get(self.usuario_activo_info["equipped_badge"], "")
                    fr_txt = _FRAME_LABELS.get(self.usuario_activo_info.get("equipped_frame", "frame_none"), "")
                    ov_txt = _OVERLAY_LABELS.get(self.usuario_activo_info.get("equipped_overlay", "overlay_none"), "")
                    extras = " · ".join(x for x in (bg_txt, fr_txt, ov_txt) if x)
                    lbl_live_meta.configure(text=f"{st_txt}   {extras}".strip())
                    lbl_bio_view.configure(text=self.usuario_activo_info["bio"] or "Sin biografía configurada.")
                    fila_av.configure(
                        border_color=_THEME_BORDERS.get(self.usuario_activo_info["equipped_theme"], P["borde"])
                    )
                    _pintar_avatar_modal(u.get("avatar_data"))
                    _pintar_banner_modal(u.get("banner_data"))
                    self._refrescar_avatar_topbar()
                    for _cb in _sync_vivo_cbs:
                        try:
                            _cb()
                        except Exception:
                            pass
                elif res.get("session_expired"):
                    lbl_stats.configure(text="⚠ Tu sesión de 15 min expiró. Vuelve a iniciar sesión.", text_color=COLOR_ERR)

            self._post_ui(_apply)

        threading.Thread(target=_cargar_perfil_bg, daemon=True).start()

        def _subir_foto():
            ruta = filedialog.askopenfilename(
                parent=v,
                title="Seleccionar foto de perfil (PNG, JPG o WebP)",
                filetypes=[("Imágenes", "*.png *.jpg *.jpeg *.webp")],
            )
            if not ruta:
                return
            try:
                data_uri = _comprimir_imagen_avatar(ruta)
            except Exception as exc:
                lbl_av_msg.configure(text=f"✖ No se pudo procesar la imagen: {exc}", text_color=COLOR_ERR)
                return

            btn_subir_av.configure(state="disabled", text="Guardando foto…")
            lbl_av_msg.configure(text="Validando firma binaria y guardando en Supabase…", text_color=P["texto_sec"])

            def _bg():
                res = CloudGateway.actualizar_avatar(tok, self._device_hash, data_uri)

                def _apply():
                    if not v.winfo_exists():
                        return
                    btn_subir_av.configure(state="normal", text="📷 Subir / Cambiar Foto")
                    if res.get("ok"):
                        self.usuario_activo_info["avatar_data"] = res.get("avatar_data")
                        _pintar_avatar_modal(res.get("avatar_data"))
                        self._refrescar_avatar_topbar()
                        lbl_av_msg.configure(text="✔ Foto de perfil actualizada correctamente.", text_color=COLOR_OK)
                    else:
                        lbl_av_msg.configure(
                            text=f"✖ {res.get('error') or res.get('error_conexion') or 'No se pudo actualizar la foto.'}",
                            text_color=COLOR_ERR,
                        )

                self._post_ui(_apply)

            threading.Thread(target=_bg, daemon=True).start()

        def _quitar_foto():
            btn_quitar_av.configure(state="disabled")
            lbl_av_msg.configure(text="Eliminando foto de perfil…", text_color=P["texto_sec"])

            def _bg():
                res = CloudGateway.actualizar_avatar(tok, self._device_hash, None)

                def _apply():
                    if not v.winfo_exists():
                        return
                    btn_quitar_av.configure(state="normal")
                    if res.get("ok"):
                        self.usuario_activo_info["avatar_data"] = None
                        _pintar_avatar_modal(None)
                        self._refrescar_avatar_topbar()
                        lbl_av_msg.configure(text="✔ Foto de perfil retirada.", text_color=COLOR_OK)
                    else:
                        lbl_av_msg.configure(
                            text=f"✖ {res.get('error') or 'Error al retirar foto.'}", text_color=COLOR_ERR
                        )

                self._post_ui(_apply)

            threading.Thread(target=_bg, daemon=True).start()

        def _subir_banner():
            ruta = filedialog.askopenfilename(
                parent=v,
                title="Seleccionar portada de perfil 3:1 (PNG, JPG o WebP)",
                filetypes=[("Imágenes", "*.png *.jpg *.jpeg *.webp")],
            )
            if not ruta:
                return
            try:
                data_uri = _comprimir_imagen_banner(ruta)
            except Exception as exc:
                lbl_av_msg.configure(text=f"✖ No se pudo procesar la portada: {exc}", text_color=COLOR_ERR)
                return

            btn_subir_bn.configure(state="disabled", text="Guardando portada…")
            lbl_av_msg.configure(text="Validando firma binaria y guardando portada en Supabase…", text_color=P["texto_sec"])

            def _bg():
                res = CloudGateway.actualizar_banner(tok, self._device_hash, data_uri)

                def _apply():
                    if not v.winfo_exists():
                        return
                    btn_subir_bn.configure(state="normal", text="🖼 Subir / Cambiar Portada")
                    if res.get("ok"):
                        self.usuario_activo_info["banner_data"] = res.get("banner_data")
                        _pintar_banner_modal(res.get("banner_data"))
                        lbl_av_msg.configure(text="✔ Portada de perfil actualizada correctamente.", text_color=COLOR_OK)
                    else:
                        lbl_av_msg.configure(
                            text=f"✖ {res.get('error') or res.get('error_conexion') or 'No se pudo actualizar la portada.'}",
                            text_color=COLOR_ERR,
                        )

                self._post_ui(_apply)

            threading.Thread(target=_bg, daemon=True).start()

        def _quitar_banner():
            btn_quitar_bn.configure(state="disabled")
            lbl_av_msg.configure(text="Eliminando portada de perfil…", text_color=P["texto_sec"])

            def _bg():
                res = CloudGateway.actualizar_banner(tok, self._device_hash, None)

                def _apply():
                    if not v.winfo_exists():
                        return
                    btn_quitar_bn.configure(state="normal")
                    if res.get("ok"):
                        self.usuario_activo_info["banner_data"] = None
                        _pintar_banner_modal(None)
                        lbl_av_msg.configure(text="✔ Portada retirada.", text_color=COLOR_OK)
                    else:
                        lbl_av_msg.configure(
                            text=f"✖ {res.get('error') or 'Error al retirar portada.'}", text_color=COLOR_ERR
                        )

                self._post_ui(_apply)

            threading.Thread(target=_bg, daemon=True).start()

        acc_av = ctk.CTkFrame(t_perf, fg_color="transparent")
        acc_av.pack(fill="x", padx=14, pady=(4, 4))
        btn_subir_av = boton(
            acc_av, "📷 Subir / Cambiar Foto", _subir_foto,
            variante="primario", width=210, height=34, font=F_SMALL
        )
        btn_subir_av.pack(side="left", padx=(0, 8))
        btn_quitar_av = boton(
            acc_av, "🗑 Quitar Foto", _quitar_foto,
            variante="util", width=130, height=34, font=F_SMALL
        )
        btn_quitar_av.pack(side="left")

        acc_bn = ctk.CTkFrame(t_perf, fg_color="transparent")
        acc_bn.pack(fill="x", padx=14, pady=(2, 4))
        btn_subir_bn = boton(
            acc_bn, "🖼 Subir / Cambiar Portada", _subir_banner,
            variante="neutro", width=210, height=34, font=F_SMALL
        )
        btn_subir_bn.pack(side="left", padx=(0, 8))
        btn_quitar_bn = boton(
            acc_bn, "🗑 Quitar Portada", _quitar_banner,
            variante="util", width=130, height=34, font=F_SMALL
        )
        btn_quitar_bn.pack(side="left")

        info_seg = ctk.CTkFrame(t_perf, fg_color=P["surface"], corner_radius=10, border_width=1, border_color=P["borde"])
        info_seg.pack(fill="x", padx=12, pady=(10, 6))
        ctk.CTkLabel(
            info_seg,
            text="🔒 Privacidad de perfil: la foto (192×192 px, ≤ 60 KB) y la portada (960×320 px, ≤ 165 KB) "
                 "se comprimen localmente sin metadatos EXIF, se validan por magic bytes en servidor y se borran "
                 "al instante si las retiras o eliminas tu cuenta.",
            font=F_CAPTION, text_color=P["texto_sec"], wraplength=600, justify="left", anchor="w"
        ).pack(fill="x", padx=14, pady=10)

        # ── TAB 1B: PERFIL VIVO Y TIENDA COSMÉTICA ────────────────────────────
        t_vivo = tabs.tab("Perfil Vivo y Tienda")
        scroll_vivo = ctk.CTkScrollableFrame(t_vivo, fg_color=P["bg"], corner_radius=10)
        scroll_vivo.pack(fill="both", expand=True, padx=10, pady=(6, 8))
        habilitar_scroll_fluido(scroll_vivo)

        sec_preview = ctk.CTkFrame(
            scroll_vivo,
            fg_color=P["surface"],
            corner_radius=10,
            border_width=2,
            border_color=_THEME_BORDERS.get(str(info.get("equipped_theme") or "theme_emerald"), P["borde"]),
        )
        sec_preview.pack(fill="x", padx=6, pady=(4, 8))
        prev_hdr = ctk.CTkFrame(sec_preview, fg_color="transparent")
        prev_hdr.pack(fill="x", padx=12, pady=(8, 4))
        lbl_prev_tag = ctk.CTkLabel(
            prev_hdr,
            text="Vista previa en vivo de tu Perfil y Portada",
            font=F_CAPTION,
            text_color=P["cian"],
            anchor="w",
        )
        lbl_prev_tag.pack(side="left", fill="x", expand=True)

        def _limpiar_vista_previa():
            _preview_state["field"] = None
            _preview_state["item_id"] = None
            _preview_state["label"] = None
            _pintar_avatar_modal()
            _pintar_banner_modal()
            _aplicar_tema_y_meta_preview()

        btn_clear_prev = boton(
            prev_hdr, "✖ Quitar vista previa", _limpiar_vista_previa,
            variante="util", width=148, height=24, font=F_CAPTION
        )

        prev_body = ctk.CTkFrame(sec_preview, fg_color="transparent")
        prev_body.pack(fill="x", padx=12, pady=(0, 8))
        lbl_prev_av = ctk.CTkLabel(prev_body, text="", width=68, height=68, fg_color="transparent")
        lbl_prev_av.pack(side="left", padx=(0, 10))
        lbl_prev_banner = ctk.CTkLabel(prev_body, text="", width=500, height=92, fg_color="transparent")
        lbl_prev_banner.pack(side="left", fill="x", expand=True)
        lbl_prev_meta = ctk.CTkLabel(
            sec_preview,
            text=str(info.get("nickname") or "Operador"),
            font=F_CAPTION,
            text_color=P["texto_sec"],
            anchor="w",
        )
        lbl_prev_meta.pack(fill="x", padx=12, pady=(0, 8))

        _pintar_avatar_modal(info.get("avatar_data"))
        _pintar_banner_modal(info.get("banner_data"))
        _aplicar_tema_y_meta_preview()

        sec_ident = ctk.CTkFrame(
            scroll_vivo, fg_color=P["surface"], corner_radius=10, border_width=1, border_color=P["borde"]
        )
        sec_ident.pack(fill="x", padx=6, pady=(6, 8))
        ctk.CTkLabel(
            sec_ident, text="✨ Identidad de Perfil Vivo (Independiente del Visor 3D)",
            font=F_H3, text_color=P["cian"], anchor="w"
        ).pack(fill="x", padx=12, pady=(10, 4))

        fila_nick_st = ctk.CTkFrame(sec_ident, fg_color="transparent")
        fila_nick_st.pack(fill="x", padx=12, pady=(2, 4))

        col_nk = ctk.CTkFrame(fila_nick_st, fg_color="transparent")
        col_nk.pack(side="left", fill="x", expand=True, padx=(0, 8))
        ctk.CTkLabel(col_nk, text="Alias / Nickname", font=F_CAPTION, text_color=P["texto_sec"], anchor="w").pack(fill="x")
        ent_vivo_nick = entrada(col_nk, "Tu alias de operador", height=32)
        ent_vivo_nick.pack(fill="x", pady=(2, 0))
        ent_vivo_nick.insert(0, str(info.get("nickname") or ""))

        col_st = ctk.CTkFrame(fila_nick_st, fg_color="transparent", width=200)
        col_st.pack(side="left")
        ctk.CTkLabel(col_st, text="Estado en vivo", font=F_CAPTION, text_color=P["texto_sec"], anchor="w").pack(fill="x")
        _status_opts = ["online", "available", "diagnosing", "lab", "busy"]
        var_vivo_status = ctk.StringVar(value=str(info.get("operator_status") or "online"))
        opt_status = ctk.CTkOptionMenu(
            col_st,
            values=_status_opts,
            variable=var_vivo_status,
            fg_color=P["card_alt"],
            button_color=P["borde_fuerte"],
            button_hover_color=P["cian"],
            text_color=P["texto"],
            font=F_SMALL,
            width=185,
        )
        opt_status.pack(fill="x", pady=(2, 0))

        ctk.CTkLabel(
            sec_ident, text="Biografía / Especialidad (máx. 160 caracteres)",
            font=F_CAPTION, text_color=P["texto_sec"], anchor="w"
        ).pack(fill="x", padx=12, pady=(4, 2))
        ent_vivo_bio = entrada(sec_ident, "Ej. Especialista en diagnóstico de hardware · Lima", height=32)
        ent_vivo_bio.pack(fill="x", padx=12, pady=(0, 6))
        if info.get("bio"):
            ent_vivo_bio.insert(0, str(info.get("bio")))

        fila_pub = ctk.CTkFrame(sec_ident, fg_color="transparent")
        fila_pub.pack(fill="x", padx=12, pady=(2, 6))
        var_pub_on = ctk.BooleanVar(value=bool(info.get("public_profile_enabled")))
        chk_pub = ctk.CTkCheckBox(
            fila_pub,
            text="Activar Tarjeta Pública (?operador=slug · solo identidad visual, sin PII)",
            variable=var_pub_on,
            font=F_CAPTION,
            text_color=P["texto"],
        )
        chk_pub.pack(side="left", padx=(0, 8))

        fila_slug = ctk.CTkFrame(sec_ident, fg_color="transparent")
        fila_slug.pack(fill="x", padx=12, pady=(0, 8))
        ctk.CTkLabel(fila_slug, text="Slug @", font=F_SMALL, text_color=P["texto_sec"]).pack(side="left", padx=(0, 6))
        ent_vivo_slug = entrada(fila_slug, "tu-alias-publico", width=210, height=32)
        ent_vivo_slug.pack(side="left", padx=(0, 10))
        if info.get("public_slug"):
            ent_vivo_slug.insert(0, str(info.get("public_slug")))

        lbl_vivo_msg = ctk.CTkLabel(sec_ident, text="", font=F_CAPTION, text_color=P["texto_sec"], anchor="w")
        lbl_vivo_msg.pack(fill="x", padx=12, pady=(0, 8))

        def _guardar_perfil_vivo():
            btn_save_vivo.configure(state="disabled", text="Guardando…")
            lbl_vivo_msg.configure(text="Sincronizando con Supabase…", text_color=P["texto_sec"])
            nk = ent_vivo_nick.get().strip()
            bi = ent_vivo_bio.get().strip()[:160]
            st = var_vivo_status.get().strip()
            pu = bool(var_pub_on.get())
            sl = ent_vivo_slug.get().strip().lower()

            def _bg():
                res = CloudGateway.actualizar_perfil_vivo(
                    tok,
                    self._device_hash,
                    nickname=nk or None,
                    bio=bi,
                    operator_status=st,
                    public_profile_enabled=pu,
                    public_slug=sl,
                )

                def _apply():
                    if not v.winfo_exists():
                        return
                    btn_save_vivo.configure(state="normal", text="💾 Guardar Perfil Vivo")
                    if res.get("ok") and res.get("profile"):
                        pr = res["profile"]
                        self.usuario_activo_info.update({
                            "nickname": pr.get("nickname") or self.usuario_activo_info.get("nickname"),
                            "bio": pr.get("bio") or "",
                            "operator_status": pr.get("operator_status") or "online",
                            "public_profile_enabled": bool(pr.get("public_profile_enabled")),
                            "public_slug": pr.get("public_slug") or "",
                        })
                        lbl_nick.configure(text=self.usuario_activo_info["nickname"])
                        lbl_live_meta.configure(
                            text=f"{_STATUS_LABELS.get(self.usuario_activo_info['operator_status'], '🟢 En línea')}   "
                                 f"{_BADGE_LABELS.get(self.usuario_activo_info.get('equipped_badge', 'badge_none'), '')}".strip()
                        )
                        lbl_bio_view.configure(text=self.usuario_activo_info["bio"] or "Sin biografía configurada.")
                        lbl_vivo_msg.configure(text="✔ Perfil vivo actualizado en la nube.", text_color=COLOR_OK)
                    else:
                        lbl_vivo_msg.configure(
                            text=f"✖ {res.get('error') or res.get('error_conexion') or 'No se pudo guardar.'}",
                            text_color=COLOR_ERR,
                        )

                self._post_ui(_apply)

            threading.Thread(target=_bg, daemon=True).start()

        btn_save_vivo = boton(
            fila_slug, "💾 Guardar Perfil Vivo", _guardar_perfil_vivo,
            variante="primario", width=180, height=32, font=F_SMALL
        )
        btn_save_vivo.pack(side="right")

        # ── SECCIÓN TIENDA COSMÉTICA Y VESTIDOR ───────────────────────────────
        sec_store = ctk.CTkFrame(
            scroll_vivo, fg_color=P["surface"], corner_radius=10, border_width=1, border_color=P["borde"]
        )
        sec_store.pack(fill="x", padx=6, pady=(0, 8))
        st_hdr = ctk.CTkFrame(sec_store, fg_color="transparent")
        st_hdr.pack(fill="x", padx=12, pady=(10, 4))
        ctk.CTkLabel(
            st_hdr, text="🛍 Tienda Cosmética y Vestidor (Sin puntos gratis · Validado en servidor)",
            font=F_H3, text_color=P["ambar"], anchor="w"
        ).pack(side="left", fill="x", expand=True)

        lbl_store_msg = ctk.CTkLabel(sec_store, text="Cargando catálogo cosmético…", font=F_CAPTION, text_color=P["texto_sec"], anchor="w")
        lbl_store_msg.pack(fill="x", padx=12, pady=(0, 4))

        box_store_items = ctk.CTkFrame(sec_store, fg_color="transparent")
        box_store_items.pack(fill="x", padx=10, pady=(0, 8))

        _cat_to_field = {
            "frame": "equipped_frame",
            "overlay": "equipped_overlay",
            "theme": "equipped_theme",
            "badge": "equipped_badge",
        }

        def _equipar_cosmetico(item_row: dict):
            iid = str(item_row.get("item_id") or "")
            # Paquete de estilo de sistema operativo (S/ 10.00 o nativo incluido)
            if iid in OS_THEME_BY_ITEM_ID:
                perfil_obj = OS_THEME_BY_ITEM_ID[iid]
                self.cambiar_perfil_so(perfil_obj, validar_compra=True)
                return
            cat = str(item_row.get("category") or "")
            field = _cat_to_field.get(cat)
            if not field:
                return
            item_label = item_row.get("nombre") or item_row.get("name") or item_row.get("item_id")
            lbl_store_msg.configure(text=f"Equipando {item_label}…", text_color=P["texto_sec"])

            def _bg():
                res = CloudGateway.actualizar_perfil_vivo(
                    tok,
                    self._device_hash,
                    **{field: str(item_row.get("item_id"))},
                )

                def _apply():
                    if not v.winfo_exists():
                        return
                    if res.get("ok") and res.get("profile"):
                        pr = res["profile"]
                        self.usuario_activo_info.update({
                            "equipped_frame": pr.get("equipped_frame") or "frame_none",
                            "equipped_overlay": pr.get("equipped_overlay") or "overlay_none",
                            "equipped_theme": pr.get("equipped_theme") or "theme_emerald",
                            "equipped_badge": pr.get("equipped_badge") or "badge_none",
                        })
                        _limpiar_vista_previa()
                        lbl_store_msg.configure(text=f"✔ Equipado: {item_label}.", text_color=COLOR_OK)
                        _cargar_tienda_bg()
                    else:
                        lbl_store_msg.configure(
                            text=f"✖ {res.get('error') or 'Cosmético bloqueado.'}",
                            text_color=COLOR_ERR,
                        )

                self._post_ui(_apply)

            threading.Thread(target=_bg, daemon=True).start()

        def _probar_cosmetico(item_row: dict):
            cat = str(item_row.get("category") or "")
            field = _cat_to_field.get(cat)
            iid = str(item_row.get("item_id") or "")
            item_label = str(item_row.get("nombre") or item_row.get("name") or iid)
            if not field:
                return
            if _preview_state["field"] == field and _preview_state["item_id"] == iid:
                _limpiar_vista_previa()
                lbl_store_msg.configure(text="Vista previa desactivada.", text_color=P["texto_sec"])
                return
            _preview_state["field"] = field
            _preview_state["item_id"] = iid
            _preview_state["label"] = item_label
            _pintar_avatar_modal()
            _pintar_banner_modal()
            _aplicar_tema_y_meta_preview()
            lbl_store_msg.configure(
                text=f"👁 Vista previa activa arriba: {item_label}.",
                text_color=P["violeta"],
            )

        def _comprar_cosmetico(item_row: dict):
            iid = str(item_row.get("item_id") or "")
            item_label = item_row.get("nombre") or item_row.get("name") or iid
            lbl_store_msg.configure(text=f"Generando enlace de pago Mercado Pago para {item_label}…", text_color=P["cian"])

            def _bg():
                res = CloudGateway.crear_checkout_compra(tok, self._device_hash, iid)

                def _apply():
                    if not v.winfo_exists():
                        return
                    if res.get("ok") and res.get("checkout_url"):
                        from urllib.parse import urlparse
                        raw_checkout = str(res["checkout_url"]).strip()
                        parsed_chk = urlparse(raw_checkout)
                        chk_host = (parsed_chk.hostname or "").lower()
                        allowed_mp = (
                            parsed_chk.scheme == "https"
                            and (
                                chk_host == "mercadopago.com"
                                or chk_host.endswith(".mercadopago.com")
                                or chk_host == "mercadopago.com.pe"
                                or chk_host.endswith(".mercadopago.com.pe")
                                or chk_host.endswith(".mercadolibre.com")
                                or chk_host.endswith(".mercadolibre.com.pe")
                            )
                        )
                        if not allowed_mp:
                            lbl_store_msg.configure(
                                text="✖ Enlace de pago bloqueado por seguridad: dominio fuera de lista blanca Mercado Pago.",
                                text_color=COLOR_ERR,
                            )
                            return
                        webbrowser.open(raw_checkout)
                        lbl_store_msg.configure(
                            text=f"💳 Pago abierto en navegador ({item_label}). Paga con Tarjeta o Yape y luego pulsa '🔄 Actualizar'.",
                            text_color=COLOR_OK,
                        )
                    else:
                        lbl_store_msg.configure(
                            text=f"✖ {res.get('error') or res.get('error_conexion') or 'No se pudo iniciar el pago.'}",
                            text_color=COLOR_ERR,
                        )

                self._post_ui(_apply)

            threading.Thread(target=_bg, daemon=True).start()

        def _cargar_tienda_bg():
            def _bg():
                res = CloudGateway.obtener_catalogo_tienda(tok, self._device_hash)

                def _apply():
                    if not v.winfo_exists():
                        return
                    for w in box_store_items.winfo_children():
                        w.destroy()
                    if not res.get("ok"):
                        lbl_store_msg.configure(
                            text=f"⚠ {res.get('error') or res.get('error_conexion') or 'Catálogo no disponible aún.'}",
                            text_color=P["ambar"],
                        )
                        return
                    items = res.get("catalog") if isinstance(res.get("catalog"), list) else []
                    owned = set(res.get("owned_items") or [])
                    tier = str(res.get("plan_tier") or "free")
                    self.usuario_activo_info["owned_items"] = list(owned)
                    self.usuario_activo_info["plan_tier"] = tier
                    _render_estilos_so()
                    lbl_store_msg.configure(
                        text=f"Plan actual: {tier.upper()} · Cosméticos desbloqueados: {len(owned)} · Catálogo: {len(items)} ítems.",
                        text_color=P["texto_sec"],
                    )
                    for it in items:
                        iid = str(it.get("item_id") or "")
                        cat = str(it.get("category") or "")
                        price_c = int(it.get("price_cents") or 0)
                        es_os_pack = iid in OS_THEME_BY_ITEM_ID
                        es_so_nativo_pack = es_os_pack and OS_THEME_BY_ITEM_ID[iid] == so_nativo
                        is_free = (price_c <= 0) or es_so_nativo_pack
                        is_owned = is_free or (iid in owned) or (cat == "pro_pass" and tier == "pro")
                        field = _cat_to_field.get(cat)
                        is_eq = (
                            (obtener_perfil_so_activo() == OS_THEME_BY_ITEM_ID[iid])
                            if es_os_pack
                            else bool(field and self.usuario_activo_info.get(field) == iid)
                        )

                        row = ctk.CTkFrame(
                            box_store_items,
                            fg_color=P["card_alt"],
                            corner_radius=8,
                            border_width=1,
                            border_color=P["primario"] if is_eq else P["borde"],
                        )
                        row.pack(fill="x", pady=3)
                        info_col = ctk.CTkFrame(row, fg_color="transparent")
                        info_col.pack(side="left", fill="x", expand=True, padx=10, pady=6)
                        precio_txt = "Incluido" if is_free else f"S/ {price_c / 100:.2f}"
                        ctk.CTkLabel(
                            info_col,
                            text=f"[{cat.upper()}] {it.get('nombre') or it.get('name') or iid}  ·  {precio_txt}",
                            font=F_SMALL,
                            text_color=P["texto"],
                            anchor="w",
                        ).pack(fill="x")
                        ctk.CTkLabel(
                            info_col,
                            text=str(it.get("descripcion") or it.get("description") or ""),
                            font=F_CAPTION,
                            text_color=P["texto_dim"],
                            anchor="w",
                            wraplength=430,
                            justify="left",
                        ).pack(fill="x")

                        if cat == "pro_pass":
                            if is_owned:
                                ctk.CTkLabel(
                                    row, text="✔ PRO ACTIVO", font=F_CAPTION, text_color=COLOR_OK
                                ).pack(side="right", padx=12)
                            else:
                                boton(
                                    row,
                                    f"💳 {precio_txt}",
                                    (lambda _it=it: _comprar_cosmetico(_it)),
                                    variante="primario",
                                    width=104,
                                    height=28,
                                    font=F_CAPTION,
                                ).pack(side="right", padx=10)
                        elif is_owned:
                            boton(
                                row,
                                "✔ Equipado" if is_eq else "Equipar",
                                (lambda _it=it: _equipar_cosmetico(_it)),
                                variante="util" if is_eq else "primario",
                                width=96,
                                height=28,
                                font=F_CAPTION,
                            ).pack(side="right", padx=10)
                        else:
                            boton(
                                row,
                                f"💳 {precio_txt}",
                                (lambda _it=it: _comprar_cosmetico(_it)),
                                variante="primario",
                                width=104,
                                height=28,
                                font=F_CAPTION,
                            ).pack(side="right", padx=(4, 10))
                        if field:
                            boton(
                                row,
                                "👁 Probar",
                                (lambda _it=it: _probar_cosmetico(_it)),
                                variante="util",
                                width=76,
                                height=28,
                                font=F_CAPTION,
                            ).pack(side="right", padx=(6, 0))

                self._post_ui(_apply)

            threading.Thread(target=_bg, daemon=True).start()

        boton(
            hdr_os, "Actualizar compras", _cargar_tienda_bg,
            variante="util", icono="refresh", icono_size=13, width=148, height=26, font=font("caption")
        ).pack(side="right")

        boton(
            st_hdr, "🔄 Actualizar", _cargar_tienda_bg,
            variante="util", width=105, height=26, font=F_CAPTION
        ).pack(side="right")

        # ── CANJE DE VOUCHER ÚNICO ────────────────────────────────────────────
        sec_vouch = ctk.CTkFrame(
            scroll_vivo, fg_color=P["surface"], corner_radius=10, border_width=1, border_color=P["borde"]
        )
        sec_vouch.pack(fill="x", padx=6, pady=(0, 8))
        ctk.CTkLabel(
            sec_vouch, text="🎟 Canjear Código de Compra / Voucher Único",
            font=F_H3, text_color=P["primario"], anchor="w"
        ).pack(fill="x", padx=12, pady=(10, 4))
        fila_vc = ctk.CTkFrame(sec_vouch, fg_color="transparent")
        fila_vc.pack(fill="x", padx=12, pady=(0, 6))
        ent_vouch = entrada(fila_vc, "IND-XXXX-XXXX-XXXX-XXXX", height=32)
        ent_vouch.pack(side="left", fill="x", expand=True, padx=(0, 8))
        lbl_vc_msg = ctk.CTkLabel(sec_vouch, text="", font=F_CAPTION, text_color=P["texto_sec"], anchor="w")
        lbl_vc_msg.pack(fill="x", padx=12, pady=(0, 8))

        def _canjear_codigo():
            code = ent_vouch.get().strip().upper()
            if len(code) < 8:
                lbl_vc_msg.configure(text="✖ Ingresa un código de voucher válido.", text_color=COLOR_ERR)
                return
            btn_vc.configure(state="disabled", text="Validando…")
            lbl_vc_msg.configure(text="Verificando código HMAC en servidor…", text_color=P["texto_sec"])

            def _bg():
                res = CloudGateway.canjear_voucher(tok, self._device_hash, code)

                def _apply():
                    if not v.winfo_exists():
                        return
                    btn_vc.configure(state="normal", text="Canjear")
                    if res.get("ok"):
                        ent_vouch.delete(0, "end")
                        lbl_vc_msg.configure(
                            text=f"✔ Desbloqueado permanentemente: {res.get('nombre') or res.get('item_name') or res.get('item_id')}.",
                            text_color=COLOR_OK,
                        )
                        _cargar_tienda_bg()
                    else:
                        lbl_vc_msg.configure(
                            text=f"✖ {res.get('error') or res.get('error_conexion') or 'Código inválido o ya usado.'}",
                            text_color=COLOR_ERR,
                        )

                self._post_ui(_apply)

            threading.Thread(target=_bg, daemon=True).start()

        btn_vc = boton(fila_vc, "Canjear", _canjear_codigo, variante="primario", width=110, height=32, font=F_SMALL)
        btn_vc.pack(side="right")

        def _sincronizar_campos_vivo():
            if not v.winfo_exists():
                return
            ent_vivo_nick.delete(0, "end")
            ent_vivo_nick.insert(0, str(self.usuario_activo_info.get("nickname") or ""))
            ent_vivo_bio.delete(0, "end")
            ent_vivo_bio.insert(0, str(self.usuario_activo_info.get("bio") or ""))
            var_vivo_status.set(str(self.usuario_activo_info.get("operator_status") or "online"))
            var_pub_on.set(bool(self.usuario_activo_info.get("public_profile_enabled")))
            ent_vivo_slug.delete(0, "end")
            ent_vivo_slug.insert(0, str(self.usuario_activo_info.get("public_slug") or ""))

        _sync_vivo_cbs.append(_sincronizar_campos_vivo)
        _cargar_tienda_bg()

        # ── TAB 2: EQUIPOS CONFIABLES (VERIFICAR Y REVOCAR) ───────────────────
        t_dev = tabs.tab("Equipos Confiables")
        dev_top = ctk.CTkFrame(t_dev, fg_color="transparent")
        dev_top.pack(fill="x", padx=12, pady=(8, 4))
        ctk.CTkLabel(
            dev_top,
            text="Administra las PCs, teléfonos y navegadores verificados con tu cuenta. "
                 "Al quitar un equipo se cierran sus sesiones activas y volverá a pedir OTP.",
            font=F_CAPTION, text_color=P["texto_sec"], wraplength=500, justify="left", anchor="w"
        ).pack(side="left", fill="x", expand=True)

        lbl_dev_msg = ctk.CTkLabel(t_dev, text="", font=F_SMALL, text_color=P["texto_sec"], anchor="w")
        lbl_dev_msg.pack(fill="x", padx=14, pady=(0, 4))

        scroll_devs = ctk.CTkScrollableFrame(t_dev, fg_color=P["bg"], corner_radius=10)
        scroll_devs.pack(fill="both", expand=True, padx=12, pady=(0, 8))
        habilitar_scroll_fluido(scroll_devs)

        def _render_devices(devices: list[dict]):
            if not v.winfo_exists():
                return
            for w in scroll_devs.winfo_children():
                w.destroy()
            if not devices:
                ctk.CTkLabel(
                    scroll_devs,
                    text="No hay equipos confiables registrados actualmente.",
                    font=F_SMALL, text_color=P["texto_sec"]
                ).pack(pady=28)
                return

            for d in devices:
                d_id = str(d.get("id") or "")
                d_label = str(d.get("device_label") or "Dispositivo")
                plat = str(d.get("plataforma") or "desktop").lower()
                icono = "📱" if plat == "android" else ("🌐" if plat == "web" else "🖥️")
                es_actual = bool(d.get("is_current"))
                sesion_act = bool(d.get("sesion_activa"))
                uso_raw = str(d.get("ultimo_uso") or "")
                uso_fmt = uso_raw[:16].replace("T", " ") if len(uso_raw) >= 16 else "Reciente"

                fila = ctk.CTkFrame(
                    scroll_devs, fg_color=P["surface"], corner_radius=10,
                    border_width=1, border_color=P["cian"] if es_actual else P["borde"]
                )
                fila.pack(fill="x", padx=6, pady=4)

                col_info = ctk.CTkFrame(fila, fg_color="transparent")
                col_info.pack(side="left", fill="x", expand=True, padx=12, pady=8)

                hdr_d = ctk.CTkFrame(col_info, fg_color="transparent")
                hdr_d.pack(fill="x")
                ctk.CTkLabel(
                    hdr_d, text=f"{icono}  {d_label}",
                    font=F_H3, text_color=P["texto"], anchor="w"
                ).pack(side="left")
                if es_actual:
                    Badge(hdr_d, "ESTE EQUIPO", tipo="ok").pack(side="left", padx=(8, 0))
                elif sesion_act:
                    Badge(hdr_d, "SESIÓN ACTIVA", tipo="info").pack(side="left", padx=(8, 0))

                ctk.CTkLabel(
                    col_info,
                    text=f"Plataforma: {plat.upper()}  ·  Último acceso (UTC): {uso_fmt}",
                    font=F_CAPTION, text_color=P["texto_sec"], anchor="w"
                ).pack(fill="x", pady=(2, 0))

                def _revocar(dev_id=d_id, dev_lbl=d_label):
                    lbl_dev_msg.configure(text=f"Revocando acceso de {dev_lbl}…", text_color=P["texto_sec"])

                    def _bg_rev():
                        res = CloudGateway.revocar_dispositivo_confiable(tok, self._device_hash, dev_id)

                        def _apply_rev():
                            if not self.winfo_exists():
                                return
                            if res.get("session_expired"):
                                lbl_dev_msg.configure(text="⚠ Sesión expirada.", text_color=COLOR_ERR)
                                return
                            if res.get("ok"):
                                if res.get("revoked_current"):
                                    clear_session_token()
                                    self._session_token = None
                                    self.dni_usuario_activo = None
                                    self.usuario_activo_info = {}
                                    if v.winfo_exists():
                                        v.destroy()
                                    self.pantalla_login()
                                    toast(
                                        self,
                                        "Se revocó este equipo. Deberás verificar con OTP al volver a ingresar.",
                                        tipo="warn",
                                        duracion_ms=4500,
                                    )
                                    return
                                if v.winfo_exists():
                                    lbl_dev_msg.configure(
                                        text=f"✔ Acceso revocado para {res.get('device_label', dev_lbl)}.",
                                        text_color=COLOR_OK,
                                    )
                                    _cargar_devices_bg()
                                    threading.Thread(target=_cargar_perfil_bg, daemon=True).start()
                            else:
                                if v.winfo_exists():
                                    lbl_dev_msg.configure(
                                        text=f"✖ {res.get('error') or res.get('error_conexion') or 'No se pudo revocar.'}",
                                        text_color=COLOR_ERR,
                                    )

                        self._post_ui(_apply_rev)

                    threading.Thread(target=_bg_rev, daemon=True).start()

                boton(
                    fila, "🚫 Quitar acceso", _revocar,
                    variante="peligro" if not es_actual else "ambar",
                    width=132, height=30, font=F_CAPTION
                ).pack(side="right", padx=10, pady=10)

        def _cargar_devices_bg():
            if v.winfo_exists():
                for w in scroll_devs.winfo_children():
                    w.destroy()
                ctk.CTkLabel(
                    scroll_devs, text="Consultando equipos confiables en Supabase…",
                    font=F_SMALL, text_color=P["texto_sec"]
                ).pack(pady=24)

            def _bg():
                res = CloudGateway.listar_dispositivos_confiables(tok, self._device_hash)

                def _apply():
                    if not v.winfo_exists():
                        return
                    if res.get("ok"):
                        _render_devices(res.get("devices") or [])
                    elif res.get("session_expired"):
                        lbl_dev_msg.configure(text="⚠ Tu sesión de 15 min expiró.", text_color=COLOR_ERR)
                    else:
                        for w in scroll_devs.winfo_children():
                            w.destroy()
                        ctk.CTkLabel(
                            scroll_devs,
                            text=f"⚠ {res.get('error') or res.get('error_conexion') or 'No se pudieron cargar los equipos.'}",
                            font=F_SMALL, text_color=COLOR_ERR, wraplength=540
                        ).pack(pady=24)

                self._post_ui(_apply)

            threading.Thread(target=_bg, daemon=True).start()

        boton(
            dev_top, "⟳ Actualizar", _cargar_devices_bg,
            variante="util", width=104, height=28, font=F_CAPTION
        ).pack(side="right", padx=(8, 0))
        _cargar_devices_bg()

        # ── TAB 3: CAMBIAR CONTRASEÑA (CON DOBLE FACTOR OTP) ──────────────────
        t_pwd = tabs.tab("Cambiar Contraseña")
        pwd_state = {"challenge_id": "", "busy": False}

        ctk.CTkLabel(
            t_pwd,
            text="Por seguridad, cambiar tu contraseña exige tu clave actual y un código OTP enviado a tu correo. "
                 "Al confirmar, todas tus otras sesiones activas se cerrarán automáticamente.",
            font=F_CAPTION, text_color=P["texto_sec"], wraplength=620, justify="left", anchor="w"
        ).pack(fill="x", padx=14, pady=(10, 8))

        overline(t_pwd, "Contraseña Actual").pack(anchor="w", padx=14, pady=(2, 2))
        ent_pwd_cur = entrada(t_pwd, "••••••••", show="*", width=420)
        ent_pwd_cur.pack(fill="x", padx=14, pady=(0, 6))

        overline(t_pwd, "Nueva Contraseña (mínimo 8 caracteres)").pack(anchor="w", padx=14, pady=(2, 2))
        ent_pwd_new = entrada(t_pwd, "••••••••", show="*", width=420)
        ent_pwd_new.pack(fill="x", padx=14, pady=(0, 6))

        overline(t_pwd, "Confirmar Nueva Contraseña").pack(anchor="w", padx=14, pady=(2, 2))
        ent_pwd_rep = entrada(t_pwd, "••••••••", show="*", width=420)
        ent_pwd_rep.pack(fill="x", padx=14, pady=(0, 8))

        lbl_pwd_msg = ctk.CTkLabel(t_pwd, text="", font=F_SMALL, text_color=COLOR_ERR, wraplength=610, anchor="w")
        lbl_pwd_msg.pack(fill="x", padx=14, pady=(2, 6))

        marco_pwd_otp = ctk.CTkFrame(t_pwd, fg_color=P["surface"], corner_radius=10, border_width=1, border_color=P["borde"])
        overline(marco_pwd_otp, "Paso 2 — Código OTP de 6 dígitos enviado al correo", color=P["cian"]).pack(
            anchor="w", padx=12, pady=(8, 4)
        )
        fila_pwd_otp = ctk.CTkFrame(marco_pwd_otp, fg_color="transparent")
        fila_pwd_otp.pack(fill="x", padx=12, pady=(0, 10))
        ent_pwd_otp = entrada(fila_pwd_otp, "000000", width=180)
        ent_pwd_otp.configure(font=F_H2, justify="center")
        ent_pwd_otp.pack(side="left", padx=(0, 10))

        def _confirmar_cambio_pwd():
            if pwd_state["busy"] or not pwd_state["challenge_id"]:
                return
            code = ent_pwd_otp.get().strip()
            if len(code) != 6 or not code.isdigit():
                lbl_pwd_msg.configure(text="⚠ Ingrese los 6 dígitos del código OTP.", text_color=COLOR_ERR)
                return
            pwd_state["busy"] = True
            btn_pwd_verify.configure(state="disabled", text="Verificando OTP…")

            def _bg():
                res = CloudGateway.verificar_cambio_password(
                    tok, self._device_hash, pwd_state["challenge_id"], code
                )

                def _apply():
                    pwd_state["busy"] = False
                    if not v.winfo_exists():
                        return
                    btn_pwd_verify.configure(state="normal", text="✔ Confirmar Cambio")
                    if res.get("ok"):
                        pwd_state["challenge_id"] = ""
                        ent_pwd_cur.delete(0, "end")
                        ent_pwd_new.delete(0, "end")
                        ent_pwd_rep.delete(0, "end")
                        ent_pwd_otp.delete(0, "end")
                        marco_pwd_otp.pack_forget()
                        lbl_pwd_msg.configure(
                            text="✔ Contraseña actualizada. Se cerraron las demás sesiones activas y se envió un aviso a tu correo.",
                            text_color=COLOR_OK,
                        )
                        toast(self, "Contraseña actualizada con éxito.", tipo="ok")
                    else:
                        lbl_pwd_msg.configure(
                            text=f"✖ {res.get('error') or res.get('error_conexion') or 'Código incorrecto.'}",
                            text_color=COLOR_ERR,
                        )

                self._post_ui(_apply)

            threading.Thread(target=_bg, daemon=True).start()

        btn_pwd_verify = boton(
            fila_pwd_otp, "✔ Confirmar Cambio", _confirmar_cambio_pwd,
            variante="primario", width=190, height=38, font=F_SMALL
        )
        btn_pwd_verify.pack(side="left")

        def _iniciar_cambio_pwd():
            if pwd_state["busy"]:
                return
            c_cur = ent_pwd_cur.get().strip()
            c_new = ent_pwd_new.get().strip()
            c_rep = ent_pwd_rep.get().strip()
            if not c_cur or not c_new or not c_rep:
                lbl_pwd_msg.configure(text="⚠ Complete todos los campos de contraseña.", text_color=COLOR_ERR)
                return
            if len(c_new) < 8:
                lbl_pwd_msg.configure(text="⚠ La nueva contraseña debe tener mínimo 8 caracteres.", text_color=COLOR_ERR)
                return
            if c_new != c_rep:
                lbl_pwd_msg.configure(text="⚠ La confirmación no coincide con la nueva contraseña.", text_color=COLOR_ERR)
                return
            if c_cur == c_new:
                lbl_pwd_msg.configure(text="⚠ La nueva contraseña debe ser diferente a la actual.", text_color=COLOR_ERR)
                return

            pwd_state["busy"] = True
            btn_pwd_init.configure(state="disabled", text="Validando clave y enviando OTP…")
            lbl_pwd_msg.configure(text="")

            def _bg():
                res = CloudGateway.iniciar_cambio_password(
                    tok, self._device_hash, self._device_label, dni, c_cur, c_new
                )

                def _apply():
                    pwd_state["busy"] = False
                    if not v.winfo_exists():
                        return
                    btn_pwd_init.configure(state="normal", text="Paso 1: Enviar Código OTP al Correo")
                    if res.get("ok") and res.get("challenge_id"):
                        pwd_state["challenge_id"] = res["challenge_id"]
                        marco_pwd_otp.pack(fill="x", padx=14, pady=(4, 8))
                        lbl_pwd_msg.configure(
                            text=f"✔ Código de 6 dígitos enviado a {res.get('masked_email')}. Ingrésalo abajo.",
                            text_color=P["cian"],
                        )
                        ent_pwd_otp.focus_set()
                    else:
                        lbl_pwd_msg.configure(
                            text=f"✖ {res.get('error') or res.get('error_conexion') or 'No se pudo iniciar el cambio.'}",
                            text_color=COLOR_ERR,
                        )

                self._post_ui(_apply)

            threading.Thread(target=_bg, daemon=True).start()

        btn_pwd_init = boton(
            t_pwd, "Paso 1: Enviar Código OTP al Correo", _iniciar_cambio_pwd,
            variante="azul", width=300, height=36, font=F_SMALL
        )
        btn_pwd_init.pack(anchor="w", padx=14, pady=(0, 6))

        # ── TAB 3: ZONA DE PELIGRO — ELIMINAR CUENTA Y TICKETS ────────────────
        t_del = tabs.tab("Eliminar Cuenta")
        del_state = {"challenge_id": "", "busy": False}

        aviso_del = ctk.CTkFrame(t_del, fg_color=P["err_bg"], corner_radius=10, border_width=1, border_color="#7f1d1d")
        aviso_del.pack(fill="x", padx=14, pady=(10, 8))
        ctk.CTkLabel(
            aviso_del,
            text="⚠ ZONA DE PELIGRO — ACCIÓN IRREVERSIBLE (DERECHO ARCO)\n"
                 "Eliminar tu cuenta borrará permanentemente tu perfil, foto de perfil, sesiones activas, "
                 "dispositivos confiables y TODOS los tickets de diagnóstico y sugerencias vinculados a tu DNI.",
            font=F_SMALL, text_color="#fca5a5", wraplength=600, justify="left", anchor="w"
        ).pack(fill="x", padx=12, pady=10)

        overline(t_del, "Contraseña Actual").pack(anchor="w", padx=14, pady=(2, 2))
        ent_del_pwd = entrada(t_del, "••••••••", show="*", width=420)
        ent_del_pwd.pack(fill="x", padx=14, pady=(0, 6))

        overline(t_del, "Escriba ELIMINAR para confirmar").pack(anchor="w", padx=14, pady=(2, 2))
        ent_del_txt = entrada(t_del, "ELIMINAR", width=420)
        ent_del_txt.pack(fill="x", padx=14, pady=(0, 8))

        lbl_del_msg = ctk.CTkLabel(t_del, text="", font=F_SMALL, text_color=COLOR_ERR, wraplength=610, anchor="w")
        lbl_del_msg.pack(fill="x", padx=14, pady=(2, 6))

        marco_del_otp = ctk.CTkFrame(t_del, fg_color=P["surface"], corner_radius=10, border_width=1, border_color="#7f1d1d")
        overline(marco_del_otp, "Paso 2 — Código OTP Irreversible enviado al correo", color=P["rojo"]).pack(
            anchor="w", padx=12, pady=(8, 4)
        )
        fila_del_otp = ctk.CTkFrame(marco_del_otp, fg_color="transparent")
        fila_del_otp.pack(fill="x", padx=12, pady=(0, 10))
        ent_del_otp = entrada(fila_del_otp, "000000", width=180)
        ent_del_otp.configure(font=F_H2, justify="center")
        ent_del_otp.pack(side="left", padx=(0, 10))

        def _confirmar_eliminar():
            if del_state["busy"] or not del_state["challenge_id"]:
                return
            code = ent_del_otp.get().strip()
            if len(code) != 6 or not code.isdigit():
                lbl_del_msg.configure(text="⚠ Ingrese los 6 dígitos del código OTP.", text_color=COLOR_ERR)
                return
            del_state["busy"] = True
            btn_del_verify.configure(state="disabled", text="Eliminando cuenta y tickets…")

            def _bg():
                res = CloudGateway.verificar_eliminacion_cuenta(
                    tok, self._device_hash, del_state["challenge_id"], code
                )

                def _apply():
                    del_state["busy"] = False
                    if not self.winfo_exists():
                        return
                    if res.get("ok"):
                        n_tkt = res.get("tickets_eliminados", 0)
                        clear_session_token()
                        self._session_token = None
                        self.dni_usuario_activo = None
                        self.usuario_activo_info = {}
                        if v.winfo_exists():
                            v.destroy()
                        self.pantalla_login()
                        toast(
                            self,
                            f"Cuenta eliminada permanentemente ({n_tkt} ticket(s) borrados).",
                            tipo="ok",
                            duracion_ms=5000,
                        )
                    else:
                        if v.winfo_exists():
                            btn_del_verify.configure(state="normal", text="⚠ Eliminar Permanentemente")
                            lbl_del_msg.configure(
                                text=f"✖ {res.get('error') or res.get('error_conexion') or 'Código incorrecto.'}",
                                text_color=COLOR_ERR,
                            )

                self._post_ui(_apply)

            threading.Thread(target=_bg, daemon=True).start()

        btn_del_verify = boton(
            fila_del_otp, "⚠ Eliminar Permanentemente", _confirmar_eliminar,
            variante="peligro", width=230, height=38, font=F_SMALL
        )
        btn_del_verify.pack(side="left")

        def _iniciar_eliminar():
            if del_state["busy"]:
                return
            c_pwd = ent_del_pwd.get().strip()
            c_txt = ent_del_txt.get().strip().upper()
            if not c_pwd:
                lbl_del_msg.configure(text="⚠ Ingrese su contraseña actual.", text_color=COLOR_ERR)
                return
            if c_txt not in ("ELIMINAR", "ELIMINAR MI CUENTA", dni.upper()):
                lbl_del_msg.configure(text="⚠ Escriba ELIMINAR para habilitar la solicitud.", text_color=COLOR_ERR)
                return
            del_state["busy"] = True
            btn_del_init.configure(state="disabled", text="Enviando código OTP de confirmación…")
            lbl_del_msg.configure(text="")

            def _bg():
                res = CloudGateway.iniciar_eliminacion_cuenta(
                    tok, self._device_hash, self._device_label, dni, c_pwd, c_txt
                )

                def _apply():
                    del_state["busy"] = False
                    if not v.winfo_exists():
                        return
                    btn_del_init.configure(state="normal", text="Paso 1: Solicitar Código OTP de Eliminación")
                    if res.get("ok") and res.get("challenge_id"):
                        del_state["challenge_id"] = res["challenge_id"]
                        marco_del_otp.pack(fill="x", padx=14, pady=(4, 8))
                        lbl_del_msg.configure(
                            text=f"⚠ Código irreversible enviado a {res.get('masked_email')}. Ingrésalo abajo para borrar todo.",
                            text_color=P["ambar"],
                        )
                        ent_del_otp.focus_set()
                    else:
                        lbl_del_msg.configure(
                            text=f"✖ {res.get('error') or res.get('error_conexion') or 'No se pudo iniciar la eliminación.'}",
                            text_color=COLOR_ERR,
                        )

                self._post_ui(_apply)

            threading.Thread(target=_bg, daemon=True).start()

        btn_del_init = boton(
            t_del, "Paso 1: Solicitar Código OTP de Eliminación", _iniciar_eliminar,
            variante="peligro", width=330, height=36, font=F_SMALL
        )
        btn_del_init.pack(anchor="w", padx=14, pady=(0, 6))

    def modal_mis_tickets(self, _usar_skeleton: bool = True):
        from ui.workbench_shell import _EmbeddedViewHost

        if self._mostrar_vista_cacheada_en_workbench("tickets", "Mis Tickets Privados"):
            return
        if _usar_skeleton and self._workbench_activo():
            self._ejecutar_con_skeleton(
                "tickets",
                lambda: self.modal_mis_tickets(_usar_skeleton=False),
                titulo="Mis Tickets Privados",
                subtitulo="Cargando centro de flota, reportes PDF y códigos QR…",
            )
            return

        stage_host = self._montar_vista_en_workbench("tickets", "Mis Tickets Privados", cacheable=True)
        if stage_host is not None:
            v = _EmbeddedViewHost(self, stage_host)
            card = tarjeta(stage_host)
            card.pack(fill="both", expand=True, padx=2, pady=0)
        else:
            v = ctk.CTkToplevel(self)
            estilizar_toplevel(v, self, "Centro de Flota y Reportes Privados", 820, 580)
            card = tarjeta(v)
            card.pack(fill="both", expand=True, padx=16, pady=16)

        dni = (self.dni_usuario_activo or "").strip()
        dni_mask = f"••••{dni[-4:]}" if len(dni) >= 4 else (dni or "SIN SESIÓN")

        enc = ctk.CTkFrame(card, fg_color="transparent")
        enc.pack(fill="x", padx=14, pady=(12, 4))
        ic_tk = icono_ui("tickets", color=P["acento"], size=18)
        lbl_tk = ctk.CTkLabel(
            enc, text="  Centro de Flota y Reportes Privados", image=ic_tk, compound="left",
            font=font("h2"), text_color=P["texto"]
        )
        lbl_tk._ic_ref = ic_tk
        lbl_tk.pack(side="left")
        Badge(enc, f"Cuenta DNI {dni_mask}", tipo="ok" if dni else "warn").pack(side="right")

        lbl_resumen = ctk.CTkLabel(
            card,
            text="Organiza los reportes de todas tus PCs, Laptops y Teléfonos por fecha, dispositivo o salud.",
            font=F_SMALL, text_color=P["texto_sec"], anchor="w"
        )
        lbl_resumen.pack(fill="x", padx=14, pady=(0, 6))

        # Barra de controles de filtrado, agrupación y ordenamiento elegibles por el usuario
        controles = ctk.CTkFrame(card, fg_color=P["surface"], corner_radius=9, border_width=1, border_color=P["borde"])
        controles.pack(fill="x", padx=14, pady=(0, 6))

        fila_ctrl = ctk.CTkFrame(controles, fg_color="transparent")
        fila_ctrl.pack(fill="x", padx=10, pady=8)

        ent_filtro = entrada(fila_ctrl, "Filtrar por modelo, ID o error…", width=210, height=30, font=F_SMALL)
        ent_filtro.pack(side="left", padx=(0, 8))

        var_tipo = ctk.StringVar(value="Todos")
        var_agrupar = ctk.StringVar(value="Por Fecha")
        var_orden = ctk.StringVar(value="Más recientes")

        filas_cache: list[dict] = []
        cmp_sel: list[dict] = []

        def _actualizar_btn_comparar():
            n = len(cmp_sel)
            btn_comparar.configure(
                text=f"⚖ Comparar ({n}/2)" if n < 2 else "⚖ Ver Comparativa (2/2)",
                fg_color=P["primario"] if n == 2 else P["card_alt"],
                text_color="#03160f" if n == 2 else P["texto"],
            )

        def _abrir_modal_comparativa(t_a: dict, t_b: dict):
            f_a = str(t_a.get("fecha_creacion") or "")
            f_b = str(t_b.get("fecha_creacion") or "")
            antes, despues = (t_a, t_b) if f_a <= f_b else (t_b, t_a)
            sc_a = int(antes.get("health_score", 100) or 0)
            sc_b = int(despues.get("health_score", 100) or 0)
            delta = sc_b - sc_a

            errs_a = [
                str(e.get("mensaje") or "").strip()
                for e in ((antes.get("specs_json") or {}).get("errores_detectados") or [])
                if isinstance(e, dict) and str(e.get("mensaje") or "").strip()
            ]
            errs_b = [
                str(e.get("mensaje") or "").strip()
                for e in ((despues.get("specs_json") or {}).get("errores_detectados") or [])
                if isinstance(e, dict) and str(e.get("mensaje") or "").strip()
            ]
            set_a, set_b = set(errs_a), set(errs_b)
            resueltas = [m for m in errs_a if m not in set_b]
            nuevas = [m for m in errs_b if m not in set_a]

            cambios_hw = []
            for lbl_hw, key_hw in (("CPU", "cpu"), ("RAM", "ram"), ("GPU", "gpu"), ("Almacenamiento", "almacenamiento")):
                v1 = str(antes.get(key_hw) or "N/D").strip()
                v2 = str(despues.get(key_hw) or "N/D").strip()
                if v1 != v2:
                    cambios_hw.append((lbl_hw, v1, v2))

            vc = ctk.CTkToplevel(self)
            estilizar_toplevel(vc, self, "Comparativa Antes vs. Después — IndiServ Analytica", 700, 520)
            cc = tarjeta(vc)
            cc.pack(fill="both", expand=True, padx=14, pady=14)

            signo = f"+{delta}" if delta > 0 else str(delta)
            vered = (
                f"Mejora confirmada ({signo} pts)"
                if (delta > 0 or (resueltas and not nuevas))
                else (f"Degradación detectada ({signo} pts)" if (delta < 0 or nuevas) else "Sin cambios relevantes")
            )
            ctk.CTkLabel(cc, text="⚖ Comparativa Antes vs. Después", font=F_H2, text_color=P["cian"], anchor="w").pack(
                fill="x", padx=14, pady=(12, 2)
            )
            ctk.CTkLabel(cc, text=vered, font=F_SMALL, text_color=P["primario"] if delta >= 0 else P["rojo"], anchor="w").pack(
                fill="x", padx=14, pady=(0, 8)
            )

            resumen_grid = ctk.CTkFrame(cc, fg_color="transparent")
            resumen_grid.pack(fill="x", padx=14, pady=(0, 8))
            for col in range(3):
                resumen_grid.grid_columnconfigure(col, weight=1, uniform="cmp")
            for idx_c, (tit_c, sub_c, val_c, col_c) in enumerate((
                ("ANTES", str(antes.get("id_ticket", "?")), f"{sc_a}/100", P["ambar"]),
                ("DELTA SALUD", "Evolución", f"{signo} pts", P["primario"] if delta > 0 else (P["rojo"] if delta < 0 else P["texto_sec"])),
                ("DESPUÉS", str(despues.get("id_ticket", "?")), f"{sc_b}/100", P["primario"]),
            )):
                box_c = ctk.CTkFrame(resumen_grid, fg_color=P["surface"], corner_radius=9, border_width=1, border_color=P["borde"])
                box_c.grid(row=0, column=idx_c, padx=4, sticky="nsew")
                ctk.CTkLabel(box_c, text=tit_c, font=F_CAPTION, text_color=P["texto_dim"]).pack(pady=(8, 0))
                ctk.CTkLabel(box_c, text=sub_c[:22], font=F_CAPTION, text_color=P["texto_sec"]).pack()
                ctk.CTkLabel(box_c, text=val_c, font=F_H2, text_color=col_c).pack(pady=(2, 8))

            det_box = ctk.CTkTextbox(cc, height=260, **estilo_textbox())
            det_box.pack(fill="both", expand=True, padx=14, pady=(0, 10))
            lineas_cmp = [
                f"ANTES   : {antes.get('id_ticket')} ({str(antes.get('fecha_creacion') or '')[:16].replace('T', ' ')}) · Salud {sc_a}/100",
                f"DESPUÉS : {despues.get('id_ticket')} ({str(despues.get('fecha_creacion') or '')[:16].replace('T', ' ')}) · Salud {sc_b}/100",
                "",
                "CAMBIOS DE HARDWARE:",
            ]
            if cambios_hw:
                for lbl_hw, v1, v2 in cambios_hw:
                    lineas_cmp.append(f"  • {lbl_hw}: {v1}  →  {v2}")
            else:
                lineas_cmp.append("  • Sin cambios de hardware registrados entre ambos tickets.")
            lineas_cmp += ["", f"ALERTAS RESUELTAS ({len(resueltas)}):"]
            lineas_cmp += ([f"  ✔ {m}" for m in resueltas] if resueltas else ["  • Ninguna alerta cerrada."])
            lineas_cmp += ["", f"ALERTAS NUEVAS ({len(nuevas)}):"]
            lineas_cmp += ([f"  ⚠ {m}" for m in nuevas] if nuevas else ["  • Sin nuevas alertas detectadas."])
            self._insertar_y_bloquear(det_box, "\n".join(lineas_cmp))

            boton(cc, "Cerrar", vc.destroy, variante="neutro", width=120, height=32, font=F_SMALL).pack(pady=(0, 10))

        def _click_comparar():
            if len(cmp_sel) < 2:
                toast(self, "Selecciona 2 tickets con el botón ⚖ para ver la comparativa Antes/Después.", tipo="info")
                return
            _abrir_modal_comparativa(cmp_sel[0], cmp_sel[1])

        btn_comparar = boton(
            enc, "⚖ Comparar (0/2)", _click_comparar,
            variante="util", width=155, height=28, font=F_CAPTION
        )
        btn_comparar.pack(side="right", padx=(0, 8))

        def _toggle_sel_ticket(item: dict):
            tid_sel = item.get("id_ticket")
            for idx_s, existing in enumerate(cmp_sel):
                if existing.get("id_ticket") == tid_sel:
                    cmp_sel.pop(idx_s)
                    _actualizar_btn_comparar()
                    _render_tickets(filas_cache)
                    return
            if len(cmp_sel) >= 2:
                cmp_sel.pop(0)
            cmp_sel.append(item)
            _actualizar_btn_comparar()
            _render_tickets(filas_cache)

        def _tipo_item(item: dict) -> str:
            specs = item.get("specs_json") or {}
            t = str(specs.get("tipo_equipo") or item.get("tipo_equipo") or "").strip().lower()
            if t in ("phone", "smartphone", "tablet", "mobile"):
                return "Teléfono"
            if t in ("desktop", "laptop"):
                return "Laptop" if t == "laptop" else "PC"
            if any(k in f"{item.get('placa_base', '')} {item.get('cpu', '')}".lower() for k in ("laptop", "notebook", "lnvnb", "thinkpad", "ideapad", "macbook", "7735hs", "7435hs")):
                return "Laptop"
            return "PC"

        def _modelo_item(item: dict) -> str:
            specs = item.get("specs_json") or {}
            m = str(specs.get("modelo_comercial") or "").strip()
            if m:
                return m
            return str(item.get("placa_base") or item.get("cpu") or "Equipo").strip()

        def _render_tickets(filas: list[dict]):
            if not v.winfo_exists():
                return
            for w in scroll.winfo_children():
                w.destroy()
            if not dni:
                ctk.CTkLabel(
                    scroll,
                    text="Inicie sesión con su cuenta para ver sus reportes privados.",
                    font=F_SMALL, text_color=P["texto_sec"]
                ).pack(pady=24)
                return
            if not filas:
                ctk.CTkLabel(
                    scroll,
                    text=f"Aún no tienes tickets guardados con tu cuenta ({dni_mask}).\n"
                         "Genera un diagnóstico o abre el Visor 3D para registrar tu primer reporte.",
                    font=F_SMALL, text_color=P["texto_sec"], justify="center"
                ).pack(pady=28)
                return

            kw = ent_filtro.get().strip().lower()
            f_tipo = var_tipo.get()
            f_agrupar = var_agrupar.get()
            f_orden = var_orden.get()

            filtradas = []
            for item in filas:
                t_lbl = _tipo_item(item)
                score = int(item.get("health_score", 100) or 0)
                errs = (item.get("specs_json") or {}).get("errores_detectados") or []
                if f_tipo == "Laptops" and t_lbl != "Laptop":
                    continue
                if f_tipo == "PCs" and t_lbl != "PC":
                    continue
                if f_tipo == "Teléfonos" and t_lbl != "Teléfono":
                    continue
                if f_tipo == "Con Alertas" and score >= 80 and not errs:
                    continue
                if kw:
                    hay = f"{item.get('id_ticket', '')} {_modelo_item(item)} {item.get('diagnostico', '')} {item.get('fecha_creacion', '')}".lower()
                    if kw not in hay:
                        continue
                filtradas.append(item)

            if f_orden == "Más antiguos":
                filtradas.sort(key=lambda x: str(x.get("fecha_creacion") or ""))
            elif f_orden == "Peor salud":
                filtradas.sort(key=lambda x: (int(x.get("health_score", 100) or 0), str(x.get("fecha_creacion") or "")))
            elif f_orden == "Mejor salud":
                filtradas.sort(key=lambda x: (-int(x.get("health_score", 100) or 0), str(x.get("fecha_creacion") or "")))
            elif f_orden == "Modelo (A-Z)":
                filtradas.sort(key=lambda x: _modelo_item(x).lower())
            else:
                filtradas.sort(key=lambda x: str(x.get("fecha_creacion") or ""), reverse=True)

            unicos = {f"{_tipo_item(x)}::{_modelo_item(x).lower()}" for x in filas}
            alertas_tot = sum(1 for x in filas if int(x.get("health_score", 100) or 0) < 80 or bool((x.get("specs_json") or {}).get("errores_detectados")))
            crit_tot = sum(1 for x in filas if int(x.get("health_score", 100) or 0) < 55)
            avg_h = round(sum(int(x.get("health_score", 100) or 0) for x in filas) / len(filas)) if filas else 100
            n_pc = sum(1 for x in filas if _tipo_item(x) == "PC")
            n_lap = sum(1 for x in filas if _tipo_item(x) == "Laptop")
            n_tel = sum(1 for x in filas if _tipo_item(x) == "Teléfono")
            fallas_freq: dict[str, int] = {}
            for x in filas:
                for er in ((x.get("specs_json") or {}).get("errores_detectados") or []):
                    if isinstance(er, dict):
                        ar = str(er.get("area") or "General").strip()
                        fallas_freq[ar] = fallas_freq.get(ar, 0) + 1
            top_f = max(fallas_freq.items(), key=lambda kv: kv[1])[0] if fallas_freq else "Sin fallas"
            lbl_resumen.configure(
                text=f"📊 Flota: {len(filas)} reportes ({n_pc} PC · {n_lap} Lap · {n_tel} Tel) · {len(unicos)} equipos · "
                     f"Salud prom. {avg_h}/100 · {alertas_tot} alertas ({crit_tot} crít.) · Falla top: {top_f}  |  Mostrando {len(filtradas)}"
            )

            if not filtradas:
                ctk.CTkLabel(
                    scroll, text="No hay reportes que coincidan con el filtro aplicado.",
                    font=F_SMALL, text_color=P["texto_sec"]
                ).pack(pady=24)
                return

            grupos: list[tuple[str | None, list[dict]]] = []
            if f_agrupar == "Lista plana":
                grupos = [(None, filtradas)]
            else:
                mapa_g: dict[str, list[dict]] = {}
                for item in filtradas:
                    if f_agrupar == "Por Fecha":
                        f_raw = str(item.get("fecha_creacion") or "")
                        clave = f"📅 {f_raw[:10]}" if len(f_raw) >= 10 else "📅 Sin fecha"
                    else:
                        clave = f"💻 {_modelo_item(item)} ({_tipo_item(item)})"
                    mapa_g.setdefault(clave, []).append(item)
                grupos = list(mapa_g.items())

            for titulo_g, items_g in grupos:
                if titulo_g:
                    hdr = ctk.CTkFrame(scroll, fg_color="transparent")
                    hdr.pack(fill="x", padx=6, pady=(8, 2))
                    ctk.CTkLabel(
                        hdr, text=f"{titulo_g}  ({len(items_g)})",
                        font=F_H3, text_color=P["cian"], anchor="w"
                    ).pack(side="left")

                for item in items_g:
                    t_id = item.get("id_ticket", "?")
                    specs = item.get("specs_json") or {}
                    evento = specs.get("tipo_evento") or "Diagnóstico"
                    etiqueta_tipo = _tipo_item(item)
                    score = int(item.get("health_score", 100) or 0)
                    equipo = _modelo_item(item)
                    errs = specs.get("errores_detectados") or []
                    diag_txt = (item.get("diagnostico") or "").strip()
                    fecha_raw = str(item.get("fecha_creacion") or "")
                    fecha_fmt = fecha_raw[:16].replace("T", " ") if len(fecha_raw) >= 16 else ""

                    borde_c = P["rojo"] if score < 55 else (P["ambar"] if score < 80 or errs else P["borde"])
                    fila = ctk.CTkFrame(
                        scroll, fg_color=P["surface"], corner_radius=9,
                        border_width=1, border_color=borde_c
                    )
                    fila.pack(fill="x", padx=6, pady=3)

                    info_box = ctk.CTkFrame(fila, fg_color="transparent")
                    info_box.pack(side="left", fill="x", expand=True, padx=10, pady=7)

                    err_tag = f"  ·  ⚠ {len(errs)} alerta(s)" if errs else ""
                    meta_line = f"[{evento}]  {t_id}  ·  {etiqueta_tipo}  ·  Salud {score}/100{err_tag}"
                    if fecha_fmt:
                        meta_line += f"  ·  {fecha_fmt}"
                    ctk.CTkLabel(
                        info_box, text=meta_line,
                        font=F_SMALL, text_color=P["texto"], anchor="w"
                    ).pack(fill="x")
                    detalle = diag_txt if diag_txt else str(equipo)
                    ctk.CTkLabel(
                        info_box, text=f"{str(equipo)[:45]} — {detalle}"[:105],
                        font=F_CAPTION, text_color=P["texto_sec"], anchor="w"
                    ).pack(fill="x")

                    st_val = str(item.get("share_token") or "").strip()
                    url_3d = f"https://indiserv-web3d.vercel.app/?ticket={t_id}" + (f"#st={st_val}" if st_val else "")

                    def _exportar_html_pdf(_it=item, _u=url_3d, _tid=t_id, _eq=equipo, _sc=score, _st=st_val):
                        try:
                            url_export = f"https://indiserv-web3d.vercel.app/?ticket={_tid}"
                            incluir_st = False
                            if _st:
                                from tkinter import messagebox as _msgbox
                                incluir_st = bool(
                                    _msgbox.askyesno(
                                        "Privacidad del Enlace en Reporte Local",
                                        "¿Desea incluir el enlace/QR temporal público de 72 h (#st=) dentro del archivo HTML local?\n\n"
                                        "• Sí: cualquiera con este archivo podrá ver el ticket 3D durante 72 h sin iniciar sesión.\n"
                                        "• No (Recomendado): guarda solo el enlace privado (?ticket=...) sin secretos en disco.",
                                        default="no",
                                        parent=self,
                                    )
                                )
                                if incluir_st:
                                    url_export = _u
                            base_dir = os.path.join(os.path.expanduser("~"), "Reportes_IndiServ")
                            os.makedirs(base_dir, exist_ok=True)
                            safe_id = "".join(c for c in str(_tid) if c.isalnum() or c in "-_")[:48] or "ticket"
                            out_path = os.path.join(base_dir, f"Reporte_{safe_id}.html")
                            uinfo = getattr(self, "usuario_activo_info", {}) or {}
                            is_pro = str(uinfo.get("plan_tier") or "").lower() == "pro"
                            import re as _re
                            _img_re = _re.compile(r"^data:image/(png|jpeg|webp);base64,[A-Za-z0-9+/=]+$")
                            bn_uri = str(uinfo.get("banner_data") or "").strip()
                            av_uri = str(uinfo.get("avatar_data") or "").strip()
                            banner_html = (
                                f"<div style='width:100%;height:110px;border-radius:12px;overflow:hidden;margin-bottom:12px;border:1px solid #cbd5e1'>"
                                f"<img src='{_html.escape(bn_uri)}' style='width:100%;height:100%;object-fit:cover;display:block'/></div>"
                                if _img_re.match(bn_uri)
                                else ""
                            )
                            av_html = (
                                f"<img src='{_html.escape(av_uri)}' style='width:40px;height:40px;border-radius:999px;object-fit:cover;border:2px solid #cbd5e1'/>"
                                if _img_re.match(av_uri)
                                else ""
                            )
                            chip = (
                                "<span style='background:#f59e0b;color:#fff;font-size:10px;font-weight:700;padding:2px 6px;border-radius:4px;margin-right:6px'>OPERADOR PRO VERIFICADO</span>"
                                if is_pro
                                else "<span style='background:#0f172a;color:#fff;font-size:10px;font-weight:700;padding:2px 6px;border-radius:4px;margin-right:6px'>OPERADOR TÉCNICO</span>"
                            )
                            pro_hdr = (
                                f"<div style='display:flex;align-items:center;gap:10px;background:{'#fffbeb' if is_pro else '#f8fafc'};"
                                f"border:1px solid {'#f59e0b' if is_pro else '#cbd5e1'};border-radius:10px;padding:10px;margin-bottom:14px'>"
                                f"{av_html}<div>{chip}<strong>{_html.escape(str(uinfo.get('nickname') or 'Operador IndiServ'))}</strong>"
                                + (f"<div style='font-size:11px;color:#475569;margin-top:2px'>{_html.escape(str(uinfo.get('bio')))}</div>" if uinfo.get("bio") else "")
                                + "</div></div>"
                            )
                            qr_box = ""
                            try:
                                import segno  # type: ignore
                                qr_svg = segno.make(url_export).svg_inline(scale=3, border=1, dark="#0f172a")
                                qr_box = (
                                    f"<div style='text-align:center;border:1px solid #cbd5e1;border-radius:10px;padding:6px;flex-shrink:0'>"
                                    f"{qr_svg}<div style='font-size:9px;color:#475569;font-family:monospace'>Visor 3D QR{' (72 h)' if incluir_st else ' (Privado)'}</div></div>"
                                )
                            except Exception:
                                qr_box = ""

                            doc_html = (
                                "<!doctype html><html lang='es'><head><meta charset='utf-8'/>"
                                f"<title>Reporte {_html.escape(str(_tid))} — IndiServ Analytica</title>"
                                "<style>body{font-family:Segoe UI,sans-serif;margin:28px;color:#0f172a;font-size:13px}"
                                ".hdr{display:flex;justify-content:space-between;align-items:center;gap:16px;border-bottom:2px solid #0f172a;padding-bottom:12px;margin-bottom:14px}"
                                ".box{border:1px solid #cbd5e1;border-radius:10px;padding:12px;margin:10px 0;background:#f8fafc}"
                                "@media print{button{display:none}}</style></head><body>"
                                f"{banner_html}"
                                f"<div class='hdr'><div><h1 style='margin:0;font-size:20px'>IndiServ Analytica — Reporte Técnico {_html.escape(str(_tid))}</h1>"
                                f"<p style='margin:4px 0 0;color:#475569'>Equipo: <strong>{_html.escape(str(_eq))}</strong> · Salud Global: <strong>{_sc}/100</strong></p></div>{qr_box}</div>"
                                f"{pro_hdr}"
                                f"<div class='box'><strong>CPU:</strong> {_html.escape(str(_it.get('cpu') or 'N/D'))}<br/>"
                                f"<strong>RAM:</strong> {_html.escape(str(_it.get('ram') or 'N/D'))}<br/>"
                                f"<strong>GPU:</strong> {_html.escape(str(_it.get('gpu') or 'N/D'))}<br/>"
                                f"<strong>Almacenamiento:</strong> {_html.escape(str(_it.get('almacenamiento') or 'N/D'))}</div>"
                                f"<div class='box'><strong>Diagnóstico:</strong> {_html.escape(str(_it.get('diagnostico') or 'Sin hallazgos críticos.'))}<br/><br/>"
                                f"<strong>Solución:</strong> {_html.escape(str(_it.get('solucion') or 'Operación nominal.'))}</div>"
                                f"<p>Visor 3D interactivo: <a href='{_html.escape(url_export)}'>{_html.escape(url_export)}</a></p>"
                                "<button onclick='window.print()'>Imprimir / Guardar PDF</button>"
                                "</body></html>"
                            )
                            with open(out_path, "w", encoding="utf-8") as fh:
                                fh.write(doc_html)
                            webbrowser.open(f"file:///{out_path.replace(os.sep, '/')}")
                            toast(self, f"Reporte PDF/HTML con QR generado: {os.path.basename(out_path)}", tipo="ok")
                        except Exception as exc:
                            toast(self, f"No se pudo exportar el reporte: {exc}", tipo="err")

                    is_cmp_picked = any(x.get("id_ticket") == t_id for x in cmp_sel)
                    boton(
                        fila, "Abrir Reporte 3D",
                        lambda u=url_3d: webbrowser.open(u),
                        variante="primario", width=116, height=30, font=F_SMALL
                    ).pack(side="right", padx=(4, 10), pady=8)
                    boton(
                        fila, "📄 PDF",
                        _exportar_html_pdf,
                        variante="util", width=64, height=30, font=F_CAPTION
                    ).pack(side="right", padx=(4, 0), pady=8)
                    boton(
                        fila, "✓" if is_cmp_picked else "⚖",
                        (lambda _it=item: _toggle_sel_ticket(_it)),
                        variante="primario" if is_cmp_picked else "util",
                        width=34, height=30, font=F_CAPTION
                    ).pack(side="right", padx=(6, 0), pady=8)

        def _cerrar_modal():
            try:
                v.grab_release()
            except Exception:
                pass
            try:
                v.destroy()
            except Exception:
                pass

        v.protocol("WM_DELETE_WINDOW", _cerrar_modal)

        filtro_after = {"id": None}

        def _refiltrar(_val=None):
            if filtro_after["id"]:
                try:
                    v.after_cancel(filtro_after["id"])
                except Exception:
                    pass
                filtro_after["id"] = None
            _render_tickets(filas_cache)

        def _refiltrar_debounced(_ev=None):
            if filtro_after["id"]:
                try:
                    v.after_cancel(filtro_after["id"])
                except Exception:
                    pass
            filtro_after["id"] = v.after(150, _refiltrar)

        estilo_opt = {k: val for k, val in estilo_combo().items() if k != "border_color"}
        ent_filtro.bind("<KeyRelease>", _refiltrar_debounced)
        ctk.CTkOptionMenu(
            fila_ctrl, variable=var_tipo,
            values=["Todos", "Laptops", "PCs", "Teléfonos", "Con Alertas"],
            command=_refiltrar, width=118, height=30, **estilo_opt
        ).pack(side="left", padx=(0, 6))
        ctk.CTkOptionMenu(
            fila_ctrl, variable=var_agrupar,
            values=["Por Fecha", "Por Equipo", "Lista plana"],
            command=_refiltrar, width=118, height=30, **estilo_opt
        ).pack(side="left", padx=(0, 6))
        ctk.CTkOptionMenu(
            fila_ctrl, variable=var_orden,
            values=["Más recientes", "Más antiguos", "Peor salud", "Mejor salud", "Modelo (A-Z)"],
            command=_refiltrar, width=132, height=30, **estilo_opt
        ).pack(side="left")

        scroll = ctk.CTkScrollableFrame(card, fg_color=P["bg"], corner_radius=8)
        scroll.pack(fill="both", expand=True, padx=14, pady=4)
        habilitar_scroll_fluido(scroll)

        lbl_estado = ctk.CTkLabel(
            scroll, text="Consultando tus reportes privados en Supabase…",
            font=F_SMALL, text_color=P["texto_sec"]
        )
        lbl_estado.pack(pady=24)

        def _cargar_en_hilo():
            filas = CloudGateway.listar_tickets_usuario(dni, limite=120)
            filas_cache[:] = filas
            try:
                self.after(0, lambda f=list(filas): _render_tickets(f))
            except Exception:
                pass

        threading.Thread(target=_cargar_en_hilo, daemon=True).start()

        def _cargar_alertas():
            alertas = CloudGateway.listar_alertas_honeytoken()

            def _render_alertas():
                if not v.winfo_exists():
                    return
                for w in scroll.winfo_children():
                    w.destroy()
                if not alertas:
                    ctk.CTkLabel(
                        scroll,
                        text="✔ 0 alertas de Honeytoken disparadas.\nNingún intruso ha tocado las trampas señuelo.",
                        font=F_SMALL, text_color=COLOR_OK, justify="center"
                    ).pack(pady=28)
                    return
                for al in alertas:
                    fila = ctk.CTkFrame(
                        scroll, fg_color=P["surface"], corner_radius=8,
                        border_width=1, border_color=P["rojo"]
                    )
                    fila.pack(fill="x", padx=6, pady=4)
                    ctk.CTkLabel(
                        fila,
                        text=f"🍯 {al.get('id_ticket', 'HONEY')}  ·  {al.get('sugerencia', '')}",
                        font=F_CAPTION, text_color=P["texto"], anchor="w", wraplength=580, justify="left"
                    ).pack(fill="x", padx=10, pady=8)

            try:
                self.after(0, _render_alertas)
            except Exception:
                pass

        fila_b = ctk.CTkFrame(card, fg_color="transparent")
        fila_b.pack(pady=(6, 12))
        boton(
            fila_b, "⟳ Mis Tickets",
            lambda: threading.Thread(target=_cargar_en_hilo, daemon=True).start(),
            variante="neutro", width=130, height=32, font=F_SMALL
        ).pack(side="left", padx=6)
        es_admin = str((getattr(self, "usuario_activo_info", {}) or {}).get("rol") or "").lower() == "admin"
        if es_admin:
            boton(
                fila_b, "Alertas Honeytoken",
                lambda: threading.Thread(target=_cargar_alertas, daemon=True).start(),
                variante="ambar", icono="shield", icono_size=14, width=175, height=32, font=font("small_bold")
            ).pack(side="left", padx=6)
        boton(
            fila_b, "Cerrar", _cerrar_modal,
            variante="neutro", width=110, height=32, font=font("small")
        ).pack(side="left", padx=6)

    def modal_sugerencias(self):
        v = ctk.CTkToplevel(self)
        estilizar_toplevel(v, self, "Buzón de Soporte y Sugerencias", 560, 420)

        card = tarjeta(v)
        card.pack(fill="both", expand=True, padx=16, pady=16)

        enc = ctk.CTkFrame(card, fg_color="transparent")
        enc.pack(fill="x", padx=14, pady=(12, 2))
        ic_fb = icono_ui("feedback", color=P["acento"], size=18)
        lbl_fb = ctk.CTkLabel(
            enc, text="  Buzón Técnico de Soporte y Mejoras", image=ic_fb, compound="left",
            font=font("h2"), text_color=P["texto"]
        )
        lbl_fb._ic_ref = ic_fb
        lbl_fb.pack(side="left")
        Badge(enc, "Sync Supabase", tipo="info").pack(side="right")

        ctk.CTkLabel(
            card, text="Describa la observación, nuevo síntoma o mejora que desea registrar:",
            font=font("small"), text_color=P["texto_sec"], anchor="w"
        ).pack(fill="x", padx=14, pady=(2, 6))

        txt_sug = ctk.CTkTextbox(card, width=500, height=175, **estilo_textbox())
        txt_sug.pack(padx=14, pady=4, fill="both", expand=True)

        lbl_estado = ctk.CTkLabel(card, text="", font=font("small"))
        lbl_estado.pack(pady=4)

        def enviar_feedback():
            texto = txt_sug.get("0.0", "end").strip()
            if not texto:
                lbl_estado.configure(text="Ingrese una descripción válida.", text_color=P["rojo"])
                return

            t_id = generate_secure_ticket_id(self.dni_usuario_activo, "SUG")

            ruta_sug = os.path.join(_obtener_carpeta_reportes(), "sugerencias_locales.txt")
            with open(ruta_sug, "a", encoding="utf-8") as s:
                s.write(f"[{t_id}] {texto}\n")

            def _subir():
                CloudGateway.subir_sugerencia(t_id, texto)

            threading.Thread(target=_subir, daemon=True).start()

            lbl_estado.configure(
                text=f"Sugerencia registrada y sincronizada. Ticket: {t_id}",
                text_color=P["primario"]
            )
            txt_sug.delete("0.0", "end")

        fila_b = ctk.CTkFrame(card, fg_color="transparent")
        fila_b.pack(pady=(4, 12))
        boton(fila_b, "Enviar Sugerencia", enviar_feedback, variante="primario", icono="check", icono_size=14, width=190, height=34).pack(
            side="left", padx=6
        )
        boton(fila_b, "Cerrar", v.destroy, variante="neutro", width=110, height=34).pack(
            side="left", padx=6
        )
