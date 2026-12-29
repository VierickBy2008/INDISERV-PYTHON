import React, { useEffect, useMemo, useState } from "react";
import {
  Box,
  ExternalLink,
  RefreshCw,
  FileText,
  KeyRound,
  ShieldAlert,
  ShieldCheck,
  Lock,
  Check,
  Upload,
  Trash2,
  CreditCard,
  Gift,
  Laptop,
  Monitor,
  Smartphone,
  Terminal,
  Sparkles,
  Search,
  Scale,
  Copy,
  QrCode,
  Cpu,
  HardDrive,
  SlidersHorizontal,
  ArrowUpDown,
  Layers,
  AlertTriangle,
  X,
  Eye,
  Maximize2,
  Settings,
  Sun,
  Moon,
  Globe,
} from "lucide-react";
import { callApi } from "../lib/bridge";
import { useI18n } from "../i18n/context";
import LanguageSelector from "../i18n/LanguageSelector";
import { Badge, Button, Card, DataRow, Modal, SectionHeading, SkeletonPanel } from "../components/Primitives";
import {
  CosmeticThumbnail,
  DiscordProfileCard,
  OsMiniDesktopPreview,
} from "../components/CosmeticPreviews";

// ── 1. MAPA 2D ESQUEMÁTICO DE PLACA BASE (ALTA FIDELIDAD — PARIDAD hardware_map.py) ──

function resolveFaultComponent(category = "") {
  const c = String(category || "").toLowerCase();
  if (!c) return "";
  if (/cpu|procesador|térm|calor|pasta|ventilador/i.test(c)) return "CPU";
  if (/ram|memoria|dimm|xmp|expo/i.test(c)) return "RAM";
  if (/gpu|gráfic|video|pantalla|pcie/i.test(c)) return "GPU";
  if (/disco|ssd|nvme|m\.2|almacen|smart|sata/i.test(c)) return "M2";
  if (/red|wifi|internet|ethernet|pnp|usb|i\/o/i.test(c)) return "IO";
  if (/energ|fuente|psu|bater|encendid|eléctric/i.test(c)) return "PSU";
  return "";
}

