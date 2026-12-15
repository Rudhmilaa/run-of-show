import type { Scenario, SessionChange } from "../types";
import { shiftLabel } from "../time";

export function ChangeList({
  scenario,
  changes,
  selectedId,
  onSelect,
}: {
  scenario: Scenario;
  changes: SessionChange[];
  selectedId: string | null;
  onSelect: (sessionId: string) => void;
}) {
  const titles = new Map(scenario.sessions.map((session) => [session.id, session.title]));
  return (
    <section className="changes" aria-label="Changes">
      <h2>Changes</h2>
      {changes.length === 0 ? (
        <p className="quiet">No published assignments changed.</p>
      ) : (
        <ul>
          {changes.map((change) => {
            const bits: string[] = [];
            if (change.unplaced) bits.push("UNPLACED");
            if (change.room_changed) bits.push("ROOM");
            if (change.start_changed && change.original && change.repaired) {
              bits.push(`TIME ${shiftLabel(change.repaired.start_slot - change.original.start_slot, scenario.slot_minutes)}`);
            }
            return (
              <li key={change.session_id}>
                <button
                  type="button"
                  className={selectedId === change.session_id ? "selected" : ""}
                  aria-pressed={selectedId === change.session_id}
                  onClick={() => onSelect(change.session_id)}
                >
                  <span>{titles.get(change.session_id) ?? change.session_id}</span>
                  <span className="stamps">
                    {bits.map((bit) => (
                      <span className="stamp" key={bit}>
                        {bit}
                      </span>
                    ))}
                  </span>
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
