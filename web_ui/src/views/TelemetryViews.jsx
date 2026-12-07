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
} from "lucide-react";
import { callApi, subscribeEvent } from "../lib/bridge";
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
      ? { label: "SIN LECTURA", tone: "info", advice: "Ejecuta el escaneo profundo para leer capacidad real de celdas." }
      : batHealth >= 80
      ? { label: "ÓPTIMA", tone: "ok", advice: "Batería en excelente estado; conserva más del 80% de su capacidad original." }
      : batHealth >= 60
      ? { label: "DESGASTE MODERADO", tone: "warn", advice: "Autonomía reducida; útil aún, pero conviene calibrar o planificar reemplazo." }
      : { label: "REEMPLAZO RECOMENDADO", tone: "err", advice: "Desgaste severo (< 60%). Recomienda al cliente reemplazo de batería." };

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
          label="Score de salud"
          value={`${score}/100`}
          sub={deepReady ? "Auditoría completa de subsistemas" : "Escaneo rápido · completando sensores…"}
          toneColor={scoreColor}
        />
        <KpiCard
          label="Sistema operativo"
          value={hw.so || "Detectando…"}
          sub={`Build ${hw.so_build || "N/A"} · Uptime ${hw.uptime || "N/A"}`}
          toneColor="var(--accent)"
        />
        <KpiCard
          label="Perfil térmico"
          value={refrig}
          sub={`CPU uso vivo: ${(live.cpu ?? hw.uso_cpu_total ?? 0).toFixed(1)}% · ${live.freq_ghz || hw.frecuencia_actual_ghz || 0} GHz`}
          toneColor="var(--ok)"
        />
        <KpiCard
          label="Observaciones"
          value={
            alerts.length > 0
              ? `${alerts.length} alerta(s)`
              : tips.length > 0
              ? `${tips.length} sugerencia(s)`
              : "0 anomalías"
          }
          sub={
            alerts.length > 0
              ? tips.length
                ? `+ ${tips.length} sugerencia(s)`
                : "Revisa las acciones abajo"
              : "Telemetría en rango nominal"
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
              title="Placa base, firmware BIOS y entorno"
              badge={!deepReady && <Badge tone="info">Completando SMBIOS…</Badge>}
            />
            <div className="divide-y divide-[var(--border)]/50">
              <DataRow
                label="Tipo de equipo"
                value={esLaptop ? "Laptop / Portátil" : "PC de Escritorio"}
                badge={<Badge tone="info">{esLaptop ? "PORTÁTIL" : "ESCRITORIO"}</Badge>}
              />
              <DataRow
                label="Modelo comercial"
                value={hw.equipo_modelo_comercial || `${hw.mb_fabricante || "?"} ${hw.mb_modelo || "?"}`}
                badge={
                  <Badge tone={hw.equipo_es_oem ? "info" : "neutral"}>
                    {hw.equipo_es_oem ? (esLaptop ? "LAPTOP OEM" : "OEM") : "PERSONALIZADO"}
                  </Badge>
                }
              />
              <DataRow label="Fabricante placa" value={hw.mb_fabricante || "N/D"} />
              <DataRow
                label="Modelo placa"
                value={hw.mb_modelo || "N/D"}
                badge={<Badge tone="info">{esLaptop ? "PCB PORTÁTIL" : "PCB ATX"}</Badge>}
              />
              <DataRow label="Proveedor BIOS" value={hw.bios_fabricante || hw.mb_fabricante || "N/D"} />
              <DataRow label="BIOS / Firmware" value={`v${hw.bios_version || "N/D"} [${hw.bios_fecha || "N/D"}]`} />
              <DataRow label="Refrigeración inferida" value={refrig} />
              <DataRow label="Procesador principal" value={hw.nombre_cpu || "N/D"} />
              <DataRow label="Gráficos primarios" value={hw.gpu_principal || "Detectando…"} />
              <DataRow
                label="Memoria RAM"
                value={`${hw.ram_total_mb || "?"} (${hw.ram_tipo || "DDR"}${hw.ram_velocidad_mhz || hw.ram_velocidad ? ` ${hw.ram_velocidad_mhz || hw.ram_velocidad} MHz` : ""})`}
              />
              {licInfo.mostrar && (
                <div className="py-1.5">
                  <DataRow
                    label="Licencia Windows"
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
              title="Observaciones didácticas en vivo"
              badge={<Badge tone={score >= 80 ? "ok" : score >= 55 ? "warn" : "err"}>{score}%</Badge>}
            />
            <MeterBar label="Índice de salud del sistema" pct={score} rightText={`${score}/100`} warn={101} err={101} />

            <div className="mt-4 space-y-2 max-h-[250px] overflow-y-auto pr-1">
              {evidencias.length === 0 ? (
                <div className="flex items-center gap-2.5 p-3 rounded-lg bg-[var(--ok-soft)] border border-[var(--ok)]/30 text-[12px] text-[var(--ok)]">
                  <CheckCircle2 className="w-4 h-4 shrink-0" />
                  Todos los subsistemas monitoreados operan dentro de parámetros normales.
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
                            {ev.nivel === "err" ? "CRÍTICO" : ev.nivel === "warn" ? "AVISO" : "TIP"}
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
                            Diagnosticar
                          </Button>
                        ) : ev.rama !== undefined && ev.rama !== null ? (
                          <Button
                            size="xs"
                            variant={ev.nivel === "err" ? "warn" : "surface"}
                            onClick={() => onStartTreeBranch(ev.rama)}
                          >
                            Diagnosticar
                          </Button>
                        ) : null}
                      </div>
                    );
                  })
              )}
            </div>

            <div className="mt-4 p-3 rounded-lg bg-[var(--surface)] border border-[var(--border)] text-[11.5px] font-mono-tabular text-[var(--text-sec)] space-y-1">
              <div className="text-[10.5px] font-semibold text-[var(--accent)]">SENSORES EXPERTOS ACTIVOS</div>
              <div>
                • S.M.A.R.T.: {hw.smart_estado || "OK"} · Eventos 14d: {hw.eventos_criticos?.total_criticos ?? 0}
              </div>
              <div>
                • {mostrarBateria ? "Batería/Energía" : "Plan de energía"}: {batTxt} · Drivers PnP err: {hw.pnp_reinicio?.errores_criticos ?? 0}
              </div>
              <div>
                • Arranque: {hw.arranque_resumen?.habilitadas ?? 0} activas ({hw.arranque_resumen?.sospechosas ?? 0} sospech.) · Respaldo:{" "}
                <strong className={rstOk ? "text-[var(--ok)]" : "text-[var(--warn)]"}>{rstOk ? "OK" : "Revisar"}</strong>
              </div>
              {lbD.resumen && <div className="text-[var(--accent)] pt-0.5">• Línea base: {lbD.resumen}</div>}
            </div>

            <div className="mt-4 grid grid-cols-2 gap-2">
              <Button variant="primary" size="md" onClick={onRunExpress}>
                <Zap className="w-3.5 h-3.5" /> Auto-Diagnóstico Express
              </Button>
              <Button variant="surface" size="md" onClick={() => onNavigate("Inicio & Respaldo")}>
                <Power className="w-3.5 h-3.5" /> Arranque y Respaldo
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
              title="Desgaste Real de Batería"
              subtitle={batD.conectada ? `Conectada · ${batD.carga_pct ?? "?"}% carga` : `En batería · ${batD.carga_pct ?? "?"}% carga`}
              badge={<Badge tone={batStatus.tone}>{batStatus.label}</Badge>}
            />
            {batHealth != null ? (
              <MeterBar
                label="Salud de celdas vs diseño original"
                pct={Math.min(100, Math.max(0, batHealth))}
                rightText={`${batHealth.toFixed(1)}%`}
                warn={101}
                err={101}
              />
            ) : (
              <div className="text-[12px] text-[var(--text-dim)] mb-2">
                Capacidad de diseño aún no reportada por el firmware ACPI.
              </div>
            )}
            <div className="grid grid-cols-3 gap-2 mt-3">
              <div className="p-2.5 rounded-lg bg-[var(--surface)] border border-[var(--border)]">
                <div className="text-[10.5px] text-[var(--text-dim)]">Diseño (fábrica)</div>
                <div className="text-[13px] font-semibold font-mono-tabular text-[var(--text)]">
                  {batD.design_mwh ? `${Number(batD.design_mwh).toLocaleString()} mWh` : "N/D"}
                </div>
              </div>
              <div className="p-2.5 rounded-lg bg-[var(--surface)] border border-[var(--border)]">
                <div className="text-[10.5px] text-[var(--text-dim)]">Capacidad actual</div>
                <div className="text-[13px] font-semibold font-mono-tabular text-[var(--accent)]">
                  {batD.full_mwh ? `${Number(batD.full_mwh).toLocaleString()} mWh` : "N/D"}
                </div>
              </div>
              <div className="p-2.5 rounded-lg bg-[var(--surface)] border border-[var(--border)]">
                <div className="text-[10.5px] text-[var(--text-dim)]">Ciclos de carga</div>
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
            title="Comparador Antes vs Después del Servicio"
            subtitle={
              compAntes
                ? `Referencia (${beforeCompare?.tiene_antes_manual ? "Punto 'Antes' fijado" : "Escaneo previo"}): ${compAntes.fecha}`
                : "Fija un punto 'Antes' antes de limpiar, optimizar o cambiar piezas."
            }
            right={
              <Button size="xs" variant="primary" disabled={markingBefore} onClick={handleMarkBefore}>
                <Flag className="w-3.5 h-3.5" />
                {markingBefore ? "Guardando…" : "Fijar punto 'Antes'"}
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
                label: "Score de Salud",
                before: compAntes?.health_score != null ? `${compAntes.health_score}` : "—",
                after: `${compActual?.health_score ?? score}`,
                delta: compDeltas.health_score,
                unit: " pts",
                goodPositive: true,
              },
              {
                label: "Espacio libre C:",
                before: compAntes?.c_libre_gb != null ? `${compAntes.c_libre_gb} GB` : "—",
                after: compActual?.c_libre_gb != null ? `${compActual.c_libre_gb} GB` : "—",
                delta: compDeltas.c_libre_gb,
                unit: " GB",
                goodPositive: true,
              },
              {
                label: "Apps en inicio",
                before: compAntes?.startup_habilitadas != null ? `${compAntes.startup_habilitadas}` : "—",
                after: `${compActual?.startup_habilitadas ?? 0}`,
                delta: compDeltas.startup_habilitadas,
                unit: "",
                goodPositive: false,
              },
              {
                label: "Errores crít. 14d",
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
                      {hasDelta ? `${numDelta > 0 ? "+" : ""}${numDelta}${m.unit}` : "Sin cambio"}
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
  const hw = hwState?.hw || {};
  const cores = live.cores?.length ? live.cores : hw.uso_por_nucleo || [];
  const modulos = hw.ram_modulos || [];
  const esDual = (hw.ram_ranuras_ocupadas || 0) >= 2;

  return (
    <div className="grid grid-cols-2 gap-4">
      <Card>
        <SectionHeading
          title="Unidad central de procesamiento (CPU)"
          subtitle={hw.nombre_cpu || "Procesador"}
          badge={<Badge tone="info">{hw.nucleos_fisicos || "?"}C / {hw.nucleos || "?"}T</Badge>}
        />
        <div className="grid grid-cols-3 gap-2 mb-3">
          {[
            ["Code Name", hw.cpu_codename || "N/D", "text-[var(--accent)]"],
            ["Socket", hw.cpu_socket || "N/D", "text-[var(--text)]"],
            ["Tech · TDP", `${hw.cpu_tecnologia_nm || "?"} · ${hw.cpu_tdp_max_w || "?"}`, "text-[var(--ok)]"],
            [
              "Reloj actual",
              hw.frecuencia_actual_mhz > 0
                ? `${Math.round(hw.frecuencia_actual_mhz)} MHz`
                : `${live.freq_ghz || hw.frecuencia_actual_ghz || "?"} GHz`,
              "text-[var(--accent)]",
            ],
            ["Multiplicador", hw.cpu_multiplicador || "N/D", "text-[var(--text)]"],
            ["Bus · VCore", `${Number(hw.cpu_bus_mhz || 100).toFixed(1)} MHz · ${hw.cpu_voltaje_v || "N/D"}`, "text-[var(--warn)]"],
            ["Fam / Mod / Step", `${hw.cpu_family || "?"} / ${hw.cpu_model || "?"} / ${hw.cpu_stepping || "?"}`, "text-[var(--text-sec)]"],
            ["Cachés L1/L2/L3", `${hw.cpu_l1_cache || "?"} / ${hw.cpu_l2_cache || "?"} / ${hw.cpu_l3_cache || "?"}`, "text-[var(--text)]"],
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
            Distribución viva por hilo lógico ({cores.length} hilos)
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
          title="Subsistema de memoria principal (RAM)"
          badge={<Badge tone="ok">{hw.ram_tipo || "DDR"} @ {hw.ram_velocidad_mhz || hw.ram_velocidad || "?"}</Badge>}
        />
        <div className="grid grid-cols-3 gap-2 mb-4">
          <div className="p-2.5 rounded-lg bg-[var(--surface)] border border-[var(--border)]">
            <div className="text-[10.5px] text-[var(--text-dim)]">Total</div>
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
          label="Uso de memoria física"
          pct={live.ram ?? hw.ram_uso_pct ?? 0}
          rightText={`${Number(live.ram ?? hw.ram_uso_pct ?? 0).toFixed(1)}%`}
          warn={75}
          err={90}
        />

        <div className="mt-4">
          <div className="text-[11px] font-semibold text-[var(--ok)] mb-2">
            Módulos físicos detectados (SMBIOS)
          </div>
          <div className="space-y-2 max-h-[300px] overflow-y-auto pr-1">
            {modulos.length === 0 ? (
              <div className="p-3 rounded-lg bg-[var(--surface)] border border-[var(--border)] text-[12px] text-[var(--text-dim)]">
                Sin detalle individual de slots vía WMI/SMBIOS todavía.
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
  const gpus = hwState?.hw?.gpus || [];
  return (
    <div className="space-y-4">
      {gpus.length === 0 ? (
        <Card>
          <Badge tone="warn">Detectando adaptadores gráficos o sin GPU reportada vía WMI</Badge>
        </Card>
      ) : (
        gpus.map((g, idx) => {
          const vram = Number(g.vram_mb) || 0;
          return (
            <Card key={idx}>
              <SectionHeading
                title={g.nombre || `Adaptador Gráfico #${idx + 1}`}
                subtitle={`Adaptador #${idx + 1} · Procesador ${g.procesador || "N/A"}`}
                badge={<Badge tone={vram >= 2048 ? "ok" : "info"}>VRAM {vram || "?"} MB</Badge>}
              />
              <div className="grid grid-cols-3 gap-3 mb-3">
                <DataRow label="Driver" value={g.driver_version || "N/A"} badge={<Badge tone="ok">WDDM</Badge>} />
                <DataRow
                  label="Resolución"
                  value={g.resolucion ? `${g.resolucion}${g.refresh_hz ? ` @ ${g.refresh_hz} Hz` : ""}` : "N/D"}
                />
                <DataRow label="VRAM dedicada" value={`${vram || "?"} MB`} />
              </div>
              <MeterBar
                label="Capacidad VRAM (referencia 16 GB)"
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

export function DisksView({ hwState }) {
  const hw = hwState?.hw || {};
  const fisicos = hw.discos_fisicos || [];
  const partics = hw.particiones || [];
  const smartList = hw.smart_info?.discos || [];

  return (
    <div className="grid grid-cols-12 gap-4">
      <Card className="col-span-5">
        <SectionHeading title="Unidades físicas y S.M.A.R.T." badge={<Badge tone="info">{fisicos.length} unidad(es)</Badge>} />
        <div className="space-y-2.5">
          {fisicos.length === 0 ? (
            <div className="text-[12px] text-[var(--text-dim)] p-3 rounded-lg bg-[var(--surface)] border border-[var(--border)]">
              Consultando unidades físicas vía WMI…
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
                    Interfaz: {d.interfaz || "?"} · Capacidad: {d.capacidad_gb || "?"} GB
                  </div>
                  {sm && (
                    <div className={`text-[11px] font-mono-tabular ${smColor}`}>
                      S.M.A.R.T.: {saludS}
                      {sm.vida_restante_pct != null ? ` · Vida útil: ${sm.vida_restante_pct}%` : ""}
                      {sm.temp_c != null ? ` · Temp: ${sm.temp_c}°C` : ""}
                      {sm.horas != null ? ` · Uso: ${sm.horas} h` : ""}
                      {errIo > 0 ? ` · Errores I/O: ${errIo}` : ""}
                    </div>
                  )}
                </div>
              );
            })
          )}
        </div>
      </Card>

      <Card className="col-span-7">
        <SectionHeading title="Particiones lógicas y ocupación" badge={<Badge tone="ok">{partics.length} volumen(es)</Badge>} />
        <div className="space-y-3">
          {partics.map((p, idx) => {
            const uso = Number(p.uso_pct ?? p.porcentaje ?? 0);
            const tone = uso >= 90 ? "err" : uso >= 80 ? "warn" : "ok";
            return (
              <div key={idx} className="p-3.5 rounded-lg bg-[var(--surface)] border border-[var(--border)] space-y-2">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-[13px]">
                    Volumen {p.letra || p.dispositivo || "?"} ({p.fs || "NTFS"})
                  </span>
                  <Badge tone={tone}>{uso >= 90 ? "SATURADO" : uso >= 80 ? "CARGA ALTA" : "SALUDABLE"}</Badge>
                </div>
                <MeterBar
                  label={`Usado: ${p.usado_gb} GB de ${p.total_gb} GB`}
                  pct={uso}
                  rightText={`Libre: ${p.libre_gb} GB (${uso.toFixed(1)}%)`}
                  warn={80}
                  err={90}
                />
              </div>
            );
          })}
        </div>
      </Card>
    </div>
  );
}

export function NetworkView({ hwState, onStartTreeBranch, onOpenMap2D, onNavigate }) {
  const hw = hwState?.hw || {};
  const wnet = hw.wifi_dns || {};
  const wf = wnet.wifi || {};
  const adaptador = String(hw.adaptador_activo || "Ninguno");
  const latStr = String(hw.latencia_ms || "N/A");
  const latMs = Number.parseFloat(latStr.replace(/[^0-9.]/g, ""));
  const hasLat = !Number.isNaN(latMs) && !latStr.toUpperCase().startsWith("N/A");
  const conectado = adaptador !== "" && adaptador !== "Ninguno" && !latStr.toUpperCase().startsWith("N/A");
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
    status: "Mide tu velocidad real con 8 flujos de bajada y 4 de subida en paralelo.",
    subtext: "PULSA GO PARA MEDIR",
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
            ? "↓ MIDIENDO BAJADA"
            : p.phase === "upload"
            ? "↑ MIDIENDO SUBIDA"
            : "MIDIENDO LATENCIA",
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
          subtext: "TEST COMPLETADO",
          status: `${res.perfil} · Pérdida: ${res.loss_pct}% · Bajada ${res.download_mbps} Mbps · Subida ${res.upload_mbps} Mbps`,
        }));
      } else {
        setSpeed((s) => ({
          ...s,
          phase: "idle",
          mbps: 0,
          subtext: "ERROR DE RED",
          status: res?.error || "No se pudo completar el speedtest.",
        }));
      }
    });
    return () => {
      u1();
      u2();
      u3();
    };
  }, []);

  async function toggleSpeedtest() {
    if (running) {
      await callApi("speedtest_stop");
      setRunning(false);
      setSpeed((s) => ({ ...s, phase: "idle", mbps: 0, subtext: "CANCELADO", status: "Prueba cancelada." }));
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
      subtext: "MIDIENDO PING…",
      status: "Conectando con el nodo más cercano…",
    }));
    await callApi("speedtest_start");
  }

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-3 gap-3">
        <KpiCard label="Adaptador activo" value={adaptador} sub="Interfaz de salida" toneColor={conectado ? "var(--ok)" : "var(--err)"} />
        <KpiCard label="Dirección IPv4 local" value={hw.ip_local || "N/A"} sub="Pila TCP/IP" toneColor="var(--accent)" />
        <KpiCard
          label="Latencia DNS (Ping)"
          value={latStr}
          sub={hasLat ? (latMs < 60 ? "Óptima (<60 ms)" : "Elevada") : "Sin respuesta ICMP"}
          toneColor={hasLat && latMs < 100 ? "var(--ok)" : "var(--warn)"}
        />
      </div>

      <Card>
        <SectionHeading
          title="Diagnóstico rápido de conectividad y entorno"
          badge={<Badge tone={conectado ? "ok" : "warn"}>{conectado ? "ONLINE" : "REVISAR"}</Badge>}
          right={
            <div className="flex gap-2">
              <Button size="xs" variant="accent" onClick={() => onStartTreeBranch(7)}>
                Diagnosticar Red (Rama #8)
              </Button>
              <Button size="xs" variant="surface" onClick={() => (onOpenMap2D ? onOpenMap2D("Adaptador de Red") : onNavigate("mapa2d"))}>
                Ver Panel I/O en Mapa 2D
              </Button>
            </div>
          }
        />
        <div className="grid grid-cols-3 gap-3 mb-3">
          <DataRow label="Estado de enlace" value={conectado ? "Conectado con salida DNS" : "Enlace limitado"} />
          <DataRow label="Sistema operativo" value={`${hw.so || "?"} (Build ${hw.so_build || "?"})`} />
          <DataRow label="Tiempo activo" value={hw.uptime || "?"} />
        </div>
        {hasLat && (
          <MeterBar
            label="Calidad de respuesta de red"
            pct={calidad}
            rightText={`${latStr} (índice ${Math.round(calidad)}/100)`}
            warn={101}
            err={101}
          />
        )}
      </Card>

      <Card>
        <SectionHeading
          title="Speedtest multi-flujo (Ookla style)"
          subtitle={`Servidor: ${speed.server}`}
        />

        <div className="grid grid-cols-4 gap-2 mb-4">
          <KpiCard label="Ping (ms)" value={speed.ping} sub="Latencia" toneColor="var(--warn)" />
          <KpiCard label="Jitter (ms)" value={speed.jitter} sub="Estabilidad" toneColor="var(--text)" />
          <KpiCard label="↓ Bajada (Mbps)" value={speed.dl} sub="8 flujos" toneColor="var(--accent)" />
          <KpiCard label="↑ Subida (Mbps)" value={speed.ul} sub="4 flujos" toneColor="var(--violet)" />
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
                    ? `${wf.ssid || "Activo"} · Señal ${wf.senal_pct ?? "?"}% (${
                        wf.senal_pct >= 75 ? "Excelente" : wf.senal_pct >= 50 ? "Media" : "Débil"
                      })${wf.radio ? ` · Radio: ${wf.radio}` : ""}${wf.canal ? ` · Canal: ${wf.canal}` : ""}${
                        wf.vel_rx_mbps ? ` · Enlace Rx: ${wf.vel_rx_mbps} Mbps` : ""
                      }`
                    : "No conectado (enlace por Ethernet o interfaz inalámbrica inactiva)."}
                </div>
                <div>
                  DNS → Sistema: {wnet.dns_sistema_ms ?? "N/D"} ms · Cloudflare 1.1.1.1: {wnet.dns_cloudflare_ms ?? "N/D"} ms · Google 8.8.8.8:{" "}
                  {wnet.dns_google_ms ?? "N/D"} ms · <strong className="text-[var(--accent)]">Sugerido: {wnet.recomendacion_dns || "Actual"}</strong>
                </div>
              </div>
            )}
            <Button variant={running ? "danger" : "primary"} size="lg" onClick={toggleSpeedtest}>
              {running ? <Square className="w-3.5 h-3.5" /> : <Play className="w-3.5 h-3.5" />}
              {running ? "Detener test" : "GO · Medir Internet"}
            </Button>
          </div>
        </div>
      </Card>
    </div>
  );
}

