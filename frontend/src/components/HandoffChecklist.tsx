import {
  Activity,
  ArrowRight,
  BadgeCheck,
  BarChart3,
  BriefcaseBusiness,
  CheckCircle2,
  CircleDashed,
  Download,
  FileJson2,
  FileText,
  LoaderCircle,
  ServerCog,
  ShieldCheck,
  UserRound,
  XCircle,
} from "lucide-react";
import type {
  HandoffBlueprint,
  HandoffCategory,
  HandoffGate,
  GateStatus,
} from "../types";

interface HandoffChecklistProps {
  handoff: HandoffBlueprint | null;
  loading: boolean;
  onExport: (format: "md" | "json") => void;
  exporting: "md" | "json" | null;
  error: string | null;
}

const CATEGORY_ORDER: HandoffCategory[] = [
  "Eval",
  "Observability",
  "Security",
  "Owner Sign-off",
];

const GATE_META: Record<
  GateStatus,
  { label: string; icon: typeof CheckCircle2; text: string; badge: string; surface: string }
> = {
  passed: {
    label: "Passed",
    icon: CheckCircle2,
    text: "text-signal",
    badge: "border-signal/25 bg-signal/10 text-signal",
    surface: "border-ink/10 bg-white/40",
  },
  in_progress: {
    label: "In progress",
    icon: CircleDashed,
    text: "text-amber",
    badge: "border-amber/40 bg-amber/15 text-ink/60",
    surface: "border-amber/25 bg-amber/[0.055]",
  },
  blocked: {
    label: "Blocked",
    icon: XCircle,
    text: "text-alert",
    badge: "border-alert/25 bg-alert/10 text-alert",
    surface: "border-alert/25 bg-alert/[0.055]",
  },
};

const HANDOFF_STATUS = {
  ready: {
    label: "Ready for handoff",
    color: "#2f6f5e",
    badge: "border-signal/25 bg-signal/10 text-signal",
  },
  conditional: {
    label: "Conditional handoff",
    color: "#b47a25",
    badge: "border-amber/40 bg-amber/15 text-ink/60",
  },
  blocked: {
    label: "Blocked",
    color: "#a9422e",
    badge: "border-alert/25 bg-alert/10 text-alert",
  },
} as const;

const ROLE_LABELS: Record<HandoffBlueprint["role"], string> = {
  domain_ops: "Domain Ops",
  central_it: "Central IT / Platform",
  executive: "Executive Sponsor",
};

function CategoryIcon({ category }: { category: HandoffCategory }) {
  const Icon =
    category === "Eval"
      ? BarChart3
      : category === "Observability"
        ? Activity
        : category === "Security"
          ? ShieldCheck
          : BadgeCheck;
  return <Icon className="h-3 w-3" aria-hidden="true" />;
}

function GateCard({ gate }: { gate: HandoffGate }) {
  const meta = GATE_META[gate.status];
  const Icon = meta.icon;
  return (
    <article className={`rounded-md border p-3 ${meta.surface}`}>
      <div className="flex items-start gap-2">
        <Icon className={`mt-0.5 h-3.5 w-3.5 shrink-0 ${meta.text}`} aria-hidden="true" />
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-1.5">
            <h4 className="text-[11px] font-semibold text-ink/85">{gate.name}</h4>
            <span className={`rounded border px-1 py-0.5 font-mono text-[8px] font-semibold uppercase tracking-[0.07em] ${meta.badge}`}>
              {meta.label}
            </span>
            <span className="mono-chip ml-auto">
              <UserRound className="h-2.5 w-2.5" aria-hidden="true" />
              {gate.owner}
            </span>
          </div>
          <p className="mt-1 text-[10px] leading-relaxed text-ink/55">
            {gate.evidence}
          </p>
          <p className="mt-1 font-mono text-[8px] uppercase leading-relaxed tracking-[0.04em] text-ink/30">
            Acceptance · {gate.acceptance_criteria}
          </p>
        </div>
      </div>
    </article>
  );
}

