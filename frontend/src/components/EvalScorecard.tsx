import {
  BarChart3,
  Clock3,
  Database,
  DollarSign,
  Gauge,
  Info,
  Layers3,
  LoaderCircle,
  Play,
  RefreshCw,
  Sparkles,
} from "lucide-react";
import type { EvalComparison, EvalResult, Mode } from "../types";

interface EvalScorecardProps {
  comparison: EvalComparison | null;
  loading: boolean;
  onRun: () => void;
  mode: Mode;
  workflowName?: string;
}

const ENGINE_LABELS: Record<EvalResult["engine"], string> = {
  subq_full_context: "SubQ Full-Context",
  chunked_rag: "Chunked RAG",
};

function pct(value: number): string {
  return `${Math.round(value * 100)}%`;
}

function usd(value: number): string {
  return `$${value.toFixed(5)}`;
}

function SignedMetric({
  value,
  suffix,
  invert = false,
}: {
  value: number;
  suffix: string;
  invert?: boolean;
}) {
  if (Math.abs(value) < 0.0000001) {
    return <span className="font-mono text-[9px] text-ink/35">parity</span>;
  }
  const good = invert ? value < 0 : value > 0;
  return (
    <span
      className={`font-mono text-[9px] font-semibold ${
        good ? "text-signal" : "text-ember"
      }`}
    >
      {value > 0 ? "+" : ""}
      {value}
      {suffix}
    </span>
  );
}

function EngineCard({
  result,
  primary,
}: {
  result: EvalResult;
  primary: boolean;
}) {
  return (
    <div
      className={`rounded-md border p-3 ${
        primary
          ? "border-signal/30 bg-signal/[0.055]"
          : "border-ink/10 bg-white/40"
      }`}
    >
      <div className="flex items-center gap-2">
        {primary ? (
          <Sparkles className="h-3.5 w-3.5 text-signal" aria-hidden="true" />
        ) : (
          <BarChart3 className="h-3.5 w-3.5 text-ink/40" aria-hidden="true" />
        )}
        <span className="font-mono text-[9px] font-semibold uppercase tracking-[0.11em] text-ink/55">
          {ENGINE_LABELS[result.engine]}
        </span>
        {primary && (
          <span className="ml-auto rounded border border-signal/25 bg-signal/10 px-1.5 py-0.5 font-mono text-[8px] font-semibold uppercase tracking-[0.08em] text-signal">
            Full packet
          </span>
        )}
      </div>
      <div className="mt-3 grid grid-cols-2 gap-3">
        <div>
          <div className="font-mono text-[8px] uppercase tracking-[0.1em] text-ink/40">
            Recall
          </div>
          <div className="text-xl font-semibold tracking-[-0.03em] text-ink">
            {pct(result.recall)}
          </div>
        </div>
        <div>
          <div className="font-mono text-[8px] uppercase tracking-[0.1em] text-ink/40">
            Grounding
          </div>
          <div className="text-xl font-semibold tracking-[-0.03em] text-ink">
            {pct(result.grounding)}
          </div>
        </div>
      </div>
      <div className="mt-3 flex flex-wrap gap-1.5">
        <span className="mono-chip">
          {result.cases_passed}/{result.cases_total} fully grounded
        </span>
        <span className="mono-chip">
          <Layers3 className="h-2.5 w-2.5" aria-hidden="true" />
          {pct(result.cache_hit_rate)} cache
        </span>
        <span className="mono-chip">
          <Clock3 className="h-2.5 w-2.5" aria-hidden="true" />
          {result.latency_ms} ms
        </span>
        <span className="mono-chip">
          <DollarSign className="h-2.5 w-2.5" aria-hidden="true" />
          {usd(result.cost_usd)}
        </span>
      </div>
    </div>
  );
}

function Bar({
  label,
  value,
  tone,
}: {
  label: string;
  value: number;
  tone: "full" | "rag";
}) {
  return (
    <div className="flex items-center gap-2">
      <span className="w-12 shrink-0 font-mono text-[8px] uppercase tracking-[0.05em] text-ink/40">
        {label}
      </span>
      <span className="h-2 flex-1 overflow-hidden rounded-full bg-ink/[0.06]">
        <span
          className={`block h-full rounded-full ${
            tone === "full" ? "bg-signal" : "bg-ink/25"
          }`}
          style={{ width: `${Math.max(value * 100, value > 0 ? 2 : 0)}%` }}
        />
      </span>
      <span className="w-9 text-right font-mono text-[9px] tabular-nums text-ink/55">
        {pct(value)}
      </span>
    </div>
  );
}

