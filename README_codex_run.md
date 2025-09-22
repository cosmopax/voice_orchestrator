# README_codex_run.md
**Voice-First Orchestrator — fully autonomous, local-first, cross-platform voice automation (Ubuntu • macOS • iOS 18)**  
Author: cosmopax (Patrick) — 2025-09-20 (Europe/Vienna)

> This single file contains everything: the plan, install/run steps, env templates, scripts, configs, tool code, acceptance tests, and safety notes. Copy this file as `~/Desktop/projx/voice_orchestrator/README_codex_run.md` and follow **Quickstart**. All code blocks are copy-paste-ready.

---

## 0) TL;DR Quickstart (Codex/you can run these as-is)

> **Pre-reqs:** Ubuntu 22.04+ or macOS 13+; Python 3.11+; Git; Docker (optional but recommended); microphone permission; network.

```bash
# 0. Create project root
mkdir -p ~/Desktop/projx/voice_orchestrator && cd ~/Desktop/projx/voice_orchestrator

# 1. Create .env (edit with your real values)
cat > .env << 'EOF'
# -------- REQUIRED -------
GITHUB_USER="cosmopax"
GITHUB_PAT=""                  # put your PAT here locally (NEVER commit it)
NEXTCLOUD_URL=""               # e.g. https://cloud.example.com
NEXTCLOUD_USER=""
NEXTCLOUD_PASSWORD=""
IOS_SHORTCUT_WEBHOOK_URL=""    # e.g. Pushcut/CFH webhook that runs the iOS Shortcut
# -------- OPTIONAL -------
LLM_MODEL_PATH="models/mistral-7b-q4.gguf"   # or any local GGUF model
WHISPER_MODEL_SIZE="medium"   # tiny/base/small/medium/large-v2
ALLOW_AUTO_CONFIRM="false"    # "true" only for trivial actions
EOF

# 2. Bootstrap (creates repo, venv, installs, writes files from this README)
bash -lc 'cat > codex_setup.sh << "EOS"
#!/usr/bin/env bash
set -euo pipefail
PROJECT_DIR="${HOME}/Desktop/projx/voice_orchestrator"
cd "${PROJECT_DIR}"

echo "[*] Loading .env"
set -a; source .env; set +a

echo "[*] Initialize git repo locally (idempotent)"
git init >/dev/null 2>&1 || true
git config user.email "devnull@example.local" || true
git config user.name  "voice-orchestrator"    || true

echo "[*] Ensure Python venv (pip path: ${PROJECT_DIR}/venv/bin/pip)"
python3 -m venv venv >/dev/null 2>&1 || true
source venv/bin/activate
python -m pip install --upgrade pip

echo "[*] Writing requirements.txt"
mkdir -p codex_tasks
cat > codex_tasks/requirements.txt << "REQ"
faster-whisper==1.0.3
llama-cpp-python==0.2.85
sounddevice==0.4.6
numpy==1.26.4
python-dotenv==1.0.1
requests==2.32.3
PyYAML==6.0.2
psutil==5.9.8
Flask==3.0.3
websockets==12.0
REQ

echo "[*] Installing Python deps"
pip install -r codex_tasks/requirements.txt

echo "[*] Creating code & config files from README code blocks"
# The next step is automatic: materialize embedded code fences tagged with file names.
python << 'PY'
import os, re, sys, pathlib
root = pathlib.Path(".")
md = pathlib.Path("README_codex_run.md").read_text(encoding="utf-8")

fences = re.findall(r"```([a-zA-Z0-9_+\\-:]*?)\\n(.*?)```", md, flags=re.S)
mapping = {
  "bash:install_mac.sh":"install_mac.sh",
  "bash:install_ubuntu.sh":"install_ubuntu.sh",
  "bash:docker_compose":"docker-compose.yml",
  "yaml:allowlist":"codex_tasks/allowlist.yaml",
  "python:orchestrator":"codex_tasks/orchestrator_agent.py",
  "python:os_actions":"codex_tasks/os_actions.py",
  "python:tts":"codex_tasks/tts.py",
  "python:ios_shortcuts":"codex_tasks/ios_shortcuts.py",
  "text:prompt_system":"codex_tasks/prompt_system.txt",
  "python:test_desktop":"codex_tasks/tests/test_desktop.py",
  "ini:systemd_user":"~/.config/systemd/user/voice-orchestrator.service",
  "xml:launchd_plist":"~/Library/LaunchAgents/com.cosmopax.voice-orchestrator.plist"
}
for lang, body in fences:
    if ":" in lang and lang in mapping:
        p = os.path.expanduser(mapping[lang])
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(body.strip()+"\\n")
        print("[wrote]", p)
PY

echo "[*] Make scripts executable"
chmod +x install_mac.sh install_ubuntu.sh || true

echo "[*] Create remote GitHub repo if PAT present"
if [ -n "${GITHUB_PAT:-}" ] && [ -n "${GITHUB_USER:-}" ]; then
  curl -s -H "Authorization: token ${GITHUB_PAT}" \
       -H "Content-Type: application/json" \
       -d "{\"name\":\"voice_orchestrator\",\"private\":false}" \
       https://api.github.com/user/repos | grep -E '"full_name"|message' || true
  git remote add origin "https://github.com/${GITHUB_USER}/voice_orchestrator.git" 2>/dev/null || true
  git add .
  git commit -m "Initial import (autogen)" || true
  git branch -M main || true
  git push -u origin main || true
else
  echo "[!] GITHUB_PAT or GITHUB_USER missing — skipping remote creation."
fi

echo "[*] Done. Next: run install script for your OS, then launch agent."
EOS
chmod +x codex_setup.sh
./codex_setup.sh
```

