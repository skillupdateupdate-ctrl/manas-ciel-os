# MANAS-CIEL · Genesis operational vault

110 guides. Each includes a deliverable and a verification step.

## Cloud infrastructure

### 001 · Colab GPU runtime

Open colab.research.google.com and run a small CPU baseline before requesting an accelerator. Save outputs before disconnect.

**Output** — Runtime comparison

**Verify** — Open the saved artifact on another device and verify access restrictions.

### 002 · Kaggle notebooks

Open kaggle.com/code and check the available accelerator allowance. Publish only synthetic examples.

**Output** — Reproducible notebook

**Verify** — Open the saved artifact on another device and verify access restrictions.

### 003 · Hugging Face Spaces

Choose a CPU demo at huggingface.co/spaces and check current hardware terms before enabling ZeroGPU.

**Output** — Public demo brief

**Verify** — Open the saved artifact on another device and verify access restrictions.

### 004 · GitHub Actions cron

Open Actions → Daily autopilot, review the workflow and inspect its most recent run.

**Output** — Daily briefing log

**Verify** — Open the saved artifact on another device and verify access restrictions.

### 005 · Streamlit Community Cloud

Check the deployed branch, dependency logs and session isolation at share.streamlit.io.

**Output** — Deployment checklist

**Verify** — Open the saved artifact on another device and verify access restrictions.

### 006 · GitHub Pages portfolio

Review docs/index.html and the sample downloads for private information.

**Output** — Portfolio preview

**Verify** — Open the saved artifact on another device and verify access restrictions.

### 007 · Cloudflare Workers and Pages

Preview a static page on pages.cloudflare.com and check request limits before publishing.

**Output** — Edge hosting plan

**Verify** — Open the saved artifact on another device and verify access restrictions.

### 008 · Codespaces

Check included hours and storage before opening github.com/codespaces. Stop unused sessions.

**Output** — Development budget

**Verify** — Open the saved artifact on another device and verify access restrictions.

### 009 · Cloudflare Tunnel

Review identity controls and access scope before sharing a private demo. Keep records private.

**Output** — Access review

**Verify** — Open the saved artifact on another device and verify access restrictions.

### 010 · Turnstile and Cap

Design a form with server verification, minimum retention and an accessible fallback.

**Output** — Form acceptance checklist

**Verify** — Open the saved artifact on another device and verify access restrictions.

## Media and Shorts

### 011 · Five-part yt-script

Draft two openings, a turn, evidence beats, a payoff and one closing question.

**Output** — Short outline

**Verify** — Verify timing, source rights and legibility on a small screen.

### 012 · 21-formula HookScore

Compare five opening lines for curiosity, brevity, stakes and alignment. Scores are editorial heuristics.

**Output** — Hook shortlist

**Verify** — Verify timing, source rights and legibility on a small screen.

### 013 · ON SCREEN pacing

Check each four-second visual against the spoken line and the SRT.

**Output** — Shot list

**Verify** — Verify timing, source rights and legibility on a small screen.

### 014 · తెలుగు + English localization

Select bilingual mode and read every line aloud. Keep technical terms consistent.

**Output** — Bilingual script

**Verify** — Verify timing, source rights and legibility on a small screen.

### 015 · Vertical cinematography

Review the 9:16 prompts for action, lens, light, framing and fictional subjects.

**Output** — Prompt pack

**Verify** — Verify timing, source rights and legibility on a small screen.

### 016 · Voiceover and TTS

Record your voice or use a licensed narration track. Check Telugu names before attaching audio.

**Output** — Narration review

**Verify** — Verify timing, source rights and legibility on a small screen.

### 017 · Timed captions

Paste one reviewed line per beat. Check the rendered timing against the voiceover.

**Output** — SRT and caption review

**Verify** — Verify timing, source rights and legibility on a small screen.

### 018 · FFmpeg vertical editing

Upload owned MP4 footage or use a title card. Choose trim, beat duration and sound. Render and preview.

**Output** — Edited MP4

**Verify** — Verify timing, source rights and legibility on a small screen.

### 019 · Seamless replay

Read the last line into the first and compare the opening and closing frames.

**Output** — Loop edit

**Verify** — Verify timing, source rights and legibility on a small screen.

### 020 · Thumbnail and metadata

Write a short accurate title, one visual focus and a question. Compare two options.

**Output** — Publishing brief

**Verify** — Verify timing, source rights and legibility on a small screen.