export function HardwareMap2DView({ hwState, highlightCategory = "", onOpenTwin3D }) {
  const { t } = useI18n();
  const hw = hwState?.hw || {};
  const healthScore = hwState?.health_score ?? 100;
  const faultComp = resolveFaultComponent(highlightCategory);

  const [selected, setSelected] = useState(faultComp || "CPU");
  const [hovered, setHovered] = useState(null);

  useEffect(() => {
    if (faultComp) setSelected(faultComp);
  }, [faultComp]);

  const isLaptop = String(hw.tipo_equipo || "").toLowerCase() === "laptop";

  const cpuBrand = useMemo(() => {
    const n = String(hw.nombre_cpu || "CPU");
    const l = n.toLowerCase();
    if (l.includes("ryzen")) return "AMD Ryzen";
    if (l.includes("intel") || l.includes("core")) return "Intel Core";
    if (l.includes("celeron")) return "Intel Celeron";
    return n.slice(0, 14);
  }, [hw.nombre_cpu]);

  const gpuShort = useMemo(() => {
    const raw = String(hw.gpu_principal || "GPU Integrada / PCIe");
    let s = raw;
    for (const p of ["NVIDIA GeForce ", "AMD Radeon ", "Intel Arc ", "Intel(R) "]) {
      if (s.toLowerCase().startsWith(p.toLowerCase())) {
        s = s.slice(p.length);
        break;
      }
    }
    return s.length > 26 ? `${s.slice(0, 26)}…` : s;
  }, [hw.gpu_principal]);

  const gpuVramText = useMemo(() => {
    const gpus = Array.isArray(hw.gpus) ? hw.gpus : [];
    const vramMb = Number(gpus[0]?.vram_mb || 0);
    if (!vramMb) return "";
    return vramMb >= 1024 ? `${(vramMb / 1024).toFixed(vramMb % 1024 === 0 ? 0 : 1)} GB VRAM` : `${Math.round(vramMb)} MB VRAM`;
  }, [hw.gpus]);

  const m2Label = useMemo(() => {
    const discos = Array.isArray(hw.discos_fisicos) ? hw.discos_fisicos : [];
    for (const d of discos) {
      if (String(d?.tipo || "").toLowerCase().includes("nvme")) {
        const cap = Number(d?.capacidad_gb || 0);
        return cap ? `NVMe ${Math.round(cap)}GB` : "NVMe SSD";
      }
    }
    if (discos[0]?.capacidad_gb) return `SSD ${Math.round(Number(discos[0].capacidad_gb))}GB`;
    return "M.2 NVMe";
  }, [hw.discos_fisicos]);

  const occupiedRamCount = useMemo(() => {
    if (Array.isArray(hw.ram_modulos) && hw.ram_modulos.length > 0) {
      return Math.min(4, hw.ram_modulos.length);
    }
    const raw = String(hw.ram_ranuras_ocupadas || "");
    const m = raw.match(/\d+/);
    if (m) return Math.min(4, Math.max(1, Number(m[0])));
    return 2;
  }, [hw.ram_modulos, hw.ram_ranuras_ocupadas]);

  const components = useMemo(() => {
    const discos = Array.isArray(hw.discos_fisicos) ? hw.discos_fisicos : [];
    const gpus = Array.isArray(hw.gpus) ? hw.gpus : [];
    const g0 = gpus[0] || {};
    const smartWarn = String(hw.smart_estado || "").toLowerCase().includes("error") || String(hw.smart_estado || "").toLowerCase().includes("riesgo");
    const ramWarn = Number(hw.ram_uso_pct || 0) >= 88;
    const cpuWarn = Number(hw.uso_cpu_total || 0) >= 90;

    return {
      CPU: {
        id: "CPU",
        title: "CPU / Socket",
        short: "CPU",
        state: faultComp === "CPU" ? "alert" : cpuWarn ? "warn" : "ok",
        halo: { x: 205, y: 54, w: 120, h: 120 },
        rows: [
          ["Modelo", hw.nombre_cpu || "N/D"],
          ["Núcleos / Hilos", `${hw.nucleos_fisicos || "?"}C / ${hw.nucleos || "?"}T`],
          ["Reloj Base / Actual", `${hw.frecuencia_base_ghz || "?"} / ${hw.frecuencia_actual_ghz || "?"} GHz`],
          ["Uso Total", `${hw.uso_cpu_total ?? 0}%`],
          ["Socket / TDP", `${hw.cpu_socket || "N/D"} · ${hw.cpu_tdp_max_w || "N/D"}`],
        ],
        statusNote: faultComp === "CPU" ? "Bajo diagnóstico activo — revisar térmica/cooler" : "Operación nominal del procesador",
      },
      RAM: {
        id: "RAM",
        title: "Memoria RAM — DIMMs",
        short: "RAM",
        state: faultComp === "RAM" ? "alert" : ramWarn ? "warn" : "ok",
        halo: { x: 414, y: 46, w: 106, h: 136 },
        rows: [
          ["Capacidad Total", hw.ram_total_mb || `${hw.ram_total_gb || "?"} GB`],
          ["Disponible", hw.ram_disponible_mb || "N/D"],
          ["Tipo / Frecuencia", `${hw.ram_tipo || "DDR"} @ ${hw.ram_velocidad_mhz || hw.ram_velocidad || "?"} MHz`],
          ["Uso Actual", `${hw.ram_uso_pct ?? 0}%`],
          ["Ranuras Ocupadas", `${hw.ram_ranuras_ocupadas || `${occupiedRamCount} de 4`}`],
        ],
        statusNote: faultComp === "RAM" ? "Revisar perfil XMP/EXPO y contactos DIMM" : "Canales DIMM operando correctamente",
      },
      GPU: {
        id: "GPU",
        title: "Tarjeta Gráfica — GPU",
        short: "GPU",
        state: faultComp === "GPU" ? "alert" : "ok",
        halo: { x: 118, y: 240, w: 446, h: 98 },
        rows: [
          ["Modelo Principal", g0.nombre || hw.gpu_principal || "N/D"],
          ["Memoria VRAM", gpuVramText || "Integrada / Compartida"],
          ["Driver Gráfico", g0.driver_version || "N/D"],
          ["Adaptadores", `${gpus.length || 1} detectado(s)`],
        ],
        statusNote: faultComp === "GPU" ? "Revisar slot PCIe x16 y conectores 8-pin" : "Bus PCIe x16 y aceleración estables",
      },
      M2: {
        id: "M2",
        title: "M.2 NVMe / Almacenamiento",
        short: "M.2 / SSD",
        state: faultComp === "M2" ? "alert" : smartWarn ? "warn" : "ok",
        halo: { x: 174, y: 188, w: 184, h: 40 },
        rows: [
          ["Unidad Principal", discos[0] ? `${discos[0].tipo || "SSD"} · ${discos[0].modelo || "N/D"}` : m2Label],
          ["Capacidad", discos[0]?.capacidad_gb ? `${Math.round(Number(discos[0].capacidad_gb))} GB` : "N/D"],
          ["Estado S.M.A.R.T.", hw.smart_estado || "OK"],
          ["Particiones", (hw.particiones || []).map((p) => `${p.letra} (${p.uso_pct ?? p.porcentaje ?? 0}%)`).join(" · ") || "N/D"],
        ],
        statusNote: faultComp === "M2" ? "Revisar disipación térmica NVMe y sectores" : "Integridad S.M.A.R.T. saludable",
      },
      IO: {
        id: "IO",
        title: "Panel I/O — Red y Puertos",
        short: "I/O Red",
        state: faultComp === "IO" ? "alert" : "ok",
        halo: { x: 38, y: 40, w: 50, h: 148 },
        rows: [
          ["Adaptador Activo", hw.adaptador_activo || "Ninguno"],
          ["IPv4 Local", hw.ip_local || "N/A"],
          ["Latencia", hw.latencia_ms || "N/A"],
          ["Puertos", "USB 3.2 · USB 3.0 · LAN · Audio"],
        ],
        statusNote: faultComp === "IO" ? "Revisar adaptador de red y drivers PnP" : "Conectividad e I/O nominales",
      },
      PSU: {
        id: "PSU",
        title: isLaptop ? "Energía — Batería / VRM" : "PSU — Fuente de Poder",
        short: isLaptop ? "Energía" : "PSU",
        state: faultComp === "PSU" ? "alert" : "ok",
        halo: { x: 42, y: 358, w: 140, h: 102 },
        rows: [
          ["Subsistema", isLaptop ? "Gestión de Energía / Batería" : "Fuente ATX 24-pin + PCIe"],
          ["Tipo de Equipo", isLaptop ? "Laptop / Portátil" : "PC Escritorio"],
          ["Placa Base", `${hw.mb_fabricante || "?"} ${hw.mb_modelo || "?"}`],
          ["BIOS / UEFI", `v${hw.bios_version || "?"} (${hw.bios_fecha || "?"})`],
        ],
        statusNote: faultComp === "PSU" ? "Revisar alimentación 24-pin / railes de voltaje" : "Suministro eléctrico estable",
      },
      CHIPSET: {
        id: "CHIPSET",
        title: "Chipset PCH / BIOS UEFI",
        short: "Chipset",
        state: "ok",
        halo: { x: 610, y: 120, w: 150, h: 120 },
        rows: [
          ["Fabricante", hw.mb_fabricante || "N/D"],
          ["Modelo Placa", hw.mb_modelo || "N/D"],
          ["Versión BIOS", hw.bios_version || "N/D"],
          ["Fecha Firmware", hw.bios_fecha || "N/D"],
        ],
        statusNote: "Firmware UEFI y PCH sincronizados",
      },
    };
  }, [hw, faultComp, gpuVramText, m2Label, occupiedRamCount, isLaptop]);

  const activeComp = components[hovered || selected] || components.CPU;
  const lockedComp = components[selected] || components.CPU;

  function stateColors(compKey) {
    const st = components[compKey]?.state || "ok";
    const isSel = selected === compKey || hovered === compKey;
    if (st === "alert") {
      return { fill: "#2a1219", border: "#ef4444", text: "#fca5a5", glow: "#ef4444" };
    }
    if (st === "warn") {
      return { fill: "#29200e", border: "#f59e0b", text: "#fcd34d", glow: "#f59e0b" };
    }
    if (isSel) {
      return { fill: "#132944", border: "#38bdf8", text: "#7dd3fc", glow: "#38bdf8" };
    }
    return { fill: "#112238", border: "#10b981", text: "#e2e8f0", glow: "#10b981" };
  }

  const cpuCol = stateColors("CPU");
  const ramCol = stateColors("RAM");
  const gpuCol = stateColors("GPU");
  const m2Col = stateColors("M2");
  const ioCol = stateColors("IO");
  const psuCol = stateColors("PSU");
  const pchCol = stateColors("CHIPSET");

  const fanAngles = [0, 45, 90, 135, 180, 225, 270, 315];
  const gpuFanCenters = [198, 315, 430];
  const gpuBladeAngles = [0, 60, 120, 180, 240, 300];
  const haloTarget = components[faultComp || selected]?.halo || components.CPU.halo;
  const haloColor = faultComp ? "#ef4444" : "#38bdf8";

  const scoreColor =
    healthScore >= 80 ? "text-[var(--ok)]" : healthScore >= 55 ? "text-[var(--warn)]" : "text-[var(--err)]";

  return (
    <div className="space-y-3.5">
      {/* Franja superior de resumen técnico — paridad con hardware_map.py */}
      <div className="grid grid-cols-4 gap-3">
        <Card className="!p-3">
          <div className="text-[10px] font-semibold uppercase tracking-wider text-[var(--text-dim)]">{t("vis.mMobo")}</div>
          <div className="text-[12.5px] font-bold text-[var(--text)] truncate mt-0.5 font-mono-tabular">
            {hw.mb_fabricante || "INDISERV"} {hw.mb_modelo || "SMBIOS"}
          </div>
        </Card>
        <Card className="!p-3">
          <div className="text-[10px] font-semibold uppercase tracking-wider text-[var(--text-dim)]">{t("vis.mHealth")}</div>
          <div className={`text-[14px] font-bold mt-0.5 font-mono-tabular ${scoreColor}`}>
            {healthScore}/100 · {healthScore >= 80 ? t("win.optimal") : healthScore >= 55 ? t("common.attention") : t("win.critical")}
          </div>
        </Card>
        <Card className="!p-3">
          <div className="text-[10px] font-semibold uppercase tracking-wider text-[var(--text-dim)]">{t("vis.mSel")}</div>
          <div className="text-[12.5px] font-bold text-[var(--accent)] truncate mt-0.5">
            {faultComp ? `⚠ ${components[faultComp]?.title}` : lockedComp.title}
          </div>
        </Card>
        <Card className="!p-3">
          <div className="text-[10px] font-semibold uppercase tracking-wider text-[var(--text-dim)]">{t("receipt.cpu")}</div>
          <div className="text-[12px] font-semibold text-[var(--text-sec)] truncate mt-0.5">
            {hw.nombre_cpu || t("common.loading")}
          </div>
        </Card>
      </div>

      <div className="grid grid-cols-12 gap-4">
        <Card className="col-span-8 flex flex-col">
          <SectionHeading
            title={t("vis.mTitle")}
            subtitle={t("vis.mSub")}
            badge={highlightCategory ? <Badge tone="err">{t("vis.mFault", { c: highlightCategory })}</Badge> : <Badge tone="ok">PCB 60 FPS</Badge>}
            right={
              <Button size="xs" variant="accent" onClick={() => onOpenTwin3D("")}>
                <Box className="w-3.5 h-3.5" /> {t("vis.mOpen3d")}
              </Button>
            }
          />

          <div className="relative rounded-xl overflow-hidden border border-[var(--border-strong)] bg-[#070b12]">
            <svg viewBox="0 0 860 490" className="w-full h-auto block select-none">
              <defs>
                <linearGradient id="pcbGrad" x1="0" y1="0" x2="1" y2="1">
                  <stop offset="0%" stopColor="#0f1b2d" />
                  <stop offset="100%" stopColor="#0a1322" />
                </linearGradient>
                <linearGradient id="ihsGrad" x1="0" y1="0" x2="1" y2="1">
                  <stop offset="0%" stopColor="#475569" />
                  <stop offset="50%" stopColor="#334155" />
                  <stop offset="100%" stopColor="#1e293b" />
                </linearGradient>
                <linearGradient id="gpuShroud" x1="0" y1="0" x2="1" y2="0">
                  <stop offset="0%" stopColor="#132236" />
                  <stop offset="50%" stopColor="#0f1c2e" />
                  <stop offset="100%" stopColor="#15263d" />
                </linearGradient>
                <filter id="softGlow" x="-20%" y="-20%" width="140%" height="140%">
                  <feGaussianBlur stdDeviation="2.5" result="blur" />
                  <feMerge>
                    <feMergeNode in="blur" />
                    <feMergeNode in="SourceGraphic" />
                  </feMerge>
                </filter>
              </defs>

              {/* Fondo exterior */}
              <rect x="0" y="0" width="860" height="490" fill="#070b12" />

              {/* Sombra y cuerpo de la Placa Base PCB */}
              <rect x="31" y="19" width="804" height="458" rx="12" fill="#03060c" />
              <rect x="28" y="16" width="804" height="458" rx="12" fill="url(#pcbGrad)" stroke="#1e3a5f" strokeWidth="2" />
              <rect x="33" y="21" width="794" height="448" rx="9" fill="none" stroke="#162d4a" strokeWidth="1" />

              {/* Etiqueta serigrafiada inferior del PCB */}
              <text x="430" y="464" textAnchor="middle" fill="#64748b" fontSize="10.5" className="font-mono-tabular">
                {`╟  ${hw.mb_fabricante || "INDISERV"} ${hw.mb_modelo || "WORKBENCH"}  ╢`}
              </text>

              {/* Pistas de cobre y nodos del PCB */}
              <g stroke="#1b3a5c" strokeWidth="1.2" fill="none" opacity="0.85">
                <path d="M 86 92 H 206 M 86 120 H 206 M 86 148 H 206 M 86 176 H 176" />
                <path d="M 321 90 H 420 M 321 114 H 420 M 321 138 H 420" />
                <path d="M 520 90 H 620 M 520 125 H 620 M 520 160 H 620" />
                <path d="M 265 170 V 242 M 280 170 V 194 M 345 207 H 620" />
                <path d="M 180 390 H 540 M 220 402 H 540 M 265 334 V 402" />
                <path d="M 675 242 V 360 M 695 242 V 360" />
              </g>
              <g fill="#22d3ee" opacity="0.5">
                {[
                  [190, 92], [176, 176], [372, 114], [565, 125], [565, 160],
                  [265, 232], [390, 207], [360, 390], [420, 402], [675, 310],
                ].map(([nx, ny], i) => (
                  <circle key={i} cx={nx} cy={ny} r="2.2" />
                ))}
              </g>

              {/* Pulsos de telemetría 60 FPS viajando por el bus CPU→RAM y CPU→GPU */}
              <circle r="3.2" fill="#38bdf8" filter="url(#softGlow)">
                <animateMotion dur="1.8s" repeatCount="indefinite" path="M 322 114 L 418 114" />
              </circle>
              <circle r="3.2" fill="#10b981" filter="url(#softGlow)">
                <animateMotion dur="2.2s" repeatCount="indefinite" path="M 265 170 L 265 242" />
              </circle>
              <circle r="2.6" fill="#38bdf8" opacity="0.8">
                <animateMotion dur="2.6s" repeatCount="indefinite" path="M 520 125 L 620 125" />
              </circle>

              {/* 4 Tornillos de montaje en esquinas */}
              {[
                [48, 32],
                [812, 32],
                [48, 458],
                [812, 458],
              ].map(([sx, sy], i) => (
                <g key={i}>
                  <circle cx={sx} cy={sy} r="8" fill="#1e293b" stroke="#64748b" strokeWidth="1.2" />
                  <circle cx={sx} cy={sy} r="4.2" fill="#0f172a" stroke="#94a3b8" strokeWidth="0.9" />
                  <line x1={sx - 2.5} y1={sy} x2={sx + 2.5} y2={sy} stroke="#94a3b8" strokeWidth="1" />
                  <line x1={sx} y1={sy - 2.5} x2={sx} y2={sy + 2.5} stroke="#94a3b8" strokeWidth="1" />
                </g>
              ))}

              {/* ── PANEL I/O TRASERO ── */}
              <g
                className="cursor-pointer"
                onClick={() => setSelected("IO")}
                onMouseEnter={() => setHovered("IO")}
                onMouseLeave={() => setHovered(null)}
              >
                <rect x="40" y="42" width="46" height="144" rx="5" fill={ioCol.fill} stroke={ioCol.border} strokeWidth="2" />
                {[
                  [52, "#e11d48"],
                  [70, "#e11d48"],
                  [88, "#2563eb"],
                  [106, "#2563eb"],
                  [124, "#16a34a"],
                  [144, "#ca8a04"],
                  [162, "#ca8a04"],
                ].map(([py, col], idx) => (
                  <rect key={idx} x="46" y={py} width="34" height="12" rx="1.5" fill={col} stroke="#0f172a" strokeWidth="1" />
                ))}
                <text x="63" y="182" textAnchor="middle" fill={ioCol.text} fontSize="8.5" fontWeight="700" className="font-mono-tabular">
                  I/O
                </text>
              </g>

              {/* ── VRM HEATSINK SUPERIOR E IZQUIERDO DEL CPU ── */}
              <g opacity="0.9">
                <rect x="148" y="56" width="38" height="114" rx="4" fill="#131f31" stroke="#334155" strokeWidth="1.2" />
                {[66, 80, 94, 108, 122, 136, 150].map((y, i) => (
                  <line key={i} x1="152" y1={y} x2="182" y2={y} stroke="#24364e" strokeWidth="2" />
                ))}
                <text x="167" y="116" textAnchor="middle" fill="#64748b" fontSize="7.5" fontWeight="700" transform="rotate(-90 167 116)" className="font-mono-tabular">
                  VRM HEATSINK
                </text>
              </g>

              {/* ── SOCKET CPU + DISIPADOR + VENTILADOR + IHS ── */}
              <g
                className="cursor-pointer"
                onClick={() => setSelected("CPU")}
                onMouseEnter={() => setHovered("CPU")}
                onMouseLeave={() => setHovered(null)}
              >
                <rect x="209" y="58" width="112" height="112" rx="8" fill="#131f31" stroke={cpuCol.border} strokeWidth={selected === "CPU" || faultComp === "CPU" ? 2.2 : 1.4} />
                {/* Aletas de disipación */}
                {[-36, -24, -12, 0, 12, 24, 36].map((dx, i) => (
                  <line key={i} x1={265 + dx} y1="62" x2={265 + dx} y2="166" stroke="#1b304b" strokeWidth="2" />
                ))}
                {/* Aspas del cooler */}
                {fanAngles.map((deg) => {
                  const rad = (deg * Math.PI) / 180;
                  const rad2 = ((deg + 20) * Math.PI) / 180;
                  return (
                    <line
                      key={deg}
                      x1={265 + 26 * Math.cos(rad)}
                      y1={114 + 26 * Math.sin(rad)}
                      x2={265 + 44 * Math.cos(rad2)}
                      y2={114 + 44 * Math.sin(rad2)}
                      stroke="#25476e"
                      strokeWidth="3.2"
                      strokeLinecap="round"
                    />
                  );
                })}
                {/* Marco del socket + 4 anclajes */}
                <rect x="235" y="84" width="60" height="60" rx="5" fill="#0b1320" stroke="#475569" strokeWidth="2" />
                {[
                  [235, 84], [295, 84], [235, 144], [295, 144],
                ].map(([ax, ay], i) => (
                  <circle key={i} cx={ax} cy={ay} r="3.2" fill="#475569" stroke="#94a3b8" strokeWidth="0.8" />
                ))}
                {/* Tapa metálica IHS */}
                <rect
                  x="240"
                  y="89"
                  width="50"
                  height="50"
                  rx="4"
                  fill={faultComp === "CPU" ? "#45131c" : "url(#ihsGrad)"}
                  stroke={cpuCol.border}
                  strokeWidth="1.6"
                />
                <text x="265" y="109" textAnchor="middle" fill="#cbd5e1" fontSize="9.5" fontWeight="700" className="font-mono-tabular">
                  CPU
                </text>
                <text x="265" y="124" textAnchor="middle" fill={cpuCol.text} fontSize="8" fontWeight="600">
                  {cpuBrand}
                </text>
                {faultComp === "CPU" && (
                  <g>
                    <circle cx="300" cy="80" r="9" fill="#ef4444" />
                    <text x="300" y="83.5" textAnchor="middle" fill="#fff" fontSize="11" fontWeight="800">!</text>
                  </g>
                )}
              </g>

              {/* ── 4 RANURAS DIMM RAM CON CHIPS Y CLIPS DE RETENCIÓN ── */}
              <g
                className="cursor-pointer"
                onClick={() => setSelected("RAM")}
                onMouseEnter={() => setHovered("RAM")}
                onMouseLeave={() => setHovered(null)}
              >
                {[0, 1, 2, 3].map((i) => {
                  const sx = 420 + i * 25;
                  const occupied = i < occupiedRamCount;
                  const slotFill = occupied ? ramCol.fill : "#0b1320";
                  const slotStroke = occupied ? ramCol.border : "#1e293b";
                  return (
                    <g key={i}>
                      {/* Clips superior e inferior */}
                      <rect x={sx + 1} y="48" width="16" height="6" rx="1" fill={occupied ? "#94a3b8" : "#1e293b"} />
                      <rect x={sx + 1} y="174" width="16" height="6" rx="1" fill={occupied ? "#94a3b8" : "#1e293b"} />
                      {/* Cuerpo DIMM */}
                      <rect x={sx} y="54" width="18" height="120" rx="2.5" fill={slotFill} stroke={slotStroke} strokeWidth="1.8" />
                      {/* Chips DRAM */}
                      {occupied &&
                        [0, 1, 2, 3].map((ci) => (
                          <rect
                            key={ci}
                            x={sx + 2.5}
                            y={64 + ci * 25}
                            width="13"
                            height="16"
                            rx="1"
                            fill="#1a3457"
                            stroke="#38bdf8"
                            strokeOpacity="0.45"
                            strokeWidth="0.9"
                          />
                        ))}
                      {/* Muesca */}
                      <rect x={sx + 3} y="122" width="12" height="3" fill="#070b12" />
                      <text x={sx + 9} y="191" textAnchor="middle" fill="#64748b" fontSize="8" className="font-mono-tabular">
                        D{i + 1}
                      </text>
                    </g>
                  );
                })}
                <text x="466" y="206" textAnchor="middle" fill={ramCol.text} fontSize="9" fontWeight="600" className="font-mono-tabular">
                  {`${hw.ram_total_gb ? `${hw.ram_total_gb} GB` : hw.ram_total_mb || "RAM"} · ${hw.ram_tipo || "DDR"}${
                    hw.ram_velocidad_mhz || hw.ram_velocidad ? ` @${hw.ram_velocidad_mhz || hw.ram_velocidad}MHz` : ""
                  }`}
                </text>
              </g>

              {/* ── CHIPSET PCH + BATERÍA CMOS (ZONA DERECHA DEL PCB) ── */}
              <g
                className="cursor-pointer"
                onClick={() => setSelected("CHIPSET")}
                onMouseEnter={() => setHovered("CHIPSET")}
                onMouseLeave={() => setHovered(null)}
              >
                {/* Batería CMOS CR2032 */}
                <circle cx="655" cy="84" r="18" fill="#1e293b" stroke="#64748b" strokeWidth="1.8" />
                <circle cx="655" cy="84" r="13" fill="#334155" stroke="#94a3b8" strokeWidth="1" />
                <text x="655" y="87" textAnchor="middle" fill="#e2e8f0" fontSize="7.5" fontWeight="700" className="font-mono-tabular">
                  CMOS
                </text>

                {/* Bloque disipador PCH / Chipset */}
                <rect x="618" y="122" width="136" height="106" rx="8" fill={pchCol.fill} stroke={pchCol.border} strokeWidth={selected === "CHIPSET" ? 2.2 : 1.4} />
                {[136, 152, 168, 184, 200, 216].map((y, i) => (
                  <line key={i} x1="626" y1={y} x2="746" y2={y} stroke="#1b3554" strokeWidth="1.5" />
                ))}
                <text x="686" y="168" textAnchor="middle" fill={pchCol.text} fontSize="11" fontWeight="700" className="font-mono-tabular">
                  CHIPSET / UEFI
                </text>
                <text x="686" y="185" textAnchor="middle" fill="#94a3b8" fontSize="8.5" className="font-mono-tabular">
                  BIOS v{String(hw.bios_version || "N/D").slice(0, 14)}
                </text>
              </g>

              {/* ── SLOT M.2 NVMe 2280 CON DISIPADOR TÉRMICO ── */}
              <g
                className="cursor-pointer"
                onClick={() => setSelected("M2")}
                onMouseEnter={() => setHovered("M2")}
                onMouseLeave={() => setHovered(null)}
              >
                <rect x="177" y="190" width="172" height="34" rx="4" fill="#132234" stroke={m2Col.border} strokeWidth={selected === "M2" || faultComp === "M2" ? 2.2 : 1.4} />
                {Array.from({ length: 19 }).map((_, idx) => (
                  <line key={idx} x1={184 + idx * 8.5} y1="191" x2={184 + idx * 8.5} y2="223" stroke="#1c324a" strokeWidth="2" />
                ))}
                <rect x="181" y="194" width="164" height="26" rx="2.5" fill={m2Col.fill} stroke={m2Col.border} strokeWidth="1" opacity="0.92" />
                {[0, 1, 2, 3].map((ci) => (
                  <rect key={ci} x={190 + ci * 36} y="198" width="25" height="18" rx="1.5" fill="#172f4d" stroke="#2d5a8e" strokeWidth="0.9" />
                ))}
                <rect x="342" y="199" width="6" height="16" fill="#0a1020" stroke="#475569" strokeWidth="1" />
                <circle cx="353" cy="207" r="3.5" fill="#374151" stroke="#94a3b8" strokeWidth="0.9" />
                <text x="263" y="210.5" textAnchor="middle" fill={m2Col.text} fontSize="9.5" fontWeight="700" className="font-mono-tabular">
                  {m2Label}
                </text>
              </g>

              {/* ── SLOT PCIe x16 REFORZADO + TARJETA GRÁFICA TRIPLE-FAN ── */}
              <g
                className="cursor-pointer"
                onClick={() => setSelected("GPU")}
                onMouseEnter={() => setHovered("GPU")}
                onMouseLeave={() => setHovered(null)}
              >
                <text x="95" y="248" textAnchor="middle" fill="#64748b" fontSize="8" fontWeight="700" className="font-mono-tabular">
                  PCIe
                </text>
                <text x="95" y="257" textAnchor="middle" fill="#64748b" fontSize="8" fontWeight="700" className="font-mono-tabular">
                  x16
                </text>
                {/* Slot metálico reforzado */}
                <rect x="120" y="242" width="420" height="14" rx="3" fill="#0a1018" stroke="#cbd5e1" strokeWidth="1.8" />
                <rect x="125" y="246" width="410" height="6" fill="#04080f" stroke="#334155" strokeWidth="0.8" />
                {Array.from({ length: 58 }).map((_, pi) => (
                  <line key={pi} x1={130 + pi * 7} y1="246" x2={130 + pi * 7} y2="252" stroke="#25476e" strokeWidth="1" />
                ))}

                {/* Tarjeta Gráfica */}
                <rect x="130" y="256" width="430" height="80" rx="7" fill="url(#gpuShroud)" stroke={gpuCol.border} strokeWidth={selected === "GPU" || faultComp === "GPU" ? 2.5 : 1.6} />

                {/* Bracket I/O de video (DP / DP / HDMI) */}
                <rect x="130" y="256" width="15" height="80" rx="2" fill="#1a2436" stroke="#475569" strokeWidth="1" />
                {[
                  [266, "#2563eb"],
                  [287, "#2563eb"],
                  [308, "#475569"],
                ].map(([py, col], i) => (
                  <rect key={i} x="132.5" y={py} width="10" height="14" rx="1" fill={col} stroke="#0f172a" strokeWidth="0.8" />
                ))}

                {/* 3 Ventiladores axiales */}
                {gpuFanCenters.map((fx, fi) => (
                  <g key={fi}>
                    <circle cx={fx} cy="296" r="26" fill="#091321" stroke={gpuCol.border} strokeWidth="1.2" opacity="0.95" />
                    {gpuBladeAngles.map((deg) => {
                      const a = (deg * Math.PI) / 180;
                      const a2 = ((deg + 26) * Math.PI) / 180;
                      return (
                        <line
                          key={deg}
                          x1={fx + 8 * Math.cos(a)}
                          y1={296 + 8 * Math.sin(a)}
                          x2={fx + 22 * Math.cos(a2)}
                          y2={296 + 22 * Math.sin(a2)}
                          stroke="#1e3c60"
                          strokeWidth="2.5"
                          strokeLinecap="round"
                        />
                      );
                    })}
                    <circle cx={fx} cy="296" r="6.5" fill="#0d1b2d" stroke="#334155" strokeWidth="1.2" />
                  </g>
                ))}

                {/* Conectores PCIe 8-pin x2 */}
                {[0, 1].map((ci) => {
                  const cy = 267 + ci * 30;
                  return (
                    <g key={ci}>
                      <rect x="524" y={cy} width="24" height="21" rx="2" fill="#0d1522" stroke="#475569" strokeWidth="1" />
                      {[0, 1, 2, 3].map((pi) => (
                        <rect key={pi} x={527 + pi * 5} y={cy + 3.5} width="3" height="14" fill="#475569" />
                      ))}
                      <text x="536" y={cy - 2} textAnchor="middle" fill="#64748b" fontSize="6.5" className="font-mono-tabular">
                        8-pin
                      </text>
                    </g>
                  );
                })}

                {/* Nombre GPU y VRAM */}
                <text x="335" y="270" textAnchor="middle" fill={gpuCol.text} fontSize="10.5" fontWeight="700">
                  {`GPU  ·  ${gpuShort}`}
                </text>
                {gpuVramText && (
                  <text x="335" y="330" textAnchor="middle" fill="#94a3b8" fontSize="8.5" className="font-mono-tabular">
                    {gpuVramText}
                  </text>
                )}
              </g>

              {/* ── ZONA PSU / FUENTE DE PODER ── */}
              <g
                className="cursor-pointer"
                onClick={() => setSelected("PSU")}
                onMouseEnter={() => setHovered("PSU")}
                onMouseLeave={() => setHovered(null)}
              >
                <rect x="44" y="360" width="136" height="96" rx="7" fill={psuCol.fill} stroke={psuCol.border} strokeWidth={selected === "PSU" || faultComp === "PSU" ? 2.2 : 1.5} />
                {Array.from({ length: 12 }).map((_, i) => (
                  <line key={`v${i}`} x1={74 + i * 9} y1="366" x2={74 + i * 9} y2="450" stroke="#1a2a3f" strokeWidth="1" />
                ))}
                {Array.from({ length: 11 }).map((_, i) => (
                  <line key={`h${i}`} x1="70" y1={368 + i * 8} x2="174" y2={368 + i * 8} stroke="#1a2a3f" strokeWidth="1" />
                ))}
                {/* Conector ATX 24-pin */}
                <rect x="52" y="370" width="15" height="72" rx="2" fill="#0d1522" stroke="#475569" strokeWidth="1" />
                {[0, 1, 2, 3, 4, 5].map((pi) => (
                  <rect key={pi} x="54.5" y={374 + pi * 11} width="10" height="7" rx="1" fill="#475569" />
                ))}
                <text x="122" y="404" textAnchor="middle" fill={psuCol.text} fontSize="10" fontWeight="700" className="font-mono-tabular">
                  {isLaptop ? "ENERGÍA" : "PSU"}
                </text>
                <text x="122" y="418" textAnchor="middle" fill="#94a3b8" fontSize="8.5" className="font-mono-tabular">
                  {isLaptop ? "Batería / VRM" : "Fuente ATX"}
                </text>
              </g>

              {/* ── BAHÍA DE ALMACENAMIENTO SATA ── */}
              <g
                className="cursor-pointer"
                onClick={() => setSelected("M2")}
                onMouseEnter={() => setHovered("M2")}
                onMouseLeave={() => setHovered(null)}
              >
                <rect x="540" y="360" width="165" height="96" rx="7" fill="#0e1726" stroke="#2a3b52" strokeWidth="1.4" />
                {["SATA 1", "SATA 2", "SATA 3"].map((lbl, i) => (
                  <g key={lbl}>
                    <rect x="550" y={370 + i * 25} width="145" height="19" rx="2.5" fill="#131e30" stroke="#2d3f58" strokeWidth="1" />
                    <circle cx="560" cy={379.5 + i * 25} r="2.2" fill={i === 0 ? "#10b981" : "#334155"} />
                    <text x="572" y={382.5 + i * 25} fill="#94a3b8" fontSize="8.5" className="font-mono-tabular">
                      {lbl}
                    </text>
                  </g>
                ))}
                <text x="622" y="451" textAnchor="middle" fill="#64748b" fontSize="7.5" fontWeight="700" className="font-mono-tabular">
                  STORAGE BAY
                </text>
              </g>

              {/* ── LEYENDA DE ESTADOS INTEGRADA ── */}
              <g>
                <text x="724" y="374" fill="#64748b" fontSize="8.5" fontWeight="700" className="font-mono-tabular">
                  {t("vis.mStatus").toUpperCase()}
                </text>
                {[
                  ["#10b981", t("win.optimal")],
                  ["#f59e0b", t("common.attention")],
                  ["#ef4444", t("win.alert")],
                ].map(([col, lbl], i) => (
                  <g key={lbl}>
                    <rect x="724" y={383 + i * 20} width="11" height="11" rx="2.5" fill={col} />
                    <text x="740" y={392 + i * 20} fill="#cbd5e1" fontSize="9" className="font-mono-tabular">
                      {lbl}
                    </text>
                  </g>
                ))}
              </g>

              {/* Halo pulsante 60 FPS sobre el módulo en foco */}
              <rect
                x={haloTarget.x}
                y={haloTarget.y}
                width={haloTarget.w}
                height={haloTarget.h}
                rx="9"
                fill="none"
                stroke={haloColor}
                strokeWidth="2.2"
                strokeDasharray="7 4"
                opacity="0.9"
              >
                <animate attributeName="opacity" values="0.35;1;0.35" dur="1.5s" repeatCount="indefinite" />
              </rect>
            </svg>
          </div>

          {/* Selector rápido por subsistema */}
          <div className="flex flex-wrap items-center gap-1.5 mt-3">
            {Object.values(components).map((c) => {
              const active = selected === c.id;
              return (
                <button
                  key={c.id}
                  onClick={() => setSelected(c.id)}
                  className={`px-2.5 py-1 rounded-lg text-[11.5px] font-semibold border cursor-pointer transition-colors ${
                    c.state === "alert"
                      ? "bg-[var(--err-soft)] text-[var(--err)] border-[var(--err)]/45"
                      : active
                      ? "bg-[var(--accent-soft)] text-[var(--accent)] border-[var(--accent)]/45"
                      : "bg-[var(--surface)] text-[var(--text-sec)] border-[var(--border)] hover:text-[var(--text)]"
                  }`}
                >
                  {c.short}
                </button>
              );
            })}
          </div>
        </Card>

        {/* Panel Inspector Lateral en Tiempo Real */}
        <Card className="col-span-4 flex flex-col justify-between">
          <div className="space-y-3">
            <SectionHeading
              title={activeComp.title}
              subtitle={hovered ? t("vis.mHover") : t("vis.mSel")}
              badge={
                <Badge tone={activeComp.state === "alert" ? "err" : activeComp.state === "warn" ? "warn" : "ok"}>
                  {activeComp.state === "alert" ? t("win.alert").toUpperCase() : activeComp.state === "warn" ? t("common.attention") : t("vis.mNom")}
                </Badge>
              }
            />

            <div className="p-3 rounded-xl bg-[var(--surface)] border border-[var(--border)] space-y-1.5">
              {activeComp.rows.map(([k, v]) => (
                <DataRow key={k} label={k} value={String(v || "N/D")} />
              ))}
            </div>

            <div
              className={`p-3 rounded-xl border text-[12px] ${
                activeComp.state === "alert"
                  ? "bg-[var(--err-soft)] border-[var(--err)]/35 text-[var(--err)]"
                  : activeComp.state === "warn"
                  ? "bg-[var(--warn-soft)] border-[var(--warn)]/35 text-[var(--warn)]"
                  : "bg-[var(--ok-soft)] border-[var(--ok)]/30 text-[var(--ok)]"
              }`}
            >
              {activeComp.statusNote}
            </div>
          </div>

          <div className="pt-4 mt-4 space-y-2 border-t border-[var(--border)]">
            <DataRow label={t("nav.scanner")} value={hw.equipo_modelo_comercial || (isLaptop ? t("telemetry.laptop") : t("telemetry.desktop"))} />
            <DataRow label={t("telemetry.osTitle")} value={hw.so || "N/D"} />
            <DataRow label={t("tel.netUptime")} value={hw.uptime || "N/D"} />
            <Button variant="accent" size="md" className="w-full mt-2" onClick={() => onOpenTwin3D("")}>
              <Box className="w-4 h-4" /> {t("vis.mOpen3d")}
            </Button>
          </div>
        </Card>
      </div>
    </div>
  );
}

