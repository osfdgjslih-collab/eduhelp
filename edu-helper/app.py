"""Точка входу: запускає локальний сервер і відкриває вікно застосунку."""
import os, socket, sys, threading, time, traceback, webbrowser
from pathlib import Path

# pythonw / --windowed: потоків stdout/stderr немає, а без них uvicorn падає при старті
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w")

LOG = Path(sys.executable).parent / "app.log" if getattr(sys, "frozen", False) else Path(__file__).resolve().parent / "app.log"


def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


def main():
    import uvicorn
    from backend.server import app, STATE
    port = free_port()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning", log_config=None))
    threading.Thread(target=server.run, daemon=True).start()
    while not server.started:
        time.sleep(0.1)
    url = f"http://127.0.0.1:{port}"
    try:
        import webview  # окреме вікно застосунку
        webview.settings["ALLOW_DOWNLOADS"] = True
        webview.create_window("Шкільний асистент", url, width=1180, height=800)
        webview.start()
        return
    except Exception:
        pass
    # запасний варіант: вкладка браузера; програма сама закривається, коли вкладку закрито
    webbrowser.open(url)
    t0 = time.time()
    while True:
        time.sleep(2)
        lp = STATE["last_ping"]
        if (lp and time.time() - lp > 40) or (not lp and time.time() - t0 > 120):
            break


if __name__ == "__main__":
    try:
        main()
    except Exception:
        LOG.write_text(traceback.format_exc(), encoding="utf-8")
        raise
