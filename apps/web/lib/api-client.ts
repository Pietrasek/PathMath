import type {
  ConventionsCatalogResponse,
  JobAcceptedResponse,
  JobStatusResponse,
  SolutionDocument,
  SolveRequest,
} from "@shared/generated";

export const API_BASE_URL = (process.env.NEXT_PUBLIC_API_BASE_URL ?? "")
  .trim()
  .replace(/\/+$/, "");

/** Build a relative or configured API URL without ever falling back to localhost:8000. */
export function buildApiUrl(path: string, baseUrl: string = API_BASE_URL): string {
  const normalizedBase = baseUrl.trim().replace(/\/+$/, "");
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  if (!normalizedBase) {
    return normalizedPath;
  }
  if (normalizedBase.endsWith("/api/v1") && normalizedPath.startsWith("/api/v1")) {
    return `${normalizedBase}${normalizedPath.slice("/api/v1".length)}`;
  }
  return `${normalizedBase}${normalizedPath}`;
}

export type SolveApiResponse =
  | { kind: "solved"; status: 200; document: SolutionDocument }
  | { kind: "queued"; status: 202; job: JobAcceptedResponse };

export async function submitSolveRequest(
  payload: SolveRequest,
  signal?: AbortSignal,
): Promise<SolveApiResponse> {
  const res = await fetch(buildApiUrl("/api/v1/solve"), {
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
  const res = await fetch(buildApiUrl(`/api/v1/jobs/${encodeURIComponent(jobId)}`), {
    headers: { Accept: "application/json" },
  });
  if (!res.ok) {
    throw new Error(`Job status error (${res.status})`);
  }
  return (await res.json()) as JobStatusResponse;
}

export async function cancelJob(jobId: string): Promise<void> {
  await fetch(buildApiUrl(`/api/v1/jobs/${encodeURIComponent(jobId)}`), {
    method: "DELETE",
  });
}

export async function fetchConventions(): Promise<ConventionsCatalogResponse> {
  const res = await fetch(buildApiUrl("/api/v1/conventions"), {
    headers: { Accept: "application/json" },
  });
  if (!res.ok) {
    throw new Error(`Conventions error (${res.status})`);
  }
  return (await res.json()) as ConventionsCatalogResponse;
}
