import { API_BASE_URL, buildApiUrl } from "@/lib/api-client";
import { describe, expect, it } from "vitest";

describe("api-client URL resolution", () => {
  it("defaults to empty base URL producing relative /api/v1 paths", () => {
    expect(API_BASE_URL).toBe("");
    const url = buildApiUrl("/api/v1/solve");
    expect(url).toBe("/api/v1/solve");
    expect(url).not.toContain("localhost:8000");
  });

  it("normalizes missing leading slash and avoids duplicating /api/v1 prefix", () => {
    expect(buildApiUrl("api/v1/conventions")).toBe("/api/v1/conventions");
    expect(buildApiUrl("/api/v1/jobs/123", "https://math.example.com/api/v1/")).toBe(
      "https://math.example.com/api/v1/jobs/123",
    );
    expect(buildApiUrl("/api/v1/solve", "https://math.example.com/")).toBe(
      "https://math.example.com/api/v1/solve",
    );
  });
});