## AI orchestration

### 021 · Provider availability and failover

Review Quota Shield, then compare the last provider status with the offline result. Check that a rate-limited key cools down without exposing its value.

**Output** — Routing log

**Verify** — Test a missing input and document the fallback.

### 022 · Gemini and AI Studio

Use a public abstract for a summary and cross-check each statement against the source.

**Output** — Citation audit

**Verify** — Test a missing input and document the fallback.

### 023 · Groq structured drafts and Whisper

Test a short consented Telugu recording. Select te and compare the recognized command with the intended tile. Check names and numbers manually.

**Output** — Speech recognition audit

**Verify** — Test a missing input and document the fallback.

### 024 · OpenRouter fallback

Review the selected model, limits and data policy before using a hosted route.

**Output** — Provider comparison

**Verify** — Test a missing input and document the fallback.

### 025 · Pydantic validation

Compare the required schema to the actual structured response and reject missing fields.

**Output** — Validation checklist

**Verify** — Test a missing input and document the fallback.

### 026 · Open-weight model evaluation

Compare licensed models on a fictional writing task with the same rubric and input.

**Output** — Model comparison

**Verify** — Test a missing input and document the fallback.

### 027 · Cyclic agent orchestration

Run a custom goal and examine retrieval, generation, critic feedback and retries.

**Output** — Execution trace

**Verify** — Test a missing input and document the fallback.

### 028 · MCP permissions

List required read scopes, allowed tools, consent boundaries and revocation steps.

**Output** — Connector review

**Verify** — Test a missing input and document the fallback.

### 029 · Quota budgeting

Reserve model calls for synthesis. Compare requests and latency against deterministic processing.

**Output** — Usage budget

**Verify** — Test a missing input and document the fallback.

### 030 · Offline operation

Try a synthetic task without keys and note the difference between templates and generated text.

**Output** — Fallback demonstration

**Verify** — Test a missing input and document the fallback.

## Data and retrieval

### 031 · Document chunking

Index a public text and inspect source IDs and boundaries across headings.

**Output** — Chunk audit

**Verify** — Trace one result to the original source and record its date.

### 032 · FTS5 BM25

Search an exact term and inspect the lexical rank.

**Output** — Keyword evidence

**Verify** — Trace one result to the original source and record its date.

### 033 · TF-IDF cosine retrieval

Compare the same question with alternate phrasing and inspect vector rank.

**Output** — Similarity comparison

**Verify** — Trace one result to the original source and record its date.

### 034 · Reciprocal rank fusion

Compare lexical and vector ranks with the sum of 1/(60 + rank) for each matching list.

**Output** — Ranking explanation

**Verify** — Trace one result to the original source and record its date.

### 035 · Knowledge graph

Link two study concepts, label the relationship and inspect the graph.

**Output** — Concept map

**Verify** — Trace one result to the original source and record its date.

### 036 · DuckDB and Parquet

Compare dashboard counts with the exported analytical table before reuse.

**Output** — Data reconciliation

**Verify** — Trace one result to the original source and record its date.

### 037 · Dirty data hygiene

Load synthetic hospital rows and inspect units, missing values and cleaning logs.

**Output** — Hygiene report

**Verify** — Trace one result to the original source and record its date.

### 038 · Statistical selection

Check design, independence, Shapiro-Wilk and Levene output before interpreting Welch, Mann-Whitney, ANOVA or Kruskal-Wallis.

**Output** — Methods review

**Verify** — Trace one result to the original source and record its date.

### 039 · PubMed E-utilities

Refresh feeds and verify the PMID, study design and limitations of a retrieved abstract.

**Output** — Literature note

**Verify** — Trace one result to the original source and record its date.

### 040 · Public advisories and patch review

Read CISA KEV guidance against the inventory of devices you administer. Verify applicable vendor patches and record deployment dates.

**Output** — Patch register

**Verify** — Trace one result to the original source and record its date.

## Online services

### 041 · MD/MS thesis biostatistics

Review design and Cochran assumptions with a supervisor. Use the synthetic sample to test cleaning and summary tables.

**Output** — Analysis demonstration

**Verify** — Agree on the review criteria before delivering a sample.

### 042 · Word Results chapter

Export Table 1, plots and statistics. Compare denominators with the source and flag exclusions.

**Output** — DOCX draft

**Verify** — Agree on the review criteria before delivering a sample.

### 043 · Clinical vignette MCQs

