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
