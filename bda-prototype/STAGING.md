# BDA PS4 staging runbook

Install Python 3.13 and Node.js with npm on Windows. Run from bda-prototype in this release. Use public or synthetic orders for the rehearsal. The listener is loopback-only. Keep the database and retained PDFs in a separate state directory when comparing builds.

## Role rehearsal

Run the following in PowerShell after installing the staging dependencies with ./start-staging.ps1 -Test. Choose a unique password of at least 15 characters for each account and enroll each secret separately in an authenticator. The setup command skips enrolled users on rerun. Never put the keys in a screen recording.

    ./.staging-venv/Scripts/python.exe pilot_access.py --db data/rehearsal/pilot.sqlite3 setup-roles
    ./start-staging.ps1 -StateDirectory data/rehearsal -Port 8781

Use http://127.0.0.1:8781/signin after the OTP changes. This isolated register is for sample orders only.

* mock-legal verifies directions and dates, assigns an officer, records the legal decision and exports packets.
* mock-engineering and mock-land see only their individually assigned work. Choose the matching wing during assignment.
* mock-commissioner sees aggregate risks and dates. The overview polls every 30 seconds when visible and idle with the brief closed.

The Calendar menu shows verified dates within each role's scope. Legal review dates are available to the reviewer. The authenticated server launcher rejects external model processing. This local Windows rehearsal provides no cloud residency or contract certification.

## Staging gateway

Run integrations.py with the staging Python and --db data/rehearsal/pilot.sqlite3. The default is a local JSON preview. Treat exported packets as sensitive. Use --kind efile, --kind draft or --kind legal-record with --direction ID. Use --kind notices for current unacknowledged SMS and email reminders and overdue escalations. The authenticated reviewer can also download document packets in the register.

The vendor-neutral bda.bridge.v1 payload needs an approved intermediary. Before enabling delivery, map createEFile and draftForApproval to the issued eOffice contract and resolve the existing file number from the case and direction. Map upsertLegalRecord to BDA identifiers. Map deadlineNotice recipients to verified phone and email directories. Validate authentication, callback receipts, retention, region and template approvals in the agency sandbox. Native NAPIX compatibility and two-way synchronization are unverified.

Only after approval configure BDA_EOFFICE_URL and BDA_EOFFICE_TOKEN, BDA_RECORDS_URL and BDA_RECORDS_TOKEN, or BDA_NOTICES_URL and BDA_NOTICES_TOKEN in the operator process. Use an India-only HTTPS gateway with redirects disabled. Never commit credentials. The privileged operator can append --deliver for one submission or --kind notices --deliver --watch for a one-minute loop. The gateway must deduplicate Idempotency-Key across retries. A 2xx response records gateway acceptance locally. Confirm actual filing or delivery separately with the recipient system. No gateway is enabled on startup.

## Launch and test

1. Run start-staging.ps1 -Test, then start-staging.ps1 -Port 8780.
2. In a second terminal create a reviewer and officer with .staging-venv/Scripts/python.exe pilot_access.py --db data/staging/pilot.sqlite3 add-user USERNAME ROLE. The command prompts for passwords. For each user, run .staging-venv/Scripts/python.exe pilot_access.py --db data/staging/pilot.sqlite3 enroll-mfa USERNAME from the Windows account running the server. Enter the setup key in an authenticator app and confirm its code. Wait for the next code before signing in. The launcher requires MFA. Windows DPAPI protects secrets under the enrolling Windows profile. Restore tests must use the same profile.
3. Open http://127.0.0.1:8780/signin. As reviewer, open the sample order, verify the source and deadline, and assign it to the officer. Use a synthetic due date within a week.
4. Run staging_delivery.py --db data/staging/pilot.sqlite3 with the staging interpreter. Repeat to confirm no duplicate captures. The sandbox stores email and SMS messages in staging_messages.
5. As officer, record progress and acknowledge the alert. As reviewer, attach a sample supporting PDF, save an action with its reference, and reopen the attachment from history. Check the case report. Capture pilot_metrics.py snapshots before and after.
6. Run staging_intake.py on a batch of approved exported PDFs. Exact hash matches are duplicates within a batch. Same extracted case reference and different hash require Legal Cell review of both orders.

## Local processing and export

The staging launcher uses local Tesseract with English and Kannada models. Choose Read every page as an image to reprocess the entire Kannada report. Open OCR transcripts to check each page and engine confidence against the original. A specific page can be re-read in single-page mode. The default handles sparse pages. The external AI launcher is a separate demo path. The local staging path sends no documents to an LLM. The operator must verify the hosting location, encryption and backup destinations.

