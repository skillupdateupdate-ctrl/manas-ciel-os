# Creator Studio · Quick start

## [Sixfold Studio · open a story](https://skillupdateupdate-ctrl.github.io/clinicalos-clinic-kit/creator-studio/sixfold.html)

**Phone** — Tap Browse stories, choose a story, then select English or తెలుగు under Edition. Change any line. Use Read through to check the captions and Download draft ZIP for the seven working files. Choose Edit in Creator Studio to check the timeline against your actual footage. Review the three choices before approving.

**తెలుగు** — Browse stories లో కథ ఎంచుకోండి. Edition లో తెలుగు నొక్కండి. అవసరమైన పంక్తులు మార్చండి. Download draft ZIP నొక్కితే క్యాప్షన్లు, వాయిస్ పాఠ్యం, షాట్ ప్లాన్ వస్తాయి. మళ్ళీ సవరించడానికి Creator Studio లో Restore project నొక్కి 06-MANAS.json ఎంచుకోండి.

- **Offline** — Save offline writes a clean HTML app. Use Memory → Private backup for work in progress. The editor and Sixfold are separate HTML files. Open the editor in a fresh tab and use Restore project with `06-MANAS.json` for offline use or if the transfer is blocked. Use Timeline SRT for draft timings. Quick captions uses uniform intervals. The editor accepts only the script and suggested shots from the in-browser handoff. It does not import prior approvals.
- **Voice and avatars** — Copy the marked script into FireVoice on a compatible computer or record your own voice. Recheck language support and the engine licence. Bring a WAV or MP3 back to Story to check duration. Keep original media separately. Humanoit exports viewport pictures and rigged models. The app can preview a still and inspect the GLB header and metadata. It does not load geometry or run third-party code.
- **Sources** — The AI brief includes up to three matching extracts, identified by source. The matcher runs locally on words. Review and redact before copying a prompt. It never calls an external model. Tools includes design references, a curated selection from [Awesome Free Models](https://github.com/12britz/awesome-free-models) (CC0 list, separate tool terms), and a manual storyboard for the external Contelis link. Current external pricing, Telugu model availability and service compatibility require verification.
- **Privacy** — The optional local save uses unencrypted origin storage. Leave it off for shared devices. Backup JSON includes work figures and notes. The draft ZIP omits financial records, notebook, sources, review state, history and raw media. Script and custom shot text do travel in drafts. Never use personal or patient data here. Require clinician review for health content.
- **Work** — Draft a quote, choose an achievable cadence and import the optional all-day ICS reminders yourself. Example prices are editable. Only entered receipts count towards net cash. No publishing, contact, payments or guaranteed outcomes.
- **Checks** — Run `pytest -q tests/test_sixfold.py` with Node 18+ and Chrome or Chromium installed. The tests need neither model access nor project data.

**[Open the studio](https://skillupdateupdate-ctrl.github.io/clinicalos-clinic-kit/creator-studio/)** and use **Save offline app**. Keep the downloaded HTML. Open it in a modern browser after disconnecting. No account, Codex, API key or Python installation is needed for the browser workflow. **Save offline app** downloads a clean HTML copy. **Save project** downloads your current work as a separate unencrypted JSON file. Keep the file private. Use **Restore project** to resume captions, edits, case text, pitches, reference notes and earnings. Original clips, approval and calculator inputs stay out of the backup. Keep your footage separately and reattach in the original order. Review timing and approve again after restoring.

**Quick captions** exports fixed intervals. **Timeline SRT** uses the edited row times, skipping blank captions. The **Offline tools** tab includes ten utilities in five languages. All are embedded. No CDNs, ChatGPT login, scheduled activation or API keys are needed. FFmpeg-based processing and full Streamlit features still require the separate Python setup.

**తెలుగులో** — ముందుగా “Save offline app” నొక్కండి. ఫోన్‌లో ఆ HTML ఫైల్‌ను బ్రౌజర్‌లో తెరవండి. 5 వీడియోలు చూసి సమయాలు నమోదు చేసి AGENTS.md డౌన్‌లోడ్ చేయండి. Rough cut ఎంచుకుని క్యాప్షన్లు ఒక్కొక్క లైనులో రాయండి. ప్లాన్ పరిశీలించి చివర మూడు ప్రశ్నలకు సమాధానాలు ఇవ్వండి. అనుమతి ఇస్తే మాత్రమే Proceed టైప్ చేయండి. ఇది ప్లాన్ మాత్రమే. వీడియో రెండర్ చేయదు.

**పని సేవ్ చేయడానికి** Save project నొక్కండి. మళ్లీ పని కొనసాగించడానికి HTML తెరిచి Restore project ద్వారా JSON ఎంచుకోండి. వీడియోలను వేరుగా ఉంచండి.

## Local editing

1. Select five references. Use the player to verify changes. Enter notes and timestamps per reference. Save AGENTS.md. Reference names and raw clips are never uploaded.
2. Select the rough cut or enter a manual duration for a practice plan. Add caption lines in order. The draft fills one line per beat and leaves remaining captions blank. Verify words, arrows, inserts and sound against the footage. Click timecodes to seek.
3. The EDL comes before the caption language, color and CTA questions. Download a draft any time. Type Proceed and click Record approval only when ready. Changes reset the decision. Export the text for your editor. This records a decision locally, and does not encode video or send messages.

## Optional every-frame analysis on a computer

With FFmpeg and ffprobe on PATH, Python 3.12 and NumPy, run from the project root. Use your own local files and a fresh output folder outside Git.

```sh
python -m creator_studio.inspect_media ref1.mp4 ref2.mp4 ref3.mp4 ref4.mp4 ref5.mp4 --rough rough.mp4 --out ../review
```

Import measurements.json into the browser before generating the EDL. Use the same rough cut. Duration agreement cannot verify identity. The reader supports short local media with timestamps up to five minutes and 40,000 frames. It compares 48 × 32 grayscale versions of successive decoded frames. A mean difference of 5 flags possible hook movement and 25 flags a possible reset, spaced at least 0.4 seconds apart. It measures the first audio track in mono 50 ms RMS dBFS windows. Frame and audio times are relative to their respective first samples. Check offsets in the original. These proxies cannot classify exact typography, arrows, SFX, ducking or retention. Check reference notes manually before adopting rules.

## Other ways to run

From the project root run `streamlit run app.py` and choose Creator Studio or run `streamlit run creator_studio/hub.py` with Streamlit installed. For an offline pitch and ledger use the HTML directly. For developer checks run `python -m pytest tests/test_creator_studio.py` and optionally `node creator_studio/check.cjs` with jsdom available. Treat examples as synthetic. Confirm any sponsor claims. Store private inputs outside public repositories.
