import React, { useEffect, useMemo, useState } from "react";
import {
  Zap,
  Power,
  RefreshCw,
  Shield,
  HardDrive,
  Wifi,
  Play,
  Square,
  Sparkles,
  Trash2,
  Gauge,
  AlertTriangle,
  CheckCircle2,
  Cpu,
  Search,
  RotateCcw,
  Wrench,
  BatteryCharging,
  Flag,
  ArrowLeftRight,
  ExternalLink,
  Plus,
} from "lucide-react";
import { callApi, subscribeEvent } from "../lib/bridge";
import { useI18n } from "../i18n/context";
import {
  Badge,
  Button,
  Card,
  DataRow,
  KpiCard,
  LiveOscilloscope,
  MeterBar,
  Modal,
  OoklaGauge,
  SectionHeading,
} from "../components/Primitives";

export function GeneralView({
  hwState,
  live,
  cpuSeries,
  ramSeries,
  onNavigate,
  onRunExpress,
  onStartTreeBranch,
  onOpenVerdict,
}) {
  const { t } = useI18n();
  const hw = hwState?.hw || {};
  const score = Number(hwState?.score ?? 0);
  const deepReady = Boolean(hwState?.deep_ready);
  const evidencias = hwState?.evidencias || [];
  const refrig = hwState?.refrigeracion || "Analizando…";

  const alerts = evidencias.filter((e) => e.nivel === "err" || e.nivel === "warn");
  const tips = evidencias.filter((e) => e.nivel === "info");
  const scoreColor = score >= 80 ? "var(--ok)" : score >= 55 ? "var(--warn)" : "var(--err)";
  const esLaptop = hw.tipo_equipo === "laptop";

  // Licencia Windows (paridad exacta con ui/dashboard_tabs.py líneas 364-390)
  const lic = hw.licencia_windows && typeof hw.licencia_windows === "object" ? hw.licencia_windows : null;
  const licInfo = useMemo(() => {
    if (!lic) {
      return {
        mostrar: String(hw.so || "").toLowerCase().includes("windows"),
        valor: deepReady ? "No verificada" : "Auditando licencia Windows…",
        badge: deepReady ? "INFO" : "ESCANEANDO",
        tone: "info",
        detalle: "",
      };
    }
    const est = String(lic.estado || "No verificada");
    const pk = String(lic.partial_key || "").trim();
    const dias = lic.dias_restantes;
    let valor;
    if (lic.sospecha_kms && dias) {
      valor = `KMS No Oficial · Vence en ${dias} días${pk ? ` · …${pk}` : ""}`;
    } else {
      const uefiTag = lic.tiene_llave_uefi && String(lic.canal || "").startsWith("OEM") ? " (UEFI)" : "";
      valor = `${est}${uefiTag}${pk ? ` · …${pk}` : ""}`;
    }
    const rawTone = String(lic.tipo_badge || "info").toLowerCase();
    const tone = ["ok", "warn", "err", "info"].includes(rawTone) ? rawTone : "neutral";
    return {
      mostrar: Boolean(lic.aplicable) || String(hw.so || "").toLowerCase().includes("windows"),
      valor,
      badge: String(lic.etiqueta_badge || (lic.es_original ? "ORIGINAL" : "INFO")),
      tone,
      detalle: String(lic.detalle || "").trim(),
    };
  }, [lic, hw.so, deepReady]);

  const batD = hw.bateria_energia && typeof hw.bateria_energia === "object" ? hw.bateria_energia : {};
  const rstD = hw.puntos_restauracion && typeof hw.puntos_restauracion === "object" ? hw.puntos_restauracion : {};
  const lbD = hw.linea_base_diff && typeof hw.linea_base_diff === "object" ? hw.linea_base_diff : {};
  const mostrarBateria = Boolean(deepReady && esLaptop && batD.tiene_bateria);
  const batTxt =
    mostrarBateria && batD.salud_bateria_pct != null
      ? `${batD.salud_bateria_pct}% vida`
      : String(batD.plan_energia || "N/D").slice(0, 22);
  const rstOk = Boolean(rstD.ok) && !rstD.alerta_sin_reciente;

  const [beforeCompare, setBeforeCompare] = useState(null);
  const [markingBefore, setMarkingBefore] = useState(false);
  const [beforeMsg, setBeforeMsg] = useState("");

  useEffect(() => {
    let alive = true;
    callApi("baseline_get_comparison").then((r) => {
      if (alive && r?.ok) setBeforeCompare(r);
    });
    return () => {
      alive = false;
    };
  }, [score, hw.arranque_resumen?.habilitadas, hw.eventos_criticos?.total_criticos]);

  async function handleMarkBefore() {
    setMarkingBefore(true);
    const r = await callApi("baseline_mark_before", "Antes del servicio");
    setMarkingBefore(false);
    if (r?.ok) {
      setBeforeCompare({
        ok: true,
        origen: "manual",
        tiene_antes_manual: true,
        antes: r.antes,
        actual: r.actual,
        deltas: r.deltas,
      });
      setBeforeMsg(r.mensaje || "Punto 'Antes' guardado.");
    } else {
      setBeforeMsg(r?.error || "No se pudo guardar el punto de referencia.");
    }
  }

  const batHealth = batD.salud_bateria_pct != null ? Number(batD.salud_bateria_pct) : null;
  const batStatus =
    batHealth == null
      ? { label: t("battery.noRead"), tone: "info", advice: "—" }
      : batHealth >= 80
      ? { label: t("battery.optimal"), tone: "ok", advice: t("battery.adviceOptimal") }
      : batHealth >= 60
      ? { label: t("battery.moderate"), tone: "warn", advice: t("battery.adviceModerate") }
      : { label: t("battery.replace"), tone: "err", advice: t("battery.adviceReplace") };

  const compAntes = beforeCompare?.antes || lbD.referencia || lbD.previo || null;
  const compActual = beforeCompare?.actual || lbD.actual || {
    fecha: "Actual",
    health_score: score,
    c_libre_gb: (hw.particiones || []).find((p) => String(p.letra || "").toUpperCase().startsWith("C"))?.libre_gb ?? null,
    startup_habilitadas: hw.arranque_resumen?.habilitadas ?? 0,
    errores_14d: hw.eventos_criticos?.total_criticos ?? 0,
    bateria_salud_pct: batHealth,
  };
  const compDeltas = beforeCompare?.deltas || lbD.deltas || {};

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-4 gap-3">
        <KpiCard
          label={t("telemetry.healthTitle")}
          value={`${score}/100`}
          sub={deepReady ? t("common.ok") : t("common.loading")}
          toneColor={scoreColor}
        />
        <KpiCard
          label={t("telemetry.osTitle")}
          value={hw.so || t("common.loading")}
          sub={`Build ${hw.so_build || "N/A"} · Uptime ${hw.uptime || "N/A"}`}
          toneColor="var(--accent)"
        />
        <KpiCard
          label={t("telemetry.thermalTitle")}
          value={refrig}
          sub={`CPU: ${(live.cpu ?? hw.uso_cpu_total ?? 0).toFixed(1)}% · ${live.freq_ghz || hw.frecuencia_actual_ghz || 0} GHz`}
          toneColor="var(--ok)"
        />
        <KpiCard
          label={t("telemetry.obsTitle")}
          value={
            alerts.length > 0
              ? `${alerts.length} ${t("common.warning")}`
              : tips.length > 0
              ? `${tips.length} ${t("common.tip")}`
              : "0"
          }
          sub={
            alerts.length > 0
              ? tips.length
                ? `+ ${tips.length} ${t("common.tip")}`
                : t("tel.reviewSub")
              : t("tel.nominalSub")
          }
          toneColor={
            alerts.some((a) => a.nivel === "err")
              ? "var(--err)"
              : alerts.length > 0
              ? "var(--warn)"
              : "var(--ok)"
          }
        />
      </div>

      <div className="grid grid-cols-12 gap-4">
        <div className="col-span-7 space-y-4 min-w-0">
          <LiveOscilloscope
            cpuSeries={cpuSeries}
            ramSeries={ramSeries}
            cpuNow={live.cpu ?? hw.uso_cpu_total ?? 0}
            ramNow={live.ram ?? hw.ram_uso_pct ?? 0}
          />

          <Card>
            <SectionHeading
              title={t("telemetry.moboCard")}
              badge={!deepReady && <Badge tone="info">{t("common.loading")}</Badge>}
            />
            <div className="divide-y divide-[var(--border)]/50">
              <DataRow
                label={t("telemetry.deviceType")}
                value={esLaptop ? t("telemetry.laptop") : t("telemetry.desktop")}
                badge={<Badge tone="info">{esLaptop ? "LAPTOP" : "PC"}</Badge>}
              />
              <DataRow
                label={t("telemetry.commercialModel")}
                value={hw.equipo_modelo_comercial || `${hw.mb_fabricante || "?"} ${hw.mb_modelo || "?"}`}
                badge={
                  <Badge tone={hw.equipo_es_oem ? "info" : "neutral"}>
                    {hw.equipo_es_oem ? "OEM" : "CUSTOM"}
                  </Badge>
                }
              />
              <DataRow label={t("telemetry.moboVendor")} value={hw.mb_fabricante || "N/D"} />
              <DataRow
                label={t("telemetry.moboModel")}
                value={hw.mb_modelo || "N/D"}
                badge={<Badge tone="info">{esLaptop ? t("tel.pcbLap") : t("tel.pcbDesk")}</Badge>}
              />
              <DataRow label={t("telemetry.biosVendor")} value={hw.bios_fabricante || hw.mb_fabricante || "N/D"} />
              <DataRow label={t("telemetry.biosFirmware")} value={`v${hw.bios_version || "N/D"} [${hw.bios_fecha || "N/D"}]`} />
              <DataRow label={t("telemetry.cooling")} value={refrig} />
              <DataRow label={t("telemetry.cpuMain")} value={hw.nombre_cpu || "N/D"} />
              <DataRow label={t("telemetry.gpuMain")} value={hw.gpu_principal || t("common.loading")} />
              <DataRow
                label={t("telemetry.ramMain")}
                value={`${hw.ram_total_mb || "?"} (${hw.ram_tipo || "DDR"}${hw.ram_velocidad_mhz || hw.ram_velocidad ? ` ${hw.ram_velocidad_mhz || hw.ram_velocidad} MHz` : ""})`}
              />
              {licInfo.mostrar && (
                <div className="py-1.5">
                  <DataRow
                    label={t("telemetry.winLicense")}
                    value={licInfo.valor}
                    badge={<Badge tone={licInfo.tone}>{licInfo.badge}</Badge>}
                  />
                  {licInfo.detalle && (
                    <div className="text-[11px] text-[var(--text-dim)] leading-snug mt-0.5 pl-0.5">
                      {licInfo.detalle}
                    </div>
                  )}
                </div>
              )}
            </div>
          </Card>
        </div>

        <div className="col-span-5 space-y-4 min-w-0">
          <Card>
            <SectionHeading
              title={t("telemetry.liveObs")}
              badge={<Badge tone={score >= 80 ? "ok" : score >= 55 ? "warn" : "err"}>{score}%</Badge>}
            />
            <MeterBar label={t("header.healthScore")} pct={score} rightText={`${score}/100`} warn={101} err={101} />

            <div className="mt-4 space-y-2 max-h-[250px] overflow-y-auto pr-1">
              {evidencias.length === 0 ? (
                <div className="flex items-center gap-2.5 p-3 rounded-lg bg-[var(--ok-soft)] border border-[var(--ok)]/30 text-[12px] text-[var(--ok)]">
                  <CheckCircle2 className="w-4 h-4 shrink-0" />
                  {t("telemetry.allNominal")}
                </div>
              ) : (
                [...evidencias]
                  .sort((a, b) => ({ err: 0, warn: 1, info: 2 }[a.nivel] ?? 2) - ({ err: 0, warn: 1, info: 2 }[b.nivel] ?? 2))
                  .map((ev, idx) => {
                    const tone = ev.nivel === "err" ? "err" : ev.nivel === "warn" ? "warn" : "info";
                    const cod0 = Array.isArray(ev.codigos) && ev.codigos.length > 0 ? ev.codigos[0] : null;
                    return (
                      <div
                        key={idx}
                        className="flex items-center justify-between gap-2.5 p-2.5 rounded-lg bg-[var(--surface)] border border-[var(--border)]"
                      >
                        <div className="flex items-center gap-2 min-w-0">
                          <Badge tone={tone}>
                            {ev.nivel === "err" ? t("common.critical") : ev.nivel === "warn" ? t("common.warning") : t("common.tip")}
                          </Badge>
                          <span className="text-[12px] text-[var(--text)] leading-snug" title={ev.texto}>
                            {ev.texto}
                          </span>
                        </div>
                        {cod0 != null ? (
                          <Button
                            size="xs"
                            variant={ev.nivel === "err" ? "warn" : "surface"}
                            onClick={() => (onOpenVerdict ? onOpenVerdict(cod0) : onStartTreeBranch(0))}
                          >
                            {t("telemetry.diagnoseBtn")}
                          </Button>
                        ) : ev.rama !== undefined && ev.rama !== null ? (
                          <Button
                            size="xs"
                            variant={ev.nivel === "err" ? "warn" : "surface"}
                            onClick={() => onStartTreeBranch(ev.rama)}
                          >
                            {t("telemetry.diagnoseBtn")}
                          </Button>
                        ) : null}
                      </div>
                    );
                  })
              )}
            </div>

            <div className="mt-4 p-3 rounded-lg bg-[var(--surface)] border border-[var(--border)] text-[11.5px] font-mono-tabular text-[var(--text-sec)] space-y-1">
              <div className="text-[10.5px] font-semibold text-[var(--accent)]">{t("telemetry.activeSensors")}</div>
              <div>
                • S.M.A.R.T.: {hw.smart_estado || "OK"} · {t("tel.events14d")}: {hw.eventos_criticos?.total_criticos ?? 0}
              </div>
              <div>
                • {mostrarBateria ? t("tel.batEnergy") : t("tel.pwrPlan")}: {batTxt} · {t("tel.pnpErr")}: {hw.pnp_reinicio?.errores_criticos ?? 0}
              </div>
              <div>
                • {t("tel.stActiveN", { n: hw.arranque_resumen?.habilitadas ?? 0, s: hw.arranque_resumen?.sospechosas ?? 0 })} · {t("tel.backup")}:{" "}
                <strong className={rstOk ? "text-[var(--ok)]" : "text-[var(--warn)]"}>{rstOk ? "OK" : t("common.review")}</strong>
              </div>
              {lbD.resumen && <div className="text-[var(--accent)] pt-0.5">• {t("tel.baseline")}: {lbD.resumen}</div>}
            </div>

            <div className="mt-4 grid grid-cols-2 gap-2">
              <Button variant="primary" size="md" onClick={onRunExpress}>
                <Zap className="w-3.5 h-3.5" /> {t("telemetry.expressDiagBtn")}
              </Button>
              <Button variant="surface" size="md" onClick={() => onNavigate("Inicio & Respaldo")}>
                <Power className="w-3.5 h-3.5" /> {t("nav.startupRestore")}
              </Button>
            </div>
          </Card>
        </div>
      </div>

      {/* Ficha de Batería (solo laptops verificadas) + Comparador Antes vs Después del Servicio */}
      <div className={`grid gap-4 ${mostrarBateria ? "grid-cols-12" : "grid-cols-1"}`}>
        {mostrarBateria && (
          <Card className="col-span-5">
            <SectionHeading
              title={t("battery.title")}
              subtitle={
                batD.conectada
                  ? t("battery.connected", { pct: batD.carga_pct ?? "?" })
                  : t("battery.onBattery", { pct: batD.carga_pct ?? "?" })
              }
              badge={<Badge tone={batStatus.tone}>{batStatus.label}</Badge>}
            />
            {batHealth != null ? (
              <MeterBar
                label={t("battery.healthMeter")}
                pct={Math.min(100, Math.max(0, batHealth))}
                rightText={`${batHealth.toFixed(1)}%`}
                warn={101}
                err={101}
              />
            ) : (
              <div className="text-[12px] text-[var(--text-dim)] mb-2">
                {t("battery.noRead")}
              </div>
            )}
            <div className="grid grid-cols-3 gap-2 mt-3">
              <div className="p-2.5 rounded-lg bg-[var(--surface)] border border-[var(--border)]">
                <div className="text-[10.5px] text-[var(--text-dim)]">{t("battery.designCap")}</div>
                <div className="text-[13px] font-semibold font-mono-tabular text-[var(--text)]">
                  {batD.design_mwh ? `${Number(batD.design_mwh).toLocaleString()} mWh` : "N/D"}
                </div>
              </div>
              <div className="p-2.5 rounded-lg bg-[var(--surface)] border border-[var(--border)]">
                <div className="text-[10.5px] text-[var(--text-dim)]">{t("battery.fullCap")}</div>
                <div className="text-[13px] font-semibold font-mono-tabular text-[var(--accent)]">
                  {batD.full_mwh ? `${Number(batD.full_mwh).toLocaleString()} mWh` : "N/D"}
                </div>
              </div>
              <div className="p-2.5 rounded-lg bg-[var(--surface)] border border-[var(--border)]">
                <div className="text-[10.5px] text-[var(--text-dim)]">{t("battery.cycles")}</div>
                <div className="text-[13px] font-semibold font-mono-tabular text-[var(--text)]">
                  {batD.ciclos != null ? batD.ciclos : "N/D"}
                </div>
              </div>
            </div>
            <div className="mt-3 p-2.5 rounded-lg bg-[var(--surface)] border border-[var(--border)] text-[11.5px] text-[var(--text-sec)] flex items-start gap-2">
              <BatteryCharging className="w-4 h-4 shrink-0 text-[var(--accent)] mt-0.5" />
              <span>{batStatus.advice}</span>
            </div>
          </Card>
        )}

        <Card className={mostrarBateria ? "col-span-7" : ""}>
          <SectionHeading
            title={t("compare.title")}
            subtitle={compAntes ? `${compAntes.fecha}` : t("compare.hint")}
            right={
              <Button size="xs" variant="primary" disabled={markingBefore} onClick={handleMarkBefore}>
                <Flag className="w-3.5 h-3.5" />
                {markingBefore ? t("compare.saving") : t("compare.markBefore")}
              </Button>
            }
          />
          {beforeMsg && (
            <div className="mb-2.5 px-2.5 py-1.5 rounded-lg bg-[var(--accent)]/12 border border-[var(--accent)]/30 text-[11.5px] text-[var(--accent)]">
              {beforeMsg}
            </div>
          )}
          <div className="grid grid-cols-4 gap-2.5">
            {[
              {
                label: t("compare.healthScore"),
                before: compAntes?.health_score != null ? `${compAntes.health_score}` : "—",
                after: `${compActual?.health_score ?? score}`,
                delta: compDeltas.health_score,
                unit: " pts",
                goodPositive: true,
              },
              {
                label: t("compare.freeSpaceC"),
                before: compAntes?.c_libre_gb != null ? `${compAntes.c_libre_gb} GB` : "—",
                after: compActual?.c_libre_gb != null ? `${compActual.c_libre_gb} GB` : "—",
                delta: compDeltas.c_libre_gb,
                unit: " GB",
                goodPositive: true,
              },
              {
                label: t("compare.startupApps"),
                before: compAntes?.startup_habilitadas != null ? `${compAntes.startup_habilitadas}` : "—",
                after: `${compActual?.startup_habilitadas ?? 0}`,
                delta: compDeltas.startup_habilitadas,
                unit: "",
                goodPositive: false,
              },
              {
                label: t("compare.criticalErrors14d"),
                before: compAntes?.errores_14d != null ? `${compAntes.errores_14d}` : "—",
                after: `${compActual?.errores_14d ?? 0}`,
                delta: compDeltas.errores_14d,
                unit: "",
                goodPositive: false,
              },
            ].map((m) => {
              const hasDelta = m.delta != null && Number.isFinite(Number(m.delta)) && Number(m.delta) !== 0;
              const numDelta = Number(m.delta || 0);
              const isGood = m.goodPositive ? numDelta > 0 : numDelta < 0;
              const tone = !hasDelta ? "neutral" : isGood ? "ok" : "warn";
              return (
                <div key={m.label} className="p-2.5 rounded-xl bg-[var(--surface)] border border-[var(--border)]">
                  <div className="text-[10.5px] text-[var(--text-dim)]">{m.label}</div>
                  <div className="mt-1 flex items-baseline justify-between gap-1 font-mono-tabular">
                    <span className="text-[11.5px] text-[var(--text-sec)]">{m.before}</span>
                    <ArrowLeftRight className="w-3 h-3 text-[var(--text-dim)] shrink-0" />
                    <span className="text-[13.5px] font-bold text-[var(--text)]">{m.after}</span>
                  </div>
                  <div className="mt-1.5">
                    <Badge tone={tone}>
                      {hasDelta ? `${numDelta > 0 ? "+" : ""}${numDelta}${m.unit}` : t("compare.noChange")}
                    </Badge>
                  </div>
                </div>
              );
            })}
          </div>
        </Card>
      </div>
    </div>
  );
}

