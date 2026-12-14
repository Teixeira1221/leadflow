"""Command line: run the server and manage saved leads."""

from __future__ import annotations

import argparse
import logging
import sys

from .config import Settings
from .storage import STATUSES, Store


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="leadflow", description="Capture website leads, alert your team and auto-reply.")
    parser.add_argument("--db", help="SQLite file (default: $LEADFLOW_DB or leads.db)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    serve = sub.add_parser("serve", help="run the API (development server; use gunicorn in production)")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8000)

    ls = sub.add_parser("list", help="show recent leads")
    ls.add_argument("--status", choices=STATUSES)
    ls.add_argument("-n", type=int, default=20)

    st = sub.add_parser("status", help="mark a lead as contacted, won or lost")
    st.add_argument("id", type=int)
    st.add_argument("status", choices=STATUSES)

    ex = sub.add_parser("export", help="export every lead to CSV (opens in Excel / Google Sheets)")
    ex.add_argument("path")

    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    cfg = Settings()
    if args.db:
        cfg.db_path = args.db

    if args.cmd == "serve":
        from .app import create_app

        create_app(cfg).run(host=args.host, port=args.port)
        return 0

    store = Store(cfg.db_path)
    if args.cmd == "list":
        leads = store.list(args.status, args.n)
        for lead in leads:
            print(f"#{lead['id']:<4} {lead['created_at'][:16]}  {lead['status']:<9} {lead['name']:<22} {lead['email']}")
        if not leads:
            print("No leads yet.")
    elif args.cmd == "status":
        if not store.set_status(args.id, args.status):
            print(f"Lead #{args.id} not found.", file=sys.stderr)
            return 1
        print(f"Lead #{args.id} → {args.status}")
    elif args.cmd == "export":
        print(f"Exported {store.export_csv(args.path)} leads to {args.path}")
    return 0
