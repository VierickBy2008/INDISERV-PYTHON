import React from "react";
import { useI18n } from "../i18n/context";
import {
  Camera,
  Image as ImageIcon,
  Trash2,
  Sparkles,
  Award,
  Crown,
  ShieldCheck,
  CreditCard,
  Eye,
  X,
  Check,
  Lock,
  Monitor,
  Laptop,
  Terminal,
} from "lucide-react";
import { Badge, Button, Modal } from "./Primitives";

// ── METADATOS VISUALES DE TEMAS DE PERFIL, INSIGNIAS Y ESTADOS ───────────────

export const PROFILE_THEMES = {
  theme_emerald: {
    name: "Esmeralda IndiServ",
    accent: "#10b981",
    border: "rgba(16, 185, 129, 0.45)",
    bgGlow: "linear-gradient(145deg, rgba(16,185,129,0.14) 0%, rgba(15,23,35,0.96) 55%)",
    bannerFallback: "linear-gradient(135deg, #064e3b 0%, #0d9488 55%, #0f172a 100%)",
  },
  theme_cyan_quantum: {
    name: "Cian Quantum",
    accent: "#38bdf8",
    border: "rgba(56, 189, 248, 0.55)",
    bgGlow: "linear-gradient(145deg, rgba(56,189,248,0.16) 0%, rgba(12,20,34,0.96) 55%)",
    bannerFallback: "linear-gradient(135deg, #0c4a6e 0%, #0284c7 50%, #082f49 100%)",
  },
  theme_amber_overclock: {
    name: "Ámbar Overclock",
    accent: "#f59e0b",
    border: "rgba(245, 158, 11, 0.55)",
    bgGlow: "linear-gradient(145deg, rgba(245,158,11,0.16) 0%, rgba(22,18,14,0.96) 55%)",
    bannerFallback: "linear-gradient(135deg, #78350f 0%, #d97706 50%, #1c1917 100%)",
  },
  theme_crimson_rog: {
    name: "Carmesí Overdrive",
    accent: "#ef4444",
    border: "rgba(239, 68, 68, 0.58)",
    bgGlow: "linear-gradient(145deg, rgba(239,68,68,0.18) 0%, rgba(22,12,16,0.96) 55%)",
    bannerFallback: "linear-gradient(135deg, #7f1d1d 0%, #dc2626 50%, #180b10 100%)",
  },
  theme_violet_lab: {
    name: "Violeta Lab",
    accent: "#a855f7",
    border: "rgba(168, 85, 247, 0.55)",
    bgGlow: "linear-gradient(145deg, rgba(168,85,247,0.18) 0%, rgba(18,14,28,0.96) 55%)",
    bannerFallback: "linear-gradient(135deg, #4c1d95 0%, #9333ea 50%, #1e1b4b 100%)",
  },
  theme_gold_exec: {
    name: "Oro Ejecutivo",
    accent: "#eab308",
    border: "rgba(234, 179, 8, 0.65)",
    bgGlow: "linear-gradient(145deg, rgba(234,179,8,0.18) 0%, rgba(20,18,12,0.97) 55%)",
    bannerFallback: "linear-gradient(135deg, #713f12 0%, #ca8a04 52%, #1c1917 100%)",
  },
};

export const PROFILE_BADGES = {
  badge_founding: { label: "FOUNDING MEMBER", bg: "#0c2738", color: "#38bdf8", border: "#38bdf8" },
  badge_supporter: { label: "SUPPORTER", bg: "#2e1065", color: "#c084fc", border: "#a855f7" },
  badge_lab_edition: { label: "LAB EDITION", bg: "#3b2305", color: "#fbbf24", border: "#f59e0b" },
};

const STATUS_META = {
  online: { label: "En línea", color: "#10b981" },
  available: { label: "Disponible", color: "#38bdf8" },
  diagnosing: { label: "En diagnóstico", color: "#f59e0b" },
  lab: { label: "En laboratorio", color: "#a855f7" },
  busy: { label: "Ocupado", color: "#ef4444" },
};

// ── CAPA DECORATIVA DE MARCO DE AVATAR (100 % SVG/CSS GPU) ───────────────────

