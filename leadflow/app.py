"""HTTP API that receives contact-form submissions from any website."""

from __future__ import annotations

import logging
import re
import threading
import time
from collections import defaultdict, deque
from collections.abc import Callable

from flask import Flask, jsonify, redirect, request

from .config import Settings
from .notify import handle_new_lead
from .storage import Store

log = logging.getLogger(__name__)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")
LIMITS = {"name": 120, "email": 200, "phone": 40, "company": 120, "message": 5000, "source": 300}
HONEYPOT = "website"  # hidden field: people leave it empty, spam bots fill it


def validate(data: dict) -> tuple[dict, dict]:
    """Return (clean_lead, errors)."""
    lead = {k: str(data.get(k) or "").strip()[:limit] for k, limit in LIMITS.items()}
    lead["email"] = lead["email"].lower()
    errors = {}
    if len(lead["name"]) < 2:
        errors["name"] = "Please enter your name."
    if not EMAIL_RE.match(lead["email"]):
        errors["email"] = "Please enter a valid email address."
    if len(lead["message"]) < 5:
        errors["message"] = "Please write a short message."
    if lead["phone"] and not re.fullmatch(r"[\d\s+().-]{6,}", lead["phone"]):
        errors["phone"] = "Please enter a valid phone number."
    return {k: v or None for k, v in lead.items()}, errors


class RateLimiter:
    """Allows ``limit`` posts per IP per hour. In memory: resets on restart, enough for one small server."""

    def __init__(self, limit: int):
        self.limit, self.hits = limit, defaultdict(deque)

    def allow(self, key: str, now: float | None = None) -> bool:
        now = now or time.time()
        hits = self.hits[key]
        while hits and hits[0] < now - 3600:
            hits.popleft()
        if len(hits) >= self.limit:
            return False
        hits.append(now)
        return True


def _in_background(cfg: Settings, lead: dict, lead_id: int) -> None:
    threading.Thread(target=handle_new_lead, args=(cfg, lead, lead_id), daemon=True).start()


def create_app(cfg: Settings | None = None, notifier: Callable[[Settings, dict, int], None] = _in_background) -> Flask:
    cfg = cfg or Settings()
    app = Flask(__name__)
    store = Store(cfg.db_path)
    limiter = RateLimiter(cfg.rate_limit_per_hour)
    app.config["STORE"] = store

    def wants_json() -> bool:
        return request.is_json or "application/json" in request.headers.get("Accept", "")

    def reply(body: dict, status: int):
        # A plain HTML form (no JavaScript) is sent to the thank-you page instead of seeing JSON.
        if not wants_json() and cfg.thank_you_url and status == 200:
            return redirect(cfg.thank_you_url, code=303)
        return jsonify(body), status

    @app.after_request
    def cors(resp):
        origin = request.headers.get("Origin")
        if origin and (not cfg.allowed_origins or origin in cfg.allowed_origins):
            resp.headers["Access-Control-Allow-Origin"] = origin
            resp.headers["Access-Control-Allow-Headers"] = "Content-Type"
            resp.headers["Access-Control-Allow-Methods"] = "POST, OPTIONS"
            resp.headers["Vary"] = "Origin"
        return resp

    @app.get("/health")
    def health():
        return {"ok": True}

    @app.route("/lead", methods=["POST", "OPTIONS"])
    def new_lead():
        if request.method == "OPTIONS":
            return "", 204
        origin = request.headers.get("Origin")
        if cfg.allowed_origins and origin and origin not in cfg.allowed_origins:
            return jsonify({"ok": False, "error": "Origin not allowed."}), 403

        data = request.get_json(silent=True) if request.is_json else request.form.to_dict()
        data = data if isinstance(data, dict) else {}
        if data.get(HONEYPOT):
            return reply({"ok": True}, 200)  # pretend success so bots don't retry
        ip = request.headers.get("X-Forwarded-For", request.remote_addr or "?").split(",")[0].strip()
        if not limiter.allow(ip):
            return jsonify({"ok": False, "error": "Too many messages. Please try again later."}), 429

        lead, errors = validate(data)
        if errors:
            return jsonify({"ok": False, "errors": errors}), 400
        lead["source"] = lead.get("source") or request.headers.get("Referer")
        if store.recent_duplicate(lead["email"], lead["message"]):
            return reply({"ok": True, "duplicate": True}, 200)

        lead_id = store.add(lead)  # saved first: a failing alert can never lose a lead
        log.info("Lead #%s from %s", lead_id, lead["email"])
        notifier(cfg, lead, lead_id)
        return reply({"ok": True, "id": lead_id}, 200)

    return app
