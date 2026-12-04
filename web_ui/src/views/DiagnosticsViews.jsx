import React, { useEffect, useMemo, useState } from "react";
import {
  GitBranch,
  Play,
  Square,
  Zap,
  Search,
  Save,
  Box,
  Cpu,
  RotateCcw,
  Check,
  X,
  ArrowRight,
  Map,
  Activity,
  Wrench,
} from "lucide-react";
import { callApi, subscribeEvent } from "../lib/bridge";
import { Badge, Button, Card, KpiCard, MeterBar, SectionHeading, SkeletonPanel } from "../components/Primitives";

// ── 1. ÁRBOL DE DIAGNÓSTICO (3 FASES FORWARD-CHAINING) ──────────────────────

export function TreeDiagView({
  boot,
  initialBranch = null,
  initialVerdict = null,
  onOpenTwin3D,
  onOpenMap2D,
  onNavigate,
  pushToast,
}) {
  const [ramasFallback, setRamasFallback] = useState([]);
  const [loadingCatalog, setLoadingCatalog] = useState(false);
  const ramas = boot?.ramas_arbol?.length ? boot.ramas_arbol : ramasFallback;
  const [fase, setFase] = useState(initialBranch !== null ? 1 : 0);
  const [rama, setRama] = useState(initialBranch ?? -1);
  const [paso, setPaso] = useState(0);
  const [fanSpins, setFanSpins] = useState(false);
  const [verdict, setVerdict] = useState(null); // { dictamen, ticket_id, ficha_cpuz }
  const [saved, setSaved] = useState(false);

  async function ensureCatalog() {
    setLoadingCatalog(true);
    const res = await callApi("get_diagnostic_catalog");
    setLoadingCatalog(false);
    if (res?.ok && Array.isArray(res.ramas_arbol)) {
      setRamasFallback(res.ramas_arbol);
    }
  }

  useEffect(() => {
    if (!boot?.ramas_arbol?.length && ramasFallback.length === 0) {
      ensureCatalog();
    }
  }, [boot?.ramas_arbol]);

  useEffect(() => {
    if (initialBranch !== null && initialBranch >= 0) {
      setRama(initialBranch);
      setFase(1);
      setPaso(0);
      setVerdict(null);
      setSaved(false);
    }
  }, [initialBranch]);

  useEffect(() => {
    if (initialVerdict?.code) {
      finishCode(initialVerdict.code);
    }
  }, [initialVerdict?.ts, initialVerdict?.code]);

  async function finishCode(code) {
    const res = await callApi("diag_get_verdict", code);
    if (res?.ok) {
      setVerdict(res);
      setFase(2);
      setSaved(false);
    }
  }

  async function finishEnergy(intermitente) {
    const res = await callApi("diag_eval_energy", fanSpins, intermitente);
    if (res?.ok) {
      setVerdict(res);
      setFase(2);
      setSaved(false);
    }
  }

  async function saveReport() {
    if (!verdict) return;
    const res = await callApi("save_verdict_report", verdict.dictamen, true);
    if (res?.ok) {
      setSaved(true);
      pushToast(`Reporte ${res.ticket_id} guardado (TXT + JSON) y sincronizado a Supabase.`, "ok");
    } else {
      pushToast(res?.error || "No se pudo guardar el reporte.", "err");
    }
  }

  function resetTree() {
    setFase(0);
    setRama(-1);
    setPaso(0);
    setVerdict(null);
    setSaved(false);
  }

  function renderQuestion() {
    const Binary = ({ q, onYes, onNo }) => (
      <div className="space-y-5">
        <div className="p-5 rounded-xl bg-[var(--surface)] border border-[var(--border-strong)]">
          <div className="text-[11px] font-semibold text-[var(--warn)] mb-1.5">
            Pregunta de verificación técnica · Paso #{paso + 1}
          </div>
          <div className="text-[16px] font-semibold text-[var(--text)]">{q}</div>
        </div>
        <div className="flex gap-3">
          <Button variant="primary" size="lg" onClick={onYes}>
            <Check className="w-4 h-4" /> Sí, se cumple
          </Button>
          <Button variant="surface" size="lg" onClick={onNo}>
            <X className="w-4 h-4" /> No se cumple
          </Button>
        </div>
      </div>
    );

    if (rama === 0) {
      if (paso === 0)
        return <Binary q="¿El cable de energía está firmemente conectado al tomacorriente?" onYes={() => setPaso(1)} onNo={() => finishCode(101)} />;
      if (paso === 1)
        return <Binary q="¿El interruptor trasero de la fuente está en posición ON / 'I'?" onYes={() => setPaso(2)} onNo={() => finishCode(102)} />;
      if (paso === 2)
        return (
          <Binary
            q="¿Al intentar encender, el ventilador de la fuente gira aunque sea un instante?"
            onYes={() => { setFanSpins(true); setPaso(3); }}
            onNo={() => { setFanSpins(false); setPaso(3); }}
          />
        );
      return <Binary q="¿El equipo enciende aleatoriamente (a veces sí y a veces no)?" onYes={() => finishEnergy(true)} onNo={() => finishEnergy(false)} />;
    }
    if (rama === 1) {
      const opts = [
        ["1. Pitidos cortos repetitivos (fallo de inicialización de memoria RAM)", 201],
        ["2. 1 pitido largo + 2 o 3 cortos (falla en tarjeta gráfica / PCIe)", 202],
        ["3. Tono continuo ininterrumpido (cortocircuito o falla eléctrica en placa)", 203],
        ["4. Sin pitidos, pero el monitor permanece negro sin señal de video", 204],
      ];
      return (
        <div className="space-y-2.5">
          <div className="text-[14px] font-semibold mb-3">
            Seleccione el patrón de pitidos o comportamiento de video al arrancar:
          </div>
          {opts.map(([txt, code]) => (
            <Button key={code} variant="surface" size="lg" className="w-full justify-start" onClick={() => finishCode(code)}>
              {txt}
            </Button>
          ))}
        </div>
      );
    }
    if (rama === 2) {
      if (paso === 0)
        return <Binary q="¿El ventilador del procesador gira al intentar arrancar?" onYes={() => setPaso(1)} onNo={() => finishCode(301)} />;
      return <Binary q="¿Se ha cambiado la pasta térmica en los últimos 2 años?" onYes={() => finishCode(303)} onNo={() => finishCode(302)} />;
    }
    if (rama === 3) {
      if (paso === 0)
        return <Binary q="¿El equipo se reinicia ANTES de mostrar el logo de la marca (BIOS)?" onYes={() => finishCode(401)} onNo={() => setPaso(1)} />;
      return <Binary q="¿Llega a mostrar el logo de Windows antes de reiniciarse?" onYes={() => finishCode(403)} onNo={() => finishCode(402)} />;
    }
    if (rama === 4) {
      return <Binary q="¿El SSD NVMe desaparece del sistema tras un rato de uso intensivo?" onYes={() => finishCode(501)} onNo={() => finishCode(502)} />;
    }
    if (rama === 5) {
      if (paso === 0)
        return <Binary q="¿El uso de CPU en reposo supera el 40% en el Administrador de Tareas?" onYes={() => finishCode(601)} onNo={() => setPaso(1)} />;
      return <Binary q="¿El disco de almacenamiento se mantiene al 100% de uso constante?" onYes={() => finishCode(602)} onNo={() => finishCode(603)} />;
    }
    if (rama === 6) {
      return <Binary q="¿Ocurren pantallazos azules (BSOD) durante juegos o tareas pesadas?" onYes={() => finishCode(702)} onNo={() => finishCode(701)} />;
    }
    if (paso === 0)
      return <Binary q="¿El adaptador de red aparece conectado (Wi-Fi o Ethernet activo)?" onYes={() => setPaso(1)} onNo={() => finishCode(801)} />;
    return <Binary q="¿Puede navegar pero sufre ping alto, cortes o pérdida de paquetes?" onYes={() => finishCode(802)} onNo={() => finishCode(803)} />;
  }

  return (
    <div className="space-y-4">
      <Card>
        <SectionHeading
          title="Asistente inferencial avanzado — Árbol de decisión"
          subtitle="Encadenamiento hacia adelante (Forward-Chaining) con ticket técnico y gemelo digital."
          badge={
            <Badge tone={fase === 2 ? "ok" : fase === 1 ? "warn" : "info"}>
              {fase === 0 ? "Fase 1/3 · Selección de rama" : fase === 1 ? `Fase 2/3 · Rama #${rama + 1}` : "Fase 3/3 · Dictamen"}
            </Badge>
          }
          right={
            fase > 0 && (
              <Button size="xs" variant="surface" onClick={resetTree}>
                <RotateCcw className="w-3.5 h-3.5" /> Cambiar rama
              </Button>
            )
          }
        />

        {fase === 0 && (
          loadingCatalog && ramas.length === 0 ? (
            <SkeletonPanel rows={4} />
          ) : ramas.length === 0 ? (
            <div className="p-6 rounded-xl bg-[var(--surface)] border border-[var(--border)] text-center space-y-3">
              <div className="text-[13px] text-[var(--text-sec)]">
                No se pudieron cargar las ramas de diagnóstico del motor inferencial.
              </div>
              <Button size="sm" variant="accent" onClick={ensureCatalog}>
                <RotateCcw className="w-3.5 h-3.5" /> Reintentar carga
              </Button>
            </div>
          ) : (
            <div className="grid grid-cols-2 gap-3">
              {ramas.map((r) => (
                <div
                  key={r.id}
                  className="p-3.5 rounded-xl bg-[var(--surface)] border border-[var(--border)] hover:border-[var(--accent)]/50 transition-colors flex flex-col justify-between gap-2.5"
                >
                  <div>
                    <div className="flex items-center gap-2 mb-1">
                      <Badge tone="info">Rama #{r.id + 1}</Badge>
                      <span className="font-semibold text-[13px]">{r.titulo}</span>
                    </div>
                    <p className="text-[12px] text-[var(--text-sec)]">{r.detalle}</p>
                  </div>
                  <Button
                    variant="primary"
                    size="sm"
                    className="w-full"
                    onClick={() => { setRama(r.id); setFase(1); setPaso(0); }}
                  >
                    Iniciar diagnóstico <ArrowRight className="w-3.5 h-3.5" />
                  </Button>
                </div>
              ))}
            </div>
          )
        )}

        {fase === 1 && renderQuestion()}

        {fase === 2 && verdict?.dictamen && (
          <div className="space-y-4">
            <div className="p-4 rounded-xl bg-[var(--surface)] border border-[var(--border-strong)] space-y-2">
              <div className="flex flex-wrap items-center gap-2">
                <Badge tone="ok">DIAGNÓSTICO COMPLETADO</Badge>
                <Badge tone="err">{verdict.dictamen.categoria}</Badge>
                <Badge tone="info">{verdict.dictamen.subcategoria}</Badge>
                <Badge tone={saved ? "ok" : "warn"}>
                  {saved ? `Guardado: ${verdict.ticket_id}` : `Código #${verdict.dictamen.codigo}`}
                </Badge>
              </div>
              <h3 className="text-[16px] font-bold text-[var(--text)]">{verdict.dictamen.descripcion}</h3>
            </div>

            <pre className="p-4 rounded-xl bg-[var(--surface)] border border-[var(--border)] font-mono-tabular text-[12px] text-[var(--text-sec)] whitespace-pre-wrap max-h-[260px] overflow-y-auto">
              {`GUÍA DE SOLUCIÓN PASO A PASO:\n${verdict.dictamen.solucion}\n\n${verdict.ficha_cpuz || ""}`}
            </pre>

            <div className="flex flex-wrap gap-2">
              <Button variant="accent" size="md" onClick={() => onOpenTwin3D(verdict.ticket_id)}>
                <Box className="w-4 h-4" /> Ver Gemelo Digital 3D
              </Button>
              <Button variant="warn" size="md" onClick={() => onOpenMap2D(verdict.dictamen.categoria)}>
                <Map className="w-4 h-4" /> Ver Mapa 2D
              </Button>
              <Button variant="primary" size="md" onClick={saveReport}>
                <Save className="w-4 h-4" /> Guardar Ticket y Reporte
              </Button>
              <Button variant="surface" size="md" onClick={resetTree}>
                <RotateCcw className="w-4 h-4" /> Nueva consulta
              </Button>
              {Number(verdict.dictamen.codigo) === 603 && (
                <Button variant="surface" size="md" onClick={() => onNavigate("Inicio & Respaldo")}>
                  Abrir Gestor de Arranque
                </Button>
              )}
            </div>
          </div>
        )}
      </Card>
    </div>
  );
}