// ── 2. GEMELO DIGITAL 3D STUDIO (VENTANA NATIVA TOP-LEVEL + QR MÓVIL) ────────

export function DigitalTwin3DView({ ticketId = "", hwState, pushToast }) {
  const { t } = useI18n();
  const hw = hwState?.hw || {};
  const score = hwState?.health_score ?? 100;
  const [info, setInfo] = useState(null);
  const [loading, setLoading] = useState(true);
  const [launching, setLaunching] = useState(false);

  async function loadTwin(targetId = ticketId) {
    setLoading(true);
    const res = await callApi("get_twin_3d_url", targetId || "");
    setLoading(false);
    if (res?.ok && res.url) {
      setInfo(res);
    } else {
      pushToast(res?.error || "No se pudo generar el enlace del Gemelo 3D.", "err");
    }
  }

  useEffect(() => {
    loadTwin(ticketId);
  }, [ticketId]);

  async function openNativeWindow() {
    if (!info?.ticket_id) return;
    setLaunching(true);
    const res = await callApi("open_twin_3d_window", info.ticket_id);
    setLaunching(false);
    if (res?.ok) {
      pushToast(
        res.reused
          ? t("vis.twUpd", { id: res.ticket_id })
          : t("vis.twOpen", { id: res.ticket_id }),
        "ok"
      );
    } else if (info?.url) {
      await callApi("open_external_url", info.url);
      pushToast("Abierto en tu navegador predeterminado.", "info");
    }
  }

  async function copyLink() {
    if (!info?.url) return;
    try {
      await navigator.clipboard.writeText(info.url);
      pushToast(t("common.copied"), "ok");
    } catch {
      pushToast(t("win.ticketSaveErr"), "warn");
    }
  }

  async function rotateToken() {
    if (!info?.ticket_id) return;
    const r = await callApi("rotate_ticket_share_token", info.ticket_id);
    if (r?.ok) {
      pushToast(t("vis.twRot"), "ok");
      await loadTwin(info.ticket_id);
    } else {
      pushToast(r?.error || t("win.ticketSaveErr"), "warn");
    }
  }

  return (
    <div className="space-y-4">
      <Card>
        <SectionHeading
          title={t("twin.title")}
          subtitle={t("twin.subtitle")}
          badge={info?.ticket_id ? <Badge tone="info">{info.ticket_id}</Badge> : <Badge tone="warn">{t("common.loading")}</Badge>}
          right={
            <div className="flex items-center gap-2">
              <Button size="xs" variant="surface" onClick={() => loadTwin(info?.ticket_id || ticketId)}>
                <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} /> {t("common.refresh")}
              </Button>
              {info?.ticket_id && (
                <Button size="xs" variant="surface" onClick={rotateToken}>
                  <KeyRound className="w-3.5 h-3.5" /> {t("twin.rotate72h")}
                </Button>
              )}
            </div>
          }
        />

        {loading || !info ? (
          <SkeletonPanel rows={4} />
        ) : (
          <div className="grid grid-cols-12 gap-4">
            {/* Consola de lanzamiento 3D nativa */}
            <div className="col-span-8 p-5 rounded-xl bg-[var(--surface)] border border-[var(--border-strong)] flex flex-col justify-between gap-4">
              <div className="flex items-start gap-4">
                <div className="w-16 h-16 rounded-2xl bg-[var(--accent-soft)] border border-[var(--accent)]/40 flex items-center justify-center shrink-0">
                  <Box className="w-8 h-8 text-[var(--accent)]" />
                </div>
                <div className="min-w-0 space-y-1">
                  <div className="flex items-center gap-2 flex-wrap">
                    <h3 className="text-[16px] font-bold text-[var(--text)]">
                      {t("vis.twReady", {
                        model: String(info.tipo_equipo || hw.tipo_equipo || "").toLowerCase() === "laptop" ? t("vis.twLap") : t("vis.twPc"),
                      })}
                    </h3>
                    <Badge tone={info.uploaded ? "ok" : "warn"}>
                      {info.uploaded ? t("twin.synced") : t("twin.offline")}
                    </Badge>
                    <Badge tone={info.has_share_token ? "ok" : "info"}>
                      {info.has_share_token ? t("vis.twTok") : t("vis.twPriv")}
                    </Badge>
                  </div>
                  <p className="text-[12.5px] text-[var(--text-sec)] leading-relaxed">
                    {t("vis.twLinked")}:{" "}
                    <strong className="text-[var(--accent)]">
                      {info.modelo_comercial || hw.equipo_modelo_comercial || `${hw.mb_fabricante || ""} ${hw.mb_modelo || ""}`.trim() || t("nav.scanner")}
                    </strong>
                    {" · "}
                    <span className="font-mono-tabular text-[var(--text)]">X-Frame-Options: DENY</span> · WebView2 / WebGL 60 FPS.
                  </p>
                </div>
              </div>

              {/* Resumen del hardware vinculado */}
              <div className="grid grid-cols-2 gap-2.5">
                <div className="p-3 rounded-lg bg-[var(--card)] border border-[var(--border)]">
                  <div className="text-[10px] uppercase tracking-wider text-[var(--text-dim)] flex items-center gap-1.5">
                    <Cpu className="w-3 h-3 text-[var(--accent)]" /> {t("receipt.cpu")}
                  </div>
                  <div className="text-[12px] font-semibold text-[var(--text)] truncate mt-1">
                    {hw.nombre_cpu || "N/D"}
                  </div>
                </div>
                <div className="p-3 rounded-lg bg-[var(--card)] border border-[var(--border)]">
                  <div className="text-[10px] uppercase tracking-wider text-[var(--text-dim)] flex items-center gap-1.5">
                    <Monitor className="w-3 h-3 text-[var(--ok)]" /> {t("receipt.gpu")}
                  </div>
                  <div className="text-[12px] font-semibold text-[var(--text)] truncate mt-1">
                    {hw.gpu_principal || "N/D"}
                  </div>
                </div>
                <div className="p-3 rounded-lg bg-[var(--card)] border border-[var(--border)]">
                  <div className="text-[10px] uppercase tracking-wider text-[var(--text-dim)] flex items-center gap-1.5">
                    <HardDrive className="w-3 h-3 text-[var(--warn)]" /> {t("vis.mMobo")} & RAM
                  </div>
                  <div className="text-[12px] font-semibold text-[var(--text)] truncate mt-1">
                    {`${hw.mb_fabricante || ""} ${hw.mb_modelo || ""}`.trim() || t("vis.mMobo")} · {hw.ram_total_gb ? `${hw.ram_total_gb} GB` : hw.ram_total_mb || "RAM"}
                  </div>
                </div>
                <div className="p-3 rounded-lg bg-[var(--card)] border border-[var(--border)]">
                  <div className="text-[10px] uppercase tracking-wider text-[var(--text-dim)] flex items-center gap-1.5">
                    <ShieldCheck className="w-3 h-3 text-[var(--ok)]" /> {t("header.healthScore")}
                  </div>
                  <div className="text-[12.5px] font-bold font-mono-tabular text-[var(--ok)] mt-1">
                    {score}/100 · {info.ticket_id}
                  </div>
                </div>
              </div>

              {/* Acciones principales */}
              <div className="flex flex-wrap items-center gap-2.5 pt-1">
                <Button variant="primary" size="lg" onClick={openNativeWindow} disabled={launching}>
                  <Box className="w-4 h-4" />
                  {launching ? t("twin.launching") : t("twin.openNative")}
                </Button>
                <Button variant="accent" size="md" onClick={() => callApi("open_external_url", info.url)}>
                  <ExternalLink className="w-4 h-4" /> {t("twin.openBrowser")}
                </Button>
                <Button variant="surface" size="md" onClick={copyLink}>
                  <Copy className="w-4 h-4" /> {t("twin.copyLink")}
                </Button>
              </div>
            </div>

            {/* Tarjeta QR escaneable para inspección móvil */}
            <div className="col-span-4 p-4 rounded-xl bg-[var(--surface)] border border-[var(--border)] flex flex-col items-center justify-between text-center gap-3">
              <div className="w-full flex items-center justify-between">
                <span className="text-[12px] font-semibold text-[var(--text)] flex items-center gap-1.5">
                  <QrCode className="w-4 h-4 text-[var(--accent)]" /> {t("twin.qrTitle")}
                </span>
                <Badge tone="ok">HTTPS</Badge>
              </div>

              {info.qr_png_data_uri || info.qr_data_uri || info.qr_svg ? (
                <div className="p-3 rounded-xl bg-white text-slate-900 shadow-inner border border-slate-200 max-w-[190px] w-full aspect-square flex items-center justify-center">
                  <img
                    src={
                      info.qr_png_data_uri ||
                      info.qr_data_uri ||
                      `data:image/svg+xml;charset=utf-8,${encodeURIComponent(info.qr_svg)}`
                    }
                    alt={`Código QR para ticket ${info.ticket_id || "Visor 3D"}`}
                    className="w-full h-full object-contain block"
                    style={{ imageRendering: "pixelated" }}
                  />
                </div>
              ) : (
                <div className="w-[170px] h-[170px] rounded-xl bg-[var(--card)] border border-[var(--border)] flex items-center justify-center text-[11px] text-[var(--text-dim)]">
                  {t("twin.qrUnavailable")}
                </div>
              )}

              <div className="space-y-1 w-full">
                <div className="text-[11px] font-mono-tabular text-[var(--accent)] truncate">
                  {info.ticket_id}
                </div>
                <p className="text-[11px] text-[var(--text-dim)] leading-snug">
                  {t("twin.qrSubtitle")}
                </p>
              </div>
            </div>
          </div>
        )}
      </Card>
    </div>
  );
}

