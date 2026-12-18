# BDA PS 4 execution and application evidence

**Main goal.** Build an AI-powered solution for BDA Problem Statement 4. Read English and Kannada court orders, propose operative directions and deadline wording with source evidence, and surface case relationships and compliance priorities for the Legal Cell to verify. Use the register to assign and track verified actions. Demonstrate the product in an operational environment, document the results and submit the eligible application within the requested 48-hour buffer. [BDA brief, pp. 8–11](problem-briefs/call2-government-centric-problem-pack.pdf#page=8)

## Progress estimate as of 11 December 2026

**46% overall.** This is a working estimate of development, validation and filing using the project plan's existing weights.

| Workstream | Progress points | Evidence and remaining work |
| --- | ---: | --- |
| Prototype workflow | 27/30 | Text PDF review, verified calendar dates, alerts, case links, scoped views and a case compliance report. Legal decisions and legal reminders have separate dates and audit histories. The dashboard counts distinct cases grouped by verified layout. Field usability remains to be tested. |
| AI features | 11/25 | OpenAI covers direction suggestions, sampled scan transcription (lossless 2200px PNG + numbered transcript passages), related-record comparison, review-priority focus, and grounded English/Kannada executive compliance briefs. Deterministic + evidence-cited intake triage (`intake_triage.py`) extracts case/property/layout identifiers and proposes BDA wing routing with one-click pre-fill; auditable contempt-risk scoring (`executive_brief.py`) tiers open directions from verified signals. Live Revision 6 browser runs passed 3/3 on English, verified real BDA triage on `22406.pdf`, verified live EN/KN AI executive briefs, and passed 3/4 on Kannada (page 5 ruling recovered with `actor_mention: null`, minor `gpt-5.4-mini` Kannada OCR glyph noise remaining). Independent bilingual legal labels and Legal Cell risk-rubric sign-off remain pending. |
| Departmental deployment | 3/20 | Local account and role rehearsal. Obtain approved court-order and departmental interfaces, identity and MFA, hosting controls and alert delivery. |
| Operational study and TRL evidence | 3/15 | The repeatable engineering study passed eight checks on three public court orders. Independent labels, a field deployment, field baseline and observed outcomes remain outstanding. |
| Application and receipt | 5/10 | Official templates, company document tracker and an internal 18-slide docket. Complete declarations, affidavit, readiness evidence and filing. |

## AI work and acceptance

1. **Extract more actionable directions.** Use the OpenAI API for opted-in public and synthetic test orders. Show the page, exact excerpt and the proposed context. A reviewer confirms the responsible party, whether quoted or conditional wording applies and the verified date. Only approved dates can drive reminders. Department data requires BDA approval of endpoint access and handling.
2. **Suggest related records.** OpenAI compares up to four reviewer-selected cases using approved case numbers and source excerpts. Suggestions cite pages from both cases. The Legal Cell checks the relationship and supplies a supporting reference before saving a link. Local tests use mocked model output. Live accuracy and reviewer time still need measurement.
3. **Explain compliance priorities.** For an open direction with a verified contempt link, OpenAI can choose a review focus from the deadline status and the active link. The register shows both underlying facts and their source panels. The reviewer decides what action to take. Compare suggested priorities with the Legal Cell's approved triage criteria before the product displays any formal contempt-risk score.
4. **Measure incremental value.** Freeze a set of independently labelled unseen English and Kannada orders. Compare rules and model-assisted extraction on the same PDF text or verified transcription. Evaluate scan transcription against the original pages in a separate check. Record direction precision and recall, page attribution, deadline and actor accuracy, unsupported suggestions, and reviewer time. Report each language and scan-quality group separately.

## Planning and delivery map

| Stage | Work and accountable role | Evidence needed to pass |
| --- | --- | --- |
| 1. Prototype | Product engineering builds PDF intake, source-linked candidates, deadline phrases and a review screen. | **Built and tested.** Synthetic PDF, browser upload, reviewer disposition, export, repeatable tests and a spot check against a public BDA order. [Prototype](../bda-prototype/README.md) |
| 2. Evaluate extraction | Engineering and a bilingual legal reviewer collect permitted examples, label cases independently and resolve disagreements. | **Engineering checks underway.** Selectable text is evaluated locally with rules. Scan transcription and AI suggestions use the OpenAI API when configured. Public-order checks cover current, historical and event-linked directions. Live OpenAI testing and independent bilingual labels remain open. [Public-order study](public-order-study.md) · [Regression labels](../bda-prototype/fixtures/validation-labels.json) |
| 3. Build the officer workflow | Engineering adds authenticated shared queues, case and property identifiers, assignment, supporting evidence, reminder rules, status and audit history. The Legal Cell approves directions, date triggers and changes. | **Local workflow tested.** Reviewers can approve date projections and retain the source and corrections. The dashboard groups deadline priorities by wing, direction type and case age. Legal Cell, officers, Commissioner, wing heads and panel advocates have scoped views. The Legal Cell can grant or revoke read-only case assignments for advocates with an audit reference. Departmental identity, approved SMS and email delivery, and BDA acceptance remain open. [Compliance overview](../bda-prototype/README.md#compliance-overview) · [Panel advocate access](../bda-prototype/README.md#rehearse-panel-advocate-access) · [Alert policy](../bda-prototype/README.md#deadline-alerts) |
| 4. Prepare departmental integration | BDA and the applicant agree on the pilot environment, authorized intake and eOffice integration, operating procedures and data handling. | Named operational sponsor and users, approved data and integration terms, and required access controls. Verify MFA, encryption, India residency, retention and handling of sensitive records. |
| 5. Demonstrate in use | The operational sponsor reviews the versioned release with real users in the agreed environment. Compare usage and outcomes with a baseline. | Dated operational records and release ID, an authorized reference, verified use cases, results and sign-off or other corroboration sufficient to substantiate TRL 7. |
| 6. Prepare and file | The applicant validates eligibility, official records, signatures, docket and live form. The authorized applicant files once. | **Internal docket drafted.** It uses the template's 18-slide sequence and shows the tested local product, milestones and a proposed budget. Filing requires valid company records, notarized affidavit, compliant docket, operational evidence, approved declarations and a verified submission receipt within the buffer. [Editable draft](docket/BDA-PS4-solution-docket-draft.pptx) · [Company and filing register](submission-tracker.md) |

## Testing and feasibility study

The Legal Cell can record verified links to pending cases and contempt petitions, open associated register records and withdraw links with an audit reason. The dashboard exposes verified contempt links and counts distinct cases for recurring layouts within the selected scope. A synthetic rehearsal verified that two directions in a single case count once. Live docket status and a Legal Cell-approved risk rubric remain open. [Related-case workflow](../bda-prototype/README.md#link-related-cases)

A synthetic browser rehearsal verified that the Legal Cell can flag a pending decision, find it in the review queue and record an appeal with a separate verified legal date. The Legal Cell can acknowledge a legal review reminder independently of a compliance notice. Automated tests cover the supporting reference, concurrent edits, officer access and preservation of pre-existing compliance acknowledgments. The recorded choice, legal date and reminder history appear in the case report. Departmental rules for verifying and monitoring legal limitation dates remain part of pilot acceptance. [Register workflow](../bda-prototype/README.md#register-and-track-a-direction) · [Deadline alerts](../bda-prototype/README.md#deadline-alerts)

Set aside a reference sample independent of material used to refine extraction. Include clean text PDFs, low-quality scans, English and Kannada, several directions in one order, conditional receipt dates, explicit dates, prior orders quoted or adopted, and cases with unclear or absent dates. A legal reviewer should record operative status, actor, page, quoted wording, deadline, and whether the clock depends on an event outside the PDF. Preserve reviewer disagreement and its resolution.

Measure direction precision and recall, deadline phrase extraction, correct source attribution, false responsibility assignments and wrong or missing trigger references. Keep model or rule extraction measurements separate from human verification and downstream workflow results. In an operational trial, compare verified assignments, actual alert lead time, overdue items and usage by wing against the agreed baseline. Proposed release gates include no calendar entry from an unverified date and no active direction without a responsible officer and a source reference. Confirm quantitative acceptance thresholds with BDA before the trial.

Use the local metrics command to record a dated baseline and follow-up snapshots. The register supplies active directions, verified dates, dated assignments and overdue items by current wing. Its notice history supplies creation lead time for the first in-app compliance notice in each active deadline cycle. The Legal Cell and sponsor should retain approved evidence of any external delivery and independently score extraction accuracy. The register's aggregate activity counts show recorded actions by enabled accounts. [Pilot measures](../bda-prototype/README.md#capture-pilot-measures) · [Indicative success measures](problem-briefs/call2-government-centric-problem-pack.pdf#page=10)

### Authenticated rehearsal on 11 December 2026

On the current build, a reviewer uploaded the synthetic PDF fixture and approved a projected date from a hypothetical receipt date. The reviewer assigned the direction and recorded a separate legal review checkpoint. The assigned officer recorded progress and acknowledged the compliance notice. An unassigned officer received neither access to the direction nor its notice. The printable reviewer report retained the progress entry, acknowledgment and legal review reference.

| Measure | Empty rehearsal register | After the browser run |
| --- | ---: | ---: |
| Active directions with a verified due date and an enabled officer | 0 | 1 |
| Recorded register actions | 0 | 3 |
| Enabled reviewer and officer accounts recording an action | 0 | 2 |
| Calendar days of lead time for the first in-app officer notice | Unmeasured | 2 |

This rehearsal used synthetic data and text-only extraction. The pilot sponsor should repeat the workflow in the approved environment and document the participating users, observed results and accepted release. [Rehearsal setup and measurement](../bda-prototype/README.md#capture-pilot-measures)

The current local demo is available while its server is running. It starts with three synthetic directions across two cases, a recurring layout and a separate legal review notice. [Demo review page](http://127.0.0.1:8768/) · [Demo overview](http://127.0.0.1:8768/oversight)

### Versioned local prototype

Release `BDA-PS4-local-prototype-2026-12-11-r6` adds source-cited case/property metadata extraction and BDA wing routing pre-fill (`intake_triage.py`), auditable contempt-risk scoring (`0–100`, `Critical / High / Medium / Low`) and grounded English/Kannada AI executive compliance briefs (`executive_brief.py`, `/api/oversight/brief`), lossless 2200px PNG scan rendering, and the quashing actor prompt fix. The 473,413-byte ZIP has SHA-256 `82d70b2ebe0f444cf8165cd108ae81f50db4f3370da5055a113b3f85f2ddb9d9`. A clean extraction verified all 47 file checksums, 36 runnable unit tests under Python 3.12 (including 5 new AI-automation suites; `test_extraction.py` requires optional `reportlab`), all eight public BDA checks (`13300.pdf`, `22406.pdf`, `19388.pdf`), and all three English report checks. Live browser runs on port 8771 (`gpt-5.4-mini`) verified `22406.pdf` metadata/wing routing, English 3/3, Kannada page 5 numbered-passage extraction with `actor_mention: null` (3/4 automated due to a `gpt-5.4-mini` Kannada OCR glyph typo), and live English and Kannada AI executive briefs on `/oversight`. [Download current local prototype](release/BDA-PS4-local-prototype-2026-12-11-r6.zip) · [Validation study](public-order-study.md)

Revision 5 (`BDA-PS4-local-prototype-2026-12-11-r5`) added numbered source passages for transcribed pages, the English ruling fix and the server's optional OpenAI startup check. The 456,744-byte ZIP has SHA-256 `57f83bd39a751ce458f8780a1aefc5665c1ee63118ccf1041f02a6daa980684a`. Live browser reruns on 11 December 2026 passed 3/3 on English and 3/4 on Kannada with 0 discarded suggestions. [Revision 5 archive](release/BDA-PS4-local-prototype-2026-12-11-r5.zip)

Revision 4 was tested from a clean extraction with 57 passing tests. Its SHA-256 is `bc37af67c0e2c8df7f4dbad273dfe35241f9e55bbaa1640641b3227eeee71a60`. [Revision 4 archive](release/BDA-PS4-local-prototype-2026-12-11-r4.zip)

Revision 3 was tested from a clean extraction with 55 passing tests. Its SHA-256 is `51b0ae663885e236b689b066f5909cf08ad9e2577047637d62098f740a17e5b7`. [Revision 3 archive](release/BDA-PS4-local-prototype-2026-12-11-r3.zip)

Revision 2 was tested from a clean extraction with 53 passing tests. Its SHA-256 is `2ca24b9b043fdac03fc8b5bf2ceb8bcca5de10c39ed735e3fd3f0c5c932b71c0`. [Revision 2 archive](release/BDA-PS4-local-prototype-2026-12-11-r2.zip)

The preceding release `BDA-PS4-local-prototype-2026-12-11` is the package used for the register recovery rehearsal below. Its SHA-256 is `329f7ff2a5ea8acb1c27f44b439f05dded7c7c769ec6f7eabc7629882d13c933`. [Release used in the recovery rehearsal](release/BDA-PS4-local-prototype-2026-12-11.zip)

The latest study covered two public regression orders and one newly reviewed 91-page judgment. It confirmed a receipt-based direction and distinguished a quoted historical period on the controls. It also exposed missing links to an adoption clause, an incorrectly suggested actor for a restraint and a missed quashing disposition in the new judgment. Mocked API tests exercise the English and Kannada scan workflow. Live model quality, independent legal labels and operational performance remain to be measured. [Public-order study](public-order-study.md) · [Checks and source orders](../bda-prototype/README.md#what-is-verified)

### Register recovery rehearsal

On 11 December 2026, a recovery test using the versioned prototype took a consistent SQLite snapshot while the synthetic pilot register had committed transactions in its write-ahead log. The separate copy passed database integrity and foreign-key checks. It preserved the source excerpts, officer assignment, legal review date, verified case link, advocate grant and notice acknowledgment. An assigned synthetic account signed in after recovery, and an unassigned account still had an empty queue. An action recorded in the primary register after the snapshot stayed outside the restored copy.

Run the rehearsal commands from the `bda-prototype` folder and choose a new destination in the approved storage location. SQLite's backup operation includes committed changes in the write-ahead log. The stored database includes the register, audit records and account hashes. Keep the original court PDFs in their permitted document store.

```powershell
@'
from contextlib import closing
from pathlib import Path
import sqlite3

source = Path(r"data\pilot.sqlite3").resolve(strict=True)
destination = Path(r"data\pilot-recovery-check.sqlite3")
destination.touch(exist_ok=False)
with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as primary:
    with closing(sqlite3.connect(destination)) as copy:
        primary.backup(copy, pages=64)
        if copy.execute("PRAGMA integrity_check").fetchone() != ("ok",):
            raise SystemExit("Integrity check failed. Recreate the copy under a new filename.")
        if copy.execute("PRAGMA foreign_key_check").fetchone() is not None:
            raise SystemExit("Relationship check failed. Recreate the copy under a new filename.")
'@ | python -B -
```

On an unused loopback port, start `python -B server.py --port 8770 --pilot-db data/pilot-recovery-check.sqlite3`. Sign in afresh and check a known case, assignment, most recent action and acknowledgment. Record the snapshot time and reconcile any later actions against the primary register before deciding whether the copy is suitable for recovery. Agree retention and recovery targets with BDA before an operational trial.

## Deadline and filing decision

Call 2 closes **22 December 2026 at 5:00 p.m. IST**. The requested internal cutoff is **20 December 2026 at 5:00 p.m. IST**. The official brief requires an operationally validated solution at TRL 7 or above. The current build can be demonstrated locally, and operational deployment evidence remains outstanding. **The application is unsubmitted.** A field deployment and its verification are required before a truthful eligibility declaration. Portfolio or demo material can support a discussion with a pilot sponsor. [Official Call 2 page](https://eitbt.karnataka.gov.in/startup/public/172/government-first-initiative-%28call-2%29/en) · [BDA eligibility, p. 10](problem-briefs/call2-government-centric-problem-pack.pdf#page=10)
