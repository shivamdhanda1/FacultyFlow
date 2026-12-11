"""Launch a local FacultyFlow workspace, installing Django on first use."""
import importlib.metadata
import os
from pathlib import Path
import socket
import subprocess
import sys
import threading
import time
from urllib.error import URLError
from urllib.request import urlopen
import webbrowser


PROJECT = Path(__file__).resolve().parent
HOST = "127.0.0.1"


def start_browser(url):
    for _ in range(50):
        try:
            with urlopen(url, timeout=1) as response:
                if response.status == 200:
                    webbrowser.open(url)
                    return
        except (OSError, URLError):
            pass
        time.sleep(0.2)


def main():
    if sys.version_info < (3, 12):
        sys.exit("FacultyFlow needs Python 3.12 or newer.")
    os.chdir(PROJECT)
    try:
        version = importlib.metadata.version("Django")
    except importlib.metadata.PackageNotFoundError:
        version = None
    requirement = (PROJECT / "requirements.txt").read_text().strip()
    python = Path(sys.executable)
    if requirement != f"Django=={version}":
        venv = PROJECT / ".venv"
        python = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        if not python.is_file():
            subprocess.run([sys.executable, "-m", "venv", str(venv)], check=True)
        wheels = PROJECT / "vendor" / "wheels"
        install = [str(python), "-m", "pip", "--disable-pip-version-check", "install"]
        if wheels.is_dir():
            install.extend(["--no-index", "--find-links", str(wheels)])
        subprocess.run([*install, "-r", "requirements.txt"], check=True)

    for command in ("migrate", "seed_demo"):
        subprocess.run([str(python), "manage.py", command], check=True)
    with socket.socket() as listener:
        try:
            listener.bind((HOST, 8000))
        except OSError:
            listener.bind((HOST, 0))
        port = listener.getsockname()[1]
    url = f"http://{HOST}:{port}/"
    print(f"Opening FacultyFlow at {url}\nPress Ctrl+C here to stop the server.", flush=True)
    threading.Thread(target=start_browser, args=(url,), daemon=True).start()
    subprocess.run([str(python), "manage.py", "runserver", f"{HOST}:{port}", "--noreload"], check=True)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
