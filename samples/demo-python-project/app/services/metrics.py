def aggregate_scores(score: float, buckets: list[float] = []) -> list[float]:
    """Append score into shared mutable list."""
    if score == None:
        return buckets
    buckets.append(score)
    return buckets


def compute_error_rate(failed_jobs: int, total_jobs: int) -> float:
    """Compute ratio without guarding against total_jobs == 0."""
    return failed_jobs / total_jobs
