import Anthropic from "@anthropic-ai/sdk";
import { NextResponse } from "next/server";
import { parseAsk } from "@/lib/ask";
import { bookSnapshot, guideForQuestion, isBookSearch, platformFallback } from "@/lib/copilot";
import { COPILOT_DOES_NOT_HAVE, COPILOT_KNOWLEDGE, FABRICATION_RULE } from "@/lib/copilot-knowledge";
import { callLine, shownPressure } from "@/lib/brief";
import { monthYear } from "@/lib/format";
import { GUIDES } from "@/lib/guides";
import { applyProspectFilters, narrowProspects } from "@/lib/prospects";
import { supabaseServer } from "@/lib/supabase/server";
import { BASIS_LABEL, type ParkRow } from "@/lib/types";

function fallback(rows: ParkRow[], intro: string) {
  if (!rows.length) return `${intro} Nothing on the desk matches.`;
  const lines = rows.slice(0, 8).map((park) => {
    const basis = park.maturity_basis ? BASIS_LABEL[park.maturity_basis] : "Unknown";
    const pressure = shownPressure(park);
    return `${park.name} in ${park.city ?? "—"} — score ${pressure == null ? "—" : pressure.toFixed(1)}, ${basis.toLowerCase()} maturity ${monthYear(park.maturity_date)}. ${callLine(park)} /parks/${park.id}`;
  });
  return `${intro}\n\n${lines.join("\n\n")}`;
}

function pack(rows: ParkRow[]) {
  return rows.slice(0, 12).map((park) => ({
    name: park.name,
    city: park.city,
    county: park.county,
    units: park.units,
    owner: park.owner_name,
    owner_state: park.owner_state,
    score: shownPressure(park),
    lender: park.lender_name,
    loan_status: park.loan_status,
    balance: park.current_balance,
    note_rate: park.note_rate,
    maturity_date: park.maturity_date,
    maturity_basis: park.maturity_basis,
    phone: park.phone,
    call_line: callLine(park),
  }));
}

async function narrate(question: string, rows: ParkRow[], scope: "book" | "platform", book: ParkRow[] = rows) {
  if (!process.env.ANTHROPIC_API_KEY) return null;
  const client = new Anthropic();
  const system = scope === "platform"
    ? [
        "You are the copilot on Cooper Cardinal's debt desk. Cooper Cardinal buys and operates mobile home and RV parks. It is not a brokerage.",
        "Answer the question from the product notes and the JSON only. A park, owner, loan, date, or dollar that is not in the JSON is not in the answer.",
        "If maturity_basis is estimated, call the date estimated. If it is reported or document, call it documented.",
        `Product notes: ${COPILOT_KNOWLEDGE}`,
        GUIDES.map((guide) => `${guide.title} (${guide.route}): ${guide.purpose} ${guide.steps.join(" ")}`).join("\n"),
        `This desk does not have: ${COPILOT_DOES_NOT_HAVE.join("; ")}.`,
        FABRICATION_RULE,
      ].join("\n")
    : [
        "You answer a principal at Cooper Cardinal who buys and operates Arizona mobile-home and RV parks.",
        "Use only the JSON parks. If maturity_basis is estimated, call the date estimated. If it is reported or document, call it documented.",
        FABRICATION_RULE,
        "Do not mention Florida leases, Sunbiz, or CoStar.",
      ].join(" ");
  const content = scope === "platform"
    ? `Question: ${question}\n\nBook counts:\n${JSON.stringify(bookSnapshot(book))}\n\nParks:\n${JSON.stringify(pack(rows))}`
    : `Question: ${question}\n\nParks:\n${JSON.stringify(pack(rows))}`;
  const msg = await client.messages.create({
    model: process.env.FAST_MODEL || "claude-haiku-5-5",
    max_tokens: 700,
    system,
    messages: [{ role: "user", content }],
  });
  const text = msg.content.find((block) => block.type === "text");
  return text && text.type === "text" ? text.text : null;
}

export async function POST(req: Request) {
  const supabase = await supabaseServer();
  const {
    data: { user },
  } = await supabase.auth.getUser();
  if (!user) return NextResponse.json({ error: "Not signed in" }, { status: 401 });

  const { question, scope } = (await req.json()) as { question?: string; scope?: string };
  if (!question?.trim()) return NextResponse.json({ error: "Ask a question" }, { status: 400 });

  const parsed = parseAsk(question);
  if (parsed.intent === "cannot" || (scope !== "platform" && parsed.intent !== "search")) {
    return NextResponse.json({
      reply: `${parsed.reply}\n\nVerify every figure on the park page. This desk does not send mail.`,
      understood: parsed.understood,
      ignored: parsed.ignored,
      href: parsed.intent === "cannot" ? undefined : parsed.href,
      parks: [],
    });
  }

  const bookQuery = await applyProspectFilters(
    supabase.from("park_overview").select("*").order("score", { ascending: false, nullsFirst: false }).limit(2000),
    scope === "platform" ? {} : parsed.params,
  );
  if (bookQuery.error) return NextResponse.json({ error: bookQuery.error.message }, { status: 500 });
  const book = (bookQuery.data ?? []) as ParkRow[];
  const filtered = scope === "platform" && isBookSearch(question, parsed);
  let rows = book;
  if (filtered) {
    const matched = await applyProspectFilters(
      supabase.from("park_overview").select("*").order("score", { ascending: false, nullsFirst: false }).limit(2000),
      parsed.params,
    );
    if (matched.error) return NextResponse.json({ error: matched.error.message }, { status: 500 });
    rows = narrowProspects((matched.data ?? []) as ParkRow[], parsed.params);
  } else if (scope !== "platform") {
    rows = narrowProspects(book, parsed.params);
  }

  const listed = filtered || scope !== "platform" ? rows : rows.slice(0, 8);
  let reply = (scope === "platform" ? platformFallback(question, parsed, book) : null) ?? fallback(rows, parsed.reply);
  try {
    const narrated = await narrate(question, listed, scope === "platform" ? "platform" : "book", book);
    if (narrated) reply = narrated;
  } catch {
    reply = (scope === "platform" ? platformFallback(question, parsed, book) : null) ?? fallback(rows, parsed.reply);
  }
  const guide = scope === "platform" && !filtered ? guideForQuestion(question) : null;
  return NextResponse.json({
    reply: `${reply}\n\nVerify every figure on the park page. This desk does not send mail.`,
    href: filtered ? parsed.href : guide?.route,
    understood: filtered || parsed.intent !== "search" ? parsed.understood : [],
    ignored: parsed.ignored,
    parks: (filtered || scope !== "platform" ? rows : []).slice(0, 8).map((park) => ({ id: park.id, name: park.name })),
  });
}
