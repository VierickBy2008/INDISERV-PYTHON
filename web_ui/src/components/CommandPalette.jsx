import React, { useEffect, useMemo, useRef, useState } from "react";
import { Search } from "lucide-react";

// Paleta Ctrl+K instantánea (sin animación de entrada para máxima velocidad estilo Raycast)
export default function CommandPalette({ open, onClose, commands = [] }) {
  const [query, setQuery] = useState("");
  const [sel, setSel] = useState(0);
  const inputRef = useRef(null);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return commands;
    const toks = q.split(/\s+/);
    return commands.filter((c) => {
      const hay = `${c.title} ${c.group} ${c.keywords || ""}`.toLowerCase();
      return toks.every((t) => hay.includes(t));
    });
  }, [query, commands]);

  useEffect(() => {
    if (open) {
      setQuery("");
      setSel(0);
      requestAnimationFrame(() => inputRef.current?.focus());
    }
  }, [open]);

  useEffect(() => {
    setSel(0);
  }, [query]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e) => {
      if (e.key === "Escape") {
        e.preventDefault();
        onClose();
      } else if (e.key === "ArrowDown") {
        e.preventDefault();
        setSel((i) => (filtered.length ? (i + 1) % filtered.length : 0));
      } else if (e.key === "ArrowUp") {
        e.preventDefault();
        setSel((i) => (filtered.length ? (i - 1 + filtered.length) % filtered.length : 0));
      } else if (e.key === "Enter" && filtered[sel]) {
        e.preventDefault();
        const item = filtered[sel];
        onClose();
        item.action?.();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, filtered, sel, onClose]);

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center pt-[11vh] bg-black/55 backdrop-blur-[2px] p-4"
      onClick={onClose}
    >
      <div
        className="w-full max-w-[620px] rounded-xl bg-[var(--card)] border border-[var(--border-strong)] shadow-2xl overflow-hidden"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center gap-2.5 px-4 py-3 border-b border-[var(--border)] bg-[var(--header)]">
          <Search className="w-4 h-4 text-[var(--accent)] shrink-0" />
          <input
            ref={inputRef}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Buscar vista, diagnóstico, BIOS, tickets o tienda…"
            className="flex-1 bg-transparent text-[13.5px] text-[var(--text)] placeholder:text-[var(--text-dim)] focus:outline-none"
          />
          <kbd className="px-1.5 py-0.5 text-[10px] font-mono-tabular rounded bg-[var(--surface)] border border-[var(--border)] text-[var(--text-dim)]">
            ESC
          </kbd>
        </div>

        <div className="max-h-[380px] overflow-y-auto p-2">
          {filtered.length === 0 ? (
            <div className="py-10 text-center text-[12.5px] text-[var(--text-dim)]">
              Sin comandos coincidentes. Prueba con "CPU", "BIOS", "Stress", "Tickets" o "Tienda".
            </div>
          ) : (
            filtered.map((item, idx) => {
              const Icon = item.icon;
              const active = idx === sel;
              return (
                <button
                  key={item.id}
                  onMouseEnter={() => setSel(idx)}
                  onClick={() => {
                    onClose();
                    item.action?.();
                  }}
                  className={`w-full flex items-center justify-between gap-3 px-3 py-2 rounded-lg text-left cursor-pointer border ${
                    active
                      ? "bg-[var(--accent-soft)] border-[var(--accent)]/40 text-[var(--text)]"
                      : "bg-transparent border-transparent text-[var(--text-sec)] hover:text-[var(--text)]"
                  }`}
                >
                  <div className="flex items-center gap-2.5 min-w-0">
                    {Icon && (
                      <Icon
                        className={`w-4 h-4 shrink-0 ${
                          active ? "text-[var(--accent)]" : "text-[var(--text-dim)]"
                        }`}
                      />
                    )}
                    <span className="text-[13px] font-medium truncate">{item.title}</span>
                  </div>
                  <span
                    className={`font-mono-tabular text-[11px] shrink-0 ${
                      active ? "text-[var(--accent)]" : "text-[var(--text-dim)]"
                    }`}
                  >
                    {item.shortcut || item.group}
                  </span>
                </button>
              );
            })
          )}
        </div>

        <div className="px-4 py-2 border-t border-[var(--border)] bg-[var(--surface)] flex items-center justify-between text-[11px] font-mono-tabular text-[var(--text-dim)]">
          <span>↑/↓ Navegar · Enter Ejecutar · Esc Cerrar</span>
          <span>Ctrl+1..7 Telemetría</span>
        </div>
      </div>
    </div>
  );
}
