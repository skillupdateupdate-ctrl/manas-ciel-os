# MANAS-CIEL OS · v3.1

A single-operator Python workspace for evidence search, research reports, short-form media drafts, online client operations and defensive reviews. Start with synthetic data. No cloud account, Codex subscription or paid model is needed for the local path.

**తెలుగులో ప్రారంభం** — GitHub లో main బ్రాంచ్ ఎంచుకుని Streamlit లో app.py ఇవ్వండి. Knowledge vault లో 15 ప్రశ్నలు సిద్ధంగా ఉంటాయి. Thesis lab లో మొదట నమూనా డేటాతో పరీక్షించండి. రోగుల వ్యక్తిగత వివరాలు అప్‌లోడ్ చేయవద్దు.

### [Creator Studio · open the offline-capable app](https://skillupdateupdate-ctrl.github.io/clinicalos-clinic-kit/creator-studio/)

Use Save offline app for a local copy. See [Telugu and English instructions](creator_studio/README.md) and [editing rules](creator_studio/AGENTS.md). No Codex needed for the planner.

### Edit a recording

In Video editor, open **Edit a recording** and choose an MP4 (up to 25 MB and 1080p). Enter seconds to keep, one range per line. For example, enter `30 42` then `0 12` on a new line to put a later highlight first. Choose portrait or landscape, optional fades and mute, then export. Video is fitted with padding at 24 fps. Up to 12 cuts and 10 minutes of output are supported. Large files may hit cloud timeouts. Preview before publishing. Only use footage and sound you have permission to use.

### Cloud quickstart

