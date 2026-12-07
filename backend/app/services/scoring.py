"""Transparent, deterministic, configurable project health score for ReviewAI.

IMPORTANT:
ReviewAI's health score (0-100) is a project-specific heuristic metric designed
for relative code-review comparison inside this application. It is NOT an
industry-standard security rating such as CVSS or OWASP Risk Rating.
"""

from __future__ import annotations

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class ScoreWeights:
    """Configurable per-severity penalty weights."""

    critical: int = 15
    high: int = 7
    medium: int = 3
    low: int = 1


@dataclass(frozen=True)
class HealthScoreResult:
    """Detailed breakdown of a computed ReviewAI health score."""

    score: int
    raw_penalty: int
    file_divisor: float
    is_heuristic: bool = True
    disclaimer: str = (
        "ReviewAI Health Score is a project-specific heuristic (0-100), not an "
        "industry-standard risk score such as CVSS."
    )


def calculate_health_score(
    *,
    critical: int = 0,
    high: int = 0,
    medium: int = 0,
    low: int = 0,
    files_analyzed: int = 1,
    weights: ScoreWeights | None = None,
) -> HealthScoreResult:
    """Compute a deterministic 0-100 health score scaled by sqrt(files_analyzed).

    Formula:
      raw_penalty = w_c * critical + w_h * high + w_m * medium + w_l * low
      file_divisor = max(1.0, sqrt(max(1, files_analyzed)))
      score = clamp(round(100 - (raw_penalty / file_divisor)), 0, 100)
    """
    w = weights or ScoreWeights()
    c = max(0, critical)
    h = max(0, high)
    m = max(0, medium)
    l_count = max(0, low)

    raw_penalty = (w.critical * c) + (w.high * h) + (w.medium * m) + (w.low * l_count)
    file_divisor = max(1.0, math.sqrt(max(1, files_analyzed)))
    computed = round(100 - (raw_penalty / file_divisor))
    clamped = max(0, min(100, computed))

    return HealthScoreResult(
        score=clamped,
        raw_penalty=raw_penalty,
        file_divisor=round(file_divisor, 4),
    )
