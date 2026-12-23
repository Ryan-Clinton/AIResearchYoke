"""The shared final test: the budget, freezing, one test a family, the t distribution, prospective units."""

import json
import math
import random
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import final  # noqa: E402

CAND = {"strategy.py": "def entries(view):\n    return {}\n"}


def test_the_t_distribution_matches_scipy():
    st = pytest.importorskip("scipy.stats")
    for df in (1, 2, 3, 4, 7, 12, 30, 200):
        for t in (-3.0, -0.4, 0.0, 0.3, 1.0, 2.1, 4.5, 13.7):
            assert math.isclose(final.t_upper(t, df), st.t.sf(t, df), rel_tol=1e-9, abs_tol=1e-14), (t, df)


def test_the_one_sided_test():
    r = final.one_sided_t([1.0, 2.0, 3.0, 4.0])
    assert r["n"] == 4 and r["mean"] == 2.5 and math.isclose(r["t"], 2.5 / (math.sqrt(5 / 3) / 2))
    for bad in ([], [1.0], [2.0, 2.0, 2.0]):
        with pytest.raises(final.Refused):
            final.one_sided_t(bad)


def test_a_planted_edge_passes_and_none_fails(tmp_path):
    rng = random.Random(1)
    ft = final.FinalTest(tmp_path / "ledger.json", families=5, alpha=0.05)
    ft.freeze("edge", CAND)
    edge = ft.test("edge", CAND, [(f"m{i}", 0.05 + rng.gauss(0, 0.02)) for i in range(12)], "monthly excess")
    assert edge["passes"] and edge["level"] == 0.01
    ft.freeze("none", {"strategy.py": "other"})
    none = ft.test("none", {"strategy.py": "other"}, [(f"m{i}", rng.gauss(0, 0.02)) for i in range(12)],
                   "monthly excess")
    assert not none["passes"]


def test_a_family_is_tested_once_and_its_candidate_cannot_change(tmp_path):
    ft = final.FinalTest(tmp_path / "ledger.json", families=5, alpha=0.05)
    with pytest.raises(final.Refused, match="not frozen"):
        ft.test("a", CAND, [("m1", 1.0), ("m2", 2.0)], "x")
    ft.freeze("a", CAND)
    with pytest.raises(final.Refused, match="changed"):
        ft.test("a", {"strategy.py": "tuned"}, [("m1", 1.0), ("m2", 2.0)], "x")
    with pytest.raises(final.Refused, match="other files"):
        ft.freeze("a", {"strategy.py": "tuned"})
    with pytest.raises(final.Refused, match="what"):
        ft.test("a", CAND, [("m1", 1.0), ("m2", 2.0)], " ")
    with pytest.raises(final.Refused, match="twice"):
        ft.test("a", CAND, [("m1", 1.0), ("m1", 2.0)], "x")
    ft.test("a", CAND, [("m1", -1.0), ("m2", 0.5)], "x")
    with pytest.raises(final.Refused, match="tested once"):
        ft.test("a", CAND, [("m1", 9.0), ("m2", 9.5)], "x")


def test_the_budget_is_declared_once_and_freezing_spends_it(tmp_path):
    path = tmp_path / "ledger.json"
    ft = final.FinalTest(path, families=2, alpha=0.05)
    ft.freeze("a", {"f": "1"})
    assert ft.freeze("a", {"f": "1"})["frozen"]          # freezing the same again spends nothing
    ft.freeze("b", {"f": "2"})
    with pytest.raises(final.Refused, match="spent"):
        ft.freeze("c", {"f": "3"})
    with pytest.raises(final.Refused, match="cannot be changed"):
        final.FinalTest(path, families=3, alpha=0.05)
    assert final.FinalTest(path, families=2, alpha=0.05).state()["declared"]["per_family"] == 0.025
    for bad in ((0, 0.05), (2, 0), (2, 1.5), (True, 0.05)):
        with pytest.raises(ValueError):
            final.FinalTest(tmp_path / "other.json", *bad)


def test_prospective_units_are_reported_never_tested(tmp_path):
    ft = final.FinalTest(tmp_path / "ledger.json", families=5, alpha=0.05)
    with pytest.raises(final.Refused, match="not frozen"):
        ft.monitor("a", "2027-01", 0.1)
    ft.freeze("a", CAND)
    ft.monitor("a", "2027-01", 0.1)
    assert ft.monitor("a", "2027-02", 0.3) == {"n": 2, "mean": pytest.approx(0.2)}
    with pytest.raises(final.Refused, match="already"):
        ft.monitor("a", "2027-02", 0.5)
    led = json.loads((tmp_path / "ledger.json").read_text())
    assert led["families"]["a"]["test"] is None
    assert "prospective n 2" in final.status(tmp_path / "ledger.json")


def test_the_projects_conditions_must_all_hold(tmp_path):
    ft = final.FinalTest(tmp_path / "ledger.json", families=5, alpha=0.05)
    units = [(f"m{i}", 0.05 + 0.01 * (i % 3)) for i in range(10)]
    ft.freeze("a", {"f": "1"})
    r = ft.test("a", {"f": "1"}, units, "monthly excess", conditions={"return above zero": False, "cap": True})
    assert r["t_passes"] and not r["passes"] and r["conditions"] == {"return above zero": False, "cap": True}
    assert "return above zero NO" in final.status(tmp_path / "ledger.json")
    ft.freeze("b", {"f": "2"})
    with pytest.raises(final.Refused, match="True or False"):
        ft.test("b", {"f": "2"}, units, "x", conditions={"cap": 1})
    assert ft.test("b", {"f": "2"}, units, "x", conditions={"cap": True})["passes"]


