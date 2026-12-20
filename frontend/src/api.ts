import type {
  AuditResponse,
  BootstrapResponse,
  EvalComparison,
  HandoffBlueprint,
  Role,
} from "./types";

const API_BASE = (
  (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "/api"
).replace(/\/$/, "");

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      Accept: "application/json",
      ...(init?.body ? { "Content-Type": "application/json" } : {}),
      ...(init?.headers ?? {}),
    },
  });
  if (!response.ok) {
    let message = `Request failed with HTTP ${response.status}`;
    try {
      const payload = (await response.json()) as { detail?: string };
      if (payload.detail) message = payload.detail;
    } catch {
      // Keep the status-based message when the error body is not JSON.
    }
    throw new Error(message);
  }
  return (await response.json()) as T;
}

export function fetchBootstrap(role: Role): Promise<BootstrapResponse> {
  return request<BootstrapResponse>(`/bootstrap?role=${role}`);
}

export function auditWorkflow(workflowId: string, role: Role): Promise<AuditResponse> {
  return request<AuditResponse>("/audit", {
    method: "POST",
    body: JSON.stringify({ workflow_id: workflowId, role }),
  });
}

export function runEvaluation(workflowId: string): Promise<EvalComparison> {
  return request<EvalComparison>("/eval", {
    method: "POST",
    body: JSON.stringify({ workflow_id: workflowId }),
  });
}

export function fetchHandoff(
  workflowId: string,
  role: Role,
): Promise<HandoffBlueprint> {
  return request<HandoffBlueprint>(`/handoff/${workflowId}?role=${role}`);
}

export async function exportHandoff(
  workflowId: string,
  role: Role,
  format: "md" | "json",
): Promise<void> {
  const response = await fetch(
    `${API_BASE}/handoff/${workflowId}/export?role=${role}&format=${format}`,
  );
  if (!response.ok) {
    throw new Error(`Export failed with HTTP ${response.status}`);
  }
  const blob = await response.blob();
  const disposition = response.headers.get("content-disposition") ?? "";
  const filenameMatch = disposition.match(/filename="?([^";]+)"?/i);
  const filename =
    filenameMatch?.[1] ?? `${workflowId}-handoff-${role}.${format}`;
  const objectUrl = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = objectUrl;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  window.setTimeout(() => URL.revokeObjectURL(objectUrl), 0);
}
