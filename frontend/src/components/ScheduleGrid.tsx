import type { RefObject } from "react";
import type { Assignment, RepairResponse, Scenario, SessionChange } from "../types";
import { slotLabel, shiftLabel } from "../time";

const ROW = 26;

type Side = "published" | "repair";

type Props = {
  title: string;
  scenario: Scenario;
  assignments: Assignment[];
  changes: SessionChange[];
  conflicts: RepairResponse["locked_conflicts"];
  selectedId: string | null;
  onSelect: (sessionId: string) => void;
  showClosure: boolean;
  side: Side;
  scrollRef?: RefObject<HTMLDivElement>;
  onScroll?: () => void;
};

function stampsFor(
  sessionId: string,
  scenario: Scenario,
  change: SessionChange | undefined,
  side: Side,
  conflict: boolean,
): string[] {
  const session = scenario.sessions.find((item) => item.id === sessionId);
  const stamps: string[] = [];
  const locked = session?.original_start_slot != null && session.original_start_slot < scenario.cutoff_slot;
  if (locked) stamps.push("IN PROGRESS");
  if (conflict) stamps.push("CONFLICT");
  if (!change) return stamps;
  if (side === "published") {
    stamps.push(change.unplaced ? "UNPLACED" : "MOVES");
    return stamps;
  }
  if (change.unplaced) return ["UNPLACED"];
  if (change.room_changed) stamps.push("ROOM");
  if (change.start_changed && change.original && change.repaired) {
    const delta = change.repaired.start_slot - change.original.start_slot;
    stamps.push(`TIME ${shiftLabel(delta, scenario.slot_minutes)}`);
  }
  return stamps;
}

export function ScheduleGrid({
  title,
  scenario,
  assignments,
  changes,
  conflicts,
  selectedId,
  onSelect,
  showClosure,
  side,
  scrollRef,
  onScroll,
}: Props) {
  const bySession = new Map(scenario.sessions.map((session) => [session.id, session]));
  const changeById = new Map(changes.map((change) => [change.session_id, change]));
  const conflictIds = new Set(conflicts.map((conflict) => conflict.session_id));
  const slots = scenario.day_end_slot - scenario.day_start_slot;
  const closure = scenario.closure;

  return (
    <section className="grid-panel" aria-label={title}>
      <h2>{title}</h2>
      <div className="board" ref={scrollRef} onScroll={onScroll}>
        <div
          className="sheet"
          style={{ gridTemplateColumns: `108px repeat(${scenario.rooms.length}, minmax(148px, 1fr))` }}
        >
          <div className="corner">Time</div>
          {scenario.rooms.map((room) => (
            <div className="room-name" key={room.id}>
              <strong>{room.name}</strong>
              <span>
                {room.capacity} seats · {room.features.join(", ")}
              </span>
              {showClosure && closure?.room_id === room.id && <span className="stamp">CLOSED</span>}
            </div>
          ))}
          <div className="gutter" style={{ height: slots * ROW }}>
            {Array.from({ length: slots }, (_, index) => {
              const slot = scenario.day_start_slot + index;
              const hour = slot % (60 / scenario.slot_minutes) === 0;
              return (
                <div className={hour ? "tick hour" : "tick"} key={slot} style={{ height: ROW }}>
                  {hour ? slotLabel(slot, scenario.slot_minutes, scenario.day_start_label) : ""}
                </div>
              );
            })}
          </div>
          {scenario.rooms.map((room) => {
            const blocks = assignments.filter((assignment) => assignment.room_id === room.id);
            const closed =
              showClosure &&
              closure &&
              closure.room_id === room.id &&
              closure.end_slot > closure.start_slot;
            return (
              <div className="track" key={room.id} style={{ height: slots * ROW }}>
                {Array.from({ length: slots }, (_, index) => (
                  <div
                    className={(scenario.day_start_slot + index) % (60 / scenario.slot_minutes) === 0 ? "line hour" : "line"}
                    key={index}
                    style={{ top: index * ROW }}
                  />
                ))}
                {closed && closure && (
                  <div
                    className="closed"
                    style={{
                      top: (closure.start_slot - scenario.day_start_slot) * ROW,
                      height: (closure.end_slot - closure.start_slot) * ROW,
                    }}
                  >
                    CLOSED
                  </div>
                )}
                {blocks.map((assignment) => {
                  const session = bySession.get(assignment.session_id);
                  if (!session) return null;
                  const change = changeById.get(session.id);
                  const labels = stampsFor(session.id, scenario, change, side, conflictIds.has(session.id));
                  const changed = Boolean(change);
                  return (
                    <button
                      key={session.id}
                      type="button"
                      className={[
                        "block",
                        changed ? "changed" : "",
                        labels.includes("IN PROGRESS") ? "locked" : "",
                        selectedId === session.id ? "selected" : "",
                      ]
                        .filter(Boolean)
                        .join(" ")}
                      style={{
                        top: (assignment.start_slot - scenario.day_start_slot) * ROW,
                        height: session.duration_slots * ROW - 3,
                      }}
                      aria-pressed={selectedId === session.id}
                      onClick={() => onSelect(session.id)}
                    >
                      {labels.length > 0 && (
                        <span className="stamps">
                          {labels.map((label) => (
                            <span className="stamp" key={label}>
                              {label}
                            </span>
                          ))}
                        </span>
                      )}
                      <span className="block-title">{session.title}</span>
                    </button>
                  );
                })}
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
