# Park Debt Tracker: Build Guide

This guide walks through standing up the debt and financing tracker for Cooper Cardinal from scratch, using only free data. Do the steps in order. Each step ends with a check so you know it worked before moving on.

What you end up with: a nightly pipeline that finds every mobile home and RV park in Arizona, attaches every loan it can find, estimates when each loan comes due, scores how much pressure each owner is under, and a web app where Jack's team works the list.

---

## How it fits together

```
 FREE DATA SOURCES                    PIPELINE (Python, GitHub Actions nightly)        APP (Next.js on Vercel)
 ─────────────────                    ──────────────────────────────────────────       ───────────────────────
 HIFLD park list ───────────┐
 Maricopa / Pima parcels ───┤──► parks + owners ─┐
 SEC EDGAR CMBS (EX-102) ───┤                    ├─► match ─► loans ─► maturity  ─► score ─► Supabase ─► map, ranked list,
 Fannie DUS / Freddie MSIA ─┤──► loans ──────────┘              ▲     estimate     alerts   (Postgres)   park page, call notes
 SBA 7(a)/504 FOIA ─────────┤                                   │
 Maricopa recorder API ─────┴──► recorded documents ─► Claude reads the PDF (maturity, rate, lender)
 FDIC call reports ─────────────► lender size + CRE concentration
 FRED 5-yr Treasury ────────────► rate then vs. now
```

| Folder | What's in it |
| --- | --- |
| `supabase/migrations/` | The database: parks, parcels, owners, lenders, loans, recorded documents, estimates, scores, alerts, call notes, plus row-level security |
| `pipeline/mhdebt/sources/` | One module per data source |
| `pipeline/mhdebt/match.py` | Links loans and parcels to parks (name, address, zip, distance) |
| `pipeline/mhdebt/lenders.py` | Classifies lenders (community bank, agency, CMBS, seller financing...) |
| `pipeline/mhdebt/maturity.py` | Exact or estimated maturity dates with probabilities |
| `pipeline/mhdebt/docai.py` | Sends recorded loan documents to Claude and gets back terms with quoted evidence |
| `pipeline/mhdebt/scoring.py` | The 0 to 100 owner pressure score and the reasons behind it |
| `pipeline/mhdebt/jobs.py` | Each pipeline step, idempotent |
| `web/` | The Next.js app |

---

## Step 0. Get the project into Cursor (20 minutes)

### Accounts

1. **Supabase** (free tier is enough to start): a project named `park-debt-tracker`, region US West. Step 1 covers the setup.
2. **GitHub**: the private repo `aramoski1/mh-debt-tracker`.
3. **Vercel**: for the web app. Vercel's free Hobby plan is for non-commercial use; a client deployment should be on Pro.
4. **Anthropic API key**: for reading loan documents and structuring call notes.
5. **On your computer**: Cursor, Python 3.11+, Node 20+ and Git. In Cursor, install the extensions it suggests when the project opens (Python, Tailwind CSS, ESLint, PostgreSQL); they're listed in `.vscode/extensions.json`.

### Open it in Cursor

If the code is already on GitHub: in Cursor, open the Command Palette (Cmd+Shift+P on Mac, Ctrl+Shift+P on Windows) and run **Git: Clone**. Paste `https://github.com/aramoski1/mh-debt-tracker.git`, choose a folder, and click **Open** when it finishes.