function ChartRow({
  label,
  full,
  rag,
}: {
  label: string;
  full: number;
  rag: number;
}) {
  return (
    <div>
      <div className="mb-1.5 flex items-center justify-between">
        <span className="font-mono text-[9px] font-semibold uppercase tracking-[0.08em] text-ink/55">
          {label}
        </span>
        <span className="font-mono text-[8px] text-ink/35">
          SubQ {pct(full)} · RAG {pct(rag)}
        </span>
      </div>
      <div className="space-y-1.5">
        <Bar label="SubQ" value={full} tone="full" />
        <Bar label="RAG" value={rag} tone="rag" />
      </div>
    </div>
  );
}

function MetricRow({
  metric,
  full,
  rag,
  delta,
}: {
  metric: string;
  full: string;
  rag: string;
  delta: React.ReactNode;
}) {
  return (
    <tr className="border-b border-ink/[0.07] last:border-b-0">
      <td className="py-2 pr-4 text-[10px] font-medium text-ink/60">{metric}</td>
      <td className="py-2 pr-4 font-mono text-[10px] font-semibold text-ink/80">
        {full}
      </td>
      <td className="py-2 pr-4 font-mono text-[10px] text-ink/55">{rag}</td>
      <td className="py-2 text-right">{delta}</td>
    </tr>
  );
}

function LoadingState() {
  return (
    <div className="flex flex-1 flex-col gap-3 p-4">
      <div className="grid gap-3 sm:grid-cols-2">
        <div className="h-36 animate-pulse rounded-md bg-ink/[0.06]" />
        <div className="h-36 animate-pulse rounded-md bg-ink/[0.05]" />
      </div>
      <div className="h-28 animate-pulse rounded-md bg-ink/[0.04]" />
      <div className="h-40 animate-pulse rounded-md bg-ink/[0.04]" />
    </div>
  );
}

