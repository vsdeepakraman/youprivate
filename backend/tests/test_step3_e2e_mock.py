from fastapi.testclient import TestClient

from app import auth as auth_mod
from app.main import create_app


def test_mock_mode_end_to_end_and_play_token_validation(tmp_path, monkeypatch):
    db_file = tmp_path / "e2e_mock.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    monkeypatch.setenv("MOCK_MODE", "true")
    monkeypatch.setenv("SEED_PARENT_PIN", "1234")
    auth_mod._FAILED_PIN_ATTEMPTS.clear()

    app = create_app()
    with TestClient(app) as client:
        # 1. Parent login & feed refresh
        p_login = client.post("/api/auth/parent-login", json={"pin": "1234"})
        assert p_login.status_code == 200
        p_headers = {"Authorization": f"Bearer {p_login.json()['access_token']}"}

        refresh = client.post("/api/parent/feed/refresh", headers=p_headers)
        assert refresh.status_code == 200
        stats = refresh.json()
        assert stats["evaluated_count"] == 12
        assert stats["allowed_count"] == 4
        assert stats["blocked_count"] == 4
        assert stats["asked_count"] == 4

        # 2. Child session & feed (strictly approved pool only)
        c_login = client.post("/api/auth/child-session")
        assert c_login.status_code == 200
        c_headers = {"Authorization": f"Bearer {c_login.json()['access_token']}"}

        feed = client.get("/api/child/feed", headers=c_headers)
        assert feed.status_code == 200
        feed_ids = {v["video_id"] for v in feed.json()}
        assert feed_ids == {"DEMO_ALLOW_01", "DEMO_ALLOW_02", "DEMO_ALLOW_03", "DEMO_ALLOW_04"}

        # 3. Up next prioritizes same channel/topic from pool
        up_next = client.get("/api/child/up-next", params={"video_id": "DEMO_ALLOW_01"}, headers=c_headers)
        assert up_next.status_code == 200
        assert up_next.json()[0]["video_id"] == "DEMO_ALLOW_02"

        # 4. Child search with blocked keyword returns neutral empty + logs stage="search"
        bad_search = client.get("/api/child/search", params={"q": "prank"}, headers=c_headers)
        assert bad_search.status_code == 200
        assert bad_search.json()["results"] == []
        assert bad_search.json()["message"] == "No videos found."

        # Child search for gray-area video queues ASK_PARENT, never shows it, returns neutral ask message
        gray_search = client.get("/api/child/search", params={"q": "volcano"}, headers=c_headers)
        assert gray_search.status_code == 200
        assert gray_search.json()["results"] == []
        assert gray_search.json()["message"] == "We asked your parent"

        # 5. Play-token issuance & rejection tests
        pt_allow = client.post(
            "/api/child/play-token",
            headers=c_headers,
            json={"video_id": "DEMO_ALLOW_01"},
        )
        assert pt_allow.status_code == 200
        allow_data = pt_allow.json()
        assert allow_data["allowed"] is True
        assert allow_data["status"] == "ALLOW"
        play_token = allow_data["play_token"]
        assert play_token

        # Valid token verifies for DEMO_ALLOW_01
        verify_ok = client.post(
            "/api/child/play-verify",
            headers=c_headers,
            json={"video_id": "DEMO_ALLOW_01", "play_token": play_token},
        )
        assert verify_ok.status_code == 200
        assert verify_ok.json()["valid"] is True

        # Other-video token is rejected (403)
        verify_other = client.post(
            "/api/child/play-verify",
            headers=c_headers,
            json={"video_id": "DEMO_ALLOW_02", "play_token": play_token},
        )
        assert verify_other.status_code == 403

        # Expired token is rejected (401)
        expired_token, _ = auth_mod.create_play_token(
            user_id="usr_child_demo",
            family_id="fam_demo",
            video_id="DEMO_ALLOW_01",
            policy_version=1,
            ttl_seconds=-10,
        )
        verify_expired = client.post(
            "/api/child/play-verify",
            headers=c_headers,
            json={"video_id": "DEMO_ALLOW_01", "play_token": expired_token},
        )
        assert verify_expired.status_code == 401

        # Neutral child messages for BLOCK and ASK_PARENT (no rule/reason leaked)
        pt_block = client.post(
            "/api/child/play-token",
            headers=c_headers,
            json={"video_id": "DEMO_BLOCK_01"},
        )
        assert pt_block.status_code == 200
        assert pt_block.json()["allowed"] is False
        assert pt_block.json()["message"] == "Not available"

        pt_ask = client.post(
            "/api/child/play-token",
            headers=c_headers,
            json={"video_id": "DEMO_ASK_01"},
        )
        assert pt_ask.status_code == 200
        assert pt_ask.json()["allowed"] is False
        assert pt_ask.json()["message"] == "We asked your parent"

        # 6. Share with Mom
        share_resp = client.post(
            "/api/child/share",
            headers=c_headers,
            json={"video_id": "DEMO_ALLOW_01"},
        )
        assert share_resp.status_code == 200
        shared_list = client.get("/api/parent/shared", headers=p_headers)
        assert shared_list.status_code == 200
        assert shared_list.json()[0]["video_id"] == "DEMO_ALLOW_01"

        # 7. Parent approvals & replay
        approvals = client.get("/api/parent/approvals", headers=p_headers).json()
        ask_item = next(a for a in approvals if a["video_id"] == "DEMO_ASK_01")
        decide = client.post(
            f"/api/parent/approvals/{ask_item['id']}/decide",
            headers=p_headers,
            json={"decision": "approved"},
        )
        assert decide.status_code == 200
        assert decide.json()["status"] == "approved"

        # Now DEMO_ASK_01 is playable
        pt_now_allowed = client.post(
            "/api/child/play-token",
            headers=c_headers,
            json={"video_id": "DEMO_ASK_01"},
        )
        assert pt_now_allowed.status_code == 200
        assert pt_now_allowed.json()["allowed"] is True

        # Replay decisions & historical policy snapshot
        decisions_block = client.get(
            "/api/parent/decisions",
            params={"outcome": "BLOCK"},
            headers=p_headers,
        )
        assert decisions_block.status_code == 200
        assert any(d["stage"] == "search" for d in decisions_block.json())

        pol_v1 = client.get("/api/parent/policies/1", headers=p_headers)
        assert pol_v1.status_code == 200
        assert pol_v1.json()["version"] == 1


