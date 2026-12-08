import { parseAsk, type AskParse } from "./ask";
import { monthsFromNow } from "./format";
import { GUIDES } from "./guides";
import type { ParkRow } from "./types";

const QUESTION = /\b(what|why|how|explain|where|when|who|which|does|can|should)\b/i;

export function asksAQuestion(raw: string) {
  return QUESTION.test(raw);
}

function nameOnly(parsed: AskParse) {
  return parsed.intent === "search" && parsed.understood.length > 0 && parsed.understood.every((item) => item.startsWith("name contains"));
}

/** A sentence that should narrow the book. A question made of leftover words is not one. */
export function isBookSearch(raw: string, parsed: AskParse = parseAsk(raw)) {
  if (parsed.intent !== "search") return false;
  if (nameOnly(parsed) && asksAQuestion(raw)) return false;
  return parsed.understood.length > 0;
}

export function bookSnapshot(rows: ParkRow[]) {
  let due = 0;
  let documented = 0;
  let foreclosure = 0;
  let withLoan = 0;
  for (const park of rows) {
    const months = monthsFromNow(park.maturity_date);
    if (months != null && months >= 0 && months <= 12) due += 1;
    if (park.maturity_basis === "reported" || park.maturity_basis === "document") documented += 1;
    if (park.loan_status === "foreclosure") foreclosure += 1;
    if (park.loan_id) withLoan += 1;
  }
  return {
    pull: "Arizona parks on the desk, the first 2,000 by score",
    parks: rows.length,
    with_a_loan_row: withLoan,
    due_within_12_months: due,
    date_from_a_document_or_report: documented,
    foreclosure_notices: foreclosure,
  };
}

const GUIDE_STOP = new Set("what this that with from your have does desk park parks loan loans about when where which should them they will just like into over also some more than then work".split(" "));

export function guideForQuestion(raw: string) {
  const words = raw.toLowerCase().split(/\W+/).filter((word) => word.length > 3 && !GUIDE_STOP.has(word));
  return GUIDES.find((guide) => {
    const blob = `${guide.title} ${guide.purpose} ${guide.route}`.toLowerCase();
    return words.some((word) => blob.includes(word));
  }) ?? null;
}

/** Plain answer when the model is unavailable. A book search returns null so the caller lists parks. */
export function platformFallback(raw: string, parsed: AskParse, rows: ParkRow[]) {
  const snap = bookSnapshot(rows);
  const counts = `Parks in this pull: ${snap.parks}. With a loan row: ${snap.with_a_loan_row}. Due within 12 months: ${snap.due_within_12_months}. Date from a document or a report: ${snap.date_from_a_document_or_report}. Foreclosure notices: ${snap.foreclosure_notices}.`;
  if (parsed.intent === "cannot") return parsed.reply;
  if (isBookSearch(raw, parsed)) return null;
  const guide = guideForQuestion(raw);
  const lead = parsed.intent === "howto"
    ? parsed.reply
    : guide
      ? `${guide.title}. ${guide.purpose} ${guide.steps.join(" ")}`
      : "This box answers from the parks loaded on the desk and from the page guides. It does not invent a park, a date, or a dollar.";
  return `${lead}\n\n${counts}\n\nOpen a park page to verify a figure. This desk does not send mail.`;
}
