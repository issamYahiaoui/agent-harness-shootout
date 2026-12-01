from shootout.domain.scoring import ScoredRun, leaderboard, percentile
from shootout.domain.trajectory import RunResult, StopReason, Usage


def run(harness: str, ms: int, passed: bool, tokens: int = 10) -> ScoredRun:
    result = RunResult("r", "t", harness, "m", (), "", StopReason.COMPLETED, Usage(tokens, 1), ms)
    return ScoredRun(result, passed)


def test_percentile_is_nearest_rank() -> None:
    values = list(range(1, 101))
    assert percentile(values, 0.5) == 50
    assert percentile(values, 0.95) == 95
    assert percentile([7], 0.95) == 7
    assert percentile([], 0.5) == 0


def test_leaderboard_ranks_by_pass_rate_then_median_latency() -> None:
    standings = leaderboard(
        [
            run("slow", 300, True),
            run("slow", 500, True),
            run("fast", 100, True),
            run("fast", 120, True),
            run("flaky", 10, False),
            run("flaky", 10, True, tokens=30),
        ]
    )
    assert [s.harness for s in standings] == ["fast", "slow", "flaky"]
    flaky = standings[2]
    assert (flaky.runs, flaky.passed, flaky.pass_rate) == (2, 1, 0.5)
    assert flaky.mean_input_tokens == 20
    assert standings[1].p50_ms == 300
    assert standings[1].p95_ms == 500
