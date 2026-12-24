"""Local application entry point. No cloud services or front-end build tools are required."""

import argparse
import logging
import os
import threading
import webbrowser
from contextlib import closing
from http.client import HTTPConnection, HTTPException
from socket import socket


def existing_desk(host, port):
    """Only reuse a running LicenseDesk process, never redirect to an unrelated service."""
    try:
        with closing(HTTPConnection(host, port, timeout=2)) as probe:
            probe.request("HEAD", "/static/ui/logo.svg")
            response = probe.getresponse()
            return response.status == 200 and response.getheader("Server") == "LicenseDesk"
    except (OSError, HTTPException):
        return False


def tick(stop):
    from django.db import OperationalError, close_old_connections

    from desk.services import sweep

    while not stop.wait(5):
        close_old_connections()
        try:
            sweep()
        except OperationalError:
            logging.warning("席位检查暂不可用，下一轮将重试。")
        finally:
            close_old_connections()


def main():
    parser = argparse.ArgumentParser(description="LicenseDesk campus library")
    parser.add_argument("--port", type=int, default=8735)
    parser.add_argument("--open", action="store_true", help="Open the catalog in a browser")
    parser.add_argument(
        "--no-demo", action="store_true", help="Disable sample sign-ins and seeding"
    )
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("请输入 1 到 65535 之间的端口。")
    host = "127.0.0.1"
    url = f"http://{host}:{args.port}/"
    with closing(socket()) as probe:
        if probe.connect_ex((host, args.port)) == 0:
            if args.open and not args.no_demo and existing_desk(host, args.port):
                print(f"LicenseDesk 正在运行 · {url}")
                webbrowser.open(url)
                return
            parser.error(f"端口 {args.port} 已有服务运行，请检查已有窗口或指定 --port。")
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "licensedesk.settings")
    os.environ["LICENSEDESK_DEMO"] = "0" if args.no_demo else "1"
    import django

    django.setup()
    from django.conf import settings
    from django.contrib.auth.models import User
    from django.core.management import call_command
    from django.db import connection
    from waitress import serve

    from desk.models import Resource
    from desk.services import sweep
    from licensedesk.wsgi import application

    with connection.cursor() as cursor:
        cursor.execute("PRAGMA journal_mode=WAL")
    call_command("migrate", interactive=False, verbosity=0)
    if settings.DEMO and not User.objects.exists() and not Resource.objects.exists():
        call_command("seed_demo")
    sweep()
    stop = threading.Event()
    worker = threading.Thread(target=tick, args=(stop,), daemon=True)
    worker.start()
    print(f"LicenseDesk · {url}   按 Ctrl+C 停止", flush=True)
    if args.open:
        threading.Timer(0.75, lambda: webbrowser.open(url)).start()
    try:
        serve(
            application,
            host=host,
            port=args.port,
            threads=6,
            expose_tracebacks=False,
            ident="LicenseDesk",
        )
    finally:
        stop.set()
        worker.join(timeout=8)


if __name__ == "__main__":
    main()
