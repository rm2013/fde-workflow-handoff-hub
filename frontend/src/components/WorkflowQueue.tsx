import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  ChevronDown,
  Clock3,
  FileText,
  FolderDown,
  Globe2,
  Inbox,
  Layers3,
  LockKeyhole,
  Mail,
  Plug,
  Quote,
  ShieldCheck,
  UserRound,
} from "lucide-react";
import type {
  AuditResponse,
  Finding,
  Severity,
  WorkflowStatus,
  WorkflowSummary,
} from "../types";

const STATUS_META: Record<
  WorkflowStatus,
  { label: string; dot: string; badge: string }
> = {
  intake: {
    label: "Intake",
    dot: "bg-steel",
    badge: "border-steel/25 bg-steel/10 text-steel",
  },
  reconciling: {
    label: "Reconciling",
    dot: "bg-amber",
    badge: "border-amber/35 bg-amber/15 text-ink/70",
  },
  hitl_review: {
    label: "HITL Review",
    dot: "bg-ember",
    badge: "border-ember/30 bg-ember/10 text-ember",
  },
  ready_for_handoff: {
    label: "Ready for Handoff",
    dot: "bg-signal",
    badge: "border-signal/25 bg-signal/10 text-signal",
  },
};

const SEVERITY_META: Record<Severity, { label: string; className: string }> = {
  critical: { label: "Critical", className: "border-alert/30 bg-alert/10 text-alert" },
  high: { label: "High", className: "border-ember/30 bg-ember/10 text-ember" },
  medium: { label: "Medium", className: "border-amber/40 bg-amber/15 text-ink/70" },
  low: { label: "Low", className: "border-steel/25 bg-steel/10 text-steel" },
};

const REDACTION_LABELS: Record<string, string> = {
  cost_impact_usd: "Cost exposure",
  technical_detail: "Technical detail",
};

const USD = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
  maximumFractionDigits: 0,
});

function ChannelIcon({ channel }: { channel: string }) {
  const Icon =
    channel === "email"
      ? Mail
      : channel === "api"
        ? Plug
        : channel === "portal"
          ? Globe2
          : channel === "ftp"
            ? FolderDown
            : FileText;
  return <Icon className="h-3 w-3" aria-hidden="true" />;
}

function ConfidenceMeter({ value }: { value: number }) {
  const high = value >= 0.8;
  return (
    <span className="inline-flex items-center gap-1.5">
      <span className="h-1.5 w-12 overflow-hidden rounded-full bg-ink/10">
        <span
          className={`block h-full rounded-full ${high ? "bg-signal" : "bg-ember"}`}
          style={{ width: `${Math.round(value * 100)}%` }}
        />
      </span>
      <span className="font-mono text-[10px] tabular-nums text-ink/65">
        {value.toFixed(2)}
      </span>
    </span>
  );
}