def test_begin_spends_the_test_before_any_data_are_read(tmp_path):
    ft = final.FinalTest(tmp_path / "ledger.json", families=5, alpha=0.05)
    ft.freeze("a", CAND)
    with pytest.raises(final.Refused, match="changed"):
        ft.begin("a", {"strategy.py": "tuned"})
    ft.begin("a", CAND)
    with pytest.raises(final.Refused, match="spent"):
        ft.begin("a", CAND)                       # a run that died after reading the data cannot start again
    assert "began" in final.status(tmp_path / "ledger.json") and "spent" in final.status(tmp_path / "ledger.json")
    r = ft.test("a", CAND, [("m1", 1.0), ("m2", 2.0), ("m3", 1.5)], "x")     # the run that began finishes once
    assert r["n"] == 3
    with pytest.raises(final.Refused, match="tested once"):
        ft.test("a", CAND, [("m1", 1.0), ("m2", 2.0)], "x")


def test_a_begun_test_is_taken_only_by_the_process_that_began_it(tmp_path):
    """A run that died after `begin` (and may have read the sealed data) leaves the test spent: another process,
    a rerun, cannot take it. A ledger begun before `began_by` was recorded behaves as before."""
    path = tmp_path / "ledger.json"
    ft = final.FinalTest(path, families=5, alpha=0.05)
    ft.freeze("a", CAND)
    ft.begin("a", CAND)
    led = json.loads(path.read_text())
    assert led["families"]["a"]["began_by"] == final._process()
    led["families"]["a"]["began_by"] = "another-host:1"
    path.write_text(json.dumps(led))
    with pytest.raises(final.Refused, match="another process .* spent"):
        ft.test("a", CAND, [("m1", 1.0), ("m2", 2.0)], "x")
    assert json.loads(path.read_text())["families"]["a"]["began"]           # still recorded as begun
    del led["families"]["a"]["began_by"]
    path.write_text(json.dumps(led))
    assert ft.test("a", CAND, [("m1", 1.0), ("m2", 2.0), ("m3", 1.5)], "x")["n"] == 3


def test_power_matches_a_simulation_and_scipy():
    st = pytest.importorskip("scipy.stats")
    for d, n, level in ((0.5, 12, 0.01), (0.0667, 460, 0.01), (0.3, 40, 0.05 / 5)):
        assert math.isclose(final.t_critical(level, n - 1), st.t.isf(level, n - 1), rel_tol=1e-9)
    rng = random.Random(3)
    d, n, level = 0.8, 15, 0.01
    hits = sum(final.one_sided_t([d + rng.gauss(0, 1) for _ in range(n)])["p"] < level for _ in range(4000))
    assert abs(hits / 4000 - final.power(d, n, 1, level)) < 0.04
    assert final.power(0.0, 50, 1, 0.05) == pytest.approx(0.05, abs=1e-9)
    n80 = final.units_needed(0.3, families=5, alpha=0.05)
    assert final.power(0.3, n80, 5, 0.05) >= 0.8 > final.power(0.3, n80 - 1, 5, 0.05)
    assert final.units_needed(0.0) is None


def test_freezing_records_the_planned_power(tmp_path):
    ft = final.FinalTest(tmp_path / "ledger.json", families=5, alpha=0.05)
    fam = ft.freeze("weak", CAND, planned=(55, 0.18))
    assert fam["planned"]["power"] < 0.2 and fam["planned"]["units_for_80"] > 300
    assert "power 1" in final.status(tmp_path / "ledger.json")


def test_overlaps():
    spans = [("2018-06-01", "2021-02-28"), ("2024-10-01", "2024-10-31")]
    assert final.overlaps(("2021-01-01", "2021-03-31"), spans) == [spans[0]]
    assert final.overlaps(("2021-03-01", "2024-09-30"), spans) == []
    assert final.overlaps(("2024-10-31", "2024-11-02"), spans) == [spans[1]]


def test_exposed_units_are_left_out_only_if_recorded_before_the_test_began(tmp_path, monkeypatch):
    clock = iter(f"2026-12-15T10:00:{s:02d}Z" for s in range(60))
    monkeypatch.setattr(final, "_now", lambda: next(clock))
    ft = final.FinalTest(tmp_path / "ledger.json", families=5, alpha=0.05)
    with pytest.raises(final.Refused, match="names its units"):
        ft.exposed([], "warm-up", "abc123")
    ft.exposed(["m1", "m2"], "60-day warm-up read into them", "abc123")
    ft.freeze("a", CAND)
    ft.begin("a", CAND)
    ft.exposed(["m3"], "found later", "def456")
    units = [(f"m{i}", 0.05 + 0.01 * (i % 3)) for i in range(1, 13)]
    r = ft.test("a", CAND, units, "monthly excess")
    assert r["left_out_exposed"] == ["m1", "m2"] and r["n"] == 10
    assert "m1" not in [u[0] for u in r["units"]] and "m3" in [u[0] for u in r["units"]]
    assert "left out as exposed: m1, m2" in final.status(tmp_path / "ledger.json")
