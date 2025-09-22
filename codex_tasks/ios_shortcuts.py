import os, requests
from codex_tasks.tts import speak
WEBHOOK = os.getenv("IOS_SHORTCUT_WEBHOOK_URL","").strip()
def trigger_shortcut(shortcut_name:str, params:dict):
    if not WEBHOOK: speak("No iOS webhook configured."); return
    payload = {"shortcut": shortcut_name, "parameters": params or {}}
    try:
        r = requests.post(WEBHOOK, json=payload, timeout=8)
        if r.status_code//100==2: speak("Triggered your iPhone shortcut.")
        else: speak(f"iOS trigger failed: {r.status_code}")
    except Exception as e:
        speak(f"iOS trigger error: {e}")
