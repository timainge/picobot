"""Tests for k-run support in eval runner."""
from picobot.eval.schema import EvalResult, EvalTaskRunSet


def test_run_set_pass_at_k():
    """pass_at_k is True if any run passed."""
    results = [
        EvalResult(task_id="t1", passed=False),
        EvalResult(task_id="t1", passed=True),
        EvalResult(task_id="t1", passed=False),
    ]
    run_set = EvalTaskRunSet(
        task_id="t1",
        runs=results,
        pass_at_k=any(r.passed for r in results),
        pass_all_k=all(r.passed for r in results),
    )
    assert run_set.pass_at_k is True
    assert run_set.pass_all_k is False


def test_run_set_all_pass():
    """pass_all_k is True only if all runs passed."""
    results = [
        EvalResult(task_id="t1", passed=True),
        EvalResult(task_id="t1", passed=True),
    ]
    run_set = EvalTaskRunSet(
        task_id="t1",
        runs=results,
        pass_at_k=any(r.passed for r in results),
        pass_all_k=all(r.passed for r in results),
    )
    assert run_set.pass_at_k is True
    assert run_set.pass_all_k is True


def test_run_set_none_pass():
    results = [
        EvalResult(task_id="t1", passed=False),
        EvalResult(task_id="t1", passed=False),
    ]
    run_set = EvalTaskRunSet(
        task_id="t1",
        runs=results,
        pass_at_k=any(r.passed for r in results),
        pass_all_k=all(r.passed for r in results),
    )
    assert run_set.pass_at_k is False
    assert run_set.pass_all_k is False


def test_run_set_mean_metrics():
    results = [
        EvalResult(task_id="t1", passed=True, total_tokens=100, cost_usd=0.01, elapsed_seconds=5.0),
        EvalResult(task_id="t1", passed=False, total_tokens=200, cost_usd=0.02, elapsed_seconds=10.0),
    ]
    run_set = EvalTaskRunSet(
        task_id="t1",
        runs=results,
        pass_at_k=True,
        pass_all_k=False,
        mean_tokens=150.0,
        mean_cost=0.015,
        mean_time=7.5,
    )
    assert run_set.mean_tokens == 150.0
    assert run_set.mean_cost == 0.015
    assert run_set.mean_time == 7.5


def test_aggregate_with_run_sets():
    """Aggregate includes k-run stats when run_sets provided."""
    from picobot.eval.runner import EvalRunner

    results = [
        EvalResult(task_id="L1-a", passed=True, total_tokens=100, cost_usd=0.01, elapsed_seconds=5.0),
        EvalResult(task_id="L1-a", passed=False, total_tokens=200, cost_usd=0.02, elapsed_seconds=10.0),
        EvalResult(task_id="L1-b", passed=True, total_tokens=150, cost_usd=0.015, elapsed_seconds=7.0),
        EvalResult(task_id="L1-b", passed=True, total_tokens=160, cost_usd=0.016, elapsed_seconds=8.0),
    ]
    run_sets = [
        EvalTaskRunSet(task_id="L1-a", pass_at_k=True, pass_all_k=False, runs=results[:2]),
        EvalTaskRunSet(task_id="L1-b", pass_at_k=True, pass_all_k=True, runs=results[2:]),
    ]

    summary = EvalRunner._aggregate(results, run_sets)
    assert "k_run_stats" in summary
    assert summary["k_run_stats"]["total_tasks"] == 2
    assert summary["k_run_stats"]["pass_at_k"] == 2
    assert summary["k_run_stats"]["pass_all_k"] == 1


def test_aggregate_without_run_sets():
    """Aggregate works fine without run_sets (single runs)."""
    from picobot.eval.runner import EvalRunner

    results = [
        EvalResult(task_id="L1-a", passed=True, total_tokens=100, cost_usd=0.01, elapsed_seconds=5.0),
    ]
    summary = EvalRunner._aggregate(results)
    assert "k_run_stats" not in summary
