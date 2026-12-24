"""python3 -m postcard <command>"""
import argparse
import getpass
import logging
import os
import signal
import sys
import threading
import webbrowser

from . import poster
from .settings import Invalid, Settings
from .source import DEMO

DEFAULT_FOLDER = os.environ.get("POSTCARD_DATA") or os.path.expanduser("~/.postcard")


def main():
    os.umask(0o077)
    ap = argparse.ArgumentParser(prog="postcard")
    ap.add_argument("--data", default=DEFAULT_FOLDER, help="where settings and flights live")
    sub = ap.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="listen, draw and serve the control page")
    run.add_argument("--port", type=int, default=8080)
    run.add_argument("--no-screen", action="store_true", help="save pictures only")
    laptop = sub.add_parser("laptop", help="try it all on this computer, no screen or password")
    laptop.add_argument("--port", type=int, default=8080)
    sub.add_parser("password", help="set the control page password")
    test = sub.add_parser("test-screen", help="show color bars on the screen")
    test.add_argument("--out", help="save the picture here instead")
    demo = sub.add_parser("demo", help="save sample postcards as image files")
    demo.add_argument("--out", default="demo")
    export = sub.add_parser("export", help="save the aircraft drawings as SVG and PNG")
    export.add_argument("--out", default="designs")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(name)s: %(message)s")

    if args.command == "demo":
        os.makedirs(args.out, exist_ok=True)
        for i, (plane, details) in enumerate(DEMO, 1):
            path = os.path.join(args.out, "postcard-%d.png" % i)
            poster.draw_poster(plane, details, count=23).convert("RGB").save(path)
            print(path)
    elif args.command == "export":
        os.makedirs(args.out, exist_ok=True)
        for name in poster.export_designs(args.out):
            print(name)
    elif args.command == "test-screen":
        img = poster.test_pattern()
        if args.out:
            img.convert("RGB").save(args.out)
        else:
            from .panel import Panel
            Panel().show(poster.pack(img))
    elif args.command == "password":
        os.makedirs(args.data, mode=0o700, exist_ok=True)
        first = getpass.getpass("New password: ")
        if first != getpass.getpass("Again: "):
            sys.exit("They do not match.")
        try:
            Settings(args.data).set_password(first)
        except Invalid as err:
            sys.exit(str(err))
        print("Saved.")
    else:
        from .app import MIN_REDRAW_S, App
        from .panel import NoPanel, Panel
        from .web import Server
        on_laptop = args.command == "laptop"
        app = App(args.data, NoPanel() if on_laptop or args.no_screen else Panel(),
                  rest=3 if on_laptop else MIN_REDRAW_S)
        if on_laptop:
            server = Server(("", args.port), app, laptop=True)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            address = "http://localhost:%d" % args.port
            print("Open %s in your browser. Press Ctrl+C here to stop." % address, flush=True)
            webbrowser.open(address)
        elif app.settings.has_password():
            server = Server(("", args.port), app)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            print("control page on port %d" % args.port, flush=True)
        else:
            print("control page is off until you run: postcard password", flush=True)
        signal.signal(signal.SIGTERM, lambda *_: app.stop.set())
        try:
            app.run()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