function FindingCard({
  finding,
  tone,
}: {
  finding: Finding;
  tone: "board" | "hitl";
}) {
  const severity = SEVERITY_META[finding.severity];
  const isHitl = tone === "hitl";
  return (
    <article
      className={
        isHitl
          ? "rounded-md border border-ember/30 bg-amber/[0.07] p-3"
          : "border-b border-ink/10 py-3 first:pt-0 last:border-b-0 last:pb-0"
      }
    >
      <div className="flex items-start gap-2">
        <span className="mt-0.5 shrink-0">
          {isHitl ? (
            <AlertTriangle className="h-3.5 w-3.5 text-ember" aria-hidden="true" />
          ) : (
            <CheckCircle2 className="h-3.5 w-3.5 text-signal" aria-hidden="true" />
          )}
        </span>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="font-mono text-[9px] font-semibold uppercase tracking-[0.1em] text-ink/50">
              {finding.code}
            </span>
            <span
              className={`rounded border px-1 py-0.5 font-mono text-[8px] font-semibold uppercase tracking-[0.08em] ${severity.className}`}
            >
              {severity.label}
            </span>
            <span className="rounded border border-ink/10 bg-white/50 px-1 py-0.5 font-mono text-[8px] uppercase tracking-[0.08em] text-ink/45">
              {finding.kind}
            </span>
            <span className="ml-auto">
              <ConfidenceMeter value={finding.confidence_score} />
            </span>
          </div>
          <h4 className="mt-1 text-[12px] font-semibold leading-snug text-ink">
            {finding.title}
          </h4>
          <p className="mt-1 text-[11px] leading-relaxed text-ink/65">
            {finding.detail}
          </p>

          <div className="mt-2 flex flex-wrap items-center gap-1.5">
            <span className="mono-chip">
              <UserRound className="h-2.5 w-2.5" aria-hidden="true" />
              {finding.reviewer_group}
            </span>
            {finding.cost_impact_usd !== null && (
              <span className="mono-chip border-signal/25 bg-signal/10 text-signal">
                {USD.format(finding.cost_impact_usd)} exposure
              </span>
            )}
            {finding.redacted_fields.map((field) => (
              <span
                key={field}
                className="mono-chip border-ink/10 text-ink/40"
                title="Restricted by the current AD-group role"
              >
                <LockKeyhole className="h-2.5 w-2.5" aria-hidden="true" />
                {REDACTION_LABELS[field] ?? field} restricted
              </span>
            ))}
          </div>

          {finding.technical_detail && (
            <div className="mt-2 rounded border border-ink/10 bg-ink/[0.035] px-2 py-1.5 font-mono text-[9px] leading-relaxed text-ink/55">
              {finding.technical_detail}
            </div>
          )}

          <p className="mt-2 text-[10px] leading-relaxed text-ink/55">
            <span className="font-semibold uppercase tracking-[0.08em] text-ink/45">
              Next:
            </span>{" "}
            {finding.recommended_action}
          </p>

          <details className="group mt-2">
            <summary className="focus-ring inline-flex cursor-pointer items-center gap-1 rounded font-mono text-[9px] font-semibold uppercase tracking-[0.09em] text-ink/45 hover:text-ink">
              <Quote className="h-2.5 w-2.5" aria-hidden="true" />
              {finding.citations.length}{" "}
              {finding.citations.length === 1 ? "citation" : "citations"}
              <ChevronDown className="h-2.5 w-2.5" aria-hidden="true" />
            </summary>
            <div className="mt-2 space-y-2">
              {finding.citations.map((citation) => (
                <blockquote
                  key={`${citation.doc_id}-${citation.section}-${citation.exact_quote.slice(0, 24)}`}
                  className="border-l-2 border-ember/40 pl-2.5"
                >
                  <div className="font-mono text-[8px] uppercase tracking-[0.1em] text-ink/40">
                    {citation.doc_name} · {citation.section}
                  </div>
                  <p className="mt-0.5 text-[10px] leading-relaxed text-ink/65">
                    “{citation.exact_quote}”
                  </p>
                </blockquote>
              ))}
            </div>
          </details>
        </div>
      </div>
    </article>
  );
}