Review five questions, rationales, distractors and reference links before sharing with a teacher.

**Output** — MCQ review sheet

**Verify** — Agree on the review criteria before delivering a sample.

### 044 · Focused microclass

Set one objective, show a worked example and end with a check question.

**Output** — Teaching outline

**Verify** — Agree on the review criteria before delivering a sample.

### 045 · Pocket study handbook

Organize exam concepts by mechanism, exception and source. Keep clinical decisions outside this aid.

**Output** — Revision handout

**Verify** — Agree on the review criteria before delivering a sample.

### 046 · 30-day workbook

Choose a topic and start date. Track recall, errors and next reviews for a month.

**Output** — Printable tracker

**Verify** — Agree on the review criteria before delivering a sample.

### 047 · NTRUHS PYQ frequency

Count questions by subject, year and mark weight using authorized papers. Keep missing years visible.

**Output** — Frequency report

**Verify** — Agree on the review criteria before delivering a sample.

### 048 · Teaching video editing

Use simulation footage with documented rights. Remove identifiers before any upload.

**Output** — Captioned teaching clip

**Verify** — Agree on the review criteria before delivering a sample.

### 049 · Browser micro-tools

Select an interface language in Micro tools. Check a known input and one invalid case before exporting an example.

**Output** — Localized calculator check

**Verify** — Agree on the review criteria before delivering a sample.

### 050 · Proposal and invoice

Define scope and milestones. Review client and currency fields before downloading the draft.

**Output** — Document pack

**Verify** — Agree on the review criteria before delivering a sample.

### 051 · International fee comparison

Compare entered fees and FX assumptions with the actual statement. Confirm classifications with a qualified adviser.

**Output** — Scenario worksheet

**Verify** — Compare the export with the reference example.

### 052 · EdTech and PG communication

Use a synthetic example and personalize a review request without claiming unverified qualifications.

**Output** — Message draft

**Verify** — Compare the export with the reference example.

### 053 · Telegram briefing

Review the daily briefing and private bot configuration. Keep tokens out of public logs.

**Output** — Digest preview

**Verify** — Compare the export with the reference example.

### 054 · Portfolio and project brief

Check public links and downloadable examples without publishing personal contact details.

**Output** — Portfolio checklist

**Verify** — Compare the export with the reference example.

### 055 · Demand validation

Compare completed samples, feedback and repeat interest before spending money.

**Output** — Feedback log

**Verify** — Compare the export with the reference example.

## Interactive tools

### 056 · Three.js anatomy

Plan a labeled, rotatable teaching model and provide a text equivalent.

**Output** — Viewer storyboard

**Verify** — Compare the export with the reference example.

### 057 · ECG waveform simulation

Open Heart & ECG. Compare normal conduction, a delayed AV node and complete block. Count P waves independently of QRS complexes on simulated paper.

**Output** — Rhythm comparison

**Verify** — Compare the export with the reference example.

### 058 · Clinical score documentation

Record intended population, exclusions, units and validation source for each study tool.

**Output** — Reference audit

**Verify** — Compare the export with the reference example.

### 059 · Survival and ROC

Document event definitions, censoring, test split and thresholds before reviewing Kaplan-Meier and AUC plots.

**Output** — Analysis protocol

**Verify** — Compare the export with the reference example.

### 060 · Photopea and vector design

Lay out a vertical cover with legible text and verify usage rights.

**Output** — Cover brief

**Verify** — Compare the export with the reference example.

### 061 · PDF toolkit

Check page order and searchable text before exporting an owned document to PDF.

**Output** — Document checklist

**Verify** — Confirm that a local copy can be restored without publishing it.

### 062 · Obsidian and Joplin

Link Markdown notes by topic and check privacy settings before sync.

**Output** — Study map

**Verify** — Confirm that a local copy can be restored without publishing it.

### 063 · LocalSend and Syncthing

Compare an exported test file and its restored copy on trusted devices.

**Output** — Restore log

**Verify** — Confirm that a local copy can be restored without publishing it.

### 064 · Password vault and 2FA

Review recovery options and unique credentials privately. Never enter secrets into a plan.

**Output** — Account checklist

**Verify** — Confirm that a local copy can be restored without publishing it.

### 065 · Network privacy

Compare provider policies, device updates and account protections for shared connections.

**Output** — Privacy review

**Verify** — Confirm that a local copy can be restored without publishing it.

### 066 · Kdenlive and Audacity

