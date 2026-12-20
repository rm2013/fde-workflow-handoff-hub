import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { AlertTriangle, Gauge, ShieldCheck, X } from "lucide-react";
import {
  auditWorkflow,
  exportHandoff,
  fetchBootstrap,
  fetchHandoff,
  runEvaluation,
} from "./api";
import { EvalScorecard } from "./components/EvalScorecard";
import { HandoffChecklist } from "./components/HandoffChecklist";
import { TopBar } from "./components/TopBar";
import { WorkflowQueue } from "./components/WorkflowQueue";
import type {
  AuditResponse,
  BootstrapResponse,
  EvalComparison,
  HandoffBlueprint,
  Role,
} from "./types";

type RightTab = "eval" | "handoff";

const ANCHOR_FALLBACK = "Lease & Facility Onboarding Operations";

export default function App() {
  const [role, setRole] = useState<Role>("domain_ops");
  const [bootstrap, setBootstrap] = useState<BootstrapResponse | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [audit, setAudit] = useState<AuditResponse | null>(null);
  const [evalCache, setEvalCache] = useState<Record<string, EvalComparison>>({});
  const [handoff, setHandoff] = useState<HandoffBlueprint | null>(null);
  const [activeTab, setActiveTab] = useState<RightTab>("eval");
  const [bootLoading, setBootLoading] = useState(true);
  const [auditLoading, setAuditLoading] = useState(true);
  const [evalLoading, setEvalLoading] = useState(false);
  const [handoffLoading, setHandoffLoading] = useState(false);
  const [exporting, setExporting] = useState<"md" | "json" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [auditNonce, setAuditNonce] = useState(0);
  const autoEvalRequested = useRef<Set<string>>(new Set());

  useEffect(() => {
    let cancelled = false;
    setBootLoading(true);
    fetchBootstrap(role)
      .then((data) => {
        if (cancelled) return;
        setBootstrap(data);
        setSelectedId((current) =>
          data.workflows.some((workflow) => workflow.id === current)
            ? current
            : (data.workflows[0]?.id ?? null),
        );
      })
      .catch((cause: unknown) => {
        if (!cancelled) {
          setError(cause instanceof Error ? cause.message : "Unable to load the delivery queue.");
        }
      })
      .finally(() => {
        if (!cancelled) setBootLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [role]);

  useEffect(() => {
    if (!selectedId) return;
    let cancelled = false;
    setAuditLoading(true);
    setAudit(null);
    auditWorkflow(selectedId, role)
      .then((data) => {
        if (!cancelled) setAudit(data);
      })
      .catch((cause: unknown) => {
        if (!cancelled) {
          setError(cause instanceof Error ? cause.message : "Audit failed.");
        }
      })
      .finally(() => {
        if (!cancelled) setAuditLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedId, role, auditNonce]);

  const executeEval = useCallback(async (workflowId: string) => {
    setEvalLoading(true);
    setError(null);
    try {
      const comparison = await runEvaluation(workflowId);
      setEvalCache((current) => ({ ...current, [workflowId]: comparison }));
      setHandoff((current) =>
        current?.workflow_id === workflowId ? null : current,
      );
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Evaluation failed.");
    } finally {
      setEvalLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!selectedId || bootstrap?.mode !== "mock") return;
    if (
      evalCache[selectedId] ||
      evalLoading ||
      autoEvalRequested.current.has(selectedId)
    ) {
      return;
    }
    autoEvalRequested.current.add(selectedId);
    void executeEval(selectedId);
  }, [selectedId, bootstrap?.mode, evalCache, evalLoading, executeEval]);

  useEffect(() => {
    if (activeTab !== "handoff" || !selectedId) return;
    let cancelled = false;
    setHandoffLoading(true);
    fetchHandoff(selectedId, role)
      .then((data) => {
        if (!cancelled) setHandoff(data);
      })
      .catch((cause: unknown) => {
        if (!cancelled) {
          setError(cause instanceof Error ? cause.message : "Handoff checklist failed.");
        }
      })
      .finally(() => {
        if (!cancelled) setHandoffLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [activeTab, selectedId, role]);

  const selectedSummary = useMemo(
    () => bootstrap?.workflows.find((workflow) => workflow.id === selectedId),
    [bootstrap, selectedId],
  );
  const comparison = selectedId ? (evalCache[selectedId] ?? null) : null;
  const mode = bootstrap?.mode ?? "mock";
  const rolePolicy = audit?.role_policy ?? bootstrap?.role_policy;
  const busy: "audit" | "eval" | "export" | null = exporting
    ? "export"
    : evalLoading
      ? "eval"
      : auditLoading
        ? "audit"
        : null;

  const handleRoleChange = (nextRole: Role) => {
    setRole(nextRole);
    setHandoff(null);
    setError(null);
  };

  const handleSelectWorkflow = (workflowId: string) => {
    setSelectedId(workflowId);
    setHandoff(null);
    setError(null);
  };

  const handleRunAudit = () => {
    if (!selectedId) return;
    setError(null);
    setAuditNonce((current) => current + 1);
  };

  const handleRunEval = () => {
    if (!selectedId) return;
    setActiveTab("eval");
    void executeEval(selectedId);
  };

  const handleExport = async (format: "md" | "json" = "md") => {
    if (!selectedId) return;
    setExporting(format);
    setError(null);
    try {
      await exportHandoff(selectedId, role, format);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Handoff export failed.");
    } finally {
      setExporting(null);
    }
  };

  return (
    <div className="min-h-screen bg-canvas bg-paper-grid bg-[length:24px_24px]">
      <TopBar
        role={role}
        onRoleChange={handleRoleChange}
        mode={mode}
        subqConfigured={bootstrap?.subq_configured ?? false}
        workflowName={selectedSummary?.name}
        onRunAudit={handleRunAudit}
        onRunEval={handleRunEval}
        onExport={() => void handleExport("md")}
        busy={busy}
      />

      <main className="mx-auto max-w-[1680px] px-3 pb-4 pt-3 sm:px-4 lg:px-6">
        <div className="mb-2.5 flex flex-wrap items-center gap-x-2 gap-y-1 px-0.5">
          <span className="eyebrow">Anchor domain</span>
          <span className="text-[11px] font-semibold text-ink/75">
            {bootstrap?.anchor_domain ?? ANCHOR_FALLBACK}
          </span>
          <span className="mono-chip">
            {bootstrap?.workflows.length ?? "–"} packets
          </span>
          <span className="mono-chip">
            {bootstrap
              ? bootstrap.workflows.reduce((total, workflow) => total + workflow.docs_total, 0)
              : "–"}{" "}
            docs
          </span>
          {selectedSummary && (
            <span className="mono-chip">
              {selectedSummary.priority} · SLA {selectedSummary.sla_due}
            </span>
          )}
          <span className="ml-auto flex items-center gap-1.5 font-mono text-[8px] uppercase tracking-[0.08em] text-ink/35">
            <span className="h-1.5 w-1.5 rounded-full bg-signal" />
            {rolePolicy?.ad_group ?? "AD scope loading"}
          </span>
        </div>

        {error && (
          <div
            role="alert"
            className="mb-2.5 flex items-start gap-2 rounded-md border border-alert/25 bg-alert/[0.06] px-3 py-2 text-alert"
          >
            <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            <p className="min-w-0 flex-1 text-[10px] leading-relaxed">{error}</p>
            <button
              type="button"
              onClick={() => setError(null)}
              className="focus-ring rounded p-0.5 text-alert/60 transition hover:text-alert"
              aria-label="Dismiss error"
            >
              <X className="h-3 w-3" aria-hidden="true" />
            </button>
          </div>
        )}

        <div className="grid items-start gap-3 xl:grid-cols-[minmax(370px,0.94fr)_minmax(0,1.06fr)]">
          <WorkflowQueue
            summaries={bootstrap?.workflows ?? []}
            selectedId={selectedId}
            onSelect={handleSelectWorkflow}
            audit={audit}
            loading={bootLoading || auditLoading}
          />

          <section className="panel flex min-h-[520px] flex-col overflow-hidden xl:max-h-[calc(100vh-6.75rem)]">
            <div className="flex items-center gap-1 border-b border-ink/10 bg-white/35 px-2 py-1.5">
              {(
                [
                  { id: "eval", label: "Evaluation", icon: Gauge },
                  { id: "handoff", label: "Handoff", icon: ShieldCheck },
                ] as const
              ).map((tab) => {
                const Icon = tab.icon;
                const active = activeTab === tab.id;
                return (
                  <button
                    key={tab.id}
                    type="button"
                    onClick={() => setActiveTab(tab.id)}
                    aria-pressed={active}
                    className={`focus-ring inline-flex h-7 items-center gap-1.5 rounded px-2.5 font-mono text-[9px] font-semibold uppercase tracking-[0.08em] transition ${
                      active
                        ? "bg-ink text-paper"
                        : "text-ink/45 hover:bg-ink/[0.05] hover:text-ink/70"
                    }`}
                  >
                    <Icon className="h-3 w-3" aria-hidden="true" />
                    {tab.label}
                  </button>
                );
              })}
              <span className="ml-auto hidden font-mono text-[8px] uppercase tracking-[0.07em] text-ink/30 sm:inline">
                {selectedSummary?.id ?? "No packet"} · {rolePolicy?.label ?? "Role"}
              </span>
            </div>

            {activeTab === "eval" ? (
              <EvalScorecard
                comparison={comparison}
                loading={evalLoading}
                onRun={handleRunEval}
                mode={mode}
                workflowName={selectedSummary?.name}
              />
            ) : (
              <HandoffChecklist
                handoff={handoff}
                loading={handoffLoading}
                onExport={(format) => void handleExport(format)}
                exporting={exporting}
                error={error}
              />
            )}
          </section>
        </div>

        <footer className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-1 px-0.5 font-mono text-[8px] uppercase tracking-[0.07em] text-ink/30">
          <span>Anchor-domain FDE console</span>
          <span>·</span>
          <span>{mode === "mock" ? "Mock engines online" : "Live SubQ path"}</span>
          <span>·</span>
          <span>Confidence gate 0.80</span>
          <span className="ml-auto">Role scope: {rolePolicy?.ad_group ?? "–"}</span>
        </footer>
      </main>
    </div>
  );
}
