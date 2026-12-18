## Developer evaluation on 18 December 2026

The 159 public High Court PDFs were fingerprinted and processed before enriching fields with portal metadata. The indexed reference matched 154 case numbers and 148 disposal dates. Four case mismatches involved other leading references and one index entry contains an extra "of". Eleven dates were left blank. A judgment date inferred from a heading requires reviewer confirmation.

The first 20 orders sorted by document SHA-256 were checked using selected wording from their final paragraphs. Before tuning, 15 of 18 direction checks and 7 of 11 period and trigger checks passed. After tuning, 18 of 18 and 11 of 11 passed. Both negative controls produced no structured directions. One positive check expects an unspecified trigger. This does not evaluate every direction, assignment, statutory limitation or false positive. These cases were used in development.

The separate Kannada set contains one page each from 21 annexures across 11 public National Green Tribunal filings. See fixtures/tribunal_scans.json for URLs, SHA-256, one-based PDF pages and labels. EA 10/2023 annexure N was rotated clockwise for OCR. The selection includes BDA material and other Karnataka records. It does not establish performance on High Court annexures.

The original local OCR matched 34 of 42 selected Kannada phrases after NFC, whitespace and joiner normalization. Structured extraction found all 17 selected survey references across five pages, counting a repeated number once per page. Three additional numbers on scan 07 were unscored. These are developer-selected checks. They do not measure character accuracy or precision. Visually check the land index and gazette in particular.

### Reproduce

Use the staging Python environment and npm dependencies from STAGING.md. Restore the indexed case snapshot and the two direct downloads before running the order study. The pinned order sample must be present. The first scan run downloads public files. Further runs reuse local originals.

~~~powershell
python -B scan_study.py --download
python -B order_study.py
python -B study_report.py
python -B -m unittest discover -s tests
~~~

Open data/scan-study/index.html locally. Keep the full study folder together. Use scan_study.py --rescore only for rechecking labels against stored OCR. Run the full study after changing the engine. PDFs, recordings, OCR transcripts and databases stay outside Git.

### Validation still required

Use a separate, unseen set of approved BDA orders and scanned annexures. Record independently labelled directions, dates, triggering events, action types and expected officer assignments. Demonstrate MFA, upload, correction, approval, assignment, escalation, action proof, eFile export and audit recovery in the target environment. Record the environment, build hash, reviewer role, deviations and sign-off. Local tests cannot establish operational readiness or the TRL 7 eligibility stated in the BDA brief.

## Mumbai candidate build

The larger 3500-pixel render limit recovered two printed Kannada terms on the land index. Raw OCR found 36/42 selected phrases (85.7%). Applying every suggestion in a scoring simulation found 37/42 (88.1%). All 17 selected survey references were present. Five phrase checks still fail even with suggestions. All 21 pages were reprocessed. These scores describe only the selected checks on this development set.

The bilingual Tesseract weights are unchanged. A separate logistic ranker scores candidate readings of common Kannada administrative terms. Run python train_kannada.py to reproduce its 345 training examples from curated pairs, synthetic character substitutions and negative examples. No order text is sent to an external model. The reviewer can compare suggestions with the raw OCR transcript. These hints do not change evidence, extracted deadlines, direction text or registration. The 20 proposed term readings have not been individually validated by a reviewer.

The Windows bundle installed locally with no package index, passed a real scan check with a temporary MFA reviewer, and the CloudFormation template passed cfn-lint for ap-south-1. No AWS account, private AMI, endpoints, regional logs, cloud restore or operational pilot have been verified. See cloud/README.md.

## Bilingual UI and second Kannada study

The version 2 suggestion ranker uses 585 labelled or synthetic training examples, including errors seen in the development set. Rerunning the 21-page study produced 36/42 raw and 37/42 simulated assisted matches, unchanged. A separate trial with native Tesseract and tessdata_best Kannada also returned 36/42 raw. The deployed app retains the local bilingual engine.

Ten different pages from overlapping source filings yielded 34/40 selected raw Kannada word matches and 35/40 simulated assisted matches. The words were chosen during development. Neither sample establishes 98% accuracy or independent verification.

Run python probe.py to recreate the blind transcription ZIP and paired local predictions. Preserve the ZIP with data/scan-study/probe-output.json before rerunning. Have independent Kannada readers transcribe the PDFs without viewing predictions. Adjudicate differences and unreadable characters. Run python score_transcripts.py PATH_TO_COMPLETED_FOLDER on the extracted PDF and UTF-8 text pairs. Scoring uses Unicode NFC, joiner removal, collapsed whitespace and code-point Levenshtein distance over the entire mixed-language transcript. Report raw and simulated assisted character error rates separately. A 2% or lower CER cannot establish legal field accuracy. Check survey subdivisions, site numbers, conditions and dates independently on previously unseen BDA orders.