For long edits, prepare a desktop timeline and review audio peaks. Use the browser editor for short previews.

**Output** — Edit decision list

**Verify** — Confirm that a local copy can be restored without publishing it.

### 067 · HandBrake compression

Compare a short compressed clip with the original for text clarity and file size.

**Output** — Compression comparison

**Verify** — Confirm that a local copy can be restored without publishing it.

### 068 · Windows file search

Organize owned work by date and project and verify repeatable retrieval.

**Output** — Archive index

**Verify** — Confirm that a local copy can be restored without publishing it.

### 069 · Virtual machine isolation

Use an isolated practice OS for benign compatibility tests with a disposable snapshot.

**Output** — Compatibility report

**Verify** — Confirm that a local copy can be restored without publishing it.

### 070 · Android browser workflow

Use the mobile dashboard, save an export and verify it opens without terminal software.

**Output** — Mobile readiness check

**Verify** — Confirm that a local copy can be restored without publishing it.

## Android and API defense

### 071 · Android build inventory

Record owner, release identifier, package name and approved review scope.

**Output** — Scope record

**Verify** — Retain only redacted findings on systems you own or administer.

### 072 · AndroidManifest.xml review

Use the authorized XML tool to review release configuration and exported component declarations.

**Output** — Manifest findings

**Verify** — Retain only redacted findings on systems you own or administer.

### 073 · Android secret hygiene

Review your own source with the redacting checker. Refer suspected exposure to the owner for rotation.

**Output** — Redacted summary

**Verify** — Retain only redacted findings on systems you own or administer.

### 074 · Signing assurance

Compare the owner-provided signing record with approved release documentation.

**Output** — Release checklist

**Verify** — Retain only redacted findings on systems you own or administer.

### 075 · Logging and storage

Review retention, redaction and sensitive-data handling in design documents.

**Output** — Privacy findings

**Verify** — Retain only redacted findings on systems you own or administer.

### 076 · TLS assurance

Review platform trust policy, certificate renewal ownership and failure handling.

**Output** — Transport checklist

**Verify** — Retain only redacted findings on systems you own or administer.

### 077 · BOLA defense

Document per-object authorization decisions for each role. Identifiers alone cannot grant permission.

**Output** — Access matrix

**Verify** — Retain only redacted findings on systems you own or administer.

### 078 · Authentication and JWT

Document trusted issuers, intended audiences, expiration and session revocation.

**Output** — Identity checklist

**Verify** — Retain only redacted findings on systems you own or administer.

### 079 · API field minimization

Specify allowed request and response fields by role and exclude internal data.

**Output** — Schema review

**Verify** — Retain only redacted findings on systems you own or administer.

### 080 · Rate limits and SSRF defense

Document request budgets, outbound destination policy and redirect controls.

**Output** — Resource policy

**Verify** — Retain only redacted findings on systems you own or administer.

## Web hardening

### 081 · OSINT · owned asset register

Review your public portfolio for stale links and accidentally published contact information. Record source, date and corrective action.

**Output** — Public footprint checklist

**Verify** — Record scope, remediation owner and retest evidence.

### 082 · Publication exposure review

Review public file permissions and approved publication lists before release.

**Output** — Privacy checklist

**Verify** — Record scope, remediation owner and retest evidence.

### 083 · Git history hygiene

Review repository secret alerts, revocation evidence and preventive checks.

**Output** — Rotation record

**Verify** — Record scope, remediation owner and retest evidence.

### 084 · SQL injection prevention

Review parameter binding and fixed identifier lists in your own code.

**Output** — Database review

**Verify** — Record scope, remediation owner and retest evidence.

### 085 · XSS and HTTP headers

Review output encoding, CSP and supported browser protections.

**Output** — Rendering checklist

**Verify** — Record scope, remediation owner and retest evidence.

### 086 · Service and TLS governance

Compare approved service configuration reports with current organizational policy.

**Output** — Exception log

**Verify** — Record scope, remediation owner and retest evidence.

### 087 · EXIF metadata removal

Strip metadata from a copy of an owned image and inspect the result before release.

**Output** — Sanitized image

**Verify** — Record scope, remediation owner and retest evidence.

### 088 · WebView hardening

Review navigation allowlists, file access defaults and native bridge permissions.

**Output** — WebView review

**Verify** — Record scope, remediation owner and retest evidence.

### 089 · Idempotency and concurrency

Specify unique request IDs, transactional writes and repeat-request behavior.

**Output** — Consistency checklist

