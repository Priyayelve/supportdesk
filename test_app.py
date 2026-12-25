import os
from datetime import timedelta

import pytest

from app import Entry, Space, Ticket, User, create_app, db, now, password


@pytest.fixture
def client():
    app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": os.getenv("TEST_DATABASE_URL", "sqlite://"),
            "RATELIMIT_ENABLED": True,
        }
    )
    with app.app_context():
        yield app.test_client()
        db.session.remove()


def auth(result):
    return {"Authorization": "Bearer " + result.json["token"]}


def start(c):
    return auth(c.post("/api/sandbox"))


def switch(c, h, role):
    return auth(c.post("/api/switch", headers=h, json={"role": role}))


payload = {
    "title": "Example issue",
    "category": "VPN",
    "priority": "Medium",
    "description": "Cannot connect",
}


def test_public(client):
    c = client
    assert c.get("/api/state").json["mode"] == "demo"
    tid = c.get("/api/tickets").json[0]["id"]
    for method in ("PATCH", "POST", "DELETE"):
        assert (
            c.open("/api/tickets/" + str(tid), method=method, json={}).status_code
            == 403
        )
    assert c.post("/api/tickets", json=payload).status_code == 403
    assert (
        c.get("/api/state", headers={"Authorization": "Bearer fake"}).status_code == 401
    )


def test_isolation(client):
    c = client
    a, b = start(c), start(c)
    row = c.post("/api/tickets", headers=a, json=payload).json
    path = "/api/tickets/" + str(row["id"])
    for method in ("GET", "PATCH", "DELETE", "POST"):
        assert c.open(path, method=method, headers=b, json={}).status_code == 404
    assert c.patch(path, headers=b, json={"priority": "High"}).status_code == 404
    uid = next(
        u["id"]
        for u in c.get("/api/state", headers=b).json["users"]
        if u["role"] == "Technician"
    )
    assert c.patch(path, headers=a, json={"assigned": uid}).status_code == 404
    assert c.delete(path, headers=a).status_code == 204
    assert not Entry.query.filter_by(ticket=row["id"]).count()


def test_workflow(client):
    c = client
    a = start(c)
    e = switch(c, a, "Employee")
    tech = switch(c, a, "Technician")
    uid = c.get("/api/state", headers=tech).json["me"]["id"]
    path = "/api/tickets/" + str(
        c.post("/api/tickets", headers=e, json=payload).json["id"]
    )
    assert c.get(path, headers=tech).status_code == 404
    assert c.patch(path, headers=e, json={"status": "Resolved"}).status_code == 403
    assert (
        c.post(path, headers=e, json={"kind": "Note", "body": "private"}).status_code
        == 403
    )
    assert (
        c.patch(path, headers=a, json={"assigned": uid, "priority": "High"}).status_code
        == 200
    )
    assert c.patch(path, headers=tech, json={"priority": "Low"}).status_code == 400
    assert c.delete(path, headers=tech).status_code == 403
    assert (
        c.post(path, headers=tech, json={"kind": "Note", "body": "private"}).json[
            "responded"
        ]
        is None
    )
    assert c.post(path, headers=tech, json={"kind": "Comment", "body": "hello"}).json[
        "responded"
    ]
    assert c.patch(path, headers=tech, json={"status": "Resolved"}).json["resolved"]
    history = c.get(path, headers=e).json["history"]
    assert all(r["kind"] != "Note" for r in history)
    assert len(history) == 5
    assert all(
        r["kind"] != "Note" for r in c.get("/api/state", headers=e).json["activity"]
    )
    assert c.patch(path, headers=tech, json={"status": "Open"}).json["resolved"] is None
    assert c.get("/api/export", headers=e).status_code == 403
    assert c.get("/api/export", headers=tech).mimetype == "text/csv"


def test_expiry(client):
    c = client
    a = start(c)
    uid = c.get("/api/state", headers=a).json["me"]["id"]
    key = db.session.get(User, uid).space
    db.session.get(Space, key).expires = now() - timedelta(seconds=1)
    db.session.commit()
    assert c.get("/api/state", headers=a).status_code == 401
    assert not Ticket.query.filter_by(space=key).count()
    assert not User.query.filter_by(space=key).count()
    start(c)
    assert c.get("/api/state", headers=a).status_code == 401


def test_validation(client):
    c = client
    a = start(c)
    for bad in [
        {"title": " "},
        {"category": "other"},
        {"priority": 3},
        {"description": "x" * 4001},
        {"owner": 1},
    ]:
        assert (
            c.post("/api/tickets", headers=a, json={**payload, **bad}).status_code
            == 400
        )
    assert c.post("/api/tickets", headers=a, json={"x": "x" * 40000}).status_code == 413


