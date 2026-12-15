export type Room = {
  id: string;
  name: string;
  capacity: number;
  features: string[];
};

export type Speaker = {
  id: string;
  name: string;
  availability: { start_slot: number; end_slot: number }[];
};

export type Session = {
  id: string;
  title: string;
  speaker_ids: string[];
  duration_slots: number;
  attendees: number;
  required_features: string[];
  original_room_id: string | null;
  original_start_slot: number | null;
};

export type Closure = {
  room_id: string;
  start_slot: number;
  end_slot: number;
};

export type Scenario = {
  id: string;
  name: string;
  seed: number;
  slot_minutes: number;
  day_start_label: string;
  day_start_slot: number;
  day_end_slot: number;
  cutoff_slot: number;
  rooms: Room[];
  speakers: Speaker[];
  sessions: Session[];
  closure: Closure | null;
  notes: string;
  parameters: Record<string, unknown>;
};

export type Assignment = {
  session_id: string;
  room_id: string;
  start_slot: number;
};

export type Violation = {
  code: string;
  message: string;
  session_id: string | null;
  room_id: string | null;
  other_session_id: string | null;
  feature: string | null;
  start_slot: number | null;
};

export type AlternatePlacement = {
  session_id: string;
  room_id: string;
  start_slot: number;
  label: "chosen_assignment" | "constraint_violation" | "candidate_considered";
  violations: Violation[];
  facts: string[];
};

export type SessionChange = {
  session_id: string;
  original: Assignment | null;
  repaired: Assignment | null;
  room_changed: boolean;
  start_changed: boolean;
  time_displacement_slots: number | null;
  unplaced: boolean;
  alternates: AlternatePlacement[];
  other_violation_counts: { code: string; count: number }[];
  other_candidate_count: number;
};

export type LockedConflict = {
  session_id: string;
  room_id: string;
  start_slot: number;
  end_slot: number;
  closure_start_slot: number;
  closure_end_slot: number;
  message: string;
};

export type Summary = {
  sessions_placed: number;
  sessions_unplaced: number;
  assignments_changed: number;
  room_changes: number;
  time_changes: number;
  total_time_displacement_slots: number;
  locked_conflicts: number;
};

export type StageReport = {
  name: string;
  status: "optimal" | "feasible" | "infeasible" | "unknown";
  value: number | null;
  limit_seconds: number;
  elapsed_ms: number;
};

export type RepairResponse = {
  repair_id: string;
  base_version_id: string;
  scenario_id: string;
  status: "optimal" | "feasible" | "infeasible" | "unknown";
  proven_optimal: boolean;
  stages: StageReport[];
  assignments: Assignment[];
  changes: SessionChange[];
  unplaced_session_ids: string[];
  locked_conflicts: LockedConflict[];
  hard_violations: Violation[];
  summary: Summary;
  elapsed_ms: number;
  seed: number;
  parameters: Record<string, unknown>;
};

export type ScheduleVersion = {
  id: string;
  scenario_id: string;
  number: number;
  kind: "original" | "repair";
  parent_id: string | null;
  base_version_id: string | null;
  assignments: Assignment[];
  unplaced_session_ids: string[];
  published: boolean;
  label: string;
};

export type ScenarioResponse = {
  scenario: Scenario;
  published_version: ScheduleVersion;
  versions: ScheduleVersion[];
};

export type ApiError = {
  error: string;
  message: string;
  base_version_id?: string | null;
  current_version_id?: string | null;
};
