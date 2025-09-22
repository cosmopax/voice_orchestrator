import platform, subprocess, sys
def speak(text:str):
    text = text or "OK."
    sysname = platform.system().lower()
    if sysname=="darwin": subprocess.run(["say", text], check=False)
    elif sysname=="linux":
        for cmd in (["spd-say", text], ["espeak", text]):
            try: subprocess.run(cmd, check=False); return
            except FileNotFoundError: continue
        print("[TTS]", text)
    else: print("[TTS]", text)