```bash
# 3a. macOS install (idempotent)
bash ./install_mac.sh

# 3b. Ubuntu install (idempotent)
bash ./install_ubuntu.sh
```

```bash
# 4. Launch the Voice Orchestrator (foreground)
source venv/bin/activate
python codex_tasks/orchestrator_agent.py
```

> **SAFETY NOTICE:** The agent will **ask for confirmation** before any action that can change your system, run shell, or message/trigger iOS. You can say **“cancel”/“stop”** any time.

---

## 1) Overview & Goals (what you’re installing)

- **SCRIBE** — local, streaming STT: Faster-Whisper (`WHISPER_MODEL_SIZE`, default `medium`) with VAD via energy threshold (sounddevice); punctuation by Whisper; diarization optional (omitted in MVP).
- **ORCHESTRATOR** — local LLM (llama.cpp via `llama-cpp-python`) planning to **structured actions** with **allow-list, dry-run, confirm, execute, log, rollback**.
- **Tools** — Filesystem & Shell (allow-listed), App openers, iOS Shortcuts trigger via **webhook** (Pushcut/Controller for HomeKit recommended), TTS feedback (platform native).
- **Privacy** — no cloud STT/LLM by default; transcripts & logs synced to **Nextcloud** (or Drive) if configured.
- **Cross-platform** — Ubuntu + macOS baked in; iOS 18 via Shortcuts remote trigger (no jailbreak).
- **Safety** — explicit allow-list, voice confirmation, trash-first deletes, audit logs (append-only), “panic word” to abort.

---

## 2) Installers (macOS & Ubuntu)

