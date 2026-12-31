"""CLI launcher for Local Documentary Studio: python3 -m studio"""
from __future__ import annotations

import argparse
import errno
import webbrowser
from pathlib import Path

from .server import StudioApp


def main() -> int:
    parser = argparse.ArgumentParser(description="Start the local Documentary Studio desktop web app (127.0.0.1 only)")
    parser.add_argument("--port", type=int, default=8765, help="Preferred local port (default: 8765)")
    parser.add_argument("--no-browser", action="store_true", help="Do not automatically open a browser window")
    parser.add_argument("--root", default=".", help="Repository root (default: current directory)")
    args = parser.parse_args()

    app = StudioApp(Path(args.root), port=args.port)
    server = None
    for candidate in range(args.port, min(args.port + 35, 65535)):
        try:
            server = app.start(candidate)
            break
        except OSError as exc:
            if exc.errno != errno.EADDRINUSE:
                raise
    if server is None:
        raise SystemExit(f"Could not find a free local port starting at {args.port}.")

    url = f"http://127.0.0.1:{app.port}"
    print(f"Documentary Studio ready at {url}", flush=True)
    print("Local only (127.0.0.1) — not accessible over the network. Press Ctrl+C to stop.", flush=True)
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping Documentary Studio…", flush=True)
    finally:
        app.jobs.stop()
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
