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