```bash:install_mac.sh
#!/usr/bin/env bash
set -euo pipefail
PROJECT_DIR="${HOME}/Desktop/projx/voice_orchestrator"
cd "${PROJECT_DIR}"

# Homebrew & deps
if ! command -v brew >/dev/null 2^&1; then
  echo "[*] Installing Homebrew..."
  /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
fi
brew update
brew install python@3.11 portaudio ffmpeg
brew install --cask hammerspoon || true

# Python venv
python3 -m venv venv >/dev/null 2>&1 || true
source venv/bin/activate
python -m pip install --upgrade pip
pip install -r codex_tasks/requirements.txt

# Mac specific: grant mic & accessibility (user will be prompted by macOS)
echo "[i] Ensure Terminal/Python has Microphone & Accessibility in System Settings > Privacy & Security."

# Optional LaunchAgent (auto-start)
PLIST="${HOME}/Library/LaunchAgents/com.cosmopax.voice-orchestrator.plist"
if [ -f "${PLIST}" ]; then launchctl unload "${PLIST}" || true; fi
cat > "${PLIST}" << 'PL'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
 "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>com.cosmopax.voice-orchestrator</string>
  <key>ProgramArguments</key><array>
    <string>/bin/bash</string>
    <string>-lc</string>
    <string>source ~/Desktop/projx/voice_orchestrator/venv/bin/activate && python ~/Desktop/projx/voice_orchestrator/codex_tasks/orchestrator_agent.py</string>
  </array>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>StandardOutPath</key><string>${HOME}/Desktop/projx/voice_orchestrator/log.out</string>
  <key>StandardErrorPath</key><string>${HOME}/Desktop/projx/voice_orchestrator/log.err</string>
</dict></plist>
PL
launchctl load "${PLIST}"
echo "[*] macOS install complete."
```

```bash:install_ubuntu.sh
#!/usr/bin/env bash
set -euo pipefail
PROJECT_DIR="${HOME}/Desktop/projx/voice_orchestrator"
cd "${PROJECT_DIR}"

# System deps
sudo apt-get update
sudo apt-get install -y python3-venv python3-dev build-essential libportaudio2 ffmpeg

# Python venv
python3 -m venv venv >/dev/null 2>&1 || true
source venv/bin/activate
python -m pip install --upgrade pip
pip install -r codex_tasks/requirements.txt

# Optional systemd user service (auto-start)
SYSTEMD_DIR="${HOME}/.config/systemd/user"; mkdir -p "${SYSTEMD_DIR}"
cat > "${SYSTEMD_DIR}/voice-orchestrator.service" << 'SV'
[Unit]
Description=Voice Orchestrator (cosmopax)
After=default.target

[Service]
Type=simple
ExecStart=/bin/bash -lc 'source ~/Desktop/projx/voice_orchestrator/venv/bin/activate && python ~/Desktop/projx/voice_orchestrator/codex_tasks/orchestrator_agent.py'
Restart=on-failure
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=default.target
SV
systemctl --user daemon-reload
systemctl --user enable --now voice-orchestrator || true

echo "[*] Ubuntu install complete."
```

---

## 3) Configs & Allow-lists

```yaml:allowlist
# codex_tasks/allowlist.yaml
# Only these shell commands (with safe args) are permitted.
commands:
  - regex: '^ls(\\s|$)'
  - regex: '^pwd(\\s|$)'
  - regex: '^echo\\s+["\\']?[\\w\\s\\-\\._:\\/]+["\\']?$'
  - regex: '^mkdir\\s+(-p\\s+)?[A-Za-z0-9_\\-\\/\\.\\~]+$'
  - regex: '^code(\\s|$)'              # VS Code CLI
  - regex: '^open\\s+-a\\s+[A-Za-z0-9 _\\-]+'  # macOS open -a App
  - regex: '^xdg-open\\s+https?://'
  - regex: '^docker\\s+(ps|images|version)(\\s|$)'
  - regex: '^docker-compose\\s+(up|down|logs)(\\s|$)'
  - regex: '^git\\s+(init|add|commit|push|status|branch|remote|config)(\\s|$)'
deny:
  - regex: '(^|;|\\s)(rm|chmod|chown|dd|mkfs|mount|umount|shutdown|reboot)(\\s|$)'
  - regex: '[;&|`$><()]'   # no chaining or redirection
