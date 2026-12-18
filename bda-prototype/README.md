# KAVACH (ಕವಚ)

**Karnataka AI-based Verification & Alerting for Court Honour**

*Proactive Bilingual Compliance & Contempt-Risk Shield for the Bangalore Development Authority*

See the [role rehearsal and staging gateway guide](STAGING.md) for MFA setup, the calendar, reviewer exports and reminder delivery. Authenticated pilot runs use local processing only. Optional external model examples apply only to isolated public or synthetic demos.

For the current Windows staging build, use [the staging runbook](STAGING.md) and [rehearsal results](STAGING-VERIFICATION.md). The demo modes below have separate storage and authentication settings.

Open [the local review app](http://127.0.0.1:8765/) and choose a public or approved anonymized PDF. **Try sample order** opens a synthetic two-page order with four candidate directions, a dated requirement, event-based periods and a direction with no time limit.

The extractor looks for candidate directions and deadline wording, along with page-cited case references, neutral citations, order dates, survey numbers, site numbers and BDA layout names (`intake_triage.py`). Each candidate displays a source-cited BDA wing and direction-type routing suggestion, and verified candidates offer a one-click **Fill suggested case & routing fields** button in the registration form while keeping final verification with the reviewer. Each result includes the source page, an excerpt and a link to the original PDF. When the document contains possible adoption wording for quoted directions, it appears as a separate source. Review the clause to confirm which quoted terms apply. Check the responsible party, conditions and any event that starts the clock. Enter a due date only after verifying it. Unregistered review edits live in the current browser session. Export JSON before closing, refreshing or switching orders to keep a copy.

## Review OpenAI suggestions

The prototype uses the OpenAI API for AI suggestions and scan transcription. In PowerShell, run `& 'C:\GOV_BDA\bda-prototype\start-openai.ps1'`. Enter the key at the masked terminal prompt, or use an existing process-scoped `OPENAI_API_KEY`. The launcher keeps the key in the terminal and server process environment and opens the AI-enabled server on port 8767. Use [the AI-enabled review page](http://127.0.0.1:8767/) while the terminal is running. The default is GPT-5.4 mini. [API quickstart](https://developers.openai.com/api/docs/quickstart) · [GPT-5.4 mini](https://developers.openai.com/api/docs/models/gpt-5.4-mini)

Select **Use OpenAI for this order** for a public or synthetic PDF before opening it. If a page has garbled selectable text, enter its PDF page number under **Page to read from its image**. Otherwise, the app selects up to four pages with little selectable text. The choice clears after each request. OpenAI receives the selected images for transcription and a bounded excerpt of the resulting text for direction suggestions. Reviewers must confirm the wording against the original PDF page before registration. If the API request fails, the text-layer results and unreadable-page list stay available. Live testing requires a configured key and account access. Use with department data requires BDA approval of the endpoint and data handling. [OpenAI API data controls](https://developers.openai.com/api/docs/guides/your-data)

## Register and track a direction

1. Mark a candidate **Direction verified** and save the review. Enter the case reference, reviewer, responsible wing, officer and the deadline basis or reason the date is unconfirmed.
2. Select **Register direction**. Open the saved record in the [case register](http://127.0.0.1:8765/register). Dates are shown in the India Standard Time queue. The prototype flags verified dates that are overdue, due today or due within seven days. Unconfirmed dates have their own filter.
3. Record progress, reassign the direction or update the verified deadline. Completion and supersession require a supporting reference such as a memo or later order. The history records the operator-entered name, timing, reason, supporting reference and changed fields.

The register keeps selected source excerpts, verified entries and actions in local SQLite at `data/register.sqlite3`. The original PDF stays in memory during review. `--register-db` selects a different file for demo records. Keep both modes on loopback with public or approved anonymized material.

Open **Case compliance report** on a direction to print or save an internal snapshot of the verified directions for that case. It includes source excerpts, order fingerprints, assignments, action history, completion references, notices and related cases. In authenticated mode the report is available to Legal Cell reviewers.

For an open direction, Legal Cell reviewers can use **Record Legal Cell decision** to flag a pending decision or record comply, seek an extension, or appeal. Enter the verified legal review or limitation date when available and provide a supporting reference. **Legal decision pending** shows open records awaiting that decision. The original compliance deadline continues to drive compliance alerts. The case report retains the separate legal date, decision and supporting reference.

For a public or synthetic open direction in an AI-enabled session, use **Explain review priority** in the register. The result links to the verified deadline and any active contempt link. When both factors apply, OpenAI receives their categories and suggests one for the reviewer to check first. The register retains the verified facts and keeps action approval with the reviewer.

## Compliance overview

Open [Compliance overview](http://127.0.0.1:8765/oversight) to see open, overdue, critical/high contempt-risk, due-today, upcoming, unconfirmed and closed directions. Filter by wing, deadline priority, direction type, case age or contempt risk. Every open direction carries an auditable 0–100 contempt-risk score (`Critical`, `High`, `Medium`, `Low`) calculated transparently from verified register facts (overdue days, verified contempt links, pending Legal Cell decisions and case age). Counts use India Standard Time and count directions. Filing dates and direction types may be recorded at publication or corrected later with an audited reviewer action. Earlier records start as unclassified with an unconfirmed filing date.

Use **Executive compliance brief** on the overview page (`POST /api/oversight/brief`) to generate a grounded operational summary for the current filtered scope in **English** or **Kannada**. It works offline from verified register counts and optionally uses OpenAI when public or synthetic data is confirmed, respecting the signed-in account's RBAC scope and labeling every summary as decision support rather than legal advice.

**Recurring layouts** shows verified layouts shared by at least two distinct cases in the current scope and filters. Each case counts once per layout, even when it has several directions. Enter the verified layout name when registering a direction or use **Update case details** to add or correct it. The grouping normalizes capitalization and spacing.

In a local pilot, the Legal Cell can open the corresponding register record. Officers can open their assigned directions. The Commissioner sees totals across wings and each wing head sees totals for the named wing. Both leadership roles receive aggregate results. Deadline priority is determined from confirmed dates. The Legal Cell evaluates legal exposure.

To rehearse leadership access in the separate pilot database, add accounts with `python -B pilot_access.py add-user pilot-commissioner commissioner` and `python -B pilot_access.py add-user pilot-wing-head wing_head --wing "Legal Cell"`. Use the exact wing name used in the register.

## Rehearse panel advocate access

Create an advocate in the pilot database with `python -B pilot_access.py add-user pilot-advocate panel_advocate`. Sign in as a reviewer, open a direction and use **Panel advocate access** to grant access with an appointment or authorization reference. The assignment follows the case number across directions. The advocate has a read-only register and dashboard for assigned cases, including verified directions, deadlines and source excerpts. The reviewer can revoke an assignment with a reason. New requests use the revised scope and the grant and revocation stay in the audit history.

The rehearsal uses local pilot accounts. Department identity, panel onboarding rules and the approved extent of access remain part of BDA pilot approval.

## Link related cases

Open a direction in the case register and use **Related cases** to verify a pending case or contempt petition. Record the court case number and an order, docket or Legal Cell reference. Enter the same court case number on each direction from that case to share its links. The register accepts differences in capitalization, repeated spacing and spacing around slashes. Each active link can open a matching register record when one exists.

When OpenAI is enabled, **Compare cases with OpenAI** lets a reviewer select up to four other case records. Confirm that the chosen case numbers and excerpts are public or synthetic before sending them. A suggestion includes an excerpt from each record, checked against the stated source page. To record a link, confirm the relationship from the docket or an order and supply the supporting reference in the case-link form.

The Legal Cell can withdraw a link with a reason. The section retains the original verifier and the withdrawal history. Pilot officer accounts see deadline workflow on their assigned directions. The compliance overview counts directions whose case has at least one verified contempt-petition link. A link documents the association at review time. Live docket status still needs an authorized source.

## Deadline alerts

The [Alerts inbox](http://127.0.0.1:8765/alerts) uses India Standard Time. For an active direction with a verified compliance date, the assigned officer receives a notice when the deadline is within seven calendar days, due today or overdue. The Legal Cell receives an escalation when compliance is overdue. The Legal Cell also receives notices at the same intervals for separately verified legal review dates. Each notice has its own acknowledgment. The server checks dates every 30 seconds and refreshes the current notices when the inbox is opened.

Acknowledgment records who saw a notice and when. It leaves the direction open for action. Reassignment, date changes and reopening start a new alert cycle. Closed, moved or replaced notices leave the inbox and remain in the case history. The inbox uses local in-app notices. BDA's approved SMS and email delivery channels are separate integration requirements. [Problem brief, p. 9](../Government-First-Call-2/problem-briefs/call2-government-centric-problem-pack.pdf#page=9)

## Review a projected date

In order review or when updating a saved deadline, choose extracted wording and select **Preview date**. Enter the verified starting event date for a relative period. The preview handles supported explicit dates and adds elapsed calendar days, weeks or months to the supplied event date. The reviewer must choose **Use projected date**, verify it and save it with its basis. The register records the source phrase, starting event, calculation and approved date. Changes appear in the case history.

Use a manually verified date when the order depends on working days, a court closure, a compound interval, an ambiguous date, a missing event or a different counting rule. The calculation does not apply court calendars or resolve which rule governs a case. The General Clauses Act illustrates how a governing enactment can affect time computation. [India Code, sections 9–10](https://www.indiacode.nic.in/bitstream/123456789/2328/1/A1897-10.pdf#page=12)

## Rehearse reviewer and officer permissions

Pilot mode has a separate SQLite database, `data/pilot.sqlite3`. Create accounts interactively so passwords stay out of shell arguments and history. Use synthetic orders and a test roster for rehearsals.

```powershell
python -B pilot_access.py add-user pilot-reviewer reviewer
python -B pilot_access.py add-user pilot-officer officer
python -B server.py --port 8766 --pilot-db
```

Open [local pilot sign-in](http://127.0.0.1:8766/signin). The reviewer extracts, verifies, assigns and closes directions. The assigned officer can view those records and add progress notes. A case assignment change removes the former officer's access. In pilot mode the server records the signed-in account in the history and requires assignments to active officer accounts. Account names that were entered for demo records remain demo data.

Accounts use individually salted scrypt password hashes. Sessions expire after four hours and disabling an account ends its access. To disable a test officer, run `python -B pilot_access.py disable-user pilot-officer`. A custom database requires the same path in `pilot_access.py --db <path>` and `server.py --pilot-db <path>`. [OWASP password storage guidance](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)

This rehearsal mode uses a local username and password. Departmental use still requires an approved identity provider and MFA, encrypted transport and storage, alert channels, data authorization and operational acceptance.

## Capture pilot measures

Run `python -B pilot_metrics.py --db "data\pilot.sqlite3" --since YYYY-MM-DD` against a rehearsal register or a register authorized for measurement. Use the same activity start date for follow-up snapshots. The command reads a consistent snapshot and prints aggregate JSON with active directions, verified dates, dated assignments and overdue directions by current wing. It also counts register actions and the enabled reviewer and officer accounts that recorded them.

The lead-time statistic measures the creation of the first in-app officer notice for the current compliance deadline cycle in calendar days in India Standard Time. Positive days indicate creation before the due date. Compare baseline and follow-up snapshots for the same scope. Score extraction accuracy separately against Legal Cell labels. [BDA pilot evidence plan](../Government-First-Call-2/execution-map.md#testing-and-feasibility-study)

## Run and test

Use Python 3.10 or newer from this folder. The web server listens only on the local machine. It processes uploads in memory and the review export contains source excerpts.

```powershell
python -m pip install -r requirements.txt
python -B server.py --port 8765
```

Default text-only mode flags pages with little or no selectable text for manual review. Use the OpenAI option above for scan transcription. Page rendering uses Pillow and PDFium.

```powershell
python -m pip install -r requirements-test.txt
python -B -m unittest discover -s tests -v
```

End-to-end tests (`tests/test_e2e.py`) drive the whole workflow in a browser: review the sample order, project and verify dates, register directions, record actions and a contempt link, open the case report, acknowledge alerts and check the overview, brief, exports and the Kannada register. A second run signs in with MFA as reviewer, officer, commissioner, wing head and panel advocate and checks what each role can see and do. They use the same Playwright setup as the smoke tests.

Browser smoke tests (`tests/test_browser.py`) load every page in headless Chromium, in English and Kannada, and fail on any JavaScript error or missing file. They also run the sample order and check the phone layout. They are skipped unless Playwright is installed:

```powershell
python -m pip install -r requirements-browser.txt
python -m playwright install chromium
python -B -m unittest tests.test_browser -v
```

To recreate the synthetic PDF fixture after changing its test input, run `python -B tests/test_extraction.py --write-sample`.

## What is verified

- Automated tests in `tests/test_ai_automations.py` cover case/property metadata extraction, BDA wing and direction-type routing suggestions, transparent contempt-risk scoring, bilingual deterministic/OpenAI executive compliance briefs with outage fallback, and public/synthetic confirmation checks. Live browser runs on Revision 6 verified real BDA order metadata and wing routing (`22406.pdf`), English 3/3 extraction, Kannada page 5 numbered-passage extraction with `actor_mention: null` (3/4 automated due to a `gpt-5.4-mini` Kannada OCR glyph typo), and live English and Kannada AI executive briefs on `/oversight`.
- The local automated suite covers dashboard and case-link access, reassignment, audited changes and migration from earlier register and account schemas. Browser rehearsals verified role-specific views, filtering, case-link creation and withdrawal, case navigation and updated counts with synthetic data.

- Automated tests cover extraction, per-order OpenAI opt-in, structured response parsing, the register, pilot permissions, the case report, deadline notices and calendar projections. The API tests use controlled responses and verify source matching, refusal handling and fallback.
- Pilot tests check anonymous and cross-origin rejection, server-bound audit identity, officer visibility and action limits, reassignment, disabled-account access, login throttling, session expiry and logout. In the browser, a synthetic reviewer verified and assigned a direction. The assigned officer signed in and recorded progress, which appeared in history under the officer account.
- In a separate synthetic browser rehearsal, the reviewer inbox showed only the overdue escalation. The officer inbox showed the officer's upcoming and overdue notices. Both acknowledgments persisted under their respective accounts, and the officer acknowledgment appeared in the case history.
- In a synthetic browser rehearsal, a six-week preview left the review date blank until it was explicitly applied. A later receipt-date correction preserved both calculations in history. The labelled evaluation also verifies expected arithmetic on the English and Kannada scans and on one public-order period using supplied test event dates.
- A single authenticated browser rehearsal ran the synthetic PDF through review, date approval, officer assignment, progress, acknowledgment and the printable case report. The before-and-after metrics matched the recorded actions and notice history. [Rehearsal evidence](../Government-First-Call-2/execution-map.md#authenticated-rehearsal-on-11-december-2026)
- In a browser, the PDF chooser returned four candidates, the test review saved, and the JSON downloaded. A later browser test registered a synthetic direction, showed the due-date flag and saved a completion with its supporting reference. The closed record and action history remained visible after reload.
- A public Karnataka High Court BDA order exercised a quoted earlier decision and two distinct event-based periods on page 9. The prototype surfaced both periods and flagged the need to check which quoted directions the court adopted. This is a one-order spot check. [Order NC 2025:KHC:22406, pp. 9–10](https://orderlawstorage.blob.core.windows.net/judgements/high_court/year%3D2025/court%3D29_3/bench%3Dkarnataka_bng_old/KAHC010384072025_1_2025-06-26.pdf#page=9)
- A separate public High Court order revealed a missed current two-month direction and an unflagged six-month period from an earlier order. After the fix, the evaluator correctly found and classified both, as well as the page 5 restraint tied to a future event. [Order NC 2025:KHC:13300, pp. 4–5](https://orderlawstorage.blob.core.windows.net/judgements/high_court/year%3D2025/court%3D29_3/bench%3Dkarnataka_bng_old/KAHC010044742025_1_2025-03-28.pdf#page=4)
- Mocked OpenAI responses exercise the English and Kannada image-only examples, including per-order opt-in and review of the original page. The public-order study records source, actor and trigger gaps that the live evaluation should check. [Scan labels](fixtures/validation-labels.json) · [Public-order study](../Government-First-Call-2/public-order-study.md)

Run `python -B evaluate.py --public-order "C:\path\to\order.pdf"` for the three text-layer checks on 2025:KHC:13300. Pass `--study-dir "C:\path\to\orders"` for the three public orders listed in the study. Their filenames are `13300.pdf`, `22406.pdf` and `19388.pdf`. The runner checks all selected fingerprints before evaluation. [Court-order study and source PDFs](../Government-First-Call-2/public-order-study.md)

For a live comparison, add `--server-port 8767` after the AI launcher is running. The evaluator uses the local server's configured key. It checks the synthetic bilingual scan first, then the selected public orders. The output includes the text-only results and flags any model-added candidates. A failed model request stops the run before the remaining orders are sent. Use `--ai-model` instead when the key is already configured in the terminal running the evaluator.

The extractor uses deterministic patterns after text extraction or OCR. It can miss directions or include passages about earlier decisions. The labels cover selected findings and were used to fix the prototype, so their pass counts are regression checks. A deployment evaluation needs independently labelled, previously unseen orders and measured accuracy by language and scan quality. [Execution and evidence plan](../Government-First-Call-2/execution-map.md)