export function AvatarFrameOverlay({ frameId = "frame_none", size = 96 }) {
  if (!frameId || frameId === "frame_none") return null;

  if (frameId === "frame_neon_cat_ears") {
    return (
      <svg viewBox="0 0 120 120" className="absolute -inset-3 w-[calc(100%+24px)] h-[calc(100%+24px)] pointer-events-none">
        <defs>
          <linearGradient id="catEarGrad" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#38bdf8" />
            <stop offset="100%" stopColor="#ec4899" />
          </linearGradient>
        </defs>
        <path d="M22 46 L16 10 L46 28 Z" fill="rgba(12,18,32,0.85)" stroke="url(#catEarGrad)" strokeWidth="3.2" strokeLinejoin="round" />
        <path d="M24 38 L22 19 L39 30 Z" fill="#ec4899" opacity="0.55" />
        <path d="M98 46 L104 10 L74 28 Z" fill="rgba(12,18,32,0.85)" stroke="url(#catEarGrad)" strokeWidth="3.2" strokeLinejoin="round" />
        <path d="M96 38 L98 19 L81 30 Z" fill="#38bdf8" opacity="0.55" />
        <circle cx="60" cy="64" r="46" fill="none" stroke="url(#catEarGrad)" strokeWidth="3.2" className="cosmetic-pulse" />
      </svg>
    );
  }

  if (frameId === "frame_royal_crown") {
    return (
      <svg viewBox="0 0 120 120" className="absolute -inset-3 w-[calc(100%+24px)] h-[calc(100%+24px)] pointer-events-none">
        <defs>
          <linearGradient id="crownGold" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#fef08a" />
            <stop offset="50%" stopColor="#f59e0b" />
            <stop offset="100%" stopColor="#b45309" />
          </linearGradient>
        </defs>
        <g className="cosmetic-float">
          <path d="M35 28 L41 11 L52 21 L60 6 L68 21 L79 11 L85 28 Z" fill="url(#crownGold)" stroke="#fef9c3" strokeWidth="1.5" strokeLinejoin="round" />
          <circle cx="60" cy="6" r="2.6" fill="#fef08a" />
          <circle cx="41" cy="11" r="2" fill="#38bdf8" />
          <circle cx="79" cy="11" r="2" fill="#38bdf8" />
        </g>
        <circle cx="60" cy="64" r="46" fill="none" stroke="url(#crownGold)" strokeWidth="3.2" />
      </svg>
    );
  }

  if (frameId === "frame_pixel_visor") {
    return (
      <svg viewBox="0 0 120 120" className="absolute -inset-3 w-[calc(100%+24px)] h-[calc(100%+24px)] pointer-events-none">
        <circle cx="60" cy="60" r="47" fill="none" stroke="#38bdf8" strokeWidth="2.8" strokeDasharray="18 6 6 6" />
        <rect x="20" y="45" width="80" height="15" rx="4" fill="rgba(56,189,248,0.22)" stroke="#38bdf8" strokeWidth="2" />
        <line x1="28" y1="52.5" x2="54" y2="52.5" stroke="#7dd3fc" strokeWidth="2.5" strokeLinecap="round" />
        <circle cx="90" cy="52.5" r="2.8" fill="#10b981" />
      </svg>
    );
  }

  if (frameId === "frame_plasma_orbit") {
    return (
      <svg viewBox="0 0 120 120" className="absolute -inset-3 w-[calc(100%+24px)] h-[calc(100%+24px)] pointer-events-none">
        <defs>
          <linearGradient id="plasmaGrad" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#38bdf8" />
            <stop offset="50%" stopColor="#a855f7" />
            <stop offset="100%" stopColor="#ec4899" />
          </linearGradient>
        </defs>
        <g className="orbit-cw">
          <circle cx="60" cy="60" r="48" fill="none" stroke="url(#plasmaGrad)" strokeWidth="3" strokeDasharray="36 12" />
          <circle cx="108" cy="60" r="4" fill="#38bdf8" />
          <circle cx="12" cy="60" r="3.5" fill="#ec4899" />
        </g>
        <circle cx="60" cy="60" r="44" fill="none" stroke="#a855f7" strokeOpacity="0.45" strokeWidth="1.5" />
      </svg>
    );
  }

  if (frameId === "frame_emerald_wings") {
    return (
      <svg viewBox="0 0 140 120" className="absolute -inset-x-5 -inset-y-2 w-[calc(100%+40px)] h-[calc(100%+16px)] pointer-events-none">
        <path d="M24 58 L2 36 L14 54 L4 58 L18 68 L8 78 L28 74 Z" fill="rgba(16,185,129,0.32)" stroke="#10b981" strokeWidth="2" strokeLinejoin="round" />
        <path d="M116 58 L138 36 L126 54 L136 58 L122 68 L132 78 L112 74 Z" fill="rgba(16,185,129,0.32)" stroke="#10b981" strokeWidth="2" strokeLinejoin="round" />
        <circle cx="70" cy="60" r="46" fill="none" stroke="#10b981" strokeWidth="3" />
      </svg>
    );
  }

  if (frameId === "frame_sakura_halo") {
    return (
      <svg viewBox="0 0 120 120" className="absolute -inset-3 w-[calc(100%+24px)] h-[calc(100%+24px)] pointer-events-none">
        <defs>
          <linearGradient id="sakuraGrad" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#f472b6" />
            <stop offset="100%" stopColor="#38bdf8" />
          </linearGradient>
        </defs>
        <circle cx="60" cy="60" r="47" fill="none" stroke="url(#sakuraGrad)" strokeWidth="3.2" />
        {[
          [20, 26, "#f472b6"],
          [100, 32, "#fbcfe8"],
          [22, 92, "#38bdf8"],
          [98, 88, "#f472b6"],
        ].map(([cx, cy, fill], i) => (
          <ellipse key={i} cx={cx} cy={cy} rx="5" ry="3" fill={fill} transform={`rotate(${i * 35} ${cx} ${cy})`} />
        ))}
      </svg>
    );
  }

  const ringStyles = {
    frame_cyber_cyan: { stroke: "#38bdf8", stroke2: "#7dd3fc", dash: "22 8" },
    frame_thermal_pulse: { stroke: "#f97316", stroke2: "#ef4444", dash: "" },
    frame_matrix_ring: { stroke: "#10b981", stroke2: "#34d399", dash: "10 4" },
    frame_gold_analytica: { stroke: "#eab308", stroke2: "#fef08a", dash: "" },
  }[frameId] || { stroke: "#38bdf8", stroke2: "#7dd3fc", dash: "" };

  return (
    <svg viewBox="0 0 120 120" className="absolute -inset-2.5 w-[calc(100%+20px)] h-[calc(100%+20px)] pointer-events-none">
      <circle
        cx="60"
        cy="60"
        r="49"
        fill="none"
        stroke={ringStyles.stroke}
        strokeWidth="3.5"
        strokeDasharray={ringStyles.dash || undefined}
        className={frameId === "frame_cyber_cyan" || frameId === "frame_matrix_ring" ? "orbit-cw" : "cosmetic-pulse"}
      />
      <circle cx="60" cy="60" r="44" fill="none" stroke={ringStyles.stroke2} strokeWidth="1.2" opacity="0.7" />
    </svg>
  );
}

