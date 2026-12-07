"""Unit tests for the deterministic ReviewAI heuristic health score."""

from app.services.scoring import ScoreWeights, calculate_health_score


def test_zero_findings_returns_100_with_heuristic_disclaimer() -> None:
    res = calculate_health_score(files_analyzed=1)
    assert res.score == 100
    assert res.raw_penalty == 0
    assert res.is_heuristic is True
    assert "not an industry-standard" in res.disclaimer.lower()


def test_single_file_deterministic_penalty() -> None:
    # 1 critical (15) + 2 medium (6) = 21 -> 100 - 21 = 79
    res = calculate_health_score(critical=1, medium=2, files_analyzed=1)
    assert res.raw_penalty == 21
    assert res.file_divisor == 1.0
    assert res.score == 79


def test_multifile_sqrt_normalization() -> None:
    # 2 high (14) + 2 low (2) = 16; sqrt(4) = 2.0 -> 100 - 8 = 92
    res = calculate_health_score(high=2, low=2, files_analyzed=4)
    assert res.raw_penalty == 16
    assert res.file_divisor == 2.0
    assert res.score == 92


def test_score_clamps_to_zero_and_supports_custom_weights() -> None:
    extreme = calculate_health_score(critical=20, files_analyzed=1)
    assert extreme.score == 0

    custom = calculate_health_score(
        critical=1,
        files_analyzed=1,
        weights=ScoreWeights(critical=40, high=10, medium=5, low=1),
    )
    assert custom.raw_penalty == 40
    assert custom.score == 60
