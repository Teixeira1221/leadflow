from leadflow import notify
from leadflow.config import Settings

LEAD = {"name": "Ana Silva", "email": "ana@example.pt", "message": "Quero um orçamento."}


class FakeSMTP:
    sent = []

    def __init__(self, host, port, timeout):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def starttls(self):
        pass

    def login(self, user, password):
        pass

    def send_message(self, msg):
        FakeSMTP.sent.append(msg)


def test_team_email_and_auto_reply(monkeypatch):
    FakeSMTP.sent = []
    monkeypatch.setattr(notify.smtplib, "SMTP", FakeSMTP)
    posted = []
    monkeypatch.setattr(notify, "_post", lambda url, payload: posted.append(url) or True)
    monkeypatch.setenv("DISCORD_WEBHOOK_URL", "https://discord.example/hook")
    cfg = Settings(smtp_host="smtp.example", mail_from="bot@shop.pt", notify_emails=["team@shop.pt"],
                   business_name="Hotel Mar", language="pt")

    result = notify.handle_new_lead(cfg, LEAD, 3)

    assert result == {"chat": ["discord"], "team_email": True, "auto_reply": True}
    team, reply = FakeSMTP.sent
    assert team["To"] == "team@shop.pt" and team["Reply-To"] == "ana@example.pt"
    assert reply["To"] == "ana@example.pt" and "Hotel Mar" in reply["Subject"]


def test_no_smtp_configured_sends_nothing(monkeypatch):
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("DISCORD_WEBHOOK_URL", raising=False)
    monkeypatch.delenv("WEBHOOK_URL", raising=False)
    result = notify.handle_new_lead(Settings(smtp_host="", notify_emails=["t@x.pt"]), LEAD, 1)
    assert result == {"chat": [], "team_email": False, "auto_reply": False}
