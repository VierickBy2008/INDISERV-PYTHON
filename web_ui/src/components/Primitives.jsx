import React from "react";
import { motion, AnimatePresence } from "motion/react";
import { X, CheckCircle2, AlertTriangle, Info, XCircle } from "lucide-react";
import { useI18n } from "../i18n/context";

const BADGE_TONES = {
  ok: "bg-[var(--ok-soft)] text-[var(--ok)] border-[var(--ok)]/30",
  warn: "bg-[var(--warn-soft)] text-[var(--warn)] border-[var(--warn)]/30",
  err: "bg-[var(--err-soft)] text-[var(--err)] border-[var(--err)]/30",
  info: "bg-[var(--accent-soft)] text-[var(--accent)] border-[var(--accent)]/30",
  violet: "bg-[var(--violet-soft)] text-[var(--violet)] border-[var(--violet)]/30",
  neutral: "bg-white/[0.06] text-[var(--text-sec)] border-[var(--border)]",
};

export function Badge({ children, tone = "neutral", className = "" }) {
  return (
    <span
      className={`inline-flex items-center gap-1 px-2 py-0.5 text-[11px] font-semibold tracking-tight rounded-md border ${
        BADGE_TONES[tone] || BADGE_TONES.neutral
      } ${className}`}
    >
      {children}
    </span>
  );
}

const BTN_VARIANTS = {
  primary:
    "bg-[var(--ok)] hover:brightness-110 text-[#04130a] font-semibold border border-transparent shadow-sm",
  accent:
    "bg-[var(--accent)] hover:brightness-110 text-[#04121a] font-semibold border border-transparent shadow-sm",
  warn:
    "bg-[var(--warn)] hover:brightness-110 text-[#191002] font-semibold border border-transparent shadow-sm",
  danger:
    "bg-[var(--err-soft)] hover:bg-[var(--err)]/25 text-[#fca5a5] border border-[var(--err)]/35 font-medium",
  surface:
    "bg-[var(--card-alt)] hover:bg-white/[0.09] text-[var(--text)] border border-[var(--border-strong)] font-medium",
  ghost:
    "bg-transparent hover:bg-white/[0.06] text-[var(--text-sec)] hover:text-[var(--text)] border border-transparent font-medium",
};

export function Button({
  children,
  variant = "surface",
  size = "md",
  className = "",
  disabled = false,
  ...props
}) {
  const sizes = {
    xs: "h-7 px-2.5 text-[11px] gap-1.5",
    sm: "h-8 px-3 text-[12px] gap-1.5",
    md: "h-9 px-3.5 text-[12.5px] gap-2",
    lg: "h-10 px-4 text-[13px] gap-2",
  };
  return (
    <button
      disabled={disabled}
      className={`btn-tactile no-drag whitespace-nowrap shrink-0 inline-flex items-center justify-center rounded-[var(--radius-btn)] cursor-pointer disabled:opacity-45 disabled:cursor-not-allowed ${
        sizes[size] || sizes.md
      } ${BTN_VARIANTS[variant] || BTN_VARIANTS.surface} ${className}`}
      {...props}
    >
      {children}
    </button>
  );
}

export function Card({ children, className = "", padded = true }) {
  return (
    <div
      className={`bg-[var(--card)] border border-[var(--border)] rounded-[var(--radius-card)] ${
        padded ? "p-4" : ""
      } ${className}`}
    >
      {children}
    </div>
  );
}

export function SectionHeading({ title, subtitle, badge, right }) {
  return (
    <div className="flex items-center justify-between gap-3 mb-3">
      <div className="min-w-0">
        <div className="flex items-center gap-2">
          <h3 className="text-[13px] font-semibold text-[var(--text)] tracking-tight truncate">
            {title}
          </h3>
          {badge}
        </div>
        {subtitle && (
          <p className="text-[11.5px] text-[var(--text-dim)] mt-0.5 truncate">{subtitle}</p>
        )}
      </div>
      {right && <div className="shrink-0 flex items-center gap-2">{right}</div>}
    </div>
  );
}

export function KpiCard({ label, value, sub, toneColor = "var(--text)", loading = false }) {
  return (
    <div className="bg-[var(--card)] border border-[var(--border)] rounded-[var(--radius-card)] px-4 py-3.5 flex flex-col justify-between min-w-0">
      <div className="text-[11px] font-medium text-[var(--text-dim)] tracking-wide">{label}</div>
      {loading ? (
        <div className="h-6 w-28 rounded shimmer-bar my-1.5" />
      ) : (
        <div
          className="font-mono-tabular text-[19px] font-bold leading-snug truncate mt-1"
          style={{ color: toneColor }}
          title={String(value)}
        >
          {value}
        </div>
      )}
      <div className="text-[11px] text-[var(--text-sec)] truncate mt-0.5">{sub}</div>
    </div>
  );
}

