import * as demo from "./browserDemo";
export const browserDemo = import.meta.env.MODE === "pages";
import type { ApiError, RepairResponse, ScenarioResponse } from "./types";

const key = "run-of-show-session";
function liveFetch(url: string, options: RequestInit = {}) {
  let id = sessionStorage.getItem(key);
  if (!id) {
    id = Array.from(crypto.getRandomValues(new Uint8Array(16)), n => n.toString(16).padStart(2, "0")).join("");
    sessionStorage.setItem(key, id);
  }
  const headers = new Headers(options.headers);
  headers.set("X-Demo-Session", id);
  return fetch(url, { ...options, headers, cache: "no-store" });
}

async function read<T>(response: Response): Promise<T> {
  const body = await response.json();
  if (!response.ok) {
    const error = body as ApiError;
    throw new Error(error.message || (typeof body.detail === "string" && body.detail) || `Request failed (${response.status})`);
  }
  return body as T;
}

export function fetchScenarios(): Promise<{ id: string; name: string }[]> {
  if (browserDemo) return demo.catalog();
  return liveFetch("/api/scenarios").then((response) => read(response));
}

export function fetchScenario(id: string): Promise<ScenarioResponse> {
  if (browserDemo) return demo.scenario(id);
  return liveFetch(`/api/scenario?id=${encodeURIComponent(id)}`).then((response) => read(response));
}

export function requestRepair(input: {
  version_id: string;
  scenario_id: string;
  closure: ScenarioResponse["scenario"]["closure"];
  time_limit_seconds?: number;
}): Promise<RepairResponse> {
  if (browserDemo) return demo.repair(input.scenario_id, input.version_id);
  return liveFetch("/api/repairs", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ...input, time_limit_seconds: input.time_limit_seconds ?? 2 }),
  }).then((response) => read(response));
}

export function publishRepair(repairId: string, baseVersionId: string): Promise<{ version: ScenarioResponse["published_version"] }> {
  if (browserDemo) return demo.publish(repairId, baseVersionId);
  return liveFetch("/api/versions", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ repair_id: repairId, base_version_id: baseVersionId }),
  }).then((response) => read(response));
}

export function resetScenario(scenarioId: string): Promise<ScenarioResponse> {
  if (browserDemo) return demo.scenario(scenarioId, true);
  return liveFetch("/api/scenario/reset", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ scenario_id: scenarioId }),
  }).then((response) => read(response));
}
