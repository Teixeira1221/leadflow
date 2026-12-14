"""Tell the team about a new lead (Telegram, Discord, webhook, email) and auto-reply to the lead."""

from __future__ import annotations

import json
import logging
import os
import smtplib
import urllib.request
from email.message import EmailMessage

from .config import Settings

log = logging.getLogger(__name__)


def lead_summary(lead: dict, lead_id: int) -> str:
    lines = [f"🆕 New lead #{lead_id}", f"Name: {lead['name']}", f"Email: {lead['email']}"]
    if lead.get("phone"):
        lines.append(f"Phone: {lead['phone']}")
    if lead.get("company"):
        lines.append(f"Company: {lead['company']}")
    if lead.get("source"):
        lines.append(f"Page: {lead['source']}")
    lines += ["", lead["message"]]
    return "\n".join(lines)


REPLIES = {
    "en": ("We received your message – {business}",
           "Hi {first},\n\nThank you for contacting {business}. We received your message and will reply "
           "within one business day.\n\nYour message:\n> {quoted}\n\nBest regards,\n{business}"),
    "pt": ("Recebemos a sua mensagem – {business}",
           "Olá {first},\n\nObrigado por contactar a {business}. Recebemos a sua mensagem e respondemos "
           "no prazo de um dia útil.\n\nA sua mensagem:\n> {quoted}\n\nCom os melhores cumprimentos,\n{business}"),
}


def auto_reply(lead: dict, business: str, lang: str = "en") -> tuple[str, str]:
    subject, body = REPLIES.get(lang, REPLIES["en"])
    values = {"first": lead["name"].split()[0], "business": business, "quoted": lead["message"].replace("\n", "\n> ")}
    return subject.format(**values), body.format(**values)


def send_chat(message: str) -> list[str]:
    """Post to every chat channel configured in the environment. Returns the channels that worked."""
    sent = []
    token, chat_id = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if token and chat_id and _post(f"https://api.telegram.org/bot{token}/sendMessage", {"chat_id": chat_id, "text": message}):
        sent.append("telegram")
    if (url := os.getenv("DISCORD_WEBHOOK_URL")) and _post(url, {"content": message[:2000]}):
        sent.append("discord")
    if (url := os.getenv("WEBHOOK_URL")) and _post(url, {"text": message}):
        sent.append("webhook")
    return sent


def _post(url: str, payload: dict) -> bool:
    req = urllib.request.Request(url, json.dumps(payload).encode(), {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10):
            return True
    except Exception as exc:  # a failed alert must never lose the lead, which is already saved
        log.warning("Notification to %s failed: %s", url.split("/")[2], exc)
        return False


def send_email(cfg: Settings, to: list[str], subject: str, body: str, reply_to: str | None = None) -> bool:
    if not (cfg.smtp_host and cfg.mail_from and to):
        return False
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = cfg.mail_from, ", ".join(to), subject
    if reply_to:
        msg["Reply-To"] = reply_to
    msg.set_content(body)
    try:
        with smtplib.SMTP(cfg.smtp_host, cfg.smtp_port, timeout=15) as smtp:
            smtp.starttls()
            if cfg.smtp_user:
                smtp.login(cfg.smtp_user, cfg.smtp_password)
            smtp.send_message(msg)
        return True
    except (smtplib.SMTPException, OSError) as exc:
        log.warning("Email to %s failed: %s", to, exc)
        return False


def handle_new_lead(cfg: Settings, lead: dict, lead_id: int) -> dict:
    summary = lead_summary(lead, lead_id)
    result = {"chat": send_chat(summary), "team_email": False, "auto_reply": False}
    if cfg.notify_emails:
        # Reply-To is the lead, so the team can answer straight from their inbox
        result["team_email"] = send_email(cfg, cfg.notify_emails, f"New lead: {lead['name']}", summary, reply_to=lead["email"])
    if cfg.auto_reply:
        subject, body = auto_reply(lead, cfg.business_name, cfg.language)
        result["auto_reply"] = send_email(cfg, [lead["email"]], subject, body)
    return result
