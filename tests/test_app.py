import pytest

from leadflow.app import RateLimiter, create_app, validate
from leadflow.config import Settings
from leadflow.notify import auto_reply, lead_summary
from leadflow.storage import Store

GOOD = {"name": "Ana Silva", "email": "Ana@Example.pt", "phone": "+351 912 345 678", "message": "Quero um orçamento."}


@pytest.fixture
def setup(tmp_path):
    cfg = Settings(db_path=str(tmp_path / "leads.db"), allowed_origins=["https://shop.example"], rate_limit_per_hour=3)
    calls = []
    app = create_app(cfg, notifier=lambda c, lead, lead_id: calls.append((lead, lead_id)))
    return app.test_client(), app.config["STORE"], calls, cfg


def test_valid_lead_is_saved_and_notified(setup):
    client, store, calls, _ = setup
    resp = client.post("/lead", json=GOOD, headers={"Origin": "https://shop.example"})
    assert resp.status_code == 200 and resp.json["ok"]
    assert resp.headers["Access-Control-Allow-Origin"] == "https://shop.example"
    saved = store.list()
    assert saved[0]["email"] == "ana@example.pt" and saved[0]["status"] == "new"
    assert calls[0][1] == resp.json["id"]


def test_invalid_lead_returns_field_errors(setup):
    client, store, calls, _ = setup
    resp = client.post("/lead", json={"name": "A", "email": "nope", "message": ""})
    assert resp.status_code == 400
    assert set(resp.json["errors"]) == {"name", "email", "message"}
    assert store.list() == [] and calls == []


def test_honeypot_is_silently_dropped(setup):
    client, store, calls, _ = setup
    resp = client.post("/lead", json=GOOD | {"website": "http://spam"})
    assert resp.status_code == 200 and store.list() == [] and calls == []


def test_unknown_origin_is_refused(setup):
    client, store, _, _ = setup
    resp = client.post("/lead", json=GOOD, headers={"Origin": "https://evil.example"})
    assert resp.status_code == 403 and store.list() == []


def test_duplicate_submit_saved_once(setup):
    client, store, calls, _ = setup
    client.post("/lead", json=GOOD)
    resp = client.post("/lead", json=GOOD)
    assert resp.json.get("duplicate") and len(store.list()) == 1 and len(calls) == 1


def test_rate_limit(setup):
    client, _, _, _ = setup
    codes = [client.post("/lead", json=GOOD | {"message": f"Mensagem número {i}"}).status_code for i in range(4)]
    assert codes == [200, 200, 200, 429]


def test_html_form_redirects_to_thank_you_page(tmp_path):
    cfg = Settings(db_path=str(tmp_path / "l.db"), thank_you_url="https://shop.example/obrigado")
    client = create_app(cfg, notifier=lambda *a: None).test_client()
    resp = client.post("/lead", data=GOOD)
    assert resp.status_code == 303 and resp.headers["Location"] == "https://shop.example/obrigado"


def test_rate_limiter_window_expires():
    rl = RateLimiter(1)
    assert rl.allow("ip", now=1000)
    assert not rl.allow("ip", now=1500)
    assert rl.allow("ip", now=1000 + 3601)


def test_validate_phone():
    _, errors = validate(GOOD | {"phone": "call me"})
    assert "phone" in errors


def test_messages():
    summary = lead_summary({**GOOD, "company": "Casa Azul"}, 7)
    assert "#7" in summary and "Casa Azul" in summary
    subject, body = auto_reply(GOOD, "Hotel Mar", "pt")
    assert "Hotel Mar" in subject and body.startswith("Olá Ana")


def test_status_and_csv_export(tmp_path):
    store = Store(tmp_path / "l.db")
    lead_id = store.add({"name": "João Sousa", "email": "j@x.pt", "message": "Olá, preciso de ajuda"})
    assert store.set_status(lead_id, "won")
    with pytest.raises(ValueError):
        store.set_status(lead_id, "maybe")
    out = tmp_path / "leads.csv"
    assert store.export_csv(out) == 1
    text = out.read_text(encoding="utf-8-sig")
    assert "João Sousa" in text and ",won" in text