// ── 2. DIAGNÓSTICO MULTISÍNTOMA ──────────────────────────────────────────────

export function MultisymptomView({
  boot,
  initialSymptoms = null,
  onStartTreeBranch,
  onOpenVerdict,
  onOpenMap2D,
  pushToast,
}) {
  const [sintomasFallback, setSintomasFallback] = useState([]);
  const sintomas = boot?.sintomas?.length ? boot.sintomas : sintomasFallback;
  const [selected, setSelected] = useState([]);
  const [filter, setFilter] = useState("");
  const [results, setResults] = useState([]);

  useEffect(() => {
    if (!boot?.sintomas?.length && sintomasFallback.length === 0) {
      callApi("get_diagnostic_catalog").then((res) => {
        if (res?.ok && Array.isArray(res.sintomas)) setSintomasFallback(res.sintomas);
      });
    }
  }, [boot?.sintomas]);

  useEffect(() => {
    if (initialSymptoms?.list && Array.isArray(initialSymptoms.list)) {
      const clean = initialSymptoms.list.map(Number).filter((n) => !Number.isNaN(n) && n >= 0);
      setSelected(clean);
      if (clean.length > 0) {
        callApi("diag_eval_multisymptom", clean).then((res) => {
          if (res?.ok) setResults(res.resultados || []);
        });
      }
    }
  }, [initialSymptoms?.ts]);

  const visible = useMemo(() => {
    const q = filter.trim().toLowerCase();
    return sintomas
      .map((txt, idx) => ({ txt, idx }))
      .filter((it) => !q || it.txt.toLowerCase().includes(q));
  }, [sintomas, filter]);

  function toggleIdx(idx) {
    setSelected((prev) => (prev.includes(idx) ? prev.filter((x) => x !== idx) : [...prev, idx]));
  }

  async function calc(indicesOverride = null) {
    const list = indicesOverride ?? selected;
    if (list.length === 0) {
      pushToast("Marca al menos un síntoma observable.", "warn");
      return;
    }
    const res = await callApi("diag_eval_multisymptom", list);
    if (res?.ok) setResults(res.resultados || []);
  }

  async function autoDetect() {
    const res = await callApi("run_express_autodiag");
    const det = res?.result?.sintomas_detectados || [];
    setSelected(det);
    if (det.length > 0) {
      await calc(det);
      pushToast(`${det.length} síntoma(s) marcados automáticamente por telemetría.`, "ok");
    } else {
      pushToast("Sin síntomas anómalos detectados automáticamente en sensores.", "info");
    }
  }

  return (
    <div className="grid grid-cols-12 gap-4">
      <Card className="col-span-5 flex flex-col">
        <SectionHeading
          title="1. Seleccione síntomas observables"
          badge={<Badge tone="info">{selected.length} seleccionado(s)</Badge>}
        />
        <input
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
          placeholder="Filtrar síntomas (ej. pantalla, disco, red)…"
          className="h-8 px-3 mb-2.5 rounded-lg bg-[var(--surface)] border border-[var(--border-strong)] text-[12.5px] text-[var(--text)] focus:outline-none focus:border-[var(--accent)]"
        />
        <div className="space-y-1.5 max-h-[380px] overflow-y-auto pr-1 flex-1">
          {visible.map(({ txt, idx }) => {
            const on = selected.includes(idx);
            return (
              <label
                key={idx}
                className={`flex items-center gap-2.5 px-2.5 py-2 rounded-lg border cursor-pointer text-[12px] transition-colors ${
                  on
                    ? "bg-[var(--accent-soft)] border-[var(--accent)]/40 text-[var(--text)]"
                    : "bg-[var(--surface)] border-[var(--border)] text-[var(--text-sec)] hover:text-[var(--text)]"
                }`}
              >
                <input
                  type="checkbox"
                  checked={on}
                  onChange={() => toggleIdx(idx)}
                  className="accent-[var(--accent)]"
                />
                <span>
                  {String(idx + 1).padStart(2, "0")}. {txt}
                </span>
              </label>
            );
          })}
        </div>

        <div className="flex gap-2 mt-3">
          <Button variant="primary" size="sm" className="flex-1" onClick={() => calc()}>
            <Play className="w-3.5 h-3.5" /> Calcular probabilidades
          </Button>
          <Button variant="accent" size="sm" onClick={autoDetect}>
            <Zap className="w-3.5 h-3.5" /> Auto-detectar
          </Button>
          <Button variant="surface" size="sm" onClick={() => { setSelected([]); setResults([]); }}>
            Limpiar
          </Button>
        </div>
      </Card>

      <Card className="col-span-7 flex flex-col">
        <SectionHeading title="2. Ranking bayesiano de causas probables" badge={<Badge tone="ok">{results.length} resultado(s)</Badge>} />
        {results.length === 0 ? (
          <div className="flex-1 flex items-center justify-center p-8 rounded-xl bg-[var(--surface)] border border-[var(--border)] text-[12.5px] text-[var(--text-dim)] text-center">
            Selecciona uno o más síntomas a la izquierda (o pulsa "Auto-detectar") para calcular probabilidades.
          </div>
        ) : (
          <div className="space-y-3 max-h-[455px] overflow-y-auto pr-1">
            {results.map((r, idx) => (
              <div key={idx} className="p-3.5 rounded-xl bg-[var(--surface)] border border-[var(--border)] space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2 min-w-0">
                    <Badge tone={idx === 0 ? "err" : "info"}>#{idx + 1}</Badge>
                    <span className="font-semibold text-[13px] truncate">{r.causa}</span>
                  </div>
                  <span className="font-mono-tabular font-bold text-[13px] text-[var(--accent)]">
                    {Number(r.probabilidad).toFixed(1)}%
                  </span>
                </div>
                <MeterBar label={r.categoria || "Subsistema"} pct={r.probabilidad} rightText="" warn={55} err={75} />
                <p className="text-[12px] text-[var(--text-sec)] whitespace-pre-wrap">{r.solucion}</p>
                <div className="flex flex-wrap gap-2 pt-1">
                  {r.codigo && onOpenVerdict && (
                    <Button size="xs" variant={idx === 0 ? "primary" : "accent"} onClick={() => onOpenVerdict(r.codigo)}>
                      Abrir Dictamen <ArrowRight className="w-3 h-3" />
                    </Button>
                  )}
                  {r.rama !== undefined && (
                    <Button size="xs" variant="surface" onClick={() => onStartTreeBranch(r.rama)}>
                      <GitBranch className="w-3 h-3" /> Abrir rama
                    </Button>
                  )}
                  <Button size="xs" variant="surface" onClick={() => onOpenMap2D(r.categoria || r.causa)}>
                    <Map className="w-3 h-3" /> Ver en Mapa 2D
                  </Button>
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}

// ── 3. BUSCADOR ASISTIDO IA ──────────────────────────────────────────────────

const QUICK_SEARCH_EXAMPLES = [
  ["No enciende", "la pc no prende sin luces ni ventiladores"],
  ["Pitidos RAM", "pitidos cortos repetitivos al encender"],
  ["Pantalla negra", "no hay señal de video monitor negro hdmi"],
  ["CPU caliente", "sobrecalentamiento cpu pasta termica seca"],
  ["SSD NVMe", "el ssd nvme desaparece cuando se calienta"],
  ["Disco 100%", "pc muy lenta disco al 100"],
  ["BSOD / XMP", "pantalla azul con error de memoria xmp"],
  ["Sin Internet", "no tengo internet wifi desconectado"],
];

export function AiSearchView({ boot, onOpenMap2D, onOpenTwin3D, onStartTreeBranch, onNavigate, pushToast }) {
  const [catFallback, setCatFallback] = useState([]);
  const catalogo = boot?.catalogo_dictamenes?.length ? boot.catalogo_dictamenes : catFallback;
  const [query, setQuery] = useState("");
  const [matches, setMatches] = useState([]);
  const [selectedCase, setSelectedCase] = useState(null);

  useEffect(() => {
    if (!boot?.catalogo_dictamenes?.length && catFallback.length === 0) {
      callApi("get_diagnostic_catalog").then((res) => {
        if (res?.ok && Array.isArray(res.catalogo_dictamenes)) setCatFallback(res.catalogo_dictamenes);
      });
    }
  }, [boot?.catalogo_dictamenes]);

  async function runSearch(e, overrideQuery = null) {
    e?.preventDefault();
    const q = (overrideQuery ?? query).trim();
    if (q.length < 3) {
      pushToast("Ingresa al menos 3 caracteres o selecciona un ejemplo rápido.", "warn");
      return;
    }
    const res = await callApi("diag_search_natural", q);
    if (res?.ok) {
      const list = res.resultados || [];
      setMatches(list);
      if (list.length > 0) setSelectedCase(list[0]);
      else pushToast("Sin coincidencias exactas. Prueba palabras como 'pantalla azul', 'disco 100' o 'wifi'.", "info");
    }
  }

  return (
    <div className="space-y-4">
      <Card>
        <SectionHeading
          title="Buscador asistido inteligente — Lenguaje natural y catálogo"
          subtitle="Describe el síntoma o elige un ejemplo rápido para ejecutar el diagnóstico y sus acciones directas."
          badge={<Badge tone="ok">{catalogo.length} casos cubiertos</Badge>}
        />
        <form onSubmit={runSearch} className="flex gap-2">
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Describe el problema (ej: 'pantalla azul jugando con xmp', 'disco al 100 lento', 'no tengo internet')…"
            className="flex-1 h-9 px-3.5 rounded-lg bg-[var(--surface)] border border-[var(--border-strong)] text-[13px] text-[var(--text)] focus:outline-none focus:border-[var(--accent)]"
          />
          <Button type="submit" variant="accent" size="md">
            <Search className="w-4 h-4" /> Buscar causas
          </Button>
          {matches.length > 0 && (
            <Button
              type="button"
              variant="surface"
              size="md"
              onClick={() => {
                setQuery("");
                setMatches([]);
              }}
            >
              Ver catálogo
            </Button>
          )}
        </form>

        {/* 8 Chips de ejemplos rápidos — paridad exacta con ui/diagnostico_views.py */}
        <div className="flex flex-wrap items-center gap-1.5 mt-2.5">
          <span className="text-[11px] text-[var(--text-dim)] mr-1">Ejemplos rápidos:</span>
          {QUICK_SEARCH_EXAMPLES.map(([label, qText]) => (
            <button
              key={label}
              type="button"
              onClick={() => {
                setQuery(qText);
                runSearch(null, qText);
              }}
              className="px-2.5 py-1 rounded-full bg-[var(--surface)] hover:bg-[var(--accent-soft)] border border-[var(--border)] hover:border-[var(--accent)]/40 text-[11px] text-[var(--text-sec)] hover:text-[var(--accent)] cursor-pointer transition-colors"
            >
              {label}
            </button>
          ))}
        </div>
      </Card>

      <div className="grid grid-cols-12 gap-4">
        <Card className="col-span-5">
          <SectionHeading title={matches.length ? `Coincidencias (${matches.length})` : "Catálogo completo"} />
          <div className="space-y-1.5 max-h-[380px] overflow-y-auto pr-1">
            {(matches.length ? matches : catalogo).map((c, idx) => {
              const active = selectedCase?.codigo === c.codigo;
              const conf = c.confianza_pct ?? c.puntaje;
              return (
                <button
                  key={`${c.codigo}-${idx}`}
                  onClick={() => setSelectedCase(c)}
                  className={`w-full text-left p-2.5 rounded-lg border cursor-pointer transition-colors ${
                    active
                      ? "bg-[var(--accent-soft)] border-[var(--accent)]/45"
                      : "bg-[var(--surface)] border-[var(--border)] hover:border-[var(--border-strong)]"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-[12px] text-[var(--text)] truncate">
                      #{c.codigo} · {c.causa || c.subcategoria || c.categoria}
                    </span>
                    <div className="flex items-center gap-1 shrink-0">
                      {c.respaldo_telemetria && <Badge tone="warn">Telemetría</Badge>}
                      {conf != null && <Badge tone="info">{Math.round(conf)}%</Badge>}
                    </div>
                  </div>
                  <div className="text-[11px] text-[var(--text-sec)] truncate mt-0.5">{c.descripcion}</div>
                </button>
              );
            })}
          </div>
        </Card>

        <Card className="col-span-7">
          <SectionHeading
            title="Resultado del diagnóstico y acciones directas"
            badge={selectedCase && <Badge tone="ok">Código #{selectedCase.codigo}</Badge>}
          />
          {!selectedCase ? (
            <div className="p-8 rounded-xl bg-[var(--surface)] border border-[var(--border)] text-center text-[12.5px] text-[var(--text-dim)]">
              Busca un síntoma, pulsa un ejemplo rápido o selecciona cualquier caso del catálogo para ver su guía y acciones directas.
            </div>
          ) : (
            <div className="space-y-3">
              <div className="flex flex-wrap gap-2">
                <Badge tone="err">{selectedCase.categoria}</Badge>
                <Badge tone="info">{selectedCase.subcategoria}</Badge>
                {selectedCase.rama_id != null && <Badge tone="neutral">Rama #{selectedCase.rama_id + 1}</Badge>}
                {selectedCase.respaldo_telemetria && <Badge tone="warn">Respaldado por telemetría</Badge>}
              </div>
              <h3 className="text-[15px] font-bold">{selectedCase.descripcion}</h3>
              <pre className="p-3.5 rounded-lg bg-[var(--surface)] border border-[var(--border)] font-mono-tabular text-[12px] text-[var(--text-sec)] whitespace-pre-wrap max-h-[240px] overflow-y-auto">
                {selectedCase.solucion}
              </pre>
              <div className="flex flex-wrap gap-2">
                <Button variant="warn" size="sm" onClick={() => onOpenMap2D(selectedCase.categoria)}>
                  <Map className="w-3.5 h-3.5" /> Ver Mapa 2D
                </Button>
                {onOpenTwin3D && (
                  <Button
                    variant="accent"
                    size="sm"
                    onClick={async () => {
                      const v = await callApi("diag_get_verdict", selectedCase.codigo);
                      onOpenTwin3D(v?.ticket_id || "");
                    }}
                  >
                    <Box className="w-3.5 h-3.5" /> Gemelo Digital 3D
                  </Button>
                )}
                <Button
                  variant="primary"
                  size="sm"
                  onClick={async () => {
                    const r = await callApi("save_verdict_report", selectedCase, true);
                    pushToast(r?.ok ? `Ticket ${r.ticket_id} guardado y sincronizado.` : r?.error || "Error", r?.ok ? "ok" : "err");
                  }}
                >
                  <Save className="w-3.5 h-3.5" /> Guardar reporte
                </Button>
                {selectedCase.rama_id != null && onStartTreeBranch && (
                  <Button variant="surface" size="sm" onClick={() => onStartTreeBranch(selectedCase.rama_id)}>
                    <GitBranch className="w-3.5 h-3.5" /> Árbol (Rama #{selectedCase.rama_id + 1})
                  </Button>
                )}
                {Array.isArray(selectedCase.acciones) && selectedCase.acciones.includes("stress_test") && onNavigate && (
                  <Button variant="surface" size="sm" onClick={() => onNavigate("stress")}>
                    <Activity className="w-3.5 h-3.5" /> Validar con Stress CPU
                  </Button>
                )}
              </div>
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}

// ── 4. MICRO-STRESS TEST CPU (KERNEL C SIN GIL + GRÁFICA REAL + GUARDAR NUBE) ─

function StressDualChart({ usoSeries, mopsSeries }) {
  const W = 420;
  const H = 138;
  const maxMops = Math.max(10, ...mopsSeries, 1);

  const toPath = (arr, maxVal) => {
    if (arr.length < 2) return "";
    return arr
      .map((v, i) => {
        const x = (i / Math.max(1, arr.length - 1)) * (W - 12) + 6;
        const y = H - 8 - (Math.max(0, Math.min(maxVal, v)) / maxVal) * (H - 18);
        return `${i === 0 ? "M" : "L"} ${x.toFixed(1)} ${y.toFixed(1)}`;
      })
      .join(" ");
  };

  const usoPath = toPath(usoSeries, 100);
  const mopsPath = toPath(mopsSeries, maxMops);

  return (
    <div className="rounded-xl bg-[var(--surface)] border border-[var(--border)] p-3">
      <div className="flex items-center justify-between text-[11px] mb-2">
        <span className="font-semibold text-[var(--text)]">Curva en tiempo real (Mops/s y % Uso CPU)</span>
        <div className="flex items-center gap-3 font-mono-tabular">
          <span className="text-[var(--accent)]">━ Mops/s</span>
          <span className="text-[var(--violet)]">━ Uso CPU %</span>
        </div>
      </div>
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full h-[138px] block">
        {[0.25, 0.5, 0.75].map((f, i) => (
          <line key={i} x1="6" y1={H - 8 - f * (H - 18)} x2={W - 6} y2={H - 8 - f * (H - 18)} stroke="var(--border)" strokeDasharray="3 3" strokeWidth="1" />
        ))}
        {usoPath && <path d={usoPath} fill="none" stroke="var(--violet)" strokeWidth="2.2" strokeLinecap="round" />}
        {mopsPath && <path d={mopsPath} fill="none" stroke="var(--accent)" strokeWidth="2.2" strokeLinecap="round" />}
        {usoSeries.length < 2 && (
          <text x={W / 2} y={H / 2} textAnchor="middle" fill="var(--text-dim)" fontSize="11" className="font-mono-tabular">
            Pulsa "Iniciar Stress Test" para graficar carga y Mops/s…
          </text>
        )}
      </svg>
    </div>
  );
}

export function MicroStressView({ hwState, onOpenVerdict, pushToast }) {
  const hw = hwState?.hw || {};
  const [duracion, setDuracion] = useState(10);
  const [running, setRunning] = useState(false);
  const [saving, setSaving] = useState(false);
  const [savedId, setSavedId] = useState("");
  const [sample, setSample] = useState({
    t: 0,
    freq_ghz: Number(hw.frecuencia_actual_ghz || 0),
    uso_pct: Number(hw.uso_cpu_total || 0),
    mops: 0,
    ram_libre_pct: Math.max(0, 100 - Number(hw.ram_uso_pct || 0)),
    progreso: 0,
    estado: "EN ESPERA",
    caida_pct: 0,
    workers: 0,
  });
  const [usoSeries, setUsoSeries] = useState([]);
  const [mopsSeries, setMopsSeries] = useState([]);
  const [logs, setLogs] = useState([
    "Listo para iniciar Micro-Stress Test universal (~90% con kernel C SHA256+FPU sin GIL).",
    `Procesador detectado: ${hw.nombre_cpu || "CPU"} · Hilos lógicos: ${hw.nucleos || "?"}`,
    "Guardia de seguridad activa: detiene automáticamente si RAM libre < 15%.",
  ]);
  const [verdict, setVerdict] = useState(null);

  useEffect(() => {
    const u1 = subscribeEvent("stress_sample", (m) => {
      const fGhz = (Number(m.freq_mhz || 0) / 1000) || Number(m.freq_ghz || 0);
      const uso = Number(m.uso_pct ?? m.uso_cpu ?? 0);
      const mops = Number(m.mops ?? 0);
      const progPct = Number(m.progreso ?? 0) <= 1 ? Number(m.progreso ?? 0) * 100 : Number(m.progreso ?? 0);
      setSample({
        t: Number(m.t || 0),
        freq_ghz: fGhz,
        uso_pct: uso,
        mops,
        ram_libre_pct: Number(m.ram_libre_pct ?? 0),
        progreso: Math.min(100, Math.max(0, progPct)),
        estado: String(m.estado || "ESTABLE").toUpperCase(),
        caida_pct: Number(m.caida_pct || 0),
        workers: Number(m.workers || 0),
      });
      setUsoSeries((prev) => [...prev.slice(-31), uso]);
      setMopsSeries((prev) => [...prev.slice(-31), mops]);
    });
    const u2 = subscribeEvent("stress_log", (p) => {
      const msg = String(p?.message || "").trimEnd();
      if (msg) setLogs((prev) => [...prev.slice(-100), msg]);
    });
    const u3 = subscribeEvent("stress_done", (r) => {
      setRunning(false);
      setVerdict(r);
      if (r && !r.error && !r.cancelado) {
        setSample((prev) => ({
          ...prev,
          progreso: 100,
          estado: r.throttling ? "THROTTLING" : "ESTABLE",
        }));
      }
      if (r?.error) {
        setLogs((prev) => [...prev, `[ERROR] ${r.error}`]);
        pushToast(`Error en Micro-Stress: ${r.error}`, "err");
      } else if (r?.cancelado) {
        pushToast("Micro-Stress cancelado por el operador.", "info");
      } else {
        setLogs((prev) => [
          ...prev,
          "──────────────────────────────────────────────────────────",
          r?.diagnostico || "Análisis completado.",
          `Freq. máx/mín/prom: ${r?.freq_max_ghz} / ${r?.freq_min_ghz} / ${r?.freq_avg_ghz} GHz · Rendimiento: ${r?.rendimiento_avg_mops} Mops/s (índice ${r?.indice_rendimiento}) · Uso máx: ${r?.uso_max_pct}%`,
        ]);
        pushToast(
          r?.throttling
            ? `Throttling detectado (caída ${r?.caida_rendimiento_pct || r?.caida_pct || 0}%).`
            : `CPU térmicamente estable · ${r?.rendimiento_avg_mops || 0} Mops/s.`,
          r?.throttling ? "warn" : "ok"
        );
      }
    });
    return () => {
      u1();
      u2();
      u3();
    };
  }, [pushToast]);

  async function start() {
    setLogs([`Iniciando workers de estrés de CPU (${duracion} s)…`]);
    setUsoSeries([]);
    setMopsSeries([]);
    setVerdict(null);
    setSavedId("");
    setSample((prev) => ({ ...prev, t: 0, progreso: 0, estado: "CARGANDO" }));
    setRunning(true);
    const res = await callApi("stress_start", duracion);
    if (!res?.ok) {
      setRunning(false);
      const errMsg = res?.error || "No se pudo iniciar Micro-Stress CPU.";
      setLogs((prev) => [...prev, `[ERROR] ${errMsg}`]);
      pushToast(errMsg, "err");
    }
  }

  async function stop() {
    await callApi("stress_stop");
    setRunning(false);
    setLogs((p) => [...p, "Cancelando workers de forma segura…"]);
  }

  async function saveToCloud() {
    if (!verdict || verdict.cancelado || verdict.error) return;
    setSaving(true);
    const res = await callApi("stress_save_ticket", verdict);
    setSaving(false);
    if (res?.ok) {
      setSavedId(res.ticket_id);
      setLogs((p) => [...p, `✔ Ticket guardado en tu historial privado: ${res.ticket_id}`]);
      pushToast(`Resultado guardado en la nube: ${res.ticket_id}`, "ok");
    } else {
      pushToast(res?.error || "No se pudo guardar en la nube.", "err");
    }
  }

  const estadoTone =
    verdict?.throttling || sample.estado.includes("THROTTLING")
      ? "var(--err)"
      : running
      ? "var(--accent)"
      : "var(--ok)";

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-4 gap-3">
        <KpiCard
          label="Frecuencia CPU"
          value={`${Number(sample.freq_ghz).toFixed(2)} GHz`}
          sub={sample.workers ? `Hilos activos: ${sample.workers}` : "Reloj instantáneo"}
          toneColor="var(--accent)"
        />
        <KpiCard
          label="Carga CPU"
          value={`${Number(sample.uso_pct).toFixed(1)}%`}
          sub={`RAM libre: ${Number(sample.ram_libre_pct).toFixed(1)}%`}
          toneColor={sample.uso_pct >= 82 ? "var(--ok)" : "var(--violet)"}
        />
        <KpiCard
          label="Rendimiento Real"
          value={sample.mops > 0 || verdict?.rendimiento_avg_mops ? `${Number(running ? sample.mops : verdict?.rendimiento_avg_mops ?? sample.mops).toFixed(2)} Mops/s` : "— Mops/s"}
          sub="Kernel C SHA256 + FPU"
          toneColor="var(--ok)"
        />
        <KpiCard
          label="Estado / Seguridad"
          value={
            running
              ? `${sample.estado} (${Math.round(sample.progreso)}%)`
              : verdict
              ? verdict.cancelado
                ? "CANCELADO"
                : verdict.throttling
                ? "THROTTLING"
                : "ESTABLE"
              : "EN ESPERA"
          }
          sub={
            verdict && !verdict.cancelado && !verdict.error
              ? `Índice ${verdict.indice_rendimiento || 0} pts`
              : "Guardia RAM > 15% libre"
          }
          toneColor={estadoTone}
        />
      </div>

      <Card>
        <SectionHeading
          title="Micro-Stress Test — Benchmark Universal de CPU (~90%)"
          subtitle={`${hw.nombre_cpu || "Procesador"} · Kernel C sin GIL · Umbral throttling ≥ 15%`}
          right={
            <div className="flex items-center gap-2">
              <div className="inline-flex p-0.5 rounded-lg bg-[var(--surface)] border border-[var(--border-strong)]">
                {[
                  [5, "5 s"],
                  [10, "10 s (Estándar)"],
                  [15, "15 s"],
                ].map(([sec, lbl]) => (
                  <button
                    key={sec}
                    type="button"
                    disabled={running}
                    onClick={() => setDuracion(sec)}
                    className={`px-2.5 py-1 rounded-md text-[11.5px] font-medium cursor-pointer transition-colors ${
                      duracion === sec
                        ? "bg-[var(--accent)] text-[#04121a] font-semibold"
                        : "text-[var(--text-sec)] hover:text-[var(--text)]"
                    }`}
                  >
                    {lbl}
                  </button>
                ))}
              </div>
              {running ? (
                <Button variant="danger" size="sm" onClick={stop}>
                  <Square className="w-3.5 h-3.5" /> Cancelar
                </Button>
              ) : (
                <Button variant="primary" size="sm" onClick={start}>
                  <Cpu className="w-3.5 h-3.5" /> {verdict ? "Reiniciar Test" : "Iniciar Test"}
                </Button>
              )}
            </div>
          }
        />

        <MeterBar
          label="Progreso del Benchmark"
          pct={running ? sample.progreso : verdict && !verdict.cancelado ? 100 : 0}
          rightText={`${Number(running ? sample.t : verdict && !verdict.cancelado ? duracion : 0).toFixed(1)} s / ${duracion}.0 s`}
          warn={101}
          err={101}
        />

        <div className="grid grid-cols-12 gap-4 mt-4">
          <div className="col-span-5 space-y-3">
            <StressDualChart usoSeries={usoSeries} mopsSeries={mopsSeries} />
            <div className="p-3 rounded-xl bg-[var(--surface)] border border-[var(--border)] text-[11.5px] text-[var(--text-sec)] space-y-1">
              <div className="font-semibold text-[var(--text)]">Garantías de seguridad y potencia activas:</div>
              <div>• Kernel C SHA256+FPU sin GIL compatible con cualquier CPU (~90% carga)</div>
              <div>• Guardia real: detiene si RAM libre &lt; 15% y suaviza línea base</div>
              <div>• Cancelación inmediata en memoria sin procesos huérfanos</div>
            </div>
          </div>

          <div className="col-span-7 flex flex-col gap-3">
            {verdict && !verdict.error && (
              <div
                className={`p-3 rounded-xl border text-[12px] whitespace-pre-wrap ${
                  verdict.throttling
                    ? "bg-[var(--warn-soft)] border-[var(--warn)]/40 text-[var(--text)]"
                    : "bg-[var(--ok-soft)] border-[var(--ok)]/35 text-[var(--text)]"
                }`}
              >
                {verdict.diagnostico}
              </div>
            )}
            <pre className="flex-1 p-3.5 rounded-xl bg-[var(--surface)] border border-[var(--border)] font-mono-tabular text-[11.5px] text-[var(--text-sec)] h-[220px] overflow-y-auto whitespace-pre-wrap">
              {logs.join("\n")}
            </pre>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2 mt-4 pt-3 border-t border-[var(--border)]">
          <Button
            variant="primary"
            size="sm"
            disabled={!verdict || verdict.cancelado || Boolean(verdict.error) || saving || Boolean(savedId)}
            onClick={saveToCloud}
          >
            <Save className="w-3.5 h-3.5" />
            {savedId ? `Guardado (${savedId.slice(-4)})` : saving ? "Guardando…" : "Guardar en Nube"}
          </Button>
          {onOpenVerdict && (
            <Button variant="surface" size="sm" onClick={() => onOpenVerdict(302)}>
              <Wrench className="w-3.5 h-3.5" /> Diagnosticar Enfriamiento
            </Button>
          )}
        </div>
      </Card>
    </div>
  );
}
