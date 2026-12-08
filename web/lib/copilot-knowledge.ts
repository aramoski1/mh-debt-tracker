/** Kept in the same change as any user-visible screen. The copilot may not invent past this list. */

export const COPILOT_KNOWLEDGE = `
Cooper Cardinal buys and operates mobile home parks and RV parks. This desk is not a brokerage.
Routes: /desk Today, / Prospects, /pipeline, /rates, /markets, /signals, /owners, /owners/[id], /portfolio, /alerts, /follow-ups, /how-it-works, /onboarding, /loi/[id], /admin, /admin/audit, /admin/issues, /parks/[id], /login, /login/password.
Buttons: Ask, ?, Customize (show, hide, drag), Save view, Watch, Mark managed, stage, next action, outreach templates, Mark as sent, document quote accept or reject, offer letter, calendar download.
Sign in is the work email and a password. An existing account does not get an email. Create account saves a password, and if the email already has an account it signs in with that password and does not send mail. Set a password emails a link only when the password was forgotten.
On Prospects, the sentence above the filters turns into those filters. On Today, the box at the top answers questions about the book and how to use the desk. It may use only the parks in its data packet and these notes. Cash the owner must bring is the refinance gap: the reported balance minus the largest new loan that still clears 1.25x coverage on a 25-year amortization at today's refinance rate. If a price is saved, that new loan is also capped at 75% of the price. The dollar gap stays blank without a reported NOI and a reported balance. The 0–20 coverage points come from the coverage ratio and are not the dollar gap. Email drafts open the user's mail client. The desk does not send mail.
A later tape from the same source refreshes the balance it wrote. A custom field or a lot rent taken from a document is saved only when that write succeeds. An empty CMBS filing list does not mark those loans paid off. A call line does not ask what will replace a loan whose maturity date, or whose estimated range, has already passed. Documented means the date was read from a recorded document. A lender or servicer report inside twelve months says reported to come due, and the ask stays the same. An owner dossier leaves a blank balance blank. Next maturity is only a month still ahead. A passed date stays under Passed. The basis is Reported, From document, or Estimated. Parks that only share a recorded name are listed as the same name, not as one confirmed owner, and their balances are not added. A park is not in the pipeline until a stage is saved. The control says Not in the pipeline, and a next-action date does not create a Target by itself. On the park, Next maturity is only a month still ahead. A passed date is labeled Passed. A park with no loan says No loan found. A call line that would only say how long the owner has held the park says the loan fact instead. No loan on file says no loan is on file. A distress or sale row names the park and links to it. A bank note loaded from a county record says County record. A filing reads County record, CMBS filing, Fannie Mae, Freddie Mac, SBA, or FHA. Anything else says Source not labeled. It is not labeled with the raw source code.
Maricopa loan activity: each night the desk reads the last few days of recorded deeds of trust, releases, assignments and modifications and keeps the ones that name an entity that owns a park. One park: the document is attached and the county loan replay uses it (a refinance, a payoff, a note sale, an extension). An owner of several parks: the document is stored for review and not attached. A Loan change alert means a recorded assignment (the note was likely sold or moved), a recorded modification, or a seller-financed sale. A seller carryback is a purchase loan whose lender is the seller named on the deed, or a sale whose affidavit of value says the seller carried the loan.
Older CMBS deals (issued before 2017) are read from the trust's monthly 10-D statement. Those loans show city, state, balance, maturity, and special servicing or delinquency, with the special servicer's comment when the statement has one. Their park name comes from the deal's prospectus and is filled only when the loan number and city agree.
Signals shows park sale prices from the assessor roll and from Maricopa sale affidavits, with the financing method when the affidavit file has it. A park may show the number of homes on the assessor's mobile home roll. That count is homes assessed at the park's parcel or street address, not a verified occupancy.
Headlines on Signals come from Google News queries about park loans and park sales, and from Commercial Observer items that mention a park. The article is not fetched.
`.trim();

export const COPILOT_DOES_NOT_HAVE = [
  "sending email or text",
  "listing services, CoStar, Crexi, LoopNet, MHVillage",
  "tenant leases or industrial specs",
  "Arizona Corporation Commission automation",
  "paid skip trace",
  "invented maturity dates, balances, or emails",
  "a statewide rent, 90% occupancy, or a 40% expense ratio used as a park's NOI",
  "a weekly call-target page",
];

export const FABRICATION_RULE =
  "Every park, owner, loan, date, and dollar amount in an answer must come from the tool result. If it is not there, say it is not on the record. Estimated maturities must be called estimated.";