export function MeterBar({ label, rightText, pct = 0, warn = 70, err = 90 }) {
  const clamped = Math.max(0, Math.min(100, Number(pct) || 0));
  const col =
    clamped >= err ? "var(--err)" : clamped >= warn ? "var(--warn)" : "var(--ok)";
  return (
    <div className="space-y-1.5">
      <div className="flex items-center justify-between text-[12px]">
        <span className="text-[var(--text-sec)] truncate pr-2">{label}</span>
        <span className="font-mono-tabular font-semibold text-[var(--text)] shrink-0">
          {rightText ?? `${clamped.toFixed(1)}%`}
        </span>
      </div>
      <div className="h-1.5 w-full rounded-full bg-[var(--surface)] overflow-hidden border border-[var(--border)]">
        <div
          className="h-full rounded-full transition-[width] duration-300 ease-out"
          style={{ width: `${clamped}%`, backgroundColor: col }}
        />
      </div>
    </div>
  );
}

export function DataRow({ label, value, badge }) {
  return (
    <div className="flex items-center justify-between gap-3 py-1.5 border-b border-[var(--border)]/60 last:border-b-0">
      <span className="text-[12px] text-[var(--text-dim)] shrink-0">{label}</span>
      <div className="flex items-center gap-2 min-w-0 justify-end">
        <span className="text-[12.5px] font-medium text-[var(--text)] truncate" title={String(value ?? "")}>
          {value ?? "N/D"}
        </span>
        {badge}
      </div>
    </div>
  );
}

export function OrbitalLoader({ size = 68 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 80 80" className="shrink-0">
      <circle cx="40" cy="40" r="32" fill="none" stroke="var(--border-strong)" strokeWidth="2" />
      <circle
        cx="40"
        cy="40"
        r="32"
        fill="none"
        stroke="var(--accent)"
        strokeWidth="3"
        strokeLinecap="round"
        strokeDasharray="62 140"
        className="orbit-cw"
      />
      <circle
        cx="40"
        cy="40"
        r="21"
        fill="none"
        stroke="var(--ok)"
        strokeWidth="2.5"
        strokeLinecap="round"
        strokeDasharray="40 100"
        className="orbit-ccw"
      />
      <circle cx="40" cy="40" r="5" fill="var(--accent)" />
    </svg>
  );
}

export function SkeletonPanel({ rows = 4 }) {
  return (
    <div className="space-y-3 p-1">
      <div className="h-5 w-48 rounded shimmer-bar" />
      <div className="grid grid-cols-3 gap-3">
        <div className="h-20 rounded-lg shimmer-bar" />
        <div className="h-20 rounded-lg shimmer-bar" />
        <div className="h-20 rounded-lg shimmer-bar" />
      </div>
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="h-10 rounded-lg shimmer-bar" />
      ))}
    </div>
  );
}