Upload the **extracted contents** of the archive to the root of manas-ciel-os on main. Verify that app.py and requirements.txt are at the top level and that .streamlit and .github are included. Choose Python 3.12 and app.py on [Streamlit Community Cloud](https://share.streamlit.io/). No terminal or phone installation is required. Public demos have isolated session databases. Use only synthetic material, keep keys out of Git and avoid confidential records. Use a private deployment with restricted viewers for personal work.

- **Thesis lab** generates 320 dpi figures, a selectable full-cohort baseline table, group and variable Shapiro–Wilk results and a numerical Results paragraph. Only select real baseline characteristics. Inspect outliers and missing values before interpreting results.
- **Knowledge vault** includes five cards each on [ACE inhibitors](https://www.ncbi.nlm.nih.gov/books/NBK430896/), [necrosis](https://www.ncbi.nlm.nih.gov/books/NBK557627/) and [immunoglobulins](https://www.merckmanuals.com/professional/immunology-allergic-disorders/biology-of-the-immune-system/molecular-components-of-the-immune-system). They are indexed automatically, including when upgrading an existing database.
- **Video editor** repurposes an article into a YouTube script and description, Instagram caption and carousel, Reel, blog, LinkedIn and Telegram drafts. Choose the bilingual example, paste an article or reuse a finished Command center article. Put the title first and references after a line containing Sources. Review the suggested lines, then select Build video and carousel. Each line gets four seconds. The unchanged bilingual ACE example includes motion graphics and original instrumental music. Custom articles export caption cards. Record your own narration with the optional microphone before building. Audio is processed on the server. PNG slides require Noto Sans and Noto Sans Telugu in the Linux Noto font folder and Pillow with RAQM. Text and Word exports work separately. Verify facts, permissions and medical content before sharing. No platform credentials or automatic posting.
- **Shorts factory** supports Telugu + English. Try "ACE inhibitors dry cough". Use lang="te_en" with profile="clinical_thriller" or profile="mbbs_high_yield". Voice profiles provide direction for a narrator and timed scripts. Audio recording is separate.
- **Online services & ops** generates proposals, invoices, channel-specific outreach and a dark portfolio. Each commercial document supports PDF, HTML and Markdown. Check contract and tax details before sending. No client outreach or payments are sent automatically.

### Client operations

The public demo uses isolated in-memory DuckDB and SQLite per session and disables remote model credentials. Export records before leaving. For owner mode, set MANAS_OWNER_PASSWORD as a strong random environment variable or root-level Streamlit Cloud secret. The owner gate covers all views. Persistent local databases remain on the host. Cloud restarts can erase local state. Never commit private records.

The online_revenue table stores settled receipts by unique reference. It is independent of any pre-existing personal records. Net estimates subtract percentage and fixed charges, applicable fee taxes and direct costs in the transaction currency. Enter INR per USD manually. FX deductions apply only to USD settlements. Avoid counting conversion costs twice. This is pre-income-tax planning arithmetic. Confirm actual settlement details with your processor. Editable fee presets are based on [Gumroad](https://gumroad.com/help/article/66-gumroads-fees), [Instamojo](https://www.instamojo.com/education) and [PayPal India](https://pep.paypal.com/in/business/paypal-business-fees).

The Pages entry point is docs/index.html. Edit agents/public.toml for the public profile and optional inquiry address. Run python -m pipelines.build_portfolio to regenerate the static page. Only enter values intended for publication. Select main and /docs in GitHub Pages settings. Without an inquiry address, the form downloads a local brief. To route inquiries, open Online services & ops → Outreach and portfolio, supply your public business email and replace docs/index.html with the generated download. The visitor must send the email draft. Never put a private API key into HTML.

## Guided launch

Choose one of five tasks in Command center. Start with the synthetic dataset, five Telugu + English hooks or the INR 5,000 draft pack. The other two tasks need authorized decoded XML and a reviewer-supplied vector, or three real event dates. Custom goals remain available. The **Find clients** panel gives you draft text, a five-item sample and posting destinations. Review the answers, references and job eligibility. No outreach is automatic.

Knowledge vault starts with 110 newly curated workflow guides from data/nodes_110_master.json and 15 original recall cards. Each guide lists an action and a possible deliverable. External commands require the named software and your own input files. The guides are searchable references, not shell execution privileges. Source links in core/sources.json open separately. The main-branch revision button reads public metadata only. No downloaded third-party code, model or safety bypass runs in this service.

Public sources refresh on first Command center or Shorts visit, with a seven-second request budget and 30-minute process cache. Failed sources retain their last successful snapshot within the process. A first run without any network access can display zero. Public records live in DuckDB and only selected articles are added to the vault. Set MANAS_OFFLINE=1 to skip automatic fetching on startup. The published app runs app.py. The optional personal_app.py entry point refuses to open without MANAS_OWNER_PASSWORD. Use separate private hosting and a secret set by the owner. Never put that password in the repository.

## Start locally

Extract the whole archive, including .streamlit and .github. Open the folder containing app.py. Use CPython 3.12 with SQLite FTS5. Dependencies need internet on first installation.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python cli.py doctor
python -m streamlit run app.py --server.address 127.0.0.1
```

On Windows PowerShell use `py -3.12 -m venv .venv` and replace the activation step with `.\.venv\Scripts\Activate.ps1`. Open http://localhost:8501. Try "mean 12 29 31" on the command screen. Stop the server with Ctrl+C before opening another database writer.

## How work moves

```mermaid
flowchart TD
  A["GitHub Actions · 00:30 UTC"] --> B["PubMed · KEV · RSS"]
  B --> C["DuckDB signals"]
  B --> D["SQLite FTS5 + TF-IDF"]
  C --> E["Writer or goal executor"]
  D --> E
  E --> F["Retention or six-hat review"]
  F -->|Revise| E
  F --> G["Daily Markdown"]
  G --> H["Streamlit cockpit"]
  C --> I["Telegram digest"]
  H --> J["Local planner and retriever"]
  J --> E
```

Each host owns its data directory. A scheduled runner starts with an empty database. It commits only the daily Markdown. The cockpit reads committed Markdown on checkout and can refresh public feeds locally in Shorts factory. The hosted digest reports only that runner's KPIs. Use the same persistent local folder for meaningful sales totals. Never commit the databases, clinical files or Telegram credentials. Local runtime writes on Community Cloud and GitHub runners can disappear. Stop all writers and back up the entire data directory privately. DuckDB has one writer process per file. A long-polling bot and Streamlit should use different working directories or run at different times.

## Four waves

| Wave | Entry points | What to try |
| --- | --- | --- |
| 1 | core, Knowledge vault | Index UTF-8 notes or text PDFs. Search, compare rank positions and inspect graph links. |
| 2 | agents, pipelines | Refresh feeds. Run a sample comparison, download the Word chapter and audit. Generate short scripts, prepare proposals and review authorized files. |
| 3 | app.py, bot, Actions | Test the private cockpit and run a morning briefing. |
| 4 | cli.py, scripts, tests | Check local storage, run offline and repeat regression checks. |

### CLI

```bash
python cli.py doctor
python cli.py ingest ./notes
python cli.py ask "Compare the evidence about trial endpoints"
python cli.py hook "Why check these 3 results?"
python cli.py biostats study.csv --x arm --y response --out report.docx
python cli.py autopilot --offline
python cli.py autopilot
python3 bot/telegram_gateway.py --listen
```

The live autopilot can contact feeds, configured providers and Telegram. The offline option uses cached signals or clearly labeled evergreen topics. Without column options, the CLI chooses the last numeric outcome and first low-cardinality categorical predictor when available. Confirm the printed choices. Keep the generated audit JSON and interactive HTML private. The audit includes original cell values.

### Streamlit Community Cloud in three steps

1. Open the existing manas-ciel-os repository. Add the extracted contents at the repository root, including both hidden configuration folders. Review the workflow and public portfolio before enabling Actions.
2. In [Community Cloud](https://share.streamlit.io/) create an app from that repository, select the branch and app.py, then choose Python 3.12 in advanced settings. For optional AI, add top-level TOML strings in Secrets.
3. For sensitive workflows use a private repository and restrict viewer access. Deploy and test Command center and Thesis lab with synthetic data. Demo sessions isolate the vault and ledger. Owner sessions share local storage. There is no application-level tenant isolation.

### Optional settings

Set environment variables or quoted top-level values in .streamlit/secrets.toml. Environment values win. For the cron job, add the values separately in GitHub Settings → Secrets and variables → Actions. Keep provider billing disabled and check current free limits. Keys may be billed on accounts with billing enabled.

| Setting | Use |
| --- | --- |
| GEMINI_API_KEY | First route, Gemini 2.5 Flash REST |
| GROQ_API_KEY | Second route, Llama 3.3 70B Versatile |
| OPENROUTER_API_KEY | Third route, Llama 3.3 70B Instruct free variant |
| OLLAMA_BASE_URL | Local option, set http://127.0.0.1:11434 with llama3.2 installed. Omit to skip. |
| TELEGRAM_BOT_TOKEN | BotFather token for a private bot |
| TELEGRAM_CHAT_ID | Numeric private chat ID as a string. Start the bot in Telegram before sending. |
| RSS_URL | Optional environment or Actions variable for a trusted RSS or YouTube Atom feed |

The router skips unconfigured providers. HTTP 429 switches immediately. Network and server errors have two retries, then the provider cools down for 60 seconds. Outputs are validated with Pydantic. Custom schemas should supply a valid fallback instance as the third argument to generate_structured. Local synthesis extracts relevant text and suggests checks. It cannot invent missing evidence. A configured external route can receive retrieved passages and the objective. Use keyless mode for private material.

### Morning automation and Telegram

In Actions run **Daily MANAS-CIEL** manually once. Allow the workflow to write contents to the selected branch. Protected branches may reject the push. The schedule requests 06:00 IST daily. GitHub may delay or disable scheduled work. Check logs, billing limits and the date of the latest outputs/daily file. CI compiles and tests each push and pull request. The cron job only sends the HTML digest when both Telegram settings exist. The listener is a separate foreground process. It accepts /ask, /hook, /abg and /sales from the configured private chat. Use /sales INR_amount INR_per_USD for a direct online receipt and Telegram update IDs deduplicate repeats. Keep health information out of chat.

For video assembly, extract the production pack, add broll.mp4 and a timed voice.wav recording, and run `bash assemble.sh`. FFmpeg needs libass, libx264 and fonts for the selected script. Each beat lasts four seconds. Speech duration is an estimate at 150 words/minute. The package prepares directions and captions. It requires footage and narration from you.

## Operating limits and checks

- The planner dispatches descriptive arithmetic, hook scoring, CSV inspection and grounded synthesis. It runs a bounded dependency graph with at most three executor attempts. No arbitrary Python execution. A score below 80 requires review. Heuristic scores cannot establish clinical truth or predict actual viewer retention.
- The vault indexes text, without OCR. Each upload is capped at 25 MiB. Text extraction is limited to 500 PDF pages and three million characters. TF-IDF uses the latest 3,000 chunks, lexical retrieval uses the whole index. Both lists are truncated to 100 candidates and fused with 1/(60 + rank). Use HybridRAG.link for explicit concept links. Raw URL ingestion accepts public HTTP(S) destinations without redirects. Use trusted documents. Size controls do not guarantee a memory ceiling for adversarial PDFs or spreadsheets.
- PubMed uses search, summary and abstract fetch. KEV prioritizes known exploitation, which is distinct from a numerical severity filter. RSS velocity is an age and available view-count proxy. Feed failures appear in the briefing. Check sources and rights before publishing. Review portfolio copy before enabling Pages.
- The lab targets independent observations, with complete-case analysis, Shapiro screening and Levene diagnostics. Review units, codes, group sizes, outliers, linearity, sampling design and multiplicity. Numeric group codes need meaningful category labels. Mixed units must be standardized first. Paired, longitudinal and clustered studies require a different analysis. Confidence intervals are labeled by estimand. The Word output is an exploratory draft for statistical review. Retrieved PubMed records are reading suggestions.
- ABG and infusion arithmetic are educational cross-checks only. Never use the output for bedside dosing, diagnosis or pump programming. Check units and seek qualified clinical verification. The deadline calculator assumes valid cheque presentation, proper notice and service, unpaid debt and ordinary calendar rules. It excludes court closures, disputes about service, condonation and local exceptions. Confirm every deadline with counsel.
- Manifest review accepts decoded XML. The secret scan reports only line numbers. Review false positives and omissions. CVSS v3.1 is calculated from a supplied vector. This is limited local static review of your own files.
- Run `python -m compileall -q core agents pipelines bot tests app.py cli.py` and `pytest -v` after upgrades. Recheck provider model availability, API limits and dependency updates periodically. A permanent free hosted service cannot be guaranteed.

## Reference material

[Streamlit deployment](https://docs.streamlit.io/deploy/streamlit-community-cloud) · [GitHub schedules](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule) · [PubMed](https://www.ncbi.nlm.nih.gov/books/NBK25501/) · [CISA KEV](https://www.cisa.gov/known-exploited-vulnerabilities-catalog) · [FIRST CVSS](https://www.first.org/cvss/v3.1/specification-document) · [SciPy](https://docs.scipy.org/doc/scipy/reference/stats.html)

[Acid-base compensation](https://www.merckmanuals.com/professional/nephrology/acid-base-regulation-and-disorders/metabolic-acidosis) · [Albumin correction](https://www.ncbi.nlm.nih.gov/books/NBK448090/) · [Infusion arithmetic](https://www.sort.nhs.uk/Media/Guidelines/Infusion-calculations.pdf) · [India Code](https://www.indiacode.nic.in/) · [Econ Antri judgment](https://voxjuris.org/judgment/2013-insc-561/econ-antri-ltd-v-rom-industries-ltd-and-anr)

### Explore automation ideas

Open Command center → Tools and sources → AI topics. Choose one of the 11 GitHub topics and press **Find recent projects**. Public GitHub search returns up to five matches with push dates, cached for 15 minutes. The original topic links remain available during API outages. Sparse tags can return no results. VoltAgent is a separate role reference with a revision check. No code is installed.

Choose a project and expand **Plan one sample** to export a Six Hats review and four planning answers. Under **Find clients**, download the original practice questions with a review checklist. Review your own work before using the LinkedIn link. Gumroad eligibility guidance is available there. No credentials, posts, product listings or payout connections are involved.

## Browser studio and comparison desk

* In **Knowledge vault**, enter a three-digit ID to open a task. [All 110 guides](docs/nodes_110_master.md) have printable text plans, with a guided draft in demo mode and optional provider synthesis in configured owner mode. Only the guide text is passed to the draft model. External services require separate access. 043 includes the MCQ sample, 046 and 109 generate a 30-day CSV, and 110 has a session checklist.
* **Shorts factory** → Build short → edit captions → Render MP4. Alternatively try the default text. Use rights-cleared, non-sensitive footage. Server-side FFmpeg accepts MP4 input up to 2,073,600 pixels per frame and optional WAV narration, 25 MiB combined. Output is 540 × 960 H.264 with burned-in captions, 2–5 seconds per line and up to 60 seconds total. Shorter footage freezes on the last frame. Silent cards work without video or narration. The tool does not synthesize speech or publish. Temporary job files are removed after each attempt. The latest preview remains in the session. On Linux install the system packages in packages.txt for rendering.
* **Command center** → India and the world compares 179 entries with 2025 observations from the [country table](https://en.wikipedia.org/wiki/List_of_countries_by_GNI_(nominal)_per_capita) for [GNI per capita, Atlas method](https://data.worldbank.org/indicator/NY.GNP.PCAP.CD). Older observations, unrated territories and missing data are excluded. Values are a historical snapshot, subject to revision. Annual INR equivalents use [FRED AEXINUS](https://fred.stlouisfed.org/series/AEXINUS) at 87.1468 for 2025. Country income includes more than wages. Use the separate on-demand [ExchangeRate-API](https://www.exchangerate-api.com) converter for currency units. Neither table estimates purchasing power or earnings from freelance work.

### Read your result in Command center

Select the medical hooks preset, choose **Generate hooks**, then **Write article from these hooks**. Or use **Ask or write** and mention saved hooks. To reuse a previous text download, open **Use hooks from a file**. The final text stays visible in your session until cleared or replaced. Word and text exports are optional. These requests omit execution traces and provider telemetry from storage. CLI runs and scheduled tasks keep their existing behavior. If a remote provider is configured, requests can include selected hooks and retrieved source text.

The ACE inhibitor cough example has a built-in bilingual article for offline use. Other topics use relevant vault evidence and a configured model for full drafting. Without a model, the app labels excerpts as reading notes and asks for a source if evidence is missing.

### Spreadsheet review

Open Command center → Spreadsheet review for an [eight-row fictional example](docs/sample.html). Check the results on screen or prepare a workbook with Review, Cleaned and Original tabs. CSV uploads are processed on the server. Use non-sensitive, authorized data only. Use comma-separated UTF-8 with 2–50 named columns, up to 2 MB and 50,000 data cells. The review flags exact repeated rows after whitespace trimming and blank cells. It intentionally keeps every row and exports text values to preserve identifiers. It does not merge similar names, infer missing values or verify the accuracy of supplied data.

Article requests try a configured provider when relevant evidence is available. The built-in ACE inhibitor example is explicitly labeled when used as a fallback. A model response still needs review.
