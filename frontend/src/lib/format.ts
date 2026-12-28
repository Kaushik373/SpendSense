/** Display helpers. Formatting happens only at the edges (UI), never in stored data. */

const istDateTime = new Intl.DateTimeFormat("en-IN", {
  timeZone: "Asia/Kolkata",
  dateStyle: "medium",
  timeStyle: "medium",
});

/** "2026-12-28T12:23:05Z" -> "28 Dec 2026, 5:53:05 pm" (IST). */
export function formatIstDateTime(iso: string): string {
  return istDateTime.format(new Date(iso));
}