function AccessBanner({ audit }: { audit: AuditResponse }) {
  const restrictedDocuments =
    audit.document_access.total - audit.document_access.visible;
  const restrictedFindings =
    audit.finding_access.total - audit.finding_access.visible;
  return (
    <div className="rounded-md border border-signal/25 bg-signal/[0.055] p-3">
      <div className="flex items-center gap-2">
        <ShieldCheck className="h-3.5 w-3.5 text-signal" aria-hidden="true" />
        <span className="font-mono text-[9px] font-semibold uppercase tracking-[0.1em] text-signal">
          {audit.role_policy.ad_group}
        </span>
      </div>
      <p className="mt-1 text-[10px] leading-relaxed text-ink/60">
        {audit.role_policy.description}
      </p>
      <div className="mt-2 flex flex-wrap gap-1.5">
        <span className="mono-chip">
          <FileText className="h-2.5 w-2.5" aria-hidden="true" />
          {audit.document_access.visible}/{audit.document_access.total} docs
        </span>
        <span className="mono-chip">
          <Layers3 className="h-2.5 w-2.5" aria-hidden="true" />
          {audit.finding_access.visible}/{audit.finding_access.total} findings
        </span>
        {(restrictedDocuments > 0 || restrictedFindings > 0) && (
          <span className="mono-chip border-ember/25 bg-ember/10 text-ember">
            <LockKeyhole className="h-2.5 w-2.5" aria-hidden="true" />
            {restrictedDocuments + restrictedFindings} restricted
          </span>
        )}
        {audit.redactions.map((field) => (
          <span key={field} className="mono-chip border-ink/10 text-ink/40">
            <LockKeyhole className="h-2.5 w-2.5" aria-hidden="true" />
            {REDACTION_LABELS[field] ?? field}
          </span>
        ))}
      </div>
    </div>
  );
}

function DocumentCatalog({ audit }: { audit: AuditResponse }) {
  const restricted =
    audit.document_access.total - audit.document_access.visible;
  return (
    <details className="rounded-md border border-ink/10 bg-white/35">
      <summary className="focus-ring flex cursor-pointer items-center gap-2 px-3 py-2">
        <FileText className="h-3 w-3 text-ink/45" aria-hidden="true" />
        <span className="font-mono text-[9px] font-semibold uppercase tracking-[0.1em] text-ink/55">
          Document catalog
        </span>
        <span className="ml-auto font-mono text-[9px] text-ink/40">
          {audit.document_access.visible} visible
        </span>
        <ChevronDown className="h-3 w-3 text-ink/35" aria-hidden="true" />
      </summary>
      <div className="border-t border-ink/10 px-3 py-1.5">
        {audit.workflow.documents.map((document) => (
          <div
            key={document.id}
            className="flex items-start gap-2 border-b border-ink/[0.07] py-1.5 last:border-b-0"
          >
            <span className="mt-0.5 text-ink/35">
              <ChannelIcon channel={document.source_channel} />
            </span>
            <div className="min-w-0 flex-1">
              <p className="truncate text-[10px] font-medium text-ink/75">
                {document.name}
              </p>
              <p className="font-mono text-[8px] uppercase tracking-[0.06em] text-ink/35">
                {document.doc_type} · {document.source_channel} · {document.classification}
              </p>
            </div>
            <span className="shrink-0 font-mono text-[8px] text-ink/35">
              {document.token_count} tok
            </span>
          </div>
        ))}
        {restricted > 0 && (
          <div className="flex items-center gap-1.5 py-1.5 font-mono text-[8px] uppercase tracking-[0.08em] text-ink/35">
            <LockKeyhole className="h-2.5 w-2.5" aria-hidden="true" />
            {restricted} document{restricted === 1 ? "" : "s"} withheld by AD-group scope
          </div>
        )}
      </div>
    </details>
  );
}

function TracePanel({ audit }: { audit: AuditResponse }) {
  return (
    <details className="rounded-md border border-ink/10 bg-white/35">
      <summary className="focus-ring flex cursor-pointer items-center gap-2 px-3 py-2">
        <Activity className="h-3 w-3 text-ink/45" aria-hidden="true" />
        <span className="font-mono text-[9px] font-semibold uppercase tracking-[0.1em] text-ink/55">
          Audit trace
        </span>
        <span className="ml-auto font-mono text-[9px] text-ink/40">
          {audit.trace.length} spans · {audit.run_id}
        </span>
        <ChevronDown className="h-3 w-3 text-ink/35" aria-hidden="true" />
      </summary>
      <ol className="border-t border-ink/10 px-3 py-2">
        {audit.trace.map((step) => (
          <li key={step.step} className="flex gap-2 py-1.5">
            <span
              className={`mt-1 h-1.5 w-1.5 shrink-0 rounded-full ${
                step.status === "ok"
                  ? "bg-signal"
                  : step.status === "warning"
                    ? "bg-amber"
                    : "bg-ember"
              }`}
            />
            <div className="min-w-0 flex-1">
              <div className="flex items-baseline gap-2">
                <span className="font-mono text-[9px] font-semibold text-ink/70">
                  {step.label}
                </span>
                <span className="ml-auto font-mono text-[8px] tabular-nums text-ink/35">
                  {step.duration_ms} ms
                </span>
              </div>
              <p className="text-[9px] leading-relaxed text-ink/50">{step.detail}</p>
              <p className="font-mono text-[8px] text-ink/25">{step.tool}</p>
            </div>
          </li>
        ))}
      </ol>
    </details>
  );
}

