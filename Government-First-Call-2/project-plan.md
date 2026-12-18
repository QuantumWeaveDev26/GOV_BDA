# BDA court order compliance project plan

**Selected challenge.** Government-Centric Solutions PS 4, AI-Based Monitoring of BDA's Compliance with Hon'ble High Court Orders in Disposed-of Cases. Bangalore Development Authority (BDA) is the user department. This is the only challenge listed under BDA in Call 2. The project starts from scratch. [Official Call 2 page](https://eitbt.karnataka.gov.in/startup/public/172/government-first-initiative-%28call-2%29/en) · [BDA problem brief, pp. 8–11](problem-briefs/call2-government-centric-problem-pack.pdf#page=8)

The PDF intake and review prototype is implemented. See the [prototype instructions](../bda-prototype/README.md) and the [execution and acceptance map](execution-map.md) for the build status and proof needed at each stage.

## Problem statements on the portal

| Challenge | What the department needs |
| --- | --- |
| **Government-Centric PS 4 · BDA** | Find directions BDA must carry out after a High Court case is disposed of. Verify deadlines, assign officials and track action, evidence and escalation. |
| **Government-Centric PS 7 · Greater Bengaluru Authority** | Reach property owners with unpaid tax dues in multiple languages, record payment intent and route disputes and corrections to officers. Citizens pay through the corporation's channels. |
| **Urban Sustainability PS 13 · Predictive Maintenance of Civic Infrastructure** | Detect defects in roads, drains, streetlights and other civic infrastructure before failure and prioritize repairs. |
| **Urban Sustainability PS 12 · Predictive Urban Flood Management** | Combine rainfall, drainage and location data to forecast flood or waterlogging risk and help officials respond early. |

The alternatives are relevant to Bengaluru civic operations. PS 4 is the route for a BDA-owned project. The government and urban tracks each have their own form. [Government-Centric pack, pp. 8–11, 17–19](problem-briefs/call2-government-centric-problem-pack.pdf) · [Urban pack, pp. 13–14](problem-briefs/bengaluru-sustainability-summit-2027-urban-pack.pdf#page=13)

## What BDA wants built

Today, tracking relies heavily on manual files moving among the Legal Cell, panel advocates and BDA wings. A disposed case can still contain time-bound directions concerning compensation, allotment, land, documents or a decision on a representation. BDA wants one verified register of those directions, who owns them, when action is due and what evidence shows completion. [BDA problem brief, pp. 8–10](problem-briefs/call2-government-centric-problem-pack.pdf#page=8)

1. **Ingest orders.** Start with manually supplied public orders involving BDA or approved anonymized examples. Accept text PDFs and English and Kannada scanned orders. Plan for approved eCourts or case-status intake, certified copies, eOffice and BDA record integration. Partner access and connector details need confirmation. [Official Karnataka High Court eCourts entry point](https://hcservices.ecourts.gov.in/ecourtindiaHC/index_highcourt.php?dist_cd=1&stateNm=Karnataka&state_cd=3)
2. **Extract directions with evidence.** Capture case and order identifiers, parties, property references, addressees, operative directions and the exact deadline wording. Each suggestion shows its source page and excerpt. One order can create multiple directions. Identify unclear scans and incomplete fields for review.
3. **Verify with the Legal Cell.** Every direction and date needs reviewer approval before entering the live calendar or sending an alert. Store the verified event that starts each clock, such as receipt of a copy, where the order specifies it. Route missing triggers, ambiguous wording, extensions, stays and later orders for review. A separate review queue flags where the Legal Cell needs to decide whether to comply, seek an extension or appeal. Limitation entries require legal verification.
4. **Assign, alert and close.** Assign a verified direction to a wing and officer. Track action-taken reports and supporting evidence. Provide calendar alerts, escalation, and role-based views for the Legal Cell, Commissioner, wing heads and panel advocates. Add approved email and SMS connectors during the pilot.
5. **Link cases and report risk.** Link related pending cases and contempt petitions using verified identifiers. Show overdue items, approaching deadlines, unresolved assignments and repeat issues. Explain risk flags through visible factors. Retain the history of reviews, corrections, status changes and escalation.

Keep the first version to public or approved anonymized data. For departmental data, BDA requires India residency, end-to-end encryption, MFA, role-based access, auditability and no AI training on BDA data. Agree with BDA on hosting, where decryption can take place for OCR, access, model retention, subcontractors and incident handling before private data is ingested. The product supplies decision support for human review. [BDA requirements, pp. 9–11](problem-briefs/call2-government-centric-problem-pack.pdf#page=9) · [MeitY data protection rules and enforcement schedule](https://www.meity.gov.in/documents/act-and-policies/digital-personal-data-protection-rules-2025-gDOxUjMtQWa)

## Development feasibility from scratch

| Stage | Working estimate | Deliverable |
| --- | --- | --- |
| Workflow and data design | 1 week | Agree what counts as a BDA direction, map officer roles, define the review queue, and prepare a small labelled evaluation set of public and synthetic documents. |
| Prototype, including initial design | 3–5 weeks total | One workflow from PDF upload through cited extraction, reviewer approval, assignment, dashboard and test reminders. Test English and Kannada scans separately. |
| Field-pilot readiness | 8–12 weeks total | Harden access and audit, validate date rules, add approved integrations and alerts, and prepare an acceptance dataset and deployment runbook. Assumes two engineers and regular bilingual legal reviewer input, with timely access and onboarding. |
| Demonstrate product in an operational setting | After a field deployment and sufficient usage | Record the stakeholder, release, actual workflow, source-linked evaluations and observed outcomes. The paper plan, prototype and engineering calendar do not establish TRL 7. |

The 8–12 week figure is a delivery estimate. Department access, procurement and any field-pilot start date are unknown. If later awarded, plan a first work-order milestone by days 45–60 around integration, baseline and controlled testing, and a second around day 90 around live adoption, validation, handover and completion review. [Docket template, slide 16](official-templates/solution-docket-template.pptx)

## Pilot brief for the BDA sponsor

The proposed trial would follow newly received Karnataka High Court orders through the Legal Cell and one participating wing. The reviewer checks the operative direction, responsible party and deadline against the order. The officer acknowledges reminders, records progress and supplies a completion reference. The Legal Cell reconciles the register with its established workflow during the trial. The initial evaluation can use public orders involving BDA and approved anonymized samples. Access to internal or sensitive records requires the department's agreed confidentiality and data terms. [BDA challenge brief, pp. 9–11](problem-briefs/call2-government-centric-problem-pack.pdf#page=9)

The prototype is ready for a walkthrough. The engineering study passed eight selected checks across three public orders. In a separate synthetic rehearsal, a Legal Cell reviewer assigned a direction and the officer received an in-app notice two days before the test deadline. Live OpenAI validation and use in a BDA environment remain pending. [Public-order study](public-order-study.md) · [Authenticated rehearsal](execution-map.md#authenticated-rehearsal-on-11-december-2026)

### Decisions before starting

| Owner | Decision and evidence |
| --- | --- |
| BDA operational sponsor | Nominate one wing, responsible officers and a bilingual Legal Cell lead. Agree the review period, the existing workflow to use as the baseline, and who will confirm the results. Record written approval and the scope. |
| BDA Legal Cell lead | Define what counts as an operative BDA direction, how the reviewer verifies dates and orders that amend or stay a deadline, and which alerts to escalate. Approve evaluation samples and acceptance thresholds for each language and scan-quality group. |
| BDA IT and data owners | Approve court-order intake, officer access, MFA, alert channels, and any eOffice or docket integration. Document India data residency, encryption, audit access, retention and whether the model endpoint may process each data class without model training. |
| Applicant engineering lead | Record the software version, extraction settings and model used. Rehearse role restrictions, notifications and recovery before admitting approved operational records. Keep paper or existing-system tracking available if the pilot is interrupted. [Local recovery procedure and results](execution-map.md#register-recovery-rehearsal) |

### What the trial would measure

| Measure | How to collect and compare it |
| --- | --- |
| Direction and deadline accuracy | Freeze orders before evaluation. Have bilingual reviewers label independently and reconcile differences. Score candidate precision, recall, page attribution, responsible party and exact approved date. Track unreadable pages, missing triggers, unsupported suggestions and reviewer corrections. Use the same orders for text-only and model-assisted comparison. Include unknown receipt dates, amended orders or stays, duplicates, untimed directions and OCR errors in identifiers. |
| Assignment and source coverage | Report the share of all active directions with both an enabled officer and a verified due date. Show the same count against the subset with a verified due date to isolate assignment gaps. Identify directions awaiting date verification. Confirm an audit entry and source for every verified task. An unverified date never generates a dated compliance notice. |
| Alert lead time | Compare in-app notice creation and, where approved, provider delivery against the verified due date. Report timely notice creation, timely delivery and delivery failures using the records available for each channel. Report median lead time in calendar days. Keep legal review dates distinct from court compliance dates. |
| Overdue workload and adoption | Capture baseline and follow-up for the same wing, time window and case cohort. Report open and overdue directions, any overdue items resolved, and the number of participating reviewers and officers who recorded actions. Explain changes to scope or dates before comparing results. |

Save dated results and discrepancies, the approved release and environment, actual user activity and the sponsor's assessment. The local metrics export provides register snapshots. The Legal Cell's labelled orders and approved delivery records supply evidence outside the register. Use the completed operational record to assess whether a TRL 7 declaration is supportable before filing. [Pilot measurement guide](../bda-prototype/README.md#capture-pilot-measures) · [Filing evidence](submission-tracker.md#evidence-required-for-the-filing-decision)

## Draft request for a BDA pilot contact

The applicant approved the message below. It was sent to `startupcell@karnataka.gov.in` from the Brandmint team account on 11 December 2026 at 1:28 p.m. IST. A programme officer or BDA pilot sponsor has yet to be identified. [Verified sent email](https://mail.google.com/mail/u/5/#sent/QgrcJHsTnPnLMTfXLLvPCffBsMTVSGMvHvG) · [Startup Karnataka contact details](https://registration.eitbt.karnataka.gov.in/KarnatakaReg_WebNew/public/index.php/LandingPage/policies_schemes)

If the applicant already has a contact at BDA, use that route for pilot sponsorship and keep the readiness evidence question with KITS. Bengaluru Urban district also lists the BDA Secretary’s office at `secy@bdabangalore.org` for organizational routing. The listing identifies the office. Pilot authorization still requires a named BDA sponsor. [Bengaluru Urban government directory](https://bengaluruurban.nic.in/en/department/bangalore-development-authority/)

**Subject** — BDA Problem Statement 4 pilot contact and TRL evidence

Dear Startup Karnataka team,

We are developing a prototype for Government First Call 2, BDA Problem Statement 4, on monitoring compliance with High Court orders. The local prototype shows source-linked directions for Legal Cell review, assignment and deadline tracking. Testing to date covers public court orders and synthetic examples. Operational validation is pending.

Could you direct us to the BDA Legal Cell or officer authorized to discuss a limited operational trial and approve its scope, users and data handling? We can demonstrate the workflow using public or synthetic orders during an initial walkthrough.

Could KITS also confirm which evidence it accepts at application to demonstrate TRL 7, including who may corroborate operational use and what deployment records or results to provide? If validation cannot be completed before the Call 2 deadline, is there a route to discuss a trial for a future opportunity?

Regards,  
[Applicant representative]

## Call 2 submission

The official deadline is **22 December 2026 at 5:00 p.m. IST**. The requested 48-hour cutoff is **20 December 2026 at 5:00 p.m. IST**. BDA's brief requires a product already validated at TRL 7 or above at application. Starting from scratch makes this project a **no-go for Call 2** on current facts. Keep the company documents ready and use the build plan to reach eligibility for a future opportunity. [Official Call 2 page](https://eitbt.karnataka.gov.in/startup/public/172/government-first-initiative-%28call-2%29/en) · [Company document register](submission-tracker.md)
