import { describe, expect, it } from "vitest";
import { parseAsk } from "./ask";
import { bookSnapshot, guideForQuestion, isBookSearch, platformFallback } from "./copilot";
import type { ParkRow } from "./types";

const park = {
  id: "1",
  name: "Saguaro",
  loan_id: "loan",
  loan_status: "active",
  maturity_date: "2027-09-01",
  maturity_basis: "reported",
} as ParkRow;

describe("platform copilot", () => {
  it("treats a filter sentence as a book search", () => {
    expect(isBookSearch("banks in Tucson due in 12 months")).toBe(true);
  });

  it("does not search the leftover words of a question", () => {
    const raw = "what is the refinance gap";
    expect(isBookSearch(raw)).toBe(false);
    const reply = platformFallback(raw, parseAsk(raw), [park]);
    expect(reply).toContain("Parks in this pull: 1");
    expect(reply).not.toContain("name contains");
    expect(guideForQuestion(raw)).toBeNull();
  });

  it("opens the prospects guide for a filter question", () => {
    expect(guideForQuestion("how do I filter prospects")?.route).toBe("/");
  });

  it("refuses mail and counts the pull", () => {
    expect(platformFallback("send an email", parseAsk("send an email"), [])).toMatch(/does not send mail/i);
    expect(bookSnapshot([park])).toMatchObject({ parks: 1, with_a_loan_row: 1, date_from_a_document_or_report: 1 });
  });
});
