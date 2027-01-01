#!/usr/bin/env python3
"""One-command launch of the local Chechen Speech Check review UI."""
import argparse
from pathlib import Path
import threading
import webbrowser

from server import AppServer, Handler, Study, VERSION

ROOT = Path(__file__).resolve().parent
DEMO = ROOT / "demo" / "manifest.json"


def open_local_page(url):
    try:
        if webbrowser.open(url,new=2):
            return
    except (OSError,webbrowser.Error):
        pass
    print("Could not open the browser automatically. Open " + url,flush=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset",help="Local manifest.json; default is synthetic non-speech demo")
    parser.add_argument("--ratings",help="Private .jsonl journal outside the source repository")
    parser.add_argument("--port",type=int,default=0,help="Loopback port (0 selects an available port)")
    parser.add_argument("--no-browser",action="store_true",help="Print the local address without opening the browser")
    parser.add_argument("--feedback-endpoint",help="Optional exact configured local collector endpoint")
    parser.add_argument("--feedback-token-file",help="Private collector token/config file outside source repository")
    parser.add_argument("--version",action="version",version=VERSION)
    args = parser.parse_args(argv)
    if not 0 <= args.port <= 65535:
        parser.error("--port must be 0..65535")
    study = None
    try:
        manifest = Path(args.dataset).expanduser().resolve(strict=True) if args.dataset else DEMO
        if not manifest.is_file() or manifest.suffix.lower() != ".json":
            raise ValueError("Dataset must be a local manifest JSON file.")
        ratings = Path(args.ratings).expanduser() if args.ratings else None
        if ratings is not None and (ratings.suffix.lower() != ".jsonl" or ratings.resolve().is_relative_to(ROOT)):
            raise ValueError("Choose a private .jsonl ratings path outside the source repository.")
        study = Study(manifest,ratings,args.feedback_endpoint,args.feedback_token_file)
        server = AppServer(("127.0.0.1",args.port),Handler)
        server.study = study
    except (OSError,ValueError,RuntimeError) as err:
        if study is not None:
            study.close()
        parser.exit(2,f"Could not launch: {err}\n")
    with study,server:
        label = "Synthetic non-speech demo (not a pronunciation study)." if manifest.resolve() == DEMO.resolve() else "Private local speech study."
        print(label,flush=True)
        if args.feedback_endpoint:
            print("Local feedback collector configured. Only explicitly opted-in paired ratings may be shared.",flush=True)
        else:
            print("Automatic feedback sharing is off; review stays local.",flush=True)
        url = f"http://127.0.0.1:{server.server_port}/"
        print(f"Chechen Speech Check {VERSION}: {url}",flush=True)
        print(f"{len(study.items)} paired items. Keep this terminal open; Ctrl+C stops this server only.",flush=True)
        if args.port == 0:
            print("A future launch may choose a new port. Preserve your reviewer ID privately to resume, or use a fixed free --port.",flush=True)
        if not args.no_browser:
            threading.Thread(target=open_local_page,args=(url,),daemon=True).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