def test_private(client):
    c = client
    credentials = {"email": "example@example.invalid", "password": os.urandom(16).hex()}
    db.session.add(
        User(
            space="private",
            name="Admin",
            role="Admin",
            email=credentials["email"],
            password=password(credentials),
        )
    )
    db.session.commit()
    a = auth(c.post("/api/login", json=credentials))
    assert c.post("/api/switch", headers=a, json={"role": "Admin"}).status_code == 403
    credentials.update(email="employee@example.invalid")
    user = c.post(
        "/api/users", headers=a, json=dict(**credentials, name="Lee", role="Employee")
    ).json
    assert "password" not in user
    e = auth(c.post("/api/login", json=credentials))
    assert c.post("/api/users", headers=e, json={}).status_code == 403
    assert (
        c.patch(
            "/api/users/" + str(user["id"]), headers=a, json={"active": False}
        ).status_code
        == 200
    )
    assert c.get("/api/state", headers=e).status_code == 401


def test_authentication_claims(client):
    import time

    import jwt

    c = client
    a = start(c)
    key = c.application.secret_key
    raw = a["Authorization"].split()[1]
    claims = jwt.decode(raw, key, algorithms=["HS256"])
    invalid = [
        "Basic " + raw,
        raw,
        "Bearer " + jwt.encode(claims, os.urandom(48), algorithm="HS256"),
    ]
    for changes in (
        {"exp": int(time.time()) - 1},
        {"sub": "invalid"},
        {"exp": []},
        {"exp": str(int(time.time()) + 500)},
        {"space": "demo"},
        {"ver": False},
        {"ver": 999},
    ):
        invalid.append(
            "Bearer " + jwt.encode({**claims, **changes}, key, algorithm="HS256")
        )
    for field in ("sub", "space", "ver", "exp"):
        invalid.append(
            "Bearer "
            + jwt.encode(
                {k: v for k, v in claims.items() if k != field}, key, algorithm="HS256"
            )
        )
    for value in invalid:
        assert c.get("/api/state", headers={"Authorization": value}).status_code == 401


def test_limits(client):
    for _ in range(6):
        assert (
            client.post(
                "/api/login",
                json={"email": "nobody@example.invalid", "password": "wrong"},
            ).status_code
            == 401
        )
    assert client.post("/api/login", json={}).status_code == 429
    for _ in range(25):
        assert client.post("/api/assist", json={}).status_code == 400
    assert client.post("/api/assist", json={}).status_code == 429

    for _ in range(4):
        assert client.post("/api/sandbox").status_code == 200
    assert client.post("/api/sandbox").status_code == 429
    for _ in range(180):
        assert client.get("/healthz").json == {"status": "ok"}
    assert client.get("/api/state").status_code == 200


