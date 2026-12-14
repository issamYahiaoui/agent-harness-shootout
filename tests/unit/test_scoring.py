from shootout.domain.scoring import ScoredRun, leaderboard, leaderboard_by_task, percentile
from shootout.domain.trajectory import RunResult, StopReason, Usage


def run(harness: str, ms: int, passed: bool, tokens: int = 10, task: str = "t") -> ScoredRun:
    usage = Usage(tokens, 1)
    result = RunResult("r", task, harness, "m", (), "", StopReason.COMPLETED, usage, ms)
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


def test_leaderboard_by_task_shows_where_an_average_hides_a_loss() -> None:
    rows = leaderboard_by_task(
        [
            run("a", 100, True, task="search"),
            run("a", 900, False, task="calc"),
            run("b", 300, True, task="search"),
            run("b", 200, True, task="calc"),
            run("b", 400, True, task="calc"),
        ]
    )
    assert [(r.task_id, r.standing.harness) for r in rows] == [
        ("calc", "b"),
        ("calc", "a"),
        ("search", "a"),
        ("search", "b"),
    ]
    calc_b = rows[0].standing
    assert (calc_b.runs, calc_b.pass_rate, calc_b.p50_ms) == (2, 1.0, 200)
    assert rows[1].standing.pass_rate == 0.0
    assert leaderboard_by_task([]) == []