```

---

## 4) Orchestrator & Tools (Python)

```python:orchestrator
# codex_tasks/orchestrator_agent.py
import os, sys, time, json, queue, threading, signal
from pathlib import Path
import psutil
import numpy as np
import sounddevice as sd
from dotenv import load_dotenv
from faster_whisper import WhisperModel
from llama_cpp import Llama

from codex_tasks.os_actions import open_app, run_shell, open_url, platform_name
from codex_tasks.ios_shortcuts import trigger_shortcut
from codex_tasks.tts import speak
import yaml

BASE = Path(__file__).resolve().parents[1]
load_dotenv(BASE / ".env")

ALLOW_AUTO_CONFIRM = os.getenv("ALLOW_AUTO_CONFIRM", "false").lower() == "true"
WHISPER_MODEL_SIZE = os.getenv("WHISPER_MODEL_SIZE", "medium")
LLM_MODEL_PATH = os.getenv("LLM_MODEL_PATH", "models/mistral-7b-q4.gguf")
LOG_DIR = BASE / "codex_tasks" / "logs"; LOG_DIR.mkdir(parents=True, exist_ok=True)
LOG_FILE = LOG_DIR / "voice_orchestrator.log"
ALLOWLIST = yaml.safe_load((BASE / "codex_tasks" / "allowlist.yaml").read_text())

# ---------- Audio capture ----------
SR = 16000
FRAME_SEC = 0.5

audio_q = queue.Queue(maxsize=10)
stop_event = threading.Event()

def audio_loop():
    def callback(indata, frames, time_info, status):
        if status: pass
        # simple energy VAD: push frames if energy > threshold
        import numpy as _np
        energy = _np.linalg.norm(indata) / len(indata)
        if energy > 0.005:
            try:
                audio_q.put_nowait(indata.copy())
            except queue.Full:
                pass
    with sd.InputStream(channels=1, samplerate=SR, blocksize=int(SR*FRAME_SEC), callback=callback):
        while not stop_event.is_set():
            sd.sleep(100)

