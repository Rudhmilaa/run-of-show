import type { RepairResponse, ScenarioResponse, ScheduleVersion } from "./types";

type Result = {
  initial: ScenarioResponse;
  repair: RepairResponse;
  published: { version: ScheduleVersion };
  stale: string;
};
type Data = { catalog: { id: string; name: string }[]; results: Record<string, Result> };

let data: Promise<Data> | undefined;
const published = new Set<string>();

async function load() {
  data ??= fetch(import.meta.env.BASE_URL + "demo.json").then(response => {
    if (!response.ok) throw new Error("Could not load the demo. Reload to try again.");
    return response.json() as Promise<Data>;
  });
  return data;
}

export async function catalog() {
  return (await load()).catalog;
}

export async function scenario(id: string, reset = false) {
  const result = (await load()).results[id];
  if (reset) published.delete(id);
  if (!published.has(id)) return result.initial;
  const version = result.published.version;
  return { ...result.initial, published_version: version, versions: [...result.initial.versions, version] };
}

export async function repair(id: string, version: string) {
  const result = (await load()).results[id];
  if (published.has(id) || result.repair.base_version_id !== version) {
    throw new Error("Reset the demo before closing the room again.");
  }
  return result.repair;
}

export async function publish(repairId: string, base: string) {
  const result = Object.values((await load()).results).find(r => r.repair.repair_id === repairId);
  if (!result) throw new Error("Unknown repair.");
  const id = result.repair.scenario_id;
  if (published.has(id) || result.repair.base_version_id !== base) throw new Error(result.stale);
  published.add(id);
  return result.published;
}
