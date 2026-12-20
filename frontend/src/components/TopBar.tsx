import {
  Building2,
  Download,
  FlaskConical,
  Gauge,
  LoaderCircle,
  Play,
  Radio,
} from "lucide-react";
import type { Mode, Role } from "../types";

const ROLE_OPTIONS: { value: Role; label: string; short: string }[] = [
  { value: "domain_ops", label: "Domain Ops", short: "Ops" },
  { value: "central_it", label: "Central IT", short: "IT" },
  { value: "executive", label: "Executive", short: "Exec" },
];

interface TopBarProps {
  role: Role;
  onRoleChange: (role: Role) => void;
  mode: Mode;
  subqConfigured: boolean;
  workflowName?: string;
  onRunAudit: () => void;
  onRunEval: () => void;
  onExport: () => void;
  busy: "audit" | "eval" | "export" | null;
}

function ActionButton({
  label,
  icon,
  onClick,
  busy,
  variant = "ghost",
}: {
  label: string;
  icon: React.ReactNode;
  onClick: () => void;
  busy?: boolean;
  variant?: "ghost" | "solid";
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={busy}
      className={`focus-ring inline-flex h-8 items-center gap-1.5 rounded px-2.5 font-mono text-[10px] font-semibold uppercase tracking-[0.08em] transition ${
        variant === "solid"
          ? "bg-amber text-ink hover:bg-amber/85 disabled:bg-amber/50"
          : "border border-white/15 bg-white/5 text-paper hover:border-white/30 hover:bg-white/10 disabled:text-paper/40"
      }`}
    >
      {busy ? (
        <LoaderCircle className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
      ) : (
        icon
      )}
      {label}
    </button>
  );
}

export function TopBar({
  role,
  onRoleChange,
  mode,
  subqConfigured,
  workflowName,
  onRunAudit,
  onRunEval,
  onExport,
  busy,
}: TopBarProps) {
  const isMock = mode === "mock";
  return (
    <header className="sticky top-0 z-40 border-b border-white/10 bg-ink text-paper">
      <div className="mx-auto flex max-w-[1680px] flex-wrap items-center gap-x-4 gap-y-2 px-4 py-2.5 lg:px-6">
        <div className="flex min-w-0 items-center gap-2.5">
          <div className="grid h-8 w-8 shrink-0 place-items-center rounded border border-amber/40 bg-amber/15 text-amber">
            <Building2 className="h-4 w-4" aria-hidden="true" />
          </div>
          <div className="min-w-0">
            <h1 className="truncate text-[13px] font-semibold tracking-[-0.01em] sm:text-sm">
              Anchor-Domain Workflow Delivery &amp; Handoff Hub
            </h1>
            <p className="hidden truncate font-mono text-[9px] uppercase tracking-[0.16em] text-paper/45 sm:block">
              {workflowName ?? "Lease & Facility Onboarding Operations"}
            </p>
          </div>
        </div>

        <div className="ml-auto flex flex-wrap items-center gap-2">
          <span
            className={`inline-flex h-7 items-center gap-1.5 rounded border px-2 font-mono text-[10px] font-bold uppercase tracking-[0.12em] ${
              isMock
                ? "border-amber/35 bg-amber/15 text-amber"
                : subqConfigured
                  ? "border-emerald-400/35 bg-emerald-400/15 text-emerald-200"
                  : "border-red-400/35 bg-red-400/15 text-red-200"
            }`}
            title={
              isMock
                ? "Deterministic mock engines are active"
                : subqConfigured
                  ? "Live SubQ API calls are enabled"
                  : "MOCK_MODE=false but SUBQ_API_KEY is missing"
            }
          >
            {isMock ? (
              <FlaskConical className="h-3 w-3" aria-hidden="true" />
            ) : (
              <Radio className="h-3 w-3" aria-hidden="true" />
            )}
            {isMock ? "MOCK" : "LIVE"}
          </span>

          <div
            className="flex h-8 items-center rounded border border-white/15 bg-white/5 p-0.5"
            role="group"
            aria-label="AD-group role view"
          >
            {ROLE_OPTIONS.map((option) => (
              <button
                key={option.value}
                type="button"
                onClick={() => onRoleChange(option.value)}
                aria-pressed={role === option.value}
                title={option.label}
                className={`focus-ring h-7 rounded px-2 font-mono text-[9px] font-semibold uppercase tracking-[0.06em] transition sm:px-2.5 ${
                  role === option.value
                    ? "bg-paper text-ink shadow-sm"
                    : "text-paper/55 hover:text-paper"
                }`}
              >
                <span className="hidden sm:inline">{option.label}</span>
                <span className="sm:hidden">{option.short}</span>
              </button>
            ))}
          </div>

          <div className="hidden h-5 w-px bg-white/15 md:block" />
          <ActionButton
            label="Audit"
            icon={<Play className="h-3.5 w-3.5" aria-hidden="true" />}
            onClick={onRunAudit}
            busy={busy === "audit"}
          />
          <ActionButton
            label="Eval"
            icon={<Gauge className="h-3.5 w-3.5" aria-hidden="true" />}
            onClick={onRunEval}
            busy={busy === "eval"}
          />
          <ActionButton
            label="Handoff"
            icon={<Download className="h-3.5 w-3.5" aria-hidden="true" />}
            onClick={onExport}
            busy={busy === "export"}
            variant="solid"
          />
        </div>
      </div>
    </header>
  );
}
