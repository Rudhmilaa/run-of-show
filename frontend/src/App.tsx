import { useEffect, useRef, useState } from "react";
import { browserDemo, fetchScenario, fetchScenarios, publishRepair, requestRepair, resetScenario } from "./api";
import { ChangeList } from "./components/ChangeList";
import { ScheduleGrid } from "./components/ScheduleGrid";
import { SessionDetail } from "./components/SessionDetail";
import { SummaryBar } from "./components/SummaryBar";
import { rangeLabel } from "./time";
import type { RepairResponse, ScenarioResponse, ScheduleVersion } from "./types";

export function App() {
  const [catalog, setCatalog] = useState<{ id: string; name: string }[]>([]);
  const [scenarioId, setScenarioId] = useState("northline");
  const [data, setData] = useState<ScenarioResponse | null>(null);
  const [head, setHead] = useState<ScheduleVersion | null>(null);
  const [repair, setRepair] = useState<RepairResponse | null>(null);
  const [baseAssignments, setBaseAssignments] = useState<ScenarioResponse["published_version"]["assignments"] | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState<"repair" | "publish" | "reset" | null>(null);
  const leftRef = useRef<HTMLDivElement>(null);
  const rightRef = useRef<HTMLDivElement>(null);
  const scrolling = useRef(false);

  useEffect(() => {
    fetchScenarios().then(setCatalog).catch((err: Error) => setError(err.message));
  }, []);

  useEffect(() => {
    let cancelled = false;
    setData(null);
    setHead(null);
    setRepair(null);
    setBaseAssignments(null);
    setSelectedId(null);
    setNotice(null);
    setError(null);
    fetchScenario(scenarioId)
      .then((body) => {
        if (cancelled) return;
        setData(body);
        setHead(body.published_version);
      })
      .catch((err: Error) => {
        if (!cancelled) setError(err.message);
      });
    return () => {
      cancelled = true;
    };
  }, [scenarioId]);

  function syncScroll(source: HTMLDivElement, target: HTMLDivElement | null) {
    if (!target || scrolling.current) return;
    scrolling.current = true;
    target.scrollTop = source.scrollTop;
    target.scrollLeft = source.scrollLeft;
    scrolling.current = false;
  }

  async function closeRoom() {
    if (!data?.scenario.closure || !head) return;
    setBusy("repair");
    setError(null);
    setNotice(null);
    try {
      const next = await requestRepair({
        version_id: head.id,
        scenario_id: data.scenario.id,
        closure: data.scenario.closure,
      });
      setBaseAssignments(head.assignments);
      setRepair(next);
      setSelectedId(next.changes[0]?.session_id ?? null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "The repair failed.");
    } finally {
      setBusy(null);
    }
  }

  async function publish(checkStale = false) {
    if (!repair || !head || busy || (checkStale ? !alreadyPublished : !canPublish)) return;
    setBusy("publish");
    setError(null);
    try {
      const result = await publishRepair(repair.repair_id, repair.base_version_id);
      setHead(result.version);
      setNotice(`Published as v${result.version.number}.`);
    } catch (err) {
      setNotice(null);
      setError(err instanceof Error ? err.message : "Publish failed.");
    } finally {
      setBusy(null);
    }
  }

  async function reset() {
    setBusy("reset");
    setError(null);
    setNotice(null);
    try {
      const body = await resetScenario(scenarioId);
      setData(body);
      setHead(body.published_version);
      setRepair(null);
      setBaseAssignments(null);
      setSelectedId(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Reset failed.");
    } finally {
      setBusy(null);
    }
  }

  const scenario = data?.scenario;
  const closure = scenario?.closure;
  const closureRoom = scenario?.rooms.find((room) => room.id === closure?.room_id);
  const closeLabel =
    scenario && closure
      ? `Close ${closureRoom?.name ?? closure.room_id}, ${rangeLabel(
          closure.start_slot,
          closure.end_slot,
          scenario.slot_minutes,
          scenario.day_start_label,
        )}`
      : "Close room";
  const alreadyPublished = Boolean(repair && head && repair.base_version_id !== head.id);
  const canPublish =
    repair !== null &&
    repair.base_version_id === head?.id &&
    (repair.status === "optimal" || repair.status === "feasible") &&
    repair.hard_violations.length === 0;
  const changes = repair?.changes ?? [];
  const selectedChange = changes.find((change) => change.session_id === selectedId);

  return (
    <div className="app">
      <header className="top">
        <div>
          <p className="kicker">Run of Show</p>
          {browserDemo && <p className="notes">Interactive demo · CP-SAT repairs were computed at build time. Publishing affects only this tab. Reset to try again.</p>}
          <h1>{scenario?.name ?? "Loading the schedule"}</h1>
          {scenario && <p className="notes">{scenario.notes}</p>}
        </div>
        <div className="actions">
          <label>
            Scenario
            <select disabled={busy !== null} value={scenarioId} onChange={(event) => setScenarioId(event.target.value)}>
              {catalog.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.name}
                </option>
              ))}
            </select>
          </label>
          {head && <p className="version">Published v{head.number}</p>}
          <button type="button" onClick={closeRoom} disabled={!scenario || !head || busy !== null || (browserDemo && head.number > 1)}>
            {busy === "repair" ? "Repairing…" : closeLabel}
          </button>
          <button type="button" onClick={() => publish()} disabled={!canPublish || busy !== null}>
            {busy === "publish" ? "Publishing…" : "Publish schedule"}
          </button>
          {alreadyPublished && (
            <button type="button" className="ghost" onClick={() => publish(true)} disabled={busy !== null}>
              Test stale publish
            </button>
          )}
          <button type="button" className="ghost" onClick={reset} disabled={busy !== null}>
            {busy === "reset" ? "Resetting…" : "Reset demo"}
          </button>
        </div>
      </header>

      {error && (
        <p className="banner error" role="alert">
          {error}
        </p>
      )}
      {notice && (
        <p className="banner ok" role="status">
          {notice}
        </p>
      )}
      {repair && repair.locked_conflicts.length > 0 && (
        <div className="banner operator" role="status">
          {repair.locked_conflicts.map((conflict) => (
            <p key={conflict.session_id}>{conflict.message}</p>
          ))}
        </div>
      )}
      {repair && <SummaryBar repair={repair} />}

      {scenario && head && (
        <div className={repair ? "compare" : "single"}>
          <ScheduleGrid
            title={repair ? "Original schedule" : `Published v${head.number}`}
            scenario={scenario}
            assignments={baseAssignments ?? head.assignments}
            changes={changes}
            conflicts={repair?.locked_conflicts ?? []}
            selectedId={selectedId}
            onSelect={setSelectedId}
            showClosure={repair !== null}
            side="published"
            scrollRef={leftRef}
            onScroll={() => leftRef.current && syncScroll(leftRef.current, rightRef.current)}
          />
          {repair && (
            <ScheduleGrid
              title={repair.base_version_id === head.id ? "Repaired preview" : "Published repair"}
              scenario={scenario}
              assignments={repair.assignments}
              changes={changes}
              conflicts={repair.locked_conflicts}
              selectedId={selectedId}
              onSelect={setSelectedId}
              showClosure
              side="repair"
              scrollRef={rightRef}
              onScroll={() => rightRef.current && syncScroll(rightRef.current, leftRef.current)}
            />
          )}
        </div>
      )}

      {repair && repair.unplaced_session_ids.length > 0 && scenario && (
        <section className="unplaced" aria-label="Unplaced sessions">
          <h2>Could not place</h2>
          <ul>
            {repair.unplaced_session_ids.map((sessionId) => {
              const title = scenario.sessions.find((session) => session.id === sessionId)?.title ?? sessionId;
              return (
                <li key={sessionId}>
                  <button type="button" onClick={() => setSelectedId(sessionId)}>
                    <span className="stamp">UNPLACED</span> {title}
                  </button>
                </li>
              );
            })}
          </ul>
        </section>
      )}

      {scenario && (
        <div className="lower">
          <ChangeList scenario={scenario} changes={changes} selectedId={selectedId} onSelect={setSelectedId} />
          <SessionDetail scenario={scenario} sessionId={selectedId} change={selectedChange} repair={repair} />
        </div>
      )}
    </div>
  );
}
