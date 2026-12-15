import type { ApiError, RepairResponse, ScenarioResponse } from "./types";

async function read<T>(response: Response): Promise<T> {
  const body = await response.json();
  if (!response.ok) {
    const error = body as ApiError;
    throw new Error(error.message || `Request failed (${response.status})`);
  }
  return body as T;
}

export function fetchScenarios(): Promise<{ id: string; name: string }[]> {
  return fetch("/api/scenarios").then((response) => read(response));
}

export function fetchScenario(id: string): Promise<ScenarioResponse> {
  return fetch(`/api/scenario?id=${encodeURIComponent(id)}`).then((response) => read(response));
}

export function requestRepair(input: {
  version_id: string;
  scenario_id: string;
  closure: ScenarioResponse["scenario"]["closure"];
  time_limit_seconds?: number;
}): Promise<RepairResponse> {
  return fetch("/api/repairs", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ...input, time_limit_seconds: input.time_limit_seconds ?? 2 }),
  }).then((response) => read(response));
}

export function publishRepair(repairId: string, baseVersionId: string): Promise<{ version: ScenarioResponse["published_version"] }> {
  return fetch("/api/versions", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ repair_id: repairId, base_version_id: baseVersionId }),
  }).then((response) => read(response));
}

export function resetScenario(scenarioId: string): Promise<ScenarioResponse> {
  return fetch("/api/scenario/reset", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ scenario_id: scenarioId }),
  }).then((response) => read(response));
}