// ── CAPA DECORATIVA DE OVERLAY PARA BANNER / PORTADA ─────────────────────────

export function BannerOverlayEffect({ overlayId = "overlay_none" }) {
  if (!overlayId || overlayId === "overlay_none") return null;

  if (overlayId === "overlay_telemetry_grid") {
    return (
      <div
        className="absolute inset-0 pointer-events-none opacity-45"
        style={{
          backgroundImage:
            "linear-gradient(to right, rgba(56,189,248,0.28) 1px, transparent 1px), linear-gradient(to bottom, rgba(56,189,248,0.28) 1px, transparent 1px)",
          backgroundSize: "18px 18px",
        }}
      />
    );
  }

  if (overlayId === "overlay_laser_scan") {
    return (
      <div className="absolute inset-0 pointer-events-none overflow-hidden">
        <div
          className="w-full h-8 cosmetic-laser"
          style={{
            background: "linear-gradient(180deg, transparent 0%, rgba(56,189,248,0.65) 50%, transparent 100%)",
            boxShadow: "0 0 14px rgba(56,189,248,0.7)",
          }}
        />
      </div>
    );
  }

  if (overlayId === "overlay_holo_prism") {
    return (
      <div
        className="absolute inset-0 pointer-events-none opacity-45 cosmetic-aurora"
        style={{
          background:
            "linear-gradient(115deg, rgba(56,189,248,0.5) 0%, rgba(168,85,247,0.45) 35%, rgba(236,72,153,0.45) 65%, rgba(16,185,129,0.5) 100%)",
          mixBlendMode: "screen",
        }}
      />
    );
  }

  if (overlayId === "overlay_aurora_waves") {
    return (
      <div className="absolute inset-0 pointer-events-none overflow-hidden">
        <div
          className="absolute -inset-6 opacity-55 cosmetic-aurora"
          style={{
            background:
              "radial-gradient(ellipse at 25% 40%, rgba(16,185,129,0.65), transparent 55%), radial-gradient(ellipse at 70% 50%, rgba(56,189,248,0.6), transparent 55%), radial-gradient(ellipse at 50% 80%, rgba(168,85,247,0.55), transparent 60%)",
          }}
        />
      </div>
    );
  }

  if (overlayId === "overlay_cyber_rain") {
    return (
      <svg viewBox="0 0 320 110" preserveAspectRatio="none" className="absolute inset-0 w-full h-full pointer-events-none opacity-75">
        {[18, 48, 82, 118, 152, 186, 224, 258, 294].map((x, i) => (
          <g key={x}>
            <line x1={x} y1={(i * 17) % 40} x2={x} y2={((i * 17) % 40) + 34} stroke="#10b981" strokeWidth="2" strokeLinecap="round" opacity="0.7" />
            <circle cx={x} cy={((i * 17) % 40) + 36} r="2.2" fill="#6ee7b7" />
          </g>
        ))}
      </svg>
    );
  }

  if (overlayId === "overlay_starfield_drift") {
    return (
      <svg viewBox="0 0 320 110" preserveAspectRatio="none" className="absolute inset-0 w-full h-full pointer-events-none">
        {[
          [32, 22, 2.2], [78, 54, 1.6], [124, 18, 2.5], [166, 68, 1.8],
          [214, 28, 2.4], [260, 48, 1.7], [295, 22, 2.2], [52, 84, 1.5], [242, 82, 2],
        ].map(([cx, cy, r], i) => (
          <circle key={i} cx={cx} cy={cy} r={r} fill={i % 2 ? "#7dd3fc" : "#ffffff"} opacity="0.85" className="cosmetic-pulse" />
        ))}
        <path d="M32 22 L78 54 L124 18 L214 28 L260 48" stroke="#38bdf8" strokeOpacity="0.28" strokeWidth="1" fill="none" />
      </svg>
    );
  }

  if (overlayId === "overlay_circuit_corners") {
    return (
      <svg viewBox="0 0 320 110" preserveAspectRatio="none" className="absolute inset-0 w-full h-full pointer-events-none">
        <path d="M10 30 V10 H36 M284 10 H310 V30 M10 80 V100 H36 M284 100 H310 V80" stroke="#38bdf8" strokeWidth="2.5" fill="none" />
        <circle cx="36" cy="10" r="2.5" fill="#10b981" />
        <circle cx="284" cy="10" r="2.5" fill="#10b981" />
        <circle cx="36" cy="100" r="2.5" fill="#10b981" />
        <circle cx="284" cy="100" r="2.5" fill="#10b981" />
      </svg>
    );
  }

  if (overlayId === "overlay_sakura_petals") {
    return (
      <svg viewBox="0 0 320 110" preserveAspectRatio="none" className="absolute inset-0 w-full h-full pointer-events-none">
        {[
          [34, 24, 25], [88, 62, -20], [142, 30, 40], [198, 72, -35], [248, 26, 18], [292, 58, -15], [116, 86, 30],
        ].map(([x, y, rot], i) => (
          <ellipse key={i} cx={x} cy={y} rx="6" ry="3.2" fill={i % 2 ? "#f472b6" : "#fbcfe8"} opacity="0.85" transform={`rotate(${rot} ${x} ${y})`} className="cosmetic-float" />
        ))}
      </svg>
    );
  }

  if (overlayId === "overlay_gold_confetti") {
    return (
      <svg viewBox="0 0 320 110" preserveAspectRatio="none" className="absolute inset-0 w-full h-full pointer-events-none">
        {[
          [30, 26], [76, 70], [122, 22], [174, 58], [220, 28], [268, 74], [296, 32],
        ].map(([x, y], i) => (
          <g key={i} className="cosmetic-pulse">
            <path d={`M${x} ${y - 6} L${x + 2} ${y - 2} L${x + 6} ${y} L${x + 2} ${y + 2} L${x} ${y + 6} L${x - 2} ${y + 2} L${x - 6} ${y} L${x - 2} ${y - 2} Z`} fill="#fde047" />
          </g>
        ))}
      </svg>
    );
  }

  return null;
}

