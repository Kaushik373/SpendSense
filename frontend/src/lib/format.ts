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

const indianGrouping = new Intl.NumberFormat("en-IN"); // 1234567 -> "12,34,567"

/**
 * Integer paise -> "₹1,23,456.78" (or "-₹250.00").
 * Works on whole numbers only (rupees and leftover paise separately), so no float rounding,
 * matching format_inr() in backend/app/services/money.py.
 */
export function formatInr(paise: number): string {
  const sign = paise < 0 ? "-" : "";
  const abs = Math.abs(paise);
  const rupees = Math.floor(abs / 100);
  const rest = String(abs % 100).padStart(2, "0");
  return `${sign}₹${indianGrouping.format(rupees)}.${rest}`;
}

/** Paise -> plain rupee text for a form field: -25050 -> "250.50". */
export function paiseToInput(paise: number): string {
  const abs = Math.abs(paise);
  return `${Math.floor(abs / 100)}.${String(abs % 100).padStart(2, "0")}`;
}

const shortDate = new Intl.DateTimeFormat("en-IN", {
  day: "numeric",
  month: "short",
  year: "numeric",
  timeZone: "UTC", // the date has no time part; UTC avoids shifting it by a day
});

/** "2026-12-29" -> "29 Dec 2026". */
export function formatDate(isoDate: string): string {
  return shortDate.format(new Date(`${isoDate}T00:00:00Z`));
}

/** Today's date in India as "YYYY-MM-DD" (for date inputs). */
export function todayIst(): string {
  return new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Kolkata" }).format(new Date());
}