function HandoffSkeleton() {
  return (
    <div className="flex flex-1 flex-col gap-3 p-4">
      <div className="h-24 animate-pulse rounded-md bg-ink/[0.06]" />
      <div className="grid gap-3 sm:grid-cols-3">
        <div className="h-28 animate-pulse rounded-md bg-ink/[0.05]" />
        <div className="h-28 animate-pulse rounded-md bg-ink/[0.05]" />
        <div className="h-28 animate-pulse rounded-md bg-ink/[0.05]" />
      </div>
      <div className="h-32 animate-pulse rounded-md bg-ink/[0.04]" />
      <div className="h-32 animate-pulse rounded-md bg-ink/[0.04]" />
    </div>
  );
}

export function HandoffChecklist({
  handoff,
  loading,
  onExport,
  exporting,
  error,
}: HandoffChecklistProps) {
  if (loading) {
    return (
      <div className="flex min-h-[520px] flex-1 flex-col">
        <div className="h-[69px] border-b border-ink/10" />
        <HandoffSkeleton />
      </div>
    );
  }

  if (!handoff) {
    return (
      <div className="flex min-h-[520px] flex-1 flex-col items-center justify-center px-6 py-16 text-center">
        <div className="grid h-12 w-12 place-items-center rounded-full border border-ink/10 bg-white/50 text-ink/30">
          <ShieldCheck className="h-5 w-5" aria-hidden="true" />
        </div>
        <h3 className="mt-3 text-[13px] font-semibold">No handoff blueprint</h3>
        <p className="mt-1 max-w-sm text-[11px] leading-relaxed text-ink/45">
          {error ??
            "The readiness checklist is generated from the role-scoped audit and the latest evaluation evidence."}
        </p>
      </div>
    );
  }

  const status = HANDOFF_STATUS[handoff.status];
  const grouped = CATEGORY_ORDER.map((category) => ({
    category,
    gates: handoff.gates.filter((gate) => gate.category === category),
  }));
  const passed = handoff.gates.filter((gate) => gate.status === "passed").length;

  const owners = [
    {
      label: "Business Owner",
      name: handoff.ownership.business_owner,
      icon: BriefcaseBusiness,
      criteria: handoff.ownership.handoff_criteria.business_owner,
      accent: "text-ember",
    },
    {
      label: "Central IT / Platform",
      name: handoff.ownership.platform_owner,
      icon: ServerCog,
      criteria: handoff.ownership.handoff_criteria.central_it,
      accent: "text-steel",
    },
    {
      label: "FDE",
      name: handoff.ownership.fde_owner,
      icon: BadgeCheck,
      criteria: handoff.ownership.handoff_criteria.fde,
      accent: "text-signal",
    },
  ];

  return (
    <div className="flex min-h-[520px] flex-1 flex-col">
      <div className="flex flex-wrap items-center gap-3 border-b border-ink/10 px-4 py-3">
        <div>
          <div className="eyebrow flex items-center gap-1.5">
            <ShieldCheck className="h-3 w-3" aria-hidden="true" />
            Production readiness
          </div>
          <h2 className="mt-0.5 text-[14px] font-semibold tracking-[-0.01em]">
            Handoff Blueprint
          </h2>
          <p className="mt-0.5 text-[10px] text-ink/45">
            {handoff.workflow_name} · role-scoped to {ROLE_LABELS[handoff.role]}
          </p>
        </div>
        <div className="ml-auto flex items-center gap-1.5">
          <button
            type="button"
            onClick={() => onExport("md")}
            disabled={exporting !== null}
            className="focus-ring inline-flex h-8 items-center gap-1.5 rounded border border-ink/20 bg-white/60 px-2.5 font-mono text-[9px] font-semibold uppercase tracking-[0.08em] text-ink/65 transition hover:border-ink/40 hover:bg-white disabled:text-ink/30"
          >
            {exporting === "md" ? (
              <LoaderCircle className="h-3 w-3 animate-spin" aria-hidden="true" />
            ) : (
              <Download className="h-3 w-3" aria-hidden="true" />
            )}
            .md
          </button>
          <button
            type="button"
            onClick={() => onExport("json")}
            disabled={exporting !== null}
            className="focus-ring inline-flex h-8 items-center gap-1.5 rounded border border-ink/20 bg-white/60 px-2.5 font-mono text-[9px] font-semibold uppercase tracking-[0.08em] text-ink/65 transition hover:border-ink/40 hover:bg-white disabled:text-ink/30"
          >
            {exporting === "json" ? (
              <LoaderCircle className="h-3 w-3 animate-spin" aria-hidden="true" />
            ) : (
              <FileJson2 className="h-3 w-3" aria-hidden="true" />
            )}
            .json
          </button>
        </div>
      </div>

      <div className="flex-1 space-y-4 overflow-y-auto p-4">
        <section className="rounded-md border border-ink/10 bg-white/40 p-3.5">
          <div className="flex flex-wrap items-center gap-4">
            <div
              className="relative grid h-[78px] w-[78px] shrink-0 place-items-center rounded-full"
              style={{
                background: `conic-gradient(${status.color} ${handoff.readiness_score * 360}deg, rgba(21,25,28,.09) 0deg)`,
              }}
            >
              <div className="grid h-[62px] w-[62px] place-items-center rounded-full bg-paper text-center">
                <div>
                  <div className="text-lg font-semibold leading-none tracking-[-0.04em]">
                    {Math.round(handoff.readiness_score * 100)}%
                  </div>
                  <div className="mt-0.5 font-mono text-[7px] uppercase tracking-[0.08em] text-ink/35">
                    gates
                  </div>
                </div>
              </div>
            </div>
            <div className="min-w-0 flex-1">
              <span
                className={`inline-flex rounded border px-1.5 py-0.5 font-mono text-[8px] font-semibold uppercase tracking-[0.08em] ${status.badge}`}
              >
                {status.label}
              </span>
              <h3 className="mt-1.5 text-[15px] font-semibold tracking-[-0.01em]">
                {passed}/{handoff.gates.length} readiness gates passed
              </h3>
              <p className="mt-1 text-[10px] leading-relaxed text-ink/50">
                {handoff.ownership.support_model}
              </p>
              {handoff.eval_evidence && (
                <p className="mt-1.5 font-mono text-[8px] uppercase tracking-[0.04em] text-ink/35">
                  Eval evidence · {handoff.eval_evidence}
                </p>
              )}
            </div>
          </div>
        </section>

        <section>
          <div className="mb-2 flex items-center justify-between">
            <h3 className="eyebrow flex items-center gap-1.5">
              <UserRound className="h-3 w-3" aria-hidden="true" />
              Ownership & handoff criteria
            </h3>
            <span className="font-mono text-[8px] uppercase tracking-[0.06em] text-ink/30">
              no permanent custom-support debt
            </span>
          </div>
          <div className="grid gap-2 md:grid-cols-3">
            {owners.map((owner) => {
              const Icon = owner.icon;
              return (
                <div
                  key={owner.label}
                  className="rounded-md border border-ink/10 bg-white/40 p-3"
                >
                  <div className="flex items-center gap-1.5">
                    <Icon className={`h-3.5 w-3.5 ${owner.accent}`} aria-hidden="true" />
                    <span className="font-mono text-[8px] font-semibold uppercase tracking-[0.09em] text-ink/45">
                      {owner.label}
                    </span>
                  </div>
                  <p className="mt-1 truncate text-[10px] font-semibold text-ink/80">
                    {owner.name}
                  </p>
                  <ul className="mt-2 space-y-1.5">
                    {owner.criteria.map((criterion) => (
                      <li
                        key={criterion}
                        className="flex gap-1.5 text-[9px] leading-relaxed text-ink/45"
                      >
                        <span className="mt-1 h-1 w-1 shrink-0 rounded-full bg-ink/25" />
                        {criterion}
                      </li>
                    ))}
                  </ul>
                </div>
              );
            })}
          </div>
          <div className="mt-2 flex flex-wrap items-center gap-1.5 rounded border border-ink/10 bg-white/30 px-2.5 py-2">
            <span className="font-mono text-[8px] font-semibold uppercase tracking-[0.08em] text-ink/35">
              Escalation
            </span>
            {handoff.ownership.escalation_path.map((item, index) => (
              <span key={item} className="flex items-center gap-1.5">
                {index > 0 && <ArrowRight className="h-2.5 w-2.5 text-ink/20" aria-hidden="true" />}
                <span className="text-[9px] text-ink/50">{item}</span>
              </span>
            ))}
          </div>
        </section>

        <section>
          <div className="mb-2 flex items-center justify-between">
            <h3 className="eyebrow flex items-center gap-1.5">
              <ShieldCheck className="h-3 w-3" aria-hidden="true" />
              Production-readiness gates
            </h3>
            <span className="font-mono text-[8px] uppercase tracking-[0.06em] text-ink/30">
              required · evidence attached
            </span>
          </div>
          <div className="space-y-3">
            {grouped.map((group) => (
              <div key={group.category}>
                <div className="mb-1.5 flex items-center gap-1.5">
                  <span className="text-ink/35">
                    <CategoryIcon category={group.category} />
                  </span>
                  <span className="font-mono text-[8px] font-semibold uppercase tracking-[0.1em] text-ink/45">
                    {group.category}
                  </span>
                  <span className="font-mono text-[8px] text-ink/25">
                    {group.gates.filter((gate) => gate.status === "passed").length}/
                    {group.gates.length}
                  </span>
                  <span className="h-px flex-1 bg-ink/10" />
                </div>
                <div className="space-y-1.5">
                  {group.gates.map((gate) => (
                    <GateCard key={gate.id} gate={gate} />
                  ))}
                </div>
              </div>
            ))}
          </div>
        </section>

        <section className="rounded-md border border-amber/30 bg-amber/[0.07] p-3">
          <h3 className="eyebrow flex items-center gap-1.5 text-ink/55">
            <CircleDashed className="h-3 w-3 text-amber" aria-hidden="true" />
            Next actions
          </h3>
          <ol className="mt-2 space-y-1.5">
            {handoff.next_actions.map((action, index) => (
              <li key={action} className="flex gap-2 text-[10px] leading-relaxed text-ink/60">
                <span className="font-mono text-[8px] text-ink/30">
                  {String(index + 1).padStart(2, "0")}
                </span>
                {action}
              </li>
            ))}
          </ol>
        </section>

        <div className="grid gap-2 md:grid-cols-2">
          <details className="rounded-md border border-ink/10 bg-white/35 px-3 py-2">
            <summary className="focus-ring flex cursor-pointer items-center gap-1.5 font-mono text-[8px] font-semibold uppercase tracking-[0.08em] text-ink/45">
              <FileText className="h-3 w-3" aria-hidden="true" />
              Operational runbook
              <span className="ml-auto text-ink/25">{handoff.runbook.length} steps</span>
            </summary>
            <ol className="mt-2 space-y-1.5 border-t border-ink/10 pt-2">
              {handoff.runbook.map((step, index) => (
                <li key={step} className="flex gap-2 text-[9px] leading-relaxed text-ink/50">
                  <span className="font-mono text-[8px] text-ink/25">{index + 1}.</span>
                  {step}
                </li>
              ))}
            </ol>
          </details>
          <details className="rounded-md border border-ink/10 bg-white/35 px-3 py-2">
            <summary className="focus-ring flex cursor-pointer items-center gap-1.5 font-mono text-[8px] font-semibold uppercase tracking-[0.08em] text-ink/45">
              <ShieldCheck className="h-3 w-3" aria-hidden="true" />
              Open risks
              <span className="ml-auto text-ink/25">{handoff.open_risks.length}</span>
            </summary>
            <ul className="mt-2 space-y-1.5 border-t border-ink/10 pt-2">
              {handoff.open_risks.map((risk) => (
                <li key={risk} className="text-[9px] leading-relaxed text-ink/50">
                  {risk}
                </li>
              ))}
            </ul>
          </details>
        </div>
      </div>
    </div>
  );
}
