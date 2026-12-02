"""End-to-end tests for the skill's scripts, run against the two demo shops."""
from collections import Counter

from conftest import run_script, write_flow

# Problems planted in examples/buggy-shop that the explorer must find.
PLANTED_RULES = {
    "on-click-js-error", "dead-click", "broken-image", "broken-page", "http-error",
    "password-visible", "input-no-label", "low-contrast", "horizontal-overflow",
    "no-focus-indicator", "on-click-native-dialog", "content-smell", "form-no-feedback",
    "missing-lang", "small-tap-target", "wrong-input-type", "img-no-alt", "control-no-name",
}


def _findings(data):
    return [f for page in data["pages"] for f in page["findings"]]


def test_explorer_finds_every_planted_problem(explored):
    _, data = explored["buggy"]
    rules = {f["rule"] for f in _findings(data)}
    assert PLANTED_RULES <= rules, f"missed: {sorted(PLANTED_RULES - rules)}"
    assert data["counts"]["critical"] >= 2
    assert set(data["viewports"]) >= {"desktop", "mobile"}


def test_every_finding_has_evidence(explored):
    _, data = explored["buggy"]
    for finding in _findings(data):
        for key in ("id", "rule", "severity", "message", "url", "viewport"):
            assert finding.get(key), f"{finding} has no {key}"
        assert finding["severity"] in {"critical", "major", "minor", "trivial"}


def test_explorer_reports_nothing_on_the_fixed_shop(explored):
    _, data = explored["fixed"]
    leftover = Counter(f["rule"] for f in _findings(data))
    assert not leftover, f"false positives on the fixed shop: {dict(leftover)}"
    assert data["pages_crawled"] >= 3  # home, about and pricing


def test_signup_flow_fails_on_buggy_shop_and_passes_on_fixed_shop(shops, tmp_path):
    buggy = run_script("run_flow.py", str(write_flow("buggy", shops["buggy"], tmp_path)),
                       "--out", str(tmp_path / "flow-buggy"))
    fixed = run_script("run_flow.py", str(write_flow("fixed", shops["fixed"], tmp_path)),
                       "--out", str(tmp_path / "flow-fixed"))
    assert buggy.returncode == 1 and "FAIL" in buggy.stdout, buggy.stdout + buggy.stderr
    assert fixed.returncode == 0 and "PASS" in fixed.stdout, fixed.stdout + fixed.stderr


def test_compare_shows_all_fixed_and_no_regressions(explored, tmp_path):
    before, before_data = explored["buggy"]
    after, _ = explored["fixed"]
    report = tmp_path / "compare.md"
    proc = run_script("compare_runs.py", str(before), str(after), "--md", str(report))
    total = len(_findings(before_data))
    assert proc.returncode == 0, proc.stdout
    assert f"Fixed: {total} · Remaining: 0 · New: 0" in proc.stdout
    assert report.read_text().strip() == proc.stdout.strip()


def test_compare_fails_when_serious_problems_are_new(explored):
    before, _ = explored["fixed"]
    after, _ = explored["buggy"]
    proc = run_script("compare_runs.py", str(before), str(after))
    assert proc.returncode == 1
    assert "New issues (regressions)" in proc.stdout