export function LiveOscilloscope({ cpuSeries = [], ramSeries = [], cpuNow = 0, ramNow = 0 }) {
  const { t } = useI18n();
  const W = 540;
  const H = 122;
  const maxPts = 48;
  const pad = 8;

  const buildPoints = (arr) => {
    const clean = arr.length >= 2 ? arr.slice(-maxPts) : [0, arr[0] ?? 0];
    const step = (W - pad * 2) / Math.max(1, maxPts - 1);
    const offset = (maxPts - clean.length) * step;
    return clean.map((v, i) => {
      const clamped = Math.max(0, Math.min(100, Number(v) || 0));
      const x = pad + offset + i * step;
      const y = H - pad - (clamped / 100) * (H - pad * 2);
      return [x, y];
    });
  };

  const cpuPts = buildPoints(cpuSeries);
  const ramPts = buildPoints(ramSeries);
  const toStr = (pts) => pts.map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`).join(" ");
  const cpuArea =
    cpuPts.length >= 2
      ? `${cpuPts[0][0].toFixed(1)},${H - pad} ${toStr(cpuPts)} ${cpuPts[cpuPts.length - 1][0].toFixed(1)},${H - pad}`
      : "";
  const lastCpu = cpuPts[cpuPts.length - 1];
  const lastRam = ramPts[ramPts.length - 1];

  return (
    <Card padded={false} className="p-3.5">
      <div className="flex items-center justify-between mb-2">
        <span className="text-[11.5px] font-semibold text-[var(--accent)] tracking-wide">
          {t("win.oscTitle")}
        </span>
        <div className="flex items-center gap-4 font-mono-tabular text-[12px] font-bold">
          <span className="flex items-center gap-1.5 text-[var(--accent)]">
            <span className="w-2 h-2 rounded-full bg-[var(--accent)]" />
            CPU {Number(cpuNow).toFixed(1)}%
          </span>
          <span className="flex items-center gap-1.5 text-[var(--ok)]">
            <span className="w-2 h-2 rounded-full bg-[var(--ok)]" />
            RAM {Number(ramNow).toFixed(1)}%
          </span>
        </div>
      </div>

      <svg
        viewBox={`0 0 ${W} ${H}`}
        className="w-full h-[120px] rounded-md bg-[var(--surface)] border border-[var(--border)]"
        preserveAspectRatio="none"
      >
        <defs>
          <linearGradient id="cpuAreaGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="var(--accent)" stopOpacity="0.28" />
            <stop offset="100%" stopColor="var(--accent)" stopOpacity="0.01" />
          </linearGradient>
        </defs>
        {[0.25, 0.5, 0.75].map((f) => (
          <line
            key={f}
            x1={0}
            y1={H * f}
            x2={W}
            y2={H * f}
            stroke="rgba(255,255,255,0.06)"
            strokeDasharray="3 4"
          />
        ))}
        {[0.2, 0.4, 0.6, 0.8].map((f) => (
          <line
            key={f}
            x1={W * f}
            y1={0}
            x2={W * f}
            y2={H}
            stroke="rgba(255,255,255,0.04)"
            strokeDasharray="2 6"
          />
        ))}
        {cpuArea && <polygon points={cpuArea} fill="url(#cpuAreaGrad)" />}
        <polyline
          points={toStr(ramPts)}
          fill="none"
          stroke="var(--ok)"
          strokeWidth="2"
          strokeLinejoin="round"
        />
        <polyline
          points={toStr(cpuPts)}
          fill="none"
          stroke="var(--accent)"
          strokeWidth="2.2"
          strokeLinejoin="round"
        />
        {lastRam && (
          <circle cx={lastRam[0]} cy={lastRam[1]} r="3.2" fill="var(--ok)" />
        )}
        {lastCpu && (
          <>
            <circle cx={lastCpu[0]} cy={lastCpu[1]} r="6" fill="var(--accent)" opacity="0.24" />
            <circle cx={lastCpu[0]} cy={lastCpu[1]} r="3.4" fill="var(--accent)" />
          </>
        )}
      </svg>
    </Card>
  );
}

const OOKLA_TICKS = [0, 5, 10, 25, 50, 100, 250, 500, 1000];

function mbpsToFrac(mbps) {
  const v = Math.max(0, Number(mbps) || 0);
  if (v <= 0) return 0;
  for (let i = 0; i < OOKLA_TICKS.length - 1; i++) {
    const lo = OOKLA_TICKS[i];
    const hi = OOKLA_TICKS[i + 1];
    if (v <= hi) {
      return (i + (v - lo) / Math.max(1e-6, hi - lo)) / (OOKLA_TICKS.length - 1);
    }
  }
  return 1;
}

export function OoklaGauge({ mbps = 0, phase = "idle", subtext }) {
  const { t } = useI18n();
  const resolvedSubtext = subtext || t("win.pressGo");
  const cx = 155;
  const cy = 128;
  const r = 90;
  const startDeg = 210;
  const sweepDeg = 240;
  const frac = mbpsToFrac(mbps);
  const col =
    phase === "upload"
      ? "var(--violet)"
      : phase === "done"
      ? "var(--ok)"
      : "var(--accent)";

  const polar = (deg, rad) => {
    const rads = (deg * Math.PI) / 180;
    return [cx + rad * Math.cos(rads), cy - rad * Math.sin(rads)];
  };

  const arcPath = (fraction) => {
    if (fraction <= 0.002) return "";
    const endDeg = startDeg - sweepDeg * Math.min(1, fraction);
    const [sx, sy] = polar(startDeg, r);
    const [ex, ey] = polar(endDeg, r);
    const largeArc = sweepDeg * fraction > 180 ? 1 : 0;
    return `M ${sx.toFixed(1)} ${sy.toFixed(1)} A ${r} ${r} 0 ${largeArc} 1 ${ex.toFixed(1)} ${ey.toFixed(1)}`;
  };

  const needleDeg = startDeg - sweepDeg * frac;
  const [nx, ny] = polar(needleDeg, r - 15);

  return (
    <svg viewBox="0 0 310 190" className="w-[300px] h-[184px] shrink-0">
      <path
        d={arcPath(1)}
        fill="none"
        stroke="var(--surface)"
        strokeWidth="14"
        strokeLinecap="round"
      />
      {frac > 0.004 && (
        <path
          d={arcPath(frac)}
          fill="none"
          stroke={col}
          strokeWidth="14"
          strokeLinecap="round"
          style={{ transition: "d 180ms ease-out" }}
        />
      )}
      {OOKLA_TICKS.map((tv, idx) => {
        const deg = startDeg - sweepDeg * (idx / (OOKLA_TICKS.length - 1));
        const [lx, ly] = polar(deg, r + 22);
        return (
          <text
            key={tv}
            x={lx}
            y={ly}
            textAnchor="middle"
            dominantBaseline="middle"
            fill="var(--text-dim)"
            fontSize="9.5"
            className="font-mono-tabular"
          >
            {tv}
          </text>
        );
      })}
      <line
        x1={cx}
        y1={cy}
        x2={nx}
        y2={ny}
        stroke={col}
        strokeWidth="3"
        strokeLinecap="round"
      />
      <circle cx={cx} cy={cy} r="5.5" fill="var(--text)" stroke={col} strokeWidth="2.5" />
      <text
        x={cx}
        y={cy - 34}
        textAnchor="middle"
        fill={col}
        fontSize="9.5"
        fontWeight="700"
      >
        {resolvedSubtext}
      </text>
      <text
        x={cx}
        y={cy + 30}
        textAnchor="middle"
        fill="var(--text)"
        fontSize="26"
        fontWeight="700"
        className="font-mono-tabular"
      >
        {mbps >= 100 ? mbps.toFixed(1) : mbps.toFixed(2)}
      </text>
      <text x={cx} y={cy + 48} textAnchor="middle" fill="var(--text-dim)" fontSize="10" fontWeight="600">
        Mbps
      </text>
    </svg>
  );
}

export function ToastStack({ toasts = [], onDismiss }) {
  const icons = {
    ok: <CheckCircle2 className="w-4 h-4 text-[var(--ok)] shrink-0" />,
    warn: <AlertTriangle className="w-4 h-4 text-[var(--warn)] shrink-0" />,
    err: <XCircle className="w-4 h-4 text-[var(--err)] shrink-0" />,
    info: <Info className="w-4 h-4 text-[var(--accent)] shrink-0" />,
  };
  return (
    <div className="fixed bottom-4 right-4 z-50 flex flex-col gap-2 max-w-md pointer-events-none">
      <AnimatePresence>
        {toasts.map((t) => (
          <motion.div
            key={t.id}
            initial={{ opacity: 0, y: 14, scale: 0.96 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 8, scale: 0.96 }}
            transition={{ duration: 0.2, ease: [0.23, 1, 0.32, 1] }}
            className="pointer-events-auto flex items-center gap-2.5 px-3.5 py-2.5 rounded-lg bg-[var(--card-alt)] border border-[var(--border-strong)] shadow-xl text-[12.5px] text-[var(--text)]"
          >
            {icons[t.type] || icons.info}
            <span className="flex-1 leading-snug">{t.message}</span>
            <button
              onClick={() => onDismiss(t.id)}
              className="text-[var(--text-dim)] hover:text-[var(--text)] cursor-pointer"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          </motion.div>
        ))}
      </AnimatePresence>
    </div>
  );
}

export function Modal({ open, title, badge, onClose, children, maxWidth = "max-w-2xl" }) {
  return (
    <AnimatePresence>
      {open && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.16 }}
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/65 backdrop-blur-xs p-4"
          onClick={onClose}
        >
          <motion.div
            initial={{ opacity: 0, scale: 0.96, y: 8 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.96, y: 6 }}
            transition={{ duration: 0.18, ease: [0.23, 1, 0.32, 1] }}
            className={`w-full ${maxWidth} max-h-[85vh] flex flex-col bg-[var(--card)] border border-[var(--border-strong)] rounded-xl shadow-2xl overflow-hidden`}
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between px-5 py-3.5 border-b border-[var(--border)] bg-[var(--header)]">
              <div className="flex items-center gap-2.5 min-w-0">
                <h2 className="text-[14px] font-semibold text-[var(--text)] truncate">{title}</h2>
                {badge}
              </div>
              <button
                onClick={onClose}
                className="btn-tactile w-7 h-7 rounded-md flex items-center justify-center text-[var(--text-sec)] hover:text-[var(--text)] hover:bg-white/10 cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <div className="p-5 overflow-y-auto flex-1">{children}</div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