Choose multiple PDFs to queue them and review one at a time. Select the source and enter its reference before opening the order. For direct public PDF links, run staging_intake.py --url URL --inbox data/staging/inbox with the staging interpreter. Repeat --url for more documents. The command rejects redirects, non-allowlisted hosts and invalid orders. Select the downloaded PDFs in Review order. The official case-search and authenticated portal workflows still require approved access.

Every saved review in authenticated mode records the account, time, decision and evidence. Reopen the same PDF to view previous decisions. Use the reviewer-only eOffice staging JSON download on a registered direction to export that record and review history for the entire source order. Validate the schema with BDA before transfer. In Review order, open Find a Bengaluru High Court judgment. Use KAHC010044742025 or KAHC010384072025 with judgment year 2025. Select an order to download it directly from the public AWS archive for the Bengaluru bench. The archive may lag the court and the search displays up to 100 entries per CNR and judgment year.

In Record Legal Cell decision, choose the applicable period after checking any special law. The [Limitation Act](https://www.indiacode.nic.in/bitstream/123456789/1565/5/A1963-36.pdf) presets cover Articles 116(a), 117 and 124. The calculator excludes the start day and adds the verified net exclusions once. Supply all consecutive closure dates at expiry for the Section 4 reopening adjustment. The server recomputes the result on confirmation. The recorded legal date is separate from the order compliance date. Other rules and court-specific extensions require manual verification.

## Intake mapping

| Source | Fields to carry into review |
| --- | --- |
| Karnataka High Court | Case number, citation, order date, source identifier, PDF and hash. Retrieve the individual order from the docket. |
| Certified copy | Case number, document reference and Legal Cell-verified receipt date. |
| eOffice | File/version identifier, document reference and received or diarised date. |
| BDA case register | Case identifier, wing, officer, related case references and supporting references. |

Live adapters require authorized interfaces and confirmed field mappings. The Kannada switch covers common static labels. Dynamic workflow copy remains in English. For live OCR use the existing OpenAI launcher or the paired evaluator with an authorized key and public inputs. Preserve the existing labelled evidence and compare each language separately.

## Backup and rollback

Stop staging and back up the whole state directory, including the SQLite database and PDF store. Start the candidate build against a copy. To roll back, stop the candidate and start the previous release against the pre-release state. Verify role access, a source PDF, recorded actions and alert history after recovery. Reconcile actions made after the backup before reusing restored state.

## TRL 7 evidence

Obtain a named operational sponsor and approval for the environment, users, data and integrations. Record the release, environment, dates, actual users and observed workflows. Have the Legal Cell independently label unseen bilingual orders and approve deadline and risk criteria. Verify identity and MFA, encryption, India residency, retention, AI handling and live alert delivery. Measure extraction accuracy, verified assignments, alert lead time, overdue items and adoption against the baseline. Retain sponsor corroboration and confirm acceptable evidence with KITS.

## Respondent discovery and structured review

In Review order, open Find a Bengaluru High Court judgment and choose Find disposed cases. The index covers the Bengaluru bench and matches Bangalore Development Authority, Bengaluru Development Authority and BDA on the respondent side of the title. It filters the public eCourts-derived archive for DISPOSED and refreshes cached matches hourly. Orders with other disposal labels, omitted respondents or recent publication dates may be absent. A selected PDF is downloaded on demand. The official search links require interactive verification. Public PDF links without redirects are supported. For session-bound documents use the PDF upload and select its source.

The review JSON contains structured_order and page-sourced evidence. For archive matches the decision date comes from the index. Other PDFs need a recognizable heading and disposition for an inferred date. Proposed actions require review. The registered Legal Cell decision supplies the eOffice action type. OCR paragraphs include bounding boxes in rendered image pixels. Local rules detect numbered clauses, conditional directions, property identifiers and receipt periods. No model training was performed.

The dashboard counts calendar days to a verified compliance date in India time, marks approaching items from seven days out, separates today and overdue, and highlights writ petitions. Expand the risk explanation to view score factors. These are workflow priorities. Legal Cell reviewers determine applicability and legal exposure. The appeal filing date remains separate.

## Public BDA judgment demonstration

Run ./.staging-venv/Scripts/python.exe public_orders.py after dependencies are installed, then ./start-staging.ps1 -Demo and open /oversight#public. The build downloads Karnataka Bengaluru bench metadata from the public eCourts-derived High Court archive mirror for 2018–2026. It samples up to 30 WA and 145 WP records, newest first within each type, restricted to DISPOSED and the BDA respondent title filter. Local year files and PDFs are cached under data/public. Use a fresh data/public directory for a new snapshot. No PDFs or register databases are published in Git.

The public tab counts distinct case references. Layout filters count mentions across the PDF, including addresses and citations. Eight-week flags require extracted direction wording. Projections require a single explicit period from today, an unconditional BDA mention and the archive disposal date. An elapsed projection requires follow-up. It cannot establish that the order remains unfulfilled. Review the PDF, receipt evidence, stays and action history before registering a direction. The verified tab alone drives operational alerts.

Expand a direction to export a preview. Open the case to verify it. The register export uses the latest progress, completion, reopening or supersession event for the action note. Preview packets cannot be submitted through the bridge. The staging schema at /efile.schema.json uses BDA field names. The diagram at /integration distinguishes the implemented outbound adapter from a proposed return path. Confirm the API version, NIC identifiers, gateway mapping and callback contract with the onboarding team before use.

## Official downloads and review evidence

Use [Detailed Search](https://judiciary.karnataka.gov.in/rep_judgment.php) for the Bengaluru bench. Enter Bangalore Development Authority as respondent and select an order-date range of up to three months. Complete the portal challenge, check disposition and download the judgment. [eCourts full text](https://judgments.ecourts.gov.in/pdfsearch/?p=pdf_search/index&state_code=29~3&dist_code=1) also finds mentions, so inspect the respondent block and the final order. A missing judgment or a reference in the appeal column needs independent verification.

From this folder, use the original downloads with these example commands. This is an operator-assisted import. Metadata checks do not authenticate a PDF or confirm disposal status.

```powershell
python -B public_orders.py --official "$HOME/Downloads/KAHC010164122026_2.pdf" Karnataka-HC WP/7642/2026 KAHC010164122026 2026-10-06
python -B public_orders.py --official "$HOME/Downloads/BDA-eCourts-WP-35393-2026.pdf" eCourts WP/35393/2026 KAHC010780362026 2026-12-09
```

Select **Official downloads** in the public dashboard. A direct copy takes precedence over the same case in the archive. The local snapshot on 17 December 2026 has 159 distinct cases including these two. WP 2494/2025 listed CCC 85/2026 in the High Court results. Its judgment retrieval failed. Keep the link unverified until status is confirmed.

Both examples require receipt evidence for the three-month period. Check the precise trigger and any separate fixed appointments against the PDF. Do not count public previews as confirmed arrears. Neither example validates OCR on real Kannada annexures. The bilingual scan fixture exercises local OCR and rule-based extraction.

Reviewers should compare highlighted wording with the original, including surrounding paragraphs. Ambiguous or unmatched text requires manual checking. The demo persists reviews under a shared demo identity. Use authenticated pilot mode for attribution. Save approval again after editing the direction or date. SQLite triggers protect review and event history against ordinary edits and deletions. New review receipts form a SHA-256 chain per PDF. A database administrator could replace the history. Independently retained, write-protected receipts and backups are required for stronger assurance.

See [developer evaluation](STUDY.md) for the public Kannada corpus, accuracy measurements and validation limits.

## Public archive monitor

On a connected demo workstation run python public_orders.py --sync 2026 --limit 10 for one refresh. Add --watch to repeat hourly until stopped. Use one writer at a time. The source is the public S3 archive mirror. Only missing Bengaluru disposed WP/WA previews are added. Existing CNRs and cases are skipped. Start a new year explicitly when needed. Review the output for failures or stale upstream metadata and refresh the dashboard after a pass. Captcha-protected direct searches still require portal interaction. Keep the isolated pilot offline and import authorised exports there.

The English and Kannada switch stores only a language preference in the browser. Legal source text, entered notes, case identifiers and evidence remain in their original language. Some diagnostic and specialised text remains in English.

## Deadline delivery rehearsal

Run notification_delivery.py against the staging register and an approved private contacts JSON. The top-level keys are officer usernames or legal-cell. Each maps to email, sms and/or whatsapp contact values. Keep this file and the database outside Git. Use E.164 numbers, including +91, and test recipients who opted in.

The worker previews destination counts by default. With --deliver, email uses Resend and SMS or WhatsApp uses Twilio. Configure BDA_RESEND_FROM and BDA_RESEND_KEY for email. Configure BDA_TWILIO_ACCOUNT_SID, BDA_TWILIO_AUTH_TOKEN and BDA_TWILIO_SMS_FROM or BDA_TWILIO_WHATSAPP_FROM for messaging. Use a verified email sender and a sender or sandbox approved for the receiving country. Test WhatsApp recipients must join the sandbox and meet its current messaging rules. These external providers require approved network and data arrangements before use with institutional records.

Schedule a single worker on the authorised network once credentials are available. SQLite claims each current alert using the case, date, tier, notice type, recipient and channel. It suppresses repeated sends, checks the latest alert before claiming, and cancels queued events whose dates or tiers became stale. A sent message cannot be recalled. Provider acceptance and the returned message ID are recorded in notification_logs. Use the provider delivery console for delivery confirmation. A rejected, ambiguous or interrupted send requires reconciliation before any retry. Do not run both outbound bridges against the same test.

## Public batch intake

Run python batch_orders.py --folder PATH --destination data/batch-intake, or use --urls PATH with one allowlisted public court PDF URL per line. Select --ocr when the intake includes image-only PDFs. The folder command stages extracted JSON and keeps the source PDF by SHA-256. It links different PDF hashes under one case number as possible revised orders, which can also be connected, supplementary or duplicate-format orders. Legal Cell decides which operative direction prevails. The batch does not create approved register directions or send reminders.

The approved register preview exposes the proposed NIC payload and related case links. See EOFFICE-MAPPING.md. The archive mirror, authorised direct URL intake and manual certified-copy upload remain available. The pilot starts with public or anonymised material. Departmental credentials and approved NIC mappings are obtained through the pilot process.

### Mumbai SMS and notification controls

All outbound deadline, assignment and bridge notices default to paused. Dashboard scans and sandbox captures continue. Set BDA_NOTIFICATIONS_ENABLED=1 only after checking current destinations and approved contacts, then recreate the service. Existing eligible deadlines can send immediately. Past assignment emails are not replayed. Enable BDA_EXTRA_REMINDERS=1 for additional reminders at 3 days and 1 day within the 7-day window. Each scan selects the current window only. Acknowledging a due-soon notice suppresses remaining reminders in that phase. Due today and overdue remain separate phases.

For direct AWS SMS set BDA_SMS_PROVIDER=sns, BDA_SNS_SENDER_ID (six letters), BDA_SNS_ENTITY_ID and BDA_SNS_TEMPLATE_ID. Add the approved +91 mobile under sms in the contacts map. Use an EC2 instance role with Mumbai publish access. Verify sandbox recipients separately. Confirm domestic routing with AWS and register the exact message template before enabling. The message format is `BDA deadline notice. {phase}. Due {YYYY-MM-DD} IST. Check your register.` Missing settings do not fall back to Twilio. Use only one delivery path for each recipient.

Run python notification_delivery.py --db PATH --contacts PATH for a dry run. An accepted SNS message ID records submission only. With CloudWatch success and failure logging and scoped logs:FilterLogEvents access, run python sns_sms.py --db PATH --account ACCOUNT_ID --hours 48 to reconcile carrier reports. Carrier success does not establish that the recipient read the SMS. Check ambiguous outcomes before retrying.

### Delivery and evidence checks before operational use

Run the following in the KAVACH container. The checks do not register destinations or send messages.

    python -B pilot_checks.py --db /app/data/staging/pilot.sqlite3 --orders /app/data/staging/orders
    python -B notification_delivery.py --db /app/data/staging/pilot.sqlite3 --contacts /app/deploy/contacts.json
    python -B sms_probe.py

The first command opens SQLite read-only. Retain its dated JSON alongside the release ID and the signed independent observations. Compare the source hashes and review chain counts with the previous export. Investigate missing receipts, disabled officer assignments and dates lacking starting-event evidence. The checks cannot certify legal correctness or operational acceptance.

For SNS, pass the approved E.164 number in KAVACH_TEST_MOBILE to the operator process only. Register and verify it separately in the Mumbai sandbox. Keep verification codes out of logs. The probe checks sandbox membership and opt-out status. Only after explicit approval of international routing for a synthetic test, run the last command with --send-approved-ildo-test. This command bypasses the scheduled delivery pause for one fixed test message only. It never reads the case register. Preserve /app/data/staging/sms-probe.sqlite3 across runs. A previous attempt, including an uncertain send, blocks another attempt to that number. Match the returned MessageId to the SNS delivery status in CloudWatch and confirm handset receipt separately. Do not enable case notifications over that route.

For SES use a sender on an organisation-controlled domain verified in Mumbai. Enable Easy DKIM, publish the issued CNAME records and check signing status. Verify DMARC alignment using a received message. If using custom MAIL FROM, configure the exact MX and SPF records issued by SES on the dedicated subdomain. Do not change the organisation's inbound mail exchanger. The SES adapter rejects gmail.com and googlemail.com From addresses. For separately approved Gmail testing use authenticated smtp.gmail.com with the same mailbox, TLS and an app credential held outside Git. A test through the Gmail web account does not validate the application SMTP connection.

smtp_configured reports setting presence. smtp_blocker reports local configuration errors. Neither proves DNS authentication or inbox placement. Verify the destination folder, SPF, DKIM and DMARC before enabling assignments. SES SMTP acceptance IDs use the ses: prefix. A smtp: ID is a local message reference only.
