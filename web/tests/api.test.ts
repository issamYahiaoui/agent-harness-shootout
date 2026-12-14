import { describe, expect, it, vi } from "vitest";

import { ApiError, createClient, parseRunEvent, resolveApiUrl, runEventsUrl } from "@/lib/api";
import { finishedRun } from "./fixtures";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  });
}

function clientReturning(body: unknown, status = 200) {
  const fetch = vi.fn<typeof globalThis.fetch>(async () => jsonResponse(body, status));
  return { fetch, client: createClient({ baseUrl: "http://api.test", fetch }) };
}

describe("createClient", () => {
  it("parses the harness list", async () => {
    const { client, fetch } = clientReturning(["baseline", "langgraph"]);
    await expect(client.listHarnesses()).resolves.toEqual(["baseline", "langgraph"]);
    expect(fetch).toHaveBeenCalledWith("http://api.test/harnesses", { cache: "no-store" });
  });

  it("rejects a response that does not match the schema", async () => {
    const { client } = clientReturning([{ harness: "baseline" }]);
    await expect(client.listHarnesses()).rejects.toThrow(/unexpected response from \/harnesses/);
  });

  it("rejects a leaderboard row with a missing field", async () => {
    const { client } = clientReturning([{ harness: "baseline", runs: 1 }]);
    await expect(client.leaderboard()).rejects.toBeInstanceOf(ApiError);
  });

  it("asks for the leaderboard by task", async () => {
    const row = {
      task_id: "calc-arithmetic",
      harness: "baseline",
      runs: 2,
      passed: 2,
      pass_rate: 1,
      p50_ms: 40,
      p95_ms: 55,
      mean_input_tokens: 120,
      mean_output_tokens: 12,
      mean_steps: 1,
    };
    const { client, fetch } = clientReturning([row]);
    await expect(client.leaderboardByTask()).resolves.toEqual([row]);
    expect(fetch).toHaveBeenCalledWith("http://api.test/leaderboard?by=task", {
      cache: "no-store",
    });
  });

  it("posts a run and parses the 202 RunView", async () => {
    const running = finishedRun({ status: "running", passed: null, trajectory: null });
    const { client, fetch } = clientReturning(running, 202);
    await expect(client.startRun({ harness: "baseline", task_id: "t" })).resolves.toEqual(running);
    const [url, init] = fetch.mock.calls[0]!;
    expect(url).toBe("http://api.test/runs");
    expect(init?.method).toBe("POST");
    expect(JSON.parse(String(init?.body))).toEqual({ harness: "baseline", task_id: "t" });
  });

  it("validates the request body before sending it", async () => {
    const { client, fetch } = clientReturning({});
    await expect(client.startRun({ harness: "b", task_id: "t", max_turns: 0 })).rejects.toThrow(
      /invalid run request/,
    );
    expect(fetch).not.toHaveBeenCalled();
  });

  it("surfaces the API's 422 detail", async () => {
    const { client } = clientReturning({ detail: "unknown harness: nope" }, 422);
    await expect(client.startRun({ harness: "nope", task_id: "t" })).rejects.toMatchObject({
      message: "unknown harness: nope",
      status: 422,
    });
  });

  it("joins FastAPI validation issues", async () => {
    const detail = [{ loc: ["body", "harness"], msg: "Field required", type: "missing" }];
    const { client } = clientReturning({ detail }, 422);
    await expect(client.listTasks()).rejects.toThrow("Field required");
  });

  it("returns null for an unknown run", async () => {
    const { client } = clientReturning({ detail: "no run x" }, 404);
    await expect(client.getRun("x")).resolves.toBeNull();
  });

  it("reports an unreachable API", async () => {
    const fetch = vi.fn<typeof globalThis.fetch>(async () => {
      throw new TypeError("fetch failed");
    });
    const client = createClient({ baseUrl: "http://api.test", fetch });
    await expect(client.listTasks()).rejects.toThrow("cannot reach the API at http://api.test");
  });
});

describe("resolveApiUrl", () => {
  it("defaults to localhost:8000", () => {
    expect(resolveApiUrl(undefined)).toBe("http://localhost:8000");
  });

  it("trims trailing slashes", () => {
    expect(resolveApiUrl("https://api.example.com/")).toBe("https://api.example.com");
  });

  it("rejects something that is not an http URL", () => {
    expect(() => resolveApiUrl("ftp://example.com")).toThrow(ApiError);
    expect(() => resolveApiUrl("localhost")).toThrow(ApiError);
  });
});

describe("runEventsUrl", () => {
  it("builds the stream URL", () => {
    expect(runEventsUrl("abc", "http://api.test")).toBe("http://api.test/runs/abc/events");
  });
});

describe("parseRunEvent", () => {
  it("parses each event type", () => {
    expect(parseRunEvent("started", '{"harness":"baseline","task_id":"t"}')).toEqual({
      type: "started",
      data: { harness: "baseline", task_id: "t" },
    });
    const step = { index: 0, name: "search", arguments: { q: "x" }, result: ["a"], error: null };
    expect(parseRunEvent("step", JSON.stringify(step))).toEqual({ type: "step", data: step });
    expect(parseRunEvent("finished", '{"passed":false}')).toEqual({
      type: "finished",
      data: { passed: false },
    });
    const run = finishedRun();
    expect(parseRunEvent("run", JSON.stringify(run))).toEqual({ type: "run", data: run });
  });

  it("rejects data that is not JSON", () => {
    expect(() => parseRunEvent("step", "not json")).toThrow(/not JSON/);
  });

  it("rejects a step without a name", () => {
    expect(() =>
      parseRunEvent("step", '{"index":0,"arguments":{},"result":null,"error":null}'),
    ).toThrow(/unexpected "step" event/);
  });

  it("rejects a finished event without a boolean", () => {
    expect(() => parseRunEvent("finished", '{"passed":"yes"}')).toThrow(ApiError);
  });

  it("rejects a run event with a bad trajectory", () => {
    const run = finishedRun();
    const bad = { ...run, trajectory: { ...run.trajectory, steps: "none" } };
    expect(() => parseRunEvent("run", JSON.stringify(bad))).toThrow(/unexpected "run" event/);
  });
});