If you're starting from the zip: unzip `mh-debt-tracker.zip`, then in Cursor choose **File > Open Folder** and pick the `mh-debt-tracker` folder. It's already a git repo with one commit. To put it on GitHub, open the terminal (Ctrl+` ) and run:

```bash
git remote add origin https://github.com/aramoski1/mh-debt-tracker.git
git push -u origin main
```

Cursor will ask you to sign in to GitHub the first time you push.

### Install everything

The fastest way: Command Palette > **Tasks: Run Task** > **Setup: install everything**. Or run it yourself in Cursor's terminal:

```bash
cd pipeline && python3 -m venv .venv && source .venv/bin/activate && pip install -e ".[dev]"
cd ../web && npm install
```

On Windows, activate with `.venv\Scripts\activate` instead of `source .venv/bin/activate`.

Then tell Cursor which Python to use: Command Palette > **Python: Select Interpreter** > choose the one in `pipeline/.venv`. Without this, Cursor's editor won't find the `mhdebt` package and will underline imports in red.

**Check:**
- In the terminal, `mhdebt --help` lists the commands.
- **Tasks: Run Task > Test: pipeline** passes. The database tests stay skipped until `TEST_DATABASE_ADMIN_URL` points at a Postgres 16 (Step 9).
- **Tasks: Run Task > App: demo mode**, then open http://localhost:3000. You should see the prospects screen with fictional demo parks. The desk uses a left navigation rail. Ctrl+K or `/` opens the command palette. The theme toggle is in the top bar and is stored in the browser. Markets and Owners are counts from the parks already loaded. `/styleguide` is available only while `next dev` is running. Demo mode writes to `web/.next-demo` so it does not replace the signed-in app bundle. Apply `supabase/migrations/20261030000008_deal_stages.sql` before saving a deal in the new stages (In conversation, Underwriting, Due diligence). Existing stages still save without it. `20261030000009_overview_email.sql` adds the owner's email to the desk view so a draft can open in the principal's own mail client. `20261030000010_field_sources.sql` records where each park and loan field came from. A nightly ingest fills blanks and may replace an estimate, and it does not overwrite a value Jack entered. Admin → Park audit lists placeholder names, government owners, missing owners, and loans with no maturity. Admin → Data issues lists failed source runs. `mhdebt jobs` drains the queue; a kind with no handler cannot be queued, and a failure retries twice before it stops. A Maricopa recording number links to the recorder document the pipeline already fetches. Today (`/desk`) ranks a trustee sale ahead of a reminder, and Customize can hide or drag those blocks. The layout is stored on the account. Ask understands rate shock, refinance gap, years held, East Valley, and days since a call. Follow-ups, How it works, and onboarding are in the nav. There is no weekly call-target page. A park page shows acquisition fit, a watch flag, document quotes, your fields, and buyer drafts that do not send mail. Apply `20261030000011_ops.sql` and `20261030000012_buyer_desk.sql` for the error log, the job queue, watches, contacts, and saved views.

### How to use Cursor's agent on this project

The project ships with Cursor rules in `.cursor/rules/`. The agent reads them automatically, so it knows the architecture, the data sources, how to run tests, and the conventions (idempotent jobs, no network calls in tests, every new source gets a probe command). Useful prompts as you go:

- "Run the Maricopa probe and tell me whether `_doc_from_json` parses the response correctly. Fix it if not."
- "Add Pinal County as a source, following the pattern in `sources/maricopa.py`, with a probe command and tests."
- "Explain why park X scored 64, using the components in `park_scores`."
- "The Fannie export printed `no column found for ['maturity_date']`. Here's the header row: … Add the right aliases."

Keep each agent request to one step of this guide, run the tests after every change (**Test: pipeline**), and commit when they pass.

---

## Step 1. Connect to the database (10 minutes)

**Already done:** the Supabase project `park-debt-tracker` exists in your org (region West US, North California; project URL `https://mlwseriuekgimfzqxzsd.supabase.co`), and the schema in `supabase/migrations/20261027000001_init.sql` has been run: 14 tables, row-level security on every table, and the `park_overview` view.

What you still need to do in the Supabase dashboard:

1. **Set the database password.** It was generated when the project was created and wasn't saved anywhere. Go to **Project Settings > Database > Reset database password**, generate a new one, and store it in your password manager.
2. **Copy the pipeline connection string.** Click **Connect** (top bar) > **Session pooler**, copy the URI, and replace `[YOUR-PASSWORD]` with the password from step 1. That's `DATABASE_URL`.
3. **Copy the app keys.** Go to **Project Settings > API**. You need the project URL (above) and the `anon` public key.

Future schema changes go in new files in `supabase/migrations/`. Run them in the SQL Editor, or with the Supabase CLI (`supabase link --project-ref mlwseriuekgimfzqxzsd`, then `supabase db push`).

Then, in Cursor's terminal from the project root:

```bash
cp pipeline/.env.example pipeline/.env      # fill DATABASE_URL, ANTHROPIC_API_KEY, SEC_USER_AGENT
cp web/.env.example web/.env.local          # fill NEXT_PUBLIC_SUPABASE_URL and NEXT_PUBLIC_SUPABASE_ANON_KEY
```

Open both files in Cursor and paste the values in. The pipeline reads `pipeline/.env` automatically whenever you run `mhdebt` from the `pipeline` folder. Both files are git-ignored, so keys never get committed. Don't paste keys into the Cursor chat.

**Check:** the Table Editor shows `parks`, `loans`, `recorded_documents` and the `park_overview` view.

---

## Step 2. Confirm the live sources before loading anything (20 minutes)

Some county endpoints are not formally documented. The probes print exactly what each source returns so you can confirm field names. Run them first, in Cursor's terminal from the `pipeline` folder with the virtual environment active (or **Tasks: Run Task > Probe: all sources**):

```bash
mhdebt probe maricopa       # distinct park use codes + one recorder document, raw and parsed
mhdebt probe pima           # PARCEL_USE values starting with 08
mhdebt probe fdic           # confirms the call-report fields used for CRE concentration
mhdebt probe sba            # lists the public 7(a) and 504 CSV snapshots the loader will download
mhdebt probe cmbs --limit 3 # finds CMBS trusts and counts park loans in a few
mhdebt probe fred           # latest FRED constant-maturity print (default DGS10)
mhdebt probe sofr           # a short window of overnight SOFR
mhdebt probe sofrai         # 30-, 90-, and 180-day SOFR averages
mhdebt probe treasury       # this year's Treasury par yield curve
mhdebt probe hud            # FHA rows whose category contains "mobile home"
mhdebt probe form-d         # latest Form D quarter, park issuers only
mhdebt probe edgar          # one page of EDGAR search hits, as links
mhdebt probe news           # Google News headlines, not the articles
mhdebt probe pinal          # confirms the Mobile use filter is empty before any load
mhdebt probe azgeo          # state parcel fields; owner and use code are absent
mhdebt probe recorder-codes # rows and descriptions each Maricopa loan search code returns
mhdebt probe ten-d          # older CMBS trusts' 10-D statements: tables found and park loans
mhdebt probe assessor-files # Maricopa Assessor sales affidavit and mobile home files: columns and first row
```

What to look for:

- **Maricopa recorder**: the parsed output should show a `doc_type` other than `other`, a `recording_date`, and names. If the raw JSON uses different keys, adjust `_doc_from_json` in `sources/maricopa.py`.
- **Maricopa parcels**: codes in the 0840 to 0899 range.
- **Pima**: if park codes don't start with 084/085/089, set `PIMA_PARK_WHERE` in `.env` to the right filter.
- **FDIC**: every field should say `ok`. If one says `MISSING`, change it in `sources/fdic.py`.
- **Recorder codes**: the default loan codes (`DT,RD,RL,AS,AD,MD,MF,SP,PR`) were not checked against the live search when they were added on 2026-12-08. Keep the codes whose descriptions map to `deed_of_trust`, `release`, `assignment` or `modification`, and put that list in the `MARICOPA_LOAN_CODES` variable. A code that returns nothing, or returns other document types, adds nothing.
- **10-D statements**: the parser reads tables by their header words. Each statement should show a `loan_detail` table with `state`, `type` and `pros_id` columns. If a trustee's layout gives no tables, save that EX-99.1 as a fixture and add its header words to `COLUMNS` in `sources/edgar_10d.py`.
- **Assessor files**: the columns must include a parcel number, a sale date and a sale price for sales, and a land parcel or situs address for mobile homes. If the job reports `sales_columns_missing` or `homes_columns_missing`, add the real header names to `SALES_ALIASES` or `MOBILE_ALIASES` in `sources/maricopa_files.py`.

If something doesn't parse, select the probe output in the terminal, add it to the Cursor chat (Cmd+L / Ctrl+L), and ask the agent to fix the parser and add a test using that response as a fixture.

---

## Step 3. Build the park universe (15 minutes)

```bash
mhdebt ingest hifld                      # ~ every MH and RV park in TARGET_STATES from the federal list
mhdebt ingest parcels --county maricopa  # adds parcels, owners of record, last sale date, and parks HIFLD missed
mhdebt ingest parcels --county pima
```

`mhdebt ingest hifld` reads the public federal archive on ArcGIS Online and, if that is down, the NASA mirror of the same list. A park already loaded from a county parcel at the same address keeps its loan and gains the federal name and phone. A blank phone, website, or other nullable park field is stored empty. It does not drop the park or stop the rest of the file. The park name is required. `mhdebt ingest hifld --geojson path` still accepts a local file when both public copies are down.

**Check:** in Supabase SQL Editor:

```sql
select count(*), count(owner_id) as with_owner from parks where state = 'AZ';
```

You want a few thousand parks for Arizona with owners on most of the Maricopa and Pima ones.

---

## Step 4. Load the published loans (exact maturity dates)

### 4a. CMBS (automatic, free)

```bash
mhdebt ingest cmbs
```

This reads EDGAR's quarterly index, finds each CMBS trust's latest monthly ABS-EE filing, streams its EX-102 XML, and keeps loans on manufactured housing (property type `MH`) plus RV parks coded as other/lodging/mixed use. Portfolio loans are split across all of their properties by site count (or value), so a park only carries its own share. When a loan drops out of a trust's monthly report, it's marked paid off. An empty filing index does not pay the book off, and a loan that shows up again is active. A later tape replaces the balance, rate, and maturity that the same source wrote. A value Jack entered, or a date taken from a quoted document, stays. Partial-year income figures are annualized. The first run takes a while (hundreds of trusts); later runs skip trusts already processed that month.

```bash
mhdebt ingest cmbs-10d
```

Deals issued before 2017 never file ABS-EE, and they hold the 10-year loans coming due now. This reads each such trust's latest 10-D trustee statement (exhibit EX-99.1) and keeps MH loans with their city, state, rate, balance, maturity, and any delinquency, special servicing or modification flag, plus the special servicer's comment when the statement has one. The statement has no property name, so up to five trusts a night are looked up in their prospectus (EDGAR full-text search, then the Annex A loan table); a name is filled only when the loan number and city agree. A loan without a name stays unlinked until then. Loans are stored as source `cmbs` with id `{trust_cik}:10d:{pros_id}`. A loan that drops out of the next statement is marked paid off.

### 4b. Fannie Mae and Freddie Mac (free, manual download, monthly)

1. Register at Fannie Mae's DUS Disclose. Run an advanced search with Specific Property Type = Manufactured Housing Community, state = AZ, and export to CSV.
2. Register for Freddie Mac Multifamily Securities Investor Access. Export loan-level data for K-Deals, filter to manufactured housing.
3. **Read both sites' terms of use** and confirm commercial prospecting use is allowed before loading.

```bash
mhdebt ingest agency --agency fannie  --file data/agency/fannie/dus_mhc_az.csv
mhdebt ingest agency --agency freddie --file data/agency/freddie/k_mhc_az.csv
```

The loader accepts many column spellings. If it prints `no column found for [...]`, add that header to `ALIASES` in `sources/agency.py`.

### 4c. SBA (free, automatic)

```bash
mhdebt ingest sba
```

This reads the public dataset page at data.sba.gov and downloads the 7(a) and 504 CSV snapshots whose fiscal years reach 2010 (about 500 MB). Pass `--since-fy 1991` to include the older decades, or `--file` to load a CSV you already have. The nightly run does this download on its own.

This mostly finds RV parks (NAICS 721211). SBA loans fully amortize, so they don't create a balloon, but they give the exact origination date, lender and the operating business.

**Check:**

```sql
select source, count(*), count(park_id) from loans group by source;
```

Unmatched loans get linked or turned into new parks in the next step.

---

## Step 5. Pull county loan records

```bash
mhdebt ingest recorder --county maricopa
```

How it finds loans without a search API: each Maricopa parcel carries `DEED_NUMBER`, the recording number of the last deed. When a park is bought with a loan, the deed of trust is recorded right behind the deed, so the pipeline checks the next few recording numbers. That catches every financed acquisition for free.

To also catch **refinances, modifications, releases and foreclosure notices** after the purchase, it needs a name search. Because a name search returns documents without a parcel, results are attached to a park only when that's unambiguous: the owner is a company or trust (people's names collide with strangers') that owns exactly one tracked park. Everything else is saved unlinked so it can be reviewed rather than guessed onto the wrong park. `GET /documents/search` on the public API does not filter by name (it ignores `name` and returns blank party names), so do not put that URL in `MARICOPA_RECORDER_SEARCH_URL`. The website search at recorder.maricopa.gov is the one that accepts a name. Open it with your browser's developer tools on the Network tab, run a name search, and copy the JSON URL the page calls. Put it in `MARICOPA_RECORDER_SEARCH_URL`; the code sends `name`, `beginDate`, `endDate`, `pageSize` and `pageNumber` (adjust in `Recorder.search_by_name` if the page uses different parameter names).

**Loan activity after the purchase.** The public search does filter by document code and date, so the nightly run sweeps the last `MARICOPA_SWEEP_DAYS` (default 3) days of deeds of trust, releases, assignments and modifications, opens each one for its party names (at most `MARICOPA_SWEEP_LIMIT`, default 1,500), and keeps the ones that name an entity owner of a tracked park. One park: attached, so `build` turns a deed of trust into a refinance and replays the release, assignment or modification. An owner of several parks: stored with `park_id` empty and the candidate parks in `raw`, for review. To backfill a year once:

```bash
mhdebt ingest loan-activity --days 365 --limit 20000
```

**Seller carryback.** When the acquisition deed of trust names the seller from the deed, the loan is saved with the seller as lender and `seller_carryback` in `raw`. The sale affidavit file below can also flag one.

**Assessor files.** `mhdebt ingest assessor-files` downloads the Maricopa Assessor's free sales affidavit and mobile home ZIPs (or loads ones you pass with `--sales` and `--mobile-home`). Park sales are stored in `transactions` as source `assessor_affidavit`, with the financing method when the file has it. Homes on the mobile home roll are counted per park by land parcel, else by the park's street address, into `park_home_counts`. The nightly run does this once every 30 days.

**Pima** has a free portal but no API. Search by owner name for deeds of trust, releases and modifications, export the results, and load them:

```bash
mhdebt ingest recorder-export --county pima --file pima_results.csv
```

Then turn the documents into loans and enrich everything:

```bash
mhdebt build
```

`build` links published loans to parks, creates loans from deeds of trust (picking the lender out of the names and skipping title companies), applies releases, marks refinanced loans, flags trustee sale notices, classifies every lender against the FDIC list (with bank size and CRE concentration), and geocodes parks with the free Census batch geocoder.

**Check:**

```sql
select l.status, ld.kind, count(*) from loans l left join lenders ld on ld.id = l.lender_id
where l.source = 'county' group by 1, 2 order by 3 desc;
```

---

## Step 6. Read the loan documents with Claude

About 59% of recorded commercial loans have no maturity date in the county's index, but many state it inside the document. This step sends each deed of trust to Claude, which returns the lender, amount, note date, maturity date, rate, balloon terms and the parcels, each with the exact words and page it came from. A maturity date is only accepted if Claude quoted the text it came from.

```bash
mhdebt extract --limit 25    # start small and read the results
```

Look at a few in Supabase (`recorded_documents.extracted`) and compare against the PDF. When you're satisfied, the nightly run handles up to `MAX_DOCS_PER_RUN` documents each night. Each page costs roughly 1,500 to 3,000 tokens plus the page image, so a 20-page deed of trust is on the order of 50,000 to 80,000 input tokens; check current Anthropic pricing and set the cap to match the budget.

---

## Step 7. Estimate maturities and score

```bash
mhdebt rates          # Treasury, prime, Baa, SOFR, then the measured spreads
mhdebt model
mhdebt holdout        # term prior versus stated maturities; see docs/ACCURACY.md
mhdebt top --n 30
```

**How a maturity is decided:**

1. A published date (CMBS, agency, SBA term) or a date stated in the document is used as-is.
2. Otherwise the model looks at the lender type and the date the loan was recorded, and spreads probability over that lender's typical terms (community banks: mostly 5 years, some 3, 7 and 10; seller financing: 5 to 10; and so on).
3. A recorded modification restarts the clock with a short extension.
4. Loans that fully amortize by maturity (SBA, many life company loans) score 0 maturity points. The line reads "Fully amortizing — no balloon."
5. A loan with no recorded payoff becomes less likely to still be open the longer it runs past each candidate date. The "lost" probability is shown as the chance it was already repaid without a release in our data. This keeps a 2010 loan from looking past due. Loans that still appear in a current CMBS or agency report are known to be open and don't get this discount.

County loan statuses (active, released, refinanced, foreclosure, paid off) are rebuilt from the recorded documents in date order on every run, so a cancelled trustee sale clears the foreclosure flag, and notices older than two years with nothing after them are treated as cured.

**The score (0 to 100):**

| Part | Points | What drives it |
| --- | --- | --- |
| Loan coming due | 35 | Probability it comes due within 12 or 24 months, or is already past due; 35 if a trustee sale notice was recorded |
| Rate shock | 20 | Today's refinance rate minus the rate they borrowed at (reported, or estimated from the 5-year Treasury plus a spread by lender type) |
| Coverage at today's rate | 20 | Reported NOI against a 25-year bank amortization at today's rate. No reported NOI leaves the line blank. The dollar line is "Cash the owner must bring," and it is separate from the points |
| Lender pressure | 10 | Lender's CRE loans above 200% or 300% of capital, community bank or debt fund, CMBS delinquency, foreclosure |
| Owner profile | 15 | Held 8+ or 15+ years, owner lives out of state, individual or family trust, owns a single park |

All the assumptions are named constants at the top of `rates.py`, `maturity.py` and `scoring.py`. Tune them with Jack's banking contacts (typical local terms and spreads) and with Cooper Cardinal's own rent rolls (lot rents by market).

**Check:** the top of `mhdebt top` should be parks worth a call. Pick five, open their documents, and sanity-check the story the score tells.

---

## Step 8. Deploy the app

Run **Tasks: Run Task > App: dev server** (or `cd web && npm run dev`) and open http://localhost:3000.

**Try it without a database first:** set `NEXT_PUBLIC_SUPABASE_URL=demo` in `.env.local` and the app runs on fictional demo parks (labeled as such in the header). Regenerate demo data with `python pipeline/scripts/make_demo.py <postgres url> web/demo/data.json`.

For real use:

1. In Supabase **Authentication > Providers**, keep Email on and leave new sign-ups allowed. **Sign in** uses the email and password. An existing account does not send an email. **Create account** saves a password, and if the email already has an account it signs in with that password. **Set a password** emails a link only when the password was forgotten.
2. Under **Authentication > URL Configuration**, add your Vercel URL and `https://<your-domain>/auth/callback`. The confirmation link and the set-password link both return there. The set-password link then opens `/login/password`.
3. Import the repo in Vercel, set the root directory to `web`, and add the environment variables from `web/.env.example`.

What the team gets:

- **Prospects**: map plus ranked list, filterable by state, park type, site count, maturity window, lender type and whether the date is known or estimated. Filters live in the URL, so a saved view is just a bookmark. Export to CSV for call sessions.
- **Park page**: the score broken into its five parts with the reason for each, the next maturity with its likely range, every recorded loan and its status, the recorded documents with links to the PDFs, and call notes.
- **Call notes**: Jack types or dictates a note. Claude pulls out the outcome, follow-up date, lender, maturity, rate, balance and motivation and saves them with the note.
- **Alerts**: new loans recorded on tracked parks, foreclosure notices, loans entering their last 12 months, and score jumps of 15+ points.

---

## Step 9. Automate it

Push to GitHub, then in the repo's **Settings > Secrets and variables > Actions**:

- Secrets: `DATABASE_URL`, `ANTHROPIC_API_KEY`
- Variables: `SEC_USER_AGENT` (for example `Vertical Frame research alec@verticalframe.ai`), `TARGET_STATES` (`AZ`), `MAX_DOCS_PER_RUN`, `MARICOPA_RECORDER_SEARCH_URL`, and optionally `MARICOPA_LOAN_CODES`, `MARICOPA_SWEEP_DAYS`, `MARICOPA_SWEEP_LIMIT`

`.github/workflows/pipeline.yml` runs `mhdebt run`, then `mhdebt jobs`, every night at 2:17 AM Arizona time (09:17 UTC). GitHub may start a scheduled run later than that. It can also be run by hand from the Actions tab. As of November 11, 2026 the Actions secrets `DATABASE_URL` and `ANTHROPIC_API_KEY` are set. If `DATABASE_URL` is empty, the run stops before it downloads anything and the parks stay as they were. With the Anthropic secret set, the run reads up to `MAX_DOCS_PER_RUN` pending loan documents before it rescores. FRED needs no key. If the `SEC_USER_AGENT` variable is blank, the workflow uses the contact string already in the file. `ci.yml` runs the tests, including the full database test against a real Postgres, on every push. The same workflow runs `npm run e2e` in `web/`: a Playwright check of the demo desk with the date pinned to 2026-11-12. That check reads Today, three park pages, and an unsaved underwriting. It does not sign in and it does not save a case.

The manual sources (Fannie, Freddie, and Pima recorder exports) only change monthly: download them on the first of the month and run the `ingest` commands, then `mhdebt build` and `mhdebt model`. SBA, rates, a capped Maricopa distress pull, the Maricopa loan-activity sweep, older CMBS 10-D statements, park loan headlines, the monthly assessor files, and 100 FEMA flood lookups are in the nightly run.

Distress is `mhdebt ingest distress`. Flood is `mhdebt ingest flood`. Drinking-water systems are `mhdebt ingest water`. A notice is attached to a park only when a single entity owner of one park is on the document. A water system is attached only when one park name is clearly the best match.

To run the database test locally, start any Postgres 16 and set `TEST_DATABASE_ADMIN_URL`, for example `postgresql://postgres:postgres@localhost:5432/postgres`.

---

## Step 10. Prove it works before showing Jack

1. **Backtest.** Run `mhdebt model --today 2024-10-01`. Take every park that scored 60+ as of that date and check how many sold, refinanced or recorded a foreclosure notice in the two years after. Compare against parks that scored under 30. If the high scorers didn't move more often, tune the weights. One caution: this uses today's records, so a release recorded after the backtest date already shows the loan as released. For a clean test, run it against a copy of the database with documents recorded after that date removed.
2. **Ground truth from Jack.** Ask for 10 parks where he knows the actual loan terms (including the Tucson listing). Compare the tracker's lender, amount and maturity against what he knows.
3. **Coverage report.** Count Arizona parks with an exact date, an estimated date, and no loan found. That's the honest answer to "how much of the market can we see."

---

## What to build next

- **More counties and states**: each county is a new `sources/<county>.py` with a parcel function and a recorder function. Pinal, Yavapai, Mohave and Yuma cover most of the rest of Arizona.
- **Owner contacts**: the Arizona Business Center lists each LLC's statutory agent and members. There is no API, so this stays a manual lookup. Do not scrape it.
- **Learning weights**: once there are a few hundred call outcomes in `activities`, fit the score weights to which calls turned into deals. The morning list already exists at `/desk`.

## Known limits

- County data shows loans recorded against the land. Parks owned free and clear, or financed by an unrecorded note, show "no loan found"; they still score on ownership signals.
- Estimated dates are probabilities. The app says "Estimated" next to every estimated date and shows the likely range; treat the score as a reason to call, not a fact to quote to an owner.
- Several county endpoints are undocumented and can change. The probes in Step 2 are how you find out quickly.
- Skip-traced phone numbers fall under do-not-call rules; scrub lists before calling.
