import React, { useCallback, useEffect, useMemo, useState } from "react";
import { motion, AnimatePresence } from "motion/react";
import {
  LayoutDashboard,
  Cpu,
  Monitor,
  HardDrive,
  Wifi,
  Power,
  Sliders,
  GitBranch,
  ListChecks,
  Search,
  Activity,
  Map,
  Box,
  Ticket,
  User,
  Save,
  RefreshCw,
  Maximize2,
  Minus,
  Square,
  X,
  MessageSquare,
  Shield,
  LogOut,
  Palette,
  Zap,
  Laptop,
  Terminal,
  Download,
  ShieldCheck,
} from "lucide-react";
import { callApi, subscribeEvent } from "./lib/bridge";
import { onTitlebarDoubleClick, onTitlebarMouseDown, WindowResizeHandles } from "./lib/windowChrome";
import { useI18n } from "./i18n/context";
import { Badge, Button, MeterBar, Modal, OrbitalLoader, ToastStack } from "./components/Primitives";
import AuthPortal from "./components/AuthPortal";
import CommandPalette from "./components/CommandPalette";
import {
  GeneralView,
  CpuRamView,
  GpuView,
  DisksView,
  NetworkView,
  StartupRestoreView,
  BiosMaintenanceView,
} from "./views/TelemetryViews";
import {
  TreeDiagView,
  MultisymptomView,
  AiSearchView,
  MicroStressView,
} from "./views/DiagnosticsViews";
import {
  HardwareMap2DView,
  DigitalTwin3DView,
  TicketsView,
  AccountStoreView,
} from "./views/VisualAndAccountViews";

const TELEMETRY_NAV = [
  { id: "General", key: "nav.general", shortKey: "nav.summaryShort", icon: LayoutDashboard, keycap: "1" },
  { id: "CPU / RAM", key: "nav.cpuRam", shortKey: "nav.cpuRam", icon: Cpu, keycap: "2" },
  { id: "Gráficos", key: "nav.gpu", shortKey: "nav.gpu", icon: Monitor, keycap: "3" },
  { id: "Discos", key: "nav.disks", shortKey: "nav.disks", icon: HardDrive, keycap: "4" },
  { id: "Red", key: "nav.network", shortKey: "nav.network", icon: Wifi, keycap: "5" },
  { id: "Inicio & Respaldo", key: "nav.startupRestore", shortKey: "nav.startupShort", icon: Power, keycap: "6" },
  { id: "IA & Mantenimiento", key: "nav.biosMaint", shortKey: "nav.maintShort", icon: Sliders, keycap: "7" },
];

const DIAG_NAV = [
  { id: "arbol", key: "nav.tree", icon: GitBranch, tint: "var(--ok)" },
  { id: "multisintoma", key: "nav.multisymptom", icon: ListChecks, tint: "var(--accent)" },
  { id: "buscador", key: "nav.aiSearch", icon: Search, tint: "#60a5fa" },
  { id: "stress", key: "nav.stress", icon: Activity, tint: "var(--violet)" },
];

const VIZ_NAV = [
  { id: "mapa2d", key: "nav.map2d", icon: Map, tint: "var(--warn)" },
  { id: "twin3d", key: "nav.twin3d", icon: Box, tint: "var(--accent)" },
  { id: "tickets", key: "nav.tickets", icon: Ticket, tint: "var(--ok)" },
  { id: "cuenta", key: "nav.account", icon: User, tint: "var(--accent)" },
];

const VIEW_TITLE_KEYS = Object.fromEntries(
  [...TELEMETRY_NAV, ...DIAG_NAV, ...VIZ_NAV].map((x) => [x.id, x.key])
);

