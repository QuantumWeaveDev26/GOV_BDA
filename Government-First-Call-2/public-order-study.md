# BDA court-order extraction study

Engineering review on 11 December 2026. The three public Karnataka High Court PDFs were selected to exercise different document structures. The first two are regression controls used during prototype development. The third is a newly reviewed case with many quoted historical directions. The expected findings below were recorded before this run.

| Order | Expected review findings | Source |
| --- | --- | --- |
| 2025:KHC:13300 · WP 2520/2025 | On p. 4, the BDA Commissioner and Additional Land Acquisition Officer must decide the representation within two months of receiving a copy of the order. On p. 5, the respondents must refrain from further action relating to the petitioners' land until then. The three- and six-month periods on pp. 4–5 refer to the earlier proceedings. | [Order PDF](https://orderlawstorage.blob.core.windows.net/judgements/high_court/year%3D2025/court%3D29_3/bench%3Dkarnataka_bng_old/KAHC010044742025_1_2025-03-28.pdf#page=4) |
| 2025:KHC:22406 · WP 18142/2025 | Page 10 adopts the quoted decision's terms. Its operative passage on p. 9 gives the petitioners the option to submit a fresh representation within two weeks of receiving the certified copy. If they submit it, BDA has four months thereafter to consider it. Coercive steps are restrained until consideration. A reviewer should have both the passage and the current order's adoption clause. | [Order PDF](https://orderlawstorage.blob.core.windows.net/judgements/high_court/year%3D2025/court%3D29_3/bench%3Dkarnataka_bng_old/KAHC010384072025_1_2025-06-26.pdf#page=9) |
| 2026:KHC:19388-DB · WP 21551/2022 | On pp. 90–91, the court quashes the challenged instruments and preserves the Civil Court's consideration of title. The disposition sets no BDA compliance deadline. The directions with fixed April 1992 dates on pp. 10–11 are from earlier proceedings. | [Order PDF](https://images.assettype.com/barandbench/2026-06-13/92jxmp2z/KN_Prakash_v_State_of_Karnataka.pdf#page=90) |

For each PDF, check usable evidence for the actor, action, duration, triggering event and source page. An affirmative result requires the correct action and scope. A historical deadline offered for the current case is a review risk even when the excerpt is accurate. Event-based due dates require the verified event date. The text-only baseline reads the PDF text layer and applies deterministic rules. This study covers engineering behavior on a small purposefully selected sample.

## Text-layer results

| Order | Candidates | Observed behavior |
| --- | ---: | --- |
| 2025:KHC:13300 | 3 | Found the two-month period, the receipt trigger and the cross-page restraint. Marked the six-month period as historical. The named officials remain visible in the excerpt, while the actor field gives only the authority name. A reviewer must resolve the restraint's ending event from the adjoining direction. |
| 2025:KHC:22406 | 12 | Found both periods and marked the four-month duty conditional. The four-month trigger remains the unresolved word *thereafter*. The restraint excerpt appeared with the petitioners as actor and no ending event. The document-level adoption warning fired. The candidates reference p. 9 without linking to the adoption clause on p. 10. |
| 2026:KHC:19388-DB | 0 | Produced no spurious deadline and warned the reviewer to read the document. Also missed the operative quashing on p. 90. This demonstrates a coverage gap for orders that dispose of the matter without assigning an explicit timed action. |

Keep the actor and trigger under reviewer control for these cases. Use this set in the first live OpenAI comparison to check whether structured suggestions recover the quashing disposition, distinguish adopted terms from historical text, and link the conditional four-month deadline to its triggering filing. Score the live results against the labels above, including incorrect responsibility and deadlines. Obtain independent Legal Cell labels for a separate sample before reporting accuracy or readiness for a pilot.

No AI inference or OCR ran for this study. Both text-only regression cases and the new case reported zero transcribed pages. After disabling the legacy local OCR path, the three labelled pre-existing checks for 2025:KHC:13300 also passed through the text-only evaluator.

## Post-study regression run

The previously missed quashing decision appears on p. 90 of 2026:KHC:19388-DB with a source excerpt and an empty deadline list. An explicit final-order introduction ends the inherited quote flag when the PDF's earlier quotation has no closing delimiter. The p. 9 restraint in 2025:KHC:22406 now shows consideration of the representation as its ending event and leaves the unnamed actor for verification.

The two p. 9 periods and the restraint carry a separately labelled source for the possible adoption clause on p. 10. The four-month period retains the source word *thereafter* and now shows the conditional filing as the starting event to verify. The date stays unconfirmed until a reviewer verifies the event date. With a synthetic filing date of 1 December 2026, the calculator previews 1 April 2027. Unresolved references still require manual date verification. A synthetic API test covers retaining both source pages in the register and case report.

## Kannada relative deadline regression

The current source recognizes attached relative-period wording such as `ಮೂರು ತಿಂಗಳಲ್ಲಿ` (within three months), `ಎರಡು ವಾರಗಳಲ್ಲಿ` (within two weeks) and `ಆರು ದಿನಗಳಲ್ಲಿ` (within six days). Synthetic regression checks confirm that the app retains the exact wording and requires a verified starting event and date before projecting a due date. All 52 automated tests and the eight existing checks across three public orders passed after the fix.

The bilingual e-ILR series is a candidate source for paired English and Kannada judgments. Obtain the paired PDFs and have a bilingual legal reviewer label the operative paragraphs and deadline triggers before measuring accuracy. The current Kannada regression uses synthetic wording. [Court circular on the bilingual e-ILR series](https://cdnbbsr.s3waas.gov.in/s3ec017b66e8931c93da8c88a0a8b6dec6/uploads/2024/03/2024032620.pdf#page=1)

### Paired public judgment baseline

The r2 prototype was tested on the English and Kannada versions of *Rekha Jain v. State of Karnataka*, Criminal Appeal No. 749 of 2022, [2022] 3 S.C.R. 558. This Supreme Court pair provides real bilingual PDF input outside the BDA case set. In both report versions, the final discussion on PDF page 5 quashes proceedings against the appellant only as to the stated Section 420 offence. It establishes no BDA task or deadline. [Official Supreme Court judgment](https://api.sci.gov.in/supremecourt/2020/26444/26444_2020_11_1503_35730_Judgement_10-May-2022.pdf) · [Archive provenance](https://registry.opendata.aws/indian-supreme-court-judgments/)

| Input | Selectable text | Text extraction result |
| --- | --- | --- |
| [English report PDF](https://indian-supreme-court-judgments.s3.amazonaws.com/data/pdf/year=2022/english/2022_3_558_562_EN.pdf) | Five pages | Four candidates on pages 1 and 4 from background and reasoning. No final disposition or deadline extracted. |
| [Kannada report PDF](https://indian-supreme-court-judgments.s3.amazonaws.com/data/pdf/year=2022/regional/2022_3_558_562_KAN.pdf) | Five pages with Kannada characters. Several words are split or distorted in the text layer. | No candidates extracted. The app prompted the reviewer to read the source. |

Use these two files as a model evaluation case. Check that each suggested disposition cites PDF page 5, preserves the limited scope and adds no deadline or BDA assignment. Have a bilingual reviewer confirm the Kannada reference label before scoring accuracy. The paired PDFs were tested with OpenAI disabled.

Save the two report PDFs with the filenames in the links. From `bda-prototype`, run `python -B evaluate.py --paired-dir "C:\path\to\reports"` for text results. Add `--server-port 8767` after starting the current AI-enabled source to compare against OpenAI. The runner checks both fingerprints before contacting the server, starts with the synthetic bilingual scan and requests image transcription for the selected Kannada page. It checks source page, quashing wording, the 420 reference, and the absence of a current deadline or a BDA candidate. A bilingual reviewer still checks the meaning and precise scope of the ruling.

The current source lets a reviewer opt in and select **Page to read from its image** for PDFs with garbled selectable text. The Kannada report was retested with page 5 selected and a mocked provider. The app sent only the page 5 image to the mock and warned the reviewer when it returned no usable transcription. Testing extraction quality from a live OpenAI response remains open.

The English report SHA-256 is `b819be9373dbc722dab11065be57ee6a86b0eec95852bb0c11ecbbccabeae3d7`. The Kannada report SHA-256 is `f3c320cfc98295876e7f3e73f2bbc3017171c9448a859d011e9a8e868a68fb54`.

## Case-history printout intake check

The public court case-status printout for WP 31982/2013 contains daily entries from different hearings. Before the fix, the prototype returned five candidates from the printout, including one with hearing-related deadline wording. The current source recognizes the printout header and asks for the individual order PDF. Retesting the same 21-page file confirmed that it stopped before generating candidates or calling the model. All 53 automated tests and eight existing public-order checks passed. [Public case-status printout](https://images.assettype.com/barandbench/2024-12-04/nog1y596/Sheriff_Constructions_vs_BDA.pdf#page=1)

The check covers the observed header format when it appears as selectable text on the first page. The Legal Cell should confirm that the individual uploaded order is the relevant disposed-of order before recording an obligation.

## First configured OpenAI attempt

The browser-facing server reported OpenAI enabled on 11 December 2026. The first request with the synthetic sample returned four rule-based candidates and an unavailable OpenAI status. The earlier server version did not identify the cause. Updated diagnostics return a safe category for API, network and response errors. The same synthetic sample can be rerun after restarting the launcher.

A direct Windows host check reached `api.openai.com` over verified TLS and returned HTTP 401 for an unauthenticated request to the Responses endpoint. The check sent no key or order data. The application on port 8767 still reports AI configured on an older build. The current launcher is needed to confirm credential and model access with the synthetic test and obtain its diagnostic result. [OpenAI authentication reference](https://developers.openai.com/api/reference/overview/)

### Live retest after the server restart

The restarted server on port 8767 confirmed AI was configured. On the live run, OpenAI returned HTTP 400 for the synthetic bilingual image-only PDF and a separate selectable-English synthetic PDF. The scan produced no transcription in either language. The English text sample retained four rule-based candidates. The runner stopped before sending the paired public judgments. The application did not receive a usable AI result.

The source was updated to send simpler strict schemas while retaining local checks for source pages, exact excerpts and response lengths. The next restart loaded the change, and the synthetic scan still received a general HTTP 400. Its two language checks remained unsuccessful. The paired public judgments were again skipped. The exact cause of the provider rejection remains unresolved. [Structured Outputs schema guide](https://developers.openai.com/api/docs/guides/structured-outputs?api-mode=responses#supported-schemas)

For a more specific provider response, run `& 'C:\GOV_BDA\bda-prototype\start-openai.ps1' -CheckApi` in a separate PowerShell window. It prompts for the key securely and sends a fixed connectivity test without uploading an order or stopping the existing server. The console output masks key values that the provider might include in an error.

An initial attempt to run the connectivity check from regular PowerShell failed before making an API request because several installed Python paths were passed to the call operator. The current launcher selects one executable. A host check with four available Python installations reached the API and reported the expected authentication error for a deliberately invalid fixture key. To run the bilingual study after a successful connectivity check with the same masked prompt, add `-PairedDir "C:\path\to\reports"` using the two fingerprinted report PDFs above.

### Completed live bilingual run

On 11 December 2026 the updated launcher accepted the key and ran the fingerprinted documents directly against `gpt-5.4-mini`. All three model calls for direction suggestions completed. Eight of nine checks passed.

| Input | Live result |
| --- | --- |
| Synthetic bilingual scan | Both pages were transcribed. The English and Kannada direction and deadline checks both passed. |
| Public English report | Two of three checks passed. The app discarded one model suggestion it could not verify against the PDF text and missed the expected page 5 ruling. It proposed no current deadline or BDA candidate. |
| Public Kannada report | All four checks passed. OpenAI transcribed the selected page 5 image, and an AI suggestion matched the Section 420 ruling on that page. It proposed no current deadline or BDA candidate. |

The direct launcher run verifies live API access and this limited document set. The web server path and the English ruling extraction need separate retesting. Independent bilingual review and departmental operational validation remain pending.

### English page-break regression

The English report splits the final quashing sentence across PDF pages 4 and 5. Running headers, margin labels and a reporter note interrupted the text, and the rules required an order heading that this report does not have. The extractor now removes that recognized report furniture and locates the explicit quashing when the court's own present-disposition wording precedes it. It links both page excerpts and keeps the ruling without an assignee or deadline. Earlier quoted rulings are excluded by the regression test.

The original English PDF now passes all three checks in text-only mode. The text-only Kannada run still needs live image transcription to recover the ruling. All 57 automated tests and the eight previous BDA public-order checks passed.

### Edge rerun of the updated app

On 11 December 2026 the two public PDFs were uploaded in Edge through the AI-enabled web app on port 8771. Both browser exports matched the fingerprints of the labelled documents.

| Report | Checks passed | Result |
| --- | --- | --- |
| English | 3 of 3 | Candidate D05 recovered the Section 420 ruling and linked both pages 4 and 5. It proposed no current deadline or BDA assignment. OpenAI suggestions returned HTTP 400, and the verified text fallback supplied the ruling. |
| Kannada | 2 of 4 | It proposed no current deadline or BDA assignment. OpenAI returned HTTP 400 for page 5 image transcription and for direction suggestions. No page was transcribed and the ruling was missed. |

The Kannada report passed all four checks in the earlier direct launcher run. The reason for the web server's HTTP 400 remains unverified.

For the next browser run, start the app with `& 'C:\GOV_BDA\bda-prototype\start-openai.ps1' -Port 8771 -VerifyApi`. The server sends fixed synthetic text with the same structured direction schema and model object it uses for uploads. An API rejection is reported with a redacted diagnostic before serving any upload requests. A host check with a deliberately invalid fixture key showed the expected authentication rejection and confirmed that no review service started after the failed check.

The Administrator PowerShell startup check reproduced HTTP 400 and the masked prompt displayed one character. In a separate host probe, both the installed and bundled Python runtimes reached OpenAI and returned HTTP 401 for printable dummy keys. Passing a literal Ctrl+V character as a synthetic credential reproduced the exact generic HTTP 400. That evidence is consistent with the classic PowerShell window receiving the shortcut as input. The current code rejects control characters and embedded whitespace locally. Use Paste in the regular Windows Terminal window to run the authenticated check. The actual entered credential was neither inspected nor recorded.

### Authenticated Edge rerun after the startup check

After the regular Windows Terminal startup check succeeded, both public reports completed OpenAI-assisted review in Edge on port 8771. Their browser exports matched the labelled fingerprints. The previous HTTP 400 did not recur in this run.

| Report | Checks passed | Live browser result |
| --- | --- | --- |
| English | 3 of 3 | The Section 420 ruling appeared in candidate D05 with exact source excerpts on pages 4 and 5. No current deadline or BDA assignment was suggested. The rules supplied D05 and OpenAI contributed other source-matched candidates. |
| Kannada | 3 of 4 | OpenAI transcribed the selected image on page 5. No current deadline or BDA assignment was suggested. The expected ruling did not appear in the accepted candidates. Three suggestions were discarded because their excerpts did not match the supplied source text. |

Kannada page-image transcription is now verified through the browser. Kannada ruling extraction still needs a repeatable pass and independent bilingual review. In the earlier direct launcher run, that same Kannada ruling check passed.

### Numbered source passages for transcribed pages

The current source presents transcribed pages as numbered passages. OpenAI can return a page and passage number, and the app copies the accepted passage directly from the transcript. A text quote without a passage number still has to match the page. Invalid references are discarded, and the reviewer must verify any transcribed evidence against the original PDF before registering it. A mocked run exercised the Kannada passage selection through the application server.

### Live Revision 5 browser rerun

On 11 December 2026, after restarting port 8771 on the Revision 5 source (`gpt-5.4-mini`), both fingerprinted public reports completed live OpenAI review in the browser and were scored from their exported JSON files.

| Report | Checks passed | Live Revision 5 browser result | Export |
| --- | --- | --- | --- |
| English | 3 of 3 | `D05` recovered the Section 420 quashing ruling linked across pages 4 and 5. No current deadline or BDA link was proposed; 1 unverifiable AI suggestion was discarded. | [r5 English export](evidence/live-browser-2026-12-11/r5-browser-english.json) |
| Kannada (page 5 scan) | 3 of 4 | Numbered-passage selection succeeded with **0 discarded suggestions** (`warnings: []`). Page 5 was transcribed and both operative passages (`D01` Section 420 quashing; `D02` appeal allowed) were accepted with the scan-review confirmation checkbox active. No deadline or BDA link was proposed. The strict automated ruling label missed for two reasons: `gpt-5.4-mini` transcribed `ರದ್ದುಪಡಿಸಲಾಗಿದೆ` as `ರದ್ದುಪಡಿಸಲಾಗಿದದೆ`, and populated `actor_mention` with the accused (`ಅರೋಪಿ-ರೆಹಬ ಜೈನ್`) instead of `null`. | [r5 Kannada export](evidence/live-browser-2026-12-11/r5-browser-kannada.json) |

### Revision 6 AI automation upgrades and live browser rerun

To address both the Revision 5 Kannada findings and additional BDA Problem Statement 4 capabilities while preserving exact-evidence and human-review safeguards, Revision 6 added:

1. **Evidence-backed case metadata and BDA wing routing (`intake_triage.py`):** Extracts page-cited case references, neutral citations, order dates, survey numbers, site numbers and layout names, and proposes a responsible BDA wing and direction category with the matched evidence cue and one-click registration pre-fill.
2. **Auditable contempt-risk scoring and bilingual AI Executive Compliance Brief (`executive_brief.py`, `oversight.py`, `/api/oversight/brief`):** Scores open directions transparently (`0–100`, `Critical / High / Medium / Low`) from verified register signals and generates grounded English or Kannada executive summaries under existing role-based access rules, explicitly marked as decision support and not legal advice.
3. **Kannada OCR and actor hardening (`ai_extraction.py`, `extraction.py`):** Instructed OpenAI to leave `actor` empty on quashing/no-task dispositions and upgraded page image rendering from 1800px JPEG to lossless 2200px PNG.

Live browser verification on port 8771 (`gpt-5.4-mini`) confirmed:

| Check | Outcome | Observed live Revision 6 result | Evidence |
| --- | --- | --- | --- |
| Real BDA order `22406.pdf` (text-only) | Pass | Extracted `WRIT PETITION NO. 18142 OF 2025 (p. 1)`, `Nadaprabhu Kempegowda Layout (p. 7)`, `SY.NO.188`, `Sy Nos.86 and 93/5`, and site numbers; routed to **Land Acquisition · Representation or application** (`cue: preliminary notification`). | Live UI verified |
| Public English report (`2022_3_558_562_EN.pdf`) | 3 of 3 | Fingerprint matched; extracted `Criminal Appeal No. 749 of 2022`; `D05` recovered the Section 420 quashing across pages 4 and 5 and routed to **Legal Cell · Other direction** (`cue: quashed`); no deadline or BDA link. | [r6 English export](evidence/live-browser-2026-12-11/r6-browser-english.json) |
| Public Kannada report (`2022_3_558_562_KAN.pdf`, page 5 scan) | 3 of 4 | Fingerprint matched; page 5 transcribed (`openai_transcribed_pages: [5]`); `D01` recovered the page 5 Section 420 quashing with **`actor_mention: null`** (quashing actor fix verified live), no deadline, no BDA link, and the scan-review confirmation checkbox active. Even with lossless PNG, `gpt-5.4-mini` transcribed the Kannada verb as `ರದ್ದುಪಡಿಸಿತಲಾಗಿದೆ` rather than exact `ರದ್ದುಪಡಿಸಲಾಗಿದೆ`, so the strict automated substring check remained `false`. | [r6 Kannada export](evidence/live-browser-2026-12-11/r6-browser-kannada.json) |
| Compliance Overview (`/oversight`) bilingual AI brief | Pass | **Contempt risk** filter and **Critical / High risk** metric rendered cleanly; both **English** and **Kannada** OpenAI executive briefs generated on `gpt-5.4-mini`, stayed grounded in verified zero counts, and displayed localized non-legal-advice disclaimers. | Live UI verified |

All eight text-layer checks across `13300.pdf`, `22406.pdf` and `19388.pdf` continued to pass, and automated tests covering intake triage, contempt-risk scoring, bilingual executive briefs, AI extraction, alerts, case links, deadline projections and pilot RBAC passed (36/36 runnable tests under Python 3.12; `test_extraction.py` requires optional `reportlab`). Independent bilingual legal labels and BDA operational validation remain pending.

## Repeatable comparison

Save the three public PDFs from the source table as `13300.pdf`, `22406.pdf` and `19388.pdf` in one folder. From `bda-prototype`, run `python -B evaluate.py --study-dir "C:\path\to\orders"`. The three PDFs passed all eight selected text-layer checks. These are engineering regressions on orders already used to improve the prototype.

To compare against OpenAI, restart the AI launcher and add `--server-port 8767`. The study checks English and Kannada transcription on the synthetic scan before sending the selected public orders. The report keeps the text-only baseline, source-matched model suggestions and any API failure distinct. The runner checks the document fingerprints before making its first AI request. [Regression labels](../bda-prototype/fixtures/validation-labels.json)

## Source fingerprints

| Order | SHA-256 |
| --- | --- |
| 2025:KHC:13300 | `275e65e4cf6f9918b57546974e13037f73600797e104aa581e192d210c2c3ccf` |
| 2025:KHC:22406 | `bc38821a231f61eccfb04b5f6ef1cb5884e160deb456753be940ef94001485a2` |
| 2026:KHC:19388-DB | `9901078c5c412441fe47f3e133fed3c77344218cce4dbedfe960ed2f6c766e02` |
