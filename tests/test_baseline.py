"""Tests for eval baseline tracking and comparison."""
from picobot.eval.baseline import ComparisonReport, compare_baseline, load_baseline, save_baseline
from picobot.eval.schema import EvalResult, EvalSuiteResult


def _make_suite(results):
    return EvalSuiteResult(
        results=results,
        run_id="test-run",
        timestamp="2024-01-01T00:00:00Z",
        model="test-model",
    )


def test_save_and_load_baseline(tmp_path):
    suite = _make_suite([
        EvalResult(task_id="L1-a", passed=True, total_tokens=100, cost_usd=0.01, elapsed_seconds=5.0),
        EvalResult(task_id="L1-b", passed=False, total_tokens=200, cost_usd=0.02, elapsed_seconds=10.0),
    ])
    path = tmp_path / "baseline.json"
    save_baseline(suite, path)

    loaded = load_baseline(path)
    assert loaded["run_id"] == "test-run"
    assert "L1-a" in loaded["tasks"]
    assert loaded["tasks"]["L1-a"]["passed"] is True
    assert loaded["tasks"]["L1-b"]["passed"] is False


def test_compare_regression(tmp_path):
    # Baseline: L1-a passed
    baseline_suite = _make_suite([
        EvalResult(task_id="L1-a", passed=True, total_tokens=100, cost_usd=0.01, elapsed_seconds=5.0),
    ])
    path = tmp_path / "baseline.json"
    save_baseline(baseline_suite, path)

    # Current: L1-a failed
    current = _make_suite([
        EvalResult(task_id="L1-a", passed=False, total_tokens=100, cost_usd=0.01, elapsed_seconds=5.0),
    ])
    report = compare_baseline(current, path)
    assert report.has_regressions
    assert len(report.regressions) == 1
    assert report.regressions[0]["task_id"] == "L1-a"


def test_compare_improvement(tmp_path):
    baseline_suite = _make_suite([
        EvalResult(task_id="L1-a", passed=False, total_tokens=100, cost_usd=0.01, elapsed_seconds=5.0),
    ])
    path = tmp_path / "baseline.json"
    save_baseline(baseline_suite, path)

    current = _make_suite([
        EvalResult(task_id="L1-a", passed=True, total_tokens=100, cost_usd=0.01, elapsed_seconds=5.0),
    ])
    report = compare_baseline(current, path)
    assert not report.has_regressions
    assert len(report.improvements) == 1


def test_compare_new_task(tmp_path):
    baseline_suite = _make_suite([
        EvalResult(task_id="L1-a", passed=True, total_tokens=100, cost_usd=0.01, elapsed_seconds=5.0),
    ])
    path = tmp_path / "baseline.json"
    save_baseline(baseline_suite, path)

    current = _make_suite([
        EvalResult(task_id="L1-a", passed=True, total_tokens=100, cost_usd=0.01, elapsed_seconds=5.0),
        EvalResult(task_id="L1-new", passed=True, total_tokens=50),
    ])
    report = compare_baseline(current, path)
    assert "L1-new" in report.new_tasks


def test_compare_token_change(tmp_path):
    baseline_suite = _make_suite([
        EvalResult(task_id="L1-a", passed=True, total_tokens=100, cost_usd=0.01, elapsed_seconds=5.0),
    ])
    path = tmp_path / "baseline.json"
    save_baseline(baseline_suite, path)

    current = _make_suite([
        EvalResult(task_id="L1-a", passed=True, total_tokens=150, cost_usd=0.01, elapsed_seconds=5.0),
    ])
    report = compare_baseline(current, path)
    assert len(report.metric_changes) >= 1
    assert any(m["metric"] == "tokens" for m in report.metric_changes)


def test_compare_no_changes(tmp_path):
    baseline_suite = _make_suite([
        EvalResult(task_id="L1-a", passed=True, total_tokens=100, cost_usd=0.01, elapsed_seconds=5.0),
    ])
    path = tmp_path / "baseline.json"
    save_baseline(baseline_suite, path)

    current = _make_suite([
        EvalResult(task_id="L1-a", passed=True, total_tokens=100, cost_usd=0.01, elapsed_seconds=5.0),
    ])
    report = compare_baseline(current, path)
    assert not report.has_regressions
    assert len(report.improvements) == 0
    assert "No changes" in report.summary()


def test_comparison_report_summary():
    report = ComparisonReport()
    report.regressions.append({"task_id": "t1"})
    report.improvements.append({"task_id": "t2"})
    summary = report.summary()
    assert "REGRESSIONS" in summary
    assert "IMPROVEMENTS" in summary
