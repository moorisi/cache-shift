import json
import re

import pytest


DAY = "2025-02-01"
KEY = f"{DAY}/1/GO-PY"
SOURCE = "https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/"


@pytest.fixture
def contract(direct_deploy):
    return direct_deploy("contracts/cache_shift.py", sdk_version="v0.2.16")


def observe(vm, title, views, edit=None):
    rows = [{"project": "en.wikipedia", "article": title, "timestamp": f"2025020{i + 1}00",
             "granularity": "daily", "access": "all-access", "agent": "user", "views": value}
            for i, value in enumerate(views)]
    if edit:
        rows = edit(rows)
    url = f"{SOURCE}{title}/daily/20250201/20250204"
    vm.mock_web(re.escape(url), {"status": 200, "body": json.dumps({"items": rows}).encode()})


def evidence(vm, go=None, reverse=False):
    vm.clear_mocks()
    transform = (lambda rows: rows[::-1]) if reverse else None
    observe(vm, "Go_(programming_language)", go or [50, 40, 5, 5], transform)
    observe(vm, "Python_(programming_language)", [10, 20, 65, 55], transform)


def test_fill_budget_and_unreachable_target(direct_vm, contract, direct_bob):
    evidence(direct_vm)
    with direct_vm.prank(direct_bob):
        profile = contract.record(DAY, ["PY", "GO"], 1)
    assert direct_vm.run_validator() is True
    assert profile["frontier"] == [{"fills": 0, "hits": 0, "masks": [0, 0, 0, 0]},
                                   {"fills": 1, "hits": 150, "masks": [2, 2, 2, 2]},
                                   {"fills": 2, "hits": 210, "masks": [1, 1, 2, 2]}]
    assert contract.get_plan(KEY) == profile
    assert contract.best_for_budget(KEY, 1) == profile["frontier"][1]
    assert contract.least_fills(KEY, 151) == profile["frontier"][2]
    assert contract.least_fills(KEY, 211) is None


def test_normalizes_day_order_and_detects_changed_source(direct_vm, contract):
    evidence(direct_vm)
    profile = contract.record(DAY, ["GO", "PY"], 1)
    evidence(direct_vm, reverse=True)
    assert direct_vm.run_validator() is True
    evidence(direct_vm, go=[50, 40, 6, 5])
    assert direct_vm.run_validator() is False
    direct_vm.clear_mocks()
    assert contract.record(DAY, ["GO", "PY"], 1) == profile


def test_tie_prefers_fewer_fills_then_lower_masks(direct_vm, contract):
    observe(direct_vm, "Go_(programming_language)", [10] * 4)
    observe(direct_vm, "Python_(programming_language)", [10] * 4)
    assert contract.record(DAY, ["GO", "PY"], 1)["frontier"][-1] == {"fills": 1, "hits": 40, "masks": [1, 1, 1, 1]}


@pytest.mark.parametrize("transform", [
    lambda rows: rows[1:],
    lambda rows: [rows[0], *rows[:-1]],
    lambda rows: [{**rows[0], "article": "Other"}, *rows[1:]],
    lambda rows: [{**rows[0], "views": True}, *rows[1:]],
    lambda rows: [{**rows[0], "agent": "all-agents"}, *rows[1:]],
])
def test_bad_evidence_leaves_no_plan(direct_vm, contract, transform):
    observe(direct_vm, "Go_(programming_language)", [1, 2, 3, 4], transform)
    with direct_vm.expect_revert("Invalid or incomplete Wikimedia traffic"):
        contract.record(DAY, ["GO", "PY"], 1)
    assert contract.get_plan(KEY) is None


def test_bad_selection_has_no_fetch(direct_vm, contract):
    for day, pages, slots in [("2025-02-30", ["GO", "PY"], 1), (DAY, ["GO", "GO"], 1), (DAY, ["GO", "PY"], 2)]:
        with direct_vm.expect_revert("Invalid archive window, pages or slot count"):
            contract.record(day, pages, slots)
