import type {
  ConventionsCatalogResponse,
  JobAcceptedResponse,
  JobStatusResponse,
  SolutionDocument,
  SolveRequest,
} from "@shared/generated";

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") ?? "http://localhost:8000";

export type SolveApiResponse =
  | { kind: "solved"; status: 200; document: SolutionDocument }
  | { kind: "queued"; status: 202; job: JobAcceptedResponse };

export async function submitSolveRequest(
  payload: SolveRequest,
  signal?: AbortSignal,
): Promise<SolveApiResponse> {
  const res = await fetch(`${API_BASE_URL}/api/v1/solve`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Accept: "application/json" },
    body: JSON.stringify(payload),
    signal,
  });

  if (res.status === 202) {
    const job = (await res.json()) as JobAcceptedResponse;
    return { kind: "queued", status: 202, job };
  }

  if (!res.ok) {
    throw new Error(`API error (${res.status})`);
  }

  const document = (await res.json()) as SolutionDocument;
  return { kind: "solved", status: 200, document };
}

export async function fetchJobStatus(jobId: string): Promise<JobStatusResponse> {
  const res = await fetch(`${API_BASE_URL}/api/v1/jobs/${encodeURIComponent(jobId)}`, {
    headers: { Accept: "application/json" },
  });
  if (!res.ok) {
    throw new Error(`Job status error (${res.status})`);
  }
  return (await res.json()) as JobStatusResponse;
}

export async function cancelJob(jobId: string): Promise<void> {
  await fetch(`${API_BASE_URL}/api/v1/jobs/${encodeURIComponent(jobId)}`, {
    method: "DELETE",
  });
}

export async function fetchConventions(): Promise<ConventionsCatalogResponse> {
  const res = await fetch(`${API_BASE_URL}/api/v1/conventions`, {
    headers: { Accept: "application/json" },
  });
  if (!res.ok) {
    throw new Error(`Conventions error (${res.status})`);
  }
  return (await res.json()) as ConventionsCatalogResponse;
}
