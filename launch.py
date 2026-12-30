"""One fixed origin keeps the browser's song library available on every launch."""
import argparse
import json
import socket
import threading
import time
import urllib.request
import webbrowser

import uvicorn

HOST, PORT = "127.0.0.1", 8765
URL = f"http://{HOST}:{PORT}/"


def ready():
    try:
        with urllib.request.urlopen(URL + "api/health", timeout=.6) as response:
            return json.load(response).get("app") == "mx61-studio"
    except (OSError, ValueError, AttributeError):
        return False


def open_when_ready():
    for _ in range(100):
        if ready():
            webbrowser.open(URL)
            return
        time.sleep(.15)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-browser", action="store_true")
    opts = parser.parse_args()
    with socket.socket() as sock:
        try:
            sock.bind((HOST, PORT))
        except OSError:
            if not ready():
                raise SystemExit("ポート8765は他のプログラムが使用しています。")
            if not opts.no_browser:
                webbrowser.open(URL)
            return
    if not opts.no_browser:
        threading.Thread(target=open_when_ready, daemon=True).start()
    print("MX61 Studio", URL, "終了するには Ctrl+C を押してください。")
    uvicorn.run("backend.main:app", host=HOST, port=PORT, proxy_headers=False)


if __name__ == "__main__":
    main()
