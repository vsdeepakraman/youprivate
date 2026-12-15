import argparse
from collections import Counter
import csv
import os
from pathlib import Path
import sys

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.checker import check_video  # noqa: E402
from app.db import get_default_policy_snapshot  # noqa: E402
from app.schemas import PolicySnapshot, VideoFacts  # noqa: E402


def _parse_optional_bool(raw: str | None) -> bool | None:
    if raw is None:
        return None
    val = raw.strip().lower()
    if val == "":
        return None
    if val in {"true", "1", "yes"}:
        return True
    if val in {"false", "0", "no"}:
        return False
    return None


def evaluate_csv(csv_path: Path) -> dict:
    os.environ.setdefault("MOCK_MODE", "true")
    policy = PolicySnapshot.model_validate(get_default_policy_snapshot())

    total = 0
    false_allow = 0
    false_block = 0
    ask_count = 0
    exact_matches = 0
    expected_counts: Counter[str] = Counter()
    predicted_counts: Counter[str] = Counter()
    matrix: Counter[tuple[str, str]] = Counter()

    with csv_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            total += 1
            tags = [t.strip() for t in (row.get("tags") or "").split("|") if t.strip()]
            facts = VideoFacts(
                id=row["id"].strip(),
                title=row.get("title") or None,
                description=row.get("description") or "",
                tags=tags,
                channel_id=row.get("channel_id") or None,
                channel_title=row.get("channel_title") or None,
                category_id=row.get("category_id") or None,
                madeForKids=_parse_optional_bool(row.get("madeForKids")),
                ageRestricted=_parse_optional_bool(row.get("ageRestricted")),
                embeddable=_parse_optional_bool(row.get("embeddable")),
            )
            expected = row["expected_outcome"].strip().upper()
            result = check_video(facts, policy, policy_version=1)
            predicted = result.outcome

            expected_counts[expected] += 1
            predicted_counts[predicted] += 1
            matrix[(expected, predicted)] += 1

            if predicted == expected:
                exact_matches += 1
            if predicted == "ALLOW" and expected != "ALLOW":
                false_allow += 1
            if predicted == "BLOCK" and expected != "BLOCK":
                false_block += 1
            if predicted == "ASK_PARENT":
                ask_count += 1

    non_allow_expected = total - expected_counts["ALLOW"]
    non_block_expected = total - expected_counts["BLOCK"]

    return {
        "total": total,
        "exact_matches": exact_matches,
        "exact_match_rate": exact_matches / total if total else 0.0,
        "false_allow_count": false_allow,
        "false_allow_rate_total": false_allow / total if total else 0.0,
        "false_allow_rate_non_allow": (
            false_allow / non_allow_expected if non_allow_expected else 0.0
        ),
        "false_block_count": false_block,
        "false_block_rate_total": false_block / total if total else 0.0,
        "false_block_rate_non_block": (
            false_block / non_block_expected if non_block_expected else 0.0
        ),
        "ask_count": ask_count,
        "ask_rate": ask_count / total if total else 0.0,
        "expected_counts": dict(expected_counts),
        "predicted_counts": dict(predicted_counts),
        "matrix": {f"{k[0]}->{k[1]}": v for k, v in sorted(matrix.items())},
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate A.E.G.I.S. checker on labelled CSV.")
    parser.add_argument(
        "--csv",
        type=Path,
        default=Path(__file__).resolve().parent / "labeled_videos.csv",
        help="Path to labelled videos CSV.",
    )
    args = parser.parse_args()
    metrics = evaluate_csv(args.csv)

    print(f"Evaluated: {metrics['total']} videos")
    print(f"Exact match: {metrics['exact_matches']}/{metrics['total']} ({metrics['exact_match_rate']:.1%})")
    print(
        f"False-allow: {metrics['false_allow_count']} "
        f"(overall={metrics['false_allow_rate_total']:.2%}, "
        f"of non-ALLOW={metrics['false_allow_rate_non_allow']:.2%})"
    )
    print(
        f"False-block: {metrics['false_block_count']} "
        f"(overall={metrics['false_block_rate_total']:.2%}, "
        f"of non-BLOCK={metrics['false_block_rate_non_block']:.2%})"
    )
    print(f"Ask rate:    {metrics['ask_count']}/{metrics['total']} ({metrics['ask_rate']:.2%})")
    print(f"Expected counts:  {metrics['expected_counts']}")
    print(f"Predicted counts: {metrics['predicted_counts']}")
    print(f"Transitions:      {metrics['matrix']}")


if __name__ == "__main__":
    main()