**Verify** — Record scope, remediation owner and retest evidence.

### 090 · CVSS v3.1 reporting

Use a reviewer-supplied vector and record context, impact, mitigation and residual risk.

**Output** — Markdown audit

**Verify** — Record scope, remediation owner and retest evidence.

## MBBS and vision

### 091 · Autonomic pharmacology

Compare cholinergic and anticholinergic mechanisms including atropine using assigned references.

**Output** — Recall matrix

**Verify** — Use a current educational source and list its limitations.

### 092 · Shock pharmacology

Contrast receptor actions and adverse effects of vasopressors for exam revision only.

**Output** — Mechanism table

**Verify** — Use a current educational source and list its limitations.

### 093 · Antimicrobial pharmacology

Compare beta-lactams, aminoglycosides and glycopeptides by target and toxicity.

**Output** — Drug-class flashcards

**Verify** — Use a current educational source and list its limitations.

### 094 · Apoptosis and necrosis

Contrast intrinsic and extrinsic signaling, then classify tissue injury examples.

**Output** — Pathway diagram

**Verify** — Use a current educational source and list its limitations.

### 095 · Microcytic anemia

Organize iron studies, red cell indices and confounders. Avoid single-number diagnosis.

**Output** — Differential study table

**Verify** — Use a current educational source and list its limitations.

### 096 · OpenCV cell morphology

Compare synthetic circles by area and circularity. Document image artifacts and validation limits.

**Output** — Geometry exercise

**Verify** — Use a current educational source and list its limitations.

### 097 · Sterilization concepts

Compare the roles of physical, chemical and biological indicators in textbook descriptions.

**Output** — Concept card

**Verify** — Use a current educational source and list its limitations.

### 098 · Biomedical waste

Find current local guidance and identify the official responsible for clarification.

**Output** — Policy index

**Verify** — Use a current educational source and list its limitations.

### 099 · Forensic pathology

Compare postmortem changes and list uncertainties that limit timing estimates.

**Output** — Viva preparation

**Verify** — Use a current educational source and list its limitations.

### 100 · Toxicology

Group antidote mechanisms by drug class and note exceptions for supervised study.

**Output** — Mechanism review

**Verify** — Use a current educational source and list its limitations.

## Planning and recall

### 101 · Windows recovery

Verify backups, accessibility and vendor support before any repair or configuration change.

**Output** — Recovery checklist

**Verify** — Repeat the task independently and record any missed steps.

### 102 · Laptop capacity planning

Measure Windows memory use of the voice bridge and browser separately in Task Manager. Compare idle use with a transcription session.

**Output** — Measured resource budget

**Verify** — Repeat the task independently and record any missed steps.

### 103 · Separate project ledger

Reconcile project receipts and expenses separately from personal records using anonymized IDs.

**Output** — Ledger summary

**Verify** — Repeat the task independently and record any missed steps.

### 104 · GGUF memory planning

Compare model file size, runtime overhead, context and measured available memory.

**Output** — Resource budget

**Verify** — Repeat the task independently and record any missed steps.

### 105 · Print-ready HTML

Open an exported HTML report and check A4 print preview, headings and page breaks.

**Output** — PDF proof

**Verify** — Repeat the task independently and record any missed steps.

### 106 · Voice-to-tool design

Say New tool project cost equals hours times rate plus fees. Change one input, compare with a hand calculation and download the standalone HTML.

**Output** — Checked project calculator

**Verify** — Repeat the task independently and record any missed steps.

### 107 · Indian statutory procedure

Review NI Act 138 dates, BNSS 175(3) and CPC Order 39 with an advocate. Preserve actual notice dates.

**Output** — Deadline worksheet

**Verify** — Repeat the task independently and record any missed steps.

### 108 · Six Thinking Hats and 4D Chessboard

Check facts, reactions, risks, benefits, alternatives and decision control independently. For each of people, resources, timing and consequences, list the likely response and exit rule.

**Output** — Decision memo

**Verify** — Repeat the task independently and record any missed steps.

### 109 · Spaced recall

Schedule mechanism, clue, action and exception prompts for days 1, 3, 7 and 21.

**Output** — Revision calendar

**Verify** — Repeat the task independently and record any missed steps.

### 110 · Five-hour portfolio sprint

Allocate one hour each for scoping, building, export, quality review and feedback. Record the next change.

**Output** — Project plan

**Verify** — Repeat the task independently and record any missed steps.