export default function App() {
  const { t, setLocale, setColorMode } = useI18n();
  const [boot, setBoot] = useState(null);
  const [activeTheme, setActiveTheme] = useState("windows");
  const [previewTheme, setPreviewTheme] = useState(null); // { osKey, secondsLeft } — vista previa temporal sin persistencia
  const [checkingSession, setCheckingSession] = useState(true);
  const [user, setUser] = useState(null);

  const [view, setView] = useState("General");
  const [hwState, setHwState] = useState(null);
  const [live, setLive] = useState({ cpu: 0, ram: 0, cores: [], freq_ghz: 0 });
  const [cpuSeries, setCpuSeries] = useState([12, 16, 14, 19]);
  const [ramSeries, setRamSeries] = useState([42, 42, 43, 42]);

  const [paletteOpen, setPaletteOpen] = useState(false);
  const [legalOpen, setLegalOpen] = useState(false);
  const [ideasOpen, setIdeasOpen] = useState(false);
  const [ideaText, setIdeaText] = useState("");
  const [expressRes, setExpressRes] = useState(null);

  const [treeBranch, setTreeBranch] = useState(null);
  const [treeVerdictCode, setTreeVerdictCode] = useState(null);
  const [preselectedSymptoms, setPreselectedSymptoms] = useState(null);
  const [mapCategory, setMapCategory] = useState("");
  const [twinTicketId, setTwinTicketId] = useState("");
  const [accountTab, setAccountTab] = useState("Estilo de SO");
  const [legalFallback, setLegalFallback] = useState("");

  useEffect(() => {
    if (legalOpen && !boot?.legal_text && !legalFallback) {
      callApi("get_legal_policy").then((r) => {
        if (r?.ok && r.text) setLegalFallback(r.text);
      });
    }
  }, [legalOpen, boot?.legal_text, legalFallback]);

  const [toasts, setToasts] = useState([]);
  const [updateInfo, setUpdateInfo] = useState(null);
  const [updateProgress, setUpdateProgress] = useState(null);
  const [updateError, setUpdateError] = useState("");
  const [updateBusy, setUpdateBusy] = useState(false);

  const pushToast = useCallback((message, type = "info") => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
    setToasts((prev) => [...prev.slice(-3), { id, message, type }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 3600);
  }, []);

  const effectiveTheme = previewTheme?.osKey || activeTheme || "windows";

  // Aplicar tema efectivo (o vista previa temporal de 15 s) al documento raíz
  useEffect(() => {
    document.documentElement.setAttribute("data-os", effectiveTheme);
  }, [effectiveTheme]);

  // Cuenta regresiva automática de vista previa temporal de estilo SO (nunca persiste sin compra)
  useEffect(() => {
    if (!previewTheme) return;
    const t = setInterval(() => {
      setPreviewTheme((prev) => {
        if (!prev) return null;
        if (prev.secondsLeft <= 1) return null;
        return { ...prev, secondsLeft: prev.secondsLeft - 1 };
      });
    }, 1000);
    return () => clearInterval(t);
  }, [Boolean(previewTheme)]);

  // Arranque inicial + verificación de sesión 15 min
  useEffect(() => {
    let alive = true;
    (async () => {
      const b = await callApi("get_app_boot");
      if (!alive) return;
      if (b && b.native_os) {
        setBoot(b);
        setActiveTheme(b.active_theme || b.native_os);
        if (b.language) setLocale(b.language);
        if (b.color_mode === "light" || b.color_mode === "dark") {
          setColorMode(b.color_mode);
        }
      }
      if (b?.has_saved_session) {
        const s = await callApi("validate_saved_session");
        if (!alive) return;
        if (s?.ok && s.user) {
          setUser(s.user);
          if (s.active_theme) setActiveTheme(s.active_theme);
          const fast = await callApi("scan_hardware_fast");
          if (alive && fast?.ok) setHwState(fast);
        }
      }
      if (alive) setCheckingSession(false);
    })();
    return () => {
      alive = false;
    };
  }, []);

  // Verificación automática de nueva versión en GitHub Releases al ingresar (fail-open offline)
  useEffect(() => {
    let alive = true;
    callApi("check_app_update").then((res) => {
      if (!alive || !res) return;
      if (res.ok && res.update_available && res.mandatory) {
        setUpdateInfo(res);
      }
    }).catch(() => {});
    return () => {
      alive = false;
    };
  }, []);

  // Progreso y resultado del auto-actualizador
  useEffect(() => {
    const uProg = subscribeEvent("update_progress", (p) => {
      if (p) setUpdateProgress(p);
    });
    const uDone = subscribeEvent("update_done", (res) => {
      setUpdateBusy(false);
      if (res && !res.ok) {
        setUpdateError(res.error || "No se pudo aplicar la actualización. Reintenta.");
      }
    });
    return () => {
      uProg();
      uDone();
    };
  }, []);

  async function handleStartMandatoryUpdate() {
    setUpdateError("");
    setUpdateBusy(true);
    setUpdateProgress({ stage: "downloading", pct: 2, downloaded_mb: 0, total_mb: 0 });
    const res = await callApi("start_app_update");
    if (!res?.ok) {
      setUpdateBusy(false);
      setUpdateError(res?.error || "No se pudo iniciar la descarga.");
    }
  }

  const mandatoryUpdateOverlay = updateInfo?.update_available && updateInfo?.mandatory ? (
    <div className="fixed inset-0 z-[999] bg-black/80 backdrop-blur-md flex items-center justify-center p-5 select-none">
      <div className="w-full max-w-[460px] rounded-2xl bg-[var(--surface)] border border-[var(--accent)]/45 shadow-2xl p-6 space-y-4">
        <div className="flex items-start gap-3.5">
          <div className="w-11 h-11 rounded-xl bg-[var(--accent-soft)] border border-[var(--accent)]/35 flex items-center justify-center shrink-0">
            <Download className="w-5 h-5 text-[var(--accent)]" />
          </div>
          <div className="min-w-0">
            <div className="flex items-center gap-2 flex-wrap">
              <h2 className="text-[16px] font-bold text-[var(--text)]">{t("update.mandatoryTitle")}</h2>
              <Badge tone="info">v{updateInfo.latest_version}</Badge>
            </div>
            <p className="text-[12px] text-[var(--text-dim)] mt-1">
              {t("update.mandatorySubtitle", { current: updateInfo.current_version, latest: updateInfo.latest_version })}
            </p>
          </div>
        </div>

        <div className="rounded-xl bg-[var(--card)] border border-[var(--border)] p-3.5 text-[12px] text-[var(--text-sec)] leading-relaxed space-y-1.5">
          <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-[var(--ok)]">
            <ShieldCheck className="w-3.5 h-3.5" /> {t("update.verifiedSha")}
          </div>
          <p>{updateInfo.notes || t("update.defaultNotes")}</p>
        </div>

        {updateProgress && (
          <div className="space-y-1.5">
            <div className="flex items-center justify-between text-[12px]">
              <span className="text-[var(--text-sec)]">
                {updateProgress.stage === "verifying"
                  ? t("update.stageVerifying")
                  : updateProgress.stage === "installing"
                  ? t("update.stageInstalling")
                  : updateProgress.stage === "restarting"
                  ? t("update.stageRestarting")
                  : t("update.stageDownloading")}
              </span>
              <span className="font-mono-tabular font-bold text-[var(--accent)]">
                {updateProgress.pct || 0}%
                {updateProgress.total_mb > 0 ? ` (${updateProgress.downloaded_mb}/${updateProgress.total_mb} MB)` : ""}
              </span>
            </div>
            <MeterBar value={updateProgress.pct || 0} tone="info" />
          </div>
        )}

        {updateError && (
          <div className="rounded-lg bg-[var(--err-soft)] border border-[var(--err)]/40 px-3 py-2 text-[12px] text-[#fca5a5]">
            {updateError}
          </div>
        )}

        <Button
          variant="primary"
          size="lg"
          className="w-full"
          disabled={updateBusy}
          onClick={handleStartMandatoryUpdate}
        >
          <Download className="w-4 h-4" />
          {updateBusy ? t("update.updatingBtn") : updateError ? t("update.retryBtn") : t("update.acceptBtn")}
        </Button>
      </div>
    </div>
  ) : null;

  // Suscripción a eventos Python (telemetría profunda lista + entitlements tienda)
  useEffect(() => {
    const u1 = subscribeEvent("hw_updated", (payload) => {
      if (payload?.ok) setHwState(payload);
    });
    const u2 = subscribeEvent("entitlements_updated", (payload) => {
      if (payload?.owned_items) {
        setUser((prev) => (prev ? { ...prev, owned_items: payload.owned_items, plan_tier: payload.plan_tier } : prev));
      }
      if (payload?.active_theme) setActiveTheme(payload.active_theme);
    });
    return () => {
      u1();
      u2();
    };
  }, []);

  // Osciloscopio y núcleos CPU en tiempo real cada 650 ms (lector continuo dedicado en Python)
  useEffect(() => {
    if (!user) return;
    let alive = true;
    const tick = async () => {
      const m = await callApi("get_live_metrics");
      if (!alive || !m?.ok) return;
      setLive(m);
      setCpuSeries((prev) => [...prev.slice(-47), m.cpu]);
      setRamSeries((prev) => [...prev.slice(-47), m.ram]);
    };
    tick();
    const id = setInterval(tick, 650);
    return () => {
      alive = false;
      clearInterval(id);
    };
  }, [user]);

  // Atajos globales: Ctrl+K / ⌘K, Ctrl+1..7, F11
  useEffect(() => {
    if (!user) return;
    const onKey = (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setPaletteOpen((v) => !v);
      } else if ((e.ctrlKey || e.metaKey) && e.key >= "1" && e.key <= "7") {
        e.preventDefault();
        const tab = TELEMETRY_NAV[Number(e.key) - 1];
        if (tab) setView(tab.id);
      } else if (e.key === "F11") {
        e.preventDefault();
        callApi("window_toggle_fullscreen");
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [user]);

  async function handleAuthenticated(u, theme) {
    setUser(u);
    if (theme) setActiveTheme(theme);
    setView("General");
    // Garantiza que boot (ramas_arbol, sintomas, catalogo_dictamenes, themes_meta) esté cargado
    if (!boot?.ramas_arbol?.length) {
      callApi("get_app_boot").then((b) => {
        if (b && b.native_os) setBoot(b);
      });
    }
    // Fase 1 ultrarrápida (<300 ms) para abrir el Workbench al instante
    const fast = await callApi("scan_hardware_fast");
    if (fast?.ok) setHwState(fast);
  }

  async function handleLogout() {
    const res = await callApi("auth_logout");
    setUser(null);
    setHwState(null);
    setActiveTheme(res?.active_theme || boot?.native_os || "windows");
    pushToast(t("auth.logoutMsg"), "info");
  }

  async function handleSaveScan() {
    const r = await callApi("save_manual_scan_ticket");
    if (r?.ok) pushToast(`Ticket guardado en tu historial privado: ${r.ticket_id}`, "ok");
    else pushToast(r?.error || "No se pudo guardar el ticket.", "warn");
  }

  async function handleRescan() {
    setHwState((prev) => (prev ? { ...prev, scanning: true, deep_ready: false } : prev));
    pushToast("Re-escaneando sensores de hardware en segundo plano…", "info");
    await callApi("start_hardware_deep_scan");
  }

  async function handleExpressDiag() {
    const r = await callApi("run_express_autodiag");
    if (r?.ok) setExpressRes(r.result);
  }

  const commands = useMemo(
    () => [
      ...TELEMETRY_NAV.map((item) => ({
        id: `nav-${item.id}`,
        title: `${t("common.open")} ${t(item.key)}`,
        group: t("nav.telemetry"),
        shortcut: `Ctrl+${item.keycap}`,
        icon: item.icon,
        action: () => setView(item.id),
      })),
      ...DIAG_NAV.map((d) => ({
        id: `nav-${d.id}`,
        title: `${t("common.open")} ${t(d.key)}`,
        group: t("nav.diagExpert"),
        icon: d.icon,
        action: () => setView(d.id),
      })),
      ...VIZ_NAV.map((v) => ({
        id: `nav-${v.id}`,
        title: `${t("common.open")} ${t(v.key)}`,
        group: t("nav.vizAccount"),
        icon: v.icon,
        action: () => setView(v.id),
      })),
      {
        id: "cmd-os-store",
        title: `${t("palette.groupStore")} (${boot?.os_price_label || "S/ 10.00"})`,
        group: t("palette.groupStore"),
        shortcut: boot?.os_price_label || "S/ 10.00",
        icon: Palette,
        keywords: "tema windows macos linux estilo tienda theme",
        action: () => {
          setAccountTab("Estilo de SO");
          setView("cuenta");
        },
      },
      {
        id: "cmd-language",
        title: `${t("settings.generalTitle")} (${t("lang.label")} / ${t("settings.lightMode")})`,
        group: t("palette.groupAction"),
        icon: Palette,
        keywords: "idioma language i18n locale configuracion settings claro oscuro light dark theme",
        action: () => {
          setAccountTab("Configuración General");
          setView("cuenta");
        },
      },
      {
        id: "cmd-express",
        title: t("palette.cmdExpress"),
        group: t("palette.groupAction"),
        icon: Zap,
        action: handleExpressDiag,
      },
      {
        id: "cmd-save",
        title: t("palette.cmdSave"),
        group: t("palette.groupAction"),
        icon: Save,
        action: handleSaveScan,
      },
      {
        id: "cmd-rescan",
        title: t("palette.cmdRescan"),
        group: t("palette.groupAction"),
        icon: RefreshCw,
        action: handleRescan,
      },
    ],
    [boot?.os_price_label, t]
  );

  // Pantalla de autenticación
  if (!user) {
    return (
      <>
        <AuthPortal
          boot={boot}
          checkingSession={checkingSession}
          onAuthenticated={handleAuthenticated}
          onOpenLegal={() => setLegalOpen(true)}
          pushToast={pushToast}
        />
        <Modal
          open={legalOpen}
          title="Política de Privacidad y Términos"
          badge={<Badge tone="info">{boot?.legal_version || "v2.0"}</Badge>}
          onClose={() => setLegalOpen(false)}
        >
          <pre className="font-mono-tabular text-[12px] text-[var(--text-sec)] whitespace-pre-wrap leading-relaxed">
            {boot?.legal_text || "Cargando marco legal…"}
          </pre>
        </Modal>
        <ToastStack toasts={toasts} onDismiss={(id) => setToasts((p) => p.filter((x) => x.id !== id))} />
        {mandatoryUpdateOverlay}
      </>
    );
  }

  const score = Number(hwState?.score ?? 0);
  const scoreTone = score >= 80 ? "ok" : score >= 55 ? "warn" : "err";
  const scoreLabel =
    score >= 80
      ? t("header.healthBadgeOk", { score })
      : score >= 55
      ? t("header.healthBadgeWarn", { score })
      : t("header.healthBadgeErr", { score });
  const isBusyActivity = !hwState || !hwState.deep_ready || hwState.scanning;
  const themeSpec = boot?.themes_meta?.[effectiveTheme] || {
    subtitle: "Fluent Hardware Workbench",
    shortcut_label: "Ctrl+K",
  };
  const BrandOsIcon = effectiveTheme === "macos" ? Laptop : effectiveTheme === "linux" ? Terminal : Monitor;

  return (
    <div className="h-full w-full flex bg-[var(--bg)] text-[var(--text)] overflow-hidden">
      <WindowResizeHandles />
      {/* ── 1. RAIL LATERAL PERSISTENTE ─────────────────────────────────────── */}
      <aside className="w-[268px] shrink-0 bg-[var(--rail)] border-r border-[var(--border)] flex flex-col">
        {/* Cabecera marca + semáforo exclusivo macOS (con Aero Snap nativo) */}
        <div
          onMouseDown={onTitlebarMouseDown}
          onDoubleClick={onTitlebarDoubleClick}
          className="px-4 pt-3.5 pb-3.5 border-b border-[var(--border)] select-none"
        >
          {effectiveTheme === "macos" && (
            <div className="flex items-center gap-2 mb-2.5 no-drag">
              <button onClick={() => callApi("window_close")} className="w-3 h-3 rounded-full bg-[#ff5f56] hover:brightness-110 cursor-pointer" title="Cerrar" />
              <button onClick={() => callApi("window_minimize")} className="w-3 h-3 rounded-full bg-[#ffbd2e] hover:brightness-110 cursor-pointer" title="Minimizar" />
              <button onClick={() => callApi("window_toggle_maximize")} className="w-3 h-3 rounded-full bg-[#27c93f] hover:brightness-110 cursor-pointer" title="Maximizar" />
              <span className="text-[11.5px] text-[var(--text-dim)] ml-1">Instruments</span>
            </div>
          )}
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-lg bg-[var(--accent-soft)] border border-[var(--accent)]/25 flex items-center justify-center shrink-0">
              <BrandOsIcon className="w-[18px] h-[18px] text-[var(--accent)]" />
            </div>
            <div className="min-w-0">
              <div className="text-[14.5px] font-bold tracking-tight truncate">IndiServ Analytica</div>
              <div className="text-[11.5px] text-[var(--text-dim)] truncate">{themeSpec.subtitle}</div>
            </div>
          </div>
        </div>

        {/* Navegación principal (100 % clicable, estado activo con indicador de SO) */}
        <nav className="flex-1 overflow-y-auto px-2.5 py-3 space-y-3.5">
          {[
            { heading: t("nav.telemetry"), items: TELEMETRY_NAV },
            { heading: t("nav.diagExpert"), items: DIAG_NAV },
            { heading: t("nav.vizAccount"), items: VIZ_NAV },
          ].map((group) => (
            <div key={group.heading}>
              <div className="px-3 pb-1.5 text-[12px] font-semibold tracking-wide text-[var(--text-dim)]">
                {group.heading}
              </div>
              <div className="space-y-0.5">
                {group.items.map((item) => {
                  const Icon = item.icon;
                  const active = view === item.id;
                  return (
                    <button
                      key={item.id}
                      onClick={() => {
                        if (item.id === "cuenta") setAccountTab("Estilo de SO");
                        setView(item.id);
                      }}
                      className={`btn-tactile relative w-full flex items-center justify-between gap-2 px-3 py-[7.5px] rounded-[var(--radius-btn)] text-[14px] leading-snug cursor-pointer border ${
                        active
                          ? "bg-[var(--card-alt)] border-[var(--border-strong)] text-[var(--text)] font-semibold"
                          : "bg-transparent border-transparent text-[var(--text-sec)] hover:bg-white/[0.045] hover:text-[var(--text)]"
                      }`}
                    >
                      {active && effectiveTheme !== "macos" && (
                        <span className="absolute left-1 top-1.5 bottom-1.5 w-[3.5px] rounded-full bg-[var(--accent)]" />
                      )}
                      <span className="flex items-center gap-3 min-w-0 pl-1">
                        <Icon
                          className="w-[18px] h-[18px] shrink-0"
                          style={{ color: active ? "var(--accent)" : item.tint || "var(--text-sec)" }}
                        />
                        <span className="truncate">{t(item.key)}</span>
                      </span>
                      {effectiveTheme === "linux" && item.keycap && (
                        <span className="font-mono-tabular text-[11.5px] text-[var(--text-dim)]">[{item.keycap}]</span>
                      )}
                    </button>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>

        {/* Footer del Rail: Salud + utilidades */}
        <div className="p-3.5 bg-[var(--surface)] border-t border-[var(--border)] space-y-3">
          <div>
            <div className="flex items-center justify-between text-[12.5px] mb-1.5">
              <span className="text-[var(--text-dim)]">{t("header.healthScore")}</span>
              <span className="font-mono-tabular font-bold" style={{ color: score >= 80 ? "var(--ok)" : score >= 55 ? "var(--warn)" : "var(--err)" }}>
                {score}/100
              </span>
            </div>
            <div className="h-2 rounded-full bg-[var(--card)] overflow-hidden">
              <div
                className="h-full rounded-full transition-[width] duration-500 ease-out"
                style={{
                  width: `${Math.max(0, Math.min(100, score))}%`,
                  backgroundColor: score >= 80 ? "var(--ok)" : score >= 55 ? "var(--warn)" : "var(--err)",
                }}
              />
            </div>
          </div>

          <div className="grid grid-cols-3 gap-1.5">
            <Button size="sm" variant="surface" className="px-2 text-[12px]" onClick={() => setIdeasOpen(true)}>
              <MessageSquare className="w-3.5 h-3.5" /> {t("common.ideas")}
            </Button>
            <Button size="sm" variant="surface" className="px-2 text-[12px]" onClick={() => setLegalOpen(true)}>
              <Shield className="w-3.5 h-3.5" /> {t("common.legal")}
            </Button>
            <Button size="sm" variant="danger" className="px-2 text-[12px]" onClick={handleLogout}>
              <LogOut className="w-3.5 h-3.5" /> {t("nav.exit")}
            </Button>
          </div>
        </div>
      </aside>

      {/* ── 2. COLUMNA PRINCIPAL (TOPBAR INTEGRADA + ESCENARIO GPU) ─────────── */}
      <div className="flex-1 flex flex-col min-w-0 overflow-hidden">
        {/* Topbar unificada frameless con Aero Snap nativo + doble clic para maximizar */}
        <header
          onMouseDown={onTitlebarMouseDown}
          onDoubleClick={onTitlebarDoubleClick}
          className="h-[52px] shrink-0 px-4 bg-[var(--header)] flex items-center justify-between gap-3 select-none"
        >
          <div className="flex items-center gap-2.5 min-w-0">
            <h1 className="text-[15px] font-bold tracking-tight truncate">{VIEW_TITLE_KEYS[view] ? t(VIEW_TITLE_KEYS[view]) : view}</h1>
            <Badge tone="info">ID {user.dni || "LOCAL"}</Badge>
            <Badge tone={scoreTone}>{scoreLabel}</Badge>
          </div>

          {/* Buscador Ctrl+K central */}
          <button
            onClick={() => setPaletteOpen(true)}
            className="btn-tactile no-drag flex-1 max-w-[410px] h-8 px-3 rounded-[var(--radius-btn)] bg-[var(--surface)] hover:bg-[var(--card-alt)] border border-[var(--border-strong)] flex items-center justify-between gap-2 text-[12px] text-[var(--text-sec)] cursor-pointer"
          >
            <span className="flex items-center gap-2 truncate">
              <Search className="w-3.5 h-3.5 text-[var(--text-dim)] shrink-0" />
              <span className="truncate">{t("header.searchPlaceholder")}</span>
            </span>
            <kbd className="font-mono-tabular text-[10.5px] px-1.5 py-0.5 rounded bg-[var(--card)] border border-[var(--border)] text-[var(--text-dim)] shrink-0">
              {themeSpec.shortcut_label || "Ctrl+K"}
            </kbd>
          </button>

          {/* Acciones derechas + controles nativos de ventana */}
          <div className="flex items-center gap-1.5 no-drag shrink-0">
            <Button size="sm" variant="primary" onClick={handleSaveScan}>
              <Save className="w-3.5 h-3.5" /> {t("common.save")}
            </Button>
            <Button size="sm" variant="surface" onClick={handleRescan} title={t("header.rescan")}>
              <RefreshCw className={`w-3.5 h-3.5 ${isBusyActivity ? "animate-spin" : ""}`} />
            </Button>
            <Button size="sm" variant="surface" onClick={() => callApi("window_toggle_fullscreen")} title={t("header.fullscreen")}>
              <Maximize2 className="w-3.5 h-3.5" />
            </Button>

            {/* Avatar cuenta */}
            <button
              onClick={() => { setAccountTab("Perfil y Foto"); setView("cuenta"); }}
              title="Mi Cuenta y Tienda"
              className="btn-tactile ml-1 w-8 h-8 rounded-full overflow-hidden bg-[var(--card-alt)] border border-[var(--border-strong)] flex items-center justify-center text-[11.5px] font-bold text-[var(--accent)] cursor-pointer"
            >
              {user.avatar_data ? (
                <img src={user.avatar_data} alt="" className="w-full h-full object-cover" />
              ) : (
                (user.nickname || user.dni || "OP").slice(0, 2).toUpperCase()
              )}
            </button>

            {effectiveTheme !== "macos" && (
              <div className="flex items-center gap-0.5 pl-2 ml-1 border-l border-[var(--border)]">
                <button onClick={() => callApi("window_minimize")} className="w-7 h-7 rounded hover:bg-white/10 flex items-center justify-center text-[var(--text-sec)] hover:text-white cursor-pointer" title="Minimizar">
                  <Minus className="w-3.5 h-3.5" />
                </button>
                <button onClick={() => callApi("window_toggle_maximize")} className="w-7 h-7 rounded hover:bg-white/10 flex items-center justify-center text-[var(--text-sec)] hover:text-white cursor-pointer" title="Maximizar">
                  <Square className="w-3 h-3" />
                </button>
                <button onClick={() => callApi("window_close")} className="w-7 h-7 rounded hover:bg-red-500/80 flex items-center justify-center text-[var(--text-sec)] hover:text-white cursor-pointer" title="Cerrar">
                  <X className="w-3.5 h-3.5" />
                </button>
              </div>
            )}
          </div>
        </header>

        {/* Línea GPU de actividad 2px */}
        <div className="h-[2px] w-full bg-[var(--border)] overflow-hidden shrink-0">
          {isBusyActivity && <div className="topbar-activity-runner" />}
        </div>

        {/* Banner de Vista Previa Temporal de Estilo SO (15 s, nunca persiste sin compra) */}
        {previewTheme && (
          <div className="px-4 py-1.5 bg-[var(--warn-soft)] border-b border-[var(--warn)]/40 flex items-center justify-between gap-3 text-[12px] shrink-0">
            <div className="flex items-center gap-2 min-w-0">
              <Badge tone="warn">{t("header.previewBadge", { seconds: previewTheme.secondsLeft })}</Badge>
              <span className="text-[var(--text)] truncate">
                {t("header.previewText", { name: boot?.themes_meta?.[previewTheme.osKey]?.display_name || previewTheme.osKey })}
              </span>
            </div>
            <div className="flex items-center gap-2 shrink-0">
              <Button
                size="xs"
                variant="warn"
                onClick={async () => {
                  const iid = `os_theme_${previewTheme.osKey}`;
                  const r = await callApi("account_buy_item", iid);
                  pushToast(
                    r?.ok ? "Checkout Mercado Pago abierto (S/ 10.00)." : r?.error || "No se pudo abrir el pago.",
                    r?.ok ? "ok" : "err"
                  );
                }}
              >
                {t("header.buy", { price: boot?.os_price_label || "S/ 10.00" })}
              </Button>
              <Button size="xs" variant="surface" onClick={() => setPreviewTheme(null)}>
                {t("header.exitPreview")}
              </Button>
            </div>
          </div>
        )}

        {/* Barra segmentada superior exclusiva macOS */}
        {effectiveTheme === "macos" && (
          <div className="px-4 py-1.5 bg-[var(--surface)] border-b border-[var(--border)] flex justify-center shrink-0">
            <div className="inline-flex gap-1 p-0.5 rounded-lg bg-[var(--card)] border border-[var(--border)]">
              {TELEMETRY_NAV.map((item) => (
                <button
                  key={item.id}
                  onClick={() => setView(item.id)}
                  className={`px-3 py-1 rounded-md text-[11.5px] font-medium cursor-pointer transition-colors ${
                    view === item.id
                      ? "bg-[var(--accent-soft)] text-[var(--accent)] font-semibold"
                      : "text-[var(--text-sec)] hover:text-[var(--text)]"
                  }`}
                >
                  {t(item.shortKey)}
                </button>
              ))}
            </div>
          </div>
        )}

        {/* Escenario principal con transición fluida Motion (GPU compositor, 140 ms) */}
        <main className="flex-1 overflow-y-auto p-4">
          {!hwState ? (
            <div className="h-full flex flex-col items-center justify-center gap-4">
              <OrbitalLoader size={74} />
              <div className="text-[14px] font-semibold">{t("header.initSensors")}</div>
            </div>
          ) : (
            <AnimatePresence mode="wait">
              <motion.div
                key={view}
                initial={{ opacity: 0, y: 6 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -4 }}
                transition={{ duration: 0.14, ease: [0.23, 1, 0.32, 1] }}
              >
                {view === "General" && (
                  <GeneralView
                    hwState={hwState}
                    live={live}
                    cpuSeries={cpuSeries}
                    ramSeries={ramSeries}
                    onNavigate={setView}
                    onRunExpress={handleExpressDiag}
                    onStartTreeBranch={(r) => { setTreeVerdictCode(null); setTreeBranch(r); setView("arbol"); }}
                    onOpenVerdict={(code) => { setTreeBranch(null); setTreeVerdictCode({ code, ts: Date.now() }); setView("arbol"); }}
                  />
                )}
                {view === "CPU / RAM" && <CpuRamView hwState={hwState} live={live} />}
                {view === "Gráficos" && <GpuView hwState={hwState} />}
                {view === "Discos" && <DisksView hwState={hwState} />}
                {view === "Red" && (
                  <NetworkView
                    hwState={hwState}
                    onStartTreeBranch={(r) => { setTreeVerdictCode(null); setTreeBranch(r); setView("arbol"); }}
                    onOpenMap2D={(cat) => { setMapCategory(cat || "Adaptador de Red"); setView("mapa2d"); }}
                    onNavigate={setView}
                  />
                )}
                {view === "Inicio & Respaldo" && <StartupRestoreView hwState={hwState} pushToast={pushToast} />}
                {view === "IA & Mantenimiento" && (
                  <BiosMaintenanceView hwState={hwState} onRunExpress={handleExpressDiag} pushToast={pushToast} />
                )}
                {view === "arbol" && (
                  <TreeDiagView
                    boot={boot}
                    initialBranch={treeBranch}
                    initialVerdict={treeVerdictCode}
                    onOpenTwin3D={(tid) => { setTwinTicketId(tid || ""); setView("twin3d"); }}
                    onOpenMap2D={(cat) => { setMapCategory(cat || ""); setView("mapa2d"); }}
                    onNavigate={setView}
                    pushToast={pushToast}
                  />
                )}
                {view === "multisintoma" && (
                  <MultisymptomView
                    boot={boot}
                    initialSymptoms={preselectedSymptoms}
                    onStartTreeBranch={(r) => { setTreeVerdictCode(null); setTreeBranch(r); setView("arbol"); }}
                    onOpenVerdict={(code) => { setTreeBranch(null); setTreeVerdictCode({ code, ts: Date.now() }); setView("arbol"); }}
                    onOpenMap2D={(cat) => { setMapCategory(cat || ""); setView("mapa2d"); }}
                    pushToast={pushToast}
                  />
                )}
                {view === "buscador" && (
                  <AiSearchView
                    boot={boot}
                    onOpenMap2D={(cat) => { setMapCategory(cat || ""); setView("mapa2d"); }}
                    onOpenTwin3D={(tid) => { setTwinTicketId(tid || ""); setView("twin3d"); }}
                    onStartTreeBranch={(r) => { setTreeVerdictCode(null); setTreeBranch(r); setView("arbol"); }}
                    onNavigate={setView}
                    pushToast={pushToast}
                  />
                )}
                {view === "stress" && (
                  <MicroStressView
                    hwState={hwState}
                    onOpenVerdict={(code) => { setTreeBranch(null); setTreeVerdictCode({ code, ts: Date.now() }); setView("arbol"); }}
                    pushToast={pushToast}
                  />
                )}
                {view === "mapa2d" && (
                  <HardwareMap2DView
                    hwState={hwState}
                    highlightCategory={mapCategory}
                    onOpenTwin3D={(tid) => { setTwinTicketId(tid || ""); setView("twin3d"); }}
                  />
                )}
                {view === "twin3d" && (
                  <DigitalTwin3DView
                    ticketId={twinTicketId}
                    hwState={hwState}
                    pushToast={pushToast}
                  />
                )}
                {view === "tickets" && (
                  <TicketsView
                    onOpenTwin3D={(tid) => { setTwinTicketId(tid || ""); setView("twin3d"); }}
                    pushToast={pushToast}
                  />
                )}
                {view === "cuenta" && (
                  <AccountStoreView
                    boot={boot}
                    user={user}
                    activeTheme={activeTheme}
                    previewTheme={previewTheme}
                    onPreviewOsTheme={(osKey) => setPreviewTheme(osKey ? { osKey, secondsLeft: 15 } : null)}
                    initialTab={accountTab}
                    onUserChange={(patch) => setUser((prev) => ({ ...(prev || {}), ...patch }))}
                    onThemeChange={(t) => { setPreviewTheme(null); setActiveTheme(t); }}
                    onLoggedOut={handleLogout}
                    onOpenLegal={() => setLegalOpen(true)}
                    pushToast={pushToast}
                  />
                )}
              </motion.div>
            </AnimatePresence>
          )}
        </main>
      </div>

      {/* Paleta Ctrl+K + Modales + Toasts */}
      <CommandPalette open={paletteOpen} onClose={() => setPaletteOpen(false)} commands={commands} />

      <Modal
        open={legalOpen}
        title={t("auth.legalTitle")}
        badge={<Badge tone="info">{boot?.legal_version || "v2.0"}</Badge>}
        onClose={() => setLegalOpen(false)}
      >
        <pre className="font-mono-tabular text-[12px] text-[var(--text-sec)] whitespace-pre-wrap leading-relaxed">
          {boot?.legal_text || legalFallback || t("common.loading")}
        </pre>
      </Modal>

      <Modal open={ideasOpen} title={t("ideas.title")} onClose={() => setIdeasOpen(false)} maxWidth="max-w-lg">
        <div className="space-y-3">
          <p className="text-[12.5px] text-[var(--text-sec)]">
            {t("ideas.subtitle")}
          </p>
          <textarea
            rows={4}
            value={ideaText}
            onChange={(e) => setIdeaText(e.target.value)}
            placeholder={t("ideas.placeholder")}
            className="w-full p-3 rounded-lg bg-[var(--surface)] border border-[var(--border-strong)] text-[13px] text-[var(--text)] focus:outline-none focus:border-[var(--accent)]"
          />
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setIdeasOpen(false)}>{t("common.cancel")}</Button>
            <Button
              variant="primary"
              onClick={async () => {
                const r = await callApi("submit_suggestion", ideaText);
                if (r?.ok) {
                  setIdeaText("");
                  setIdeasOpen(false);
                  pushToast("Sugerencia enviada correctamente. ¡Gracias!", "ok");
                } else {
                  pushToast(r?.error || "No se pudo enviar.", "err");
                }
              }}
            >
              {t("common.send")}
            </Button>
          </div>
        </div>
      </Modal>

      <Modal
        open={Boolean(expressRes)}
        title={t("express.modalTitle")}
        badge={
          <Badge tone={expressRes?.nivel_global === "err" ? "err" : expressRes?.nivel_global === "warn" ? "warn" : "ok"}>
            {expressRes?.nivel_global === "err" ? "CRÍTICO" : expressRes?.nivel_global === "warn" ? "PREVENTIVO" : "ÓPTIMO"}
          </Badge>
        }
        onClose={() => setExpressRes(null)}
        maxWidth="max-w-3xl"
      >
        {expressRes && (
          <div className="space-y-3.5">
            <div className="p-3.5 rounded-xl bg-[var(--surface)] border border-[var(--border-strong)] space-y-1">
              <div
                className="font-bold text-[14px]"
                style={{
                  color:
                    expressRes.nivel_global === "err"
                      ? "var(--err)"
                      : expressRes.nivel_global === "warn"
                      ? "var(--warn)"
                      : "var(--ok)",
                }}
              >
                {expressRes.veredicto || expressRes.resumen || "Evaluación automática completada"}
              </div>
              <div className="text-[12px] text-[var(--text-sec)]">
                {(expressRes.sintomas_nombres || []).length > 0
                  ? `Síntomas auto-detectados (${expressRes.sintomas_nombres.length}): ${expressRes.sintomas_nombres.slice(0, 4).join(" · ")}`
                  : "Ningún síntoma de falla hardware/SO activado en los sensores."}
              </div>
            </div>

            {/* 1. Top-3 Causas Probables */}
            <div className="p-3.5 rounded-xl bg-[var(--surface)] border border-[var(--border)] space-y-2.5">
              <div className="text-[11px] font-bold uppercase tracking-wider text-[var(--accent)]">
                1. Top-3 Causas Probables (Correlación Ponderada)
              </div>
              {(expressRes.ranking_causas || []).length === 0 ? (
                <div className="text-[12px] text-[var(--ok)]">
                  No hay causas de falla activas. El equipo opera en parámetros nominales.
                </div>
              ) : (
                (expressRes.ranking_causas || []).map((r, idx) => (
                  <div key={idx} className="p-2.5 rounded-lg bg-[var(--card)] border border-[var(--border)] space-y-1">
                    <MeterBar
                      label={`#${idx + 1} ${r.causa}`}
                      pct={Number(r.probabilidad || 0)}
                      rightText={`${Number(r.probabilidad || 0).toFixed(1)}%`}
                      warn={50}
                      err={75}
                    />
                    <div className="text-[11.5px] text-[var(--text-sec)]">{r.descripcion}</div>
                  </div>
                ))
              )}
            </div>

            {/* 2. Evidencia Objetiva Trazable */}
            <div className="p-3.5 rounded-xl bg-[var(--surface)] border border-[var(--border)] space-y-2">
              <div className="text-[11px] font-bold uppercase tracking-wider text-[var(--warn)]">
                2. Evidencia Objetiva que Disparó Cada Regla
              </div>
              {(expressRes.evidencias_trazables || []).length === 0 ? (
                <div className="text-[12px] text-[var(--text-sec)]">
                  ✔ Sin alertas en S.M.A.R.T., visor de eventos, drivers PnP, RAM ni arranque.
                </div>
              ) : (
                (expressRes.evidencias_trazables || []).slice(0, 8).map((tr, i) => (
                  <div key={i} className="flex items-center gap-2 p-2 rounded-lg bg-[var(--card)] border border-[var(--border)] text-[12px]">
                    <Badge tone={tr.nivel === "err" ? "err" : tr.nivel === "warn" ? "warn" : "info"}>
                      {String(tr.nivel || "info").toUpperCase()}
                    </Badge>
                    <span className="text-[var(--text)]">{tr.titulo}</span>
                  </div>
                ))
              )}
            </div>

            {/* 3. Acciones Preventivas Recomendadas */}
            {(expressRes.acciones_sugeridas || []).length > 0 && (
              <div className="p-3.5 rounded-xl bg-[var(--surface)] border border-[var(--border)] space-y-1.5">
                <div className="text-[11px] font-bold uppercase tracking-wider text-[var(--ok)]">
                  3. Acciones Preventivas Recomendadas
                </div>
                {(expressRes.acciones_sugeridas || []).map((a, i) => (
                  <div key={i} className="text-[12px] text-[var(--text-sec)]">
                    • <strong className="text-[var(--text)]">{a.titulo}:</strong> {a.detalle}
                  </div>
                ))}
              </div>
            )}

            {/* Pie de acciones directas */}
            <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-[var(--border)]">
              <div className="flex flex-wrap gap-2">
                <Button
                  size="sm"
                  variant="primary"
                  onClick={() => {
                    const sIdx = Array.isArray(expressRes.sintomas_detectados) ? expressRes.sintomas_detectados : [];
                    setPreselectedSymptoms({ list: sIdx, ts: Date.now() });
                    setExpressRes(null);
                    setView("multisintoma");
                  }}
                >
                  <ListChecks className="w-3.5 h-3.5" /> Abrir en Matriz Multisíntoma
                </Button>
                <Button
                  size="sm"
                  variant="warn"
                  onClick={async () => {
                    const out = await callApi("restore_create");
                    pushToast(
                      out?.ok ? "Consola UAC abierta para crear Punto de Restauración." : out?.error || "No se pudo crear el punto.",
                      out?.ok ? "ok" : "err"
                    );
                  }}
                >
                  <Shield className="w-3.5 h-3.5" /> Crear Punto Restauración
                </Button>
              </div>
              <Button size="sm" variant="surface" onClick={() => setExpressRes(null)}>
                Cerrar
              </Button>
            </div>
          </div>
        )}
      </Modal>

      <ToastStack toasts={toasts} onDismiss={(id) => setToasts((p) => p.filter((x) => x.id !== id))} />
      {mandatoryUpdateOverlay}
    </div>
  );
}