function SelectedWorkflow({ audit }: { audit: AuditResponse }) {
  const auto = audit.workflow.findings.filter(
    (finding) => finding.route === "auto_approved",
  );
  const hitl = audit.workflow.findings.filter(
    (finding) => finding.route === "hitl_queue",
  );
  const status = STATUS_META[audit.workflow.status];

  return (
    <div className="flex-1 overflow-y-auto">
      <div className="border-b border-ink/10 p-4">
        <div className="flex flex-wrap items-center gap-1.5">
          <span
            className={`inline-flex items-center gap-1 rounded border px-1.5 py-0.5 font-mono text-[8px] font-semibold uppercase tracking-[0.08em] ${status.badge}`}
          >
            <span className={`h-1.5 w-1.5 rounded-full ${status.dot}`} />
            {status.label}
          </span>
          <span className="mono-chip">{audit.workflow.priority}</span>
          <span className="mono-chip">
            <Clock3 className="h-2.5 w-2.5" aria-hidden="true" />
            SLA {audit.workflow.sla_due}
          </span>
          <span className="ml-auto font-mono text-[8px] uppercase tracking-[0.08em] text-ink/35">
            {audit.workflow.id}
          </span>
        </div>
        <h2 className="mt-2 text-[15px] font-semibold leading-snug tracking-[-0.01em] text-ink">
          {audit.workflow.name}
        </h2>
        <p className="mt-1 text-[10px] text-ink/50">
          {audit.workflow.site} · {audit.workflow.submitted_by}
        </p>
        <div className="mt-2 flex flex-wrap items-center gap-1.5">
          {audit.workflow.intake_channels.map((channel) => (
            <span key={channel} className="mono-chip capitalize">
              <ChannelIcon channel={channel} />
              {channel}
            </span>
          ))}
          <span className="mono-chip">
            <Layers3 className="h-2.5 w-2.5" aria-hidden="true" />
            avg {audit.summary.average_confidence.toFixed(2)}
          </span>
          {audit.summary.critical_findings > 0 && (
            <span className="mono-chip border-alert/25 bg-alert/10 text-alert">
              <AlertTriangle className="h-2.5 w-2.5" aria-hidden="true" />
              {audit.summary.critical_findings} critical
            </span>
          )}
        </div>
      </div>

      <div className="space-y-3 p-3">
        <AccessBanner audit={audit} />
        <DocumentCatalog audit={audit} />

        <section>
          <div className="mb-2 flex items-center justify-between px-0.5">
            <h3 className="eyebrow flex items-center gap-1.5">
              <CheckCircle2 className="h-3 w-3 text-signal" aria-hidden="true" />
              High-confidence board
            </h3>
            <span className="font-mono text-[9px] text-ink/40">
              {auto.length} auto-approved
            </span>
          </div>
          <div className="rounded-md border border-ink/10 bg-white/45 px-3">
            {auto.length ? (
              auto.map((finding) => (
                <FindingCard key={finding.id} finding={finding} tone="board" />
              ))
            ) : (
              <p className="py-4 text-[10px] text-ink/45">
                No auto-approved findings are visible to this AD group.
              </p>
            )}
          </div>
        </section>

        <section>
          <div className="mb-2 flex items-center justify-between px-0.5">
            <h3 className="eyebrow flex items-center gap-1.5">
              <AlertTriangle className="h-3 w-3 text-ember" aria-hidden="true" />
              HITL review queue
            </h3>
            <span className="font-mono text-[9px] text-ink/40">
              {hitl.length} below 0.80
            </span>
          </div>
          <div className="space-y-2">
            {hitl.length ? (
              hitl.map((finding) => (
                <FindingCard key={finding.id} finding={finding} tone="hitl" />
              ))
            ) : (
              <div className="rounded-md border border-signal/25 bg-signal/[0.06] px-3 py-4 text-[10px] text-signal">
                No HITL items in this role-scoped packet.
              </div>
            )}
          </div>
        </section>

        <TracePanel audit={audit} />
      </div>
    </div>
  );
}