export function CpuRamView({ hwState, live }) {
  const { t } = useI18n();
  const hw = hwState?.hw || {};
  const cores = live.cores?.length ? live.cores : hw.uso_por_nucleo || [];
  const modulos = hw.ram_modulos || [];
  const esDual = (hw.ram_ranuras_ocupadas || 0) >= 2;

  return (
    <div className="grid grid-cols-2 gap-4">
      <Card>
        <SectionHeading
          title={t("tel.cpuCard")}
          subtitle={hw.nombre_cpu || "CPU"}
          badge={<Badge tone="info">{hw.nucleos_fisicos || "?"}C / {hw.nucleos || "?"}T</Badge>}
        />
        <div className="grid grid-cols-3 gap-2 mb-3">
          {[
            ["Code Name", hw.cpu_codename || "N/D", "text-[var(--accent)]"],
            ["Socket", hw.cpu_socket || "N/D", "text-[var(--text)]"],
            ["Tech · TDP", `${hw.cpu_tecnologia_nm || "?"} · ${hw.cpu_tdp_max_w || "?"}`, "text-[var(--ok)]"],
            [
              t("tel.clockNow"),
              hw.frecuencia_actual_mhz > 0
                ? `${Math.round(hw.frecuencia_actual_mhz)} MHz`
                : `${live.freq_ghz || hw.frecuencia_actual_ghz || "?"} GHz`,
              "text-[var(--accent)]",
            ],
            ["Multiplicador", hw.cpu_multiplicador || "N/D", "text-[var(--text)]"],
            ["Bus · VCore", `${Number(hw.cpu_bus_mhz || 100).toFixed(1)} MHz · ${hw.cpu_voltaje_v || "N/D"}`, "text-[var(--warn)]"],
            ["Fam / Mod / Step", `${hw.cpu_family || "?"} / ${hw.cpu_model || "?"} / ${hw.cpu_stepping || "?"}`, "text-[var(--text-sec)]"],
            [t("tel.caches"), `${hw.cpu_l1_cache || "?"} / ${hw.cpu_l2_cache || "?"} / ${hw.cpu_l3_cache || "?"}`, "text-[var(--text)]"],
            [
              "VT-x / AMD-V",
              hw.cpu_virtualizacion === true ? "✔ Activa" : hw.cpu_virtualizacion === false ? "✖ Inactiva" : "N/D",
              hw.cpu_virtualizacion === true ? "text-[var(--ok)]" : hw.cpu_virtualizacion === false ? "text-[var(--warn)]" : "text-[var(--text-dim)]",
            ],
          ].map(([k, v, cls]) => (
            <div key={k} className="p-2 rounded-lg bg-[var(--surface)] border border-[var(--border)]">
              <div className="text-[10px] text-[var(--text-dim)] uppercase tracking-wide">{k}</div>
              <div className={`font-mono-tabular text-[12px] font-semibold truncate mt-0.5 ${cls}`}>{v}</div>
            </div>
          ))}
        </div>

        <div className="p-2.5 rounded-lg bg-[var(--surface)] border border-[var(--border)] mb-3">
          <div className="text-[10px] font-semibold text-[var(--accent)] uppercase tracking-wide">
            Instrucciones Soportadas (ISA)
          </div>
          <div className="font-mono-tabular text-[11px] text-[var(--text-sec)] mt-0.5 leading-relaxed">
            {(hw.cpu_isa_flags || []).length > 0 ? hw.cpu_isa_flags.join(" · ") : "N/D"}
          </div>
        </div>

        <MeterBar
          label="Carga global de CPU"
          pct={live.cpu ?? hw.uso_cpu_total ?? 0}
          rightText={`${Number(live.cpu ?? hw.uso_cpu_total ?? 0).toFixed(1)}%`}
        />

        <div className="mt-4">
          <div className="text-[11px] font-semibold text-[var(--accent)] mb-2">
            {t("tel.coresLive", { n: cores.length })}
          </div>
          <div className="grid grid-cols-2 gap-2 max-h-[260px] overflow-y-auto pr-1">
            {cores.map((pct, i) => (
              <div key={i} className="p-2 rounded-md bg-[var(--surface)] border border-[var(--border)]">
                <MeterBar label={`Core #${i}`} pct={pct} rightText={`${Math.round(pct)}%`} warn={75} err={92} />
              </div>
            ))}
          </div>
        </div>
      </Card>

      <Card>
        <SectionHeading
          title={t("tel.ramCard")}
          badge={<Badge tone="ok">{hw.ram_tipo || "DDR"} @ {hw.ram_velocidad_mhz || hw.ram_velocidad || "?"}</Badge>}
        />
        <div className="grid grid-cols-3 gap-2 mb-4">
          <div className="p-2.5 rounded-lg bg-[var(--surface)] border border-[var(--border)]">
            <div className="text-[10.5px] text-[var(--text-dim)]">{t("tel.ramTotal")}</div>
            <div className="font-mono-tabular text-[13px] font-bold">{hw.ram_total_mb || "?"}</div>
          </div>
          <div className="p-2.5 rounded-lg bg-[var(--surface)] border border-[var(--border)]">
            <div className="text-[10.5px] text-[var(--text-dim)]">Disponible</div>
            <div className="font-mono-tabular text-[13px] font-bold text-[var(--ok)]">{hw.ram_disponible_mb || "?"}</div>
          </div>
          <div className="p-2.5 rounded-lg bg-[var(--surface)] border border-[var(--border)]">
            <div className="text-[10.5px] text-[var(--text-dim)]">Canal</div>
            <div className="font-mono-tabular text-[12.5px] font-bold" style={{ color: esDual ? "var(--ok)" : "var(--warn)" }}>
              {hw.ram_canal_modo || (esDual ? "Dual-Channel" : "Single-Channel")}
            </div>
          </div>
        </div>

        <MeterBar
          label={t("tel.ramUse")}
          pct={live.ram ?? hw.ram_uso_pct ?? 0}
          rightText={`${Number(live.ram ?? hw.ram_uso_pct ?? 0).toFixed(1)}%`}
          warn={75}
          err={90}
        />

        <div className="mt-4">
          <div className="text-[11px] font-semibold text-[var(--ok)] mb-2">
            {t("tel.ramMods")}
          </div>
          <div className="space-y-2 max-h-[300px] overflow-y-auto pr-1">
            {modulos.length === 0 ? (
              <div className="p-3 rounded-lg bg-[var(--surface)] border border-[var(--border)] text-[12px] text-[var(--text-dim)]">
                {t("tel.ramNoDet")}
              </div>
            ) : (
              modulos.map((m, idx) => (
                <div key={idx} className="p-3 rounded-lg bg-[var(--surface)] border border-[var(--border)]">
                  <div className="flex items-center justify-between mb-1">
                    <span className="font-semibold text-[12.5px]">
                      Slot #{idx + 1} · {m.ranura || "DIMM"} ({m.formato || "DIMM"})
                    </span>
                    <Badge tone="info">{m.capacidad_gb || "?"} GB</Badge>
                  </div>
                  <div className="text-[11.5px] text-[var(--text-sec)] font-mono-tabular space-y-0.5">
                    <div>
                      {m.fabricante || "OEM"} · {m.tipo || "?"} @ {m.velocidad_config_mhz || m.velocidad_mhz || "?"} MHz
                      {m.velocidad_mhz ? ` (Nominal: ${m.velocidad_mhz} MHz` : ""}
                      {m.voltaje_mv ? ` · ${(Number(m.voltaje_mv) / 1000).toFixed(2)} V` : ""}
                      {m.velocidad_mhz ? ")" : ""}
                    </div>
                    <div className="text-[11px] text-[var(--text-dim)]">
                      Part Number: {m.part_number || "N/D"} · Banco: {m.banco || "N/A"}
                    </div>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      </Card>
    </div>
  );
}

export function GpuView({ hwState }) {
  const { t } = useI18n();
  const gpus = hwState?.hw?.gpus || [];
  return (
    <div className="space-y-4">
      {gpus.length === 0 ? (
        <Card>
          <Badge tone="warn">{t("tel.gpuDet")}</Badge>
        </Card>
      ) : (
        gpus.map((g, idx) => {
          const vram = Number(g.vram_mb) || 0;
          return (
            <Card key={idx}>
              <SectionHeading
                title={g.nombre || `GPU #${idx + 1}`}
                subtitle={`#${idx + 1} · ${g.procesador || "N/A"}`}
                badge={<Badge tone={vram >= 2048 ? "ok" : "info"}>VRAM {vram || "?"} MB</Badge>}
              />
              <div className="grid grid-cols-3 gap-3 mb-3">
                <DataRow label={t("tel.gpuDrv")} value={g.driver_version || "N/A"} badge={<Badge tone="ok">WDDM</Badge>} />
                <DataRow
                  label={t("tel.gpuRes")}
                  value={g.resolucion ? `${g.resolucion}${g.refresh_hz ? ` @ ${g.refresh_hz} Hz` : ""}` : "N/D"}
                />
                <DataRow label="VRAM" value={`${vram || "?"} MB`} />
              </div>
              <MeterBar
                label={t("tel.gpuVram")}
                pct={vram > 0 ? Math.min(100, (vram / 16384) * 100) : 25}
                rightText={`${vram} MB`}
                warn={101}
                err={101}
              />
            </Card>
          );
        })
      )}
    </div>
  );
}

export function DisksView({ hwState, pushToast }) {
  const { t } = useI18n();
  const hw = hwState?.hw || {};
  const fisicos = hw.discos_fisicos || [];
  const partics = hw.particiones || [];
  const smartList = hw.smart_info?.discos || [];

  const [layout, setLayout] = useState(null);
  const [loadingLayout, setLoadingLayout] = useState(true);
  const [wizardMode, setWizardMode] = useState("shrink");
  const [sourceDrive, setSourceDrive] = useState("");
  const [sourceDisk, setSourceDisk] = useState(0);
  const [newSizeGb, setNewSizeGb] = useState(20);
  const [label, setLabel] = useState("Datos");
  const [newLetter, setNewLetter] = useState("AUTO");
  const [fsType, setFsType] = useState("NTFS");
  const [formatMode, setFormatMode] = useState("quick");
  const [confirmed, setConfirmed] = useState(false);
  const [creating, setCreating] = useState(false);
  const [formError, setFormError] = useState("");

  // Estado para Opción B: Formatear unidad secundaria / USB (triple candado)
  const [fmtDrive, setFmtDrive] = useState("");
  const [fmtLabel, setFmtLabel] = useState("Datos");
  const [fmtFs, setFmtFs] = useState("NTFS");
  const [fmtMode, setFmtMode] = useState("quick");
  const [fmtConfirmText, setFmtConfirmText] = useState("");
  const [fmtChecked, setFmtChecked] = useState(false);
  const [formatting, setFormatting] = useState(false);
  const [fmtError, setFmtError] = useState("");

  async function refreshLayout() {
    setLoadingLayout(true);
    setFormError("");
    const res = await callApi("disk_get_partition_layout");
    setLoadingLayout(false);
    setLayout(res || { ok: false, supported: false, disks: [], free_letters: [] });
    if (res?.ok && Array.isArray(res.disks)) {
      const shrinkList = [];
      const freeDisks = [];
      for (const d of res.disks) {
        if (Number(d.unallocated_gb || 0) >= 0.5) freeDisks.push(d);
        for (const p of d.partitions || []) {
          if (p.can_shrink) shrinkList.push(p);
        }
      }
      if (shrinkList.length > 0 && !shrinkList.some((p) => p.drive_letter === sourceDrive)) {
        const first = shrinkList[0];
        setSourceDrive(first.drive_letter);
        const defSz = Math.max(1, Math.min(20, Math.floor(Number(first.max_shrink_gb || 1))));
        setNewSizeGb(defSz);
      }
      if (freeDisks.length > 0) {
        setSourceDisk(Number(freeDisks[0].number || 0));
      }
      const fmtList = Array.isArray(res.formattable_volumes) ? res.formattable_volumes : [];
      if (fmtList.length > 0 && !fmtList.some((v) => v.drive_letter === fmtDrive)) {
        setFmtDrive(fmtList[0].drive_letter);
      }
    }
  }

  useEffect(() => {
    refreshLayout();
  }, []);

  const shrinkableParts = useMemo(() => {
    const arr = [];
    for (const d of layout?.disks || []) {
      for (const p of d.partitions || []) {
        if (p.can_shrink) arr.push({ ...p, diskNumber: d.number, diskName: d.name });
      }
    }
    return arr;
  }, [layout]);

  const disksWithFree = useMemo(
    () => (layout?.disks || []).filter((d) => Number(d.unallocated_gb || 0) >= 0.5),
    [layout]
  );

  const formattableVols = useMemo(
    () => (Array.isArray(layout?.formattable_volumes) ? layout.formattable_volumes : []),
    [layout]
  );

  const selectedPart = shrinkableParts.find((p) => p.drive_letter === sourceDrive) || shrinkableParts[0] || null;
  const selectedDisk = disksWithFree.find((d) => Number(d.number) === Number(sourceDisk)) || disksWithFree[0] || null;
  const selectedFmtVol = formattableVols.find((v) => v.drive_letter === fmtDrive) || formattableVols[0] || null;
  const targetIsSsd =
    wizardMode === "shrink"
      ? Boolean(selectedPart?.is_ssd)
      : wizardMode === "unallocated"
      ? Boolean(selectedDisk?.is_ssd)
      : Boolean(selectedFmtVol?.is_ssd);
  const maxAllowedGb =
    wizardMode === "shrink"
      ? Number(selectedPart?.max_shrink_gb || 0)
      : Number(selectedDisk?.unallocated_gb || 0);
  const clampedSizeGb = maxAllowedGb >= 1 ? Math.max(1, Math.min(Number(newSizeGb || 1), maxAllowedGb)) : 0;

  async function handleCreatePartition() {
    setFormError("");
    if (clampedSizeGb < 1 || maxAllowedGb < 1) {
      setFormError(t("part.errInvalid"));
      return;
    }
    const cleanLabel = String(label || "Datos").replace(/[^A-Za-z0-9 _-]/g, "").trim() || "Datos";
    setCreating(true);
    const res = await callApi("disk_create_partition", {
      modo: wizardMode,
      drive_letter: wizardMode === "shrink" ? selectedPart?.drive_letter || "" : "",
      disk_number: wizardMode === "unallocated" ? selectedDisk?.number : null,
      size_gb: Number(clampedSizeGb.toFixed(1)),
      new_letter: newLetter === "AUTO" ? "" : newLetter,
      label: cleanLabel.slice(0, 32),
      fs: fsType,
      format_mode: formatMode,
    });
    setCreating(false);
    if (res?.ok) {
      setConfirmed(false);
      pushToast?.(t("part.launched"), "ok");
    } else {
      setFormError(res?.error || t("part.errInvalid"));
    }
  }

  async function handleFormatVolume() {
    setFmtError("");
    if (!selectedFmtVol) return;
    const dl = selectedFmtVol.drive_letter;
    const phrase = `FORMATEAR ${dl}:`;
    if (fmtConfirmText.trim().toUpperCase() !== phrase) {
      setFmtError(t("fmt.errConfirm", { phrase }));
      return;
    }
    if (fmtFs === "FAT32" && Number(selectedFmtVol.size_gb || 0) > 32) {
      setFmtError(t("fmt.fat32Cap"));
      return;
    }
    const cleanLabel = String(fmtLabel || "Datos").replace(/[^A-Za-z0-9 _-]/g, "").trim() || "Datos";
    setFormatting(true);
    const res = await callApi("disk_format_volume", {
      drive_letter: dl,
      label: cleanLabel.slice(0, 32),
      fs: fmtFs,
      format_mode: fmtMode,
      confirm_text: fmtConfirmText.trim().toUpperCase(),
    });
    setFormatting(false);
    if (res?.ok) {
      setFmtConfirmText("");
      setFmtChecked(false);
      pushToast?.(t("fmt.launched", { drive: dl }), "ok");
    } else {
      setFmtError(res?.error || t("part.errInvalid"));
    }
  }

  async function handleOpenDiskMgmt() {
    const res = await callApi("disk_open_diskmgmt");
    if (res?.ok) pushToast?.(t("part.winOpened"), "info");
    else if (res?.error) pushToast?.(res.error, "warn");
  }

  const presets = [10, 20, 50, 100].filter((gb) => gb <= Math.floor(maxAllowedGb));

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-12 gap-4">
        <Card className="col-span-5">
          <SectionHeading title={t("tel.dskT")} badge={<Badge tone="info">{t("tel.dskUnit", { n: fisicos.length })}</Badge>} />
          <div className="space-y-2.5">
            {fisicos.length === 0 ? (
              <div className="text-[12px] text-[var(--text-dim)] p-3 rounded-lg bg-[var(--surface)] border border-[var(--border)]">
                {t("tel.dskLoad")}
              </div>
            ) : (
              fisicos.map((d, idx) => {
                const modLow = String(d.modelo || "").toLowerCase();
                const sm =
                  smartList.find(
                    (x) =>
                      x &&
                      typeof x === "object" &&
                      modLow &&
                      (modLow.slice(0, 12).includes(String(x.modelo || "").toLowerCase().slice(0, 12)) ||
                        String(x.modelo || "").toLowerCase().includes(modLow.slice(0, 12)))
                  ) || smartList[idx];
                const isSsd = /SSD|NVME/i.test(String(d.tipo || ""));
                const saludS = String(sm?.salud || "Healthy");
                const errIo = Number(sm?.errores_io || 0);
                const smColor =
                  saludS.toLowerCase() === "unhealthy" || sm?.predict_fail
                    ? "text-[var(--err)]"
                    : saludS.toLowerCase() === "warning" || errIo > 0
                    ? "text-[var(--warn)]"
                    : "text-[var(--ok)]";
                return (
                  <div key={idx} className="p-3 rounded-lg bg-[var(--surface)] border border-[var(--border)] space-y-1.5">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-[12.5px] truncate">{d.modelo || "Disco"}</span>
                      <Badge tone={isSsd ? "ok" : "warn"}>{d.tipo || "Disco"}</Badge>
                    </div>
                    <div className="text-[11.5px] text-[var(--text-sec)] font-mono-tabular">
                      {t("tel.dskInt")}: {d.interfaz || "?"} · {t("tel.dskCap")}: {d.capacidad_gb || "?"} GB
                    </div>
                    {sm && (
                      <div className={`text-[11px] font-mono-tabular ${smColor}`}>
                        S.M.A.R.T.: {saludS}
                        {sm.vida_restante_pct != null ? ` · ${t("tel.dskLife")}: ${sm.vida_restante_pct}%` : ""}
                        {sm.temp_c != null ? ` · Temp: ${sm.temp_c}°C` : ""}
                        {sm.horas != null ? ` · ${t("tel.dskHrs")}: ${sm.horas} h` : ""}
                        {errIo > 0 ? ` · I/O Err: ${errIo}` : ""}
                      </div>
                    )}
                  </div>
                );
              })
            )}
          </div>
        </Card>

        <Card className="col-span-7">
          <SectionHeading title={t("tel.ptT")} badge={<Badge tone="ok">{partics.length}</Badge>} />
          <div className="space-y-3">
            {partics.map((p, idx) => {
              const uso = Number(p.uso_pct ?? p.porcentaje ?? 0);
              const tone = uso >= 90 ? "err" : uso >= 80 ? "warn" : "ok";
              return (
                <div key={idx} className="p-3.5 rounded-lg bg-[var(--surface)] border border-[var(--border)] space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-[13px]">
                      {p.letra || p.dispositivo || "?"} ({p.fs || "NTFS"})
                    </span>
                    <Badge tone={tone}>{uso >= 90 ? t("tel.ptSat") : uso >= 80 ? t("tel.ptHigh") : t("tel.ptOk")}</Badge>
                  </div>
                  <MeterBar
                    label={t("tel.usedOf", { u: p.usado_gb, t: p.total_gb })}
                    pct={uso}
                    rightText={t("tel.freeLbl", { f: p.libre_gb, p: uso.toFixed(1) })}
                    warn={80}
                    err={90}
                  />
                </div>
              );
            })}
          </div>
        </Card>
      </div>

      {/* Asistente seguro de particiones (Windows) */}
      <Card className="space-y-4">
        <SectionHeading
          title={t("part.title")}
          subtitle={t("part.sub")}
          badge={<Badge tone="info">Windows · UAC</Badge>}
          right={
            <div className="flex items-center gap-2">
              <Button size="xs" variant="surface" onClick={refreshLayout} disabled={loadingLayout}>
                <RefreshCw className={`w-3.5 h-3.5 ${loadingLayout ? "animate-spin" : ""}`} /> {t("common.refresh")}
              </Button>
              <Button size="xs" variant="surface" onClick={handleOpenDiskMgmt}>
                <ExternalLink className="w-3.5 h-3.5" /> {t("part.openWin")}
              </Button>
            </div>
          }
        />

        {loadingLayout ? (
          <div className="p-4 rounded-xl bg-[var(--surface)] border border-[var(--border)] text-[12px] text-[var(--text-dim)]">
            {t("part.loading")}
          </div>
        ) : !layout?.supported ? (
          <div className="p-4 rounded-xl bg-[var(--surface)] border border-[var(--border)] text-[12px] text-[var(--text-dim)]">
            {t("part.unsupported")}
          </div>
        ) : (
          <div className="space-y-4">
            {/* Mapa visual de discos y particiones */}
            <div className="space-y-3">
              {(layout.disks || []).map((disk) => {
                const total = Math.max(1, Number(disk.size_gb || 1));
                const unalloc = Number(disk.unallocated_gb || 0);
                return (
                  <div key={disk.number} className="p-3 rounded-xl bg-[var(--surface)] border border-[var(--border)] space-y-2">
                    <div className="flex flex-wrap items-center justify-between gap-2 text-[12px]">
                      <div className="flex items-center gap-2 font-semibold text-[var(--text)]">
                        <HardDrive className="w-4 h-4 text-[var(--accent)]" />
                        <span>Disco {disk.number} · {disk.name}</span>
                      </div>
                      <div className="flex items-center gap-2 font-mono-tabular text-[11px] text-[var(--text-sec)]">
                        <Badge tone="neutral">{disk.style}</Badge>
                        <span>{disk.size_gb.toFixed(1)} GB</span>
                        {unalloc >= 0.5 && (
                          <Badge tone="ok">{t("part.unallocMeta", { gb: unalloc.toFixed(1) })}</Badge>
                        )}
                      </div>
                    </div>

                    <div className="flex w-full h-9 rounded-lg overflow-hidden border border-[var(--border-strong)] bg-[var(--card)] gap-[2px] p-[2px]">
                      {(disk.partitions || []).map((p) => {
                        const pct = Math.max(5, (Number(p.size_gb || 0) / total) * 100);
                        const hasLetter = Boolean(p.drive_letter);
                        const isSel = wizardMode === "shrink" && hasLetter && p.drive_letter === selectedPart?.drive_letter;
                        const bgClass = !hasLetter
                          ? "bg-slate-600/40 text-slate-300"
                          : p.can_shrink
                          ? isSel
                            ? "bg-[var(--accent)] text-[#04121a] font-bold"
                            : "bg-sky-500/25 text-[var(--text)] hover:bg-sky-500/40 cursor-pointer"
                          : "bg-amber-500/25 text-[var(--text)]";
                        return (
                          <button
                            key={p.partition_number}
                            type="button"
                            disabled={!p.can_shrink}
                            onClick={() => {
                              if (p.can_shrink) {
                                setWizardMode("shrink");
                                setSourceDrive(p.drive_letter);
                                setNewSizeGb(Math.max(1, Math.min(20, Math.floor(Number(p.max_shrink_gb || 1)))));
                                setFormError("");
                              }
                            }}
                            style={{ flexGrow: pct, flexBasis: 0 }}
                            title={
                              hasLetter
                                ? `${p.drive_letter}: ${p.size_gb.toFixed(1)} GB (${p.fs || "?"}) — ${p.free_gb.toFixed(1)} GB`
                                : `${t("part.system")} (${p.type}) · ${p.size_gb.toFixed(2)} GB`
                            }
                            className={`h-full rounded-[5px] px-1.5 text-[10.5px] font-mono-tabular flex items-center justify-center truncate transition-colors ${bgClass}`}
                          >
                            {hasLetter ? `${p.drive_letter}: ${Math.round(p.size_gb)}G` : p.size_gb >= 1 ? `${p.type.slice(0, 4)}` : ""}
                          </button>
                        );
                      })}
                      {unalloc >= 0.5 && (
                        <button
                          type="button"
                          onClick={() => {
                            setWizardMode("unallocated");
                            setSourceDisk(disk.number);
                            setNewSizeGb(Math.max(1, Math.floor(unalloc)));
                            setFormError("");
                          }}
                          style={{ flexGrow: Math.max(8, (unalloc / total) * 100), flexBasis: 0 }}
                          className={`h-full rounded-[5px] px-2 text-[10.5px] font-mono-tabular flex items-center justify-center truncate border border-dashed cursor-pointer ${
                            wizardMode === "unallocated" && Number(selectedDisk?.number) === Number(disk.number)
                              ? "border-emerald-400 bg-emerald-500/30 text-[var(--ok)] font-bold"
                              : "border-emerald-500/50 bg-emerald-500/15 text-[var(--ok)]"
                          }`}
                        >
                          + {unalloc.toFixed(1)}G
                        </button>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>

            {/* Selector de modo */}
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => { setWizardMode("shrink"); setFormError(""); }}
                className={`px-3 py-1.5 rounded-lg text-[12px] font-semibold border cursor-pointer transition-colors ${
                  wizardMode === "shrink"
                    ? "bg-[var(--accent)] text-[#04121a] border-[var(--accent)]"
                    : "bg-[var(--surface)] text-[var(--text-sec)] border-[var(--border-strong)] hover:text-[var(--text)]"
                }`}
              >
                {t("part.tabShrink")}
              </button>
              <button
                type="button"
                onClick={() => { setWizardMode("unallocated"); setFormError(""); }}
                className={`px-3 py-1.5 rounded-lg text-[12px] font-semibold border cursor-pointer transition-colors ${
                  wizardMode === "unallocated"
                    ? "bg-[var(--accent)] text-[#04121a] border-[var(--accent)]"
                    : "bg-[var(--surface)] text-[var(--text-sec)] border-[var(--border-strong)] hover:text-[var(--text)]"
                }`}
              >
                {t("part.tabFree")} {disksWithFree.length > 0 ? `(${disksWithFree.length})` : ""}
              </button>
              <button
                type="button"
                onClick={() => { setWizardMode("format"); setFmtError(""); }}
                className={`px-3 py-1.5 rounded-lg text-[12px] font-semibold border cursor-pointer transition-colors ${
                  wizardMode === "format"
                    ? "bg-[var(--err)] text-white border-[var(--err)]"
                    : "bg-[var(--surface)] text-[var(--err)] border-[var(--err)]/40 hover:bg-[var(--err-soft)]"
                }`}
              >
                {t("fmt.tabFormat")} {formattableVols.length > 0 ? `(${formattableVols.length})` : ""}
              </button>
            </div>

            {wizardMode === "format" ? (
              formattableVols.length === 0 ? (
                <div className="p-3.5 rounded-xl bg-[var(--surface)] border border-[var(--border)] text-[12px] text-[var(--text-dim)] flex items-center gap-2">
                  <Shield className="w-4 h-4 text-[var(--ok)] shrink-0" />
                  <span>{t("fmt.noVolumes")}</span>
                </div>
              ) : (() => {
                const dl = selectedFmtVol?.drive_letter || "";
                const phrase = `FORMATEAR ${dl}:`;
                const phraseOk = fmtConfirmText.trim().toUpperCase() === phrase;
                const fatBlocked = fmtFs === "FAT32" && Number(selectedFmtVol?.size_gb || 0) > 32;
                return (
                  <div className="p-4 rounded-xl bg-[var(--err-soft)]/50 border border-[var(--err)]/45 space-y-4">
                    <div className="p-3 rounded-lg bg-[var(--err-soft)] border border-[var(--err)]/40 text-[12px] text-[var(--err)] flex items-start gap-2">
                      <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                      <span>
                        {t("fmt.dangerWarn", {
                          drive: dl,
                          size: Number(selectedFmtVol?.size_gb || 0).toFixed(1),
                        })}
                      </span>
                    </div>

                    <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                      <div>
                        <label className="block text-[11px] text-[var(--text-dim)] mb-1">{t("fmt.targetVol")}</label>
                        <select
                          value={dl}
                          onChange={(e) => {
                            setFmtDrive(e.target.value);
                            setFmtConfirmText("");
                            setFmtChecked(false);
                            setFmtError("");
                          }}
                          className="w-full h-9 px-2.5 rounded-lg bg-[var(--card)] border border-[var(--border-strong)] text-[12.5px] text-[var(--text)]"
                        >
                          {formattableVols.map((v) => (
                            <option key={v.drive_letter} value={v.drive_letter}>
                              {v.drive_letter}: {v.label ? `(${v.label}) ` : ""}· {v.size_gb.toFixed(1)} GB · {v.drive_type === "Removable" ? t("fmt.removable") : t("fmt.fixed")}
                            </option>
                          ))}
                        </select>
                      </div>

                      <div>
                        <label className="block text-[11px] text-[var(--text-dim)] mb-1">{t("part.label")}</label>
                        <input
                          value={fmtLabel}
                          maxLength={32}
                          onChange={(e) => setFmtLabel(e.target.value)}
                          placeholder="Datos"
                          className="w-full h-9 px-2.5 rounded-lg bg-[var(--card)] border border-[var(--border-strong)] text-[12.5px] text-[var(--text)]"
                        />
                      </div>

                      <div>
                        <label className="block text-[11px] text-[var(--text-dim)] mb-1">{t("part.fs")}</label>
                        <select
                          value={fmtFs}
                          onChange={(e) => setFmtFs(e.target.value)}
                          className="w-full h-9 px-2.5 rounded-lg bg-[var(--card)] border border-[var(--border-strong)] text-[12.5px] text-[var(--text)]"
                        >
                          <option value="NTFS">NTFS</option>
                          <option value="exFAT">exFAT</option>
                          <option value="FAT32">FAT32 (≤ 32 GB)</option>
                        </select>
                      </div>
                    </div>

                    {fatBlocked && (
                      <div className="p-2.5 rounded-lg bg-[var(--warn-soft)] border border-[var(--warn)]/40 text-[11.5px] text-[var(--warn)]">
                        {t("fmt.fat32Cap")}
                      </div>
                    )}

                    {/* Selector Rápido / Completo */}
                    <div className="space-y-1.5">
                      <div className="text-[11.5px] font-semibold text-[var(--text)]">{t("fmt.modeLabel")}</div>
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                        {[
                          { id: "quick", title: t("fmt.quick"), hint: t("fmt.quickHint") },
                          { id: "full", title: t("fmt.full"), hint: t("fmt.fullHint") },
                        ].map((m) => (
                          <button
                            key={m.id}
                            type="button"
                            onClick={() => setFmtMode(m.id)}
                            className={`text-left p-2.5 rounded-lg border cursor-pointer transition-colors ${
                              fmtMode === m.id
                                ? "bg-[var(--accent-soft)] border-[var(--accent)] text-[var(--text)]"
                                : "bg-[var(--card)] border-[var(--border)] text-[var(--text-sec)]"
                            }`}
                          >
                            <div className="text-[12px] font-semibold">{m.title}</div>
                            <div className="text-[11px] text-[var(--text-dim)] mt-0.5">{m.hint}</div>
                          </button>
                        ))}
                      </div>
                    </div>

                    {fmtMode === "full" && (
                      <div className="p-2.5 rounded-lg bg-[var(--warn-soft)] border border-[var(--warn)]/40 text-[11.5px] text-[var(--warn)]">
                        {selectedFmtVol?.is_ssd ? t("fmt.ssdWarn") : t("fmt.etaNote")}
                      </div>
                    )}

                    <div>
                      <label className="block text-[11.5px] text-[var(--text-sec)] mb-1">
                        {t("fmt.typeConfirm", { phrase })}
                      </label>
                      <input
                        value={fmtConfirmText}
                        onChange={(e) => setFmtConfirmText(e.target.value)}
                        placeholder={phrase}
                        className="w-full max-w-xs h-9 px-3 rounded-lg bg-[var(--card)] border border-[var(--err)]/50 font-mono-tabular text-[12.5px] text-[var(--text)]"
                      />
                    </div>

                    <label className="flex items-start gap-2 text-[12px] text-[var(--text-sec)] cursor-pointer select-none">
                      <input
                        type="checkbox"
                        checked={fmtChecked}
                        onChange={(e) => setFmtChecked(e.target.checked)}
                        className="mt-0.5 accent-[var(--err)]"
                      />
                      <span>{t("fmt.checkConfirm", { drive: dl })}</span>
                    </label>

                    {fmtError && (
                      <div className="p-2.5 rounded-lg bg-[var(--err-soft)] border border-[var(--err)]/40 text-[12px] text-[var(--err)]">
                        {fmtError}
                      </div>
                    )}

                    <div className="flex justify-end">
                      <Button
                        variant="danger"
                        size="md"
                        disabled={!phraseOk || !fmtChecked || fatBlocked || formatting}
                        onClick={handleFormatVolume}
                      >
                        <Trash2 className="w-4 h-4" />
                        {formatting ? t("fmt.busy") : t("fmt.btn", { drive: dl })}
                      </Button>
                    </div>
                  </div>
                );
              })()
            ) : wizardMode === "shrink" && shrinkableParts.length === 0 ? (
              <div className="p-3.5 rounded-xl bg-[var(--warn-soft)] border border-[var(--warn)]/35 text-[12px] text-[var(--warn)]">
                {t("part.noShrink")}
              </div>
            ) : wizardMode === "unallocated" && disksWithFree.length === 0 ? (
              <div className="p-3.5 rounded-xl bg-[var(--surface)] border border-[var(--border)] text-[12px] text-[var(--text-dim)]">
                {t("part.noFree")}
              </div>
            ) : (
              <div className="p-4 rounded-xl bg-[var(--surface)] border border-[var(--border-strong)] space-y-4">
                <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
                  {wizardMode === "shrink" ? (
                    <div>
                      <label className="block text-[11px] text-[var(--text-dim)] mb-1">{t("part.srcDrive")}</label>
                      <select
                        value={selectedPart?.drive_letter || ""}
                        onChange={(e) => {
                          const dl = e.target.value;
                          setSourceDrive(dl);
                          const hit = shrinkableParts.find((p) => p.drive_letter === dl);
                          if (hit) setNewSizeGb(Math.max(1, Math.min(20, Math.floor(Number(hit.max_shrink_gb || 1)))));
                        }}
                        className="w-full h-9 px-2.5 rounded-lg bg-[var(--card)] border border-[var(--border-strong)] text-[12.5px] text-[var(--text)]"
                      >
                        {shrinkableParts.map((p) => (
                          <option key={p.drive_letter} value={p.drive_letter}>
                            {p.drive_letter}: ({p.size_gb.toFixed(0)} GB)
                          </option>
                        ))}
                      </select>
                      {selectedPart && (
                        <div className="text-[10.5px] text-[var(--text-dim)] mt-1 font-mono-tabular">
                          {t("part.freeMeta", { free: selectedPart.free_gb.toFixed(1), max: selectedPart.max_shrink_gb.toFixed(1) })}
                        </div>
                      )}
                    </div>
                  ) : (
                    <div>
                      <label className="block text-[11px] text-[var(--text-dim)] mb-1">{t("part.srcDisk")}</label>
                      <select
                        value={selectedDisk?.number ?? 0}
                        onChange={(e) => {
                          const dn = Number(e.target.value);
                          setSourceDisk(dn);
                          const hit = disksWithFree.find((d) => Number(d.number) === dn);
                          if (hit) setNewSizeGb(Math.max(1, Math.floor(Number(hit.unallocated_gb || 1))));
                        }}
                        className="w-full h-9 px-2.5 rounded-lg bg-[var(--card)] border border-[var(--border-strong)] text-[12.5px] text-[var(--text)]"
                      >
                        {disksWithFree.map((d) => (
                          <option key={d.number} value={d.number}>
                            Disco {d.number} ({d.unallocated_gb.toFixed(1)} GB)
                          </option>
                        ))}
                      </select>
                    </div>
                  )}

                  <div>
                    <label className="block text-[11px] text-[var(--text-dim)] mb-1">{t("part.label")}</label>
                    <input
                      value={label}
                      maxLength={32}
                      onChange={(e) => setLabel(e.target.value)}
                      placeholder="Datos"
                      className="w-full h-9 px-2.5 rounded-lg bg-[var(--card)] border border-[var(--border-strong)] text-[12.5px] text-[var(--text)]"
                    />
                  </div>

                  <div>
                    <label className="block text-[11px] text-[var(--text-dim)] mb-1">{t("part.letter")}</label>
                    <select
                      value={newLetter}
                      onChange={(e) => setNewLetter(e.target.value)}
                      className="w-full h-9 px-2.5 rounded-lg bg-[var(--card)] border border-[var(--border-strong)] text-[12.5px] text-[var(--text)]"
                    >
                      <option value="AUTO">{t("part.letterAuto")}</option>
                      {(layout?.free_letters || []).map((lt) => (
                        <option key={lt} value={lt}>{lt}:</option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label className="block text-[11px] text-[var(--text-dim)] mb-1">{t("part.fs")}</label>
                    <select
                      value={fsType}
                      onChange={(e) => setFsType(e.target.value)}
                      className="w-full h-9 px-2.5 rounded-lg bg-[var(--card)] border border-[var(--border-strong)] text-[12.5px] text-[var(--text)]"
                    >
                      <option value="NTFS">NTFS</option>
                      <option value="exFAT">exFAT</option>
                    </select>
                  </div>
                </div>

                {/* Control de tamaño con barra deslizante y accesos rápidos */}
                <div className="space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <label className="text-[12px] font-semibold text-[var(--text)]">{t("part.newSize")}</label>
                    <div className="flex items-center gap-1.5 flex-wrap">
                      {presets.map((gb) => (
                        <button
                          key={gb}
                          type="button"
                          onClick={() => setNewSizeGb(gb)}
                          className={`px-2 py-0.5 rounded-md text-[11px] font-mono-tabular border cursor-pointer ${
                            Math.round(clampedSizeGb) === gb
                              ? "bg-[var(--accent-soft)] text-[var(--accent)] border-[var(--accent)]/50"
                              : "bg-[var(--card)] text-[var(--text-sec)] border-[var(--border)]"
                          }`}
                        >
                          {gb} GB
                        </button>
                      ))}
                      <button
                        type="button"
                        onClick={() => setNewSizeGb(Math.max(1, Math.floor(maxAllowedGb)))}
                        className="px-2 py-0.5 rounded-md text-[11px] font-semibold border border-[var(--border)] bg-[var(--card)] text-[var(--accent)] cursor-pointer"
                      >
                        {t("part.maxBtn")} ({Math.floor(maxAllowedGb)} GB)
                      </button>
                    </div>
                  </div>
                  <div className="flex items-center gap-3">
                    <input
                      type="range"
                      min={1}
                      max={Math.max(1, Math.floor(maxAllowedGb))}
                      step={1}
                      value={clampedSizeGb || 1}
                      onChange={(e) => setNewSizeGb(Number(e.target.value))}
                      className="flex-1 accent-[var(--accent)] cursor-pointer"
                    />
                    <input
                      type="number"
                      min={1}
                      max={Math.max(1, Math.floor(maxAllowedGb))}
                      step={1}
                      value={clampedSizeGb || 1}
                      onChange={(e) => setNewSizeGb(Number(e.target.value) || 1)}
                      className="w-24 h-8.5 px-2.5 rounded-lg bg-[var(--card)] border border-[var(--border-strong)] font-mono-tabular text-[12.5px] text-center text-[var(--text)]"
                    />
                  </div>
                </div>

                {/* Opción A: Selector Rápido / Completo al crear partición nueva */}
                <div className="space-y-1.5">
                  <div className="text-[11.5px] font-semibold text-[var(--text)]">{t("fmt.modeLabel")}</div>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                    {[
                      { id: "quick", title: t("fmt.quick"), hint: t("fmt.quickHint") },
                      { id: "full", title: t("fmt.full"), hint: t("fmt.fullHint") },
                    ].map((m) => (
                      <button
                        key={m.id}
                        type="button"
                        onClick={() => setFormatMode(m.id)}
                        className={`text-left p-2.5 rounded-lg border cursor-pointer transition-colors ${
                          formatMode === m.id
                            ? "bg-[var(--accent-soft)] border-[var(--accent)] text-[var(--text)]"
                            : "bg-[var(--card)] border-[var(--border)] text-[var(--text-sec)]"
                        }`}
                      >
                        <div className="text-[12px] font-semibold">{m.title}</div>
                        <div className="text-[11px] text-[var(--text-dim)] mt-0.5">{m.hint}</div>
                      </button>
                    ))}
                  </div>
                  {formatMode === "full" && (
                    <div className="p-2.5 rounded-lg bg-[var(--warn-soft)] border border-[var(--warn)]/40 text-[11.5px] text-[var(--warn)]">
                      {targetIsSsd ? t("fmt.ssdWarn") : t("fmt.etaNote")}
                    </div>
                  )}
                </div>

                {/* Vista previa Antes -> Después */}
                {wizardMode === "shrink" && selectedPart && (
                  <div className="space-y-1.5">
                    <div className="text-[11px] font-semibold text-[var(--text-sec)]">{t("part.preview")}</div>
                    <div className="flex h-8 rounded-lg overflow-hidden border border-[var(--border)] gap-[2px] p-[2px] bg-[var(--card)] text-[11px] font-mono-tabular">
                      <div
                        style={{ flexGrow: Math.max(1, selectedPart.size_gb - clampedSizeGb), flexBasis: 0 }}
                        className="rounded-[4px] bg-sky-500/25 text-[var(--text)] flex items-center justify-center truncate px-2"
                      >
                        {t("part.afterOld", { drive: selectedPart.drive_letter })} {(selectedPart.size_gb - clampedSizeGb).toFixed(1)} GB
                      </div>
                      <div
                        style={{ flexGrow: Math.max(1, clampedSizeGb), flexBasis: 0 }}
                        className="rounded-[4px] bg-emerald-500/35 text-[var(--ok)] font-bold flex items-center justify-center truncate px-2"
                      >
                        {t("part.afterNew")}: {clampedSizeGb.toFixed(1)} GB ({newLetter === "AUTO" ? "Auto" : `${newLetter}:`})
                      </div>
                    </div>
                  </div>
                )}

                <div className="p-3 rounded-lg bg-[var(--warn-soft)] border border-[var(--warn)]/35 text-[11.5px] text-[var(--warn)] flex items-start gap-2">
                  <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                  <span>{t("part.warn")}</span>
                </div>

                <label className="flex items-start gap-2 text-[12px] text-[var(--text-sec)] cursor-pointer select-none">
                  <input
                    type="checkbox"
                    checked={confirmed}
                    onChange={(e) => setConfirmed(e.target.checked)}
                    className="mt-0.5 accent-[var(--accent)]"
                  />
                  <span>{t("part.confirm")}</span>
                </label>

                {formError && (
                  <div className="p-2.5 rounded-lg bg-[var(--err-soft)] border border-[var(--err)]/40 text-[12px] text-[var(--err)]">
                    {formError}
                  </div>
                )}

                <div className="flex justify-end">
                  <Button
                    variant="primary"
                    size="md"
                    disabled={!confirmed || creating || clampedSizeGb < 1}
                    onClick={handleCreatePartition}
                  >
                    <Plus className="w-4 h-4" />
                    {creating ? t("part.creating") : t("part.createBtn")}
                  </Button>
                </div>
              </div>
            )}
          </div>
        )}
      </Card>
    </div>
  );
}

export function NetworkView({ hwState, onStartTreeBranch, onOpenMap2D, onNavigate }) {
  const { t } = useI18n();
  const hw = hwState?.hw || {};
  const wnet = hw.wifi_dns || {};
  const wf = wnet.wifi || {};
  const adaptador = String(hw.adaptador_activo || "—");
  const latStr = String(hw.latencia_ms || "N/A");
  const latMs = Number.parseFloat(latStr.replace(/[^0-9.]/g, ""));
  const hasLat = !Number.isNaN(latMs) && !latStr.toUpperCase().startsWith("N/A");
  const conectado = adaptador !== "" && adaptador !== "—" && adaptador !== "Ninguno" && !latStr.toUpperCase().startsWith("N/A");
  const calidad = hasLat ? Math.max(5, Math.min(100, 100 - latMs / 2.5)) : 0;

  const [running, setRunning] = useState(false);
  const [speed, setSpeed] = useState({
    phase: "idle",
    mbps: 0,
    ping: "—",
    jitter: "—",
    dl: "—",
    ul: "—",
    server: "Cloudflare Edge",
    status: t("tel.netPrompt"),
    subtext: t("win.pressGo"),
  });

  useEffect(() => {
    const u1 = subscribeEvent("speedtest_progress", (p) => {
      setSpeed((s) => ({ ...s, status: p.message || s.status }));
    });
    const u2 = subscribeEvent("speedtest_sample", (p) => {
      setSpeed((s) => ({
        ...s,
        phase: p.phase || s.phase,
        mbps: Number(p.mbps ?? s.mbps),
        ping: p.ping_ms ?? s.ping,
        jitter: p.jitter_ms ?? s.jitter,
        dl: p.phase === "download" ? Number(p.mbps).toFixed(1) : p.download_mbps ?? s.dl,
        ul: p.phase === "upload" ? Number(p.mbps).toFixed(1) : s.ul,
        server: p.server ? `${p.server}${p.isp ? ` · ${p.isp}` : ""}` : s.server,
        subtext:
          p.phase === "download"
            ? t("tel.netDlPh")
            : p.phase === "upload"
            ? t("tel.netUlPh")
            : t("tel.netPingPh"),
      }));
    });
    const u3 = subscribeEvent("speedtest_done", (res) => {
      setRunning(false);
      if (res?.aborted) return;
      if (res?.ok) {
        setSpeed((s) => ({
          ...s,
          phase: "done",
          mbps: Number(res.download_mbps || 0),
          ping: res.ping_ms,
          jitter: res.jitter_ms,
          dl: res.download_mbps,
          ul: res.upload_mbps,
          subtext: t("tel.netDone"),
          status: `${res.perfil} · ${t("tel.netLoss", { p: res.loss_pct })} · DL ${res.download_mbps} Mbps · UL ${res.upload_mbps} Mbps`,
        }));
      } else {
        setSpeed((s) => ({
          ...s,
          phase: "idle",
          mbps: 0,
          subtext: t("tel.netErr"),
          status: res?.error || t("tel.netErr"),
        }));
      }
    });
    return () => {
      u1();
      u2();
      u3();
    };
  }, [t]);

  async function toggleSpeedtest() {
    if (running) {
      await callApi("speedtest_stop");
      setRunning(false);
      setSpeed((s) => ({ ...s, phase: "idle", mbps: 0, subtext: t("tel.netCancel"), status: t("tel.netCancel") }));
      return;
    }
    setRunning(true);
    setSpeed((s) => ({
      ...s,
      phase: "ping",
      mbps: 0,
      ping: "…",
      jitter: "…",
      dl: "…",
      ul: "…",
      subtext: t("tel.netPingPh"),
      status: t("tel.netConn"),
    }));
    await callApi("speedtest_start");
  }

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-3 gap-3">
        <KpiCard label="Adapter" value={adaptador} sub={t("tel.netLink")} toneColor={conectado ? "var(--ok)" : "var(--err)"} />
        <KpiCard label={t("tel.netIp")} value={hw.ip_local || "N/A"} sub="TCP/IP" toneColor="var(--accent)" />
        <KpiCard
          label={t("tel.netPing")}
          value={latStr}
          sub={hasLat ? (latMs < 60 ? t("tel.netOpt") : t("tel.netHigh")) : t("tel.netNoIcmp")}
          toneColor={hasLat && latMs < 100 ? "var(--ok)" : "var(--warn)"}
        />
      </div>

      <Card>
        <SectionHeading
          title={t("tel.netQuick")}
          badge={<Badge tone={conectado ? "ok" : "warn"}>{conectado ? t("common.online") : t("common.review")}</Badge>}
          right={
            <div className="flex gap-2">
              <Button size="xs" variant="accent" onClick={() => onStartTreeBranch(7)}>
                {t("tel.netDiag")}
              </Button>
              <Button size="xs" variant="surface" onClick={() => (onOpenMap2D ? onOpenMap2D("Adaptador de Red") : onNavigate("mapa2d"))}>
                {t("tel.netMap")}
              </Button>
            </div>
          }
        />
        <div className="grid grid-cols-3 gap-3 mb-3">
          <DataRow label={t("tel.netLink")} value={conectado ? t("tel.netConnDns") : t("tel.netLtd")} />
          <DataRow label={t("telemetry.osTitle")} value={`${hw.so || "?"} (Build ${hw.so_build || "?"})`} />
          <DataRow label={t("tel.netUptime")} value={hw.uptime || "?"} />
        </div>
        {hasLat && (
          <MeterBar
            label={t("tel.netQual")}
            pct={calidad}
            rightText={`${latStr} (${Math.round(calidad)}/100)`}
            warn={101}
            err={101}
          />
        )}
      </Card>

      <Card>
        <SectionHeading
          title="Speedtest"
          subtitle={speed.server}
        />

        <div className="grid grid-cols-4 gap-2 mb-4">
          <KpiCard label="Ping (ms)" value={speed.ping} sub="Latency" toneColor="var(--warn)" />
          <KpiCard label="Jitter (ms)" value={speed.jitter} sub="Stability" toneColor="var(--text)" />
          <KpiCard label={`↓ ${t("tel.netDl")}`} value={speed.dl} sub="8 streams" toneColor="var(--accent)" />
          <KpiCard label={`↑ ${t("tel.netUl")}`} value={speed.ul} sub="4 streams" toneColor="var(--violet)" />
        </div>

        <div className="flex items-center gap-6 p-4 rounded-xl bg-[var(--surface)] border border-[var(--border)]">
          <OoklaGauge mbps={speed.mbps} phase={speed.phase} subtext={speed.subtext} />
          <div className="flex-1 space-y-3">
            <p className="text-[12.5px] text-[var(--text-sec)] leading-relaxed">{speed.status}</p>
            {wnet.ok && (
              <div className="p-3 rounded-lg bg-[var(--card)] border border-[var(--border)] font-mono-tabular text-[11.5px] text-[var(--text-sec)] space-y-1">
                <div>
                  Wi-Fi:{" "}
                  {wf.conectado
                    ? `${wf.ssid || "Wi-Fi"} · ${wf.senal_pct ?? "?"}%${wf.radio ? ` · ${wf.radio}` : ""}${wf.canal ? ` · CH ${wf.canal}` : ""}${
                        wf.vel_rx_mbps ? ` · Rx ${wf.vel_rx_mbps} Mbps` : ""
                      }`
                    : t("tel.netWifiOff")}
                </div>
                <div>
                  DNS → {wnet.dns_sistema_ms ?? "N/D"} ms · Cloudflare: {wnet.dns_cloudflare_ms ?? "N/D"} ms · Google:{" "}
                  {wnet.dns_google_ms ?? "N/D"} ms · <strong className="text-[var(--accent)]">{t("tel.netDnsSug")}: {wnet.recomendacion_dns || "—"}</strong>
                </div>
              </div>
            )}
            <Button variant={running ? "danger" : "primary"} size="lg" onClick={toggleSpeedtest}>
              {running ? <Square className="w-3.5 h-3.5" /> : <Play className="w-3.5 h-3.5" />}
              {running ? t("stress.cancel") : t("tel.netStart")}
            </Button>
          </div>
        </div>
      </Card>
    </div>
  );
}

export function StartupRestoreView({ hwState, pushToast }) {
  const { t } = useI18n();
  const hw = hwState?.hw || {};
  const [rp, setRp] = useState(hw.puntos_restauracion || { ok: false, puntos: [] });
  const [arr, setArr] = useState(hw.arranque_resumen || { ok: false, items: [] });
  const [query, setQuery] = useState("");
  const [busyRp, setBusyRp] = useState(false);
  const [busyArr, setBusyArr] = useState(false);

  useEffect(() => {
    if (hw.puntos_restauracion) setRp(hw.puntos_restauracion);
    if (hw.arranque_resumen) setArr(hw.arranque_resumen);
  }, [hw.puntos_restauracion, hw.arranque_resumen]);

  const filtrados = useMemo(() => {
    const q = query.trim().toLowerCase();
    const list = arr.items || [];
    if (!q) return list;
    return list.filter((it) =>
      `${it.nombre} ${it.publicador} ${it.origen} ${it.nivel_riesgo} ${it.comando}`.toLowerCase().includes(q)
    );
  }, [arr.items, query]);

  async function refreshRp() {
    setBusyRp(true);
    const d = await callApi("restore_refresh");
    setBusyRp(false);
    if (d) setRp(d);
  }

  async function rescanArr() {
    setBusyArr(true);
    const d = await callApi("startup_rescan");
    setBusyArr(false);
    if (d) setArr(d);
  }

  async function toggleApp(it) {
    const target = !it.habilitada;
    if (!target && it.protegido_sistema) {
      if (!window.confirm(`"${it.nombre}" (${it.publicador || "Sistema"}) es un componente sensible de sistema. ¿Seguro que deseas desactivarla al inicio?`)) return;
    }
    if (it.requiere_uac) {
      if (!window.confirm(`"${it.nombre}" pertenece a ${it.origen}. Windows solicitará permiso de Administrador (UAC) para actualizar su estado sin borrar archivos. ¿Continuar?`)) return;
    }
    const res = await callApi("startup_toggle", it, target);
    if (res?.ok) {
      pushToast(`"${it.nombre}" ${target ? "habilitada" : "deshabilitada"} en el arranque.`, "ok");
      rescanArr();
    } else {
      pushToast(res?.error || "No se pudo cambiar el estado.", "err");
    }
  }

  return (
    <div className="space-y-4">
      <Card>
        <SectionHeading
          title={t("tel.rpT")}
          subtitle={rp.recomendacion || t("nav.startupRestore")}
          badge={
            <Badge tone={!rp.ok ? "neutral" : !rp.proteccion_activa ? "err" : rp.alerta_sin_reciente ? "warn" : "ok"}>
              {!rp.ok ? t("tel.rpNa") : !rp.proteccion_activa ? t("tel.rpOff") : t("tel.rpPts", { n: rp.total || 0 })}
            </Badge>
          }
          right={
            <Button size="xs" variant="surface" onClick={refreshRp} disabled={busyRp}>
              <RefreshCw className={`w-3.5 h-3.5 ${busyRp ? "animate-spin" : ""}`} /> {t("common.refresh")}
            </Button>
          }
        />

        <div className="space-y-1.5 mb-3">
          {(rp.puntos || []).length === 0 ? (
            <div className="text-[12px] text-[var(--text-dim)] p-3 rounded-lg bg-[var(--surface)] border border-[var(--border)]">
              {t("tel.rpNone")}
            </div>
          ) : (
            (rp.puntos || []).slice(0, 6).map((p, idx) => (
              <div key={idx} className="flex items-center justify-between px-3 py-2 rounded-lg bg-[var(--surface)] border border-[var(--border)] text-[12px]">
                <span className="font-medium">#{p.secuencia} · {p.descripcion} ({p.tipo})</span>
                <span className="font-mono-tabular text-[var(--accent)]">
                  {p.fecha}{p.dias_antiguedad != null ? ` · hace ${p.dias_antiguedad} d` : ""}
                </span>
              </div>
            ))
          )}
        </div>

        <div className="flex flex-wrap gap-2">
          <Button size="sm" variant="primary" onClick={async () => {
            const r = await callApi("restore_create");
            pushToast(r?.ok ? t("win.restoreToastOk") : r?.error || t("win.restoreToastErr"), r?.ok ? "ok" : "err");
          }}>
            <Shield className="w-3.5 h-3.5" /> {t("express.createRestore")}
          </Button>
          <Button size="sm" variant="accent" onClick={async () => {
            const r = await callApi("restore_enable_protection");
            pushToast(r?.ok ? t("win.restoreToastOk") : r?.error || t("win.restoreToastErr"), r?.ok ? "ok" : "err");
          }}>
            {t("tel.rpEnableC")}
          </Button>
          <Button size="sm" variant="warn" onClick={() => callApi("restore_open_rstrui")}>
            <RotateCcw className="w-3.5 h-3.5" /> {t("tel.rpWin")}
          </Button>
        </div>
      </Card>

      <Card>
        <SectionHeading
          title={t("tel.stT")}
          subtitle={t("tel.stSub")}
          badge={
            <div className="flex gap-1.5">
              <Badge tone="info">{arr.habilitadas ?? 0} / {(arr.items || []).length} activas</Badge>
              <Badge tone={(arr.sospechosas ?? 0) > 0 ? "err" : "ok"}>{arr.sospechosas ?? 0} sospechosas</Badge>
            </div>
          }
        />

        <div className="flex gap-2 mb-3">
          <div className="relative flex-1">
            <Search className="w-3.5 h-3.5 text-[var(--text-dim)] absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder={t("tel.stFilter")}
              className="w-full h-8 pl-8 pr-3 rounded-lg bg-[var(--surface)] border border-[var(--border-strong)] text-[12.5px] text-[var(--text)] focus:outline-none focus:border-[var(--accent)]"
            />
          </div>
          <Button size="sm" variant="surface" onClick={rescanArr} disabled={busyArr}>
            <RefreshCw className={`w-3.5 h-3.5 ${busyArr ? "animate-spin" : ""}`} /> {t("tel.stRescan")}
          </Button>
        </div>

        <div className="space-y-2 max-h-[340px] overflow-y-auto pr-1">
          {filtrados.map((it, idx) => {
            const riesgo = it.nivel_riesgo || "seguro";
            const tone = riesgo === "sospechoso" ? "err" : riesgo === "atencion" ? "warn" : "ok";
            const borderCls =
              riesgo === "sospechoso"
                ? "border-[var(--err)]/55"
                : riesgo === "atencion"
                ? "border-[var(--warn)]/45"
                : "border-[var(--border)]";
            return (
              <div
                key={idx}
                className={`flex items-center justify-between gap-3 p-3 rounded-lg bg-[var(--surface)] border ${borderCls}`}
              >
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className={`font-semibold text-[12.5px] ${it.habilitada ? "text-[var(--text)]" : "text-[var(--text-dim)]"}`}>
                      {it.habilitada ? "● " : "○ "}
                      {it.nombre}
                    </span>
                    <Badge tone={tone}>{riesgo === "sospechoso" ? "SOSPECHOSO (T1547)" : riesgo === "atencion" ? "SIN FIRMA" : "FIRMADO"}</Badge>
                    {it.protegido_sistema && <Badge tone="info">SISTEMA</Badge>}
                  </div>
                  <div
                    className={`text-[11px] truncate mt-0.5 font-mono-tabular ${
                      riesgo === "sospechoso" ? "text-[var(--err)]" : "text-[var(--text-dim)]"
                    }`}
                  >
                    {it.origen} · Editor: {it.publicador || "Desconocido"}
                    {it.motivo_riesgo ? ` · ${it.motivo_riesgo}` : ""} · {it.comando || ""}
                  </div>
                </div>
                <Button
                  size="xs"
                  variant={it.habilitada ? (riesgo === "sospechoso" ? "danger" : "surface") : "primary"}
                  onClick={() => toggleApp(it)}
                >
                  {it.habilitada ? t("tel.stDis") : t("tel.stEn")}
                  {it.requiere_uac ? " (UAC)" : ""}
                </Button>
              </div>
            );
          })}
        </div>
      </Card>
    </div>
  );
}

export function BiosMaintenanceView({ hwState, onRunExpress, pushToast }) {
  const { t } = useI18n();
  const hw = hwState?.hw || {};
  const upgrades = hwState?.upgrades || [];
  const bios = hwState?.bios || {};
  const biosAdv = hwState?.bios_advertencias || [];
  const pnp = hw.pnp_reinicio || {};
  const evs = hw.eventos_criticos || {};
  const lb = hw.linea_base_diff || {};

  const [iaText, setIaText] = useState("");
  const [iaBadge, setIaBadge] = useState({ text: "", tone: "info" });
  const [busyIa, setBusyIa] = useState(false);

  const [tempMsg, setTempMsg] = useState("");
  const [benchMsg, setBenchMsg] = useState("");
  const [dismMsg, setDismMsg] = useState("");
  const [busyBench, setBusyBench] = useState(false);
  const [busyDism, setBusyDism] = useState(false);
  const [biosWizardOpen, setBiosWizardOpen] = useState(false);
  const [biosStep, setBiosStep] = useState(0);
  const [biosConfirmChecked, setBiosConfirmChecked] = useState(false);

  const pnpErrs = pnp.errores_pnp || [];
  const evLista = evs.eventos || [];

  async function runIaAudit() {
    setBusyIa(true);
    setIaBadge({ text: "Analizando…", tone: "warn" });
    const res = await callApi("run_ai_hardware_audit");
    setBusyIa(false);
    if (res?.error || res?.error_conexion || res?.ok === false) {
      setIaBadge({ text: "Error", tone: "err" });
      setIaText(`Error: ${res?.error || res?.error_conexion || "No disponible"}`);
      return;
    }
    const verd = res.veredicto || "Auditado";
    const conf = res.confianza_pct ?? 80;
    setIaBadge({ text: `${verd} · ${conf}%`, tone: /Óptimo/i.test(verd) ? "ok" : /Alerta/i.test(verd) ? "err" : "warn" });
    const lines = [
      `VEREDICTO [${String(res.origen || "IA").toUpperCase()}]: ${verd} (Confianza ${conf}%)`,
      `EQUIPO: ${res.nombre_comercial || "PC / Laptop"}`,
      "",
      `RESUMEN: ${res.resumen || ""}`,
      "",
      "DESGLOSE POR SUBSISTEMA:",
      ...(res.componentes || []).map((c) => `  • [${c.estado || "OK"}] ${c.parte || ""}: ${c.detalle || ""}`),
    ];
    if (res.nota_fisica) lines.push("", `NOTA FÍSICA: ${res.nota_fisica}`);
    setIaText(lines.join("\n"));
  }

  return (
    <div className="space-y-4">
      <Card>
        <SectionHeading
          title={t("tel.aiT")}
          badge={<Badge tone={iaBadge.tone}>{iaBadge.text || t("win.active")}</Badge>}
          right={
            <Button size="sm" variant="primary" onClick={runIaAudit} disabled={busyIa}>
              <Sparkles className="w-3.5 h-3.5" /> {busyIa ? t("tel.aiBusy") : t("tel.aiRun")}
            </Button>
          }
        />
        <pre className="p-3.5 rounded-lg bg-[var(--surface)] border border-[var(--border)] font-mono-tabular text-[12px] text-[var(--text-sec)] whitespace-pre-wrap max-h-[180px] overflow-y-auto">
          {iaText || t("tel.aiRun")}
        </pre>
      </Card>

      <Card>
        <SectionHeading title={t("tel.aiUpgT")} badge={<Badge tone="ok">{upgrades.length}</Badge>} />
        <div className="space-y-2">
          {upgrades.map((u, i) => (
            <div
              key={i}
              className="p-3 rounded-lg bg-[var(--surface)] border"
              style={{
                borderColor:
                  u.prioridad === "alta" ? "var(--err)" : u.prioridad === "media" ? "var(--warn)" : "var(--border)",
              }}
            >
              <div className="text-[12.5px] font-semibold">
                [{String(u.prioridad || "info").toUpperCase()}] {u.componente} — {u.titulo}
              </div>
              <div className="text-[11.5px] text-[var(--text-sec)] mt-0.5">{u.detalle}</div>
            </div>
          ))}
        </div>
      </Card>

      <div className="grid grid-cols-2 gap-4">
        <Card>
          <SectionHeading title={t("tel.tmpT")} />
          <p className="text-[12px] text-[var(--text-sec)] mb-3">{tempMsg || "%TEMP%"}</p>
          <div className="flex gap-2">
            <Button size="sm" variant="surface" onClick={async () => {
              const r = await callApi("scan_temp_files");
              if (r?.ok) setTempMsg(`Detectados ${r.archivos} archivo(s) (~${Number(r.mb || 0).toFixed(2)} MB) seguros.`);
            }}>
              <Search className="w-3.5 h-3.5" /> {t("tel.tmpScan")}
            </Button>
            <Button size="sm" variant="primary" onClick={async () => {
              const r = await callApi("clean_temp_files");
              if (r?.ok) setTempMsg(`Liberados ${Number(r.mb_liberados || 0).toFixed(2)} MB (${r.eliminados} borrados, ${r.omitidos} omitidos).`);
            }}>
              <Trash2 className="w-3.5 h-3.5" /> {t("win.delete")}
            </Button>
          </div>
        </Card>

        <Card>
          <SectionHeading title={t("tel.bnT")} />
          <p className="text-[12px] text-[var(--text-sec)] mb-3 font-mono-tabular">{benchMsg || "32 MB fsync"}</p>
          <Button
            size="sm"
            variant="accent"
            disabled={busyBench}
            onClick={async () => {
              setBusyBench(true);
              setBenchMsg(t("tel.bnBusy"));
              const r = await callApi("run_disk_benchmark");
              setBusyBench(false);
              if (r?.ok) setBenchMsg(`Escritura: ${r.write_mb_s} MB/s · Lectura: ${r.read_mb_s} MB/s · ${r.perfil}`);
              else setBenchMsg(r?.error || "Error en benchmark.");
            }}
          >
            <Gauge className="w-3.5 h-3.5" /> {busyBench ? t("tel.bnBusy") : t("tel.bnRun")}
          </Button>
        </Card>

        <Card>
          <SectionHeading title="Integridad Windows (DISM / SFC) & PnP" />
          <p className="text-[12px] text-[var(--text-sec)] mb-1">{dismMsg}</p>
          {pnpErrs.length > 0 && (
            <p className="text-[11px] font-mono-tabular text-[var(--warn)] mb-2">
              Último dispositivo: {pnpErrs[0].nombre || "Dispositivo"} ({pnpErrs[0].detalle || "Error PnP"})
            </p>
          )}
          <div className="flex gap-2 mt-2">
            <Button size="sm" variant="surface" disabled={busyDism} onClick={async () => {
              setBusyDism(true);
              const r = await callApi("run_dism_check");
              setBusyDism(false);
              setDismMsg(`${r?.estado || "DISM"}: ${r?.detalle || r?.error || ""}`);
            }}>
              DISM /CheckHealth
            </Button>
            <Button size="sm" variant="accent" onClick={async () => {
              const r = await callApi("run_dism_sfc_uac");
              pushToast(r?.ok ? "Consola elevada DISM + SFC iniciada." : r?.error || "Cancelado", r?.ok ? "ok" : "warn");
            }}>
              <Shield className="w-3.5 h-3.5" /> DISM + SFC (UAC)
            </Button>
          </div>
        </Card>

        <Card>
          <SectionHeading title={t("tel.evT")} />
          <div className="font-mono-tabular text-[11.5px] text-[var(--text-sec)] space-y-1 mb-3">
            <div>
              KP(41): {evs.kernel_power_41 ?? 0} · BSOD(1001): {evs.bsod_1001 ?? 0} · WHEA: {evs.whea_hw ?? 0} · Disk I/O: {evs.disk_io ?? 0} · Minidumps: {evs.minidumps_recientes ?? 0}
            </div>
            <div>
              {evLista.length > 0
                ? `[${evLista[0].fecha}] ${evLista[0].tipo}`
                : t("tel.evNone")}
            </div>
            {lb.resumen && <div className="text-[var(--accent)]">{t("tel.baseline")}: {lb.resumen}</div>}
          </div>
          <Button size="sm" variant="primary" onClick={onRunExpress}>
            <Zap className="w-3.5 h-3.5" /> {t("tel.evExp")}
          </Button>
        </Card>
      </div>

      <Card>
        <SectionHeading
          title={t("tel.bioT")}
          subtitle={`Placa: ${bios.mb_vendor || "?"} (BIOS ${bios.bios_version || "?"}) · CPU: ${bios.cpu_vendor || "?"} · Tecla manual: ${bios.tecla_bios || "F2 / DEL"}`}
          badge={
            <div className="flex gap-1.5">
              <Badge tone={bios.es_uefi ? "info" : "warn"}>{String(bios.firmware || "UEFI").toUpperCase()}</Badge>
              <Badge tone={bios.virt_activa ? "ok" : "warn"}>{String(bios.estado_virt || "N/D").toUpperCase()}</Badge>
            </div>
          }
        />
        <div className="p-3 rounded-lg bg-[var(--surface)] border border-[var(--border)] font-mono-tabular text-[11.5px] space-y-1 mb-3">
          <div>Ruta Virtualización (VT-x / AMD-V): {bios.ruta_virt || "N/D"}</div>
          <div>Ruta RAM XMP / DOCP / EXPO: {bios.ruta_xmp || "N/D"}</div>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button
            size="sm"
            variant="warn"
            onClick={() => {
              if (bios.soporta_salto_uefi === false) {
                pushToast(
                  `Tu equipo arranca en modo ${bios.firmware || "Legacy"} (no UEFI). Reinicia manualmente y pulsa ${bios.tecla_bios || "F2 / DEL"}.`,
                  "warn"
                );
                return;
              }
              setBiosStep(0);
              setBiosConfirmChecked(false);
              setBiosWizardOpen(true);
            }}
          >
            <Wrench className="w-3.5 h-3.5" /> {t("tel.bioRestart")}
          </Button>
          <Button size="sm" variant="accent" onClick={async () => {
            const r = await callApi("bios_enable_virtualization");
            pushToast(r?.ok ? t("win.restoreToastOk") : r?.error || t("win.restoreToastErr"), r?.ok ? "ok" : "err");
          }}>
            <Cpu className="w-3.5 h-3.5" /> {t("tel.bioVirt")}
          </Button>
          <Button size="sm" variant="primary" onClick={async () => {
            const r = await callApi("restore_create");
            pushToast(r?.ok ? t("win.restoreToastOk") : r?.error || t("win.restoreToastErr"), r?.ok ? "ok" : "err");
          }}>
            <Shield className="w-3.5 h-3.5" /> {t("tel.bioRest")}
          </Button>
        </div>
      </Card>

      {/* Modal Guiado de 3 Advertencias Fundamentales antes de reiniciar a BIOS/UEFI */}
      <Modal
        open={biosWizardOpen}
        title={t("tel.bioWarnT")}
        badge={
          <Badge tone={biosStep === Math.max(0, biosAdv.length - 1) ? "err" : "warn"}>
            ADVERTENCIA {biosStep + 1} DE {Math.max(1, biosAdv.length)}
          </Badge>
        }
        onClose={() => setBiosWizardOpen(false)}
        maxWidth="max-w-xl"
      >
        {(() => {
          const steps = biosAdv.length
            ? biosAdv
            : [
                {
                  paso: 1,
                  total: 1,
                  titulo: "Reinicio directo al firmware UEFI",
                  resumen: "Guarda tus archivos abiertos antes de continuar.",
                  fundamento: "Windows ejecutará shutdown /r /fw para entrar a BIOS/UEFI.",
                  boton: "Confirmar reinicio a BIOS",
                },
              ];
          const cur = steps[Math.min(biosStep, steps.length - 1)];
          const isLast = biosStep >= steps.length - 1;
          const pct = ((biosStep + 1) / steps.length) * 100;
          return (
            <div className="space-y-4">
              <MeterBar
                label={cur.titulo}
                pct={pct}
                rightText={`${biosStep + 1}/${steps.length}`}
                warn={isLast ? 1 : 60}
                err={isLast ? 1 : 101}
              />
              <div className="p-4 rounded-xl bg-[var(--surface)] border border-[var(--border-strong)] space-y-2">
                <div className="text-[13px] font-semibold text-[var(--accent)]">{cur.resumen}</div>
                <div className="text-[12.5px] text-[var(--text-sec)] leading-relaxed whitespace-pre-wrap">
                  {cur.fundamento || cur.texto}
                </div>
                {isLast && (
                  <label className="flex items-start gap-2 pt-3 border-t border-[var(--border)] text-[12px] text-[var(--text)] cursor-pointer">
                    <input
                      type="checkbox"
                      checked={biosConfirmChecked}
                      onChange={(e) => setBiosConfirmChecked(e.target.checked)}
                      className="mt-0.5 accent-[var(--ok)]"
                    />
                    <span>{t("tel.bioChk")}</span>
                  </label>
                )}
              </div>
              <div className="flex items-center justify-between gap-2">
                <div className="flex gap-2">
                  <Button size="sm" variant="surface" onClick={() => setBiosWizardOpen(false)}>
                    {t("common.cancel")}
                  </Button>
                  <Button size="sm" variant="surface" disabled={biosStep === 0} onClick={() => setBiosStep((s) => Math.max(0, s - 1))}>
                    {t("win.prev")}
                  </Button>
                </div>
                <Button
                  size="sm"
                  variant={isLast ? "danger" : "warn"}
                  disabled={isLast && !biosConfirmChecked}
                  onClick={async () => {
                    if (!isLast) {
                      setBiosStep((s) => s + 1);
                      return;
                    }
                    setBiosWizardOpen(false);
                    const r = await callApi("bios_reboot_uefi");
                    pushToast(r?.ok ? t("win.restoreToastOk") : r?.error || t("win.restoreToastErr"), r?.ok ? "ok" : "err");
                  }}
                >
                  {cur.boton || (isLast ? t("tel.bioRestart") : t("tel.bioNext"))}
                </Button>
              </div>
            </div>
          );
        })()}
      </Modal>
    </div>
  );
}