// ── 3. MIS TICKETS PRIVADOS (PARIDAD 100 % CON modal_mis_tickets) ────────────

function inferTipoEquipo(t) {
  if (t.tipo_equipo_label) return t.tipo_equipo_label;
  const specs = t.specs_json || {};
  const raw = String(specs.tipo_equipo || t.tipo_equipo || "").trim().toLowerCase();
  if (["phone", "smartphone", "tablet", "mobile"].includes(raw)) return "Teléfono";
  if (raw === "laptop") return "Laptop";
  if (raw === "desktop") return "PC";
  const hay = `${t.placa_base || ""} ${t.cpu || ""}`.toLowerCase();
  if (/(laptop|notebook|lnvnb|thinkpad|ideapad|macbook|7735hs|7435hs)/i.test(hay)) return "Laptop";
  return "PC";
}

function getTicketId(t) {
  return String(t?.id_ticket || t?.ticket_id || "SIN-ID");
}

function getModeloEquipo(t) {
  if (t?.modelo_comercial) return t.modelo_comercial;
  const specs = t?.specs_json || {};
  return String(specs.modelo_comercial || t?.equipo || t?.placa_base || t?.cpu || "Equipo").trim();
}

function getFechaFmt(t) {
  if (t?.fecha_fmt) return t.fecha_fmt;
  const raw = String(t?.fecha_creacion || "");
  return raw.length >= 16 ? raw.slice(0, 16).replace("T", " ") : raw.slice(0, 10);
}

function getErrores(t) {
  if (Array.isArray(t?.errores_detectados)) return t.errores_detectados;
  const errs = t?.specs_json?.errores_detectados;
  return Array.isArray(errs) ? errs : [];
}