export function EvalScorecard({
  comparison,
  loading,
  onRun,
  mode,
  workflowName,
}: EvalScorecardProps) {
  const full = comparison?.results.find(
    (result) => result.engine === "subq_full_context",
  );
  const rag = comparison?.results.find(
    (result) => result.engine === "chunked_rag",
  );

  return (
    <div className="flex min-h-[520px] flex-1 flex-col">
      <div className="flex flex-wrap items-center gap-3 border-b border-ink/10 px-4 py-3">
        <div>
          <div className="eyebrow flex items-center gap-1.5">
            <Gauge className="h-3 w-3" aria-hidden="true" />
            A/B reconciliation benchmark
          </div>
          <h2 className="mt-0.5 text-[14px] font-semibold tracking-[-0.01em]">
            Golden Dataset Evaluation
          </h2>
          <p className="mt-0.5 text-[10px] text-ink/45">
            {workflowName ?? "Select a packet"} ·{" "}
            {comparison ? `${comparison.golden_cases}-case` : "8-case"} golden set ·{" "}
            {mode === "mock" ? "deterministic mock benchmark" : "live SubQ benchmark"}
          </p>
        </div>
        <button
          type="button"
          onClick={onRun}
          disabled={loading}
          className="focus-ring ml-auto inline-flex h-8 items-center gap-1.5 rounded border border-ink/20 bg-white/60 px-2.5 font-mono text-[9px] font-semibold uppercase tracking-[0.08em] text-ink/65 transition hover:border-ink/40 hover:bg-white disabled:text-ink/30"
        >
          {loading ? (
            <LoaderCircle className="h-3 w-3 animate-spin" aria-hidden="true" />
          ) : comparison ? (
            <RefreshCw className="h-3 w-3" aria-hidden="true" />
          ) : (
            <Play className="h-3 w-3" aria-hidden="true" />
          )}
          {comparison ? "Re-run eval" : "Run eval"}
        </button>
      </div>

      {loading ? (
        <LoadingState />
      ) : !comparison || !full || !rag ? (
        <div className="flex flex-1 flex-col items-center justify-center px-6 py-16 text-center">
          <div className="grid h-12 w-12 place-items-center rounded-full border border-ink/10 bg-white/50 text-ink/30">
            <Gauge className="h-5 w-5" aria-hidden="true" />
          </div>
          <h3 className="mt-3 text-[13px] font-semibold">No evaluation attached</h3>
          <p className="mt-1 max-w-sm text-[11px] leading-relaxed text-ink/45">
            Run the golden dataset to compare SubQ full-context reconciliation
            against the local chunked-RAG baseline on recall, grounding,
            latency and cost.
          </p>
          <button
            type="button"
            onClick={onRun}
            className="focus-ring mt-4 inline-flex h-8 items-center gap-1.5 rounded bg-ink px-3 font-mono text-[9px] font-semibold uppercase tracking-[0.08em] text-paper transition hover:bg-ink/85"
          >
            <Play className="h-3 w-3" aria-hidden="true" />
            Run evaluation
          </button>
          {mode === "live" && (
            <p className="mt-3 max-w-xs font-mono text-[8px] uppercase leading-relaxed tracking-[0.06em] text-ink/30">
              Live mode issues one SubQ call for the full packet and one per RAG
              query.
            </p>
          )}
        </div>
      ) : (
        <div className="flex-1 space-y-4 overflow-y-auto p-4">
          <div className="grid gap-3 sm:grid-cols-2">
            <EngineCard result={full} primary />
            <EngineCard result={rag} primary={false} />
          </div>

          <section className="rounded-md border border-ink/10 bg-white/40">
            <div className="border-b border-ink/10 px-3 py-2">
              <h3 className="eyebrow flex items-center gap-1.5">
                <BarChart3 className="h-3 w-3" aria-hidden="true" />
                Metric comparison
              </h3>
            </div>
            <div className="overflow-x-auto px-3">
              <table className="w-full min-w-[520px] border-collapse">
                <thead>
                  <tr className="border-b border-ink/10">
                    <th className="py-2 pr-4 text-left font-mono text-[8px] font-semibold uppercase tracking-[0.08em] text-ink/35">
                      Metric
                    </th>
                    <th className="py-2 pr-4 text-left font-mono text-[8px] font-semibold uppercase tracking-[0.08em] text-ink/35">
                      SubQ
                    </th>
                    <th className="py-2 pr-4 text-left font-mono text-[8px] font-semibold uppercase tracking-[0.08em] text-ink/35">
                      RAG
                    </th>
                    <th className="py-2 text-right font-mono text-[8px] font-semibold uppercase tracking-[0.08em] text-ink/35">
                      Advantage
                    </th>
                  </tr>
                </thead>
                <tbody>
                  <MetricRow
                    metric="Golden recall"
                    full={pct(full.recall)}
                    rag={pct(rag.recall)}
                    delta={
                      <SignedMetric
                        value={Math.round((full.recall - rag.recall) * 100)}
                        suffix=" pts"
                      />
                    }
                  />
                  <MetricRow
                    metric="Exact-quote grounding"
                    full={pct(full.grounding)}
                    rag={pct(rag.grounding)}
                    delta={
                      <SignedMetric
                        value={Math.round((full.grounding - rag.grounding) * 100)}
                        suffix=" pts"
                      />
                    }
                  />
                  <MetricRow
                    metric="Fully grounded cases"
                    full={`${full.cases_passed}/${full.cases_total}`}
                    rag={`${rag.cases_passed}/${rag.cases_total}`}
                    delta={
                      <SignedMetric
                        value={full.cases_passed - rag.cases_passed}
                        suffix=""
                      />
                    }
                  />
                  <MetricRow
                    metric="Latency"
                    full={`${full.latency_ms} ms`}
                    rag={`${rag.latency_ms} ms`}
                    delta={
                      <SignedMetric
                        value={full.latency_ms - rag.latency_ms}
                        suffix=" ms"
                        invert
                      />
                    }
                  />
                  <MetricRow
                    metric="Cost per run"
                    full={usd(full.cost_usd)}
                    rag={usd(rag.cost_usd)}
                    delta={
                      <SignedMetric
                        value={Number(
                          (
                            ((full.cost_usd - rag.cost_usd) /
                              Math.max(rag.cost_usd, 0.00000001)) *
                            100
                          ).toFixed(1),
                        )}
                        suffix="%"
                        invert
                      />
                    }
                  />
                  <MetricRow
                    metric="Cache hit rate"
                    full={pct(full.cache_hit_rate)}
                    rag={pct(rag.cache_hit_rate)}
                    delta={
                      <SignedMetric
                        value={Math.round(
                          (full.cache_hit_rate - rag.cache_hit_rate) * 100,
                        )}
                        suffix=" pts"
                      />
                    }
                  />
                </tbody>
              </table>
            </div>
          </section>

          <section className="rounded-md border border-ink/10 bg-white/40 p-3">
            <div className="mb-3 flex items-center justify-between">
              <h3 className="eyebrow flex items-center gap-1.5">
                <BarChart3 className="h-3 w-3" aria-hidden="true" />
                Evidence quality
              </h3>
              <div className="flex items-center gap-2 font-mono text-[8px] uppercase tracking-[0.06em] text-ink/35">
                <span className="flex items-center gap-1">
                  <span className="h-1.5 w-3 rounded-full bg-signal" /> SubQ
                </span>
                <span className="flex items-center gap-1">
                  <span className="h-1.5 w-3 rounded-full bg-ink/25" /> RAG
                </span>
              </div>
            </div>
            <div className="space-y-4">
              <ChartRow label="Recall" full={full.recall} rag={rag.recall} />
              <ChartRow
                label="Grounding"
                full={full.grounding}
                rag={rag.grounding}
              />
              <ChartRow
                label="Fully grounded"
                full={full.cases_passed / full.cases_total}
                rag={rag.cases_passed / rag.cases_total}
              />
            </div>
          </section>

          <section className="rounded-md border border-signal/25 bg-signal/[0.055] p-3">
            <div className="flex flex-wrap items-start gap-3">
              <div className="grid h-9 w-9 shrink-0 place-items-center rounded border border-signal/25 bg-signal/10 text-signal">
                <Database className="h-4 w-4" aria-hidden="true" />
              </div>
              <div className="min-w-0 flex-1">
                <h3 className="eyebrow text-signal">Context caching economics</h3>
                <p className="mt-1 text-[10px] leading-relaxed text-ink/55">
                  The full-context engine reuses the stable packet prefix instead
                  of re-reading it on every analyst question. Cached input is
                  billed at the discounted rate.
                </p>
              </div>
              <div className="text-right">
                <div className="text-2xl font-semibold tracking-[-0.04em] text-signal">
                  {pct(comparison.context_economics.cache_hit_rate)}
                </div>
                <div className="font-mono text-[8px] uppercase tracking-[0.08em] text-ink/35">
                  cache hit
                </div>
              </div>
            </div>
            <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-4">
              {[
                {
                  label: "Corpus",
                  value: `${comparison.context_economics.corpus_tokens} tok`,
                },
                {
                  label: "Cached prefix",
                  value: `${comparison.context_economics.cached_tokens} tok`,
                },
                {
                  label: "Saved / run",
                  value: usd(comparison.context_economics.cache_savings_usd),
                },
                {
                  label: `${comparison.context_economics.projected_monthly_runs}-run projection`,
                  value: usd(
                    comparison.context_economics.projected_monthly_savings_usd,
                  ),
                },
              ].map((item) => (
                <div
                  key={item.label}
                  className="rounded border border-signal/15 bg-paper/60 px-2 py-1.5"
                >
                  <div className="font-mono text-[7px] uppercase tracking-[0.08em] text-ink/35">
                    {item.label}
                  </div>
                  <div className="mt-0.5 font-mono text-[10px] font-semibold text-ink/70">
                    {item.value}
                  </div>
                </div>
              ))}
            </div>
            <div className="mt-2 font-mono text-[8px] uppercase tracking-[0.05em] text-ink/30">
              Modeled at ${comparison.context_economics.input_price_per_million.toFixed(2)}/M
              input · ${comparison.context_economics.cached_input_price_per_million.toFixed(2)}/M
              cached · ${comparison.context_economics.output_price_per_million.toFixed(2)}/M
              output
            </div>
          </section>

          <div className="flex items-start gap-2 rounded border border-ink/10 bg-white/30 px-3 py-2">
            <Info className="mt-0.5 h-3 w-3 shrink-0 text-ink/35" aria-hidden="true" />
            <p className="text-[9px] leading-relaxed text-ink/45">
              {comparison.summary}{" "}
              {mode === "mock"
                ? "MOCK_MODE uses deterministic fixtures and simulated latency/cache accounting."
                : "Live latency is measured; cost is estimated from API usage and configured rates."}
            </p>
          </div>
        </div>
      )}
    </div>
  );
}
