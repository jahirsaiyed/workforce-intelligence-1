"use client";

export const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE || "http://localhost:8000";

function token(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem("ascend_token");
}

export function setToken(t: string) {
  window.localStorage.setItem("ascend_token", t);
}
export function clearToken() {
  window.localStorage.removeItem("ascend_token");
}

async function req(path: string, opts: RequestInit = {}) {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  const t = token();
  if (t) headers["Authorization"] = `Bearer ${t}`;
  const res = await fetch(`${API_BASE}${path}`, { ...opts, headers: { ...headers, ...(opts.headers || {}) } });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  const ct = res.headers.get("content-type") || "";
  return ct.includes("json") ? res.json() : res.text();
}

export const api = {
  health: () => req("/health"),
  metrics: () => req("/metrics"),
  login: (email: string, password: string) =>
    req("/auth/login", { method: "POST", body: JSON.stringify({ email, password }) }),
  workflows: () => req("/workflows"),
  workflow: (id: string) => req(`/workflows/${id}`),
  runs: () => req("/runs"),
  run: (id: string) => req(`/runs/${id}`),
  runWorkflow: (id: string, body: any) =>
    req(`/workflows/${id}/run`, { method: "POST", body: JSON.stringify(body) }),
  runWorkstream: (body: any) => req("/run", { method: "POST", body: JSON.stringify(body) }),
  triage: (body: any) => req("/triage", { method: "POST", body: JSON.stringify(body) }),
  agents: () => req("/agents"),
  toggleAgent: (id: string) => req(`/agents/${id}/toggle`, { method: "POST" }),
  integrations: () => req("/integrations"),
  connectorTypes: () => req("/connectors/types"),
  createIntegration: (body: any) =>
    req("/integrations", { method: "POST", body: JSON.stringify(body) }),
  syncIntegration: (id: string) => req(`/integrations/${id}/sync`, { method: "POST" }),
  approvals: (status = "pending") => req(`/approvals?status=${status}`),
  decideApproval: (id: string, decision: string, note = "") =>
    req(`/approvals/${id}/decide`, { method: "POST", body: JSON.stringify({ decision, note }) }),
  worldEntities: () => req("/world-model/entities"),
  memory: () => req("/memory"),
  audit: () => req("/audit"),
  biasAudit: () => req("/governance/bias-audit", { method: "POST", body: "{}" }),
  candidateNotice: () => req("/governance/candidate-notice"),
  explain: (runId: string) => req(`/governance/explain/${runId}`),
  privacyPolicy: () => req("/governance/privacy-policy"),
  consents: () => req("/governance/consent"),
  enterpriseAgentification: () => req("/agentification/enterprise"),
};

export type Trace = {
  timestamp: string; agent_name: string; action: string; output_summary: string;
  target_agent?: string; confidence: number; retry_count: number; status: string;
};

export function streamEvents(onTrace: (t: Trace) => void): () => void {
  const es = new EventSource(`${API_BASE}/events`);
  es.addEventListener("trace", (e: MessageEvent) => {
    try { onTrace(JSON.parse(e.data)); } catch {}
  });
  return () => es.close();
}