def test_intent_parse_channel_disambiguation_and_conflicts(tmp_path, monkeypatch):
    db_file = tmp_path / "intent.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    monkeypatch.setenv("MOCK_MODE", "true")
    monkeypatch.setenv("SEED_PARENT_PIN", "1234")
    auth_mod._FAILED_PIN_ATTEMPTS.clear()

    app = create_app()
    with TestClient(app) as client:
        p_login = client.post("/api/auth/parent-login", json={"pin": "1234"})
        p_headers = {"Authorization": f"Bearer {p_login.json()['access_token']}"}

        # Parse ambiguous channel + conflicting keyword ("science" is already in preferred_topics)
        parsed = client.post(
            "/api/parent/intent/parse",
            headers=p_headers,
            json={"text": "block keyword science; block channel Prank Bros"},
        )
        assert parsed.status_code == 200
        body = parsed.json()
        assert any("science" in c.lower() for c in body["conflicts"])
        prank_res = next(r for r in body["channel_resolutions"] if r["query"] == "Prank Bros")
        assert prank_res["status"] == "ambiguous"
        assert len(prank_res["candidates"]) == 2

        # Verify nothing was saved yet
        cur_pol = client.get("/api/parent/policy", headers=p_headers).json()
        assert cur_pol["version"] == 1

        # Confirm with explicit channel selection
        confirm = client.post(
            "/api/parent/intent/confirm",
            headers=p_headers,
            json={
                "proposed_policy": body["proposed_policy"],
                "channel_selections": {"Prank Bros": "UC_PRANK_BRO"},
                "channel_targets": {"Prank Bros": "blocked_channels"},
            },
        )
        assert confirm.status_code == 200
        assert confirm.json()["version"] == 2
        assert "UC_PRANK_BRO" in confirm.json()["policy"]["blocked_channels"]

        # Natural prompt "only space" replaces preferred_topics and drops non-space items on save
        only_space = client.post(
            "/api/parent/intent/parse",
            headers=p_headers,
            json={"text": "only space"},
        ).json()
        assert only_space["proposed_policy"]["preferred_topics"] == ["space"]

        add_dino = client.post(
            "/api/parent/intent/parse",
            headers=p_headers,
            json={"text": "allow dinosaurs and robotics; block zoo"},
        ).json()
        assert "dinosaurs" in add_dino["proposed_policy"]["preferred_topics"]
        assert "robotics" in add_dino["proposed_policy"]["preferred_topics"]
        assert "zoo" in add_dino["proposed_policy"]["blocked_keywords"]
