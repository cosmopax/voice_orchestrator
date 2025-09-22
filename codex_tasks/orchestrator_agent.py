import os, sys, time, json, queue, threading, signal
from pathlib import Path
import numpy as np
import sounddevice as sd
from dotenv import load_dotenv
from faster_whisper import WhisperModel
from codex_tasks.os_actions import open_app, run_shell, open_url, platform_name
from codex_tasks.ios_shortcuts import trigger_shortcut
from codex_tasks.tts import speak
import yaml

BASE = Path(__file__).resolve().parents[1]
load_dotenv(BASE / ".env")

ALLOW_AUTO_CONFIRM = os.getenv("ALLOW_AUTO_CONFIRM", "false").lower() == "true"
WHISPER_MODEL_SIZE = os.getenv("WHISPER_MODEL_SIZE", "medium")
LOG_DIR = BASE / "codex_tasks" / "logs"; LOG_DIR.mkdir(parents=True, exist_ok=True)
LOG_FILE = LOG_DIR / "voice_orchestrator.log"
ALLOWLIST = yaml.safe_load((BASE / "codex_tasks" / "allowlist.yaml").read_text())
SYSTEM_PROMPT = (BASE / "codex_tasks" / "prompt_system.txt").read_text()

SR = 16000
FRAME_SEC = 0.5
audio_q = queue.Queue(maxsize=10)
stop_event = threading.Event()

def audio_loop():
    def callback(indata, frames, time_info, status):
        if status: pass
        energy = (indata**2).mean()**0.5
        if energy > 0.005:
            try: audio_q.put_nowait(indata.copy())
            except queue.Full: pass
    with sd.InputStream(channels=1, samplerate=SR, blocksize=int(SR*FRAME_SEC), callback=callback):
        while not stop_event.is_set():
            sd.sleep(100)

print("[*] Loading Whisper:", WHISPER_MODEL_SIZE)
stt_model = WhisperModel(WHISPER_MODEL_SIZE, device="cpu")  # GPU only on Ubuntu box

def transcribe_chunk(chunks):
    audio = np.concatenate(chunks, axis=0).astype(np.float32)
    segs, info = stt_model.transcribe(audio, language=None, vad_filter=True)
    return " ".join(s.text.strip() for s in segs).strip()

def decide_action(utterance:str)->dict:
    # mac skeleton: respond or simple actions inferred by rules; Ubuntu build will replace with LLM planner
    u = utterance.lower()
    if u.startswith("open ") and "http" in u:
        return {"action":"open_url","url": utterance.split(" ",1)[1]}
    if u.startswith("open "):
        return {"action":"open_application","app": utterance.split(" ",1)[1]}
    if u.startswith("mkdir ") or "create a folder" in u:
        path = utterance.split("folder",1)[-1].strip() if "create a folder" in u else utterance.split(" ",1)[1]
        return {"action":"run_command","command": f"mkdir -p {path}"}
    if u.startswith("trigger ") or "iphone" in u or "shortcut" in u:
        return {"action":"trigger_shortcut","shortcut":"GenericAction","parameters":{}}
    return {"action":"respond","text": f"You said: {utterance}"}

def is_allowed_command(cmd:str)->bool:
    import re
    for d in ALLOWLIST.get("deny", []):
        if re.search(d["regex"], cmd): return False
    for a in ALLOWLIST.get("commands", []):
        if re.match(a["regex"], cmd): return True
    return False

def log_event(ev:dict):
    ev["ts"]=time.strftime("%Y-%m-%d %H:%M:%S")
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(ev, ensure_ascii=False)+"\n")

def confirm_action(plan:dict)->bool:
    if ALLOW_AUTO_CONFIRM and plan.get("action")=="respond": return True
    needs = plan.get("action") in ("run_command","open_application","open_url","trigger_shortcut")
    if not needs: return True
    speak(f"I plan to {plan.get('action').replace('_',' ')}. Do you want to proceed?")
    speak("Say yes to confirm, or say cancel.")
    chunks=[]; t0=time.time()
    while time.time()-t0 < 6:
        try: chunks.append(audio_q.get(timeout=0.5))
        except queue.Empty: pass
    if not chunks: speak("No confirmation heard. Canceling."); return False
    conf = transcribe_chunk(chunks).lower()
    if "yes" in conf or "proceed" in conf or "okay" in conf: return True
    speak("Canceled."); return False

def execute(plan:dict):
    act = plan.get("action","respond")
    try:
        if act=="respond": speak(plan.get("text","Okay."))
        elif act=="open_application": open_app(plan.get("app",""))
        elif act=="open_url": open_url(plan.get("url",""))
        elif act=="run_command":
            cmd = plan.get("command","")
            if not is_allowed_command(cmd): speak("This command is not allowed."); return
            run_shell(cmd)
        elif act=="trigger_shortcut": trigger_shortcut(plan.get("shortcut",""), plan.get("parameters",{}))
        else: speak("I don't know how to do that yet.")
    except Exception as e: speak(f"Action failed: {e}")

def main():
    th = threading.Thread(target=audio_loop, daemon=True); th.start()
    speak(f"Voice Orchestrator (mac-lite) ready on {platform_name()}.")
    while True:
        chunks=[]; t0=time.time()
        while time.time()-t0 < 5:
            try: chunks.append(audio_q.get(timeout=0.5))
            except queue.Empty:
                if chunks: break
        if not chunks: continue
        utter = transcribe_chunk(chunks)
        if not utter: continue
        print("User:", utter)
        if utter.strip().lower() in ("stop","abort","cancel"):
            speak("Stopping now."); break
        plan = decide_action(utter)
        log_event({"utterance":utter, "plan":plan})
        if confirm_action(plan): execute(plan)

def sigint(_1,_2):
    stop_event.set(); sys.exit(0)

if __name__=="__main__":
    signal.signal(signal.SIGINT, sigint)
    main()