function QueueSkeleton() {
  return (
    <div className="space-y-3 p-4">
      <div className="h-16 animate-pulse rounded-md bg-ink/[0.06]" />
      <div className="h-32 animate-pulse rounded-md bg-ink/[0.05]" />
      <div className="h-24 animate-pulse rounded-md bg-ink/[0.04]" />
      <div className="h-24 animate-pulse rounded-md bg-ink/[0.04]" />
    </div>
  );
}

interface WorkflowQueueProps {
  summaries: WorkflowSummary[];
  selectedId: string | null;
  onSelect: (workflowId: string) => void;
  audit: AuditResponse | null;
  loading: boolean;
}

export function WorkflowQueue({
  summaries,
  selectedId,
  onSelect,
  audit,
  loading,
}: WorkflowQueueProps) {
  return (
    <aside className="panel flex min-h-[520px] flex-col overflow-hidden xl:max-h-[calc(100vh-6.75rem)]">
      <div className="border-b border-ink/10 bg-white/35 p-3">
        <div className="mb-2 flex items-center justify-between">
          <div className="eyebrow flex items-center gap-1.5">
            <Inbox className="h-3 w-3" aria-hidden="true" />
            Delivery queue
          </div>
          <span className="mono-chip">{summaries.length} packets</span>
        </div>
        <div className="space-y-1.5">
          {summaries.map((summary) => {
            const selected = summary.id === selectedId;
            const status = STATUS_META[summary.status];
            return (
              <button
                key={summary.id}
                type="button"
                onClick={() => onSelect(summary.id)}
                aria-pressed={selected}
                className={`focus-ring group w-full rounded-md border p-2.5 text-left transition ${
                  selected
                    ? "border-ink/55 bg-paper shadow-sm"
                    : "border-ink/10 bg-white/35 hover:border-ink/25 hover:bg-white/65"
                }`}
              >
                <div className="flex items-center gap-1.5">
                  <span className={`h-1.5 w-1.5 rounded-full ${status.dot}`} />
                  <span className="font-mono text-[8px] font-semibold uppercase tracking-[0.1em] text-ink/45">
                    {summary.priority} · {status.label}
                  </span>
                  <span className="ml-auto font-mono text-[8px] text-ink/35">
                    {summary.docs_visible}/{summary.docs_total} docs
                  </span>
                </div>
                <p className="mt-1 truncate text-[11px] font-semibold text-ink/85">
                  {summary.name}
                </p>
                <p className="mt-0.5 truncate font-mono text-[8px] uppercase tracking-[0.05em] text-ink/35">
                  {summary.id} · SLA {summary.sla_due}
                </p>
              </button>
            );
          })}
        </div>
      </div>
      {loading ? (
        <QueueSkeleton />
      ) : audit ? (
        <SelectedWorkflow audit={audit} />
      ) : (
        <div className="flex flex-1 items-center justify-center p-6 text-center text-[10px] leading-relaxed text-ink/40">
          The audit for this packet is unavailable. Dismiss the error banner and
          run the audit again.
        </div>
      )}
    </aside>
  );
}
