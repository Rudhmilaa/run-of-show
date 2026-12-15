import type { RepairResponse, Scenario, SessionChange } from "../types";
import { rangeLabel, slotLabel } from "../time";

const LABEL_COPY = {
  chosen_assignment: "Chosen assignment",
  candidate_considered: "Candidate considered",
  constraint_violation: "Constraint violation",
} as const;

export function SessionDetail({
  scenario,
  sessionId,
  change,
  repair,
}: {
  scenario: Scenario;
  sessionId: string | null;
  change: SessionChange | undefined;
  repair: RepairResponse | null;
}) {
  const session = scenario.sessions.find((item) => item.id === sessionId);
  if (!session) {
    return (
      <section className="detail" aria-label="Session">
        <h2>Session</h2>
        <p className="quiet">Select a session to see its published seat and any checked alternatives.</p>
      </section>
    );
  }
  const rooms = new Map(scenario.rooms.map((room) => [room.id, room.name]));
  const speakers = session.speaker_ids
    .map((id) => scenario.speakers.find((speaker) => speaker.id === id)?.name ?? id)
    .join(", ");
  const published =
    session.original_room_id && session.original_start_slot != null
      ? `${rooms.get(session.original_room_id) ?? session.original_room_id}, ${rangeLabel(
          session.original_start_slot,
          session.original_start_slot + session.duration_slots,
          scenario.slot_minutes,
          scenario.day_start_label,
        )}`
      : "Not in the published schedule";
  const repaired = change?.repaired
    ? `${rooms.get(change.repaired.room_id) ?? change.repaired.room_id}, ${rangeLabel(
        change.repaired.start_slot,
        change.repaired.start_slot + session.duration_slots,
        scenario.slot_minutes,
        scenario.day_start_label,
      )}`
    : change?.unplaced
      ? "Unplaced"
      : repair
        ? "Kept"
        : "Not repaired yet";

  return (
    <section className="detail" aria-label={session.title}>
      <h2>{session.title}</h2>
      <p className="meta">
        {speakers} · {session.attendees} attendees · {session.required_features.join(", ") || "no required features"}
      </p>
      <dl>
        <div>
          <dt>Published</dt>
          <dd>{published}</dd>
        </div>
        <div>
          <dt>Repair</dt>
          <dd>{repaired}</dd>
        </div>
      </dl>
      {repair?.locked_conflicts.find((conflict) => conflict.session_id === session.id) && (
        <p className="callout">{repair.locked_conflicts.find((conflict) => conflict.session_id === session.id)?.message}</p>
      )}
      {!change && repair && <p>This published assignment was kept.</p>}
      {change && change.alternates.length === 0 && change.unplaced && (
        <p>No checked placement satisfied the hard constraints.</p>
      )}
      {change && change.alternates.length > 0 && (
        <ol className="alternates">
          {change.alternates.map((alternate) => (
            <li key={`${alternate.label}-${alternate.room_id}-${alternate.start_slot}`}>
              <p className="alt-label">
                <span className="stamp">{LABEL_COPY[alternate.label]}</span>
                <span>
                  {rooms.get(alternate.room_id) ?? alternate.room_id},{" "}
                  {rangeLabel(
                    alternate.start_slot,
                    alternate.start_slot + session.duration_slots,
                    scenario.slot_minutes,
                    scenario.day_start_label,
                  )}
                </span>
              </p>
              {alternate.facts.map((fact) => (
                <p key={fact}>{fact}</p>
              ))}
            </li>
          ))}
        </ol>
      )}
      {change && change.other_candidate_count > 0 && (
        <p>
          {change.other_candidate_count} other feasible{" "}
          {change.other_candidate_count === 1 ? "placement was" : "placements were"} checked and{" "}
          {change.other_candidate_count === 1 ? "is" : "are"} not listed.
        </p>
      )}
      {change && change.other_violation_counts.length > 0 && (
        <p>
          Other checked slots:{" "}
          {change.other_violation_counts.map((tally) => `${tally.code.replaceAll("_", " ")} × ${tally.count}`).join(", ")}.
        </p>
      )}
      {!repair && (
        <p className="quiet">
          Cutoff {slotLabel(scenario.cutoff_slot, scenario.slot_minutes, scenario.day_start_label)}. Sessions that already
          started stay in place.
        </p>
      )}
    </section>
  );
}
