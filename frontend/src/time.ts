function parts(slot: number, slotMinutes: number, dayStart: string): { hm: string; suffix: string } {
  const [hours, minutes] = dayStart.split(":").map(Number);
  const total = hours * 60 + minutes + slot * slotMinutes;
  const clockHour = Math.floor(total / 60);
  const clockMinute = total % 60;
  const suffix = clockHour >= 12 ? "p.m." : "a.m.";
  const hour12 = clockHour % 12 || 12;
  return { hm: `${hour12}:${clockMinute.toString().padStart(2, "0")}`, suffix };
}

export function slotLabel(slot: number, slotMinutes: number, dayStart = "09:00"): string {
  const { hm, suffix } = parts(slot, slotMinutes, dayStart);
  return `${hm} ${suffix}`;
}

export function rangeLabel(start: number, end: number, slotMinutes: number, dayStart = "09:00"): string {
  const left = parts(start, slotMinutes, dayStart);
  const right = parts(end, slotMinutes, dayStart);
  if (left.suffix === right.suffix) return `${left.hm}–${right.hm} ${left.suffix}`;
  return `${left.hm} ${left.suffix}–${right.hm} ${right.suffix}`;
}

export function shiftLabel(slots: number, slotMinutes: number): string {
  const minutes = Math.abs(slots) * slotMinutes;
  const hours = Math.floor(minutes / 60);
  const mins = minutes % 60;
  const sign = slots > 0 ? "+" : slots < 0 ? "−" : "";
  const body = hours && mins ? `${hours}h${mins.toString().padStart(2, "0")}` : hours ? `${hours}h` : `${mins}m`;
  return `${sign}${body}`;
}
