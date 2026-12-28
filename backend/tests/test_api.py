import secrets

import jwt
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.main import app
from app.models import ShiftTemplate, User, Workspace


def test_health() -> None:
    with TestClient(app) as client:
        response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_workspace_access(monkeypatch):
    key = secrets.token_hex(32)
    monkeypatch.setenv("SECRET_KEY", key)
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(
        engine, tables=[m.__table__ for m in (User, Workspace, ShiftTemplate)]
    )

    def sessions():
        with Session(engine) as db:
            yield db

    monkeypatch.setitem(app.dependency_overrides, get_db, sessions)
    with TestClient(app) as client:
        store = {"name": "Shop", "opens_at": "07:00", "closes_at": "23:00"}
        paths = []
        for email in ("a@example.org", "b@example.org"):
            credentials = {"email": email, "password": secrets.token_urlsafe()}
            registered = client.post("/auth/register", json=credentials)
            assert registered.status_code == 201
            assert set(registered.json()) == {"id", "email"}
            login = client.post("/auth/login", json=credentials)
            client.headers["Authorization"] = "Bearer " + login.json()["access_token"]
            result = client.post("/workspaces", json=store)
            assert result.status_code == 201
            path = f"/workspaces/{result.json()['id']}/shift-templates"
            paths.append(path)
            template = {
                "name": "AM",
                "start_time": "07:00",
                "end_time": "12:00",
                "required_staff": 2,
            }
            saved = client.put(path, json=[template])
            assert saved.status_code == 200
            assert client.get(path).json() == saved.json()
            if len(paths) == 1:
                foreign_id = saved.json()[0]["id"]
        assert client.get(paths[0]).status_code == 404
        assert client.put(paths[0], json=[]).status_code == 404
        assert (
            client.put(paths[1], json=[template | {"id": foreign_id}]).status_code
            == 404
        )
        assert client.put(paths[1], json=[]).json()[0]["is_active"] is False
        assert (
            client.post(
                "/auth/login", json=credentials | {"password": secrets.token_urlsafe()}
            ).status_code
            == 401
        )
        for token in (
            "invalid",
            jwt.encode({"sub": "2", "exp": 1}, key, algorithm="HS256"),
        ):
            client.headers["Authorization"] = "Bearer " + token
            assert client.get(paths[1]).status_code == 401
