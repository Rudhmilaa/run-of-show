import type { RepairResponse } from "../types";

function count(value: number, singular: string, plural = `${singular}s`): string {
  return `${value} ${value === 1 ? singular : plural}`;
}

export function statusLabel(repair: RepairResponse): string {
  if (repair.hard_violations.length > 0) return "Hard-constraint violations";
  if (repair.proven_optimal) return "Proven optimum";
  if (repair.status === "optimal" || repair.status === "feasible") return "Feasible repair";
  if (repair.status === "infeasible") return "Infeasible";
  return "Unknown";
}

export function SummaryBar({ repair }: { repair: RepairResponse }) {
  const summary = repair.summary;
  return (
    <section className="summary" aria-label="Repair summary">
      <p className="status">
        <span className="stamp">{statusLabel(repair)}</span>
        <span>{repair.elapsed_ms} ms</span>
      </p>
      <ul>
        <li>{count(summary.assignments_changed, "session moved", "sessions moved")}</li>
        <li>{count(summary.room_changes, "room change")}</li>
        <li>{count(summary.time_changes, "time change")}</li>
        <li>{count(summary.sessions_unplaced, "unplaced", "unplaced")}</li>
      </ul>
      <details>
        <summary>Solver stages</summary>
        <ol>
          {repair.stages.map((stage) => (
            <li key={stage.name}>
              {stage.name}: {stage.status}
              {stage.value !== null ? `, value ${stage.value}` : ""}, {stage.elapsed_ms} ms, limit {stage.limit_seconds}s
            </li>
          ))}
        </ol>
      </details>
    </section>
  );
}
