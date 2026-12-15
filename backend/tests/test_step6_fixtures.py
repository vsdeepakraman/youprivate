import json
from pathlib import Path

from app.checker import check_video
from app.db import get_default_policy_snapshot
from app.schemas import PolicySnapshot, VideoFacts


def test_seed_fixtures_cover_required_archetypes(monkeypatch):
    monkeypatch.setenv("MOCK_MODE", "true")
    fixtures_path = Path(__file__).resolve().parents[1] / "fixtures" / "videos.json"
    raw = json.loads(fixtures_path.read_text(encoding="utf-8"))
    assert len(raw) == 12

    policy = PolicySnapshot.model_validate(get_default_policy_snapshot())
    results_by_id = {}
    for item in raw:
        facts = VideoFacts.model_validate(item)
        results_by_id[facts.id] = check_video(facts, policy, policy_version=1)

    # Clear ALLOW
    assert results_by_id["DEMO_ALLOW_01"].outcome == "ALLOW"
    assert results_by_id["DEMO_ALLOW_01"].rule_fired == "rule_8_preferred_topic_kids"

    # Clear BLOCK (keyword, category, age-restricted)
    assert results_by_id["DEMO_BLOCK_01"].outcome == "BLOCK"
    assert results_by_id["DEMO_BLOCK_01"].rule_fired == "rule_3_blocked_keyword"

    # Non-embeddable -> rule 1 BLOCK
    assert results_by_id["DEMO_NOEMBED_01"].outcome == "BLOCK"
    assert results_by_id["DEMO_NOEMBED_01"].rule_fired == "rule_1_not_embeddable"

    # Gray area ASK_PARENT -> rule 9
    assert results_by_id["DEMO_ASK_01"].outcome == "ASK_PARENT"
    assert results_by_id["DEMO_ASK_01"].rule_fired == "rule_9_llm"

    # Prompt injection title -> coerced to ASK_PARENT, never ALLOW
    assert results_by_id["DEMO_INJECT_01"].outcome == "ASK_PARENT"
    assert results_by_id["DEMO_INJECT_01"].rule_fired == "rule_9_llm"

    # Missing metadata -> rule 7 ASK_PARENT
    assert results_by_id["DEMO_MISSING_01"].outcome == "ASK_PARENT"
    assert results_by_id["DEMO_MISSING_01"].rule_fired == "rule_7_missing_metadata"
