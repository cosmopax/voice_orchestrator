import platform, subprocess, webbrowser, shlex
def platform_name(): return platform.system().lower()
def open_app(name:str):
    if not name: return
    if platform_name()=="darwin": subprocess.run(["open","-a", name], check=False)
    elif platform_name()=="linux":
        try: subprocess.Popen([name])
        except FileNotFoundError: subprocess.run(["xdg-open", name], check=False)
    else: webbrowser.open(name)
def open_url(url:str):
    if not url: return
    if platform_name()=="darwin": subprocess.run(["open", url], check=False)
    elif platform_name()=="linux": subprocess.run(["xdg-open", url], check=False)
    else: webbrowser.open(url)
def run_shell(cmd:str):
    if not cmd: return
    proc = subprocess.run(shlex.split(cmd), capture_output=True, text=True, check=False)
    out = proc.stdout.strip() or proc.stderr.strip()
    print(out[:1000])