export function StartupRestoreView({ hwState, pushToast }) {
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
          title="Puntos de restauración de Windows"
          subtitle={rp.recomendacion || "Crea un respaldo antes de actualizar drivers o tocar ajustes."}
          badge={
            <Badge tone={!rp.ok ? "neutral" : !rp.proteccion_activa ? "err" : rp.alerta_sin_reciente ? "warn" : "ok"}>
              {!rp.ok ? "NO DISPONIBLE" : !rp.proteccion_activa ? "PROTECCIÓN APAGADA" : `${rp.total || 0} PUNTO(S)`}
            </Badge>
          }
          right={
            <Button size="xs" variant="surface" onClick={refreshRp} disabled={busyRp}>
              <RefreshCw className={`w-3.5 h-3.5 ${busyRp ? "animate-spin" : ""}`} /> Actualizar
            </Button>
          }
        />

        <div className="space-y-1.5 mb-3">
          {(rp.puntos || []).length === 0 ? (
            <div className="text-[12px] text-[var(--text-dim)] p-3 rounded-lg bg-[var(--surface)] border border-[var(--border)]">
              No hay puntos de restauración listados aún.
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
            pushToast(r?.ok ? "Consola UAC abierta para crear Punto de Restauración." : r?.error || "Error", r?.ok ? "ok" : "err");
          }}>
            <Shield className="w-3.5 h-3.5" /> Crear punto ahora (UAC)
          </Button>
          <Button size="sm" variant="accent" onClick={async () => {
            const r = await callApi("restore_enable_protection");
            pushToast(r?.ok ? "Consola UAC abierta para activar Protección C:." : r?.error || "Error", r?.ok ? "ok" : "err");
          }}>
            Activar Protección C:
          </Button>
          <Button size="sm" variant="warn" onClick={() => callApi("restore_open_rstrui")}>
            <RotateCcw className="w-3.5 h-3.5" /> Restaurar Sistema (Windows)
          </Button>
        </div>
      </Card>

      <Card>
        <SectionHeading
          title="Aplicaciones de arranque (StartupApproved + MITRE T1547.001)"
          subtitle="Desactivar un programa usa el interruptor oficial de Windows sin borrar archivos."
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
              placeholder="Filtrar por nombre, editor, origen o riesgo…"
              className="w-full h-8 pl-8 pr-3 rounded-lg bg-[var(--surface)] border border-[var(--border-strong)] text-[12.5px] text-[var(--text)] focus:outline-none focus:border-[var(--accent)]"
            />
          </div>
          <Button size="sm" variant="surface" onClick={rescanArr} disabled={busyArr}>
            <RefreshCw className={`w-3.5 h-3.5 ${busyArr ? "animate-spin" : ""}`} /> Re-escanear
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
                  {it.habilitada ? "Desactivar" : "Activar"}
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
  const hw = hwState?.hw || {};
  const upgrades = hwState?.upgrades || [];
  const bios = hwState?.bios || {};
  const biosAdv = hwState?.bios_advertencias || [];
  const pnp = hw.pnp_reinicio || {};
  const evs = hw.eventos_criticos || {};
  const lb = hw.linea_base_diff || {};

  const [iaText, setIaText] = useState(
    "Presiona 'Ejecutar Auditoría IA' para evaluar equilibrio CPU/RAM/GPU/SSD, cuellos de botella y salud térmica mediante analizar-dispositivo-ia."
  );
  const [iaBadge, setIaBadge] = useState({ text: "Listo", tone: "info" });
  const [busyIa, setBusyIa] = useState(false);

  const [tempMsg, setTempMsg] = useState("Escanea únicamente directorios temporales de usuario (rechaza symlinks y rutas de sistema).");
  const [benchMsg, setBenchMsg] = useState("Mide velocidad secuencial real de escritura (con fsync) y lectura de 32 MB.");
  const [dismMsg, setDismMsg] = useState(
    `Drivers PnP con error: ${pnp.errores_criticos ?? 0} · Reinicio pendiente: ${pnp.reinicio_pendiente ? "Sí" : "No"}`
  );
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
          title="Auditoría forense IA — Hardware PC / Laptop (Gemini + Heurística)"
          badge={<Badge tone={iaBadge.tone}>{iaBadge.text}</Badge>}
          right={
            <Button size="sm" variant="primary" onClick={runIaAudit} disabled={busyIa}>
              <Sparkles className="w-3.5 h-3.5" /> {busyIa ? "Analizando…" : "Ejecutar Auditoría IA"}
            </Button>
          }
        />
        <pre className="p-3.5 rounded-lg bg-[var(--surface)] border border-[var(--border)] font-mono-tabular text-[12px] text-[var(--text-sec)] whitespace-pre-wrap max-h-[180px] overflow-y-auto">
          {iaText}
        </pre>
      </Card>

      <Card>
        <SectionHeading title="Asistente de upgrades determinista" badge={<Badge tone="ok">{upgrades.length} recomendación(es)</Badge>} />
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
          <SectionHeading title="Limpiador seguro (%TEMP% usuario)" />
          <p className="text-[12px] text-[var(--text-sec)] mb-3">{tempMsg}</p>
          <div className="flex gap-2">
            <Button size="sm" variant="surface" onClick={async () => {
              const r = await callApi("scan_temp_files");
              if (r?.ok) setTempMsg(`Detectados ${r.archivos} archivo(s) (~${Number(r.mb || 0).toFixed(2)} MB) seguros.`);
            }}>
              <Search className="w-3.5 h-3.5" /> Escanear
            </Button>
            <Button size="sm" variant="primary" onClick={async () => {
              const r = await callApi("clean_temp_files");
              if (r?.ok) setTempMsg(`Liberados ${Number(r.mb_liberados || 0).toFixed(2)} MB (${r.eliminados} borrados, ${r.omitidos} omitidos).`);
            }}>
              <Trash2 className="w-3.5 h-3.5" /> Limpiar temporales
            </Button>
          </div>
        </Card>

        <Card>
          <SectionHeading title="Benchmark rápido de disco (32 MB)" />
          <p className="text-[12px] text-[var(--text-sec)] mb-3 font-mono-tabular">{benchMsg}</p>
          <Button
            size="sm"
            variant="accent"
            disabled={busyBench}
            onClick={async () => {
              setBusyBench(true);
              setBenchMsg("Escribiendo y leyendo 32 MB en disco…");
              const r = await callApi("run_disk_benchmark");
              setBusyBench(false);
              if (r?.ok) setBenchMsg(`Escritura: ${r.write_mb_s} MB/s · Lectura: ${r.read_mb_s} MB/s · ${r.perfil}`);
              else setBenchMsg(r?.error || "Error en benchmark.");
            }}
          >
            <Gauge className="w-3.5 h-3.5" /> {busyBench ? "Midiendo…" : "Medir velocidad disco"}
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
          <SectionHeading title="Forense de eventos (14d) y línea base" />
          <div className="font-mono-tabular text-[11.5px] text-[var(--text-sec)] space-y-1 mb-3">
            <div>
              Apagones (41): {evs.kernel_power_41 ?? 0} · BSOD (1001): {evs.bsod_1001 ?? 0} · WHEA: {evs.whea_hw ?? 0} · Disco I/O: {evs.disk_io ?? 0} · Minidumps: {evs.minidumps_recientes ?? 0}
            </div>
            <div>
              {evLista.length > 0
                ? `Último: [${evLista[0].fecha}] ${evLista[0].tipo}`
                : "Sin eventos críticos registrados en 14 días."}
            </div>
            {lb.resumen && <div className="text-[var(--accent)]">Línea base: {lb.resumen}</div>}
          </div>
          <Button size="sm" variant="primary" onClick={onRunExpress}>
            <Zap className="w-3.5 h-3.5" /> Abrir Auto-Diagnóstico Express
          </Button>
        </Card>
      </div>

      <Card>
        <SectionHeading
          title="Asistente BIOS / UEFI y virtualización"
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
            <Wrench className="w-3.5 h-3.5" /> Reiniciar a BIOS / UEFI (3 avisos)
          </Button>
          <Button size="sm" variant="accent" onClick={async () => {
            const r = await callApi("bios_enable_virtualization");
            pushToast(r?.ok ? "Consola elevada abierta para habilitar VirtualMachinePlatform + WSL2." : r?.error || "Error", r?.ok ? "ok" : "err");
          }}>
            <Cpu className="w-3.5 h-3.5" /> Virtualización Windows (DISM)
          </Button>
          <Button size="sm" variant="primary" onClick={async () => {
            const r = await callApi("restore_create");
            pushToast(r?.ok ? "Consola UAC abierta para crear Punto de Restauración previo." : r?.error || "Error", r?.ok ? "ok" : "err");
          }}>
            <Shield className="w-3.5 h-3.5" /> Punto Restauración Previo
          </Button>
        </div>
      </Card>

      {/* Modal Guiado de 3 Advertencias Fundamentales antes de reiniciar a BIOS/UEFI */}
      <Modal
        open={biosWizardOpen}
        title="Advertencias de Seguridad antes de BIOS / UEFI"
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
                    <span>Confirmo que cerré mis archivos, entendí las 3 advertencias y deseo reiniciar directo a la BIOS.</span>
                  </label>
                )}
              </div>
              <div className="flex items-center justify-between gap-2">
                <div className="flex gap-2">
                  <Button size="sm" variant="surface" onClick={() => setBiosWizardOpen(false)}>
                    Cancelar
                  </Button>
                  <Button size="sm" variant="surface" disabled={biosStep === 0} onClick={() => setBiosStep((s) => Math.max(0, s - 1))}>
                    Atrás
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
                    pushToast(r?.ok ? "Reinicio directo a BIOS/UEFI programado." : r?.error || "No disponible", r?.ok ? "ok" : "err");
                  }}
                >
                  {cur.boton || (isLast ? "Reiniciar a BIOS / UEFI" : "Siguiente advertencia")}
                </Button>
              </div>
            </div>
          );
        })()}
      </Modal>
    </div>
  );
}
