export type Role = "domain_ops" | "central_it" | "executive";
export type Mode = "mock" | "live";
export type WorkflowStatus =
  | "intake"
  | "reconciling"
  | "hitl_review"
  | "ready_for_handoff";
export type Priority = "P0" | "P1" | "P2";
export type Severity = "critical" | "high" | "medium" | "low";
export type FindingKind = "deterministic" | "semantic";
export type FindingRoute = "auto_approved" | "hitl_queue";
export type HandoffCategory = "Eval" | "Observability" | "Security" | "Owner Sign-off";
export type GateStatus = "passed" | "in_progress" | "blocked";

export interface RolePolicy {
  role: Role;
  label: string;
  ad_group: string;
  description: string;
  capabilities: string[];
  can_view_cost: boolean;
  can_view_technical: boolean;
}

export interface DocumentSection {
  heading: string;
  body: string;
}

export interface WorkflowDocument {
  id: string;
  name: string;
  doc_type: string;
  source_channel: string;
  classification: string;
  allowed_roles: Role[];
  sections: DocumentSection[];
  token_count: number;
  received_at: string;
  checksum: string;
}

export interface Citation {
  doc_id: string;
  doc_name: string;
  section: string;
  exact_quote: string;
}

export interface Finding {
  id: string;
  code: string;
  title: string;
  detail: string;
  kind: FindingKind;
  severity: Severity;
  confidence_score: number;
  citations: Citation[];
  route: FindingRoute;
  recommended_action: string;
  reviewer_group: string;
  cost_impact_usd: number | null;
  technical_detail: string | null;
  redacted_fields: string[];
}

export interface WorkflowPacket {
  id: string;
  name: string;
  anchor_domain: string;
  site: string;
  status: WorkflowStatus;
  priority: Priority;
  sla_due: string;
  submitted_by: string;
  intake_channels: string[];
  owner_business: string;
  owner_it: string;
  tags: string[];
  documents: WorkflowDocument[];
  findings: Finding[];
  created_at: string;
  updated_at: string;
}

export interface WorkflowSummary {
  id: string;
  name: string;
  site: string;
  status: WorkflowStatus;
  priority: Priority;
  sla_due: string;
  docs_total: number;
  docs_visible: number;
  owner_business: string;
}

export interface BootstrapResponse {
  anchor_domain: string;
  generated_at: string;
  mode: Mode;
  subq_configured: boolean;
  role: Role;
  role_policy: RolePolicy;
  workflows: WorkflowSummary[];
}

export interface TraceStep {
  step: number;
  tool: string;
  label: string;
  status: "ok" | "warning" | "routed";
  detail: string;
  duration_ms: number;
}

export interface AuditSummary {
  documents_total: number;
  documents_visible: number;
  findings_total: number;
  findings_visible: number;
  auto_approved: number;
  hitl_queue: number;
  critical_findings: number;
  average_confidence: number;
  confidence_threshold: number;
}

export interface AccessCounts {
  visible: number;
  total: number;
}

export interface AuditResponse {
  run_id: string;
  generated_at: string;
  mode: Mode;
  role: Role;
  role_policy: RolePolicy;
  workflow: WorkflowPacket;
  trace: TraceStep[];
  summary: AuditSummary;
  document_access: AccessCounts;
  finding_access: AccessCounts;
  redactions: string[];
}

export interface EvalResult {
  engine: "subq_full_context" | "chunked_rag";
  recall: number;
  grounding: number;
  latency_ms: number;
  cost_usd: number;
  input_tokens: number;
  cached_tokens: number;
  output_tokens: number;
  cache_hit_rate: number;
  cases_passed: number;
  cases_total: number;
  notes: string;
}

export interface EvalDeltas {
  recall: number;
  grounding: number;
  latency_ms: number;
  cost_usd: number;
}

export interface ContextEconomics {
  corpus_tokens: number;
  cached_tokens: number;
  cache_hit_rate: number;
  uncached_tokens: number;
  input_price_per_million: number;
  cached_input_price_per_million: number;
  output_price_per_million: number;
  full_context_cost_usd: number;
  rag_cost_usd: number;
  cache_savings_usd: number;
  projected_monthly_runs: number;
  projected_monthly_savings_usd: number;
}

export interface EvalComparison {
  workflow_id: string;
  workflow_name: string;
  generated_at: string;
  mode: Mode;
  golden_cases: number;
  results: EvalResult[];
  deltas: EvalDeltas;
  context_economics: ContextEconomics;
  summary: string;
}

export interface HandoffGate {
  id: string;
  name: string;
  category: HandoffCategory;
  status: GateStatus;
  owner: "FDE" | "Central IT" | "Business Owner";
  evidence: string;
  acceptance_criteria: string;
  blocking: boolean;
}

export interface HandoffCriteria {
  business_owner: string[];
  central_it: string[];
  fde: string[];
}

export interface OwnershipModel {
  business_owner: string;
  platform_owner: string;
  fde_owner: string;
  support_model: string;
  escalation_path: string[];
  handoff_criteria: HandoffCriteria;
}

export interface HandoffBlueprint {
  workflow_id: string;
  workflow_name: string;
  generated_at: string;
  role: Role;
  readiness_score: number;
  status: "ready" | "conditional" | "blocked";
  gates: HandoffGate[];
  ownership: OwnershipModel;
  runbook: string[];
  open_risks: string[];
  next_actions: string[];
  eval_evidence: string | null;
}
