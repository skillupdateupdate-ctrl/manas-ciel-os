# MANAS-CIEL · Windows voice pad

**Windows 10/11** · Click **Stop kit** in any earlier pad first. Download the updated ZIP. **Extract All** is the most reliable method. Double-click **START_VOICE_LAPTOP.bat**. If Explorer runs the launcher from a temporary ZIP folder, it stages the kit in **Desktop → ManasVoiceKit**. Choose the original downloaded ZIP if prompted. Reopen the launcher there on later runs. A private Python environment is created using installed Python 3.10+ or Windows App Installer. Chrome or Edge opens the pad at **http://localhost:8765**. The Streamlit shortcut cannot control Windows.

**Test Mic** measures your selected input for eight seconds without uploading it. Speak and check the moving level. A flat line means you should select a different input or check the Windows sound level and microphone privacy settings. For a blocked prompt, allow microphone access for localhost in your browser. Browser recognition retries silence once, then releases the microphone. Some versions always recognize the Windows default input.

**Record Audio → Groq Free Whisper** needs a Groq key in this pad, separate from Streamlit. Click **Add Groq key for recordings** and **Use key**. The key stays in the running bridge until you forget it or stop the kit. Pick English or Telugu. **Finish** or the 30-second limit sends the recording to Groq. **Cancel** before submission discards it. Review the transcript before pasting or running a command. Free-tier limits and provider data policies apply.

**తెలుగు** · ZIP మొత్తాన్ని ఒక ఫోల్డర్‌లోకి తీయండి. START_VOICE_LAPTOP.bat పై రెండుసార్లు క్లిక్ చేయండి. రాయాల్సిన చోట క్లిక్ చేసి వాయిస్ ప్యాడ్‌లో తెలుగు బటన్ నొక్కండి. మాటలు సరిచూసి **Paste to document** ఎంచుకోండి. ఆపడానికి **Stop kit** నొక్కండి.

## Voice control

Select **Autonomous Action**, choose a language and speak one command. For multiple commands, check **Hands-free** before starting. Say “stop listening” or click **Cancel** to finish. Browser services can stop when the pad loses focus. If that happens, bring it back and start again. Keep the selected window visible. Enter may send a message, and closing a tab may discard changes.

- Say “open Chrome”, “open Edge”, “open Notepad”, “open Explorer”, “open YouTube” or “open ChatGPT”. Try “నోట్ ప్యాడ్ తెరువు” or “యూట్యూబ్ ఓపెన్ చేయి”.
- Try “scroll down”, “scroll up”, “enter”, “back”, “switch tab”, “close tab”, “copy”, “paste” or “undo”. Telugu examples include “పైకి”, “కిందకి”, “వెనక్కి” and “కాపీ చెయ్యి”. These act in the selected application. Dictation paste uses the pad transcript instead.
- “Click Save” looks for one visible, accessible element with that exact name. A short Windows PowerShell process performs the lookup. Use **Show grid** or “గ్రిడ్ చూపించు” if labels are inaccessible. Numbers run left to right in four rows across the selected window. Say “click 6” or “క్లిక్ ఆరు” to click the marked center of row two, column two. If the pad covers a target, move it aside and show the grid again. Say “hide grid” to cancel.

## Two mouse modes

- **Dictate Anywhere**. Click into a document or message field, then click తెలుగు (te-IN) or English (en-IN). Review the words and select **Paste to document**, or turn on auto-paste for this session. The pad returns focus and sends Ctrl+V with Windows SendInput. It replaces the clipboard and never sends Enter. Supported targets include Notepad, Word, Chrome, Edge, WhatsApp Web, Firefox and several other editors. Check the field yourself, especially in browser tabs. Clipboard history exclusion is requested from Windows. Other clipboard readers can still see the text. Use Copy and the editor’s Paste menu when Windows blocks focus or the app runs at higher privileges. Remote desktops, protected fields, shells and some app windows cannot be targeted.
- **Autonomous Action**. Tap a tile or say “open tools”, “daily brief”, “open Notepad”, “టూల్స్ తెరువు”, “పైకి” or “లీడ్ పేజీ” followed by a topic. Say a topic alone, then choose **Lead page** or **Shorts draft**. Use **Build a mouse macro** to assemble a sequence of up to six actions and say “run macro”. Scroll targets the previous compatible window. A scroll can be blocked if an earlier step moved focus. Capture, installation, publication and agent launch require local clicks. No arbitrary scripts are evaluated.
- Use **CSV inbox** to open a folder. Drag in UTF-8 comma-separated files. Select **CSV → Word**, then **Private files**. Reports trim spaces, remove blank and repeated rows, flag uneven widths and preserve source text. Limits per file are 4 MiB, 25,000 rows and 256 columns. Review duplicate exclusions. Re-running replaces the report with the same name. Original CSVs remain untouched.
- **Save screen locally** captures the visible Windows desktop once, including all screens. Check for private material before clicking. Screenshots, CSV reports and spoken drafts stay in the private folder and never enter Git sync.

