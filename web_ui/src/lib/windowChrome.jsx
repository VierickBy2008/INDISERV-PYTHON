import React from "react";
import { callApi } from "./bridge";

const MIN_WIN_W = 1040;
const MIN_WIN_H = 680;

/**
 * Inicia el arrastre nativo Win32 (HTCAPTION -> Aero Snap en Windows) o arrastre
 * suave multiplataforma (macOS Cocoa / Linux Qt-GTK) cuando se pulsa la barra superior.
 */
export async function onTitlebarMouseDown(e) {
  if (e.button !== 0 || e.detail >= 2) return;
  if (e.target.closest("button, a, input, select, textarea, .no-drag")) return;

  const startSX = e.screenX;
  const startSY = e.screenY;
  const res = await callApi("window_start_native_drag");
  if (!res?.ok || res.mode !== "js") return;

  const baseX = Number(res.x || 0);
  const baseY = Number(res.y || 0);
  let rafId = null;
  let pending = null;

  const onMove = (ev) => {
    pending = [baseX + (ev.screenX - startSX), baseY + (ev.screenY - startSY)];
    if (rafId !== null) return;
    rafId = requestAnimationFrame(() => {
      rafId = null;
      if (pending) callApi("window_move_to", Math.round(pending[0]), Math.round(pending[1]));
    });
  };

  const onUp = () => {
    if (rafId !== null) cancelAnimationFrame(rafId);
    window.removeEventListener("mousemove", onMove);
    window.removeEventListener("mouseup", onUp);
  };

  window.addEventListener("mousemove", onMove);
  window.addEventListener("mouseup", onUp);
}

export function onTitlebarDoubleClick(e) {
  if (e.target.closest("button, a, input, select, textarea, .no-drag")) return;
  callApi("window_toggle_maximize");
}

/**
 * Bordes y esquinas invisibles de 5 px para redimensionamiento nativo (Win32)
 * o multiplataforma (macOS / Linux).
 */
export function WindowResizeHandles() {
  const start = (edge) => async (e) => {
    if (e.button !== 0) return;
    e.preventDefault();
    e.stopPropagation();

    const startSX = e.screenX;
    const startSY = e.screenY;
    const res = await callApi("window_start_resize", edge);
    if (!res?.ok || res.mode !== "js" || !res.bounds) return;

    const b = res.bounds;
    let rafId = null;
    let nextRect = null;

    const onMove = (ev) => {
      const dx = ev.screenX - startSX;
      const dy = ev.screenY - startSY;
      let nx = b.x;
      let ny = b.y;
      let nw = b.w;
      let nh = b.h;

      if (edge.includes("right")) nw = Math.max(MIN_WIN_W, b.w + dx);
      if (edge.includes("bottom")) nh = Math.max(MIN_WIN_H, b.h + dy);
      if (edge.includes("left")) {
        const candW = Math.max(MIN_WIN_W, b.w - dx);
        nx = b.x + (b.w - candW);
        nw = candW;
      }
      if (edge.includes("top")) {
        const candH = Math.max(MIN_WIN_H, b.h - dy);
        ny = b.y + (b.h - candH);
        nh = candH;
      }
      nextRect = [Math.round(nx), Math.round(ny), Math.round(nw), Math.round(nh)];
      if (rafId !== null) return;
      rafId = requestAnimationFrame(() => {
        rafId = null;
        if (nextRect) callApi("window_set_bounds", ...nextRect);
      });
    };

    const onUp = () => {
      if (rafId !== null) cancelAnimationFrame(rafId);
      window.removeEventListener("mousemove", onMove);
      window.removeEventListener("mouseup", onUp);
    };

    window.addEventListener("mousemove", onMove);
    window.addEventListener("mouseup", onUp);
  };

  return (
    <>
      <div onMouseDown={start("top")} className="fixed top-0 left-2 right-2 h-[5px] z-[90] cursor-ns-resize" />
      <div onMouseDown={start("bottom")} className="fixed bottom-0 left-2 right-2 h-[5px] z-[90] cursor-ns-resize" />
      <div onMouseDown={start("left")} className="fixed top-2 bottom-2 left-0 w-[5px] z-[90] cursor-ew-resize" />
      <div onMouseDown={start("right")} className="fixed top-2 bottom-2 right-0 w-[5px] z-[90] cursor-ew-resize" />
      <div onMouseDown={start("top-left")} className="fixed top-0 left-0 w-2.5 h-2.5 z-[95] cursor-nwse-resize" />
      <div onMouseDown={start("top-right")} className="fixed top-0 right-0 w-2.5 h-2.5 z-[95] cursor-nesw-resize" />
      <div onMouseDown={start("bottom-left")} className="fixed bottom-0 left-0 w-2.5 h-2.5 z-[95] cursor-nesw-resize" />
      <div onMouseDown={start("bottom-right")} className="fixed bottom-0 right-0 w-2.5 h-2.5 z-[95] cursor-nwse-resize" />
    </>
  );
}