export function TicketsView({ onOpenTwin3D, pushToast }) {
  const { t } = useI18n();
  const [tickets, setTickets] = useState([]);
  const [alerts, setAlerts] = useState([]);
  const [loading, setLoading] = useState(true);

  const TIPO_LABEL_MAP = {
    Todos: t("tickets.all"),
    Laptops: t("tickets.laptops"),
    PCs: t("tickets.desktops"),
    "Teléfonos": t("tickets.phones"),
    "Con Alertas": t("tickets.alerts"),
  };
  const GROUP_LABEL_MAP = {
    "Por Fecha": t("vis.tkGDate"),
    "Por Equipo": t("vis.tkGDev"),
    "Lista plana": t("vis.tkGFlat"),
  };
  const SORT_LABEL_MAP = {
    "Más recientes": t("vis.tkSNew"),
    "Más antiguos": t("vis.tkSOld"),
    "Peor salud": t("vis.tkSWorst"),
    "Mejor salud": t("vis.tkSBest"),
    "Modelo (A-Z)": t("vis.tkSMod"),
  };

  // Filtros, agrupación y orden idénticos a ui/modales.py (modal_mis_tickets)
  const [query, setQuery] = useState("");
  const [tipoFilter, setTipoFilter] = useState("Todos"); // Todos | Laptops | PCs | Teléfonos | Con Alertas
  const [groupBy, setGroupBy] = useState("Por Fecha"); // Por Fecha | Por Equipo | Lista plana
  const [sortBy, setSortBy] = useState("Más recientes"); // Más recientes | Más antiguos | Peor salud | Mejor salud | Modelo (A-Z)
  const [includeShareInPdf, setIncludeShareInPdf] = useState(false);

  const [compare, setCompare] = useState([]);

  async function loadAll() {
    setLoading(true);
    const [tRes, aRes] = await Promise.all([
      callApi("list_my_tickets"),
      callApi("list_honeytoken_alerts"),
    ]);
    setLoading(false);
    if (tRes?.ok) setTickets(tRes.tickets || []);
    else if (tRes?.error) pushToast(tRes.error, "warn");
    if (aRes?.ok) setAlerts(aRes.alerts || []);
  }

  useEffect(() => {
    loadAll();
  }, []);

  // Resumen de flota (paridad exacta con lbl_resumen de modal_mis_tickets)
  const fleetStats = useMemo(() => {
    const total = tickets.length;
    const unicos = new Set();
    let nPc = 0;
    let nLap = 0;
    let nTel = 0;
    let alertasTot = 0;
    let critTot = 0;
    let scoreSum = 0;
    const fallasFreq = {};

    for (const t of tickets) {
      const tipo = inferTipoEquipo(t);
      const modelo = getModeloEquipo(t);
      const sc = Number(t.health_score ?? 100);
      const errs = getErrores(t);

      unicos.add(`${tipo}::${modelo.toLowerCase()}`);
      if (tipo === "PC") nPc += 1;
      else if (tipo === "Laptop") nLap += 1;
      else nTel += 1;

      scoreSum += sc;
      if (sc < 80 || errs.length > 0) alertasTot += 1;
      if (sc < 55) critTot += 1;

      for (const er of errs) {
        if (er && typeof er === "object") {
          const ar = String(er.area || "General").trim();
          fallasFreq[ar] = (fallasFreq[ar] || 0) + 1;
        }
      }
    }

    const avgHealth = total ? Math.round(scoreSum / total) : 100;
    const topFalla =
      Object.entries(fallasFreq).sort((a, b) => b[1] - a[1])[0]?.[0] || "Sin fallas";

    return { total, unicos: unicos.size, nPc, nLap, nTel, alertasTot, critTot, avgHealth, topFalla };
  }, [tickets]);

  const filtered = useMemo(() => {
    const kw = query.trim().toLowerCase();
    const list = tickets.filter((item) => {
      const tLbl = inferTipoEquipo(item);
      const score = Number(item.health_score ?? 100);
      const errs = getErrores(item);

      if (tipoFilter === "Laptops" && tLbl !== "Laptop") return false;
      if (tipoFilter === "PCs" && tLbl !== "PC") return false;
      if (tipoFilter === "Teléfonos" && tLbl !== "Teléfono") return false;
      if (tipoFilter === "Con Alertas" && score >= 80 && errs.length === 0) return false;

      if (kw) {
        const hay = `${getTicketId(item)} ${getModeloEquipo(item)} ${item.cpu || ""} ${item.diagnostico || ""} ${item.tipo_evento || ""} ${item.fecha_creacion || ""}`.toLowerCase();
        if (!hay.includes(kw)) return false;
      }
      return true;
    });

    list.sort((a, b) => {
      const fa = String(a.fecha_creacion || "");
      const fb = String(b.fecha_creacion || "");
      const sa = Number(a.health_score ?? 100);
      const sb = Number(b.health_score ?? 100);
      if (sortBy === "Más antiguos") return fa.localeCompare(fb);
      if (sortBy === "Peor salud") return sa - sb || fa.localeCompare(fb);
      if (sortBy === "Mejor salud") return sb - sa || fb.localeCompare(fa);
      if (sortBy === "Modelo (A-Z)") return getModeloEquipo(a).localeCompare(getModeloEquipo(b));
      return fb.localeCompare(fa); // Más recientes
    });

    return list;
  }, [tickets, query, tipoFilter, sortBy]);

  const grouped = useMemo(() => {
    if (groupBy === "Lista plana") {
      return [{ key: null, label: null, items: filtered }];
    }
    const map = new Map();
    for (const item of filtered) {
      const key =
        groupBy === "Por Fecha"
          ? `📅 ${String(item.fecha_creacion || "").slice(0, 10) || "Sin fecha"}`
          : `💻 ${getModeloEquipo(item)} (${inferTipoEquipo(item)})`;
      if (!map.has(key)) map.set(key, []);
      map.get(key).push(item);
    }
    return Array.from(map.entries()).map(([label, items]) => ({ key: label, label, items }));
  }, [filtered, groupBy]);

  function toggleCompare(item) {
    const tid = getTicketId(item);
    setCompare((prev) => {
      const exists = prev.some((x) => getTicketId(x) === tid);
      if (exists) return prev.filter((x) => getTicketId(x) !== tid);
      if (prev.length >= 2) return [prev[1], item];
      return [...prev, item];
    });
  }

  // Cálculo Antes / Después (paridad con _abrir_comparador en ui/modales.py)
  const comparisonDiff = useMemo(() => {
    if (compare.length !== 2) return null;
    const [a, b] = [...compare].sort((x, y) =>
      String(x.fecha_creacion || "").localeCompare(String(y.fecha_creacion || ""))
    );
    const scA = Number(a.health_score ?? 100);
    const scB = Number(b.health_score ?? 100);
    const delta = scB - scA;

    const hwDiffs = [];
    for (const [k, lbl] of [
      ["cpu", "CPU"],
      ["ram", "RAM"],
      ["gpu", "GPU"],
      ["almacenamiento", "Almacenamiento"],
    ]) {
      const va = String(a[k] || "N/D").trim();
      const vb = String(b[k] || "N/D").trim();
      if (va !== vb) hwDiffs.push({ label: lbl, before: va, after: vb });
    }

    const fmtErr = (e) => (typeof e === "object" && e ? `${e.area || "General"}: ${e.titulo || e.detalle || ""}` : String(e));
    const errsA = new Set(getErrores(a).map(fmtErr));
    const errsB = new Set(getErrores(b).map(fmtErr));
    const resolved = [...errsA].filter((x) => !errsB.has(x));
    const added = [...errsB].filter((x) => !errsA.has(x));

    return { before: a, after: b, scA, scB, delta, hwDiffs, resolved, added };
  }, [compare]);

  const hasActiveFilters = query.trim() !== "" || tipoFilter !== "Todos" || groupBy !== "Por Fecha" || sortBy !== "Más recientes";

  return (
    <div className="space-y-4">
      <Card>
        <SectionHeading
          title={t("vis.tkMyRep")}
          subtitle={t("vis.tkSub")}
          badge={<Badge tone="info">{t("vis.tkRecOf", { f: filtered.length, t: tickets.length })}</Badge>}
          right={
            <div className="flex items-center gap-2">
              {compare.length > 0 && (
                <Badge tone={compare.length === 2 ? "ok" : "warn"}>
                  {t("tickets.compare")}: {compare.length}/2
                </Badge>
              )}
              <Button size="xs" variant="surface" onClick={loadAll}>
                <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} /> {t("common.refresh")}
              </Button>
            </div>
          }
        />

        {/* Franja de resumen de flota */}
        {tickets.length > 0 && (
          <div className="mb-3 px-3.5 py-2.5 rounded-xl bg-[var(--surface)] border border-[var(--border)] flex flex-wrap items-center justify-between gap-2 text-[11.5px] font-mono-tabular">
            <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[var(--text-sec)]">
              <span>
                <strong className="text-[var(--text)]">{fleetStats.total}</strong> {t("vis.tkTotRep")} (
                {fleetStats.nPc} PC · {fleetStats.nLap} Lap · {fleetStats.nTel} Tel)
              </span>
              <span>·</span>
              <span>
                <strong className="text-[var(--text)]">{fleetStats.unicos}</strong> {t("vis.tkUniq")}
              </span>
              <span>·</span>
              <span>
                {t("vis.tkAvgH")}{" "}
                <strong className={fleetStats.avgHealth >= 80 ? "text-[var(--ok)]" : fleetStats.avgHealth >= 55 ? "text-[var(--warn)]" : "text-[var(--err)]"}>
                  {fleetStats.avgHealth}/100
                </strong>
              </span>
              <span>·</span>
              <span>
                <strong className={fleetStats.alertasTot ? "text-[var(--warn)]" : "text-[var(--ok)]"}>
                  {fleetStats.alertasTot}
                </strong>{" "}
                {t("tickets.alerts")} ({fleetStats.critTot} crít.)
              </span>
              <span>·</span>
              <span>
                Top: <strong className="text-[var(--accent)]">{fleetStats.topFalla}</strong>
              </span>
            </div>
          </div>
        )}

        {/* Barra completa de Filtros, Agrupación y Orden */}
        <div className="grid grid-cols-12 gap-2 mb-3">
          <div className="col-span-5 relative">
            <Search className="w-3.5 h-3.5 text-[var(--text-dim)] absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder={t("vis.tkFltPh")}
              className="w-full h-8.5 pl-8 pr-3 rounded-lg bg-[var(--surface)] border border-[var(--border-strong)] text-[12px] text-[var(--text)] focus:outline-none focus:border-[var(--accent)]"
            />
          </div>

          <div className="col-span-2 relative flex items-center">
            <SlidersHorizontal className="w-3.5 h-3.5 text-[var(--text-dim)] absolute left-2.5 pointer-events-none" />
            <select
              value={tipoFilter}
              onChange={(e) => setTipoFilter(e.target.value)}
              aria-label={t("tickets.all")}
              className="w-full h-8.5 pl-8 pr-2 rounded-lg bg-[var(--surface)] border border-[var(--border-strong)] text-[12px] text-[var(--text)] focus:outline-none focus:border-[var(--accent)] cursor-pointer"
            >
              {["Todos", "Laptops", "PCs", "Teléfonos", "Con Alertas"].map((opt) => (
                <option key={opt} value={opt} className="bg-[#0d1117] text-slate-100">
                  {TIPO_LABEL_MAP[opt] || opt}
                </option>
              ))}
            </select>
          </div>

          <div className="col-span-2 relative flex items-center">
            <Layers className="w-3.5 h-3.5 text-[var(--text-dim)] absolute left-2.5 pointer-events-none" />
            <select
              value={groupBy}
              onChange={(e) => setGroupBy(e.target.value)}
              aria-label={t("vis.tkGDate")}
              className="w-full h-8.5 pl-8 pr-2 rounded-lg bg-[var(--surface)] border border-[var(--border-strong)] text-[12px] text-[var(--text)] focus:outline-none focus:border-[var(--accent)] cursor-pointer"
            >
              {["Por Fecha", "Por Equipo", "Lista plana"].map((opt) => (
                <option key={opt} value={opt} className="bg-[#0d1117] text-slate-100">
                  {GROUP_LABEL_MAP[opt] || opt}
                </option>
              ))}
            </select>
          </div>

          <div className="col-span-3 flex items-center gap-1.5">
            <div className="relative flex-1 flex items-center">
              <ArrowUpDown className="w-3.5 h-3.5 text-[var(--text-dim)] absolute left-2.5 pointer-events-none" />
              <select
                value={sortBy}
                onChange={(e) => setSortBy(e.target.value)}
                aria-label={t("vis.tkSNew")}
                className="w-full h-8.5 pl-8 pr-2 rounded-lg bg-[var(--surface)] border border-[var(--border-strong)] text-[12px] text-[var(--text)] focus:outline-none focus:border-[var(--accent)] cursor-pointer"
              >
                {["Más recientes", "Más antiguos", "Peor salud", "Mejor salud", "Modelo (A-Z)"].map((opt) => (
                  <option key={opt} value={opt} className="bg-[#0d1117] text-slate-100">
                    {SORT_LABEL_MAP[opt] || opt}
                  </option>
                ))}
              </select>
            </div>
            {hasActiveFilters && (
              <Button
                size="xs"
                variant="ghost"
                title={t("vis.tkReset")}
                onClick={() => {
                  setQuery("");
                  setTipoFilter("Todos");
                  setGroupBy("Por Fecha");
                  setSortBy("Más recientes");
                }}
              >
                <X className="w-3.5 h-3.5" />
              </Button>
            )}
          </div>
        </div>

        {/* Opción rápida de privacidad para QR en reportes PDF/HTML */}
        <div className="flex items-center justify-between gap-2 mb-3 text-[11.5px] text-[var(--text-dim)]">
          <div className="flex items-center gap-1.5 flex-wrap">
            {["Todos", "Laptops", "PCs", "Teléfonos", "Con Alertas"].map((pill) => (
              <button
                key={pill}
                onClick={() => setTipoFilter(pill)}
                className={`px-2.5 py-0.5 rounded-full border text-[11px] font-medium cursor-pointer transition-colors ${
                  tipoFilter === pill
                    ? "bg-[var(--accent-soft)] text-[var(--accent)] border-[var(--accent)]/45"
                    : "bg-[var(--surface)] text-[var(--text-sec)] border-[var(--border)] hover:text-[var(--text)]"
                }`}
              >
                {TIPO_LABEL_MAP[pill] || pill}
              </button>
            ))}
          </div>

          <label className="flex items-center gap-1.5 cursor-pointer select-none shrink-0">
            <input
              type="checkbox"
              checked={includeShareInPdf}
              onChange={(e) => setIncludeShareInPdf(e.target.checked)}
              className="accent-[var(--accent)]"
            />
            <span>{t("vis.tkInclTok")}</span>
          </label>
        </div>

        {/* Panel Comparador Antes / Después (con delta de salud, cambios HW y alertas) */}
        {comparisonDiff && (
          <div className="mb-3.5 p-4 rounded-xl bg-[var(--accent-soft)] border border-[var(--accent)]/40 space-y-3">
            <div className="flex items-center justify-between">
              <span className="font-semibold text-[13px] flex items-center gap-1.5 text-[var(--accent)]">
                <Scale className="w-4 h-4" /> {t("vis.tkCmpT")}
              </span>
              <Button size="xs" variant="ghost" onClick={() => setCompare([])}>
                {t("vis.tkCloseCmp")}
              </Button>
            </div>

            <div className="grid grid-cols-12 gap-3 text-[12px] font-mono-tabular">
              <div className="col-span-5 p-3 rounded-lg bg-[var(--card)] border border-[var(--border)] space-y-1">
                <div className="text-[10px] uppercase tracking-wider text-[var(--text-dim)]">{t("vis.tkBefore")} · {getFechaFmt(comparisonDiff.before) || "—"}</div>
                <div className="font-bold text-[var(--accent)]">{getTicketId(comparisonDiff.before)}</div>
                <div className="text-[var(--text)] font-semibold">{getModeloEquipo(comparisonDiff.before)}</div>
                <div className="text-[var(--text-sec)]">{t("compare.healthScore")}: <strong>{comparisonDiff.scA}/100</strong></div>
                <div className="text-[var(--text-dim)] truncate">CPU: {comparisonDiff.before.cpu || "N/D"}</div>
                <div className="text-[var(--text-dim)] truncate">RAM: {comparisonDiff.before.ram || "N/D"}</div>
              </div>

              <div className="col-span-2 p-3 rounded-lg bg-[var(--card)] border border-[var(--border)] flex flex-col items-center justify-center text-center">
                <div className="text-[10px] uppercase tracking-wider text-[var(--text-dim)]">{t("vis.tkDeltaH")}</div>
                <div
                  className={`text-[20px] font-extrabold mt-1 ${
                    comparisonDiff.delta > 0
                      ? "text-[var(--ok)]"
                      : comparisonDiff.delta < 0
                      ? "text-[var(--err)]"
                      : "text-[var(--text-sec)]"
                  }`}
                >
                  {comparisonDiff.delta > 0 ? `+${comparisonDiff.delta}` : comparisonDiff.delta}
                </div>
                <div className="text-[10px] text-[var(--text-dim)]">{t("vis.tkPtsH")}</div>
              </div>

              <div className="col-span-5 p-3 rounded-lg bg-[var(--card)] border border-[var(--border)] space-y-1">
                <div className="text-[10px] uppercase tracking-wider text-[var(--text-dim)]">{t("vis.tkAfter")} · {getFechaFmt(comparisonDiff.after) || "—"}</div>
                <div className="font-bold text-[var(--accent)]">{getTicketId(comparisonDiff.after)}</div>
                <div className="text-[var(--text)] font-semibold">{getModeloEquipo(comparisonDiff.after)}</div>
                <div className="text-[var(--text-sec)]">{t("compare.healthScore")}: <strong>{comparisonDiff.scB}/100</strong></div>
                <div className="text-[var(--text-dim)] truncate">CPU: {comparisonDiff.after.cpu || "N/D"}</div>
                <div className="text-[var(--text-dim)] truncate">RAM: {comparisonDiff.after.ram || "N/D"}</div>
              </div>
            </div>

            <div className="grid grid-cols-3 gap-2.5 text-[11.5px]">
              <div className="p-2.5 rounded-lg bg-[var(--card)] border border-[var(--border)]">
                <div className="font-semibold text-[var(--text)] mb-1">HW ({comparisonDiff.hwDiffs.length})</div>
                {comparisonDiff.hwDiffs.length === 0 ? (
                  <div className="text-[var(--text-dim)]">{t("vis.tkNoHw")}</div>
                ) : (
                  comparisonDiff.hwDiffs.map((d, i) => (
                    <div key={i} className="text-[var(--text-sec)] truncate">
                      <strong>{d.label}:</strong> {d.before} → {d.after}
                    </div>
                  ))
                )}
              </div>
              <div className="p-2.5 rounded-lg bg-[var(--card)] border border-[var(--border)]">
                <div className="font-semibold text-[var(--ok)] mb-1">{t("vis.tkRes", { n: comparisonDiff.resolved.length })}</div>
                {comparisonDiff.resolved.length === 0 ? (
                  <div className="text-[var(--text-dim)]">{t("vis.tkNoRes")}</div>
                ) : (
                  comparisonDiff.resolved.map((x, i) => (
                    <div key={i} className="text-[var(--ok)] truncate">✓ {x}</div>
                  ))
                )}
              </div>
              <div className="p-2.5 rounded-lg bg-[var(--card)] border border-[var(--border)]">
                <div className="font-semibold text-[var(--warn)] mb-1">{t("vis.tkAdd", { n: comparisonDiff.added.length })}</div>
                {comparisonDiff.added.length === 0 ? (
                  <div className="text-[var(--text-dim)]">{t("vis.tkNoAdd")}</div>
                ) : (
                  comparisonDiff.added.map((x, i) => (
                    <div key={i} className="text-[var(--warn)] truncate">⚠ {x}</div>
                  ))
                )}
              </div>
            </div>
          </div>
        )}

        {/* Listado agrupado de tickets */}
        {loading ? (
          <SkeletonPanel rows={4} />
        ) : filtered.length === 0 ? (
          <div className="p-8 text-center text-[12.5px] text-[var(--text-dim)] rounded-xl bg-[var(--surface)] border border-[var(--border)]">
            {tickets.length === 0 ? t("vis.tkEmptyNo") : t("vis.tkEmptyFl")}
          </div>
        ) : (
          <div className="space-y-3.5 max-h-[430px] overflow-y-auto pr-1">
            {grouped.map((grp, gIdx) => (
              <div key={grp.key || gIdx} className="space-y-2">
                {grp.label && (
                  <div className="flex items-center justify-between px-1">
                    <span className="text-[12px] font-bold text-[var(--accent)]">
                      {grp.label} <span className="text-[var(--text-dim)] font-normal">({grp.items.length})</span>
                    </span>
                  </div>
                )}

                {grp.items.map((t, idx) => {
                  const tid = getTicketId(t);
                  const tipo = inferTipoEquipo(t);
                  const modelo = getModeloEquipo(t);
                  const evento = t.tipo_evento || t.specs_json?.tipo_evento || t.categoria || "Diagnóstico";
                  const score = Number(t.health_score ?? 100);
                  const errs = getErrores(t);
                  const fechaFmt = getFechaFmt(t);
                  const diagTxt = String(t.diagnostico || "").trim();
                  const isCmp = compare.some((x) => getTicketId(x) === tid);

                  const borderTone =
                    score < 55
                      ? "border-[var(--err)]/55"
                      : score < 80 || errs.length > 0
                      ? "border-[var(--warn)]/50"
                      : "border-[var(--border)]";

                  const scoreTone = score < 55 ? "err" : score < 80 ? "warn" : "ok";
                  const TipoIcon = tipo === "Laptop" ? Laptop : tipo === "Teléfono" ? Smartphone : Monitor;

                  return (
                    <div
                      key={`${tid}-${idx}`}
                      className={`p-3 rounded-xl bg-[var(--surface)] border ${borderTone} flex items-center justify-between gap-3 hover:border-[var(--accent)]/50 transition-colors`}
                    >
                      <div className="min-w-0 space-y-1">
                        <div className="flex items-center gap-1.5 flex-wrap">
                          <Badge tone="info">{evento}</Badge>
                          <span className="font-mono-tabular font-bold text-[12.5px] text-[var(--accent)]">
                            {tid}
                          </span>
                          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-[var(--card)] border border-[var(--border)] text-[10.5px] text-[var(--text-sec)]">
                            <TipoIcon className="w-3 h-3" /> {tipo}
                          </span>
                          <Badge tone={scoreTone}>Salud {score}/100</Badge>
                          {errs.length > 0 && (
                            <Badge tone="warn">
                              <AlertTriangle className="w-3 h-3 inline mr-0.5" /> {errs.length} alerta(s)
                            </Badge>
                          )}
                          {fechaFmt && (
                            <span className="text-[11px] font-mono-tabular text-[var(--text-dim)] ml-1">
                              {fechaFmt}
                            </span>
                          )}
                        </div>
                        <div className="text-[12px] text-[var(--text-sec)] truncate">
                          <strong className="text-[var(--text)]">{modelo}</strong>
                          {diagTxt ? ` — ${diagTxt}` : t.cpu ? ` — ${t.cpu}` : ""}
                        </div>
                      </div>

                      <div className="flex items-center gap-1.5 shrink-0">
                        <Button size="xs" variant={isCmp ? "accent" : "surface"} onClick={() => toggleCompare(t)}>
                          <Scale className="w-3 h-3" /> {isCmp ? "✓" : t("tickets.compare")}
                        </Button>
                        <Button size="xs" variant="surface" onClick={() => onOpenTwin3D(tid)}>
                          <Box className="w-3 h-3" /> 3D
                        </Button>
                        <Button
                          size="xs"
                          variant="primary"
                          onClick={async () => {
                            const r = await callApi("export_ticket_printable_html", t, includeShareInPdf);
                            pushToast(
                              r?.ok
                                ? `Reporte PDF/HTML (${r.ticket_id}) con QR abierto en tu navegador.`
                                : r?.error || "Error al exportar.",
                              r?.ok ? "ok" : "err"
                            );
                          }}
                        >
                          <FileText className="w-3 h-3" /> PDF/QR
                        </Button>
                        <Button
                          size="xs"
                          variant="ghost"
                          title="Rotar share token 72 h"
                          onClick={async () => {
                            const r = await callApi("rotate_ticket_share_token", tid);
                            pushToast(
                              r?.ok ? `Share token rotado para ${tid} (72 h).` : r?.error || "Error",
                              r?.ok ? "ok" : "warn"
                            );
                          }}
                        >
                          <KeyRound className="w-3 h-3" />
                        </Button>
                      </div>
                    </div>
                  );
                })}
              </div>
            ))}
          </div>
        )}
      </Card>

      {alerts.length > 0 && (
        <Card>
          <SectionHeading title={t("vis.tkHoney")} badge={<Badge tone="warn">{alerts.length}</Badge>} />
          <div className="space-y-1.5 max-h-[140px] overflow-y-auto text-[11.5px] font-mono-tabular text-[var(--text-sec)]">
            {alerts.map((a, i) => (
              <div key={i} className="flex items-center gap-2 p-2 rounded bg-[var(--warn-soft)] border border-[var(--warn)]/25">
                <ShieldAlert className="w-3.5 h-3.5 text-[var(--warn)] shrink-0" />
                <span className="truncate">
                  {a.id_ticket || a.tipo || "HONEY"} · {a.sugerencia || a.detalle || JSON.stringify(a)}
                </span>
              </div>
            ))}
          </div>
        </Card>
      )}
    </div>
  );
}