def test_production_guards(monkeypatch, tmp_path):
    from flask import Flask

    for settings in (
        {"SECRET_KEY": None},
        {"SECRET_KEY": "a" * 48},
        {"DEBUG": True},
        {"SQLALCHEMY_DATABASE_URI": "sqlite://"},
    ):
        with pytest.raises(RuntimeError):
            create_app(
                {
                    "PRODUCTION": True,
                    "SECRET_KEY": os.urandom(32).hex(),
                    "SQLALCHEMY_DATABASE_URI": "postgresql+psycopg://localhost/unused",
                    **settings,
                }
            )

    monkeypatch.setenv("SUPPORTDESK_ENV", "portfolio")
    monkeypatch.delenv("SECRET_KEY", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setattr(Flask, "auto_find_instance_path", lambda self: str(tmp_path))
    with pytest.raises(RuntimeError):
        create_app()
    monkeypatch.setenv("SECRET_KEY", os.urandom(48).hex())
    monkeypatch.setenv("TRUST_ONE_PROXY", "1")
    with pytest.raises(RuntimeError):
        create_app({"SQLALCHEMY_DATABASE_URI": "sqlite:///support.db"})
    app = create_app()
    c = app.test_client()
    assert c.get("/healthz").status_code == 200
    assert c.post("/api/login", json={}).status_code == 403
    assert not c.get("/api/state").json["llm"]
    assert len(c.get("/api/tickets").json) == 128
    assert c.post("/api/tickets", json=payload).status_code == 403
    session = start(c)
    assert c.post("/api/tickets", headers=session, json=payload).status_code == 201
    for _ in range(6):
        assert (
            c.post("/api/login", headers={"X-Forwarded-For": "192.0.2.1"}).status_code
            == 403
        )
    assert (
        c.post("/api/login", headers={"X-Forwarded-For": "192.0.2.1"}).status_code
        == 429
    )
    assert (
        c.post("/api/login", headers={"X-Forwarded-For": "192.0.2.2"}).status_code
        == 403
    )
    again = create_app().test_client()
    assert len(again.get("/api/tickets").json) == 128
    assert len(again.get("/api/tickets", headers=session).json) == 129


def test_deadlines():
    from service import deadlines, targets

    policy = targets('{"High":[10,50]}')
    clock = now()
    t = Ticket(priority="High", created=clock)

    def status(minutes):
        return [
            v["status"]
            for v in deadlines(t, policy, clock + timedelta(minutes=minutes)).values()
        ]

    assert status(7) == ["On track", "On track"]
    assert status(8) == ["Due soon", "On track"]
    assert status(40) == ["Overdue", "Due soon"]
    assert status(51) == ["Overdue", "Overdue"]
    t.resolved = clock + timedelta(minutes=50)
    assert status(70) == ["Missed", "Met"]
    t.responded = clock + timedelta(minutes=10)
    assert status(70) == ["Met", "Met"]
    for raw in (
        "null",
        '{"High":[0,2]}',
        '{"High":[2,1]}',
        '{"High":[true,4]}',
        '{"Bad":[1,2]}',
    ):
        with pytest.raises(RuntimeError):
            targets(raw)


def test_assist_and_privacy(client):
    c = client
    text = {
        "title": "VPN fails after update",
        "description": "Entire office unable to connect to VPN",
    }
    assert c.post("/api/assist", json={**text, "refine": True}).status_code == 403
    assert c.post("/api/assist", json=text).json["source"] == "Local rules"
    a, b = start(c), start(c)
    e = switch(c, a, "Employee")
    tech = switch(c, a, "Technician")
    other = c.post(
        "/api/tickets", headers=a, json={**payload, **text, "category": "Auto"}
    ).json
    assert other["category"] == "VPN"
    path = "/api/tickets/" + str(other["id"])
    assert other["sla"]["response"]["status"] == "On track"
    result = c.post("/api/assist", json=text, headers=a).json
    assert result["priority"] == "Critical" and result["assigned"]
    assert result["duplicates"][0]["id"] == other["id"]
    assert c.get(path, headers=a).json["ticket"]["priority"] == "Medium"
    for h in (b, e, tech):
        assert (
            c.post(
                "/api/assist", headers=h, json={**text, "id": other["id"]}
            ).status_code
            == 404
        )
        assert c.post("/api/assist", headers=h, json=text).json["duplicates"] == []
        for method in ("GET", "PATCH", "POST", "DELETE"):
            assert c.open(path, headers=h, method=method, json={}).status_code == 404
    assert "assigned" not in c.post("/api/assist", headers=e, json=text).json
    assert (
        c.post("/api/assist", headers=a, json={**text, "refine": True}).status_code
        == 403
    )
    assert (
        c.post("/api/assist", json={**text, "description": "x" * 4001}).status_code
        == 400
    )
    assert c.post("/api/assist", json={**text, "id": True}).status_code == 400
    assert c.post("/api/assist", json={**text, "refine": "false"}).status_code == 400
    assert (
        c.post(
            "/api/tickets", headers=e, json={**payload, "assigned": result["assigned"]}
        ).status_code
        == 400
    )
    assert (
        c.post("/api/tickets", headers=e, json={**payload, "title": "\x01"}).status_code
        == 400
    )


def test_provider_contract(monkeypatch):
    import io
    import json

    import service

    config = {
        "LLM_URL": "https://provider.invalid/chat",
        "LLM_MODEL": "mock",
        "LLM_KEY": "fake",
    }

    class Provider:
        def open(self, req, timeout):
            assert timeout == 4
            assert json.loads(json.loads(req.data)["messages"][1]["content"]) == {
                "topics": ["VPN"],
                "impact": "High",
            }
            assert b"person@example.invalid" not in req.data
            return io.BytesIO(
                json.dumps(
                    {
                        "choices": [
                            {
                                "message": {
                                    "content": json.dumps(
                                        {"category": "VPN", "priority": "Critical"}
                                    )
                                }
                            }
                        ]
                    }
                ).encode()
            )

    monkeypatch.setattr(service.request, "build_opener", lambda *args: Provider())
    assert service.refine(config, ["VPN", "person@example.invalid"], "High") == (
        "VPN",
        "Critical",
    )
    with pytest.raises(ValueError):
        service.refine({**config, "LLM_URL": "http://unsafe.invalid"}, [], "High")


def test_private_fallback(client, monkeypatch):
    import service

    c = client
    c.application.config.update(
        LLM_KEY="fake", LLM_MODEL="mock", LLM_URL="https://provider.invalid/chat"
    )

    def fail(*args):
        raise TimeoutError

    monkeypatch.setattr(service, "refine", fail)
    creds = {"email": "second-admin@example.invalid", "password": os.urandom(16).hex()}
    db.session.add(
        User(
            space="private",
            name="Example",
            role="Admin",
            email=creds["email"],
            password=password(creds),
        )
    )
    db.session.commit()
    a = auth(c.post("/api/login", json=creds))
    response = c.post(
        "/api/assist",
        headers=a,
        json={"title": "Reset", "description": "Forgot password", "refine": True},
    )
    assert response.json["source"] == "Local rules · LLM unavailable"
    assert response.json["category"] == "Account Access"
    assert b"fake" not in c.get("/api/state", headers=a).data