// ── TARJETA DE PERFIL UNIFICADA ESTILO DISCORD (BANNER + AVATAR + COSMÉTICOS) ─

export function DiscordProfileCard({
  user,
  planTier = "free",
  previewItem = null,
  onClearPreview,
  onBuyPreview,
  editable = false,
  onUploadAvatar,
  onRemoveAvatar,
  onUploadBanner,
  onRemoveBanner,
}) {
  const { t } = useI18n();
  const effectiveFrame =
    previewItem?.category === "frame" ? previewItem.item_id : user?.equipped_frame || "frame_none";
  const effectiveOverlay =
    previewItem?.category === "overlay" ? previewItem.item_id : user?.equipped_overlay || "overlay_none";
  const effectiveThemeId =
    previewItem?.category === "theme" && PROFILE_THEMES[previewItem.item_id]
      ? previewItem.item_id
      : PROFILE_THEMES[user?.equipped_theme]
      ? user.equipped_theme
      : "theme_emerald";
  const effectiveBadgeId =
    previewItem?.category === "badge" ? previewItem.item_id : user?.equipped_badge || "badge_none";
  const isPro = planTier === "pro" || previewItem?.item_id === "pro_specialist_pass";

  const theme = PROFILE_THEMES[effectiveThemeId] || PROFILE_THEMES.theme_emerald;
  const badgeMeta = PROFILE_BADGES[effectiveBadgeId];
  const stMeta = STATUS_META[user?.operator_status || "online"] || STATUS_META.online;
  const initials = (user?.nickname || user?.dni || "OP").slice(0, 2).toUpperCase();

  return (
    <div
      className="rounded-2xl overflow-hidden border shadow-xl transition-all"
      style={{
        borderColor: theme.border,
        background: theme.bgGlow,
      }}
    >
      {/* Banner full-bleed estilo Discord (3:1) */}
      <div className="relative h-36 w-full overflow-hidden group">
        {user?.banner_data ? (
          <img src={user.banner_data} alt="Portada" className="w-full h-full object-cover" />
        ) : (
          <div className="w-full h-full" style={{ background: theme.bannerFallback }} />
        )}
        <div className="absolute inset-0 bg-gradient-to-t from-black/55 via-transparent to-black/15 pointer-events-none" />
        <BannerOverlayEffect overlayId={effectiveOverlay} />

        {/* Acciones rápidas sobre el banner */}
        {editable && (
          <div className="absolute top-2.5 right-2.5 flex items-center gap-1.5">
            <button
              type="button"
              onClick={onUploadBanner}
              className="px-2.5 py-1 rounded-lg bg-black/65 hover:bg-black/85 backdrop-blur-md border border-white/15 text-[11px] font-semibold text-white flex items-center gap-1.5 cursor-pointer transition-colors"
            >
              <ImageIcon className="w-3.5 h-3.5 text-[var(--accent)]" /> {t("acc.chgBanner")}
            </button>
            {user?.banner_data && (
              <button
                type="button"
                onClick={onRemoveBanner}
                title={t("acc.rmBanner")}
                className="p-1.5 rounded-lg bg-black/65 hover:bg-red-500/80 backdrop-blur-md border border-white/15 text-white cursor-pointer transition-colors"
              >
                <Trash2 className="w-3.5 h-3.5" />
              </button>
            )}
          </div>
        )}
      </div>

      {/* Avatar superpuesto estilo Discord + badges superiores derechos */}
      <div className="px-5 pb-5">
        <div className="flex items-end justify-between gap-3 -mt-12 mb-3 relative z-10">
          <div className="relative w-24 h-24 shrink-0 group">
            <div className="w-24 h-24 rounded-full bg-[var(--card)] p-1 shadow-xl">
              {user?.avatar_data ? (
                <img
                  src={user.avatar_data}
                  alt="Avatar"
                  className="w-full h-full rounded-full object-cover bg-[var(--surface)]"
                />
              ) : (
                <div className="w-full h-full rounded-full bg-[var(--card-alt)] flex items-center justify-center text-[24px] font-bold text-[var(--accent)]">
                  {initials}
                </div>
              )}
            </div>
            <AvatarFrameOverlay frameId={effectiveFrame} size={96} />

            {/* Punto de estado en vivo */}
            <span
              title={stMeta.label}
              className="absolute bottom-1 right-1 w-5 h-5 rounded-full border-[3px] border-[#0f1724] z-20"
              style={{ backgroundColor: stMeta.color }}
            />

            {/* Overlay hover para cambiar avatar */}
            {editable && (
              <button
                type="button"
                onClick={onUploadAvatar}
                title={t("acc.chgPhoto")}
                className="absolute inset-1 rounded-full bg-black/60 opacity-0 group-hover:opacity-100 flex flex-col items-center justify-center text-[10px] font-semibold text-white cursor-pointer transition-opacity z-20"
              >
                <Camera className="w-4 h-4 mb-0.5" />
                {t("acc.chgPhoto")}
              </button>
            )}
          </div>

          {/* Insignias de plan / coleccionables alineadas estilo Discord */}
          <div className="flex items-center gap-1.5 flex-wrap justify-end pb-1">
            {isPro && (
              <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-amber-500/20 border border-amber-400/50 text-amber-300 text-[10.5px] font-bold">
                <Crown className="w-3 h-3" /> OPERADOR PRO
              </span>
            )}
            {badgeMeta && (
              <span
                className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-[10.5px] font-bold border"
                style={{ backgroundColor: badgeMeta.bg, color: badgeMeta.color, borderColor: badgeMeta.border }}
              >
                <Award className="w-3 h-3" /> {badgeMeta.label}
              </span>
            )}
          </div>
        </div>

        {/* Tarjeta interna estilo Discord Nitro */}
        <div className="p-3.5 rounded-xl bg-black/30 border border-white/10 space-y-2.5">
          <div>
            <div className="flex items-center gap-2 flex-wrap">
              <span className="text-[17px] font-bold text-[var(--text)] leading-tight">
                {user?.nickname || "Operador IndiServ"}
              </span>
              <span
                className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10.5px] font-semibold bg-white/5 border border-white/10"
                style={{ color: stMeta.color }}
              >
                <span className="w-1.5 h-1.5 rounded-full" style={{ backgroundColor: stMeta.color }} />
                {user?.operator_status === "diagnosing" ? t("acc.stDiag") : t("acc.stOnline")}
              </span>
            </div>
            <div className="text-[11.5px] font-mono-tabular text-[var(--text-dim)] mt-0.5">
              {user?.public_slug ? `@${user.public_slug} · ` : ""}DNI {user?.dni || "LOCAL"} · {user?.correo || t("acc.operator")}
            </div>
          </div>

          <div className="pt-2 border-t border-white/10">
            <div className="text-[10px] font-bold uppercase tracking-wider text-[var(--text-dim)] mb-0.5">
              {t("acc.aboutMe")}
            </div>
            <p className="text-[12px] text-[var(--text-sec)] leading-relaxed">
              {user?.bio || t("acc.defaultBio")}
            </p>
          </div>

          {editable && (
            <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-white/10">
              <Button size="xs" variant="primary" onClick={onUploadAvatar}>
                <Camera className="w-3.5 h-3.5" /> {t("acc.upPhoto")}
              </Button>
              {user?.avatar_data && (
                <Button size="xs" variant="danger" onClick={onRemoveAvatar}>
                  <Trash2 className="w-3 h-3" /> {t("acc.rmPhoto")}
                </Button>
              )}
              <Button size="xs" variant="accent" onClick={onUploadBanner}>
                <ImageIcon className="w-3.5 h-3.5" /> {t("acc.upBanner")}
              </Button>
              {user?.banner_data && (
                <Button size="xs" variant="danger" onClick={onRemoveBanner}>
                  <Trash2 className="w-3 h-3" /> {t("acc.rmBanner")}
                </Button>
              )}
            </div>
          )}
        </div>

        {/* Barra de Vista Previa Activa (cuando el usuario prueba un accesorio de la tienda) */}
        {previewItem && (
          <div className="mt-3 p-2.5 rounded-xl bg-[var(--accent-soft)] border border-[var(--accent)]/50 flex items-center justify-between gap-2">
            <div className="min-w-0">
              <div className="text-[10.5px] font-bold uppercase tracking-wider text-[var(--accent)] flex items-center gap-1">
                <Eye className="w-3 h-3" /> {t("acc.previewBadge")}
              </div>
              <div className="text-[12px] font-semibold text-[var(--text)] truncate">
                {previewItem.nombre || previewItem.name || previewItem.item_id}
              </div>
            </div>
            <div className="flex items-center gap-1.5 shrink-0">
              {onBuyPreview && Number(previewItem.price_cents || 0) > 0 && (
                <Button size="xs" variant="warn" onClick={() => onBuyPreview(previewItem)}>
                  <CreditCard className="w-3 h-3" /> S/ {(Number(previewItem.price_cents) / 100).toFixed(2)}
                </Button>
              )}
              <Button size="xs" variant="ghost" onClick={onClearPreview} title={t("acc.clearPrev")}>
                <X className="w-3.5 h-3.5" />
              </Button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

// ── MINIATURA VISUAL PARA CADA ARTÍCULO DEL CATÁLOGO DE LA TIENDA ────────────

export function CosmeticThumbnail({ item, userAvatar }) {
  const cat = String(item?.category || "").toLowerCase();
  const iid = String(item?.item_id || "");

  if (cat === "frame") {
    return (
      <div className="relative w-12 h-12 shrink-0 flex items-center justify-center rounded-xl bg-[#0b1220] border border-white/10">
        <div className="relative w-8 h-8">
          {userAvatar ? (
            <img src={userAvatar} alt="" className="w-8 h-8 rounded-full object-cover" />
          ) : (
            <div className="w-8 h-8 rounded-full bg-slate-700/80 flex items-center justify-center text-[10px] font-bold text-cyan-300">
              OP
            </div>
          )}
          <AvatarFrameOverlay frameId={iid} size={32} />
        </div>
      </div>
    );
  }

  if (cat === "overlay") {
    return (
      <div className="relative w-16 h-12 shrink-0 rounded-xl overflow-hidden bg-gradient-to-br from-[#0f172a] via-[#132238] to-[#0b1120] border border-white/15">
        <BannerOverlayEffect overlayId={iid} />
      </div>
    );
  }

  if (cat === "theme") {
    if (iid.startsWith("os_theme_")) {
      const osKey = iid.replace("os_theme_", "");
      const swatches = {
        windows: ["#161920", "#38bdf8", "#10b981"],
        macos: ["#141518", "#64d2ff", "#30d158"],
        linux: ["#101215", "#14b8a6", "#202227"],
      }[osKey] || ["#161920", "#38bdf8", "#10b981"];
      return (
        <div
          className="w-16 h-12 shrink-0 rounded-xl border border-white/15 p-1.5 flex flex-col justify-between"
          style={{ backgroundColor: swatches[0] }}
        >
          <div className="flex gap-1">
            {osKey === "macos" ? (
              <>
                <span className="w-1.5 h-1.5 rounded-full bg-[#ff5f56]" />
                <span className="w-1.5 h-1.5 rounded-full bg-[#ffbd2e]" />
                <span className="w-1.5 h-1.5 rounded-full bg-[#27c93f]" />
              </>
            ) : (
              <span className="h-1.5 w-6 rounded-full" style={{ backgroundColor: swatches[1] }} />
            )}
          </div>
          <div className="flex gap-1">
            <span className="h-2 flex-1 rounded" style={{ backgroundColor: swatches[1], opacity: 0.7 }} />
            <span className="h-2 w-4 rounded" style={{ backgroundColor: swatches[2] }} />
          </div>
        </div>
      );
    }
    const t = PROFILE_THEMES[iid] || PROFILE_THEMES.theme_emerald;
    return (
      <div
        className="w-16 h-12 shrink-0 rounded-xl border p-1.5 flex flex-col justify-between"
        style={{ background: t.bannerFallback, borderColor: t.border }}
      >
        <span className="w-3.5 h-3.5 rounded-full border border-white/40" style={{ backgroundColor: t.accent }} />
        <span className="h-1.5 w-10 rounded-full bg-white/70" />
      </div>
    );
  }

  if (cat === "badge") {
    const b = PROFILE_BADGES[iid] || { bg: "#1e293b", color: "#94a3b8", border: "#475569" };
    return (
      <div
        className="w-12 h-12 shrink-0 rounded-xl border flex items-center justify-center"
        style={{ backgroundColor: b.bg, borderColor: b.border, color: b.color }}
      >
        <Award className="w-5 h-5" />
      </div>
    );
  }

  return (
    <div className="w-12 h-12 shrink-0 rounded-xl border border-amber-400/50 bg-amber-500/15 text-amber-300 flex items-center justify-center">
      <Crown className="w-5 h-5" />
    </div>
  );
}

// ── MINIATURA INTERACTIVA REALISTA DE CADA ESTILO DE SISTEMA OPERATIVO ───────

const OS_MOCKUP_SPECS = {
  windows: {
    name: "Windows 11 · Fluent",
    bg: "#161920",
    rail: "#12151B",
    header: "#161920",
    card: "#1C2029",
    accent: "#38BDF8",
    ok: "#10B981",
    border: "#2C323E",
    fontTag: "Segoe UI Variable · Mica Grafito",
  },
  macos: {
    name: "macOS · Instruments",
    bg: "#141518",
    rail: "#18191F",
    header: "#1A1B21",
    card: "#1B1C22",
    accent: "#64D2FF",
    ok: "#30D158",
    border: "#2A2C34",
    fontTag: "SF Pro · Semáforos + Barra Segmentada",
  },
  linux: {
    name: "Linux · Libadwaita",
    bg: "#101215",
    rail: "#15171C",
    header: "#202227",
    card: "#181B20",
    accent: "#14B8A6",
    ok: "#22C55E",
    border: "#2B3038",
    fontTag: "GTK4 Adwaita · Keycaps [1]-[7] + Teal",
  },
};

export function OsMiniDesktopPreview({ osKey = "windows", large = false }) {
  const s = OS_MOCKUP_SPECS[osKey] || OS_MOCKUP_SPECS.windows;
  const hCls = large ? "h-[240px]" : "h-[118px]";

  return (
    <div
      className={`w-full ${hCls} rounded-xl overflow-hidden border flex flex-col select-none shadow-md`}
      style={{ backgroundColor: s.bg, borderColor: s.border }}
    >
      {/* Topbar fiel al SO */}
      <div
        className="px-2.5 py-1.5 flex items-center justify-between border-b shrink-0"
        style={{ backgroundColor: s.header, borderColor: s.border }}
      >
        <div className="flex items-center gap-1.5">
          {osKey === "macos" ? (
            <div className="flex items-center gap-1">
              <span className="w-2.5 h-2.5 rounded-full bg-[#ff5f56]" />
              <span className="w-2.5 h-2.5 rounded-full bg-[#ffbd2e]" />
              <span className="w-2.5 h-2.5 rounded-full bg-[#27c93f]" />
            </div>
          ) : (
            <span className="w-2.5 h-2.5 rounded-sm" style={{ backgroundColor: s.accent }} />
          )}
          <span className="text-[9.5px] font-bold text-white/90 tracking-tight">{s.name}</span>
        </div>

        {/* Barra segmentada macOS */}
        {osKey === "macos" && (
          <div className="flex items-center gap-1 px-1.5 py-0.5 rounded bg-black/30 border border-white/10">
            <span className="px-1.5 py-0.5 rounded text-[8px] font-bold" style={{ backgroundColor: `${s.accent}28`, color: s.accent }}>
              Resumen
            </span>
            <span className="text-[8px] text-white/50">CPU</span>
            <span className="text-[8px] text-white/50">GPU</span>
          </div>
        )}

        {/* Controles Windows / Linux */}
        {osKey !== "macos" && (
          <div className="flex items-center gap-1 text-[8px] text-white/55 font-mono-tabular">
            <span>─</span>
            <span>□</span>
            <span>×</span>
          </div>
        )}
      </div>

      {/* Cuerpo: Rail izquierdo + Stage telemetría */}
      <div className="flex-1 flex min-h-0">
        <div
          className={`${large ? "w-32" : "w-20"} p-1.5 border-r flex flex-col gap-1 shrink-0`}
          style={{ backgroundColor: s.rail, borderColor: s.border }}
        >
          {["Resumen", "CPU/RAM", "GPU", "Discos"].map((lbl, idx) => (
            <div
              key={lbl}
              className="relative flex items-center justify-between px-1.5 py-1 rounded text-[8px] font-medium"
              style={{
                backgroundColor: idx === 0 ? s.card : "transparent",
                color: idx === 0 ? "#ffffff" : "rgba(255,255,255,0.5)",
              }}
            >
              {idx === 0 && osKey !== "macos" && (
                <span className="absolute left-0 top-1 bottom-1 w-[2.5px] rounded-full" style={{ backgroundColor: s.accent }} />
              )}
              <span className="truncate pl-0.5">{lbl}</span>
              {osKey === "linux" && <span className="text-[7px] opacity-60 font-mono-tabular">[{idx + 1}]</span>}
            </div>
          ))}
        </div>

        <div className="flex-1 p-2 flex flex-col gap-1.5 min-w-0">
          <div className="grid grid-cols-3 gap-1.5">
            {[
              ["SALUD", "100/100", s.ok],
              ["CPU", "24%", s.accent],
              ["RAM", "58%", "#a855f7"],
            ].map(([k, v, col]) => (
              <div
                key={k}
                className="p-1.5 rounded-lg border"
                style={{ backgroundColor: s.card, borderColor: s.border }}
              >
                <div className="text-[7px] text-white/45 font-mono-tabular">{k}</div>
                <div className="text-[10px] font-bold font-mono-tabular" style={{ color: col }}>
                  {v}
                </div>
              </div>
            ))}
          </div>

          <div
            className="flex-1 rounded-lg border p-1.5 flex flex-col justify-between"
            style={{ backgroundColor: s.card, borderColor: s.border }}
          >
            <div className="flex items-center justify-between text-[7.5px] text-white/60">
              <span>Osciloscopio en vivo</span>
              <span style={{ color: s.accent }}>{s.fontTag}</span>
            </div>
            <svg viewBox="0 0 180 34" className="w-full h-7">
              <path
                d="M2 24 L26 20 L52 14 L78 19 L106 10 L132 16 L158 11 L178 14"
                fill="none"
                stroke={s.accent}
                strokeWidth="2"
                strokeLinecap="round"
              />
              <path
                d="M2 16 L30 16 L60 15 L95 15 L130 14 L178 14"
                fill="none"
                stroke={s.ok}
                strokeWidth="1.6"
                strokeDasharray="3 2"
              />
            </svg>
          </div>
        </div>
      </div>
    </div>
  );
}