// ── 4. MI CUENTA, PERFIL VIVO, TIENDA Y ESTILOS DE SO (S/ 10.00) ─────────────

export function AccountStoreView({
  boot,
  user,
  activeTheme,
  previewTheme = null,
  onPreviewOsTheme,
  initialTab = "Estilo de SO",
  onUserChange,
  onThemeChange,
  onLoggedOut,
  onOpenLegal,
  pushToast,
}) {
  const { t, localeMeta, locales, colorMode, setColorMode } = useI18n();
  const tabsList = [
    "Perfil y Foto",
    "Configuración General",
    "Perfil Vivo y Tienda",
    "Estilo de SO",
    "Equipos Confiables",
    "Cambiar Contraseña",
    "Eliminar Cuenta",
  ];
  const [tab, setTab] = useState(tabsList.includes(initialTab) ? initialTab : "Estilo de SO");
  const [store, setStore] = useState({ catalog: [], owned_items: user?.owned_items || [], plan_tier: "free" });
  const [devices, setDevices] = useState([]);
  const [loadingStore, setLoadingStore] = useState(false);
  const [storeCategory, setStoreCategory] = useState("all");
  const [previewCosmetic, setPreviewCosmetic] = useState(null);
  const [osModalPreview, setOsModalPreview] = useState(null);

  // Living profile fields
  const [nick, setNick] = useState(user?.nickname || "");
  const [bio, setBio] = useState(user?.bio || "");
  const [opStatus, setOpStatus] = useState(user?.operator_status || "online");
  const [pubEnabled, setPubEnabled] = useState(Boolean(user?.public_profile_enabled));
  const [pubSlug, setPubSlug] = useState(user?.public_slug || "");
  const [voucher, setVoucher] = useState("");

  // Password & Delete OTP
  const [curPw, setCurPw] = useState("");
  const [newPw, setNewPw] = useState("");
  const [repPw, setRepPw] = useState("");
  const [pwChallenge, setPwChallenge] = useState("");
  const [pwCode, setPwCode] = useState("");

  const [delPw, setDelPw] = useState("");
  const [delConfirm, setDelConfirm] = useState("");
  const [delChallenge, setDelChallenge] = useState("");
  const [delCode, setDelCode] = useState("");

  useEffect(() => {
    if (initialTab && tabsList.includes(initialTab)) setTab(initialTab);
  }, [initialTab]);

  async function refreshStore() {
    setLoadingStore(true);
    const res = await callApi("account_get_store");
    setLoadingStore(false);
    if (res?.ok) {
      setStore(res);
      if (res.owned_items) onUserChange({ owned_items: res.owned_items, plan_tier: res.plan_tier });
    }
  }

  async function refreshDevices() {
    const res = await callApi("account_list_devices");
    if (res?.ok) setDevices(res.devices || res.dispositivos || []);
  }

  useEffect(() => {
    refreshStore();
    refreshDevices();
    callApi("account_get_profile").then((res) => {
      if (res?.ok && res.user) {
        onUserChange(res.user);
        setNick(res.user.nickname || "");
        setBio(res.user.bio || "");
        setOpStatus(res.user.operator_status || "online");
        setPubEnabled(Boolean(res.user.public_profile_enabled));
        setPubSlug(res.user.public_slug || "");
      }
    });
  }, []);

  const nativeOs = boot?.native_os || "windows";
  const ownedSet = useMemo(() => new Set(store.owned_items || user?.owned_items || []), [store.owned_items, user?.owned_items]);
  const priceLabel = boot?.os_price_label || "S/ 10.00";

  const osCatalogCards = [
    {
      key: "windows",
      itemId: "os_theme_windows",
      title: "Windows 11 · Fluent Hardware Workbench",
      desc: "Mica grafito profundo, foco Azul Hielo (#38bdf8), indicador lateral 3px y tipografía Segoe UI Variable + Cascadia Mono.",
      Icon: Monitor,
    },
    {
      key: "macos",
      itemId: "os_theme_macos",
      title: "macOS · Instruments & Studio Precision",
      desc: "Grafito neutro de estudio, semáforos de ventana, barra segmentada superior, Azul Acero (#64d2ff) y Verde Studio.",
      Icon: Laptop,
    },
    {
      key: "linux",
      itemId: "os_theme_linux",
      title: "Linux · GTK4 Libadwaita + Neoterminal",
      desc: "Carbón mate, HeaderBar Adwaita, Phosphor Teal (#14b8a6), atajos [1]–[7] visibles y bordes técnicos.",
      Icon: Terminal,
    },
  ];

  async function applyOsTheme(key) {
    const res = await callApi("account_set_os_theme", key);
    if (res?.ok) {
      onThemeChange(res.active_theme);
      pushToast(`Estilo aplicado: ${boot?.themes_meta?.[res.active_theme]?.display_name || res.active_theme}`, "ok");
    } else {
      pushToast(res?.error || `Requiere compra (${priceLabel}).`, "warn");
    }
  }

  async function buyItem(itemId, label) {
    const res = await callApi("account_buy_item", itemId);
    if (res?.ok) {
      pushToast(`Checkout Mercado Pago abierto (${label}). Paga con Tarjeta o Yape y luego pulsa 'Actualizar compras'.`, "ok");
    } else {
      pushToast(res?.error || res?.error_conexion || "No se pudo abrir el pago.", "err");
    }
  }

  return (
    <Card className="space-y-4">
      <div className="flex items-center justify-between gap-3 pb-3 border-b border-[var(--border)]">
        <div className="flex items-center gap-2.5">
          <h2 className="text-[15px] font-bold">{t("acc.title")}</h2>
          <Badge tone="info">DNI {user?.dni || "LOCAL"}</Badge>
          <Badge tone={store.plan_tier === "pro" ? "warn" : "neutral"}>
            PLAN {String(store.plan_tier || "free").toUpperCase()}
          </Badge>
        </div>
        <Button size="xs" variant="surface" onClick={onOpenLegal}>{t("common.legal")}</Button>
      </div>

      {/* Sub-pestañas */}
      <div className="flex flex-wrap gap-1.5 p-1 rounded-xl bg-[var(--surface)] border border-[var(--border)]">
        {tabsList.map((tabKey) => {
          const on = tab === tabKey;
          const TAB_LABEL_MAP = {
            "Perfil y Foto": t("acc.tabProfile"),
            "Configuración General": t("acc.tabGeneral"),
            "Perfil Vivo y Tienda": t("acc.tabStore"),
            "Estilo de SO": t("acc.tabOs"),
            "Equipos Confiables": t("acc.tabDevices"),
            "Cambiar Contraseña": t("acc.tabPwd"),
            "Eliminar Cuenta": t("acc.tabDel"),
          };
          return (
            <button
              key={tabKey}
              onClick={() => setTab(tabKey)}
              className={`btn-tactile px-3 py-1.5 rounded-lg text-[12px] font-medium cursor-pointer ${
                on
                  ? "bg-[var(--accent)] text-[#04121a] font-semibold"
                  : "text-[var(--text-sec)] hover:text-[var(--text)] hover:bg-white/[0.05]"
              }`}
            >
              {TAB_LABEL_MAP[tabKey] || tabKey}
            </button>
          );
        })}
      </div>

      {/* TAB: CONFIGURACIÓN GENERAL (IDIOMA + MODO CLARO / OSCURO) */}
      {tab === "Configuración General" && (
        <div className="space-y-4">
          <div>
            <h3 className="text-[14px] font-bold flex items-center gap-2 text-[var(--text)]">
              <Settings className="w-4 h-4 text-[var(--accent)]" /> {t("settings.generalTitle")}
            </h3>
            <p className="text-[12px] text-[var(--text-sec)] mt-0.5">{t("settings.generalSub")}</p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {/* Idioma de la aplicación */}
            <div className="p-4 rounded-xl bg-[var(--surface)] border border-[var(--border-strong)] space-y-3">
              <div className="flex items-start justify-between gap-2">
                <div className="flex items-center gap-2.5">
                  <div className="w-9 h-9 rounded-xl bg-[var(--accent-soft)] border border-[var(--accent)]/30 flex items-center justify-center shrink-0">
                    <Globe className="w-4 h-4 text-[var(--accent)]" />
                  </div>
                  <div>
                    <div className="text-[13px] font-semibold text-[var(--text)]">{t("lang.selectTitle")}</div>
                    <div className="text-[11.5px] text-[var(--text-dim)]">
                      {t("lang.countLabel", { count: locales.length })}
                    </div>
                  </div>
                </div>
              </div>

              <div className="flex items-center justify-between gap-3 pt-1">
                <div className="text-[12.5px] text-[var(--text-sec)] truncate">
                  <span className="me-1.5">{localeMeta.flag}</span>
                  <strong className="text-[var(--text)]">{localeMeta.native}</strong>
                  <span className="text-[var(--text-dim)]"> ({localeMeta.code})</span>
                </div>
                <LanguageSelector labelText={t("settings.changeLangBtn")} />
              </div>
            </div>

            {/* Apariencia: Modo Oscuro / Modo Claro */}
            <div className="p-4 rounded-xl bg-[var(--surface)] border border-[var(--border-strong)] space-y-3">
              <div className="flex items-center gap-2.5">
                <div className="w-9 h-9 rounded-xl bg-[var(--accent-soft)] border border-[var(--accent)]/30 flex items-center justify-center shrink-0">
                  {colorMode === "light" ? (
                    <Sun className="w-4 h-4 text-[var(--warn)]" />
                  ) : (
                    <Moon className="w-4 h-4 text-[var(--accent)]" />
                  )}
                </div>
                <div>
                  <div className="text-[13px] font-semibold text-[var(--text)]">{t("settings.appearance")}</div>
                  <div className="text-[11.5px] text-[var(--text-dim)]">{t("settings.appearanceSub")}</div>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-2 pt-1">
                <button
                  type="button"
                  onClick={() => setColorMode("dark")}
                  className={`btn-tactile flex items-center justify-center gap-2 h-9 rounded-lg border text-[12px] font-semibold cursor-pointer ${
                    colorMode === "dark"
                      ? "bg-[var(--accent)] text-[#04121a] border-[var(--accent)]"
                      : "bg-[var(--card)] text-[var(--text-sec)] border-[var(--border-strong)] hover:text-[var(--text)]"
                  }`}
                >
                  <Moon className="w-3.5 h-3.5" /> {t("settings.darkMode")}
                </button>
                <button
                  type="button"
                  onClick={() => setColorMode("light")}
                  className={`btn-tactile flex items-center justify-center gap-2 h-9 rounded-lg border text-[12px] font-semibold cursor-pointer ${
                    colorMode === "light"
                      ? "bg-[var(--accent)] text-white border-[var(--accent)]"
                      : "bg-[var(--card)] text-[var(--text-sec)] border-[var(--border-strong)] hover:text-[var(--text)]"
                  }`}
                >
                  <Sun className="w-3.5 h-3.5" /> {t("settings.lightMode")}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* TAB: ESTILO DE SO (NATIVO GRATIS · OTROS SO S/ 10.00 + VISTA PREVIA INTERACTIVA) */}
      {tab === "Estilo de SO" && (
        <div className="space-y-4">
          <div className="flex items-start justify-between gap-4">
            <div>
              <div className="text-[11px] font-bold text-[var(--accent)] tracking-wide">
                {t("acc.osHead", { price: priceLabel })}
              </div>
              <p className="text-[12px] text-[var(--text-sec)] mt-1">
                {t("acc.osDesc", { os: nativeOs.toUpperCase(), price: priceLabel })}
              </p>
            </div>
            <Button size="xs" variant="surface" onClick={refreshStore} disabled={loadingStore}>
              <RefreshCw className={`w-3.5 h-3.5 ${loadingStore ? "animate-spin" : ""}`} /> {t("acc.updPurchases")}
            </Button>
          </div>

          <div className="grid grid-cols-3 gap-3.5">
            {osCatalogCards.map(({ key, itemId, title, desc, Icon }) => {
              const isNative = key === nativeOs;
              const unlocked = isNative || ownedSet.has(itemId);
              const isActive = activeTheme === key;
              const isPreviewing = previewTheme?.osKey === key;
              return (
                <div
                  key={key}
                  className="p-3.5 rounded-2xl bg-[var(--surface)] border flex flex-col justify-between gap-3 transition-all"
                  style={{
                    borderColor: isPreviewing ? "var(--warn)" : isActive ? "var(--accent)" : "var(--border)",
                  }}
                >
                  <div className="space-y-2.5">
                    {/* Miniatura realista del escritorio para ese SO */}
                    <div className="relative group">
                      <OsMiniDesktopPreview osKey={key} />
                      <button
                        type="button"
                        onClick={() => setOsModalPreview({ key, itemId, title, desc, unlocked, isActive })}
                        title={t("acc.expandPrev")}
                        className="absolute bottom-2 right-2 px-2 py-1 rounded-md bg-black/70 hover:bg-black/90 border border-white/15 text-[10px] font-semibold text-white flex items-center gap-1 opacity-0 group-hover:opacity-100 transition-opacity cursor-pointer"
                      >
                        <Maximize2 className="w-3 h-3" /> {t("acc.expandPrev")}
                      </button>
                    </div>

                    <div className="space-y-1">
                      <div className="flex items-center justify-between gap-1.5 flex-wrap">
                        <span className="font-bold text-[13px] flex items-center gap-1.5">
                          <Icon className="w-3.5 h-3.5 text-[var(--accent)] shrink-0" />
                          {title.split("·")[0].trim()}
                        </span>
                        {isNative ? (
                          <Badge tone="ok">{t("acc.nativeFree")}</Badge>
                        ) : unlocked ? (
                          <Badge tone="info">{t("acc.purchased")}</Badge>
                        ) : (
                          <Badge tone="warn">{priceLabel}</Badge>
                        )}
                      </div>
                      <p className="text-[11.5px] text-[var(--text-sec)] leading-snug">{desc}</p>
                    </div>
                  </div>

                  <div className="flex flex-col gap-1.5 pt-2 border-t border-[var(--border)]">
                    {!isActive && onPreviewOsTheme && (
                      <Button
                        variant={isPreviewing ? "warn" : "surface"}
                        size="xs"
                        className="w-full"
                        onClick={() => {
                          if (isPreviewing) {
                            onPreviewOsTheme(null);
                          } else {
                            onPreviewOsTheme(key);
                            pushToast(t("header.previewText", { name: title }), "info");
                          }
                        }}
                      >
                        <Eye className="w-3.5 h-3.5" />
                        {isPreviewing ? t("acc.exitTry", { sec: previewTheme.secondsLeft }) : t("acc.try15s")}
                      </Button>
                    )}

                    {isActive ? (
                      <div className="w-full py-1.5 rounded-lg bg-[var(--ok-soft)] border border-[var(--ok)]/35 text-center text-[11.5px] font-bold text-[var(--ok)]">
                        ✓ {t("acc.activeStyle")}
                      </div>
                    ) : unlocked ? (
                      <Button variant="primary" size="sm" className="w-full" onClick={() => applyOsTheme(key)}>
                        <Check className="w-3.5 h-3.5" /> {t("acc.applyStyle")}
                      </Button>
                    ) : (
                      <Button variant="warn" size="sm" className="w-full" onClick={() => buyItem(itemId, title)}>
                        <Lock className="w-3.5 h-3.5" /> {t("header.buy", { price: priceLabel })}
                      </Button>
                    )}
                  </div>
                </div>
              );
            })}
          </div>

          {/* Modal ampliado de vista previa de estilo de SO */}
          <Modal
            open={Boolean(osModalPreview)}
            title={osModalPreview ? osModalPreview.title : ""}
            badge={osModalPreview && <Badge tone={osModalPreview.unlocked ? "ok" : "warn"}>{osModalPreview.unlocked ? t("acc.unlockedB") : priceLabel}</Badge>}
            onClose={() => setOsModalPreview(null)}
            maxWidth="max-w-2xl"
          >
            {osModalPreview && (
              <div className="space-y-4">
                <OsMiniDesktopPreview osKey={osModalPreview.key} large />
                <p className="text-[12.5px] text-[var(--text-sec)]">{osModalPreview.desc}</p>
                <div className="flex justify-end gap-2">
                  {!osModalPreview.isActive && onPreviewOsTheme && (
                    <Button
                      size="sm"
                      variant="accent"
                      onClick={() => {
                        onPreviewOsTheme(osModalPreview.key);
                        setOsModalPreview(null);
                      }}
                    >
                      <Eye className="w-3.5 h-3.5" /> {t("acc.try15s")}
                    </Button>
                  )}
                  {!osModalPreview.unlocked ? (
                    <Button
                      size="sm"
                      variant="warn"
                      onClick={() => {
                        buyItem(osModalPreview.itemId, osModalPreview.title);
                        setOsModalPreview(null);
                      }}
                    >
                      <CreditCard className="w-3.5 h-3.5" /> {t("header.buy", { price: priceLabel })}
                    </Button>
                  ) : !osModalPreview.isActive ? (
                    <Button
                      size="sm"
                      variant="primary"
                      onClick={() => {
                        applyOsTheme(osModalPreview.key);
                        setOsModalPreview(null);
                      }}
                    >
                      <Check className="w-3.5 h-3.5" /> {t("acc.applyStyle")}
                    </Button>
                  ) : null}
                </div>
              </div>
            )}
          </Modal>
        </div>
      )}

      {/* TAB: PERFIL Y FOTO (TARJETA UNIFICADA ESTILO DISCORD) */}
      {tab === "Perfil y Foto" && (
        <div className="grid grid-cols-12 gap-5 items-start">
          <div className="col-span-7">
            <DiscordProfileCard
              user={user}
              planTier={store.plan_tier}
              editable
              onUploadAvatar={async () => {
                const r = await callApi("account_pick_and_upload_avatar");
                if (r?.ok) { onUserChange({ avatar_data: r.avatar_data }); pushToast("Avatar actualizado.", "ok"); }
                else if (!r?.cancelled) pushToast(r?.error || "Error subiendo avatar.", "err");
              }}
              onRemoveAvatar={async () => {
                const r = await callApi("account_remove_avatar");
                if (r?.ok) { onUserChange({ avatar_data: null }); pushToast("Avatar eliminado.", "info"); }
              }}
              onUploadBanner={async () => {
                const r = await callApi("account_pick_and_upload_banner");
                if (r?.ok) { onUserChange({ banner_data: r.banner_data }); pushToast("Portada actualizada.", "ok"); }
                else if (!r?.cancelled) pushToast(r?.error || "Error subiendo portada.", "err");
              }}
              onRemoveBanner={async () => {
                const r = await callApi("account_remove_banner");
                if (r?.ok) { onUserChange({ banner_data: null }); pushToast("Portada eliminada.", "info"); }
              }}
            />
          </div>

          <div className="col-span-5 p-4 rounded-2xl bg-[var(--surface)] border border-[var(--border)] space-y-3">
            <div className="text-[12px] font-bold uppercase tracking-wider text-[var(--accent)]">
              {t("acc.idSummary")}
            </div>
            <div className="divide-y divide-[var(--border)]/50">
              <DataRow label={t("acc.operator")} value={user?.nickname || t("acc.operator")} />
              <DataRow label="DNI" value={user?.dni || "LOCAL"} />
              <DataRow label={t("acc.email")} value={user?.correo || "N/D"} />
              <DataRow label={t("acc.plan")} value={store.plan_tier === "pro" ? t("acc.planPro") : t("acc.planStd")} badge={<Badge tone={store.plan_tier === "pro" ? "warn" : "info"}>{store.plan_tier === "pro" ? "PRO" : "FREE"}</Badge>} />
              <DataRow label={t("acc.linkedDev")} value={String(devices.length)} />
              <DataRow label={t("acc.cosmetics")} value={t("acc.unlockedN", { n: ownedSet.size })} />
            </div>
            <div className="pt-2 flex gap-2">
              <Button size="sm" variant="accent" className="flex-1" onClick={() => setTab("Perfil Vivo y Tienda")}>
                <Sparkles className="w-3.5 h-3.5" /> {t("acc.custStore")}
              </Button>
            </div>
          </div>
        </div>
      )}

      {/* TAB: PERFIL VIVO Y TIENDA (CON VISTA PREVIA EN VIVO EN TARJETA DISCORD + MINIATURAS) */}
      {tab === "Perfil Vivo y Tienda" && (
        <div className="grid grid-cols-12 gap-4 items-start">
          <div className="col-span-5 space-y-3">
            {/* Tarjeta Discord en vivo que refleja al instante cualquier accesorio probado */}
            <DiscordProfileCard
              user={{ ...user, nickname: nick || user?.nickname, bio, operator_status: opStatus, public_slug: pubSlug }}
              planTier={store.plan_tier}
              previewItem={previewCosmetic}
              onClearPreview={() => setPreviewCosmetic(null)}
              onBuyPreview={(it) => buyItem(it.item_id, it.nombre || it.name || it.item_id)}
            />

            <div className="p-3.5 rounded-xl bg-[var(--surface)] border border-[var(--border)] space-y-2.5">
              <div className="font-semibold text-[12.5px] flex items-center gap-1.5">
                <Sparkles className="w-3.5 h-3.5 text-[var(--accent)]" /> {t("acc.editLive")}
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="block text-[10.5px] text-[var(--text-dim)] mb-1">{t("acc.aliasLbl")}</label>
                  <input value={nick} onChange={(e) => setNick(e.target.value)} className="w-full h-8 px-2.5 rounded-lg bg-[var(--card)] border border-[var(--border-strong)] text-[12px]" />
                </div>
                <div>
                  <label className="block text-[10.5px] text-[var(--text-dim)] mb-1">{t("acc.statusLbl")}</label>
                  <select value={opStatus} onChange={(e) => setOpStatus(e.target.value)} className="w-full h-8 px-2 rounded-lg bg-[var(--card)] border border-[var(--border-strong)] text-[12px]">
                    <option value="online">{t("acc.stOnline")}</option>
                    <option value="available">{t("common.online")}</option>
                    <option value="diagnosing">{t("acc.stDiag")}</option>
                    <option value="lab">Lab</option>
                    <option value="busy">Busy</option>
                  </select>
                </div>
              </div>
              <div>
                <label className="block text-[10.5px] text-[var(--text-dim)] mb-1">{t("acc.bioLbl")}</label>
                <input value={bio} onChange={(e) => setBio(e.target.value)} placeholder={t("acc.bioPh")} className="w-full h-8 px-2.5 rounded-lg bg-[var(--card)] border border-[var(--border-strong)] text-[12px]" />
              </div>
              <label className="flex items-center gap-2 text-[11.5px] text-[var(--text-sec)] cursor-pointer">
                <input
                  type="checkbox"
                  checked={pubEnabled}
                  onChange={(e) => setPubEnabled(e.target.checked)}
                  className="accent-[var(--accent)]"
                />
                <span>{t("acc.enablePub")}</span>
              </label>
              {pubEnabled && (
                <input
                  value={pubSlug}
                  onChange={(e) => setPubSlug(e.target.value)}
                  placeholder="slug-publico"
                  className="w-full h-8 px-2.5 rounded-lg bg-[var(--card)] border border-[var(--border-strong)] text-[12px] font-mono-tabular"
                />
              )}
              <Button size="sm" variant="primary" className="w-full" onClick={async () => {
                const payload = {
                  nickname: nick,
                  bio,
                  operator_status: opStatus,
                  public_profile_enabled: pubEnabled,
                  public_slug: pubSlug.trim() || undefined,
                };
                const r = await callApi("account_update_living_profile", payload);
                if (r?.ok) { onUserChange(payload); pushToast(t("common.save") + " ✔", "ok"); }
                else pushToast(r?.error || t("win.sendErr"), "err");
              }}>
                {t("acc.saveLive")}
              </Button>

              <div className="pt-2.5 border-t border-[var(--border)] space-y-1.5">
                <div className="text-[10.5px] font-semibold text-[var(--text-dim)] flex items-center gap-1">
                  <Gift className="w-3.5 h-3.5" /> {t("acc.voucherT")}
                </div>
                <div className="flex gap-2">
                  <input value={voucher} onChange={(e) => setVoucher(e.target.value)} placeholder="IND-XXXX-XXXX" className="flex-1 h-8 px-2.5 rounded-lg bg-[var(--card)] border border-[var(--border-strong)] text-[12px] font-mono-tabular" />
                  <Button size="xs" variant="accent" onClick={async () => {
                    const r = await callApi("account_redeem_voucher", voucher);
                    if (r?.ok) { setVoucher(""); refreshStore(); pushToast("✔", "ok"); }
                    else pushToast(r?.error || t("win.sendErr"), "err");
                  }}>
                    {t("acc.redeemBtn")}
                  </Button>
                </div>
              </div>
            </div>
          </div>

          <div className="col-span-7 p-4 rounded-xl bg-[var(--surface)] border border-[var(--border)] space-y-3">
            <div className="flex items-center justify-between gap-2 flex-wrap">
              <div>
                <div className="font-semibold text-[13.5px]">{t("acc.storeTitle", { count: (store.catalog || []).length })}</div>
                <div className="text-[11px] text-[var(--text-dim)]">
                  {t("acc.storeSub")}
                </div>
              </div>
              <Button size="xs" variant="surface" onClick={refreshStore}>
                <RefreshCw className={`w-3.5 h-3.5 ${loadingStore ? "animate-spin" : ""}`} /> {t("common.refresh")}
              </Button>
            </div>

            {/* Filtros por categoría de cosmético */}
            <div className="flex flex-wrap gap-1.5">
              {[
                ["all", t("acc.catAll")],
                ["frame", t("acc.catFrames")],
                ["overlay", t("acc.catOverlays")],
                ["theme", t("acc.catThemes")],
                ["badge", t("acc.catBadges")],
                ["pro_pass", "PRO"],
              ].map(([catId, lbl]) => (
                <button
                  key={catId}
                  type="button"
                  onClick={() => setStoreCategory(catId)}
                  className={`px-2.5 py-1 rounded-full text-[11px] font-medium border cursor-pointer transition-colors ${
                    storeCategory === catId
                      ? "bg-[var(--accent-soft)] text-[var(--accent)] border-[var(--accent)]/45"
                      : "bg-[var(--card)] text-[var(--text-sec)] border-[var(--border)] hover:text-[var(--text)]"
                  }`}
                >
                  {lbl}
                </button>
              ))}
            </div>

            <div className="space-y-2 max-h-[540px] overflow-y-auto pr-1">
              {(store.catalog || [])
                .filter((it) => storeCategory === "all" || String(it.category || "").toLowerCase() === storeCategory)
                .map((it, idx) => {
                  const iid = it.item_id;
                  const cat = String(it.category || "").toLowerCase();
                  const priceC = Number(it.price_cents || 0);
                  const isOsPack = iid.startsWith("os_theme_");
                  const osKey = isOsPack ? iid.replace("os_theme_", "") : "";
                  const isFree = priceC <= 0 || iid === `os_theme_${nativeOs}`;
                  const isOwned = isFree || ownedSet.has(iid);
                  const isPreviewing = isOsPack
                    ? previewTheme?.osKey === osKey
                    : previewCosmetic?.item_id === iid;
                  const isEquipped =
                    (cat === "frame" && user?.equipped_frame === iid) ||
                    (cat === "overlay" && user?.equipped_overlay === iid) ||
                    (cat === "theme" && !isOsPack && user?.equipped_theme === iid) ||
                    (cat === "badge" && user?.equipped_badge === iid) ||
                    (isOsPack && activeTheme === osKey);

                  const rarityColors = {
                    legendary: "text-amber-300",
                    epic: "text-purple-300",
                    rare: "text-sky-300",
                  };

                  return (
                    <div
                      key={`${iid}-${idx}`}
                      className="p-2.5 rounded-xl bg-[var(--card)] border flex items-center justify-between gap-3 transition-colors"
                      style={{
                        borderColor: isPreviewing ? "var(--accent)" : isEquipped ? "var(--ok)" : "var(--border)",
                      }}
                    >
                      <div className="flex items-center gap-3 min-w-0">
                        <CosmeticThumbnail item={it} userAvatar={user?.avatar_data} />
                        <div className="min-w-0">
                          <div className="flex items-center gap-1.5 flex-wrap">
                            <span className="text-[12.5px] font-semibold truncate">
                              {it.nombre || it.name || iid}
                            </span>
                            {it.rarity && it.rarity !== "common" && (
                              <span className={`text-[10px] font-bold uppercase ${rarityColors[it.rarity] || "text-[var(--text-dim)]"}`}>
                                {it.rarity}
                              </span>
                            )}
                          </div>
                          <div className="text-[11px] text-[var(--text-dim)] line-clamp-1">
                            {it.descripcion || it.description || ""}
                          </div>
                        </div>
                      </div>

                      <div className="flex items-center gap-1.5 shrink-0">
                        {/* Botón Probar / Vista previa en vivo */}
                        <Button
                          size="xs"
                          variant={isPreviewing ? "accent" : "surface"}
                          title="Previsualizar en vivo"
                          onClick={() => {
                            if (isOsPack && onPreviewOsTheme) {
                              onPreviewOsTheme(isPreviewing ? null : osKey);
                              if (!isPreviewing) pushToast(`Probando ${it.nombre || osKey} durante 15 s.`, "info");
                            } else {
                              setPreviewCosmetic((prev) => (prev?.item_id === iid ? null : it));
                            }
                          }}
                        >
                          <Eye className="w-3 h-3" /> {isPreviewing ? t("acc.untryBtn") : t("acc.tryBtn")}
                        </Button>

                        {isEquipped ? (
                          <Badge tone="ok">{t("win.active")}</Badge>
                        ) : isOwned ? (
                          isOsPack ? (
                            <Button size="xs" variant="primary" onClick={() => applyOsTheme(osKey)}>
                              {t("win.apply")}
                            </Button>
                          ) : ["frame", "overlay", "theme", "badge"].includes(cat) ? (
                            <Button
                              size="xs"
                              variant="primary"
                              onClick={async () => {
                                const field = `equipped_${cat}`;
                                const r = await callApi("account_update_living_profile", { [field]: iid });
                                if (r?.ok) {
                                  onUserChange({ [field]: iid });
                                  setPreviewCosmetic(null);
                                  pushToast(`${it.nombre || it.name || iid} ✔`, "ok");
                                } else {
                                  pushToast(r?.error || t("win.sendErr"), "err");
                                }
                              }}
                            >
                              {t("win.apply")}
                            </Button>
                          ) : (
                            <Badge tone="ok">{t("acc.unlockedB")}</Badge>
                          )
                        ) : (
                          <Button size="xs" variant="warn" onClick={() => buyItem(iid, it.nombre || it.name || iid)}>
                            <CreditCard className="w-3 h-3" /> S/ {(priceC / 100).toFixed(2)}
                          </Button>
                        )}
                      </div>
                    </div>
                  );
                })}
            </div>
          </div>
        </div>
      )}

      {/* TAB: EQUIPOS CONFIABLES */}
      {tab === "Equipos Confiables" && (
        <div className="space-y-2.5">
          <div className="flex justify-between items-center">
            <span className="text-[12.5px] text-[var(--text-sec)]">{t("acc.devDesc")}</span>
            <Button size="xs" variant="surface" onClick={refreshDevices}>
              <RefreshCw className="w-3.5 h-3.5" /> {t("common.refresh")}
            </Button>
          </div>
          {devices.length === 0 ? (
            <div className="p-6 text-center text-[12px] text-[var(--text-dim)] rounded-xl bg-[var(--surface)] border border-[var(--border)]">
              {t("acc.noDev")}
            </div>
          ) : (
            devices.map((d, idx) => {
              const plat = String(d.plataforma || "desktop").toLowerCase();
              const usoRaw = String(d.ultimo_uso || d.last_seen_at || d.updated_at || "");
              const usoFmt = usoRaw.length >= 16 ? usoRaw.slice(0, 16).replace("T", " ") : usoRaw || "—";
              const esActual = Boolean(d.is_current);
              const sesAct = Boolean(d.sesion_activa);
              return (
                <div
                  key={idx}
                  className="p-3 rounded-xl bg-[var(--surface)] border flex items-center justify-between gap-3"
                  style={{ borderColor: esActual ? "var(--accent)" : "var(--border)" }}
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="font-semibold text-[12.5px]">{d.device_label || d.label || t("nav.scanner")}</span>
                      {esActual && <Badge tone="ok">{t("acc.thisDev")}</Badge>}
                      {!esActual && sesAct && <Badge tone="info">{t("acc.actSess")}</Badge>}
                    </div>
                    <div className="text-[11px] text-[var(--text-dim)] font-mono-tabular mt-0.5">
                      {plat.toUpperCase()} · UTC: {usoFmt}
                    </div>
                  </div>
                  <Button
                    size="xs"
                    variant={esActual ? "warn" : "danger"}
                    onClick={async () => {
                      const r = await callApi("account_revoke_device", d.id || d.device_id);
                      if (r?.ok) {
                        if (r.revoked_current) {
                          pushToast(t("auth.logoutMsg"), "warn");
                          onLoggedOut();
                          return;
                        }
                        refreshDevices();
                        pushToast("✔", "ok");
                      } else {
                        pushToast(r?.error || t("win.sendErr"), "err");
                      }
                    }}
                  >
                    {t("acc.rmAccess")}
                  </Button>
                </div>
              );
            })
          )}
        </div>
      )}

      {/* TAB: CAMBIAR CONTRASEÑA */}
      {tab === "Cambiar Contraseña" && (
        <div className="max-w-md space-y-3">
          <input type="password" value={curPw} onChange={(e) => setCurPw(e.target.value)} placeholder={t("auth.pwdLabel")} className="w-full h-9 px-3 rounded-lg bg-[var(--surface)] border border-[var(--border-strong)]" />
          <input type="password" value={newPw} onChange={(e) => setNewPw(e.target.value)} placeholder={t("auth.pwdMinLabel")} className="w-full h-9 px-3 rounded-lg bg-[var(--surface)] border border-[var(--border-strong)]" />
          <input type="password" value={repPw} onChange={(e) => setRepPw(e.target.value)} placeholder={t("auth.repPwdLabel")} className="w-full h-9 px-3 rounded-lg bg-[var(--surface)] border border-[var(--border-strong)]" />
          <Button size="sm" variant="accent" onClick={async () => {
            if (newPw.length < 8) {
              pushToast(t("auth.errPwdLen"), "warn");
              return;
            }
            if (newPw !== repPw) {
              pushToast(t("auth.errPwdMismatch"), "warn");
              return;
            }
            const r = await callApi("account_change_password_init", curPw, newPw);
            if (r?.challenge_id) { setPwChallenge(r.challenge_id); pushToast(t("auth.otpSentTo", { email: user?.correo || "" }), "info"); }
            else pushToast(r?.error || t("win.sendErr"), "err");
          }}>
            {t("acc.pwdStep1")}
          </Button>
          {pwChallenge && (
            <div className="flex gap-2 pt-2">
              <input value={pwCode} onChange={(e) => setPwCode(e.target.value)} placeholder={t("auth.otpCodeLabel")} className="flex-1 h-9 px-3 rounded-lg bg-[var(--surface)] border border-[var(--border-strong)] font-mono-tabular" />
              <Button size="sm" variant="primary" onClick={async () => {
                const r = await callApi("account_change_password_verify", pwChallenge, pwCode);
                if (r?.ok) { setPwChallenge(""); setCurPw(""); setNewPw(""); setRepPw(""); setPwCode(""); pushToast("✔", "ok"); }
                else pushToast(r?.error || t("auth.errOtpBad"), "err");
              }}>
                {t("acc.pwdConfirm")}
              </Button>
            </div>
          )}
        </div>
      )}

      {/* TAB: ELIMINAR CUENTA ARCO */}
      {tab === "Eliminar Cuenta" && (
        <div className="max-w-md space-y-3">
          <div className="p-3 rounded-lg bg-[var(--err-soft)] border border-[var(--err)]/30 text-[12px] text-[#fca5a5]">
            {t("acc.delWarn")}
          </div>
          <input type="password" value={delPw} onChange={(e) => setDelPw(e.target.value)} placeholder={t("auth.pwdLabel")} className="w-full h-9 px-3 rounded-lg bg-[var(--surface)] border border-[var(--border-strong)]" />
          <input value={delConfirm} onChange={(e) => setDelConfirm(e.target.value)} placeholder={t("acc.delPh")} className="w-full h-9 px-3 rounded-lg bg-[var(--surface)] border border-[var(--border-strong)]" />
          <Button size="sm" variant="danger" onClick={async () => {
            const r = await callApi("account_delete_init", delPw, delConfirm);
            if (r?.challenge_id) { setDelChallenge(r.challenge_id); pushToast(t("auth.otpSentTo", { email: user?.correo || "" }), "warn"); }
            else pushToast(r?.error || t("win.sendErr"), "err");
          }}>
            {t("acc.delStep1")}
          </Button>
          {delChallenge && (
            <div className="flex gap-2 pt-2">
              <input value={delCode} onChange={(e) => setDelCode(e.target.value)} placeholder={t("auth.otpCodeLabel")} className="flex-1 h-9 px-3 rounded-lg bg-[var(--surface)] border border-[var(--border-strong)] font-mono-tabular" />
              <Button size="sm" variant="danger" onClick={async () => {
                const r = await callApi("account_delete_verify", delChallenge, delCode);
                if (r?.ok) { pushToast(t("auth.logoutMsg"), "info"); onLoggedOut(); }
                else pushToast(r?.error || t("auth.errOtpBad"), "err");
              }}>
                {t("acc.delConfirm")}
              </Button>
            </div>
          )}
        </div>
      )}
    </Card>
  );
}
