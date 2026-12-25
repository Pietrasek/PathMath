import { API_BASE_URL, fetchJobStatus } from "@/lib/api-client";
import type { JobState, SolutionDocument } from "@shared/generated";

export interface JobEventCallbacks {
  onStatus: (status: JobState) => void;
  onCompleted: (document: SolutionDocument | null) => void;
  onFailed: (message: string) => void;
  onCancelled: () => void;
}

/** Subscribe to job SSE stream with automatic 500ms polling fallback. */
export function subscribeJobEvents(
  jobId: string,
  callbacks: JobEventCallbacks,
): () => void {
  let closed = false;
  let pollTimer: ReturnType<typeof setInterval> | null = null;
  let source: EventSource | null = null;

  const cleanup = () => {
    closed = true;
    if (source) {
      source.close();
      source = null;
    }
    if (pollTimer) {
      clearInterval(pollTimer);
      pollTimer = null;
    }
  };

  const resolveTerminal = async (state: JobState, errMsg?: string) => {
    if (closed) return;
    cleanup();
    if (state === "cancelled") {
      callbacks.onCancelled();
      return;
    }
    if (state === "failed") {
      callbacks.onFailed(errMsg ?? "Job failed");
      return;
    }
    try {
      const full = await fetchJobStatus(jobId);
      callbacks.onCompleted(full.result ?? null);
    } catch (err) {
      callbacks.onFailed(err instanceof Error ? err.message : "Failed to fetch result");
    }
  };

  const startPolling = () => {
    if (closed || pollTimer) return;
    pollTimer = setInterval(async () => {
      if (closed) return;
      try {
        const status = await fetchJobStatus(jobId);
        callbacks.onStatus(status.status);
        if (
          status.status === "completed" ||
          status.status === "failed" ||
          status.status === "cancelled"
        ) {
          await resolveTerminal(status.status, status.error ?? undefined);
        }
      } catch (err) {
        cleanup();
        callbacks.onFailed(err instanceof Error ? err.message : "Polling error");
      }
    }, 500);
  };

  if (typeof EventSource === "undefined") {
    startPolling();
    return cleanup;
  }

  source = new EventSource(`${API_BASE_URL}/api/v1/jobs/${encodeURIComponent(jobId)}/events`);
  source.addEventListener("queued", () => callbacks.onStatus("queued"));
  source.addEventListener("running", () => callbacks.onStatus("running"));
  source.addEventListener("completed", () => {
    void resolveTerminal("completed");
  });
  source.addEventListener("cancelled", () => {
    void resolveTerminal("cancelled");
  });
  source.addEventListener("failed", (ev) => {
    let msg = "Job failed";
    if (ev instanceof MessageEvent && typeof ev.data === "string") {
      try {
        const parsed = JSON.parse(ev.data) as { error?: string };
        if (parsed.error) msg = parsed.error;
      } catch {
        // ignore parse error
      }
    }
    void resolveTerminal("failed", msg);
  });
  source.onerror = () => {
    if (source) {
      source.close();
      source = null;
    }
    startPolling();
  };

  return cleanup;
}