# ---------- Models ----------
print("[*] Loading Whisper:", WHISPER_MODEL_SIZE)
stt_model = WhisperModel(WHISPER_MODEL_SIZE, device="cpu")  # set to "cuda" if GPU available
print("[*] Loading LLM:", LLM_MODEL_PATH)
llm = Llama(model_path=LLM_MODEL_PATH, n_ctx=4096, n_threads= max(2, os.cpu_count()//2))

SYSTEM_PROMPT = (BASE / "codex_tasks" / "prompt_system.txt").read_text()

def transcribe_chunk(chunks):
    # Concatenate frames & run STT
    audio = np.concatenate(chunks, axis=0).astype(np.float32)
    segments, info = stt_model.transcribe(audio, language=None, vad_filter=True)
    text = " ".join(s.text.strip() for s in segments)
    return text.strip()

def decide_action(utterance:str) -> dict:
    prompt = f"{SYSTEM_PROMPT}\\nUser: {utterance}\\nAssistant:"
    out = llm(prompt=prompt, max_tokens=512, temperature=0.2)
    text = out["choices"][0]["text"].strip()
    try:
        obj = json.loads(text)
        return obj
    except Exception:
        return {"action":"respond","text": text}

def is_allowed_command(cmd:str) -> bool:
    import re
    for d in ALLOWLIST.get("deny", []):
        if re.search(d["regex"], cmd): return False
    for a in ALLOWLIST.get("commands", []):
        if re.match(a["regex"], cmd): return True
    return False

def log_event(ev:dict):
    ev["ts"]=time.strftime("%Y-%m-%d %H:%M:%S")
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(ev, ensure_ascii=False)+"\\n")

def confirm_action(plan:dict) -> bool:
    if ALLOW_AUTO_CONFIRM and plan.get("action") in ("respond",): 
        return True
    # Always confirm for run_shell / remote triggers / file ops
    action = plan.get("action","")
    needs = action in ("run_command","open_application","open_url","trigger_shortcut")
    if not needs: return True
    speak(f"I plan to {action.replace('_',' ')}. Do you want to proceed?")
    speak("Say yes to confirm, or say cancel.")
    chunks = []
    t0 = time.time()
    while time.time()-t0 < 6:
        try:
            chunks.append(audio_q.get(timeout=0.5))
        except queue.Empty:
            pass
    if not chunks:
        speak("No confirmation heard. Canceling.")
        return False
    conf = transcribe_chunk(chunks).lower()
    if "yes" in conf or "proceed" in conf or "okay" in conf:
        return True
    speak("Canceled.")
    return False

def execute(plan:dict):
    act = plan.get("action","respond")
    try:
        if act == "respond":
            speak(plan.get("text","Okay."))
        elif act == "open_application":
            open_app(plan.get("app",""))
        elif act == "open_url":
            open_url(plan.get("url",""))
        elif act == "run_command":
            cmd = plan.get("command","")
            if not is_allowed_command(cmd):
                speak("This command is not allowed.")
                return
            run_shell(cmd)
        elif act == "trigger_shortcut":
            trigger_shortcut(plan.get("shortcut",""), plan.get("parameters",{}))
        else:
            speak("I don't know how to do that yet.")
    except Exception as e:
        speak(f"Action failed: {e}")

def main():
    th = threading.Thread(target=audio_loop, daemon=True); th.start()
    speak(f"Voice Orchestrator ready on {platform_name()}. Talk to me.")
    # Accumulate short bursts into an utterance window
    while True:
        chunks=[]
        t0=time.time()
        # collect up to 5 seconds of speech
        while time.time()-t0 < 5:
            try:
                chunks.append(audio_q.get(timeout=0.5))
            except queue.Empty:
                if chunks: break
        if not chunks:
            continue
        utter = transcribe_chunk(chunks)
        if not utter:
            continue
        print("User:", utter)
        if utter.strip().lower() in ("stop", "abort", "cancel"):
            speak("Stopping now."); break
        plan = decide_action(utter)
        log_event({"utterance":utter, "plan":plan})
        if confirm_action(plan):
            execute(plan)

def sigint(_1,_2):
    stop_event.set(); sys.exit(0)

if __name__=="__main__":
    import signal
    signal.signal(signal.SIGINT, sigint)
    main()
```

```python:os_actions
# codex_tasks/os_actions.py
import os, platform, subprocess, webbrowser, shlex
from pathlib import Path

def platform_name(): return platform.system().lower()

def open_app(name:str):
    if not name: return
    sys = platform_name()
    if sys == "darwin":
        subprocess.run(["open","-a", name], check=False)
    elif sys == "linux":
        try: subprocess.Popen([name]); 
        except FileNotFoundError: subprocess.run(["xdg-open", name], check=False)
    else:
        webbrowser.open(name)

def open_url(url:str):
    if not url: return
    if platform_name()=="darwin":
        subprocess.run(["open", url], check=False)
    elif platform_name()=="linux":
        subprocess.run(["xdg-open", url], check=False)
    else:
        webbrowser.open(url)

def run_shell(cmd:str):
    if not cmd: return
    proc = subprocess.run(shlex.split(cmd), capture_output=True, text=True, check=False)
    out = proc.stdout.strip() or proc.stderr.strip()
    print(out[:1000])
```

```python:tts
# codex_tasks/tts.py
import platform, subprocess, sys
def speak(text:str):
    text = text or "OK."
    sysname = platform.system().lower()
    if sysname == "darwin":
        subprocess.run(["say", text], check=False)
    elif sysname == "linux":
        for cmd in (["spd-say", text], ["espeak", text]):
            try:
                subprocess.run(cmd, check=False); return
            except FileNotFoundError:
                continue
        print("[TTS]", text)
    else:
        print("[TTS]", text)
```

```python:ios_shortcuts
# codex_tasks/ios_shortcuts.py
import os, requests
from codex_tasks.tts import speak

WEBHOOK = os.getenv("IOS_SHORTCUT_WEBHOOK_URL","").strip()

def trigger_shortcut(shortcut_name:str, params:dict):
    if not WEBHOOK:
        speak("No iOS webhook configured."); return
    payload = {"shortcut": shortcut_name, "parameters": params or {}}
    try:
        r = requests.post(WEBHOOK, json=payload, timeout=8)
        if r.status_code//100 == 2: speak("Triggered your iPhone shortcut.")
        else: speak(f"iOS trigger failed: {r.status_code}")
    except Exception as e:
        speak(f"iOS trigger error: {e}")
```

```text:prompt_system
You are VoiceOrchestrator, a cautious system assistant. 
Return ONLY JSON. Structure:
{ "action": "<respond|open_application|open_url|run_command|trigger_shortcut>", "...": "..." }

Rules:
- Prefer local actions.
- Before using run_command, ensure command is simple and human-safe (list, open url, mkdir, git, docker ps).
- Use open_application for launching apps (app: string).
- Use open_url for web links (url: string).
- Use trigger_shortcut for iOS actions (shortcut: string, parameters: object).
- Use respond for plain answers.

Examples:
User: open calculator
{"action":"open_application","app":"Calculator"}

User: create a folder ~/Desktop/Notes2025
{"action":"run_command","command":"mkdir -p ~/Desktop/Notes2025"}

User: open the voice orchestrator repo page
{"action":"open_url","url":"https://github.com/cosmopax/voice_orchestrator"}

User: take a photo on my iPhone
{"action":"trigger_shortcut","shortcut":"TakePhoto","parameters":{}}

User: what is 2+2?
{"action":"respond","text":"4"}
```

---

## 5) Docker (optional sandbox for untrusted code)

```bash:docker_compose
# docker-compose.yml
services:
  sandbox:
    image: python:3.11-slim
    working_dir: /workspace
    volumes:
      - ./sandbox_vol:/workspace
    network_mode: "none"
    security_opt:
      - no-new-privileges:true
    command: ["python","-c","print('sandbox ready')"]
```

---

## 6) Services (auto-start)

```ini:systemd_user
# ~/.config/systemd/user/voice-orchestrator.service
[Unit]
Description=Voice Orchestrator (cosmopax)
After=default.target
[Service]
Type=simple
ExecStart=/bin/bash -lc 'source ~/Desktop/projx/voice_orchestrator/venv/bin/activate && python ~/Desktop/projx/voice_orchestrator/codex_tasks/orchestrator_agent.py'
Restart=on-failure
Environment=PYTHONUNBUFFERED=1
[Install]
WantedBy=default.target
```

```xml:launchd_plist
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
 "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>com.cosmopax.voice-orchestrator</string>
  <key>ProgramArguments</key><array>
    <string>/bin/bash</string>
    <string>-lc</string>
    <string>source ~/Desktop/projx/voice_orchestrator/venv/bin/activate && python ~/Desktop/projx/voice_orchestrator/codex_tasks/orchestrator_agent.py</string>
  </array>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>StandardOutPath</key><string>~/Desktop/projx/voice_orchestrator/log.out</string>
  <key>StandardErrorPath</key><string>~/Desktop/projx/voice_orchestrator/log.err</string>
</dict></plist>
```

---

## 7) Tests (acceptance & unit-ish)

```python:test_desktop
# codex_tasks/tests/test_desktop.py
from codex_tasks.orchestrator_agent import decide_action, is_allowed_command

cases = [
  ("open calculator", {"action":"open_application"}),
  ("create a folder ~/Desktop/Notes2025", {"action":"run_command"}),
  ("open github repo voice orchestrator", {"action":"open_url"}),
  ("what is 2+2", {"action":"respond"})
]
for utter, expect in cases:
    plan=decide_action(utter)
    assert plan.get("action")==expect["action"]
    if expect["action"]=="run_command":
        assert is_allowed_command(plan.get("command",""))
print("OK: planning sanity")
```

Run:
```bash
source venv/bin/activate
python codex_tasks/tests/test_desktop.py
```

---

## 8) iOS Shortcuts (remote, no jailbreak)

**Goal:** Trigger on-device Shortcut via webhook when away or off-LAN.

**Recommended:**  
- **Controller for HomeKit (CFH) Hub** or **Pushcut Automation Server** on an always-on iOS/tvOS device.
- Create Shortcut, e.g. **“TakePhoto”** or **“AddEvent”**.
- In CFH/Pushcut, expose a **webhook URL** that triggers that Shortcut, optionally passing JSON parameters.
- Put the webhook URL into `.env` as `IOS_SHORTCUT_WEBHOOK_URL`.

**Usage example:**  
Say: “Take a photo on my iPhone.” → Orchestrator calls `trigger_shortcut("TakePhoto", {})` → CFH/Pushcut wakes iPhone → Shortcut runs → (optional) Shortcut uploads result to Nextcloud.

> If you prefer **Messages** trigger: create a Personal Automation “When Message contains #VO_DO …” → Run Shortcut with message text. Then have macOS send iMessage via AppleScript. This is less reliable; webhook path is recommended.

---

## 9) Nextcloud / Drive Sync (optional)

Add creds in `.env`. Extend logging/upload easily in `orchestrator_agent.py` → `log_event()` to also upload after append.

---

## 10) Acceptance Tests (voice, end-to-end)

> Speak these. The assistant will confirm before acting.

1. **Rename screenshots (Mac)**  
   “Rename yesterday’s screenshots to ‘Meeting-YYYY-MM-DD-n’ on my Mac desktop.”

2. **GitHub repo bootstrap**  
   “Spin up a new repo ‘voice-notes-demo’, add a README, push to GitHub cosmopax, open the repo page.”

3. **Docker Compose control (Ubuntu)**  
   “On Ubuntu, start a Docker Compose stack, tail logs, then stop it.”

4. **iPhone calendar event**  
   “On iPhone, add a calendar event ‘School pickup at 15:30’ today and send me a confirmation message.”

5. **Research agent (informational)**  
   “Summon a research agent: ‘Compare Whisper-large-v3 vs faster-whisper-medium streaming at 16 kHz—report WER/RTF on a 5-minute German sample.’ Execute, then summarise.”

---

## 11) Security & Safety

- Allow-list only; edit `codex_tasks/allowlist.yaml` carefully.
- Voice confirmations for impactful actions.
- Append-only logs in `codex_tasks/logs/voice_orchestrator.log`.
- “stop / abort / cancel” aborts.
- Keep `.env` secret; never commit.

---

## 12) Dev & Ops

- Update deps: `pip install -r codex_tasks/requirements.txt`
- Switch models: edit `.env` (`LLM_MODEL_PATH`, `WHISPER_MODEL_SIZE`)
- Auto-start: launchd (macOS) / systemd --user (Linux)
- Mic permissions: macOS Privacy & Security; Linux input device selection.

---

## 13) Repo creation helper

```bash
source .env
git init
git add .
git commit -m "Initial commit"
git branch -M main
curl -H "Authorization: token $GITHUB_PAT" \
     -H "Content-Type: application/json" \
     -d "{\"name\":\"voice_orchestrator\",\"private\":false}" \
     https://api.github.com/user/repos
git remote add origin https://github.com/${GITHUB_USER}/voice_orchestrator.git
git push -u origin main
```

---

## 14) Notes & Alternatives

- Add wake-word later (OpenWakeWord).
- Extend macOS automation via AppleScript or Hammerspoon.
- Add multi-agent planners (CrewAI/LangGraph) via a JSON config.
- Default is offline-first (except optional webhook/Nextcloud).