Web Speech availability, Telugu support, internet access and usage limits vary by browser and device. Recognition may send audio to a speech service. Keep confidential material out of dictation. Local mouse actions and draft creation need no provider API or subscription. Browser memory, speech services, installers, optional agents and Git are separate from the bridge process.

## Daily work and the queue

The bridge listens only on http://localhost:8765. Actions require the launched session token and exact loopback origin. Do not share the pad URL or session file. Use a private Windows account. Closing the pad keeps the worker running until **Stop kit**, sign-out or shutdown. Double-click the launcher to reopen it. **INSTALL_AUTOSTART_OPTIONAL.bat** adds a shortcut for the current Windows user. **REMOVE_AUTOSTART.bat** removes that shortcut.

The worker checks the public main branch’s commands/queue.json every three minutes while awake. It accepts at most 100 entries per poll with unique IDs and only the actions below. Recent IDs and the Telegram offset persist between starts. Network failures retry automatically. Daily suggestions use a rotating local topic, including offline. Open **Outputs** to see daily_suggestions.html. All owner data lives in the Windows Local AppData folder under ManasCielOwner.

```json
[
  {"id": "review-01", "action": "brief"},
  {"id": "review-02", "action": "shorts"},
  {"id": "review-03", "action": "lead"}
]
```

For optional Telegram polling, use a dedicated bot and the same private user/chat ID. Choose **Optional local settings** and select a private .env text file containing TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID, or use existing Windows environment variables. Imported settings last for this session. The worker accepts only fresh private messages from that exact sender and chat. Use /brief, /shorts or /lead. Polling consumes bot updates, so avoid a bot already attached to a webhook or other worker. Never upload settings to GitHub.

Git sync uses a separate public mirror under Local AppData. If Git is missing, the **GitHub** panel offers Windows App Installer. Restart the kit after installation. **Git pull** updates the mirror. **Push public templates** needs GitHub write access and can trigger Git Credential Manager sign-in. Automatic publishing is off initially. If enabled, it uses existing sign-in and pushes regenerated templates into outputs/owner/ only. It never stages local documents, dictated text, desktop images, messages, profile keys or unrelated working changes. GitHub queue entries and optional Telegram messages cannot trigger desktop input, arbitrary code, screenshots or installation.

## Optional cloud desktop agents

The setup links use the upstream projects. Windows and the publisher handle installation and consent. Inspect release provenance and respect Windows security warnings.

- [OpenSky](https://github.com/saadkamal/opensky#download) reports signed x64 Windows builds. The launch button opens its installed Start menu shortcut. Choose a hosted provider in OpenSky’s setup and avoid downloading a local model on a low-memory laptop.
- [Freefall](https://github.com/walidboulanouar/freefall/releases/latest) describes its x64 Windows MSI as an unsigned preview. The kit looks for the upstream Program Files installation. Its normal launcher also uses port 8765. **Preview Notepad** starts a separate paired brain on 8799 in dry-run mode with a Gemini planner and local decider. Supply GEMINI_API_KEY via local settings, open a clean Notepad window, dictate a task and review Freefall’s own screen-sharing prompt. Preview availability depends on the installed upstream version and provider access.

Cloud providers may charge for inference or apply quotas. A desktop agent may share screen content with a provider. Review its permissions, terms and charges before use.
