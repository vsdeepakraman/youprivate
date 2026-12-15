import time
from fastapi.testclient import TestClient

from app import auth as auth_mod
from app import youtube as yt_mod
from app.main import create_app


def test_handover_screentime_lockout_and_parent_unlock(tmp_path, monkeypatch):
    db_file = tmp_path / "handover.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    monkeypatch.setenv("MOCK_MODE", "true")
    monkeypatch.setenv("SEED_PARENT_PIN", "1234")
    auth_mod._FAILED_PIN_ATTEMPTS.clear()

    app = create_app()
    with TestClient(app) as client:
        p_login = client.post("/api/auth/parent-login", json={"pin": "1234"})
        assert p_login.status_code == 200
        p_headers = {"Authorization": f"Bearer {p_login.json()['access_token']}"}

        # Hand over for 1 minute -> succeeds and gives child token
        ho = client.post("/api/parent/handover", headers=p_headers, json={"minutes": 1})
        assert ho.status_code == 200
        ho_data = ho.json()
        assert ho_data["role"] == "child"
        assert ho_data["remaining_seconds"] > 0
        c_headers = {"Authorization": f"Bearer {ho_data['access_token']}"}

        # Active timer allows child routes
        st = client.get("/api/child/screentime", headers=c_headers)
        assert st.status_code == 200
        assert st.json()["active"] is True
        assert st.json()["locked"] is False

        feed = client.get("/api/child/feed", headers=c_headers)
        assert feed.status_code == 200

        # Simulate clock advancing past expiry -> child is locked out on all child routes + child-session
        future = time.time() + 120
        with monkeypatch.context() as m:
            m.setattr(auth_mod.time, "time", lambda: future)

            locked_st = client.get("/api/child/screentime", headers=c_headers)
            assert locked_st.status_code == 403
            assert locked_st.json()["detail"] == "SCREEN_TIME_EXPIRED"

            locked_feed = client.get("/api/child/feed", headers=c_headers)
            assert locked_feed.status_code == 403
            assert locked_feed.json()["detail"] == "SCREEN_TIME_EXPIRED"

            locked_session = client.post("/api/auth/child-session")
            assert locked_session.status_code == 403
            assert locked_session.json()["detail"] == "SCREEN_TIME_EXPIRED"

        # Parent unlocks child
        p_unlock = client.post("/api/parent/unlock-child", headers=p_headers)
        assert p_unlock.status_code == 200
        assert p_unlock.json()["locked"] is False

        reopened = client.post("/api/auth/child-session")
        assert reopened.status_code == 200


def test_youtube_backup_key_fallback(monkeypatch):
    monkeypatch.setenv("MOCK_MODE", "false")
    monkeypatch.setenv("YOUTUBE_API_KEY", "primary_bad_key")
    monkeypatch.setenv("YOUTUBE_BACKUP_API_KEY", "backup_good_key")

    seen_keys = []

    class DummyResp:
        def __init__(self, status_code, payload):
            self.status_code = status_code
            self._payload = payload

        def raise_for_status(self):
            if self.status_code >= 400:
                raise RuntimeError(f"HTTP {self.status_code}")

        def json(self):
            return self._payload

    class DummyClient:
        def get(self, url, params=None):
            key = params["key"]
            seen_keys.append(key)
            if key == "primary_bad_key":
                return DummyResp(403, {})
            return DummyResp(200, {"items": [{"id": "abc"}]})

    data = yt_mod._youtube_get(DummyClient(), "videos", {"part": "snippet", "id": "abc"})
    assert seen_keys == ["primary_bad_key", "backup_good_key"]
    assert data == {"items": [{"id": "abc"}]}
